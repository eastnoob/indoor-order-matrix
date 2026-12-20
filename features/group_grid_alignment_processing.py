"""Summarize existing Grid evidence without changing its raw geometry or PCA."""

from __future__ import annotations

from collections.abc import Mapping
from itertools import combinations
import math

from shapely import STRtree, constrained_delaunay_triangles
from shapely.errors import GEOSException
from shapely.geometry import LineString, Point, Polygon, mapping, shape
from shapely.ops import unary_union

from .field_core import (
    EvidenceOutputChannel, EvidenceOutputProcessor, EvidenceOutputScale,
    EvidencePackageChannelReference, FieldResultStatus, fingerprint_evidence_dependency,
)
from .group_grid_alignment import _body_shape, _triangle_children


_B = "axis_distance_imbalance"
_D = "paired_direction_deviation"
_SCALES = {
    _B: EvidenceOutputScale(
        meaning="Area-mean two-family finite-axis distance imbalance; larger means more imbalance, not quality or support",
        scale_id="grid-axis-distance-imbalance/1", units="dimensionless", value_range=(0, 1),
        normalization_method="B=integral_J (abs(d_U1-d_U2)/(d_U1+d_U2)+abs(d_V1-d_V2)/(d_V1+d_V2))/2 dA / area(J)",
        endpoint_meanings=("Both families locally equidistant from their two finite original axes",
                           "Both families locally at the one-sided zero-distance extreme; generally a positive-area limit"),
    ),
    _D: EvidenceOutputScale(
        meaning="Normalized paired-direction total deviation; larger means more absolute deviation, not quality or support",
        scale_id="grid-paired-direction-deviation/1", units="dimensionless", value_range=(0, 1),
        normalization_method="D=(mean_main_deviation_degrees+mean_companion_deviation_degrees)/90; same occupied domain; no skew-baseline subtraction",
        endpoint_meanings=("Area-mean main and companion deviations total 0 degrees",
                           "Area-mean main and companion deviations total 90 degrees"),
    ),
}


def _finite(value):
    """Reject booleans and nonfinite scalars before interpreting published facts."""
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def _validate_budget(budget):
    """Keep the new processed integration budget separate from the raw recipe."""
    if type(budget) is not int or budget < 1:
        raise ValueError("integration_max_triangles must be a positive integer")


def _canonical_domain(domain):
    """Remove exact collinear split vertices and normalize rings without snapping."""
    if not domain.is_valid:
        raise ValueError("occupied_domain_geometry_is_invalid")
    # Zero tolerance removes artificial straight-edge split vertices, preserving holes.
    return domain.simplify(0, preserve_topology=True).normalize()


def _family_domains(observation):
    """Union domains sharing the same original finite pair before any quadrature."""
    grouped, complete_domains = {}, []
    for entry in observation.get("entries", ()):
        domain = _canonical_domain(shape(entry["domain"]))
        complete_domains.append(domain)
        if entry.get("status") != "computed" or domain.area == 0:
            continue
        records = entry.get("axes", ())
        if len(records) != 2 or len({axis["axis_id"] for axis in records}) != 2:
            raise ValueError("exactly_two_distinct_finite_original_axes_are_required")
        axes = []
        for axis in records:
            line = shape(axis["geometry"])
            if (not isinstance(line, LineString) or line.is_empty or not line.is_valid or line.length <= 0
                    or any(len(point) != 2 or any(not _finite(value) for value in point) for point in line.coords)):
                raise ValueError("original_axis_geometry_must_be_a_finite_positive_line")
            endpoints = LineString((min(line.coords), max(line.coords)))
            if not line.equals(endpoints):
                raise ValueError("original_axis_geometry_must_be_straight")
            line = endpoints.normalize()
            axes.append(((axis["axis_id"], axis.get("source_id", ""), line.wkb_hex), line))
        axes.sort(key=lambda item: item[0])
        key = tuple(item[0] for item in axes)
        if key not in grouped:
            grouped[key] = {"domains": [], "lines": tuple(item[1] for item in axes)}
        grouped[key]["domains"].append(domain)
    groups = tuple((key, _canonical_domain(unary_union(value["domains"])), value["lines"])
                   for key, value in sorted(grouped.items()))
    # Overlapping different originals are conflicting references, never extra votes.
    if any(first[1].intersection(second[1]).area > 0 for first, second in combinations(groups, 2)):
        raise ValueError("positive_area_overlap_has_incompatible_original_axis_references")
    return groups, _canonical_domain(unary_union(complete_domains))


