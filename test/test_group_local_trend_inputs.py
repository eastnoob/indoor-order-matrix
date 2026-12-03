"""Focused contracts for complete immutable original-group facts."""

from types import SimpleNamespace

from features import group_local_trend_inputs as inputs


def _metric_inputs():
    """Build accepted-scope geometry with the real trend producer and a non-world-Z up."""
    from dataclasses import replace
    from .test_trend_core_checkpoint_1a import _typed_scene
    from ..features.confirmed_analysis_scope import ConfirmedAnalysisScope
    from ..features.field_core import FieldQuery
    from ..features.group_local_trend_inputs import SelectedMemberAnalysis
    from ..features.group_trend_alignment_field import build_group_trend_alignment_envelopes_from_retained_facts
    from ..features.scene_contract import AnalysisPlane

    scene = _typed_scene(add_right_to_left_group=True)
    source_ids = {"left_table": "original-product", "right_table": "other-original"}
    plane = AnalysisPlane("fixture-up", (0, 0, 0), ((1, 0, 0), (0, 0, 1), (0, -1, 0)))
    geometries, selected = [], []
    substitutions = {"analysis-left-mesh": ("left_table", "analysis-left", 10., 2.),
                     "analysis-right-mesh": ("right_table", "analysis-right", 30., 4.)}
    for mesh in scene.geometries:
        converted = replace(mesh, vertices=tuple((x, -z, y) for x, y, z in mesh.vertices))
        if mesh.id in substitutions:
            member, substitute, elevation, height = substitutions[mesh.id]
            converted = replace(converted, vertices=tuple((x, -elevation - height * (index > 1), z)
                                                        for index, (x, _, z) in enumerate(converted.vertices)))
            selected.append(SelectedMemberAnalysis(member, substitute, (converted,), (), (), (f"rep:{member}",),
                                                   True, source_ids[member]))
        geometries.append(converted)
    scene = replace(scene, geometries=tuple(geometries), context=replace(scene.context, analysis_plane=plane),
                    source_objects=tuple(replace(item, source_id=source_ids.get(item.id, item.source_id))
                                         for item in scene.source_objects))
    scope = ConfirmedAnalysisScope(scene, scene, scene.analysis_domain, (), {"type": "Polygon", "coordinates": ()},
                                   (scene.authored_groups[0].id,), (), {}, {}, "fixture-scope", True, "computed")
    query = FieldQuery(frame="fixture", plane=plane, revision="current")
    envelopes = build_group_trend_alignment_envelopes_from_retained_facts(scene, query=query, input_fingerprint="input",
        source_fingerprint="source", recipe_fingerprint="recipe", algorithm_version="1", schema_version="1")
    return scope, query, envelopes, tuple(selected)


def test_group_facts_resolve_original_members_and_real_trend_channel():
    """An exact substitute's own height uses common up; Body centroid and axis center remain separate."""
    import json
    import pytest
    from ..features.group_local_trend_inputs import build_group_local_trend_facts

    scope, query, envelopes, selected = _metric_inputs()
    fact, = build_group_local_trend_facts(scope, trend_query=query, trend_envelopes=envelopes, selected_analysis=selected)
    assert fact.status == "computed", fact.failures
    assert fact.mean_own_height_m == 3.0
    assert fact.maximum_own_height_m == 4.0
    assert fact.union_centroid == pytest.approx((60., 50.))
    assert fact.axis_center == pytest.approx((50., 50.))
    assert fact.occupied_length_m == pytest.approx(60.)
    assert fact.envelope_length_m == pytest.approx(90.)
    assert fact.axis_projection_coverage == pytest.approx(2 / 3)
    assert fact.coverage["axis_lineage"]["content_fingerprint"]
    json.dumps(fact.to_dict(), allow_nan=False)


def test_noncurrent_or_incomplete_members_cannot_supply_axis_or_complete_height():
    """A stale query or failed exact member cannot provide complete trend-derived quantities."""
    from dataclasses import replace
    from ..features.group_local_trend_inputs import build_group_local_trend_facts

    scope, query, envelopes, selected = _metric_inputs()
    partial = replace(selected[1], complete=False, failures=({"reason": "analysis_part_failed", "source_part_ref": "bad"},))
    fact, = build_group_local_trend_facts(scope, trend_query=query, trend_envelopes=envelopes,
                                         selected_analysis=(selected[0], partial))
    assert fact.status == "partial"
    assert fact.mean_own_height_m is None
    assert fact.coverage["partial_mean_own_height_m"] == 3.0
    assert fact.union_centroid is not None
    assert fact.occupied_length_m is None
    assert {failure["reason"] for failure in fact.failures} >= {"analysis_part_failed", "trend_original_member_bindings_mismatch"}
    stale, = build_group_local_trend_facts(scope, trend_query=replace(query, revision="new"),
                                          trend_envelopes=envelopes, selected_analysis=selected)
    assert stale.overall_group_axis == {}
    assert stale.failures[-1]["reason"] == "missing_or_noncurrent_trend_envelope"


