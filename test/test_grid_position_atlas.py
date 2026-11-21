"""Check finite atlas coordinates independently of the research XY-lift probe."""

from copy import deepcopy
from dataclasses import replace
import math

import numpy as np
import pytest

from ..features.field_core import _json_value, fingerprint_evidence_dependency
from ..features.grid_position_atlas import (
    ALGORITHM_VERSION, RESIDUAL_POLICY, PositionAtlasUnavailable, build_position_atlas,
)
from ..features.scene_contract import AnalysisPlane
from .test_group_grid_alignment_package_contract import synthetic_frame_inputs
from .test_scene_grid_relation import _group, _run


@pytest.fixture
def observation(synthetic_frame_inputs):
    """Build two native finite cells, leaving the second cell empty by default."""
    inputs = synthetic_frame_inputs
    grid = inputs["grid"]
    provenance = _json_value(grid.provenance)
    provenance["world_transform"] = np.eye(4).tolist()
    original = next(axis for axis in inputs["axes"] if axis.id == "v0")
    curve_provenance = {**original.provenance, "curve_source_id": "curve:v5"}
    middle = replace(original, id="v5", source_id="source:v5", branch_identifier="v5",
                     curve_points=((5, 0, 0), (5, 10, 0)), provenance=curve_provenance)
    provenance["declared_axes"]["VAxes"].append({"axis_id": "v5", "source_id": "source:v5",
        "list_identifier": "VAxes", "extraction_status": "computed", **curve_provenance})
    inputs = {**inputs, "axes": (*inputs["axes"], middle),
              "grid": replace(grid, axis_refs=(*grid.axis_refs, "v5"), provenance=provenance)}
    relation, _, _ = _run(inputs, (_group("original", .75, 2),))
    return relation


def _anchor(observation, point):
    """Translate the explicit Body and its retained centroid audit coherently."""
    node = observation["groups"][0]
    anchor = node["centroid_anchor"]
    delta = [point[axis] - anchor["centroid_xy"][axis] for axis in (0, 1)]
    for component in node["body"]["components"]:
        component["exterior"] = [[old[axis] + delta[axis] for axis in (0, 1)] for old in component["exterior"]]
        component["holes"] = [[[old[axis] + delta[axis] for axis in (0, 1)] for old in ring]
                              for ring in component["holes"]]
    node["body_fingerprint"] = fingerprint_evidence_dependency(node["body"])
    anchor["centroid_xy"] = anchor["audit"]["centroid"] = list(point)
    anchor["audit"]["centroid_source_ref"] = "group-union:" + fingerprint_evidence_dependency(
        tuple(sorted(node["body"]["components"], key=fingerprint_evidence_dependency)))


def _move(observation, source_transform, plane, offset, planar_transform=None):
    """Apply independent world placement and declared plane projection to all facts."""
    result = deepcopy(observation)
    planar_transform = np.eye(3) if planar_transform is None else planar_transform

    def planar(point):
        """Map old XY to source XY before independently constructing world3D."""
        return (planar_transform @ np.r_[point, 1.0])[:2]

    def world(point):
        """Construct world coordinates directly from the explicit source placement."""
        return (source_transform @ np.r_[planar(point), 0, 1])[:3]

    def projected(point):
        """Compute expected projection with direct dot products, not the atlas helper."""
        delta = world(point) - np.asarray(plane.origin)
        return [float(np.dot(delta, axis) + shift) for axis, shift in zip(plane.basis[:2], offset)]

    context, reference = result["grid_context"], result["grid_reference"]
    for axis in context["axes"]:
        axis["curve_points"] = [world(point[:2]).tolist() for point in axis["curve_points"]]
    for axis in reference["axes"]:
        axis["geometry"]["coordinates"] = [projected(point) for point in axis["geometry"]["coordinates"]]
    axis_lookup = {axis["axis_id"]: axis for axis in reference["axes"]}
    for cell in reference["cells"]:
        cell["geometry"]["coordinates"] = [[projected(point) for point in ring]
                                               for ring in cell["geometry"]["coordinates"]]
        cell["boundary_axes"] = [deepcopy(axis_lookup[axis["axis_id"]]) for axis in cell["boundary_axes"]]
    for node in result["groups"]:
        for component in node["body"]["components"]:
            component["exterior"] = [projected(point) for point in component["exterior"]]
            component["holes"] = [[projected(point) for point in ring] for ring in component["holes"]]
        node["body_fingerprint"] = fingerprint_evidence_dependency(node["body"])
        node["centroid_anchor"]["centroid_xy"] = projected(node["centroid_anchor"]["centroid_xy"])
        node["centroid_anchor"]["audit"]["centroid"] = list(node["centroid_anchor"]["centroid_xy"])
        node["centroid_anchor"]["audit"]["centroid_source_ref"] = "group-union:" + fingerprint_evidence_dependency(
            tuple(sorted(node["body"]["components"], key=fingerprint_evidence_dependency)))
    context["grid"]["provenance"]["world_transform"] = source_transform.tolist()
    reference["source_provenance"] = deepcopy(context["grid"]["provenance"])
    for mapping in (context, reference, result["source_scope"]):
        mapping["analysis_plane"] = plane.to_dict()
    context["query"]["plane"] = plane.to_dict()
    result["source_scope"]["query"] = deepcopy(context["query"])
    context["origin_offset"] = list(offset)
    reference["origin_offset"] = list(offset)
    return result