def _integrate_imbalance(pieces, domain, budget, diagnostics):
    """Publish only completed whole-J centroid rounds under the evaluation budget."""
    triangles = []
    for u_key, v_key, occupied, u_lines, v_lines in pieces:
        initial = tuple(constrained_delaunay_triangles(occupied).geoms)
        union = unary_union(initial)
        tree = STRtree(initial)
        if (union.symmetric_difference(occupied).area != 0
                or any(triangle.area <= 0 for triangle in initial)
                or any(triangle.intersection(initial[index]).area > 0
                       for first, triangle in enumerate(initial)
                       for index in tree.query(triangle, predicate="intersects") if index > first)):
            diagnostics["termination_reason"] = "triangle_partition_does_not_certify_the_complete_domain"
            return None, diagnostics["termination_reason"]
        for triangle in sorted(initial, key=lambda item: item.normalize().wkb_hex):
            triangles.append((tuple(triangle.normalize().exterior.coords)[:3], u_key, v_key, u_lines, v_lines))
    diagnostics["initial_triangle_count"] = len(triangles)
    diagnostics["initial_partition_identity"] = fingerprint_evidence_dependency(
        [(triangle, u_key, v_key) for triangle, u_key, v_key, _, _ in triangles])
    last = None
    while diagnostics["evaluation_count"] + len(triangles) <= budget and triangles:
        integral = []
        for triangle, _, _, u_lines, v_lines in triangles:
            center = Point(tuple(sum(point[index] for point in triangle) / 3 for index in range(2)))
            families = []
            for lines in (u_lines, v_lines):
                first, second = (center.distance(line) for line in lines)
                denominator = first + second
                if denominator == 0:
                    diagnostics["termination_reason"] = "both_finite_axis_distances_are_zero"
                    return None, diagnostics["termination_reason"]
                families.append(abs(first - second) / denominator)
            integral.append(Polygon(triangle).area * math.fsum(families) / 2)
        current = math.fsum(integral) / domain.area
        if not _finite(current) or not 0 <= current <= 1:
            raise ValueError("integrated_imbalance_is_outside_its_declared_range")
        diagnostics["evaluation_count"] += len(triangles)
        diagnostics["completed_rounds"] += 1
        if last is not None:
            diagnostics["refinement_difference"] = abs(current - last)
        last = current
        # Do not evaluate or publish a prefix of the next full-domain round.
        if diagnostics["evaluation_count"] + 4 * len(triangles) > budget:
            break
        triangles = [(child, u_key, v_key, u_lines, v_lines)
                     for triangle, u_key, v_key, u_lines, v_lines in triangles
                     for child in _triangle_children(triangle)]
    diagnostics["termination_reason"] = ("triangle_evaluation_budget" if last is not None else
                                         "budget_cannot_complete_the_initial_whole_domain_round")
    return last, "" if last is not None else diagnostics["termination_reason"]


