from __future__ import annotations

from dataclasses import replace
import json
from math import nextafter, pi
from pathlib import Path

import pytest

from ..features.group_self_description import describe_group_relations
from ..features.affordance.models import Rect
from ..features.scene_contract import AuthoredGroup, SourceObject, UncertaintyRecord
from ..features.neutral_scene_views import analysis_scene_view
from ..adapters.svg_scene import load_svg_neutral_scene
from .test_neutral_scene_analysis_regression import _neutral_scene


def _component(left: float, bottom: float, right: float, top: float, *, holes=()):
    """Return one explicit projected polygon component for a legacy scene."""
    return {
        "exterior": ((left, bottom), (right, bottom), (right, top), (left, top)),
        "holes": tuple(holes),
    }


def _legacy_scene(*, domain=True, objects=None):
    """Build a compact legacy planar scene with explicit group markers."""
    return {
        "source": "test:group-self-description",
        "settings": {
            "geometry_tolerance": 1e-6,
            "topology_tolerance": 1e-6,
            "analysis_plane": "xy",
            "analysis_length_unit": "m",
        },
        "analysis_domain": {"id": "room-domain", "geometry_refs": ("domain",)}
        if domain
        else None,
        "objects": objects
        if objects is not None
        else [
            {
                "id": "member-a",
                "role": "furniture",
                "furniture_group": "group-a",
                "geometry_components": [_component(0.0, 0.0, 2.0, 2.0)],
                "metadata": {"type": "table"},
                "_source_geometry_refs": ["mesh-a"],
            },
            {
                "id": "member-b",
                "role": "furniture",
                "metadata": {"furniture-group": "group-b", "type": "table"},
                "geometry_components": [_component(2.0, 0.0, 4.0, 2.0)],
                "_source_geometry_refs": ["mesh-b"],
            },
            {
                "id": "ordinary-group-member",
                "role": "furniture",
                "group_refs": ["ordinary-group"],
                "group": "ordinary-group",
                "geometry_components": [_component(8.0, 0.0, 10.0, 2.0)],
                "_source_geometry_refs": ["mesh-context"],
            },
            {
                "id": "slanted-wall",
                "role": "wall",
                "geometry_components": [_component(5.0, 0.0, 5.5, 4.0)],
                "_source_geometry_refs": ["mesh-wall"],
            },
        ],
        "channel_evidence": {},
        "boundaries": [],
        "boundary_facts": [],
        "physical_occupancy": [],
        "walk_blockers": [],
        "visibility_blockers": [],
    }


def test_exact_furniture_group_marker_is_eligible_and_candidate_is_deferred():
    """Only explicit furniture groups become nodes and candidate synthesis stays deferred."""
    result = describe_group_relations(_legacy_scene())

    assert result["schema"] == "group-self-description-evidence/v1"
    assert [item["eligible_group_id"] for item in result["eligibility"]] == [
        "group-a",
        "group-b",
    ]
    assert "ordinary-group" not in {
        item["eligible_group_id"] for item in result["eligibility"]
    }
    assert result["candidate_view_status"] == "deferred"
    assert result["candidate_views"] is None
    assert "slanted-wall" in result["space_observations"]["context_references"]


def test_neutral_scene_ordinary_authored_group_is_excluded():
    """A generic authored group remains context even when its member is furniture."""
    scene = _neutral_scene()
    scene = replace(
        scene,
        authored_groups=(
            AuthoredGroup(
                id="ordinary-authored-group",
                source_id=None,
                member_refs=("left_table",),
                group_role="logical_group",
            ),
            scene.authored_groups[1],
        ),
    )

    result = describe_group_relations(scene)

    assert [item["eligible_group_id"] for item in result["eligibility"]] == [
        "group_right"
    ]
    assert "left_table" in result["eligibility"][0]["excluded_context_object_ids"]


def test_neutral_group_description_keeps_inventory_edges_and_deduplicates_geometry():
    """Expose source audit while computing shared memberships only once per group."""
    scene = _neutral_scene()
    scene = replace(
        scene,
        authored_groups=(
            AuthoredGroup("empty", "ifc-empty", (), "furniture_group"),
            AuthoredGroup("left-duplicate", "ifc-left", ("left_table", "left_table"), "furniture_group"),
            AuthoredGroup("shared", "ifc-shared", ("left_table", "right_table"), "furniture_group"),
            AuthoredGroup("generic", "ifc-generic", ("left_table", "right_table"), "logical_group"),
        ),
    )

    result = describe_group_relations(scene)

    inventory = result["input_inventory"]
    assert inventory["member_group_ids"]["left_table"] == ["left-duplicate", "shared"]
    assert inventory["excluded_groups"][0]["reason"] == "empty_group"
    assert inventory["excluded_groups"][1]["reason"] == "non_furniture_group_role"
    assert inventory["input_audit"][0]["group_id"] == "empty"
    assert inventory["input_audit"][1]["duplicate_refs"] == ["left_table"]
    assert [item["eligible_group_id"] for item in result["eligibility"]] == [
        "left-duplicate",
        "shared",
    ]
    geometry = {item["target_id"]: item for item in result["group_geometry"]}
    assert geometry["left-duplicate"]["support_area"] == geometry["shared"]["member_geometry"][0]["area"]
    assert geometry["left-duplicate"]["geometry_completeness"] == {
        "usable_members": 1,
        "declared_members": 1,
    }


