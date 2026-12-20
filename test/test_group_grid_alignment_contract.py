"""Check finite-source geometry, paired mathematics and independent channel contracts."""

from dataclasses import replace
from itertools import pairwise
import json
import math
from unittest.mock import patch

import pytest
from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, Point, Polygon, box, mapping, shape
from shapely.ops import unary_union

from ..features import group_grid_alignment as kernel
from ..features import group_grid_alignment_evidence_package as package
from ..features.field_core import deserialize_evidence_package_output, serialize_evidence_package_output
from ..features.group_distance import _shape
from .test_group_grid_alignment_package_contract import synthetic_frame_inputs


def _calculate(inputs, **changes):
    """Evaluate fixture facts through the public kernel with explicit completeness."""
    values = {key: inputs[key] for key in (
        "grid", "axes", "groups", "axis_envelopes", "group_completeness")}
    return kernel.calculate_group_grid_alignment(
        **{**values, **changes}, analysis_plane=inputs["package_planes"][0])


def _open(inputs):
    """Delete the right source axis from both successful and declared inventories."""
    grid = inputs["grid"]
    declared = {family: tuple(row for row in rows if row["axis_id"] != "v10")
                for family, rows in grid.provenance["declared_axes"].items()}
    return {**inputs, "axes": tuple(axis for axis in inputs["axes"] if axis.id != "v10"),
            "grid": replace(grid, axis_refs=tuple(ref for ref in grid.axis_refs if ref != "v10"),
                            provenance={**grid.provenance, "declared_axes": declared})}


def _body(inputs, exterior, holes=()):
    """Replace only the Body coordinates, retaining the original group identity."""
    group, = inputs["groups"]
    return {**inputs, "groups": (replace(group, components=({"exterior": exterior, "holes": holes},)),)}


@pytest.mark.parametrize("kind", ("open", "internal", "unlocated"))
def test_unestablished_domains_retain_all_named_axis_distances(synthetic_frame_inputs, kind):
    """Unestablished topology never supplies a pair but preserves independent distances."""
    inputs = synthetic_frame_inputs
    expected = {"u0", "u10", "v0", "v10"}
    if kind == "open":
        inputs = _open(inputs)
        expected.remove("v10")
    else:
        grid = inputs["grid"]
        declared = {family: list(rows) for family, rows in grid.provenance["declared_axes"].items()}
        row = {**declared["UAxes"][0], "axis_id": "internal", "source_id": "source:internal",
               "curve_source_id": "curve:internal"}
        axes = inputs["axes"]
        refs = grid.axis_refs
        if kind == "internal":
            axis = replace(axes[0], id="internal", source_id="source:internal",
                           curve_points=((5, 5, 0), (7, 5, 0)),
                           provenance={**axes[0].provenance, "curve_source_id": "curve:internal"})
            axes = (*axes, axis)
            refs = (*refs, axis.id)
            expected.add("internal")
        else:
            row["extraction_status"] = "not_available"
        declared["UAxes"].append(row)
        inputs = {**inputs, "axes": axes,
                  "grid": replace(grid, axis_refs=refs, provenance={**grid.provenance, "declared_axes": declared})}
    result = _calculate(inputs)
    channels = result["groups"]["group"]["channels"]
    assert channels["direction_deviation"]["whole_group_mean_degrees"] is None
    for channel in ("axis_position_u", "axis_position_v"):
        entries = channels[channel]["entries"]
        assert entries
        assert channels[channel]["status"] == "partial"
        assert channels[channel]["covered_area_m2"] == 0
        assert channels[channel]["coverage"] == 0
        entry, = entries
        assert (entry["cell_id"] is None) == (kind == "open")
        reading = kernel.read_axis_position(entry, (1.5, 1.5))
        assert reading["status"] != "computed" and reading["ratio"] is None
        family_ids = ({axis_id for axis_id in expected if axis_id.startswith("u") or axis_id == "internal"}
                      if channel.endswith("_u") else {axis_id for axis_id in expected if axis_id.startswith("v")})
        assert {row["axis_id"] for row in reading["distances"]} == family_ids
        assert all(row["distance_m"] >= 0 for row in reading["distances"])
        expected_distances = {"u0": 1.5, "u10": 8.5, "v0": 1.5, "v10": 8.5,
                              "internal": math.sqrt(24.5)}
        assert {row["axis_id"]: row["distance_m"] for row in reading["distances"]} == pytest.approx(
            {axis_id: expected_distances[axis_id] for axis_id in family_ids})
        assert kernel.read_axis_position(entry, (8, 8))["status"] == "not_available"
    if kind == "internal":
        assert "internal" in result["reference"]["cells"][0]["internal_residual_axis_ids"]
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("fault", ("placement", "unit", "source", "family", "plane"))
def test_untrusted_axes_keep_original_facts_without_numeric_metres(synthetic_frame_inputs, fault):
    """A locally readable polyline is insufficient evidence of world/SI registration."""
    inputs = _open(synthetic_frame_inputs)
    grid = inputs["grid"]
    bad_ids = {axis.id for axis in inputs["axes"]}
    if fault in {"placement", "unit"}:
        inputs["grid"] = replace(grid, provenance={**grid.provenance, **(
            {"placement_reliable": False} if fault == "placement" else {"length_unit": "unknown"})})
    else:
        first, *rest = inputs["axes"]
        changes = {"source": {"source_id": "unmatched-source"}, "family": {"list_identifier": "VAxes"},
                   "plane": {"curve_points": ((0, 0, 0), (10, 0, 1))}}[fault]
        inputs["axes"] = (replace(first, **changes), *rest)
        bad_ids = {first.id}
    result = _calculate(inputs)
    rejected = result["reference"]["untrusted_axes"]
    assert {row["axis_id"] for row in rejected} >= bad_ids
    assert all(row["reason"] and row["original_axis"] for row in rejected)
    for channel in ("axis_position_u", "axis_position_v"):
        entry, = result["groups"]["group"]["channels"][channel]["entries"]
        reading = kernel.read_axis_position(entry, (1.5, 1.5))
        assert bad_ids.isdisjoint(row["axis_id"] for row in reading["distances"])
        assert reading["ratio"] is None


