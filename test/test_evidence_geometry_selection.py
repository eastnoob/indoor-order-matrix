"""Check the selected original or substitute at the point of measurement."""

from dataclasses import replace

import pytest

from ..features.analysis_requests import GeometryQuery, execute_analysis_request, semantic_cache_key
from ..features.analysis_substitute_discovery import resolve_source_representation
from ..features.evidence_geometry_selection import geometry_choice, prepare_geometry
from ..features.group_self_description import describe_group_trends
from ..features.neutral_scene_views import analysis_scene_view
from ..features.scene_contract import AuthoredGroup
from .test_analysis_requests import _binding, _object, _request, _scene


def trend_binding(target):
    """Build a typed declaration on the original chair."""
    return {"source_object_id": "chair", "substitute_id": target, "consumer": "trend",
            "substitute_kind": "MassPatch", "analysis_role": "analysis_geometry_substitute",
            "representation_identifier": "Analysis", "provenance": {"representation_identifier": "Analysis"}}


def _member_scene(*, bindings=None, owner="ifc:chair", vertical=False):
    """Contrast the horizontal Body and vertical-in-plan Analysis of one product."""
    declared = {**trend_binding("patch"), "source_object_id": "chair",
                "provenance": {"source_global_id": owner, "representation_identifier": "Analysis",
                               "geometry_refs": ("mesh:patch",), "world_transform_applied": True}}
    member = _object("chair", (0, 0, 0, 3, 1, 2),
                     factual_properties={"OM_FunctionSubstitutes": [declared] if bindings is None else bindings})
    patch, mesh = _object("patch", (1, 0, 0, 2, 3, 6), role="analysis_substitute",
                          provenance={"representation_identifier": "Analysis"})
    if vertical:
        mesh = replace(mesh, vertices=((1, 0, 0), (1, 1, 0), (1, 1, 2)), triangle_indices=((0, 1, 2),))
    group = AuthoredGroup("g", None, ("chair",), "furniture_group")
    return replace(_scene(member, (patch, mesh)), authored_groups=(group,))


def _row(items, rule, member):
    """Identify a single decision for one intended use and original."""
    result, = [item for item in items if item.rule == rule and member in item.objects]
    return result


@pytest.mark.parametrize("changes,level,kind,angle", [
    ({}, "green", "Analysis", 90.),
    ({"bindings": []}, "yellow", "Body", 0.),
    ({"owner": "foreign"}, "yellow", "Body", 0.),
    ({"bindings": [trend_binding("lost")]}, "yellow", "Body", 0.),
    ({"bindings": [trend_binding("patch"), trend_binding("patch")]}, "yellow", "Body", 0.),
    ({"vertical": True}, "yellow", "Body", 0.),
])
def test_trend_uses_selected_projection(changes, level, kind, angle):
    """The PCA direction and member audit must agree with the preflight decision."""
    original = _member_scene(**changes)
    scene, rows = prepare_geometry(original)
    choice = geometry_choice(scene, "chair", "trend")
    assert choice.representation == kind
    assert _row(rows, "trend_geometry", "chair").level == level
    assert _row(rows, "occupancy", "chair").level == "green"
    assert geometry_choice(scene, "chair", "physical_occupancy").representation == "Body"
    assert geometry_choice(original, "chair", "trend") is None
    group, = describe_group_trends(scene)["group_geometry"]
    descriptors = group["trend_descriptors"]
    assert descriptors["overall_group_axis"]["angle"] == pytest.approx(angle)
    audit, = descriptors["member_bindings"]
    assert audit["geometry_choice"]["representation"] == kind
    assert audit["selected_substitute_id"] == ("patch" if kind == "Analysis" else None)
    assert audit["original_source_id"] == "chair"
    if level == "yellow":
        assert audit["rejection_diagnostics"]