def test_rectangular_expected_coordinates_and_empty_inventory(observation):
    """Metre side lengths become ordinal bay fractions with every empty bay retained."""
    before = deepcopy(observation)
    atlas = build_position_atlas(observation)
    assert atlas["algorithm_version"] == ALGORITHM_VERSION
    assert atlas["residual_policy"] == RESIDUAL_POLICY
    assert atlas["origins"] == [[0, 0], [1, 0]]
    assert atlas["groups"][0]["canonical_xy"] == pytest.approx([.25, .25])
    assert atlas["groups"][0]["member_ids"] == ["member:original"]
    assert len(atlas["diagnostics"]["empty_anchor_cell_ids"]) == 1
    assert atlas["diagnostics"]["vertex_count"] == 6
    assert atlas["diagnostics"]["shared_edge_count"] == 1
    assert observation == before
    atlas["diagnostics"]["source_world_transform"][0][0] = 99
    assert observation == before


@pytest.mark.parametrize("point,expected,covering", [
    ((0, 0), (0, 0), 1), ((10, 10), (2, 1), 1),
    ((5, 0), (1, 0), 2), ((5, 4), (1, .4), 2),
    ((5, 10), (1, 1), 2), ((2.5, 5), (.5, .5), 1),
    ((1, 8), (.2, .8), 1), ((4, 2), (.8, .2), 1),
])
def test_closed_boundaries_and_named_diagonal(observation, point, expected, covering):
    """Corners, internal axes and both diagonal sides use the closed finite chart."""
    _anchor(observation, point)
    record = build_position_atlas(observation)["groups"][0]
    assert record["canonical_xy"] == pytest.approx(expected)
    assert len(record["covering_cell_ids"]) == covering


def test_permutations_preserve_every_canonical_result(observation):
    """Source list orders and polygon winding do not determine ordinal coordinates."""
    extra = deepcopy(observation["groups"][0])
    extra["group_id"] = extra["body"]["group_id"] = "another-original"
    extra["body"]["source_refs"] = ["another-member", "second-member"]
    extra["centroid_anchor"]["audit"]["source_refs"] = ["another-member", "second-member"]
    extra["body_fingerprint"] = fingerprint_evidence_dependency(extra["body"])
    _anchor({"groups": [extra]}, (6, 7))
    observation["groups"].append(extra)
    observation["source_scope"]["group_members"].append({"group_id": "another-original",
        "member_ids": ["second-member", "another-member"]})
    expected = build_position_atlas(observation)
    modified = deepcopy(observation)
    modified["groups"].reverse()
    modified["source_scope"]["group_members"].reverse()
    for row in modified["source_scope"]["group_members"]:
        row["member_ids"].reverse()
    modified["grid_context"]["axes"].reverse()
    modified["grid_context"]["grid"]["axis_refs"].reverse()
    for provenance in (modified["grid_context"]["grid"]["provenance"],
                       modified["grid_reference"]["source_provenance"]):
        for rows in provenance["declared_axes"].values():
            rows.reverse()
    modified["grid_reference"]["axes"].reverse()
    modified["grid_reference"]["cells"].reverse()
    for cell in modified["grid_reference"]["cells"]:
        cell["boundary_axes"].reverse()
        for identities in cell["axis_families"].values():
            identities.reverse()
        cell["geometry"]["coordinates"][0].reverse()
    assert build_position_atlas(modified) == expected


