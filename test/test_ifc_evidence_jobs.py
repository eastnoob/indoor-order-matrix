"""Run the complete file batch against a confirmed, enclosed IFC4 room."""

from dataclasses import replace
import hashlib
import json
from math import hypot
from unittest.mock import Mock

import pytest

from ..adapters import ifc_evidence_jobs
from ..adapters.blender_analysis_session import evaluate_domain_request
from ..adapters.bonsai_live import StructuralContext
from ..adapters.ifc_bonsai import load_ifc_neutral_scene
from ..adapters.ifc_evidence_preflight import run_ifc_batch
from ..features import analysis_requests
from ..features.evidence_preflight import PACKAGES
from .fixtures.ifc4_description_fixture import _grid_axis
from .test_analysis_requests import _object
from .test_blender_analysis_session import confirmation, enclosed_scene
from .test_ifc_preflight_consumers import _member
from .test_isovist_scene import add_mesh_representation, assign_representation, create_entity, model


def _write_room(model, source):
    """Export four walls, a slab, two typed furniture groups and one finite grid."""
    body = next(c for c in model.by_type("IfcGeometricRepresentationSubContext")
                if c.ContextIdentifier == "Body")

    def add_body(product, mesh):
        """Transport closed metre meshes through the millimetre IFC model."""
        rep = add_mesh_representation(model, context=body, vertices=[mesh.vertices], faces=[mesh.triangle_indices])
        assign_representation(model, product=product, representation=rep)

    room = enclosed_scene()
    meshes = {mesh.id: mesh for mesh in room.geometries}
    for wall in room.source_objects:
        add_body(create_entity(model, ifc_class="IfcWall"), meshes[wall.geometry_refs[0]])
    add_body(create_entity(model, ifc_class="IfcSlab"), _object("slab", (0, 0, -.1, 4, 4, .1))[1])
    for x in (1., 3.):
        add_body(_member(model, None), _object("chair", (x - .3, x - .2, .1, x + .3, x + .2, 1.))[1])
    grid = create_entity(model, ifc_class="IfcGrid")
    grid.UAxes = [_grid_axis(model, f"U{i}", (0., i), (4000., i)) for i in (0., 4000.)]
    grid.VAxes = [_grid_axis(model, f"V{i}", (i, 0.), (i, 4000.)) for i in (0., 4000.)]
    model.write(str(source))