def test_axis_projection_coverage_preserves_gaps():
    """Separated projected components retain a gap-sensitive occupied/envelope ratio."""
    axis = {"angle": 0.0, "direction_status": "computed"}
    polygons = [
        inputs.Polygon(((0, 0), (1, 0), (1, 1), (0, 1))),
        inputs.Polygon(((3, 0), (4, 0), (4, 1), (3, 1))),
    ]
    assert inputs._axis_projection(polygons, axis) == (2.0, 4.0, 0.5)


def test_missing_referenced_geometry_is_explicit_and_not_complete(monkeypatch):
    """A missing projected Body part suppresses complete union and U/E/C."""
    from ..features import group_local_trend_inputs as metric_inputs

    scope, query, envelopes, selected = _metric_inputs()
    components = dict(metric_inputs._components(scope.metric_scene))
    components.pop("mesh_left")
    monkeypatch.setattr(metric_inputs, "_components", lambda _: components)
    fact, = metric_inputs.build_group_local_trend_facts(scope, trend_query=query, trend_envelopes=envelopes,
                                                       selected_analysis=selected)
    assert fact.status == "partial"
    assert fact.union_centroid is None
    assert fact.occupied_length_m is None
    assert fact.mean_own_height_m == 3.0
    assert any(item.get("geometry_ref") == "mesh_left" for item in fact.failures)


def test_exact_analysis_selection_preserves_all_items_and_partial_failure():
    """All selected representation items survive with source IDs and fail closed per member."""
    import numpy as np
    from adapters.ifc_local_trend_geometry import read_ifc_member_analysis
    from .test_group_form_scale_ifc import ForbiddenBody, fake_rep

    first = fake_rep(11, "Analysis")
    second = fake_rep(13, "Analysis")
    high = fake_rep(17, "Analysis").Items[0]
    high.Coordinates.CoordList = (*tuple((x + 20000, y, z) for x, y, z in high.Coordinates.CoordList), (1e9, 0, 0))
    second.Items.append(high)
    entity = SimpleNamespace(GlobalId="a", Representation=SimpleNamespace(Representations=(first, ForbiddenBody(), second)))
    placement = np.eye(4)
    placement[0, 3] = 42
    result = read_ifc_member_analysis(entity, member_id="ifc-object:a", substitute_id="sub:a", source_id="a",
                                      length_scale=.001, world_transform=placement)
    assert result.complete
    assert len(result.meshes) == 3
    assert result.meshes[-1].vertices[-1][0] == 62.0
    assert result.selected_refs == ("ifc-step:11", "ifc-step:13")
    # Up is world X here. Translation cancels, but the distant referenced part still extends the member.
    assert inputs._member_height(result, (1., 0., 0.)) == 24.0
    second.Items[0].is_a = lambda: "IfcMappedItem"
    partial = read_ifc_member_analysis(entity, member_id="ifc-object:a", substitute_id="sub:a", source_id="a",
                                       length_scale=.001, world_transform=placement)
    assert not partial.complete
    assert len(partial.meshes) == 2
    assert partial.parts[1]["source_part_ref"] == "ifc-step:1300"
    assert partial.parts[1]["status"] == "not_available"