def test_native_axis_metadata_is_not_required_on_declaration(observation):
    """Native axis tags and adapter audit metadata need not be source-curve declarations."""
    for provenance in (observation["grid_context"]["grid"]["provenance"],
                       observation["grid_reference"]["source_provenance"]):
        for family in ("UAxes", "VAxes"):
            for declaration in provenance["declared_axes"][family]:
                declaration.pop("fixture")
    assert build_position_atlas(observation)["groups"][0]["canonical_xy"] == pytest.approx((.25, .25))


def test_source_rigid_placement_and_nondefault_tilted_plane(observation):
    """World3D placement and a distinct tilted camera frame preserve local bay fractions."""
    angle = math.radians(37)
    c, s = math.cos(angle), math.sin(angle)
    placement = np.array([[c, 0, s, 17], [0, 1, 0, -31], [-s, 0, c, 9], [0, 0, 0, 1]])
    # The camera's X follows source +Y and Y follows source -X, at a different origin.
    plane = AnalysisPlane("tilted-camera", (2, 3, -7),
                          ((0, 1, 0), (-c, 0, s), (s, 0, c)))
    moved = _move(observation, placement, plane, (11.25, -4.75))
    atlas = build_position_atlas(moved)
    assert atlas["groups"][0]["canonical_xy"] == pytest.approx([.25, .25], abs=1e-12)
    assert atlas["diagnostics"]["ordered_axes"] == build_position_atlas(observation)["diagnostics"]["ordered_axes"]
    assert all(abs(point[2]) > 1 for axis in moved["grid_context"]["axes"] for point in axis["curve_points"])