@pytest.mark.parametrize("exterior,point,kind", (
    (((1, 1), (2, 1), (3, 1)), (1.5, 1), "LineString"),
    (((1, 1), (1, 1), (1, 1)), (1, 1), "Point"),
))
def test_zero_area_body_preserves_exact_domain_and_distances(synthetic_frame_inputs, exterior, point, kind):
    """Finite point/line facts have no area ratios or direction summaries."""
    result = _calculate(_body(synthetic_frame_inputs, exterior))
    group = result["groups"]["group"]
    assert shape(group["geometry"]).geom_type == kind
    channels = group["channels"]
    area = channels["bay_overlap"]
    assert area["group_area_m2"] == area["known_geometry_area_m2"] == 0
    assert area["coverage"] is None and area["coverage_complete"] is False
    assert area["reason"] and area["entries"]
    for channel in ("axis_position_u", "axis_position_v"):
        data = channels[channel]
        assert data["coverage"] is None and data["reason"]
        entry, = data["entries"]
        assert shape(entry["domain"]).covers(Point(point))
        reading = kernel.read_axis_position(entry, point)
        assert len(reading["distances"]) == 2
        assert reading["ratio"] is None and reading["reason"]
        assert kernel.read_axis_position(entry, (8, 8))["status"] == "not_available"
    assert channels["direction_coverage"]["coverage"] is None
    assert channels["direction_coverage"]["coverage_complete"] is False
    assert channels["direction_deviation"]["whole_group_mean_degrees"] is None
    assert channels["direction_deviation"]["covered_mean_degrees"] is None
    with pytest.raises(ValueError):
        _shape(({"exterior": exterior, "holes": ()},))
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("exterior,holes", (
    (((1, 1), (2, 2), (1, 2), (2, 1)), ()),
    (((1, 1), (2, 1), (3, 1)), (((1, 1), (2, 1), (3, 1)),)),
    (((0, 0), (4, 0), (4, 4), (0, 4)), (((1, 1), (2, 2), (1, 2), (2, 1)),)),
))
def test_malformed_body_stays_invalid(synthetic_frame_inputs, exterior, holes):
    """No invalid ring, hole or nonfinite input is repaired into accepted Body facts."""
    result = _calculate(_body(synthetic_frame_inputs, exterior, holes))
    assert all(data["status"] == "invalid" for name, data in result["groups"]["group"]["channels"].items()
               if name != "grid_reference")
    json.dumps(result, allow_nan=False)


def test_mixed_bad_component_is_not_dropped(synthetic_frame_inputs):
    """A valid component cannot conceal a malformed component in a complete Body."""
    group, = synthetic_frame_inputs["groups"]
    bad = {"exterior": ((1, 1), (2, 2), (1, 2), (2, 1)), "holes": ()}
    result = _calculate(synthetic_frame_inputs, groups=(replace(group, components=(*group.components, bad)),))
    assert result["groups"]["group"]["channels"]["bay_overlap"]["status"] == "invalid"


def test_nonfinite_body_rejected_at_typed_and_parser_boundaries(synthetic_frame_inputs):
    """Nonfinite Body coordinates cannot enter typed facts or bypass the local parser."""
    exterior = ((1, 1), (2, 1), (math.inf, 1))
    with pytest.raises(ValueError):
        _body(synthetic_frame_inputs, exterior)
    with pytest.raises(ValueError):
        kernel._body_shape(({"exterior": exterior, "holes": ()},))


def test_each_family_owns_its_pair_and_facts_only_domain(synthetic_frame_inputs):
    """Three U identities do not erase reliable V positions or add pair coverage."""
    inputs = synthetic_frame_inputs
    first = inputs["axes"][0]
    copy = replace(first, id="u-copy", source_id="source:u-copy", provenance={
        **first.provenance, "curve_source_id": "curve:u-copy"})
    grid = inputs["grid"]
    declared = {family: list(rows) for family, rows in grid.provenance["declared_axes"].items()}
    declared["UAxes"].append({**declared["UAxes"][0], "axis_id": copy.id,
                             "source_id": copy.source_id, **copy.provenance})
    result = _calculate(inputs, axes=(*inputs["axes"], copy), grid=replace(
        grid, axis_refs=(*grid.axis_refs, copy.id), provenance={**grid.provenance, "declared_axes": declared}))
    channels = result["groups"]["group"]["channels"]
    u, v = channels["axis_position_u"], channels["axis_position_v"]
    assert u["coverage"] == 0 and v["coverage"] == 1
    assert len(u["entries"]) == len(v["entries"]) == 1
    assert len(kernel.read_axis_position(u["entries"][0], (1.5, 1.5))["distances"]) == 3
    assert kernel.read_axis_position(v["entries"][0], (1.5, 1.5))["status"] == "computed"