def test_neutral_eligibility_preserves_input_status_separately_from_geometry_status():
    """Keep authored reference completeness distinct from computed geometry state."""
    scene = _neutral_scene()
    scene = replace(
        scene,
        authored_groups=(
            replace(
                scene.authored_groups[0],
                id="partial-group",
                member_refs=("left_table", "missing-member"),
            ),
            replace(
                scene.authored_groups[1],
                id="invalid-group",
                member_refs=("missing-member",),
            ),
        ),
    )

    result = describe_group_relations(scene)

    eligibility = {item["eligible_group_id"]: item for item in result["eligibility"]}
    geometry = {item["target_id"]: item for item in result["group_geometry"]}
    assert eligibility["partial-group"]["input_completeness_status"] == "partial"
    assert eligibility["partial-group"]["completeness_status"] == "partial"
    assert eligibility["invalid-group"]["input_completeness_status"] == "invalid"
    assert eligibility["invalid-group"]["completeness_status"] == "invalid"
    assert geometry["partial-group"]["geometry_status"] == "invalid"
    assert geometry["invalid-group"]["geometry_status"] == "invalid"


def test_empty_authored_furniture_group_stays_in_audit_not_eligibility():
    """Empty authored groups remain auditable without becoming analysis nodes."""
    scene = _neutral_scene()
    scene = replace(
        scene,
        authored_groups=(AuthoredGroup("empty", "ifc-empty", (), "furniture_group"),),
    )

    result = describe_group_relations(scene)

    assert result["input_inventory"]["authored_groups"][0]["completeness_status"] == "empty_group"
    assert result["input_inventory"]["input_audit"][0]["group_id"] == "empty"
    assert result["eligibility"] == []
    assert result["group_geometry"] == []
    assert result["candidate_views"] is None


def test_representative_geometry_is_additive_and_area_weighted():
    """Additive area and area-weighted moments stay separate from deferred union evidence."""
    objects = [
        {
            "id": "a1",
            "role": "furniture",
            "furniture_group": "group-a",
            "geometry_components": [_component(0.0, 0.0, 2.0, 2.0)],
            "_source_geometry_refs": ["mesh-a1"],
        },
        {
            "id": "a2",
            "role": "furniture",
            "metadata": {"furniture-group": "group-a"},
            "geometry_components": [_component(4.0, 0.0, 6.0, 2.0)],
            "_source_geometry_refs": ["mesh-a2"],
        },
    ]

    geometry = describe_group_relations(
        _legacy_scene(objects=objects)
    )["group_geometry"][0]

    assert geometry["support_area"] == pytest.approx(8.0)
    assert geometry["center"] == pytest.approx((3.0, 1.0))
    assert geometry["within_member_covariance"][0][0] == pytest.approx(1.0 / 3.0)
    assert geometry["between_member_covariance"][0][0] == pytest.approx(4.0)
    assert geometry["covariance"][0][0] == pytest.approx(13.0 / 3.0)
    assert geometry["overlap_area"] is None
    assert geometry["union_area_status"] == "deferred"
    assert geometry["aggregation_status"] == "deferred"
    assert geometry["strength"] is None
    assert geometry["strength_status"] == "deferred"


def test_geometry_status_preserves_holes_invalid_and_missing_geometry():
    """Valid holes remain usable while missing members stay explicitly partial."""
    objects = [
        {
            "id": "hole-member",
            "role": "furniture",
            "furniture_group": "group-holes",
            "geometry_components": [
                _component(
                    0.0,
                    0.0,
                    4.0,
                    4.0,
                    holes=(((1.0, 1.0), (3.0, 1.0), (3.0, 3.0), (1.0, 3.0)),),
                )
            ],
            "_source_geometry_refs": ["mesh-hole"],
        },
        {
            "id": "missing-member",
            "role": "furniture",
            "metadata": {"furniture-group": "group-holes"},
            "geometry_components": [],
            "_source_geometry_refs": [],
        },
    ]

    geometry = describe_group_relations(
        _legacy_scene(objects=objects)
    )["group_geometry"][0]

    assert geometry["geometry_status"] == "partial"
    assert geometry["member_geometry"][0]["area"] == pytest.approx(12.0)
    assert {item["reason"] for item in geometry["excluded_member_reasons"]} == {"missing_geometry"}
    assert all(item["status"] != "missing" for item in geometry["excluded_member_reasons"])


def test_pair_observations_keep_contact_overlap_and_normalized_gap_separate():
    """Pair records preserve member witnesses without manufacturing a membership edge."""
    result = describe_group_relations(_legacy_scene())
    pair = result["group_relations"][0]

    assert pair["group_a"] == "group-a"
    assert pair["group_b"] == "group-b"
    assert pair["aggregation_status"] == "deferred"
    assert pair["raw_boundary_gap"] is None
    assert pair["contact"] is None
    assert pair["overlap"] is None
    assert pair["formal_membership_edge"] is None
    observation = pair["member_pair_observations"][0]
    assert observation["raw_boundary_gap"] == pytest.approx(0.0)
    assert observation["normalized_boundary_gap"] == pytest.approx(0.0)
    assert observation["contact"] is True
    assert observation["overlap"] is False
    assert observation["witness"]


