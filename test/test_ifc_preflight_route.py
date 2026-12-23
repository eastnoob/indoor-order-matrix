"""Check file-only route preparation and the exact Free Space to Distance handoff."""

from dataclasses import replace

import pytest

from ..adapters.blender_analysis_session import evaluate_domain_request, prepare_domain_revalidation_inputs
from ..adapters.bonsai_live import StructuralContext
from ..features.confirmed_analysis_scope import prepare_confirmed_analysis_scope
from ..features.evidence_geometry_selection import prepare_geometry
from ..features.scene_contract import AuthoredGroup
from .test_analysis_requests import _object
from .test_blender_analysis_session import confirmation, enclosed_scene


def route_scope(*, slab_bounds=(0, 0, -.1, 4, 4, .1), extras=(), outside=False, storey=None):
    """Confirm two small groups in a wall enclosure with one real slab under the room."""
    scene = enclosed_scene()
    world = {"project_global_id": "project", "ifc_source_identity": "room.ifc", "frame": "world",
             "source_sha256": "a" * 64}
    products = (
        _object("slab", slab_bounds, role="slab", source_class="IfcSlab", level_ref=storey),
        _object("chair", (.8, .8, .1, 1.2, 1.2, 1)),
        _object("table", (2.8, 2.8, .1, 3.2, 3.2, 1)),
        *extras,
    )
    if storey:
        scene = replace(scene, context=replace(scene.context, level_references=("ground", "upper")),
                        source_objects=tuple(replace(item, level_ref="ground") for item in scene.source_objects))
    scene = replace(scene, context=replace(scene.context, world_coordinate_system=world),
                    source_objects=scene.source_objects + tuple(source for source, _ in products),
                    geometries=scene.geometries + tuple(mesh for _, mesh in products),
                    authored_groups=(AuthoredGroup("A", None, ("chair",), "furniture_group"),
                                     AuthoredGroup("B", None, ("table",), "furniture_group")))
    if outside:
        other, mesh = _object("outside", (5, 5, .1, 6, 6, 1))
        scene = replace(scene, source_objects=(*scene.source_objects, other),
                        geometries=(*scene.geometries, mesh),
                        authored_groups=(*scene.authored_groups, AuthoredGroup(
                            "C", None, ("outside",), "furniture_group")))
    context = StructuralContext.from_plane(scene.context.analysis_plane)
    scene = replace(scene, context=replace(scene.context, analysis_plane=context.analysis_plane))
    scene, _ = prepare_geometry(scene)
    preview = evaluate_domain_request(scene, context=context, prior=None, action=None)
    current = evaluate_domain_request(scene, context=context, prior=preview, action=confirmation(preview)).to_dict()
    inputs = prepare_domain_revalidation_inputs(scene, context=context)
    return prepare_confirmed_analysis_scope(
        scene, domain_session=current, current_session_state=current["session_state"],
        current_source_revision=inputs["source_revision"], current_frame_id=inputs["frame_id"],
        frame_request=inputs["frame"], domain_scene=inputs["scene"],
        b2=inputs["b2"], b2_request=inputs["request"],
    )


def test_route_preparation_checks_only_the_selected_floor(monkeypatch):
    """Check lattice coverage, measured height and support identity without evaluating a metric."""
    from ..adapters.ifc_preflight_route import prepare_route
    from ..features import analysis_requests

    def forbidden(*args, **kwargs):
        """Fail if a preflight step attempts to publish any occupancy data."""
        pytest.fail("Free Space was started before the gate")

    monkeypatch.setattr(analysis_requests, "execute_analysis_request", forbidden)
    scope = route_scope()
    plan = prepare_route(scope, spacing_m=.5, support_id="slab")
    assert plan == prepare_route(scope, spacing_m=.5, support_id="ifc:slab")
    assert plan == prepare_route(scope, spacing_m=.5)
    assert plan.floor_offset_m == pytest.approx(.1)
    assert plan.request.occupancy_mode == "cell_center"
    assert plan.request.sampling.n_rows == plan.request.sampling.n_cols == 7
    assert plan.scene.context.capability_flags["evidence_geometry_selection"]
    with pytest.raises(ValueError, match="support"):
        prepare_route(scope, spacing_m=.5, support_id="chair")
    with pytest.raises(ValueError, match="support"):
        prepare_route(route_scope(slab_bounds=(20, 20, 0, 30, 30, .2)), spacing_m=.5)
    second = _object("slab2", (0, 0, -.1, 4, 4, .2), role="slab", source_class="IfcSlab")
    with pytest.raises(ValueError, match="support"):
        prepare_route(route_scope(extras=(second,)), spacing_m=.5)
    assert prepare_route(route_scope(storey="ground"), spacing_m=.5).support_id == "slab"
    with pytest.raises(ValueError, match="support"):
        prepare_route(route_scope(storey="upper"), spacing_m=.5, support_id="slab")


def test_exact_wire_cells_feed_path_and_reopen(tmp_path, monkeypatch):
    """Compute a real path from occupied wire values, then verify the same upstream on restart."""
    from ..adapters.ifc_preflight_route import prepare_route, run_checked_path, run_route
    from ..features import analysis_requests

    scope = route_scope(outside=True)
    plan = prepare_route(scope, spacing_m=.5)
    publication, bundle = run_route(plan, scope, cache_directory=tmp_path)
    assert not publication["cache_hit"]
    assert {group.group_id for group in bundle.groups} == {"A", "B"}
    sample = bundle.free_space_samples
    assert sample["result_ref"] == publication["raw_output"].source_envelopes[0].provenance["result_ref"]
    assert [row["cell_key"] for row in sample["cells"] if row["value"]] == [(1, 1), (5, 5)]

    def forbidden(*args, **kwargs):
        """The path, sight and warm consumers must never reclassify cells."""
        pytest.fail("unexpected second occupancy computation")

    monkeypatch.setattr(analysis_requests, "execute_analysis_request", forbidden)
    class Owner:
        """Expose the confirmed test transaction to the public current port."""

        def revalidate_current_scope(self):
            """Return the complete room and original member projections."""
            return scope

    options = dict(current_owner=Owner(), cache_directory=tmp_path)
    results = run_checked_path(plan, scope, publication, bundle, **options)
    assert set(results) == {"mean", "relative"}
    assert results["mean"].cache_status["model_currentness"] == "current"
    means = results["mean"].publication.processed_output.outputs
    assert len(means) == 2 and all(row.observation and row.observation > 0 for row in means)
    warm, repeated = run_route(plan, scope, cache_directory=tmp_path)
    assert warm["cache_hit"] and repeated == bundle
    reopened = run_checked_path(plan, scope, warm, repeated, **options)
    assert reopened["mean"].cache_hit and reopened["mean"].publication == results["mean"].publication
    cells = list(sample["cells"])
    cells[0] = {**cells[0], "value": True}
    edited = replace(bundle, free_space_samples={**sample, "cells": cells})
    with pytest.raises(ValueError, match="bundle differs"):
        run_checked_path(plan, scope, warm, edited, **options)
    with pytest.raises(ValueError, match="scope"):
        run_route(plan, route_scope(), cache_directory=tmp_path)
    with pytest.raises(ValueError, match="scope"):
        run_route(replace(plan, floor_offset_m=10), scope, cache_directory=tmp_path)
    with pytest.raises(ValueError, match="fresh"):
        run_checked_path(plan, scope, {**warm, "status": {"freshness": "stale"}}, repeated, **options)
