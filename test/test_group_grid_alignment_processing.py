"""Verify two descriptive Grid summaries through the public processing port."""

from dataclasses import replace
import json
import math

import pytest
from shapely.geometry import GeometryCollection, LineString, Polygon, box, mapping
from shapely.ops import unary_union

from ..features import group_grid_alignment_evidence_package as package_module
from ..features.field_core import (
    FieldResultStatus, deserialize_evidence_processed_output,
    serialize_evidence_package_output, serialize_evidence_processed_output,
)
from .test_group_grid_alignment_package_contract import synthetic_frame_inputs


def _builder(**parameters):
    """Resolve the new public builder without hiding the initial missing-feature failure."""
    from ..features.group_grid_alignment_processing import build_group_grid_alignment_processor

    return build_group_grid_alignment_processor(**parameters)


def _raw(inputs, geometry=None):
    """Publish real raw facts in a unit mathematical bay without extracting any IFC."""
    axes = tuple(replace(axis, curve_points=tuple(tuple(value / 10 for value in point)
                                                 for point in axis.curve_points))
                 for axis in inputs["axes"])
    group, = inputs["groups"]
    geometry = box(0, 0, 1, 1) if geometry is None else geometry
    components = tuple({"exterior": tuple(piece.exterior.coords),
                        "holes": tuple(tuple(ring.coords) for ring in piece.interiors)}
                       for piece in (geometry.geoms if hasattr(geometry, "geoms") else (geometry,)))
    return package_module.run_group_grid_alignment_package_from_retained_facts(**{
        **inputs, "axes": axes, "groups": (replace(group, components=components),),
    })["raw_output"]


def _readings(raw):
    """Index one group's channels for focused public-output assertions."""
    return {record.channel: record for record in raw.outputs}


def _change(raw, channel, *, status=None, **values):
    """Make controlled mathematical raw fixtures while retaining original source envelopes."""
    outputs = []
    for record in raw.outputs:
        if record.channel == channel:
            state = record.status if status is None else FieldResultStatus(status)
            record = replace(record, observation={**record.observation, **values}, status=state,
                             explanation="controlled mathematical fixture" if state is not FieldResultStatus.COMPUTED else "")
        outputs.append(record)
    return replace(raw, outputs=tuple(outputs))


def _positions(raw, channel, pieces, *, group_area=1, status="computed"):
    """Supply explicit occupied domains and finite axis pairs, independent of cell labels."""
    original = _readings(raw)[channel].observation
    prototype = original["entries"][0]
    entries = tuple({**prototype, "cell_id": cell_id, "domain": mapping(domain),
                     "area_m2": domain.area, "axes": axes, "status": "computed"}
                    for cell_id, domain, axes in pieces)
    domain = unary_union([shape for _, shape, _ in pieces])
    return _change(raw, channel, status=status, entries=entries, group_area_m2=group_area,
                   covered_area_m2=domain.area, coverage=domain.area / group_area if group_area else None)


def _process(raw, **parameters):
    """Run the real generic processing handoff before Task 2 adds factory configuration."""
    package = replace(package_module.build_group_grid_alignment_evidence_package(),
                      output_processor=_builder(**parameters))
    processed = package.process_output(raw, package_freshness="fresh")
    assert processed.error_code is None, processed.explanation
    return processed


@pytest.mark.parametrize("extent,expected", ((0.2, 0.8), (1, 0.5)))
def test_unit_bay_literal_imbalance_oracles(synthetic_frame_inputs, extent, expected):
    """Averages must integrate both families rather than a centroid or bay share."""
    processed = _process(_raw(synthetic_frame_inputs, box(0, 0, extent, extent)))
    output = _readings(processed)["axis_distance_imbalance"]
    assert output.observation == pytest.approx(expected, abs=1e-3)
    assert output.status is FieldResultStatus.COMPUTED
    assert output.provenance["scope"] == "whole"
    assert output.provenance["coverage_complete"] is True
    assert output.provenance["numerical_diagnostics"]["approximate"] is True