def test_domain_missing_propagates_not_available_without_zero_fill():
    """Domain-dependent space channels remain unavailable when no domain is authored."""
    space = describe_group_relations(_legacy_scene(domain=False))["space_observations"]

    assert space["domain_status"] == "not_available"
    assert space["free_space"]["status"] == "not_available"
    assert space["connectivity"]["status"] == "not_available"
    assert space["bottleneck_profile"]["status"] == "not_available"
    assert space["free_space"].get("value") is None


def test_domain_presence_does_not_claim_unimplemented_space_measurements():
    """Keep an authored domain separate from deferred space-field computation."""
    space = describe_group_relations(_legacy_scene(domain=True))["space_observations"]

    assert space["domain_status"] == "computed"
    assert space["free_space"]["status"] == "not_available"
    assert space["connectivity"]["status"] == "not_available"
    assert space["bottleneck_profile"]["status"] == "not_available"


def test_b2_boundary_diagnostics_stay_private_to_neutral_scene_view():
    """Private B2 evidence does not leak into the public group description."""
    scene = _neutral_scene()
    private_view = analysis_scene_view(scene)
    diagnostics = private_view["_analysis_view"].get("b2_boundary_diagnostics")
    result = describe_group_relations(scene)
    public_json = json.dumps(result, allow_nan=False)

    assert diagnostics is not None
    assert "_analysis_view" not in public_json
    assert "b2_boundary_diagnostics" not in public_json
    assert result["space_observations"]["free_space"]["status"] == "not_available"
    assert result["space_observations"]["connectivity"]["status"] == "not_available"
    assert result["space_observations"]["bottleneck_profile"]["status"] == "not_available"


def _member(member_id, components, *, group="group-a", **fields):
    """Build explicit member input without manufacturing a geometry fallback."""
    return {
        "id": member_id,
        "furniture_group": group,
        "geometry_components": components,
        "_source_geometry_refs": [f"mesh-{member_id}"],
        **fields,
    }


def test_unequal_member_areas_weight_center_and_all_covariance_entries():
    """Catch count weighting and omission of the off-diagonal between-member term."""
    objects = [
        _member("small", [_component(0, 0, 2, 2)]),
        _member("large", [_component(4, 2, 8, 4)]),
    ]
    geometry = describe_group_relations(_legacy_scene(objects=objects))["group_geometry"][0]

    # The 4:8 area ratio makes both centroid offsets contribute to xy covariance.
    assert geometry["geometry_status"] == "computed"
    assert geometry["support_area"] == pytest.approx(12)
    assert geometry["center"] == pytest.approx((13 / 3, 7 / 3))
    assert geometry["within_member_covariance"][0] == pytest.approx((1, 0))
    assert geometry["within_member_covariance"][1] == pytest.approx((0, 1 / 3))
    assert geometry["between_member_covariance"][0] == pytest.approx((50 / 9, 20 / 9))
    assert geometry["between_member_covariance"][1] == pytest.approx((20 / 9, 8 / 9))
    assert geometry["covariance"][0] == pytest.approx((59 / 9, 20 / 9))
    assert geometry["covariance"][1] == pytest.approx((20 / 9, 11 / 9))


def test_multiple_components_add_area_without_union_even_when_overlapping():
    """Catch a silent component union or a bbox stand-in for additive support."""
    member = _member("multi", [_component(0, 0, 2, 2), _component(1, 0, 3, 2)])
    geometry = describe_group_relations(_legacy_scene(objects=[member]))["group_geometry"][0]

    assert geometry["support_area"] == pytest.approx(8)
    assert geometry["center"] == pytest.approx((1.5, 1))
    assert geometry["within_member_covariance"][0][0] == pytest.approx(7 / 12)
    assert geometry["between_member_covariance"][0][0] == pytest.approx(0)
    assert geometry["overlap_area"] is None
    assert geometry["union_area_status"] == "deferred"


@pytest.mark.parametrize("reverse_ring", [False, True])
def test_triangle_moments_use_area_integrals_instead_of_vertex_pca(reverse_ring):
    """Catch vertex averaging and orientation-dependent signed shoelace moments."""
    exterior = ((0, 0), (4, 0), (0, 2), (0, 0))
    if reverse_ring:
        exterior = tuple(reversed(exterior))
    member = _member("triangle", [{"exterior": exterior, "holes": ()}])
    geometry = describe_group_relations(_legacy_scene(objects=[member]))["group_geometry"][0]

    assert geometry["support_area"] == pytest.approx(4)
    assert geometry["center"] == pytest.approx((4 / 3, 2 / 3))
    assert geometry["covariance"][0] == pytest.approx((8 / 9, -2 / 9))
    assert geometry["covariance"][1] == pytest.approx((-2 / 9, 2 / 9))


