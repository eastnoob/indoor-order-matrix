"""Reconfirm an exact source-bound room using the real structural reducer."""

from dataclasses import replace
import hashlib
import json

import pytest
from shapely.geometry import shape

from ..adapters.blender_analysis_session import evaluate_domain_request
from ..adapters.bonsai_live import StructuralContext
from ..adapters.ifc_preflight_scope import prepare_file_scope
from ..features.scene_contract import AuthoredGroup
from .test_analysis_requests import _object
from .test_blender_analysis_session import confirmation, enclosed_scene


@pytest.fixture
def recorded(tmp_path):
    """Bind an actual confirmed wall candidate to the test source revision."""
    source = tmp_path / "model.ifc"
    source.write_bytes(b"test file revision")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    scene = enclosed_scene()
    inside, first = _object("in", (1, 1, 0, 2, 2, 1))
    outside, second = _object("out", (5, 5, 0, 6, 6, 1))
    world = {"project_global_id": "p", "ifc_source_identity": str(source), "frame": "world"}
    scene = replace(scene, context=replace(scene.context, world_coordinate_system=world),
                    source_objects=(*scene.source_objects, inside, outside),
                    geometries=(*scene.geometries, first, second),
                    authored_groups=(AuthoredGroup("inside", None, ("in",), "furniture_group"),
                                     AuthoredGroup("outside", None, ("out",), "furniture_group")))
    plane = scene.context.analysis_plane
    context = StructuralContext.from_plane(plane)
    preview = evaluate_domain_request(scene, context=context, prior=None, action=None)
    active = evaluate_domain_request(scene, context=context, prior=preview, action=confirmation(preview)).to_dict()
    assert active["current"]["status"] == "active"
    manifest = {
        "schema": "confirmed-wall-domain/1", "status": "confirmed",
        "source": {"path": str(source), "sha256": digest, "bytes": source.stat().st_size},
        "analysis_plane": plane.to_dict(), "parameters": dict(context.b4_parameters),
        "loaded_ifc": {"project_global_id": "p", "schema": "IFC4"},
        "selected_candidate_version_id": active["current"]["candidate_version_id"],
        "selected_candidate_id": active["selected_candidate_id"],
        "session_revision": active["session_revision"],
        "confirmed_domain": active["analysis_domain"], "confirmation_binding": active["confirmation_binding"],
    }
    path = tmp_path / "confirmed_domain_manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    path.with_name("confirmed_domain_result.json").write_text(json.dumps(active), encoding="utf-8")
    return scene, dict(source_path=source, source_sha256=digest, intended_domain=path)


def test_only_confirmed_inside_group_qualifies(recorded, monkeypatch):
    """Stored intent must survive a fresh structural replay before group admission."""
    from ..features import analysis_requests

    def forbidden(*args, **kwargs):
        """Scope preparation must never start a Free Space package."""
        pytest.fail("unexpected Free Space computation")

    monkeypatch.setattr(analysis_requests, "execute_analysis_request", forbidden)
    scene, options = recorded
    scope = prepare_file_scope(scene, **options)
    assert scope.complete and scope.admitted_group_ids == ("inside",)
    replay = scope.session_state["events"][0]["action"]
    original = json.loads(options["intended_domain"].with_name("confirmed_domain_result.json").read_bytes())
    assert replay["comparison"] == "ifc-world"
    assert replay["actor"] == "recorded-intent-replay"
    assert replay["recorded_action"]["action_id"] == original["events"][0]["action"]["action_id"]
    assert scope.original_scene.source_objects == scene.source_objects
    assert scope.original_scene.geometries == scene.geometries
    assert {row.group_id: row.status for row in scope.group_admissions} == {
        "inside": "admitted", "outside": "outside"}


@pytest.mark.parametrize("fault", ["absent", "unconfirmed", "file", "frame", "project", "candidate",
                                   "stale_session", "missing_result", "wall", "missing_event",
                                   "different_source", "scene_digest", "candidate_identity", "boundary"])