def test_centered_occupied_square_integrates_absolute_values(synthetic_frame_inputs):
    """A symmetric footprint has positive imbalance despite its equal-distance centroid."""
    output = _readings(_process(_raw(synthetic_frame_inputs, box(.4, .4, .6, .6))))["axis_distance_imbalance"]
    assert output.observation == pytest.approx(.1, abs=1e-3)
    assert output.provenance["numerical_diagnostics"]["refinement_difference"] is not None


def test_equal_opposite_side_domains_do_not_cancel(synthetic_frame_inputs):
    """Both families must average .9 before their two-family mean can be .9."""
    corners = unary_union([box(x, y, x + .1, y + .1) for x in (0, .9) for y in (0, .9)])
    output = _readings(_process(_raw(synthetic_frame_inputs, corners)))["axis_distance_imbalance"]
    assert output.observation == pytest.approx(.9, abs=1e-3)
    one_family = unary_union([box(0, .4, .1, .6), box(.9, .4, 1, .6)])
    output = _readings(_process(_raw(synthetic_frame_inputs, one_family)))["axis_distance_imbalance"]
    assert output.observation == pytest.approx(.5, abs=1e-3)


@pytest.mark.parametrize("pair,expected", (((0, 30), 1 / 3), ((15, 15), 1 / 3), ((0, 0), 0), ((45, 45), 1)))
def test_existing_paired_direction_means_have_literal_normalization(synthetic_frame_inputs, pair, expected):
    """The pair total is divided by 90 without an extra average or skew subtraction."""
    raw = _change(_raw(synthetic_frame_inputs), "direction_deviation",
                  covered_mean_degrees=pair, whole_group_mean_degrees=pair)
    output = _readings(_process(raw))["paired_direction_deviation"]
    assert output.observation == pytest.approx(expected)
    assert output.status is FieldResultStatus.COMPUTED
    assert output.provenance["scope"] == "whole"
    assert output.provenance["numerical_diagnostics"]["method"] == "constant_exact_area_weight"
    assert output.provenance["numerical_diagnostics"]["triangle_budget"] == 4096


@pytest.mark.parametrize("pair", ((0,), (0, 0, 0), (True, 0), (-1, 0), (91, 0), (50, 50),
                                  (math.inf, 0), (math.nan, 0), "00"))
def test_malformed_direction_pairs_are_invalid_without_erasing_b(synthetic_frame_inputs, pair):
    """Invalid angles cannot be clipped, silently averaged or downgraded to a partial number."""
    # Nonfinite facts cannot enter the shared JSON-safe record, so use finite malformed pairs here.
    if isinstance(pair, tuple) and any(isinstance(value, float) and not math.isfinite(value) for value in pair):
        with pytest.raises(ValueError):
            _change(_raw(synthetic_frame_inputs), "direction_deviation", covered_mean_degrees=pair)
        return
    raw = _change(_raw(synthetic_frame_inputs), "direction_deviation", covered_mean_degrees=pair)
    outputs = _readings(_process(raw))
    assert outputs["paired_direction_deviation"].observation is None
    assert outputs["paired_direction_deviation"].status is FieldResultStatus.INVALID
    assert outputs["paired_direction_deviation"].explanation
    assert outputs["axis_distance_imbalance"].observation == pytest.approx(.5, abs=1e-3)


@pytest.mark.parametrize("missing", ("whole_mean", "coverage_complete", "coverage_ratio", "body_area"))
def test_direction_needs_explicit_complete_evidence_for_whole_scope(synthetic_frame_inputs, missing):
    """A valid covered pair stays covered when any whole-domain certificate is absent."""
    raw = _raw(synthetic_frame_inputs)
    if missing == "whole_mean":
        raw = _change(raw, "direction_deviation", whole_group_mean_degrees=None)
    else:
        key = {"coverage_complete": "coverage_complete", "coverage_ratio": "coverage", "body_area": "group_area_m2"}[missing]
        raw = _change(raw, "direction_coverage", **{key: None})
    output = _readings(_process(raw))["paired_direction_deviation"]
    assert output.observation == 0
    assert output.status is FieldResultStatus.PARTIAL
    assert output.provenance["scope"] == "covered"
    assert output.explanation