@pytest.mark.parametrize("valid_member", [False, True])
def test_missing_geometry_is_unavailable_or_partial_without_zero_fill(valid_member):
    """Catch fabricated zero geometry and loss of usable siblings on missing input."""
    objects = [_member("missing", [])]
    if valid_member:
        objects.append(_member("usable", [_component(0, 0, 4, 2)]))
    geometry = describe_group_relations(_legacy_scene(objects=objects))["group_geometry"][0]

    assert geometry["geometry_status"] == ("partial" if valid_member else "not_available")
    missing = geometry["excluded_member_reasons"][0]
    assert missing["member_id"] == "missing"
    assert missing["status"] == "not_available"
    assert missing["reason"] == "missing_geometry"
    if valid_member:
        assert geometry["support_area"] == pytest.approx(8)
        assert geometry["center"] == pytest.approx((2, 1))
    else:
        for field in ("support_area", "center", "covariance", "within_member_covariance", "between_member_covariance"):
            assert geometry[field] is None


@pytest.mark.parametrize("component,reason", [
    ({"exterior": ((0, 0), (2, 2), (0, 2), (2, 0)), "holes": ()}, "invalid_polygon"),
    ({"exterior": ((0, 0), (4, 0), (1, 3), (3, 1), (0, 3)), "holes": ()}, "invalid_polygon"),
    ({"exterior": ((0, 0), (1, 0), (2, 0)), "holes": ()}, "invalid_polygon"),
    ({"exterior": ((0, 0), (float("nan"), 0), (0, 1)), "holes": ()}, "non_finite_coordinates"),
    (_component(0, 0, 4, 4, holes=(((5, 5), (6, 5), (5, 6)),)), "invalid_polygon"),
])
def test_invalid_members_allow_only_diagnostic_sibling_geometry(component, reason):
    """Catch invalid-to-missing rewrites and formal use of valid siblings in an invalid group."""
    objects = [_member("bad", [component]), _member("good", [_component(0, 0, 2, 2)])]
    geometry = describe_group_relations(_legacy_scene(objects=objects))["group_geometry"][0]

    assert geometry["geometry_status"] == "invalid"
    assert geometry["excluded_member_reasons"][0]["status"] == "invalid"
    assert geometry["excluded_member_reasons"][0]["reason"] == reason
    assert geometry["excluded_member_reasons"][0]["source_refs"] == ["mesh-bad"]
    assert geometry["support_area"] is None
    assert geometry["center"] is None
    assert geometry["diagnostic_geometry"]["status"] == "diagnostic_only"
    assert geometry["diagnostic_geometry"]["support_area"] == pytest.approx(4)


@pytest.mark.parametrize("explicit_fallback", [False, True])
def test_rect_requires_explicit_fallback_basis(explicit_fallback):
    """Catch silent bbox geometry while retaining the approved explicit rect fallback."""
    member = _member("rect", [], rect=Rect(cx=2, cy=1, width=4, height=2))
    if explicit_fallback:
        member["geometry_basis"] = "rect_fallback"
    geometry = describe_group_relations(_legacy_scene(objects=[member]))["group_geometry"][0]

    assert geometry["geometry_status"] == ("computed" if explicit_fallback else "not_available")
    if explicit_fallback:
        assert geometry["support_area"] == pytest.approx(8)
        assert geometry["member_geometry"][0]["geometry_basis"] == "rect_fallback"
    else:
        assert geometry["support_area"] is None


def test_frame_and_axis_use_independent_harmonics_and_area_anisotropy_weights():
    """Catch using one harmonic or member counts for both frame and axis."""
    objects = [
        _member("horizontal", [_component(0, 0, 4, 2)]),
        _member("vertical", [_component(8, 0, 9, 2)]),
    ]
    geometry = describe_group_relations(_legacy_scene(objects=objects))["group_geometry"][0]

    # Both anisotropies are 3/5, so area 8:2 leaves a 3/5 axis resultant.
    assert geometry["directional_member_support"] == 2
    assert geometry["group_frame"]["angle"] == pytest.approx(0, abs=1e-12)
    assert geometry["group_frame"]["coherence"] == pytest.approx(1)
    assert geometry["group_axis"]["angle"] == pytest.approx(0, abs=1e-12)
    assert geometry["group_axis"]["coherence"] == pytest.approx(3 / 5)
    assert geometry["member_geometry"][0]["directional_weight"] == pytest.approx(24 / 5)
    assert geometry["strength"] is None
    assert geometry["strength_status"] == "deferred"


def test_isotropic_members_do_not_fabricate_a_direction():
    """Catch deterministic rendering angles masquerading as directional evidence."""
    geometry = describe_group_relations(_legacy_scene(objects=[
        _member("square", [_component(0, 0, 2, 2)])
    ]))["group_geometry"][0]

    assert geometry["directional_member_support"] == 0
    for direction in ("group_frame", "group_axis"):
        assert geometry[direction]["angle"] is None
        assert geometry[direction]["coherence"] == 0
        assert geometry[direction]["direction_status"] == "undefined"