def _imbalance(records, budget, metadata, original_geometry):
    """Integrate independent U/V facts on their geometric common occupied domain."""
    u_record, v_record = records
    u, v = u_record.observation, v_record.observation
    areas = (u.get("group_area_m2"), v.get("group_area_m2"))
    if any(area is not None and (not _finite(area) or area < 0) for area in areas):
        raise ValueError("explicit_complete_body_area_must_be_finite_and_nonnegative")
    if all(area is not None for area in areas) and areas[0] != areas[1]:
        raise ValueError("U_V_explicit_complete_body_areas_disagree")
    if any(area == 0 for area in areas):
        return None, FieldResultStatus.NOT_AVAILABLE, "zero_area_body_has_no_area_mean"
    body = (_body_shape(original_geometry["group"]["components"])
            if original_geometry.get("group", {}).get("components") is not None else None)
    if (body is not None and original_geometry.get("body_complete") is True
            and any(area is not None and area != body.area for area in areas)):
        raise ValueError("explicit_complete_body_area_disagrees_with_the_bound_original_Body")
    for observation in (u, v):
        covered_area = observation.get("covered_area_m2")
        if (observation.get("coverage") == 1 and covered_area is not None
                and observation.get("group_area_m2") is not None
                and (not _finite(covered_area) or covered_area != observation["group_area_m2"])):
            raise ValueError("complete_position_covered_area_disagrees_with_explicit_Body_area")
        for entry in observation.get("entries", ()):
            if entry.get("status") in {"invalid", "ambiguous"}:
                return None, FieldResultStatus(entry["status"]), "local_position_reference_is_" + entry["status"]
    u_groups, u_body = _family_domains(u)
    v_groups, v_body = _family_domains(v)
    pieces = []
    for u_key, u_domain, u_lines in u_groups:
        for v_key, v_domain, v_lines in v_groups:
            occupied = _canonical_domain(u_domain.intersection(v_domain))
            if occupied.area > 0:
                pieces.append((u_key, v_key, occupied, u_lines, v_lines))
    domain = _canonical_domain(unary_union([item[2] for item in pieces]))
    group_area = u.get("group_area_m2")
    if not (_finite(group_area) and group_area > 0 and group_area == v.get("group_area_m2")):
        group_area = None
    no_remainder = all(observation.get("unestablished_geometry") is not None
                       and shape(observation["unestablished_geometry"]).area == 0 for observation in (u, v))
    whole = (group_area is not None and original_geometry.get("body_complete") is True
             and body is not None and body.area == group_area and no_remainder
             and u_record.status is v_record.status is FieldResultStatus.COMPUTED
             and _finite(u.get("coverage")) and u["coverage"] == 1
             and _finite(v.get("coverage")) and v["coverage"] == 1
             and _finite(u.get("covered_area_m2")) and u["covered_area_m2"] == group_area
             and _finite(v.get("covered_area_m2")) and v["covered_area_m2"] == group_area
             and domain.area > 0 and domain.symmetric_difference(u_body).area == 0
             and domain.symmetric_difference(v_body).area == 0
             and domain.symmetric_difference(body).area == 0)
    # Geometric full coverage certifies one exactly; polygon area accumulation order does not.
    coverage = 1.0 if whole else domain.area / group_area if group_area else None
    if coverage is not None and not 0 <= coverage <= 1:
        raise ValueError("common_domain_exceeds_the_explicit_complete_body_area")
    metadata.update(
        scope="whole" if whole else "covered", domain=mapping(domain), covered_area_m2=domain.area,
        group_area_m2=group_area, coverage=coverage, coverage_complete=whole,
        coverage_facts={"u": {key: u.get(key) for key in ("coverage", "covered_area_m2", "group_area_m2")},
                        "v": {key: v.get(key) for key in ("coverage", "covered_area_m2", "group_area_m2")}},
        reference={"rule": "two named finite original axes per family; no extended lines",
                   "u_pairs": [key for key, _, _ in u_groups], "v_pairs": [key for key, _, _ in v_groups]},
    )
    if domain.area <= 0:
        return None, FieldResultStatus.NOT_AVAILABLE, "no_positive_area_common_valid_U_V_occupied_domain"
    diagnostics = {"method": "deterministic_triangle_centroid_rounds", "triangle_budget": budget,
                   "approximate": True, "completed_rounds": 0, "evaluation_count": 0,
                   "refinement_difference": None,
                   "refinement_difference_meaning": "successive completed-round difference; not an error bound"}
    metadata["numerical_diagnostics"] = diagnostics
    value, reason = _integrate_imbalance(pieces, domain, budget, diagnostics)
    if value is None:
        return None, FieldResultStatus.NOT_AVAILABLE, reason
    return (value, FieldResultStatus.COMPUTED if whole else FieldResultStatus.PARTIAL,
            "" if whole else "mean_refers_only_to_the_common_covered_occupied_domain")