def test_b_uses_geometric_common_domain_and_its_own_denominator(synthetic_frame_inputs):
    """Different cell labels and family coverages meet geometrically on J only."""
    raw = _raw(synthetic_frame_inputs)
    records = _readings(raw)
    u_axes = records["axis_position_u"].observation["entries"][0]["axes"]
    v_axes = records["axis_position_v"].observation["entries"][0]["axes"]
    raw = _positions(raw, "axis_position_u", (("u-only", box(0, 0, .5, 1), u_axes),), status="partial")
    raw = _positions(raw, "axis_position_v", (("v-other", box(0, 0, 1, .5), v_axes),), status="partial")
    output = _readings(_process(raw))["axis_distance_imbalance"]
    assert output.observation == pytest.approx(.5, abs=1e-3)
    assert output.status is FieldResultStatus.PARTIAL
    assert output.provenance["scope"] == "covered"
    assert output.provenance["covered_area_m2"] == .25
    assert output.provenance["coverage"] == .25


def test_same_reference_split_merged_and_duplicate_domains_are_canonical(synthetic_frame_inputs):
    """Artificial split vertices, labels, ordering and overlap cannot add reference votes."""
    raw = _raw(synthetic_frame_inputs)
    expected = _readings(_process(raw))["axis_distance_imbalance"]
    for reverse in (False, True):
        modified = raw
        for channel in ("axis_position_u", "axis_position_v"):
            axes = _readings(raw)[channel].observation["entries"][0]["axes"]
            axes = tuple(reversed(axes)) if reverse else axes
            pieces = (("right", box(.25, 0, 1, 1), axes), ("left", box(0, 0, .25, 1), axes),
                      ("duplicate", box(0, 0, .25, 1), axes))
            modified = _positions(modified, channel, tuple(reversed(pieces)) if reverse else pieces)
        actual = _readings(_process(modified))["axis_distance_imbalance"]
        assert actual.observation == expected.observation
        assert actual.provenance["numerical_diagnostics"]["initial_partition_identity"] == (
            expected.provenance["numerical_diagnostics"]["initial_partition_identity"])
        assert actual.provenance["covered_area_m2"] == 1


def test_mirror_and_family_swap_preserve_b(synthetic_frame_inputs):
    """Neither spatial mirror nor U/V naming changes the two-family scalar."""
    raw = _raw(synthetic_frame_inputs, box(0, 0, .2, .2))
    baseline = _readings(_process(raw))["axis_distance_imbalance"].observation
    mirror = _raw(synthetic_frame_inputs, box(.8, .8, 1, 1))
    assert _readings(_process(mirror))["axis_distance_imbalance"].observation == pytest.approx(baseline)
    records = _readings(raw)
    swapped = replace(raw, outputs=tuple(replace(record, observation=records[{
        "axis_position_u": "axis_position_v", "axis_position_v": "axis_position_u",
    }[record.channel]].observation) if record.channel in {"axis_position_u", "axis_position_v"} else record
        for record in raw.outputs))
    assert _readings(_process(swapped))["axis_distance_imbalance"].observation == baseline


def test_holes_remain_outside_the_integration_domain(synthetic_frame_inputs):
    """Removing the central quarter leaves the hand-integrated mean 7/12."""
    ring = Polygon(box(0, 0, 1, 1).exterior.coords, [box(.25, .25, .75, .75).exterior.coords])
    output = _readings(_process(_raw(synthetic_frame_inputs, ring)))["axis_distance_imbalance"]
    assert output.observation == pytest.approx(7 / 12, abs=1e-3)
    assert output.provenance["covered_area_m2"] == .75
    assert len(output.provenance["domain"]["coordinates"]) == 2