def test_facts_only_remainder_excludes_reliable_pair_domain(synthetic_frame_inputs):
    """Crossing the finite cell edge partitions occupied positions without double coverage."""
    inputs = _body(synthetic_frame_inputs, ((9, 1), (11, 1), (11, 2), (9, 2)))
    channels = _calculate(inputs)["groups"]["group"]["channels"]
    for channel in ("axis_position_u", "axis_position_v"):
        data = channels[channel]
        reliable, facts = data["entries"]
        assert reliable["status"] == "computed" and facts["status"] != "computed"
        assert facts["cell_id"] is None
        assert data["coverage"] == .5 and data["covered_area_m2"] == 1
        assert shape(facts["domain"]).intersection(shape(reliable["domain"])).area == 0
        assert kernel.read_axis_position(facts, (10.5, 1.5))["ratio"] is None


def test_double_zero_and_empty_reference_do_not_invent_coverage(synthetic_frame_inputs):
    """Two finite coincident distances remain known even when their ratio is undefined."""
    inputs = _open(synthetic_frame_inputs)
    u0 = inputs["axes"][0]
    coincident = replace(u0, id="u-copy", source_id="source:u-copy",
                         provenance={**u0.provenance, "curve_source_id": "curve:u-copy"})
    grid = inputs["grid"]
    declared = {family: list(rows) for family, rows in grid.provenance["declared_axes"].items()}
    declared["UAxes"].append({**declared["UAxes"][0], "axis_id": coincident.id,
                             "source_id": coincident.source_id, **coincident.provenance})
    inputs = {**inputs, "axes": (u0, coincident, inputs["axes"][2]),
              "grid": replace(grid, axis_refs=(u0.id, coincident.id, "v0"), provenance={
                  **grid.provenance, "declared_axes": {**declared, "UAxes": (declared["UAxes"][0], declared["UAxes"][-1])}})}
    result = _calculate(_body(inputs, ((1, 0), (1, 0), (1, 0))))
    channels = result["groups"]["group"]["channels"]
    entry, = channels["axis_position_u"]["entries"]
    reading = kernel.read_axis_position(entry, (1, 0))
    assert [row["distance_m"] for row in reading["distances"]] == [0, 0]
    assert reading["ratio"] is None and reading["reason"]
    assert channels["bay_overlap"]["coverage_complete"] is False
    assert shape(channels["bay_overlap"]["unestablished_geometry"]).covers(Point(1, 0))


@pytest.mark.parametrize("kind", ("open", "line", "point"))
def test_new_entries_roundtrip_all_six_package_channels(synthetic_frame_inputs, kind):
    """The existing package serializer retains the added facts without a new output port."""
    inputs = _open(synthetic_frame_inputs) if kind == "open" else _body(
        synthetic_frame_inputs, ((1, 1), (2, 1), (3, 1)) if kind == "line" else ((1, 1),) * 3)
    result = package.run_group_grid_alignment_package_from_retained_facts(**inputs)
    raw = result["raw_output"]
    saved = json.loads(json.dumps(serialize_evidence_package_output(raw), allow_nan=False))
    assert deserialize_evidence_package_output(saved) == raw
    assert len(raw.outputs) == 6 and result["processed_output"] is None
    positions = [output for output in raw.outputs if output.channel.startswith("axis_position_")]
    assert all(output.observation["entries"] for output in positions)


def test_new_recipe_discloses_geos_numerical_limit(synthetic_frame_inputs):
    """Raw semantic changes invalidate old recipes and disclose robust-overlay limits."""
    result = _calculate(synthetic_frame_inputs)
    assert result["algorithm_version"] == "group-grid-alignment/3"
    assert result["reference"]["topology"]["numeric_note"] == (
        "IEEE finite GEOS operations; no application-level snapping, extension or threshold; "
        "GEOS robust overlay may snap on numerical failure; exact topology is not guaranteed")


def _axes(inputs, specifications):
    """Replace the declared inventory with explicit finite mathematical source axes."""
    prototype = inputs["axes"][0]
    axes, declared = [], {"UAxes": [], "VAxes": [], "WAxes": []}
    for identity, family, points in specifications:
        provenance = {**prototype.provenance, "curve_source_id": "curve:" + identity}
        axis = replace(prototype, id=identity, source_id="source:" + identity, branch_identifier=identity,
                       list_identifier=family, curve_points=points, provenance=provenance)
        axes.append(axis)
        declared[family].append({"axis_id": identity, "source_id": axis.source_id,
                                 "list_identifier": family, "extraction_status": "computed", **provenance})
    grid = inputs["grid"]
    return {**inputs, "axes": tuple(axes), "grid": replace(grid, axis_refs=tuple(axis.id for axis in axes),
            provenance={**grid.provenance, "declared_axes": declared})}


def _specifications(inputs):
    """Read original source identities rather than turn noded segments into new axes."""
    return tuple((axis.id, axis.list_identifier, axis.curve_points) for axis in inputs["axes"])


def _source(inputs, *, angle=0, clarity=.75, plane=None):
    """Vary the retained same-PCA facts without recomputing furniture directions."""
    source, = inputs["axis_envelopes"]
    record, = source.value["channels"]
    observation = {**record.observation, "descriptor": {
        **record.observation["descriptor"], "angle": angle, "strength": clarity}}
    query = replace(source.query, plane=plane.to_dict()) if plane is not None else source.query
    return {**inputs, "axis_envelopes": (replace(source, query=query, value={
        "channels": (replace(record, observation=observation),)}),)}


