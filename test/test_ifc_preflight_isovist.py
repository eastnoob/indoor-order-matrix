"""Exercise post-gate visibility against one checked inventory and one Free Space run."""

from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from ..adapters import free_space_evidence_package, ifc_preflight_consumers
from ..adapters.ifc_analysis_geometry import MEMBER_SELECTION
from ..adapters.ifc_preflight_consumers import prepare_checked_isovist
from ..features.isovist_evidence_package import run_isovist_package
from ..features.isovist_scene import IsovistScene, Part
from .test_ifc_preflight_route import route_scope


@pytest.fixture
def checked_room(tmp_path):
    """Build one small complete inventory with an outside group and a measured floor."""
    from ..adapters.ifc_preflight_route import prepare_route, run_route

    scope = route_scope(outside=True)
    route = prepare_route(scope, spacing_m=1., support_id="slab")
    publication, _ = run_route(route, scope, cache_directory=tmp_path)
    original = scope.original_scene
    groups = {group.id: group.member_refs for group in original.authored_groups}
    meshes = {mesh.id: mesh for mesh in original.geometries}
    parts = []
    for source in original.source_objects:
        for ref in source.geometry_refs:
            mesh = meshes[ref]
            triangles = np.asarray(mesh.vertices)[np.asarray(mesh.triangle_indices)]
            parts.append(Part(source.id, ref, triangles, "opaque", representation="Body",
                              provenance={"source_sha256": "a" * 64, "selection_policy": MEMBER_SELECTION,
                                          "rejected_analysis": "missing_Analysis"}))
    return scope, IsovistScene(tuple(parts), groups), (route, publication)


def test_checked_visibility_reuses_exact_cells_and_all_blockers(checked_room, monkeypatch, tmp_path):
    """A live Isovist publication must reuse both the chosen parts and the upstream result."""
    scope, sight, result = checked_room
    route, publication = result
    forbidden = Mock(side_effect=AssertionError("unexpected geometry read or Free Space run"))
    monkeypatch.setattr(free_space_evidence_package, "run_free_space_package", forbidden)
    monkeypatch.setattr(ifc_preflight_consumers, "build_isovist_scene", forbidden)

    def prepare(current, *, observation_sampling_mode, **options):
        """Hand the original checked selections to the production package owner port."""
        inputs, scene, upstream = prepare_checked_isovist(
            current, sight, result, eye_height_m=1.5, floor_offset_m=route.floor_offset_m,
            observation_sampling_mode=observation_sampling_mode)
        assert upstream is publication["raw_output"]
        return inputs, scene, upstream

    owner = SimpleNamespace(revalidate_current_scope=Mock(return_value=scope), prepare_isovist_inputs=prepare)
    options = dict(current_owner=owner, scene_id="room", cache_dir=tmp_path, samples_per_group=2)
    cold = run_isovist_package(**options)
    assert cold.inputs.result_ref == publication["raw_output"].source_envelopes[0].provenance["result_ref"]
    assert cold.inputs.pieces and all(piece.eye_xyz[2] == pytest.approx(1.6) for piece in cold.inputs.pieces)
    assert set(cold.scene.groups) == {"A", "B"}
    assert cold.scene.parts == sight.parts and any(part.source_id == "outside" for part in cold.scene.parts)
    assert cold.scene.source_scope_identity == cold.inputs.source_scope_identity
    assert cold.scene.world_frame_identity == cold.inputs.world_frame_identity
    assert cold.scene.coverage is None
    assert not cold.cache_hit and run_isovist_package(**options).cache_hit
    forbidden.assert_not_called()


def test_checked_visibility_rejects_mismatched_inputs(checked_room):
    """Reject stale cells, changed membership, a different revision or another sampling rule."""
    scope, sight, result = checked_room
    route, publication = result
    options = dict(eye_height_m=1.5, floor_offset_m=route.floor_offset_m)
    with pytest.raises(ValueError, match="fresh"):
        stale = {**publication, "status": {"freshness": "stale"}}
        prepare_checked_isovist(scope, sight, (route, stale), **options)
    with pytest.raises(ValueError, match="sampling"):
        prepare_checked_isovist(scope, sight, result, observation_sampling_mode="free_component", **options)
    with pytest.raises(ValueError, match="floor"):
        prepare_checked_isovist(scope, sight, result, eye_height_m=1.5, floor_offset_m=0.)
    with pytest.raises(ValueError, match="support"):
        shifted = replace(route, floor_offset_m=0.)
        prepare_checked_isovist(scope, sight, (shifted, publication), eye_height_m=1.5, floor_offset_m=0.)
    with pytest.raises(ValueError, match="scope"):
        prepare_checked_isovist(replace(scope, content_fingerprint="another"), sight, result, **options)
    with pytest.raises(ValueError, match="group"):
        swapped = replace(sight, groups={**sight.groups, "A": ("table",), "B": ("chair",)})
        prepare_checked_isovist(scope, swapped, result, **options)
    with pytest.raises(ValueError, match="source"):
        parts = tuple(replace(p, provenance={**p.provenance, "source_sha256": "b" * 64})
                      if p.source_id == "chair" else p for p in sight.parts)
        prepare_checked_isovist(scope, replace(sight, parts=parts), result, **options)