def test_incompatible_positive_overlap_invalidates_b_only(synthetic_frame_inputs):
    """An ambiguous local reference is never resolved by a winner or double weighting."""
    raw = _raw(synthetic_frame_inputs)
    axes = _readings(raw)["axis_position_u"].observation["entries"][0]["axes"]
    other = ({**axes[0], "axis_id": "different-original-axis"}, axes[1])
    raw = _positions(raw, "axis_position_u", (("a", box(0, 0, 1, 1), axes), ("b", box(0, 0, .5, 1), other)))
    outputs = _readings(_process(raw))
    assert outputs["axis_distance_imbalance"].observation is None
    assert outputs["axis_distance_imbalance"].status is FieldResultStatus.INVALID
    assert "overlap" in outputs["axis_distance_imbalance"].explanation
    assert outputs["paired_direction_deviation"].observation == 0


@pytest.mark.parametrize("budget,rounds,evaluations", ((1, 0, 0), (2, 1, 2), (10, 2, 10), (11, 2, 10)))
def test_budget_keeps_only_complete_domain_rounds(synthetic_frame_inputs, budget, rounds, evaluations):
    """Numerical work limits cannot masquerade as physical partial coverage."""
    output = _readings(_process(_raw(synthetic_frame_inputs), integration_max_triangles=budget))["axis_distance_imbalance"]
    metadata = output.provenance
    assert metadata["scope"] == "whole" and metadata["coverage"] == 1
    assert metadata["coverage_complete"] is True
    diagnostics = metadata["numerical_diagnostics"]
    assert diagnostics["completed_rounds"] == rounds
    assert diagnostics["evaluation_count"] == evaluations
    assert diagnostics["triangle_budget"] == budget
    if rounds:
        assert output.status is FieldResultStatus.COMPUTED
        assert output.observation is not None
    else:
        assert output.status is FieldResultStatus.NOT_AVAILABLE and output.observation is None
        assert output.explanation


def test_finite_segment_endpoints_do_not_turn_into_extended_lines(synthetic_frame_inputs):
    """A small domain beyond finite endpoints approaches the endpoint-distance oracle."""
    domain = box(0, 2, .000001, 2.000001)
    prototypes = _readings(_raw(synthetic_frame_inputs))
    raw = _raw(synthetic_frame_inputs, domain)
    for channel in ("axis_position_u", "axis_position_v"):
        axes = prototypes[channel].observation["entries"][0]["axes"]
        axes = tuple({**axis, "geometry": mapping(LineString(((x, 0), (x, 1))))}
                     for axis, x in zip(axes, (0, 1), strict=True))
        raw = _positions(raw, channel, (("finite-endpoints", domain, axes),), group_area=domain.area)
    output = _readings(_process(raw))["axis_distance_imbalance"]
    assert output.observation == pytest.approx((math.sqrt(2) - 1) / (math.sqrt(2) + 1), abs=1e-6)


def test_no_pca_preserves_b_and_retains_two_output_slots(synthetic_frame_inputs):
    """Position summaries do not borrow the stricter PCA/direction valid domain."""
    raw = _raw({**synthetic_frame_inputs, "axis_envelopes": ()})
    outputs = _readings(_process(raw))
    assert set(outputs) == {"axis_distance_imbalance", "paired_direction_deviation"}
    assert outputs["axis_distance_imbalance"].observation == pytest.approx(.5, abs=1e-3)
    assert outputs["paired_direction_deviation"].observation is None
    assert outputs["paired_direction_deviation"].explanation