def test_repeated_source_transform_is_not_accepted(observation):
    """World source curves must not receive their already-applied placement again."""
    placement = np.array([[0, -1, 0, 17], [1, 0, 0, -31], [0, 0, 1, 9], [0, 0, 0, 1]])
    plane = AnalysisPlane("world-XY", (0, 0, 0), ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
    moved = _move(observation, placement, plane, (2, -3))
    assert build_position_atlas(moved)["groups"][0]["canonical_xy"] == pytest.approx((.25, .25))
    for axis in moved["grid_context"]["axes"]:
        axis["curve_points"] = [(placement @ np.r_[point, 1])[:3].tolist() for point in axis["curve_points"]]
    with pytest.raises(PositionAtlasUnavailable, match="projection"):
        build_position_atlas(moved)


def test_skew_nonparallel_quad_expected_piecewise_affine(observation):
    """A single non-parallelogram has independently known named-triangle coordinates."""
    # Restrict the native fixture to the first complete bay and replace its right
    # upper corner, retaining the exact shared native source vocabulary.
    reference, context = observation["grid_reference"], observation["grid_context"]
    first = min(reference["cells"], key=lambda cell: min(point[0] for point in cell["geometry"]["coordinates"][0]))
    retained = set(first["axis_families"]["UAxes"] + first["axis_families"]["VAxes"])
    reference["cells"] = [first]
    reference["axes"] = [axis for axis in reference["axes"] if axis["axis_id"] in retained]
    context["axes"] = [axis for axis in context["axes"] if axis["id"] in retained]
    context["grid"]["axis_refs"] = sorted(retained)
    for family in ("UAxes", "VAxes"):
        context["grid"]["provenance"]["declared_axes"][family] = [row for row in
            context["grid"]["provenance"]["declared_axes"][family] if row["axis_id"] in retained]
    coordinates = {"u0": [(0, 0), (5, 0)], "u10": [(0, 10), (8, 12)],
                   "v0": [(0, 0), (0, 10)], "v5": [(5, 0), (8, 12)]}
    for axis in context["axes"]:
        axis["curve_points"] = [[*point, 0] for point in coordinates[axis["id"]]]
    for axis in reference["axes"]:
        axis["geometry"]["coordinates"] = coordinates[axis["axis_id"]]
    first["geometry"]["coordinates"] = [[(0, 0), (5, 0), (8, 12), (0, 10), (0, 0)]]
    first["boundary_axes"] = deepcopy(reference["axes"])
    reference["source_provenance"] = deepcopy(context["grid"]["provenance"])
    _anchor(observation, (4.5, 3))  # .25*00 + .5*10 + .25*11
    assert build_position_atlas(observation)["groups"][0]["canonical_xy"] == pytest.approx((.75, .25))
    _anchor(observation, (2, 8))  # .25*00 + .25*11 + .5*01
    assert build_position_atlas(observation)["groups"][0]["canonical_xy"] == pytest.approx((.25, .75))


@pytest.mark.parametrize("point", [(-1e-14, 5), (10 + 1e-14, 5), (5, -1e-14), (5, 10 + 1e-14)])
def test_no_outside_tolerance_clipping_or_extrapolation(observation, point):
    """A residual policy never expands the closed finite support."""
    _anchor(observation, point)
    with pytest.raises(PositionAtlasUnavailable, match="outside_closed"):
        build_position_atlas(observation)


@pytest.mark.parametrize("mode", ("anchor", "anchor_point", "nonfinite_anchor", "anchor_audit", "audit_centroid", "nonfinite_audit", "audit_source", "partial", "missing_body", "incomplete", "fingerprint"))
def test_incomplete_original_geometry_is_context_unavailable(observation, mode):
    """One unusable original anchor or Body prevents returning any subset atlas."""
    node = observation["groups"][0]
    if mode == "anchor":
        node.pop("centroid_anchor")
    elif mode == "anchor_point":
        node["centroid_anchor"]["centroid_xy"] = None
    elif mode == "nonfinite_anchor":
        node["centroid_anchor"]["centroid_xy"] = [float("nan"), 2.5]
    elif mode == "anchor_audit":
        node["centroid_anchor"].pop("audit")
    elif mode == "audit_centroid":
        node["centroid_anchor"]["audit"].pop("centroid")
    elif mode == "nonfinite_audit":
        node["centroid_anchor"]["audit"]["centroid"] = [float("nan"), 2.5]
    elif mode == "audit_source":
        node["centroid_anchor"]["audit"].pop("centroid_source_ref")
    elif mode == "partial":
        node["body"]["status"] = "partial"
        node["body_fingerprint"] = fingerprint_evidence_dependency(node["body"])
    elif mode == "missing_body":
        node.pop("body")
    elif mode == "incomplete":
        node["body_complete"] = False
    else:
        node.pop("body_fingerprint")
    with pytest.raises(PositionAtlasUnavailable):
        build_position_atlas(observation)


@pytest.mark.parametrize("mode", ("duplicate_group", "duplicate_node", "members", "duplicate_members", "body_identity", "body_fingerprint", "anchor_members"))
def test_malformed_bindings_raise_processing_error_before_geometry(observation, mode):
    """Contradictory originals remain processing errors even with an unavailable Grid."""
    manifest, node = observation["source_scope"]["group_members"], observation["groups"][0]
    if mode == "duplicate_group":
        manifest.append(deepcopy(manifest[0]))
    elif mode == "duplicate_node":
        observation["groups"].append(deepcopy(node))
    elif mode == "members":
        manifest[0]["member_ids"] = ["wrong-original"]
    elif mode == "duplicate_members":
        manifest[0]["member_ids"] *= 2
    elif mode == "body_identity":
        node["body"]["group_id"] = "wrong-group"
    elif mode == "anchor_members":
        node["centroid_anchor"]["audit"]["source_refs"] = ["other-group-member"]
    else:
        node["body_fingerprint"] = "wrong-fingerprint"
    observation["grid_reference"] = None
    with pytest.raises(ValueError) as error:
        build_position_atlas(observation)
    assert type(error.value) is ValueError


@pytest.mark.parametrize("mode", ("anchor_coordinate", "audit_coordinate", "audit_source", "own_body"))
def test_contradictory_anchor_audit_and_body_raise_processing_error(observation, mode):
    """Used coordinates must retain the original audit coordinate and own-Body source."""
    node = observation["groups"][0]
    if mode == "anchor_coordinate":
        node["centroid_anchor"]["centroid_xy"] = [8, 8]
    elif mode == "audit_coordinate":
        node["centroid_anchor"]["audit"]["centroid"] = [8, 8]
    elif mode == "audit_source":
        node["centroid_anchor"]["audit"]["centroid_source_ref"] = "group-union:other-original-Body"
    else:
        node["body"]["components"][0]["exterior"][0][0] += 1
        node["body_fingerprint"] = fingerprint_evidence_dependency(node["body"])
    observation["grid_reference"] = None
    before = deepcopy(observation)
    with pytest.raises(ValueError) as error:
        build_position_atlas(observation)
    assert type(error.value) is ValueError
    assert observation == before


def test_anchor_binding_reuses_retained_audit_without_recomputation(observation, monkeypatch):
    """Verify the native anchor handoff without invoking upstream geometry producers."""
    from ..features import group_distance, group_grid_alignment, scene_grid_relation

    def forbidden(*args, **kwargs):
        """Fail if the atlas tries to recreate accepted Body, Grid or scene facts."""
        raise AssertionError("upstream recomputation is forbidden")

    monkeypatch.setattr(group_distance, "_group_geometry", forbidden)
    monkeypatch.setattr(group_grid_alignment, "calculate_group_grid_alignment", forbidden)
    monkeypatch.setattr(scene_grid_relation, "calculate_scene_grid_relation", forbidden)
    observation["groups"][0]["centroid_anchor"]["audit"]["centroid"] = (1.25, 2.5)
    assert build_position_atlas(observation)["groups"][0]["canonical_xy"] == pytest.approx((.25, .25))


def test_missing_original_node_is_unavailable(observation):
    """A missing original is retained as a contextual failure, never silently filtered."""
    observation["groups"].clear()
    with pytest.raises(PositionAtlasUnavailable, match="nodes_are_missing"):
        build_position_atlas(observation)


@pytest.mark.parametrize("mode", ("missing_transform", "unreliable", "singular", "double_placement", "plane", "offset", "axis_family", "axis_source", "missing_axis", "missing_cell", "duplicate_cell", "collapsed_quad", "residual", "overlap", "near_corner", "ambiguous_edge"))
def test_unsupported_geometry_is_explicit(observation, mode):
    """Reject incomplete inventories, registration drift and ambiguous finite complexes."""
    context, reference = observation["grid_context"], observation["grid_reference"]
    if mode == "missing_transform":
        context["grid"]["provenance"].pop("world_transform")
        reference["source_provenance"].pop("world_transform")
    elif mode == "unreliable":
        context["grid"]["provenance"]["placement_reliable"] = False
    elif mode == "singular":
        context["grid"]["provenance"]["world_transform"][0] = [0, 0, 0, 0]
        reference["source_provenance"] = deepcopy(context["grid"]["provenance"])
    elif mode == "double_placement":
        for axis in context["axes"]:
            axis["curve_points"] = [[point[0] + 10, point[1], point[2]] for point in axis["curve_points"]]
    elif mode == "plane":
        reference["analysis_plane"]["origin"] = [0, 0, 1]
    elif mode == "offset":
        context["origin_offset"] = [1, 0]
    elif mode == "axis_family":
        context["axes"][0]["list_identifier"] = "VAxes"
    elif mode == "axis_source":
        reference["axes"][0]["source_id"] = "wrong-source"
    elif mode == "missing_axis":
        context["axes"].pop()
    elif mode == "missing_cell":
        reference["cells"].pop()
    elif mode == "duplicate_cell":
        duplicate = deepcopy(reference["cells"][0])
        duplicate["cell_id"] = "duplicate-footprint"
        reference["cells"].append(duplicate)
    elif mode == "collapsed_quad":
        ring = reference["cells"][0]["geometry"]["coordinates"][0]
        ring[1] = [(ring[0][axis] + ring[2][axis]) / 2 for axis in (0, 1)]
    elif mode == "residual":
        reference["cells"][0]["internal_residual_axis_ids"] = ["v5"]
    elif mode in ("overlap", "near_corner"):
        ring = reference["cells"][0]["geometry"]["coordinates"][0]
        point = next(point for point in ring[1:-1] if point[0] == 5)
        point[0] += 1 if mode == "overlap" else 1e-11
    else:
        # A one-nanometre-wide retained bay cannot be assigned uniquely under the
        # declared residual policy: reject ambiguity rather than pick a nearest axis.
        for axis in context["axes"]:
            axis["curve_points"] = [[point[0] * 1e-11, point[1], point[2]] for point in axis["curve_points"]]
        for axis in reference["axes"]:
            axis["geometry"]["coordinates"] = [[point[0] * 1e-11, point[1]] for point in axis["geometry"]["coordinates"]]
        lookup = {axis["axis_id"]: axis for axis in reference["axes"]}
        for cell in reference["cells"]:
            cell["geometry"]["coordinates"] = [[[point[0] * 1e-11, point[1]] for point in ring]
                                                    for ring in cell["geometry"]["coordinates"]]
            cell["boundary_axes"] = [deepcopy(lookup[axis["axis_id"]]) for axis in cell["boundary_axes"]]
    with pytest.raises(PositionAtlasUnavailable):
        build_position_atlas(observation)
