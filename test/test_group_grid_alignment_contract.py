"""Check named finite-axis facts and degenerate Body publication contracts."""

from dataclasses import replace
import json
import math

import pytest
from shapely.geometry import Point, shape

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
    result = package.run_group_grid_alignment_package(**inputs)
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