def test_empty_common_domain_and_zero_area_are_null(synthetic_frame_inputs):
    """An empty J or nonpositive Body area cannot acquire a numeric default."""
    raw = _raw(synthetic_frame_inputs)
    for channel, domain in (("axis_position_u", box(0, 0, .25, 1)), ("axis_position_v", box(.75, 0, 1, 1))):
        axes = _readings(raw)[channel].observation["entries"][0]["axes"]
        raw = _positions(raw, channel, (("disjoint", domain, axes),), status="partial")
    assert _readings(_process(raw))["axis_distance_imbalance"].observation is None
    group, = synthetic_frame_inputs["groups"]
    group = replace(group, components=({"exterior": ((1, 1), (2, 1), (3, 1)), "holes": ()},))
    raw = package_module.run_group_grid_alignment_package_from_retained_facts(**{**synthetic_frame_inputs, "groups": (group,)})["raw_output"]
    outputs = _readings(_process(raw))
    assert len(outputs) == 2 and all(output.observation is None and output.explanation for output in outputs.values())


@pytest.mark.parametrize("state", ("invalid", "ambiguous", "not_available"))
def test_invalid_or_ambiguous_raw_sources_do_not_gain_partial_numbers(synthetic_frame_inputs, state):
    """Source validity remains distinct from coverage and cannot be promoted by processing."""
    raw = _change(_raw(synthetic_frame_inputs), "axis_position_u", status=state)
    output = _readings(_process(raw))["axis_distance_imbalance"]
    assert output.observation is None and output.status is FieldResultStatus(state)
    assert output.explanation


def test_b_domain_failure_keeps_valid_direction_summary(synthetic_frame_inputs, monkeypatch):
    """A broken initial triangle partition cannot erase the other channel's valid pair."""
    from ..features import group_grid_alignment_processing as processing

    def incomplete_partition(domain):
        """Simulate a geometry engine returning only half the requested square."""
        return GeometryCollection((Polygon(((0, 0), (1, 0), (0, 1))),))

    raw = _raw(synthetic_frame_inputs)
    monkeypatch.setattr(processing, "constrained_delaunay_triangles", incomplete_partition)
    outputs = _readings(_process(raw))
    assert outputs["axis_distance_imbalance"].observation is None
    assert "partition" in outputs["axis_distance_imbalance"].explanation
    assert outputs["paired_direction_deviation"].observation == 0


@pytest.mark.parametrize("areas", ((0, 0), (-1, -1), (1, 2), (2, 2)))
def test_incompatible_or_nonpositive_explicit_body_areas_are_not_numeric(synthetic_frame_inputs, areas):
    """Contradictory complete Body facts cannot be relabeled a numeric partial result."""
    raw = _raw(synthetic_frame_inputs)
    for channel, area in zip(("axis_position_u", "axis_position_v"), areas, strict=True):
        raw = _change(raw, channel, group_area_m2=area)
    output = _readings(_process(raw))["axis_distance_imbalance"]
    assert output.observation is None and output.explanation


def test_positive_raw_unestablished_remainder_cannot_claim_whole_b(synthetic_frame_inputs):
    """A complete-looking ratio cannot override explicit positive unestablished geometry."""
    raw = _change(_raw(synthetic_frame_inputs), "axis_position_u",
                  unestablished_geometry=mapping(box(.9, .9, 1, 1)))
    output = _readings(_process(raw))["axis_distance_imbalance"]
    assert output.provenance["scope"] != "whole"
    assert output.status is not FieldResultStatus.COMPUTED


def test_contradictory_complete_position_covered_area_is_invalid(synthetic_frame_inputs):
    """A smaller explicit covered area cannot coexist with a whole U coverage claim."""
    raw = _change(_raw(synthetic_frame_inputs), "axis_position_u", covered_area_m2=.25)
    outputs = _readings(_process(raw))
    output = outputs["axis_distance_imbalance"]
    assert output.observation is None and output.status is FieldResultStatus.INVALID
    assert output.provenance["scope"] != "whole" and output.explanation
    assert outputs["paired_direction_deviation"].observation == 0