def test_neutral_membership_preserves_missing_sources_and_geometry_uncertainties():
    """Catch planar-view omission erasing authored members that lack geometry."""
    scene = _neutral_scene()
    missing = SourceObject(id="missing", source_role="furniture", uncertainties=(
        UncertaintyRecord(code="missing_geometry", message="No imported geometry", source_refs=("missing",),
                          operation="import", severity="warning"),
    ))
    group = replace(scene.authored_groups[0], member_refs=("unknown-ref", "missing", "left_table"))
    scene = replace(scene, source_objects=(*scene.source_objects, missing), authored_groups=(group,))
    result = describe_group_relations(scene)

    assert result["eligibility"][0]["member_object_ids"] == ["left_table", "missing", "unknown-ref"]
    assert result["group_geometry"][0]["geometry_status"] == "invalid"
    assert {item["reason"] for item in result["group_geometry"][0]["excluded_member_reasons"]} == {
        "missing_geometry", "unresolved_member_ref",
    }
    assert any(item["code"] == "missing_geometry" for item in result["uncertainties"])


def test_geometry_uses_declared_plane_coordinates_and_json_provenance():
    """Catch view-offset leakage and frozen mapping objects escaping serialization."""
    scene = _neutral_scene()
    result = describe_group_relations(scene)
    geometry = result["group_geometry"][0]

    assert geometry["target_layer"] == "furniture_group"
    assert geometry["target_id"] == "group_left"
    assert geometry["center"] == pytest.approx((30, 50))
    assert result["analysis_frame"]["plane"] == "test-plan"
    assert result["analysis_frame"]["basis"] == [list(axis) for axis in scene.context.analysis_plane.basis]
    assert result["analysis_frame"]["unit"] == "m"
    assert result["provenance"]["source_schema"] == "synthetic"
    assert result["provenance"]["adapter_version"] == "test-neutral-scene/1.0"
    assert result["capabilities"]["3d_clearance"]["status"] == "not_available"
    assert result["capabilities"]["z_compatibility"]["status"] == "not_available"
    json.dumps(result, allow_nan=False)


def test_no_exact_authored_groups_has_explicit_not_evaluated_status():
    """Catch creation of singleton furniture nodes from names, layers, or ordinary refs."""
    scene = replace(_neutral_scene(), authored_groups=())
    result = describe_group_relations(scene)

    assert result["eligibility"] == []
    assert result["group_geometry"] == []
    assert result["status"] == "not_evaluated"
    assert result["reason"] == "no_eligible_authored_groups"


def test_member_pair_overlap_and_contact_are_separate_observations():
    """Catch positive-area overlap being confused with zero-gap contact."""
    objects = [
        _member("a", [_component(0, 0, 2, 2)], group="a"),
        _member("b", [_component(2, 0, 4, 2)], group="b"),
        _member("c", [_component(1, 0, 3, 2)], group="c"),
    ]
    result = describe_group_relations(_legacy_scene(objects=objects))
    pairs = {(item["group_a"], item["group_b"]): item for item in result["group_relations"]}

    contact = pairs[("a", "b")]["member_pair_observations"][0]
    overlap = pairs[("a", "c")]["member_pair_observations"][0]
    assert contact["raw_boundary_gap"] == pytest.approx(0)
    assert contact["contact"] is True
    assert contact["overlap"] is False
    assert overlap["raw_boundary_gap"] == pytest.approx(0)
    assert overlap["contact"] is False
    assert overlap["overlap"] is True
    assert overlap["overlap_area"] == pytest.approx(2)
    assert pairs[("a", "b")]["raw_boundary_gap"] is None
    assert pairs[("a", "b")]["formal_membership_edge"] is None


@pytest.mark.parametrize("unit, mm", [("m", 0.001), ("mm", 1.)])
@pytest.mark.parametrize("area_mm2, expected", [(0.5, False), (1., False), (1.5, True)])
def test_overlap_area_uses_strict_physical_threshold_and_keeps_measured_area(unit, mm, area_mm2, expected):
    """Preserve the raw sliver below and at the 1 mm² boundary in either unit."""
    # The overlap runs from x=0 to its exact width, avoiding cancellation
    # against a much larger coordinate at the equality boundary.
    scene = _legacy_scene(objects=[
        _member("left", [_component(-10 * mm, 0, area_mm2 * mm, mm)], group="a"),
        _member("right", [_component(0, 0, 10 * mm, mm)], group="b"),
    ])
    scene["settings"].update(analysis_length_unit=unit, geometry_tolerance=1e-6 * mm)
    description = describe_group_relations(scene)
    relation, = description["group_relations"]
    pair, = relation["member_pair_observations"]
    assert pair["overlap"] is expected
    assert pair["contact"] is (not expected)
    assert pair["overlap_area"] == pytest.approx(area_mm2 * mm**2)
    assert relation["unit"] == unit
    assert relation["tolerance"] == description["_tolerances"]
    assert relation["tolerance"]["overlap_area_tolerance_m2"] == 1e-6

    strict = describe_group_relations(scene, overlap_area_tolerance_m2=0)
    strict_pair = strict["group_relations"][0]["member_pair_observations"][0]
    assert strict_pair == {**pair, "overlap": True, "contact": False}