@pytest.mark.parametrize("operation", ["trend", "physical_occupancy"])
@pytest.mark.parametrize("conflict", ["tag", "global_id"])
def test_owner_tag_is_unique_across_the_full_inventory(operation, conflict):
    """A competing source outside the eventual metric roster still invalidates an alias."""
    original = _member_scene()
    chair, patch = original.source_objects
    declared = "ifc:other" if conflict == "global_id" else "shared-tag"
    chair = replace(chair, provenance={"tag": declared})
    if operation == "trend":
        # The in-product synthetic Analysis record carries the same Tag as its
        # one real owner and cannot itself create another native occurrence.
        patch = replace(patch, source_id="ifc:chair:analysis", provenance={**patch.provenance, "tag": declared},
                        factual_properties={"OM_AnalysisRepresentation": {"OM_SourceGlobalId": declared}})
    else:
        binding = {**_binding("chair"), "substitute_id": patch.id}
        chair = replace(chair, factual_properties={"OM_FunctionSubstitutes": (binding,)})
        patch = replace(patch, provenance={"representation_identifier": "GeneratedProxy"},
                        factual_properties={"OM_PhysicalOccupancy": {"represented_source_ids": ("chair",)},
                                            "OM_AnalysisProxy": {"OM_SourceGlobalId": declared}})
    single = replace(original, source_objects=(chair, patch))
    valid, _ = prepare_geometry(single)
    assert geometry_choice(valid, "chair", operation).selected_source == "patch"
    other, mesh = _object("other", (6, 6, 0, 7, 7, 1), provenance={"tag": "shared-tag"})
    changed = replace(valid, source_objects=(*valid.source_objects, other), geometries=(*valid.geometries, mesh))
    assert resolve_source_representation(changed, "chair", operation)["status"] == "unresolved"
    checked, rows = prepare_geometry(changed)
    rule = "trend_geometry" if operation == "trend" else "occupancy"
    assert _row(rows, rule, "chair").level == "yellow"
    # Revalidating a filtered metric scene must not restore the rejected alias.
    filtered = replace(checked, source_objects=checked.source_objects[:-1], geometries=single.geometries)
    assert resolve_source_representation(filtered, "chair", operation)["selected_source"] == "chair"


def _shared(*, broken=False, missing=False, reverse_only=False):
    """Use separated originals and a shared proxy with a disjoint footprint."""
    objects = []
    for member, x in (("A", 0), ("B", 3)):
        bindings = [] if reverse_only and member == "B" else [_binding(member)]
        objects.append(_object(member, (x, 0, 0, x + 1, 1, 2),
                               factual_properties={"OM_FunctionSubstitutes": bindings}))
    proxy, mesh = _object("proxy", (1, 1, 0, 3, 3, 3), role="analysis_substitute",
                          factual_properties={"OM_PhysicalOccupancy": {"represented_source_ids": ("A", "B")}},
                          provenance={"representation_identifier": "GeneratedProxy"})
    if broken:
        mesh = replace(mesh, units="mm")
    scene = _scene(*objects, (proxy, mesh))
    if missing:
        scene = replace(scene, geometries=tuple(item for item in scene.geometries if item.id != "mesh:B"))
    return scene


@pytest.mark.parametrize("claim", [{"OM_ProxyKind": "Body"}, {"OM_AnalysisRole": "render_only"}])
def test_proxy_claim_must_qualify_for_occupancy(claim):
    """Invalid authored proxy claims override a generated function binding for the whole set."""
    scene = _shared()
    target = scene.source_objects[-1]
    target = replace(target, factual_properties={**target.factual_properties, "OM_AnalysisProxy": claim})
    prepared, rows = prepare_geometry(replace(scene, source_objects=(*scene.source_objects[:-1], target)))
    assert _row(rows, "occupancy", "A").level == "yellow"
    assert {item["id"] for item in analysis_scene_view(prepared)["physical_occupancy"]} == {"A", "B"}