def _angle_pair(value):
    """Validate raw paired means without clipping or inventing an angular threshold."""
    if (not isinstance(value, (tuple, list)) or len(value) != 2
            or any(not _finite(angle) or not 0 <= angle <= 90 for angle in value)
            or sum(value) > 90):
        raise ValueError("raw_direction_means_must_be_two_finite_nonnegative_angles_with_total_at_most_90")
    return tuple(value)


def _direction_facts(records, metadata):
    """Retain actual raw coverage and numerical receipts even when its mean is unavailable."""
    reading, coverage = (record.observation for record in records)
    axis = reading.get("axis")
    rule = ("original Trend orthogonal frame" if isinstance(axis, Mapping) and axis.get("period_degrees") == 90
            else "original PCA main/companion pair; no new PCA")
    metadata.update(
        numerical_diagnostics={key: value for key, value in reading.items()
                               if key not in {"status", "reason", "axis", "covered_mean_degrees", "whole_group_mean_degrees"}},
        reference={"axis": axis, "rule": rule},
        domain=coverage.get("domain") or coverage.get("known_paired_domain"),
        group_area_m2=coverage.get("group_area_m2"), covered_area_m2=coverage.get("covered_area_m2"),
        coverage=coverage.get("coverage"), coverage_complete=coverage.get("coverage_complete") is True,
        coverage_facts=dict(coverage),
    )


def _direction(records, _budget, metadata, original_geometry):
    """Normalize an existing same-domain pair, preserving actual raw diagnostics."""
    deviation, coverage_record = records
    reading, coverage = deviation.observation, coverage_record.observation
    covered = reading.get("covered_mean_degrees")
    whole_pair = reading.get("whole_group_mean_degrees")
    covered = _angle_pair(covered) if covered is not None else None
    whole_pair = _angle_pair(whole_pair) if whole_pair is not None else None
    if whole_pair is not None and covered is not None and whole_pair != covered:
        raise ValueError("whole_and_covered_direction_means_disagree_on_the_claimed_same_domain")
    domain_data = metadata["domain"]
    domain = shape(domain_data) if domain_data is not None else None
    if domain is not None and not domain.is_valid:
        raise ValueError("covered_direction_domain_geometry_is_invalid")
    known_paired = coverage.get("known_paired_domain")
    if domain is not None and known_paired is not None:
        paired_domain = shape(known_paired)
        if not paired_domain.is_valid or domain.symmetric_difference(paired_domain).area != 0:
            raise ValueError("direction_domain_disagrees_with_the_known_paired_domain")
    area = coverage.get("group_area_m2")
    remainder = coverage.get("unestablished_geometry")
    body = (_body_shape(original_geometry["group"]["components"])
            if original_geometry.get("body_complete") is True
            and original_geometry.get("group", {}).get("components") is not None else None)
    # Equal areas alone cannot establish the direction mean's occupied spatial support.
    body_matches = (body is not None and body.area == area and domain is not None
                    and domain.symmetric_difference(body).area == 0)
    if (coverage.get("coverage_complete") is True and coverage.get("coverage") == 1
            and _finite(area) and area > 0 and coverage.get("covered_area_m2") == area
            and body is not None and not body_matches):
        raise ValueError("complete_direction_domain_disagrees_with_the_bound_original_Body")
    whole = (whole_pair is not None and deviation.status is coverage_record.status is FieldResultStatus.COMPUTED
             and coverage.get("coverage_complete") is True
             and _finite(coverage.get("coverage")) and coverage["coverage"] == 1
             and _finite(area) and area > 0 and coverage.get("covered_area_m2") == area
             and domain is not None and domain.is_valid and domain.area > 0
             and body_matches
             and remainder is not None and shape(remainder).area == 0)
    metadata["scope"] = "whole" if whole else "covered"
    pair = whole_pair if whole else covered
    if pair is None or domain is None or domain.area <= 0:
        return None, FieldResultStatus.NOT_AVAILABLE, "no_existing_same_domain_positive_area_direction_mean_pair"
    return (sum(pair) / 90, FieldResultStatus.COMPUTED if whole else FieldResultStatus.PARTIAL,
            "" if whole else "mean_refers_only_to_the_existing_covered_direction_domain")