@pytest.mark.parametrize("unit, metres", [("cm", 0.01), ("in", 0.0254), ("ft", 0.3048)])
def test_overlap_area_respects_other_declared_units_without_adjusting_length_rules(unit, metres):
    """Compare a one-unit square intersection against two physical thresholds."""
    scene = _legacy_scene(objects=[
        _member("left", [_component(-1, 0, 1, 1)], group="a"),
        _member("right", [_component(0, 0, 2, 1)], group="b"),
        _member("near", [_component(2.001, 0, 3, 1)], group="c"),
    ])
    scene["settings"].update(analysis_length_unit=unit, geometry_tolerance=0.002)
    for threshold, expected in [(metres**2 / 2, True), (metres**2 * 2, False)]:
        result = describe_group_relations(scene, overlap_area_tolerance_m2=threshold)
        overlap, _, near = [relation["member_pair_observations"][0] for relation in result["group_relations"]]
        assert overlap["overlap_area"] == 1.
        assert overlap["overlap"] is expected
        assert near["contact"] is True
        assert near["raw_boundary_gap"] == pytest.approx(0.001)


@pytest.mark.parametrize("unit, scale", [("m", 1.), ("mm", 1000.)])
@pytest.mark.parametrize("height", [0.001, 1.])
@pytest.mark.parametrize("area_m2, expected", [(1e-6, False), (1.00000001e-6, True)])
def test_translated_overlap_area_resolves_coordinate_roundoff(unit, scale, height, area_m2, expected):
    """Keep translated 1 mm² intersections at equality and resolve a nearby increase."""
    start = (1 - area_m2 / height) * scale
    scene = _legacy_scene(objects=[
        _member("left", [_component(0, 0, scale, height * scale)], group="a"),
        _member("right", [_component(start, 0, 2 * scale, height * scale)], group="b"),
    ])
    scene["settings"]["analysis_length_unit"] = unit
    pair = describe_group_relations(scene)["group_relations"][0]["member_pair_observations"][0]
    assert pair["overlap"] is expected
    assert pair["overlap_area"] == (scale - start) * (height * scale)


@pytest.mark.parametrize("unit, scale", [("m", 1.), ("mm", 1000.)])
@pytest.mark.parametrize("edge, width, height, expected", [
    (0., 1.00000000005e-6, 1., True),
    (4.6, 0.001, 0.001, False),
    (40., 0.0001, 0.01, False),
    (66., 1e-6, 1., False),
    (70., 1e-5, 0.1, False),
    (16384., 2**-20, 1.048579, True),
    (1_000_000., 2**-20, 1.0487057566642761, True),
])
def test_overlap_area_at_different_coordinate_offsets(unit, scale, edge, width, height, expected):
    """Resolve small excesses without making translated equality depend on the input unit."""
    end = edge * scale
    start = (edge - width) * scale
    scene = _legacy_scene(objects=[
        _member("left", [_component(end - scale, 0, end, height * scale)], group="a"),
        _member("right", [_component(start, 0, end + scale, height * scale)], group="b"),
    ])
    scene["settings"].update(analysis_length_unit=unit, geometry_tolerance=1e-6 * scale)
    pair = describe_group_relations(scene)["group_relations"][0]["member_pair_observations"][0]
    assert pair["overlap_area"] == (end - start) * (height * scale)
    assert pair["overlap"] is expected
    assert pair["contact"] is not expected


def test_zero_overlap_area_threshold_keeps_a_single_coordinate_step():
    """A request for every positive sliver must bypass the equality guard."""
    start = nextafter(1., 0.)
    scene = _legacy_scene(objects=[
        _member("left", [_component(0, 0, 1, 1)], group="a"),
        _member("right", [_component(start, 0, 2, 1)], group="b"),
    ])
    result = describe_group_relations(scene, overlap_area_tolerance_m2=0.)
    pair = result["group_relations"][0]["member_pair_observations"][0]
    assert pair["overlap"] is True
    assert pair["overlap_area"] == 1. - start


@pytest.mark.parametrize("invalid", [True, False, -0.001, float("nan"), float("inf"), "0", None])
def test_overlap_area_parameter_rejects_invalid_requests_even_without_groups(invalid):
    """An empty pair inventory cannot disguise an invalid numerical request."""
    with pytest.raises((ValueError, TypeError), match="parameter 'overlap_area_tolerance_m2'"):
        describe_group_relations(_legacy_scene(objects=[]), overlap_area_tolerance_m2=invalid)


def test_overlap_area_empty_inventory_preserves_explicit_default_source():
    """Allow a report with no pair envelopes to audit its requested parameters."""
    result = describe_group_relations(_legacy_scene(objects=[]), overlap_area_tolerance_m2=1e-6)
    assert result["status"] == "not_evaluated"
    assert result["parameter_snapshot"]["parameter_sources"] == {"overlap_area_tolerance_m2": "request"}