def _assert_ring_lineage(cell):
    """Require a retained finite source for every segment of every boundary ring."""
    polygon = shape(cell["geometry"])
    sources = [shape(axis["geometry"]) for axis in cell["boundary_axes"]]
    for ring in (polygon.exterior, *polygon.interiors):
        for first, second in pairwise(ring.coords):
            assert any(source.covers(LineString((first, second))) for source in sources)


@pytest.mark.parametrize("case", ("tail", "point", "internal", "open", "contact"))
def test_finite_topology_distinguishes_tails_residuals_open_regions_and_contact(synthetic_frame_inputs, case):
    """Only actual finite topology admits a cell, independently of the Body location."""
    inputs = synthetic_frame_inputs
    specifications = list(_specifications(inputs))
    if case == "tail":
        specifications[0] = ("u0", "UAxes", ((-5, 0, 0), (15, 0, 0)))
    elif case in {"point", "internal"}:
        points = ((10, 10, 0), (12, 12, 0)) if case == "point" else ((7, 7, 0), (9, 7, 0))
        specifications.append((case, "UAxes", points))
    elif case == "open":
        specifications = [row for row in specifications if row[0] != "v10"]
    else:
        inputs = _body(inputs, ((10, 1), (11, 1), (11, 2), (10, 2)))
    result = _calculate(_axes(inputs, specifications))
    cells = result["reference"]["cells"]
    area = result["groups"]["group"]["channels"]["bay_overlap"]
    if case == "open":
        assert cells == [] and area["coverage"] == 0
        assert area["unestablished_geometry"]
    else:
        cell, = cells
        assert cell["area_m2"] == 100
        _assert_ring_lineage(cell)
        if case == "internal":
            assert cell["status"] == "not_available"
            assert cell["internal_residual_axis_ids"] == ["internal"]
            assert area["candidate_intersections"][0]["area_m2"] == 1
            assert area["entries"] == [] and area["coverage_complete"] is False
            assert shape(cell["geometry"]).contains(LineString(((7, 7), (9, 7))))
            assert shape(result["groups"]["group"]["geometry"]).disjoint(LineString(((7, 7), (9, 7))))
        else:
            assert cell["status"] == "computed" and cell["internal_residual_axis_ids"] == []
            assert area["coverage"] == (0 if case == "contact" else 1)
            if case == "contact":
                entry, = area["entries"]
                assert entry["area_m2"] == entry["group_share"] == 0
                assert shape(entry["intersection"]).length == 1


def test_source_reversal_redundant_vertices_and_order_preserve_original_identity(synthetic_frame_inputs):
    """Source serialization choices cannot multiply axes or change finite-cell results."""
    baseline = _calculate(synthetic_frame_inputs)
    specifications = []
    for identity, family, points in reversed(_specifications(synthetic_frame_inputs)):
        first, last = points
        middle = tuple((first[i] + last[i]) / 2 for i in range(3))
        specifications.append((identity, family, (last, middle, middle, first)))
    changed = _calculate(_axes(synthetic_frame_inputs, specifications))
    assert len(changed["reference"]["axes"]) == 4
    assert {axis["axis_id"] for axis in changed["reference"]["axes"]} == {"u0", "u10", "v0", "v10"}
    before, = baseline["reference"]["cells"]
    after, = changed["reference"]["cells"]
    assert (after["cell_id"], after["area_m2"]) == (before["cell_id"], before["area_m2"])
    assert shape(after["geometry"]).equals(shape(before["geometry"]))
    assert {axis["axis_id"]: axis for axis in after["boundary_axes"]} == {
        axis["axis_id"]: axis for axis in before["boundary_axes"]}
    for family in ("UAxes", "VAxes", "WAxes"):
        assert set(after["axis_families"][family]) == set(before["axis_families"][family])
    before_channels, after_channels = (result["groups"]["group"]["channels"] for result in (baseline, changed))
    for key in ("group_area_m2", "covered_area_m2", "coverage", "coverage_complete", "maximum_bay_share"):
        assert before_channels["bay_overlap"][key] == after_channels["bay_overlap"][key]
    assert before_channels["direction_deviation"]["whole_group_mean_degrees"] == after_channels["direction_deviation"]["whole_group_mean_degrees"]
    for channel in ("axis_position_u", "axis_position_v"):
        first, second = (kernel.read_axis_position(data[channel]["entries"][0], (1.5, 1.5))
                         for data in (before_channels, after_channels))
        assert {row["axis_id"]: row["distance_m"] for row in first["distances"]} == {
            row["axis_id"]: row["distance_m"] for row in second["distances"]}
    duplicate = _calculate(synthetic_frame_inputs, axes=(*synthetic_frame_inputs["axes"], synthetic_frame_inputs["axes"][0]))
    assert len(duplicate["reference"]["axes"]) == 4
    assert duplicate["reference"]["cells"] == baseline["reference"]["cells"]