def _original_geometry(raw, records):
    """Read original Body/context through exact geometry lineage already bound by raw records."""
    identities = {getattr(reference, "result_identity", None) for record in records
                  for reference in record.derived_from if reference.channel == "frame_geometry_input"}
    for source in raw.source_envelopes:
        if source.cache_identity["identity"] in identities:
            for record in (source.value or {}).get("channels", ()):
                if record.channel == "frame_geometry_input" and isinstance(record.observation, Mapping):
                    return record.observation
    return {}


def _summaries(raw, parameters):
    """Keep both original-group slots and failures independent behind shared freshness."""
    budget = parameters["integration_max_triangles"]
    _validate_budget(budget)
    groups = {}
    for record in raw.outputs:
        if record.target["kind"] == "furniture_group":
            groups.setdefault(record.target["identity"], {})[record.channel] = record
    outputs = []
    for identity, channels in sorted(groups.items()):
        for channel, names, summarize in (
            (_B, ("axis_position_u", "axis_position_v"), _imbalance),
            (_D, ("direction_deviation", "direction_coverage"), _direction),
        ):
            records = tuple(channels[name] for name in names if name in channels)
            basis = records[0] if records else next(iter(channels.values()))
            original_geometry = _original_geometry(raw, records)
            context = original_geometry.get("context", {})
            metadata = {"descriptive_only": True, "increasing_meaning": _SCALES[channel].meaning,
                        "query": basis.provenance.get("query"), "analysis_plane": basis.provenance.get("analysis_plane"),
                        "grid_id": context.get("grid", {}).get("id"),
                        "reference_provenance": context.get("reference_provenance"),
                        "body_provenance": context.get("body_provenance"), "origin_offset": context.get("origin_offset"),
                        "scope": "covered", "domain": None, "coverage": None, "coverage_complete": False,
                        "numerical_diagnostics": {}}
            value, status, reason = None, FieldResultStatus.NOT_AVAILABLE, "required_raw_channel_is_missing"
            if len(records) == len(names):
                if channel == _D and all(isinstance(record.observation, Mapping) for record in records):
                    _direction_facts(records, metadata)
                unusable = next((state for state in (FieldResultStatus.INVALID, FieldResultStatus.AMBIGUOUS,
                    FieldResultStatus.NOT_AVAILABLE, FieldResultStatus.NOT_EVALUATED, FieldResultStatus.OUTSIDE)
                    if any(record.status is state for record in records)), None)
                if unusable is not None:
                    status = unusable
                    reason = ";".join(record.explanation or record.status.value for record in records
                                      if record.status not in {FieldResultStatus.COMPUTED, FieldResultStatus.PARTIAL})
                elif any(not isinstance(record.observation, Mapping) for record in records):
                    status, reason = FieldResultStatus.INVALID, "raw_reading_must_be_a_structured_observation"
                else:
                    try:
                        value, status, reason = summarize(records, budget, metadata, original_geometry)
                    except (GEOSException, ArithmeticError, ValueError, TypeError, KeyError, IndexError) as error:
                        # A local domain/reading failure must not erase the independent other channel.
                        status, reason = FieldResultStatus.INVALID, str(error)
            lineage_records = records or (basis,)
            outputs.append(EvidenceOutputChannel(
                target=basis.target, channel=channel, observation=value, status=status, scale=_SCALES[channel],
                derived_from=tuple(EvidencePackageChannelReference(raw.package_id, raw.output_identity, identity, record.channel)
                                   for record in lineage_records),
                source_ids=tuple(sorted({source_id for record in lineage_records for source_id in record.source_ids})),
                provenance=metadata, explanation=reason,
            ))
    return tuple(outputs)


def build_group_grid_alignment_processor(*, integration_max_triangles: int = 4096) -> EvidenceOutputProcessor:
    """Configure normalized descriptive summaries of an existing Grid publication."""
    _validate_budget(integration_max_triangles)
    return EvidenceOutputProcessor(
        function_id="grid_two_channel_summary", version="grid-two-channel-summary/1", function=_summaries,
        parameters={"integration_max_triangles": integration_max_triangles},
    )


__all__ = ["build_group_grid_alignment_processor"]