def _confirm(source):
    """Record an actual accepted wall candidate against the exact exported source."""
    scene = load_ifc_neutral_scene(source, strict_representations=True)
    world = dict(scene.context.world_coordinate_system, frame="world", ifc_source_identity=str(source))
    scene = replace(scene, context=replace(scene.context, world_coordinate_system=world))
    plane = scene.context.analysis_plane
    context = StructuralContext.from_plane(plane)
    preview = evaluate_domain_request(scene, context=context, prior=None, action=None)
    active = evaluate_domain_request(scene, context=context, prior=preview, action=confirmation(preview)).to_dict()
    assert active["current"]["status"] == "active"
    manifest = {
        "schema": "confirmed-wall-domain/1", "status": "confirmed",
        "source": {"path": str(source), "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                   "bytes": source.stat().st_size},
        "analysis_plane": plane.to_dict(), "parameters": dict(context.b4_parameters),
        "loaded_ifc": {"project_global_id": world["project_global_id"], "schema": "IFC4"},
        "selected_candidate_version_id": active["current"]["candidate_version_id"],
        "selected_candidate_id": active["selected_candidate_id"],
        "session_revision": active["session_revision"],
        "confirmed_domain": active["analysis_domain"], "confirmation_binding": active["confirmation_binding"],
    }
    path = source.with_name("confirmed_domain_manifest.json")
    path.write_text(json.dumps(manifest), encoding="utf-8")
    path.with_name("confirmed_domain_result.json").write_text(json.dumps(active), encoding="utf-8")
    return path


def _check_room(result, *, cached):
    """Check computed dimensions, positions and the shared upstream on either run."""
    assert result.report.can_run, [(i.rule, i.message) for i in result.report.items if i.level == "red"]
    assert result.status == "completed", result.error
    jobs = result.outputs
    assert set(jobs) == set(PACKAGES)
    for name in ("trend", "form_scale", "local_trend", "axis", "hierarchy", "grid", "scene_grid"):
        assert jobs[name]["cache_hit"] is cached, name
        assert jobs[name]["raw_output"].outputs, name
    grid = jobs["grid"]
    assert grid["processed_cache_hit"] is cached
    assert len([row for row in grid["processed_output"].outputs
                if row.channel == "paired_direction_deviation"]) == 2
    # The 3.5 m square has 49 cell centres. The two occupied centres must
    # be excluded from sight and shared with path finding on either run.
    free, bundle = jobs["free_space"]
    sight = jobs["isovist"]
    assert free["cache_hit"] is sight.cache_hit is cached
    samples = bundle.free_space_samples
    assert samples["result_ref"] == sight.inputs.result_ref
    assert [c["cell_key"] for c in samples["cells"] if c["value"]] == [(1, 1), (5, 5)]
    assert len(sight.inputs.pieces) == 47
    assert all(piece.eye_xyz[2] == pytest.approx(1.6) for piece in sight.inputs.pieces)
    pair, = jobs["geometry_relation"]
    assert set(json.loads(pair.target["id"])) == set(sight.scene.groups)
    for name in ("euclidean_distance", "path_distance"):
        assert set(jobs[name]) == {"mean", "relative"}
        assert all(port.cache_hit is cached for port in jobs[name].values())
        means = [row.observation for row in jobs[name]["mean"].publication.processed_output.outputs]
        assert len(means) == 2 and all(value > 0 for value in means)
        if name == "euclidean_distance":
            assert means == pytest.approx([hypot(2, 2)] * 2)
    # The original solids are 0.9 m high. Each yellow fallback must retain
    # the intended member through Form and the sight inventory.
    rows = [member for row in jobs["form_scale"]["raw_output"].outputs
            if row.channel == "group_description" for member in row.observation["members"]]
    members = {row["member_id"] for row in rows}
    assert len(members) == len(rows) == 2
    assert members == {ref for item in result.report.items
                       if item.rule == "form_geometry" and item.level == "yellow" and item.selected == "Body"
                       for ref in item.objects}
    assert members <= {part.source_id for part in sight.scene.parts if part.representation == "Body"}
    assert all(row["H"]["value"] == pytest.approx(.9) and row["category"]["category_id"] == "chair"
               for row in rows)


def test_current_ifc_batch_runs_all_jobs_and_reopens_checked_inputs(tmp_path, model, monkeypatch):
    """Run with original furniture geometry and reopen through the same public file API."""
    source = tmp_path / "room.ifc"
    _write_room(model, source)
    options = dict(intended_domain=_confirm(source), cache_directory=tmp_path / "cache", spacing_m=.5)
    execute = Mock(wraps=analysis_requests.execute_analysis_request)
    monkeypatch.setattr(analysis_requests, "execute_analysis_request", execute)
    cold = run_ifc_batch(source, **options)
    _check_room(cold, cached=False)
    warm = run_ifc_batch(source, **options)
    _check_room(warm, cached=True)
    execute.assert_called_once()
    assert cold.report.scope_ref == warm.report.scope_ref
    assert cold.outputs["geometry_relation"] == warm.outputs["geometry_relation"]
    assert cold.outputs["isovist"].inputs.result_ref == warm.outputs["isovist"].inputs.result_ref


def test_shared_furniture_appears_in_both_groups_but_only_once_in_the_room(tmp_path, model):
    """Keep a second legitimate membership through the final Scene Grid authentication."""
    source = tmp_path / "shared.ifc"
    _write_room(model, source)
    groups = model.by_type("IfcGroup")
    shared = groups[1].IsGroupedBy[0].RelatedObjects[0]
    model.createIfcRelAssignsToGroup(RelatedObjects=[shared], RelatingGroup=groups[0])
    model.write(str(source))
    result = run_ifc_batch(source, intended_domain=_confirm(source), cache_directory=tmp_path / "cache")
    assert result.status == "completed", result.error
    member = "ifc-object:" + shared.GlobalId
    sight = result.outputs["isovist"].scene
    assert len(sight.groups) == 2 and all(member in refs for refs in sight.groups.values())
    assert len([row for row in result.report.items if row.rule == "occupancy" and member in row.objects]) == 1
    assert result.outputs["scene_grid"]["raw_output"].outputs


@pytest.mark.parametrize("fault, rule", [("missing_axes", "grid_axes"), ("missing_scene_grid", "jobs"),
                                         ("bent_axis", "grid_axes"),
                                         ("missing_grid_processor", "jobs")])
def test_late_grid_failure_blocks_every_file_job(model, tmp_path, monkeypatch, fault, rule):
    """An unusable last consumer must block the first producer and cache access."""
    source = tmp_path / "room.ifc"
    cache = tmp_path / "cache"
    _write_room(model, source)
    if fault == "missing_axes":
        # Confirm the edited file afresh to isolate the grid failure from scope drift.
        model.by_type("IfcGrid")[0].VAxes = ()
        model.write(str(source))
    elif fault == "bent_axis":
        curve = model.by_type("IfcGrid")[0].UAxes[0].AxisCurve
        mid = model.createIfcCartesianPoint((2000., 2000.))
        curve.Points = (curve.Points[0], mid, curve.Points[-1])
        model.write(str(source))
    elif fault == "missing_scene_grid":
        monkeypatch.setattr(ifc_evidence_jobs.scene_grid, "run_scene_grid_relation_package", None)
    else:
        from ..features import group_grid_alignment_processing
        monkeypatch.setattr(group_grid_alignment_processing, "build_group_grid_alignment_processor", None)
    intended_domain = _confirm(source)
    original = ifc_evidence_jobs.file_jobs
    calls = []

    def watched_jobs(*args, **kwargs):
        """Count starts without obscuring unavailable job bindings during preflight."""
        jobs = original(*args, **kwargs)
        for name, job in jobs.items():
            if callable(job):
                jobs[name] = Mock(wraps=job)
                calls.append(jobs[name])
        return jobs

    monkeypatch.setattr(ifc_evidence_jobs, "file_jobs", watched_jobs)
    result = run_ifc_batch(source, intended_domain=intended_domain, cache_directory=cache)
    assert result.status == "blocked" and not result.outputs
    assert [item.rule for item in result.report.items if item.level == "red"] == [rule]
    assert calls and not any(call.called for call in calls)
    assert not cache.exists()