def test_coincident_cross_family_axis_retains_identity_without_inventing_a_four_axis_pair(synthetic_frame_inputs):
    """Coincident physical geometry cannot erase a distinct source or its conflicting family role."""
    inputs = _axes(synthetic_frame_inputs, (*_specifications(synthetic_frame_inputs),
                   ("conflicting-v", "VAxes", ((0, 0, 0), (10, 0, 0)))))
    result = _calculate(inputs)
    cell, = result["reference"]["cells"]
    assert len(result["reference"]["axes"]) == len(cell["boundary_axes"]) == 5
    assert {axis["axis_id"] for axis in cell["boundary_axes"]} == {"u0", "u10", "v0", "v10", "conflicting-v"}
    channels = result["groups"]["group"]["channels"]
    assert channels["bay_overlap"]["coverage"] == channels["axis_position_u"]["coverage"] == 1
    assert channels["axis_position_v"]["coverage"] == 0
    assert channels["direction_deviation"]["whole_group_mean_degrees"] is None


@pytest.mark.parametrize("case", ("diagonal", "boundary", "nested"))
def test_w_axes_and_nested_rings_keep_all_source_lineage_and_independent_area(synthetic_frame_inputs, case):
    """W and inner rings remain physical source boundaries rather than discarded decoration."""
    specifications = list(_specifications(synthetic_frame_inputs))
    if case == "diagonal":
        specifications.append(("w", "WAxes", ((0, 0, 0), (10, 10, 0))))
    elif case == "boundary":
        specifications.append(("w", "WAxes", ((0, 0, 0), (10, 0, 0))))
    else:
        for index, (first, second) in enumerate(pairwise(((3, 3, 0), (7, 3, 0), (7, 7, 0), (3, 7, 0), (3, 3, 0)))):
            specifications.append(("inner" + str(index), "WAxes", (first, second)))
    inputs = _axes(_body(synthetic_frame_inputs, ((1, 1), (9, 1), (9, 9), (1, 9)),
                              (((4, 4), (6, 4), (6, 6), (4, 6)),)), specifications)
    result = _calculate(inputs)
    cells = result["reference"]["cells"]
    assert len(cells) == (1 if case == "boundary" else 2)
    assert all(cell["status"] == "computed" for cell in cells)
    assert sum(cell["area_m2"] for cell in cells) == 100
    assert unary_union([shape(cell["geometry"]) for cell in cells]).equals(box(0, 0, 10, 10))
    for cell in cells:
        _assert_ring_lineage(cell)
        assert cell["axis_families"]["WAxes"]
    if case == "nested":
        assert sorted(len(shape(cell["geometry"]).interiors) for cell in cells) == [0, 1]
        assert sorted(cell["area_m2"] for cell in cells) == [16, 84]
    area = result["groups"]["group"]["channels"]["bay_overlap"]
    expected_body = box(1, 1, 9, 9).difference(box(4, 4, 6, 6))
    assert expected_body.area == area["group_area_m2"] == area["covered_area_m2"] == 60
    assert sum(entry["area_m2"] for entry in area["entries"]) == 60
    assert area["coverage"] == 1
    assert unary_union([shape(entry["intersection"]) for entry in area["entries"]]).equals(expected_body)
    assert result["groups"]["group"]["channels"]["direction_deviation"]["whole_group_mean_degrees"] is None


def _skew_cell(inputs):
    """Build one actual finite quadrilateral with two nonparallel axes in each family."""
    return _axes(_body(inputs, ((1, 1), (7, 1), (7, 5), (1, 5))), (
        ("south", "UAxes", ((0, 0, 0), (8, 0, 0))),
        ("north", "UAxes", ((0, 6, 0), (12, 8, 0))),
        ("west", "VAxes", ((0, 0, 0), (0, 6, 0))),
        ("east", "VAxes", ((8, 0, 0), (12, 8, 0))),
    ))


@pytest.mark.parametrize("point,distances", (
    ((4, 3), ((3, 22 / math.sqrt(37)), (4, 11 / math.sqrt(5)))),
    ((7, 2), ((2, 31 / math.sqrt(37)), (7, 4 / math.sqrt(5)))),
    ((11, 7), ((math.sqrt(58), 5 / math.sqrt(37)), (math.sqrt(122), 1 / math.sqrt(5)))),
))
def test_actual_skew_cell_uses_finite_distances_and_both_complete_correspondences(
        synthetic_frame_inputs, point, distances):
    """Independent line equations and endpoint distances determine the actual local pair."""
    inputs = _skew_cell(synthetic_frame_inputs)
    # The endpoint probe needs an occupied domain covering the whole genuine cell.
    inputs = _body(inputs, ((0, 0), (8, 0), (12, 8), (0, 6)))
    result = _calculate(inputs, integration_max_triangles=40)
    cell, = result["reference"]["cells"]
    assert cell["area_m2"] == 68 and cell["status"] == "computed"
    channels = result["groups"]["group"]["channels"]
    u, = channels["axis_position_u"]["entries"]
    v, = channels["axis_position_v"]["entries"]
    angles = ((0, math.degrees(math.atan2(2, 12))), (90, math.degrees(math.atan2(8, 4))))
    expected = []
    for entry, actual_distances, gaps in zip((u, v), distances, angles, strict=True):
        reading = kernel.read_axis_position(entry, point)
        assert [row["distance_m"] for row in reading["distances"]] == pytest.approx(actual_distances)
        assert reading["ratio"] == pytest.approx(actual_distances[0] / sum(actual_distances))
        expected.append(sum(d * gap for d, gap in zip(reversed(actual_distances), gaps, strict=True))
                        / sum(actual_distances))
    a, b = expected
    local = kernel._direction_values(point, u, v, 0)
    assert local["A"] == pytest.approx((a, 90 - b))
    assert local["B"] == pytest.approx((b, 90 - a))
    assert local["main_deviation_degrees"] == pytest.approx(min(a, b))
    assert local["companion_deviation_degrees"] == pytest.approx(90 - max(a, b))
    for family, actual_distances in zip(("u", "v"), distances, strict=True):
        assert local["weights"][family] == pytest.approx([actual_distances[1] / sum(actual_distances),
                                                         actual_distances[0] / sum(actual_distances)])
    assert channels["direction_coverage"]["coverage"] == 1
    assert channels["direction_deviation"]["approximate"] is True