@pytest.mark.parametrize("change", ("smaller", "disjoint", "known_paired", "both_disjoint"))
def test_contradictory_whole_direction_domain_is_invalid(synthetic_frame_inputs, change):
    """Area equality cannot prove spatial agreement with the original Body or paired domain."""
    values = {}
    if change != "known_paired":
        values["domain"] = mapping(box(0, 0, .5, .5) if change == "smaller" else box(2, 2, 3, 3))
    if change in {"known_paired", "both_disjoint"}:
        values["known_paired_domain"] = mapping(box(2, 2, 3, 3))
    raw = _change(_raw(synthetic_frame_inputs), "direction_coverage", **values)
    outputs = _readings(_process(raw))
    output = outputs["paired_direction_deviation"]
    assert output.observation is None and output.status is FieldResultStatus.INVALID
    assert output.provenance["scope"] != "whole" and output.explanation
    assert outputs["axis_distance_imbalance"].observation == pytest.approx(.5, abs=1e-3)


def test_true_partial_direction_domain_keeps_its_covered_mean(synthetic_frame_inputs):
    """A valid smaller occupied direction domain retains its existing partial mean."""
    output = _readings(_process(_raw(synthetic_frame_inputs, box(.5, .5, 1.5, 1.5))))["paired_direction_deviation"]
    assert output.observation == 0 and output.status is FieldResultStatus.PARTIAL
    assert output.provenance["scope"] == "covered"
    assert output.provenance["coverage"] == .25


def test_incomplete_body_keeps_covered_values_and_original_group_slots(synthetic_frame_inputs):
    """Every original group gets two outputs while an unknown full denominator stays unknown."""
    group, = synthetic_frame_inputs["groups"]
    other = replace(group, group_id="other", source_refs=("member:c",))
    raw = package_module.run_group_grid_alignment_package_from_retained_facts(**{
        **synthetic_frame_inputs, "groups": (group, other),
        "group_completeness": {"group": False, "other": True},
    })["raw_output"]
    outputs = _process(raw).outputs
    assert {(record.target["id"], record.channel) for record in outputs} == {
        (identity, channel) for identity in ("group", "other") for channel in
        ("axis_distance_imbalance", "paired_direction_deviation")}
    position = next(record for record in outputs if record.target["id"] == "group" and record.channel == "axis_distance_imbalance")
    assert position.observation == pytest.approx(.7, abs=1e-3)
    assert position.status is FieldResultStatus.PARTIAL
    assert position.provenance["coverage"] is None and position.provenance["scope"] == "covered"
    missing = next(record for record in outputs if record.target["id"] == "other" and record.channel == "paired_direction_deviation")
    assert missing.observation is None and missing.explanation


def test_double_zero_axis_distances_are_unavailable_without_epsilon(synthetic_frame_inputs):
    """Coincident finite originals at a sampled point cannot be assigned a default ratio."""
    raw = _raw(synthetic_frame_inputs)
    axes = _readings(raw)["axis_position_u"].observation["entries"][0]["axes"]
    line = mapping(LineString(((0, 1 / 3), (1, 1 / 3))))
    raw = _positions(raw, "axis_position_u", (("coincident", box(0, 0, 1, 1),
                     tuple({**axis, "geometry": line} for axis in axes)),))
    output = _readings(_process(raw))["axis_distance_imbalance"]
    assert output.observation is None and "zero" in output.explanation