@pytest.mark.parametrize("changes,expected", [
    ({}, {"proxy"}), ({"broken": True}, {"A", "B"}), ({"reverse_only": True}, {"A", "B"}),
])
def test_shared_occupancy_is_all_or_nothing(changes, expected):
    """The ordinary view and actual request must construct the same selected mass."""
    original = _shared(**changes)
    prepared, rows = prepare_geometry(original)
    for member in ("A", "B"):
        assert _row(rows, "occupancy", member).level == ("yellow" if changes else "green")
    assert {item["id"] for item in analysis_scene_view(prepared)["physical_occupancy"]} == expected
    request = _request(prepared)
    run = execute_analysis_request(prepared, request)
    assert run.field.evaluate((0, 0), run.query).value is bool(changes)
    assert run.field.evaluate((1, 1), run.query).value is not bool(changes)
    assert semantic_cache_key(prepared, request) != semantic_cache_key(original, request)


def test_partial_shared_failure_suppresses_entire_set():
    """Never count a single recovered owner when the other lacks a usable Body."""
    prepared, rows = prepare_geometry(_shared(broken=True, missing=True))
    for member in ("A", "B"):
        assert _row(rows, "occupancy", member).level == "red"
    assert not analysis_scene_view(prepared)["physical_occupancy"]
    assert set(analysis_scene_view(prepared)["_analysis_view"]["physical_occupancy_unresolved_source_ids"]) == {"A", "B"}


def test_changed_coverage_invalidates_prepared_geometry():
    """A proxy cannot silently include a new owner after qualification."""
    scene, _ = prepare_geometry(_shared())
    proxy = replace(scene.source_objects[-1], factual_properties={"OM_PhysicalOccupancy": {
        "represented_source_ids": ("A", "B", "foreign")}})
    changed = replace(scene, source_objects=(*scene.source_objects[:-1], proxy))
    assert resolve_source_representation(changed, "A", "free_space")["status"] == "unresolved"
    _, rows = prepare_geometry(changed)
    assert _row(rows, "occupancy", "A").level == "red"


def test_unqualified_section_uses_complete_originals():
    """A valid projection does not establish the closed section needed by this query."""
    scene = _shared()
    mesh = replace(scene.geometries[-1], is_closed=False, is_manifold=False,
                   triangle_indices=scene.geometries[-1].triangle_indices[:1])
    scene = replace(scene, geometries=(*scene.geometries[:-1], mesh))
    prepared, rows = prepare_geometry(scene, query={"frame": "world_xy", "units": "m", "world_z_m": 1.})
    assert _row(rows, "occupancy", "A").level == "yellow"
    request = _request(prepared, geometry_query=GeometryQuery("exact_world_xy_section", world_z_m=1.))
    run = execute_analysis_request(prepared, request)
    assert run.field.evaluate((0, 0), run.query).value is True
    assert run.field.evaluate((1, 1), run.query).value is False


@pytest.mark.parametrize("vertical,height", [(True, 2.), (False, 6.)])
def test_local_trend_uses_prepared_member_height(vertical, height):
    """Compute body support and the selected height with a real Trend publication."""
    from ..features.confirmed_analysis_scope import ConfirmedAnalysisScope
    from ..features.field_core import FieldQuery
    from ..features.group_local_trend_inputs import build_group_local_trend_facts, prepared_member_selections
    from ..features.group_trend_alignment_field import build_group_trend_alignment_envelopes_from_retained_facts

    scene, _ = prepare_geometry(_member_scene(vertical=vertical))
    scope = ConfirmedAnalysisScope(scene, scene, scene.analysis_domain, (), {"type": "Polygon", "coordinates": ()},
                                   ("g",), (), {}, {}, "fixture-scope", True, "computed")
    query = FieldQuery(frame="world", plane=scene.context.analysis_plane)
    envelopes = build_group_trend_alignment_envelopes_from_retained_facts(
        scene, query=query, input_fingerprint="input", source_fingerprint="source",
        recipe_fingerprint="recipe", algorithm_version="1", schema_version="1")
    selected = prepared_member_selections(scope)
    fact, = build_group_local_trend_facts(scope, trend_query=query, trend_envelopes=envelopes,
                                         selected_analysis=selected)
    assert fact.status == "computed", fact.failures
    assert fact.mean_own_height_m == height
    assert fact.union_centroid == pytest.approx((1.5, .5))
    assert fact.coverage["member_analysis"]["chair"]["representation"] == ("Body" if vertical else "Analysis")