def test_actual_skew_cell_renaming_rotation_and_clarity_keep_geometric_semantics(synthetic_frame_inputs):
    """Family names and PCA confidence cannot change the physical unlabeled direction pair."""
    inputs = _skew_cell(synthetic_frame_inputs)
    result = _calculate(inputs, integration_max_triangles=680)
    baseline = result["groups"]["group"]["channels"]["direction_deviation"]
    swapped = _axes(inputs, ((identity, {"UAxes": "VAxes", "VAxes": "UAxes"}[family], points)
                            for identity, family, points in _specifications(inputs)))
    renamed = _calculate(swapped, integration_max_triangles=680)["groups"]["group"]["channels"]["direction_deviation"]
    rotated = _calculate(_source(inputs, angle=90), integration_max_triangles=680)["groups"]["group"]["channels"]["direction_deviation"]
    faint = _calculate(_source(inputs, clarity=.01), integration_max_triangles=680)["groups"]["group"]["channels"]["direction_deviation"]
    assert renamed["whole_group_mean_degrees"] == pytest.approx(baseline["whole_group_mean_degrees"])
    assert rotated["whole_group_mean_degrees"] == pytest.approx(list(reversed(baseline["whole_group_mean_degrees"])))
    assert faint["whole_group_mean_degrees"] == baseline["whole_group_mean_degrees"]
    local = baseline["local_relations"][0]
    other = renamed["local_relations"][0]
    point = (4, 3)
    before = kernel._direction_values(point, local["axis_position_u"], local["axis_position_v"], 0)
    after = kernel._direction_values(point, other["axis_position_u"], other["axis_position_v"], 0)
    assert before["A"] == after["B"] and before["B"] == after["A"]


def test_skew_holed_body_and_source_reordering_preserve_canonical_partition(synthetic_frame_inputs):
    """Equivalent finite domains retain canonical partition identity across all ring serialization choices."""
    exterior = ((1, 1), (7, 1), (7, 5), (1, 5))
    hole = ((2, 2), (3, 2), (3, 3), (2, 3))
    inputs = _body(_skew_cell(synthetic_frame_inputs), exterior, (hole,))
    baseline = _calculate(inputs, integration_max_triangles=4096)["groups"]["group"]["channels"]
    for reverse in (False, True):
        changed_exterior = exterior[1:] + exterior[:1]
        changed_hole = hole[2:] + hole[:2]
        if reverse:
            changed_exterior, changed_hole = tuple(reversed(changed_exterior)), tuple(reversed(changed_hole))
        changed = _axes(_body(inputs, changed_exterior, (changed_hole,)), reversed(_specifications(inputs)))
        channels = _calculate(changed, integration_max_triangles=4096)["groups"]["group"]["channels"]
        before, after = (data["direction_deviation"] for data in (baseline, channels))
        assert shape(channels["direction_coverage"]["domain"]).equals(shape(baseline["direction_coverage"]["domain"]))
        assert after["initial_partition_identity"] == before["initial_partition_identity"]
        assert after["whole_group_mean_degrees"] == pytest.approx(before["whole_group_mean_degrees"], abs=1e-12)


def test_equal_a_b_preserves_ambiguous_identity_and_both_angles(synthetic_frame_inputs):
    """A correspondence tie retains well-defined pair angles instead of erasing them."""
    data = _calculate(_source(synthetic_frame_inputs, angle=45))["groups"]["group"]["channels"]
    deviation = data["direction_deviation"]
    local, = deviation["local_relations"]
    assert local["A"] == local["B"] == [45, 45]
    assert local["correspondence"] == "ambiguous"
    assert deviation["whole_group_mean_degrees"] == [45, 45]
    point = kernel._direction_values((1.5, 1.5), local["axis_position_u"], local["axis_position_v"], 45)
    assert point["correspondence"] == "ambiguous"
    assert [point["main_deviation_degrees"], point["companion_deviation_degrees"]] == [45, 45]


def test_parallel_rotated_pca_plane_transforms_but_unrelated_plane_is_unavailable(synthetic_frame_inputs):
    """The same source vector is rotated between plane bases, never flattened from another plane."""
    plane = synthetic_frame_inputs["package_planes"][0]
    quarter_turn = replace(plane, name="rotated-source", identity="rotated-source", basis=((0, 1, 0), (-1, 0, 0), (0, 0, 1)))
    result = _calculate(_source(synthetic_frame_inputs, angle=0, plane=quarter_turn))
    axis = result["groups"]["group"]["channels"]["direction_deviation"]["axis"]
    assert axis["main_angle_degrees"] == 90 and axis["companion_angle_degrees"] == 0
    unrelated = replace(plane, name="vertical-source", identity="vertical-source", basis=((1, 0, 0), (0, 0, 1), (0, -1, 0)))
    channels = _calculate(_source(synthetic_frame_inputs, plane=unrelated))["groups"]["group"]["channels"]
    assert channels["direction_deviation"]["whole_group_mean_degrees"] is None
    assert "nonparallel_planes" in channels["direction_deviation"]["axis"]["reason"]
    assert channels["bay_overlap"]["coverage"] == channels["axis_position_u"]["coverage"] == 1