def test_overlap_area_unknown_units_and_missing_geometry_remain_unavailable():
    """Never infer metres from legacy coordinates or positive area from missing parts."""
    from ..features.group_self_description import describe_group_trends

    scene = _legacy_scene(objects=[
        _member("left", [_component(-1, 0, 1, 1)], group="a"),
        _member("right", [_component(0, 0, 2, 1)], group="b"),
        _member("missing", [], group="c"),
    ])
    scene["settings"]["analysis_length_unit"] = "unscaled"
    result = describe_group_relations(scene)
    assert describe_group_trends(scene)["status"] == "computed"
    unknown, missing, _ = [relation["member_pair_observations"][0] for relation in result["group_relations"]]
    assert unknown["status"] == "not_available"
    assert "unit" in unknown["reason"]
    assert unknown["overlap"] is None
    assert unknown["witness"]["source_refs"] == ["mesh-left", "mesh-right"]
    assert missing["status"] == "not_available"
    assert missing["reason"] == "missing_geometry"
    assert missing["overlap"] is missing["overlap_area"] is None


def test_local_neighborhood_is_symmetric_evidence_without_membership_edges():
    """Catch neighborhood construction collapsing evidence into a selected edge."""
    result = describe_group_relations(_legacy_scene())
    neighborhood = result["local_neighborhood"]

    assert {(item["group_id"], item["neighbor_group_id"]) for item in neighborhood} == {
        ("group-a", "group-b"),
        ("group-b", "group-a"),
    }
    assert all(item["formal_membership_edge"] is None for item in neighborhood)
    assert all(item["candidate_competition_refs"] == [] for item in neighborhood)


def test_pair_semantics_keep_label_mismatch_soft_and_mutual_exclusion_explicit():
    """Catch ordinary type disagreement becoming a veto and preserve declared exclusion."""
    objects = [
        _member("a", [_component(0, 0, 2, 2)], group="a", factual_properties={"type": "table"}),
        _member(
            "b",
            [_component(4, 0, 6, 2)],
            group="b",
            factual_properties={"type": "chair", "mutual_exclusion": ["a"]},
        ),
    ]
    result = describe_group_relations(_legacy_scene(objects=objects))
    pair = result["group_relations"][0]

    assert pair["semantic_channel_status"] == "computed"
    assert pair["semantic_conflicts"][0]["kind"] == "mutual_exclusion"
    assert pair["semantic_conflicts"][0]["source"] == "b"
    assert pair["negative_evidence"]["type_mismatch"]["status"] == "soft_negative"
    assert pair["formal_membership_edge"] is None


def test_metadata_does_not_become_semantic_evidence():
    """Keep unapproved metadata fields outside the semantic input contract."""
    objects = [
        _member("a", [_component(0, 0, 2, 2)], group="a", metadata={"type": "table"}),
        _member(
            "b",
            [_component(4, 0, 6, 2)],
            group="b",
            metadata={"type": "chair", "mutual_exclusion": ["a"]},
        ),
    ]
    pair = describe_group_relations(_legacy_scene(objects=objects))["group_relations"][0]

    assert pair["semantic_channel_status"] == "not_available"
    assert pair["negative_evidence"] == {}
    assert pair["semantic_conflicts"] == []


def test_multiple_member_types_are_preserved_before_soft_comparison():
    """Keep all factual member labels instead of letting the last label win."""
    objects = [
        _member("a1", [_component(0, 0, 2, 2)], group="a", factual_properties={"type": "table"}),
        _member("a2", [_component(0, 3, 2, 5)], group="a", factual_properties={"type": "desk"}),
        _member("b1", [_component(4, 0, 6, 2)], group="b", factual_properties={"type": "chair"}),
    ]
    pair = describe_group_relations(_legacy_scene(objects=objects))["group_relations"][0]

    assert pair["negative_evidence"]["type_mismatch"]["types"] == {
        "a": ["table", "desk"],
        "b": ["chair"],
    }


def test_pair_and_neighborhood_serialization_is_order_invariant():
    """Catch traversal-order dependence in IDs, pairs, and local-neighborhood records."""
    scene = _legacy_scene()
    reversed_scene = {**scene, "objects": list(reversed(scene["objects"]))}

    assert describe_group_relations(scene) == describe_group_relations(reversed_scene)


def test_shared_member_pair_is_diagnostic_only_and_never_a_membership_edge():
    """Catch shared authored membership being promoted into inferred membership."""
    scene = _neutral_scene()
    scene = replace(
        scene,
        authored_groups=(
            AuthoredGroup(
                id="shared-a",
                source_id=None,
                member_refs=("left_table",),
                group_role="furniture_group",
            ),
            AuthoredGroup(
                id="shared-b",
                source_id=None,
                member_refs=("left_table",),
                group_role="furniture_group",
            ),
        ),
    )
    pair = describe_group_relations(scene)["group_relations"][0]

    assert pair["status"] == "diagnostic_only"
    assert pair["shared_member_dependency"] == {
        "status": "diagnostic_only",
        "member_ids": ["left_table"],
    }
    assert pair["formal_membership_edge"] is None