def test_refuse_stale_or_unconfirmed_intent(recorded, fault):
    """Invalid historical flags, transport drift, or changed geometry never authorize a run."""
    scene, options = recorded
    path = options["intended_domain"]
    manifest = json.loads(path.read_text())
    result_path = path.with_name("confirmed_domain_result.json")
    result = json.loads(result_path.read_text())
    if fault == "absent":
        options["intended_domain"] = None
    elif fault == "unconfirmed":
        manifest["status"] = "selected"
    elif fault == "file":
        options["source_path"].write_bytes(b"test file revisioN")
    elif fault == "frame":
        manifest["analysis_plane"]["origin"][0] += 0.1
    elif fault == "project":
        manifest["loaded_ifc"]["project_global_id"] = "other"
    elif fault == "candidate":
        result["candidates"][0]["outline"]["coordinates"][0][1][0] += 0.1
    elif fault == "stale_session":
        result["session_state"]["invalidated"] = True
    elif fault == "missing_event":
        result["session_state"]["events"] = []
    elif fault == "different_source":
        result["source_identity"]["ifc_source_identity"] = str(path.with_name("different.ifc"))
    elif fault == "scene_digest":
        identity = {**scene.context.world_coordinate_system, "source_sha256": "0" * 64}
        scene = replace(scene, context=replace(scene.context, world_coordinate_system=identity))
    elif fault == "candidate_identity":
        # Even an internally consistent saved identity must match the current B2 proposal.
        previous = manifest["confirmation_binding"]["candidate_identity"]
        manifest = json.loads(json.dumps(manifest).replace(previous, "0" * 64))
        result = json.loads(json.dumps(result).replace(previous, "0" * 64))
    elif fault == "boundary":
        for domain in (result["analysis_domain"], manifest["confirmed_domain"]):
            domain["provenance"]["source_refs"] = ["different-wall"]
    elif fault == "wall":
        scene = replace(scene, source_objects=scene.source_objects[1:])
    path.write_text(json.dumps(manifest), encoding="utf-8")
    if fault == "missing_result":
        result_path.unlink()
    else:
        result_path.write_text(json.dumps(result), encoding="utf-8")
    with pytest.raises(ValueError):
        prepare_file_scope(scene, **options)


@pytest.mark.parametrize("mode", ["translated", "unknown_capture", "changed_wall", "rotated"])
def test_native_translation_comparison_is_exact_and_never_changes_file_geometry(recorded, mode):
    """Require native capture evidence and exact B2 equality even for a submicron wall change."""
    scene, options = recorded
    path = options["intended_domain"]
    if mode != "unknown_capture":
        manifest = json.loads(path.read_bytes())
        manifest.update(capture_complete=True, capture_sha256="a" * 64, blender={"version": "5.2"},
                        camera={"provenance": {"blender_version": "5.2", "blender_unit_scale_to_m": 1,
                                               "project_global_id": "p"}})
        path.write_text(json.dumps(manifest), encoding="utf-8")
    placement = ((1, 0, 0, 1.25), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))
    if mode == "rotated":
        placement = ((0, -1, 0, 1.25), (1, 0, 0, 0), *placement[2:])
    sources = tuple(replace(obj, world_transform=placement,
                            provenance={"mesh_coordinate_space": "world", "mesh_transform_applied": True})
                    if obj.source_role == "wall" else obj for obj in scene.source_objects)
    # At world x=0.25, +2e-8 survives a direct binary32 cast. Relative to
    # x=1.25 the same value rounds to -1 and the exact accepted wall is recovered.
    delta = 2e-7 if mode == "changed_wall" else 2e-8
    meshes = tuple(replace(mesh, vertices=tuple((x + delta if x == .25 else x, y, z)
                                                 for x, y, z in mesh.vertices))
                   if mesh.id == "mesh:2" else mesh for mesh in scene.geometries)
    current = replace(scene, source_objects=sources, geometries=meshes)
    if mode != "translated":
        with pytest.raises(ValueError):
            prepare_file_scope(current, **options)
        return
    scope, enclosure = prepare_file_scope(current, with_enclosure=True, **options)
    assert scope.session_state["events"][0]["action"]["comparison"] == "blender-local-translation-binary32"
    assert scope.original_scene.geometries == current.geometries
    assert scope.original_scene.source_objects == current.source_objects
    assert shape(scope.scope_polygon).bounds == (.25, .25, 3.75, 3.75)
    assert any(shape(proposal["geometry"]["geojson"]).equals(shape(scope.scope_polygon))
               for proposal in enclosure["scope_proposals"])