def test_different_source_depths_and_unlocated_failures_never_certify_projected_cells(synthetic_frame_inputs):
    """Coincident XY footprints cannot splice depth-separated or unread source axes into a Grid."""
    for fault in ("depth", "failed"):
        inputs = synthetic_frame_inputs
        if fault == "depth":
            specifications = list(_specifications(inputs))
            identity, family, points = specifications[0]
            specifications[0] = (identity, family, tuple((x, y, 2) for x, y, _ in points))
            inputs = _axes(inputs, specifications)
            expected = "axes_at_different_depths_cannot_form_one_projected_grid"
        else:
            grid = inputs["grid"]
            declared = {family: list(rows) for family, rows in grid.provenance["declared_axes"].items()}
            declared["WAxes"].append({"axis_id": "unread", "list_identifier": "WAxes",
                                      "extraction_status": "not_available"})
            inputs = {**inputs, "grid": replace(grid, provenance={**grid.provenance, "declared_axes": declared})}
            expected = "unlocated_failed_or_missing_axis_keeps_grid_admission_unknown"
        result = _calculate(inputs)
        assert expected in result["reference"]["reasons"]
        assert result["reference"]["source_relative_complete"] is False
        assert all(cell["status"] != "computed" for cell in result["reference"]["cells"])
        channels = result["groups"]["group"]["channels"]
        assert channels["bay_overlap"]["coverage"] is None
        assert channels["direction_deviation"]["whole_group_mean_degrees"] is None


def _prescribed_entries(domain, *, constant=None):
    """Prescribe finite distance fields solely for algebra and quadrature, not genuine cells."""
    records = (
        (("ux", ((0, 0), (0, 10)), 90), ("uy", ((0, 0), (10, 0)), 0)),
        (("v0", ((0, -10), (10, -10)), 0), ("v1", ((0, 10), (10, 10)), 0)),
    )
    entries = []
    for family_index, axes in enumerate(records):
        entries.append({"cell_id": "prescribed-integration-domain", "status": "computed", "domain": mapping(domain),
                        "axes": [{"axis_id": identity, "geometry": mapping(LineString(points)),
                                  "angle_degrees": constant[family_index] if constant else angle}
                                 for identity, points, angle in axes]})
    return tuple(entries)


def test_prescribed_formula_and_constant_field_direct_area_mean():
    """The agreed paired formula and unequal-area mean are checked against hand arithmetic."""
    first, second = box(1, 1, 4, 2), box(1, 3, 2, 4)
    u, v = _prescribed_entries(first)
    # Distances 1 and 4 give weights .8/.2; the second U gap is prescribed as 30 degrees.
    u["axes"][0]["geometry"] = mapping(LineString(((0, 0), (10, 0))))
    u["axes"][1].update(geometry=mapping(LineString(((0, 5), (10, 5)))), angle_degrees=30)
    u["axes"][0]["angle_degrees"] = 0
    for axis in v["axes"]:
        axis["angle_degrees"] = 70
    local = kernel._direction_values((2, 1), u, v, 0)
    assert local["weights"]["u"] == [.8, .2]
    assert local["A"] == [6, 20] and local["B"] == [70, 84]
    pieces = []
    for domain, angles in ((first, (6, 90)), (second, (18, 78))):
        u, v = _prescribed_entries(domain, constant=angles)
        pieces.append(({"cell_id": "constant-prescription"}, domain, u, v))
    result = kernel._integrate_direction(pieces, 0, 1)
    assert result["covered_mean_degrees"] == [9, 3]
    assert result["approximate"] is False and result["evaluation_count"] == result["completed_rounds"] == 0
    assert result["termination_reason"] == "constant_field_direct_area_weight"


@pytest.mark.parametrize("budget,work,rounds", ((7, 0, 0), (8, 8, 1), (39, 8, 1), (40, 40, 2)))
def test_true_holed_domain_partition_and_complete_round_budget(synthetic_frame_inputs, budget, work, rounds):
    """Eight real domain triangles cover area twelve; incomplete rounds publish no partial estimate."""
    domain = Polygon(((0, 0), (4, 0), (4, 4), (0, 4)), (((1, 1), (3, 1), (3, 3), (1, 3)),))
    triangles = tuple(constrained_delaunay_triangles(domain).geoms)
    assert domain.area == 12 and len(triangles) == 8
    assert sum(triangle.area for triangle in triangles) == 12
    assert unary_union(triangles).symmetric_difference(domain).area == 0
    u, v = _prescribed_entries(domain)
    result = kernel._integrate_direction([({"cell_id": "prescribed-hole"}, domain, u, v)], 0, budget)
    assert result["evaluation_count"] == work and result["completed_rounds"] == rounds
    assert (result["covered_mean_degrees"] is None) == (budget == 7)
    assert result["local_relations"][0]["area_m2"] == 12
    # The producer observes this same true holed Body inside an actual finite oblique cell.
    inputs = _body(_skew_cell(synthetic_frame_inputs), ((0, 0), (4, 0), (4, 4), (0, 4)),
                   (((1, 1), (3, 1), (3, 3), (1, 3)),))
    real = _calculate(inputs, integration_max_triangles=budget)["groups"]["group"]["channels"]
    assert real["bay_overlap"]["group_area_m2"] == real["bay_overlap"]["covered_area_m2"] == 12
    assert real["bay_overlap"]["coverage"] == real["direction_coverage"]["coverage"] == 1
    assert real["direction_deviation"]["evaluation_count"] == work
    assert real["direction_deviation"]["completed_rounds"] == rounds
    assert shape(real["direction_coverage"]["domain"]).symmetric_difference(domain).area == 0