def test_unavailable_direction_retains_raw_integration_diagnostics(synthetic_frame_inputs):
    """Numerical failure and physical coverage retain their distinct raw receipts."""
    raw = _change(_raw(synthetic_frame_inputs), "direction_deviation", status="not_available",
                  covered_mean_degrees=None, whole_group_mean_degrees=None,
                  method="deterministic_triangle_centroid_rounds", triangle_budget=1,
                  completed_rounds=0, evaluation_count=0, approximate=True,
                  termination_reason="budget_cannot_complete_the_initial_whole_domain_round")
    output = _readings(_process(raw))["paired_direction_deviation"]
    assert output.observation is None
    assert output.provenance["numerical_diagnostics"]["triangle_budget"] == 1
    assert output.provenance["numerical_diagnostics"]["completed_rounds"] == 0
    assert output.provenance["coverage"] == 1
    assert output.provenance["coverage_facts"]["coverage_complete"] is True


@pytest.mark.parametrize("budget", (True, False, 0, -1, 1.5, "4096", None))
def test_builder_rejects_nonpositive_noninteger_or_boolean_budgets(budget):
    """An invalid processed-only budget fails before any publication is executed."""
    with pytest.raises(ValueError, match="positive integer"):
        _builder(integration_max_triangles=budget)


def test_saved_processed_scales_and_exact_original_lineage_roundtrip(synthetic_frame_inputs):
    """Both standardized scales bind exact raw addresses without rewriting original PCA."""
    raw = _raw(synthetic_frame_inputs)
    before = serialize_evidence_package_output(raw)
    processed = _process(raw)
    data = json.loads(json.dumps(serialize_evidence_processed_output(processed), allow_nan=False))
    restored = deserialize_evidence_processed_output(data, raw_output=raw)
    assert restored == processed
    assert serialize_evidence_package_output(raw) == before
    assert synthetic_frame_inputs["axis_envelopes"][0] in raw.source_envelopes
    expected = {"axis_distance_imbalance": ("grid-axis-distance-imbalance/1", {"axis_position_u", "axis_position_v"}),
                "paired_direction_deviation": ("grid-paired-direction-deviation/1", {"direction_deviation", "direction_coverage"})}
    for record in restored.outputs:
        scale_id, channels = expected[record.channel]
        assert record.target == raw.outputs[0].target
        assert record.scale.scale_id == scale_id and record.scale.units == "dimensionless"
        assert record.scale.value_range == (0, 1)
        assert record.scale.normalization_method and len(record.scale.endpoint_meanings) == 2
        assert {reference.channel for reference in record.derived_from} == channels
        assert all((reference.package_id, reference.output_identity, reference.target_identity, reference.port) == (
            raw.package_id, raw.output_identity, record.target["identity"], "raw") for reference in record.derived_from)
        assert record.source_ids == tuple(sorted({source_id for source in raw.outputs if source.channel in channels
                                                  for source_id in source.source_ids}))
        assert record.provenance["query"] == raw.outputs[0].provenance["query"]
        assert record.provenance["analysis_plane"] == raw.outputs[0].provenance["analysis_plane"]
        assert record.provenance["descriptive_only"] is True
        assert record.provenance["grid_id"] == "grid"
        assert record.provenance["reference_provenance"] == synthetic_frame_inputs["reference_provenance"]
    assert processed.processor_id == "grid_two_channel_summary"
    assert processed.processor_version == "grid-two-channel-summary/1"
    assert dict(processed.parameters) == {"integration_max_triangles": 4096}
    assert _process(raw, integration_max_triangles=2).processing_identity != processed.processing_identity
    assert serialize_evidence_package_output(raw) == before


def test_stale_raw_is_rejected_before_callback(synthetic_frame_inputs):
    """The processor stays behind the existing freshness gate and never recomputes raw."""
    processor = _builder()

    def forbidden_callback(raw, parameters):
        """Fail if stale evidence gets past the shared processing gate."""
        raise AssertionError("stale raw reached the processor")

    package = replace(package_module.build_group_grid_alignment_evidence_package(),
                      output_processor=replace(processor, function=forbidden_callback))
    result = package.process_output(_raw(synthetic_frame_inputs), package_freshness="stale")
    assert result.error_code == "OUTPUT_SOURCE_NOT_FRESH" and result.outputs == ()