def test_exact_selection_updates_only_originals_typed_trend_binding():
    """Exact source meshes become the existing target seen by the actual trend producer."""
    from dataclasses import replace
    from ..adapters.ifc_local_trend_geometry import bind_selected_member_analysis
    from ..features.group_local_trend_inputs import build_group_local_trend_facts
    from ..features.group_trend_alignment_field import build_group_trend_alignment_envelopes_from_retained_facts

    scope, query, _, selected = _metric_inputs()
    left, right = selected
    replacement = replace(left.meshes[0], id="exact:left:one")
    second = replace(left.meshes[0], id="exact:left:two")
    exact = replace(left, meshes=(replacement, second), selected_refs=("ifc-step:10", "ifc-step:20"))
    updated_scope = bind_selected_member_analysis(scope, (exact, right))
    assert updated_scope.original_scene is scope.original_scene
    assert updated_scope.analysis_domain is scope.analysis_domain
    assert updated_scope.content_fingerprint != scope.content_fingerprint
    scene = updated_scope.metric_scene
    original, target = (next(item for item in scene.source_objects if item.id == key)
                        for key in (left.member_id, left.substitute_id))
    assert original.geometry_refs == ("mesh_left",)
    assert target.geometry_refs == (replacement.id, second.id)
    assert target.provenance["exact_selected_representation_refs"] == ("ifc-step:10", "ifc-step:20")
    import pytest
    with pytest.raises(ValueError, match="admitted original member"):
        bind_selected_member_analysis(scope, (replace(exact, member_id="outside"),))
    envelopes = build_group_trend_alignment_envelopes_from_retained_facts(scene, query=query, input_fingerprint="input",
        source_fingerprint="source", recipe_fingerprint="recipe", algorithm_version="1", schema_version="1")
    fact, = build_group_local_trend_facts(updated_scope, trend_query=query, trend_envelopes=envelopes,
                                         selected_analysis=(exact, right))
    assert fact.status == "computed", fact.failures
    assert fact.mean_own_height_m == 3.0


def test_rejected_exact_selection_cannot_supply_complete_member_height():
    """A complete selection tied to different mesh content remains per-member audit only."""
    from dataclasses import replace
    from ..features.group_local_trend_inputs import build_group_local_trend_facts

    scope, query, envelopes, selected = _metric_inputs()
    left, right = selected
    altered = replace(left.meshes[0], vertices=tuple((x, y * 2, z) for x, y, z in left.meshes[0].vertices))
    mismatched = replace(left, meshes=(altered,))
    fact, = build_group_local_trend_facts(scope, trend_query=query, trend_envelopes=envelopes,
                                         selected_analysis=(mismatched, right))
    assert fact.mean_own_height_m is None
    assert fact.maximum_own_height_m is None
    assert not fact.coverage["mean_is_complete"]
    assert fact.coverage["partial_mean_own_height_m"] == 4.0
    assert fact.coverage["member_analysis"][left.member_id]["observed_own_height_m"] == 4.0
    assert not fact.coverage["member_analysis"][left.member_id]["matches_bound_trend_meshes"]


def test_analysis_from_another_ifc_owner_cannot_be_installed():
    """Matching member and substitute labels cannot attach another IFC product's Analysis."""
    from dataclasses import replace
    import numpy as np
    import pytest
    from ..adapters.ifc_local_trend_geometry import bind_selected_member_analysis, read_ifc_member_analysis
    from ..features.group_local_trend_inputs import build_group_local_trend_facts
    from .test_group_form_scale_ifc import fake_rep

    scope, query, envelopes, selected = _metric_inputs()
    left, right = selected
    rep = fake_rep(917, "Analysis")
    item = rep.Items[0]
    item.Coordinates.CoordList = tuple((x, 40 * y, z) for x, y, z in item.Coordinates.CoordList)
    entity = SimpleNamespace(GlobalId="foreign-product", Representation=SimpleNamespace(Representations=(rep,)))
    foreign = read_ifc_member_analysis(entity, member_id=left.member_id, substitute_id=left.substitute_id,
                                      source_id=entity.GlobalId, length_scale=1., world_transform=np.eye(4))
    assert foreign.complete
    with pytest.raises(ValueError, match="admitted original IFC owner"):
        bind_selected_member_analysis(scope, (foreign, right))
    with pytest.raises(ValueError, match="original IFC product"):
        read_ifc_member_analysis(SimpleNamespace(Representation=entity.Representation), member_id=left.member_id,
                                 substitute_id=left.substitute_id, source_id=left.source_id,
                                 length_scale=1., world_transform=np.eye(4))
    # Even without using the binding helper, matching metric bytes do not
    # make a differently owned selection usable by group facts.
    wrong_owner = replace(left, source_id=foreign.source_id)
    fact, = build_group_local_trend_facts(scope, trend_query=query, trend_envelopes=envelopes,
                                         selected_analysis=(wrong_owner, right))
    assert fact.status == "partial"
    assert fact.mean_own_height_m is None
    assert not fact.overall_group_axis
    assert any(failure["reason"] == "exact_analysis_original_owner_mismatch" for failure in fact.failures)