def test_prescribed_symmetric_integral_has_analytic_pair_mean():
    """Symmetry of x/(x+y) on [1,2] squared gives the independent exact mean 1/2."""
    domain = box(1, 1, 2, 2)
    u, v = _prescribed_entries(domain)
    result = kernel._integrate_direction([({"cell_id": "prescribed-square"}, domain, u, v)], 0, 682)
    assert result["covered_mean_degrees"] == pytest.approx([0, 45], abs=1e-12)
    assert result["approximate"] is True


def test_skew_grid_reuses_axis_lines_and_angles_across_refinement(synthetic_frame_inputs):
    """Increasing the point budget must not multiply finite-axis preparation work."""
    inputs = _skew_cell(synthetic_frame_inputs)
    with (patch.object(kernel, "shape", wraps=kernel.shape) as build_line,
          patch.object(kernel, "_angle_gap", wraps=kernel._angle_gap) as gap):
        group = _calculate(inputs, integration_max_triangles=682)["groups"]["group"]
    reading = group["channels"]["direction_deviation"]
    assert reading["status"] == "computed" and reading["evaluation_count"] == 682
    assert (build_line.call_count, gap.call_count) == (0, 4)


def test_zero_first_family_distance_precedes_later_geometry_errors():
    """A failed U family must not force construction of unrelated V geometry."""
    domain = Polygon(((0., 0.), (3., 0.), (0., 3.)))
    u, v = _prescribed_entries(domain)
    for axis in u["axes"]:
        axis["geometry"] = mapping(LineString(((0., 0.), (3., 3.))))
    del v["axes"][0]["geometry"]
    with pytest.raises(ValueError, match="both_finite_axis_distances_are_zero"):
        kernel._direction_values((1., 1.), u, v, 0)
    value = kernel._integrate_direction([({"cell_id": "degenerate"}, domain, u, v)], 0, 1)
    assert value["status"] == "not_available" and value["reason"] == "both_finite_axis_distances_are_zero"


def test_prescribed_holed_varying_integral_matches_independent_midpoint_diagnostic():
    """Dense midpoint arithmetic checks precision without claiming a certified production error bound."""
    domain = box(1, 1, 5, 4).difference(box(2, 2, 3, 3))
    u, v = _prescribed_entries(domain)
    result = kernel._integrate_direction([({"cell_id": "prescribed-asymmetric-hole"}, domain, u, v)], 0, 4096)
    # A .01 lattice aligns to all rectangle/hole edges, so sample areas are equal and exact in count.
    values = []
    for i in range(400):
        x = 1 + (i + .5) / 100
        for j in range(300):
            y = 1 + (j + .5) / 100
            if not (2 < x < 3 and 2 < y < 3):
                values.append(90 * x / (x + y))
    assert len(values) == 110000 and domain.area == 11
    reference = math.fsum(values) / len(values)
    difference = abs(result["covered_mean_degrees"][1] - reference)
    print(f"midpoint diagnostic: reference={reference:.12f}; quadrature={result['covered_mean_degrees'][1]:.12f}; difference={difference:.12g}")
    assert result["covered_mean_degrees"][0] == 0
    assert difference < .005


def test_domain_ring_component_order_and_repartition_preserve_supported_results(synthetic_frame_inputs):
    """Canonical geometry order is stable; different finite quadratures agree numerically, not bitwise."""
    inputs = _skew_cell(synthetic_frame_inputs)
    group, = inputs["groups"]
    first = {"exterior": ((1, 1), (3, 1), (3, 5), (1, 5)), "holes": ()}
    second = {"exterior": ((5, 1), (7, 1), (7, 5), (5, 5)), "holes": ()}
    together = _calculate(inputs, integration_max_triangles=4096)["groups"]["group"]["channels"]["direction_deviation"]
    original = _calculate(inputs, groups=(replace(group, components=(first, second)),),
                          integration_max_triangles=4096)["groups"]["group"]["channels"]["direction_deviation"]
    variant = replace(group, components=tuple({**component, "exterior": tuple(reversed(
        component["exterior"][1:] + component["exterior"][:1]))} for component in (second, first)))
    reordered = _calculate(inputs, groups=(variant,), integration_max_triangles=4096)["groups"]["group"]["channels"]["direction_deviation"]
    assert reordered["initial_partition_identity"] == original["initial_partition_identity"]
    assert reordered["whole_group_mean_degrees"] == original["whole_group_mean_degrees"]
    local, = together["local_relations"]
    u, v = local["axis_position_u"], local["axis_position_v"]
    first = {"exterior": ((1, 1), (4, 1), (4, 5), (1, 5)), "holes": ()}
    second = {"exterior": ((4, 1), (7, 1), (7, 5), (4, 5)), "holes": ()}
    pieces = [({"cell_id": "same-field-piece"}, shape({"type": "Polygon", "coordinates": [component["exterior"]]}), u, v)
              for component in (first, second)]
    divided = kernel._integrate_direction(pieces, 0, 4096)
    assert sum(piece[1].area for piece in pieces) == shape(local["domain"]).area == 24
    assert divided["covered_mean_degrees"] == pytest.approx(together["whole_group_mean_degrees"], abs=.005)
