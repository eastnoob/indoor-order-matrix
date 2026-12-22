"""Check actual current publications for model-size multiplication and stale joins."""

from dataclasses import replace
import json

import pytest

from ..features import current_scope_entry as entry
from ..features import group_axis_potential_field as axis
from ..features import group_distance_output_ports as ports
from ..features import group_form_scale_evidence_package as form
from ..features import group_geometry_relation_field as audit
from ..features import group_grid_alignment_evidence_package as grid
from ..features import group_local_trend_evidence_package as local
from ..features import group_trend_alignment_evidence_package as trend
from ..features import scene_grid_relation_evidence_package as scene_grid
from ..features.field_core import FieldQuery, _json_value, serialize_evidence_package_output
from ..features.group_form_scale import FormScaleRecipe
from .test_confirmed_analysis_scope import _mesh
from .test_group_current_scope_gate import _grid_owner, _options, synthetic_frame_inputs
from .test_group_axis_current_owner import _owner


def _inspect(value):
    """Inspect the actual JSON representation, including nested upstream records."""
    if isinstance(value, list):
        return sum(_inspect(item) for item in value)
    if not isinstance(value, dict):
        return 0
    assert "metric_scene" not in value and "admissions" not in value
    if value.get("schema") == "current-complete-original-scope/3":
        entry.validate_scope_reference(value)
        return 1
    return sum(_inspect(item) for item in value.values())


def test_current_group_and_nested_outputs_reference_the_owner(synthetic_frame_inputs, tmp_path):
    """All active output paths share bounded references, even inside the upstream Grid view."""
    owner = _grid_owner(synthetic_frame_inputs)
    meshes = {"touch-mesh": _mesh("touch-mesh", 1, 3, 3, 4), "outside-mesh": _mesh("outside-mesh", 5, 6, 7, 7)}
    owner.scene = replace(owner.scene, geometries=tuple(meshes.get(m.id, m) for m in owner.scene.geometries))
    owner.prepare_form_scale_qualification = lambda scope: {}
    query = FieldQuery(frame="world", plane=owner.scene.context.analysis_plane)
    common = dict(current_owner=owner)
    pairs = audit.build_group_geometry_relation_envelopes(**common, **_options(owner))
    assert len(pairs) == 3
    assert _inspect(_json_value(pairs)) == 3
    directions = trend.run_group_trend_alignment_package(**common, cache_directory=tmp_path)
    assert _inspect(_json_value(directions["envelopes"])) == 3
    grid_result = grid.run_group_grid_alignment_package(**common, query=query, cache_path=tmp_path / "grid.json")
    scene = scene_grid.run_scene_grid_relation_package(
        grid_result, **common, scene_id="fixture", grid_options={"query": query}, cache_path=tmp_path / "scene.json")
    shape = form.run_group_form_scale_package(
        **common, up=(0., 0., 1.), recipe=FormScaleRecipe(4, 1, 0, 1e-8, 1e-8, 100, 1e-8, 1e-8),
        parameter_sources={spec.name: "test:explicit" for spec in form.PARAMETER_SCHEMA.specs},
        query=replace(query, plane=query.plane.to_dict()), cache_path=tmp_path / "form.json", version="7")
    potential = axis.run_group_axis_potential_package(**common, analysis_context=owner.scene.context)
    for result in (grid_result, scene, shape, potential):
        assert _inspect(serialize_evidence_package_output(result["raw_output"])) > 0
        assert result["confirmed_scope"] == pairs[0].provenance["confirmed_scope"]


def test_geometry_outside_the_calculation_is_bound_but_not_copied():
    """Even unused vertices must invalidate the reference without changing payload size."""
    owner = _owner(third=True)
    scope = owner.revalidate_current_scope()
    scene = scope.metric_scene
    mesh = scene.geometries[0]
    dense = replace(mesh, vertices=mesh.vertices + ((12., 34., 56.),) * 2000)
    variant = replace(scope, metric_scene=replace(scene, geometries=(dense, *scene.geometries[1:])))
    first, second = (entry.current_distance_bundle(item) for item in (scope, variant))
    assert first.groups == second.groups
    assert first.publication_scope != second.publication_scope
    assert _inspect(_json_value(first.publication_scope)) == 1
    assert len(json.dumps(_json_value(first.publication_scope))) == len(json.dumps(_json_value(second.publication_scope)))
    params = ports.owner.build_group_distance_parameter_snapshot(first)
    assert ports.euclidean_port_contract(first, parameters=params) != ports.euclidean_port_contract(second, parameters=params)
    assert entry.resolve_scope_reference(first.publication_scope, current_owner=owner).metric_scene == scene
    with pytest.raises(ValueError, match="scope"):
        entry.resolve_scope_reference(second.publication_scope, current_owner=owner)


def test_scope_join_refuses_missing_data_and_reused_labels():
    """An unchanged opaque label cannot authorize modified model, admission or consent data."""
    scope = _owner(third=True).revalidate_current_scope()
    ref = entry.scope_reference(scope)
    for variant in (
        replace(scope, binding={**scope.binding, "session_revision": 99}),
        replace(scope, admitted_group_ids=()),
        replace(scope, scope_polygon={}),
        replace(scope, domain_geometries=scope.metric_scene.geometries),
        replace(scope, analysis_domain=replace(scope.analysis_domain, id="other")),
        replace(scope, session_state={}),
        replace(scope, complete=not scope.complete),
        replace(scope, status="unconfirmed"),
        replace(scope, group_admissions=scope.group_admissions[:-1]),
        replace(scope, original_scene=replace(scope.original_scene, geometries=scope.original_scene.geometries[::-1])),
    ):
        assert entry.scope_reference(variant) != ref
    for wrong in ({}, {**ref, "schema": "unknown"}, {**ref, "extra": {}},
                  {**ref, "metric_scene_fingerprint": "x"}, {**ref, "fingerprint": "a" * 10000}):
        with pytest.raises(ValueError):
            entry.validate_scope_reference(wrong)
    opaque = entry.scope_reference(replace(scope, content_fingerprint="long" * 10000))
    assert len(opaque["fingerprint"]) == 64 and opaque != ref


def test_local_trend_rejects_owner_only_reference_before_publication():
    """Saved Local Trend must retain an independently readable binding, even for custom owners."""
    owner = _owner()
    scope = owner.revalidate_current_scope()
    inputs = owner.prepare_local_trend_inputs(scope)
    first, *others = inputs.trend_envelopes
    changed = replace(first, provenance={**first.provenance, "confirmed_scope": entry.scope_reference(scope)})
    with pytest.raises(ValueError, match="compact_scope=True"):
        local._authenticate(scope, replace(inputs, trend_envelopes=(changed, *others)))


def test_reobserving_same_domain_reuses_evidence_without_reusing_consent():
    """Two valid confirmations can have different audit times but identical effective state."""
    owner = _owner(third=True)
    first = owner.revalidate_current_scope()
    state = _json_value(first.session_state)
    action = state["events"][0]["action"]
    action.update(action_id="another-confirmation", time="2026-12-03T00:00:00Z")
    owner.scope_arguments.update(current_session_state=state,
                                 domain_session={**owner.scope_arguments["domain_session"], "session_state": state})
    second = entry.resolve_scope_reference(entry.scope_reference(first), current_owner=owner)
    assert first.session_state != second.session_state
    assert second.session_state["events"][0]["action"]["action_id"] == "another-confirmation"
    for change in ({"invalidated": True}, {"revision": 2}, {"conflict": True}):
        changed = replace(second, session_state={**second.session_state, **change})
        assert entry.scope_reference(changed) != entry.scope_reference(first)