def test_independent_svg_fixture_checks_declared_planar_canonical_facts_only():
    """Check SVG eligibility, geometry, pair facts, and explicit planar limits."""
    fixture = Path(__file__).resolve().parents[1] / "scripts/design/group_level/e10b_independent_svg_fixture.svg"
    scene = load_svg_neutral_scene(fixture, source_length_unit="m", analysis_length_unit="m")
    result = describe_group_relations(scene)
    eligibility = {item["eligible_group_id"]: item for item in result["eligibility"]}
    geometry = {item["target_id"]: item for item in result["group_geometry"]}
    pair = result["group_relations"][0]

    assert eligibility["svg_group_alpha"]["member_object_ids"] == [
        "svg_furniture_a1",
        "svg_furniture_a2",
    ]
    assert eligibility["svg_group_beta"]["member_object_ids"] == ["svg_furniture_b1"]
    assert geometry["svg_group_alpha"]["support_area"] == pytest.approx(1.96)
    assert geometry["svg_group_alpha"]["center"] == pytest.approx((2.1367346938775515, 1.5489795918367346))
    assert geometry["svg_group_beta"]["support_area"] == pytest.approx(1.125)
    assert geometry["svg_group_beta"]["center"] == pytest.approx((6.75, 1.875))
    observations = sorted(pair["member_pair_observations"], key=lambda item: item["member_a"])
    assert [item["raw_boundary_gap"] for item in observations] == pytest.approx([4.0, 2.8])
    assert all(item["status"] == "computed" for item in observations)
    assert pair["formal_membership_edge"] is None
    assert result["analysis_frame"]["unit"] == "m"
    assert result["provenance"] == {
        "source_schema": "SVG",
        "adapter_version": "svg-scene-adapter/0.4.0",
        "input_mode": "svg",
        "method": "authored_group_planar_evidence",
        "version": "v1",
    }
    assert len(scene.openings) == 1
    assert result["capabilities"]["3d_clearance"]["status"] == "not_available"
    assert result["capabilities"]["z_compatibility"]["status"] == "not_available"


def test_neutral_scene_fixture_checks_planar_parity_without_ifc_capability_claims():
    """Check deterministic Neutral Scene parity while keeping 3D channels unavailable."""
    result = describe_group_relations(_neutral_scene())
    geometry = {item["target_id"]: item for item in result["group_geometry"]}
    pair = result["group_relations"][0]
    observation = pair["member_pair_observations"][0]

    assert sorted(geometry) == ["group_left", "group_right"]
    assert geometry["group_left"]["support_area"] == pytest.approx(300)
    assert geometry["group_left"]["center"] == pytest.approx((30, 50))
    assert geometry["group_right"]["support_area"] == pytest.approx(300)
    assert geometry["group_right"]["center"] == pytest.approx((90, 50))
    assert observation["raw_boundary_gap"] == pytest.approx(30)
    assert observation["overlap"] is False
    assert observation["contact"] is False
    assert pair["unit"] == "m"
    assert pair["formal_membership_edge"] is None
    assert result["capabilities"]["3d_clearance"]["status"] == "not_available"
    assert result["capabilities"]["z_compatibility"]["status"] == "not_available"


def test_polygon_hole_moments_subtract_void_and_ignore_winding():
    """An off-center void changes centroid and covariance without adding mass."""
    from ..features.group_self_description import _polygon_moments

    exterior = ((0, 0), (4, 0), (4, 4), (0, 4))
    hole = ((2, 1), (3, 1), (3, 3), (2, 3))
    for ring in (hole, tuple(reversed(hole))):
        result = _polygon_moments(exterior, 1e-9, (ring,))
        assert result["area"] == pytest.approx(14)
        assert result["center"] == pytest.approx((27 / 14, 2))
        assert result["covariance"][0] == pytest.approx((865 / 588, 0))
        assert result["covariance"][1] == pytest.approx((0, 31 / 21))


@pytest.mark.parametrize(
    "hole, expected",
    [
        (((1.0, 1.0), (2.0, 1.0), (3.0, 1.0)), "seam"),
        (((1.0, 1.0), (1.0 + 1e-10, 1.0), (1.0, 1.0 + 1e-10)), "seam"),
    ],
)
def test_polygon_moments_filters_zero_and_near_zero_seams(hole, expected):
    """Degenerate rings are removed before Shapely construction."""
    from ..features.group_self_description import _polygon_moments

    result = _polygon_moments(((0, 0), (4, 0), (4, 4), (0, 4)), 1e-9, (hole,))
    assert expected == "seam"
    assert result["area"] == pytest.approx(16.0)


def test_polygon_moments_rejects_nonfinite_or_out_of_bounds_holes():
    """Nonzero malformed holes remain invalid rather than becoming unavailable."""
    from ..features.group_self_description import _polygon_moments

    exterior = ((0, 0), (4, 0), (4, 4), (0, 4))
    assert _polygon_moments(exterior, 1e-9, (((3, 3), (5, 3), (3, 5)),)) is None
    assert _polygon_moments(exterior, 1e-9, (((1, 1), (float("nan"), 1), (1, 2)),)) is None
    assert _polygon_moments(exterior, 1e-9, (((1, 1), (3, 3), (1, 3), (3, 1)),)) is None

