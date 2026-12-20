"""Read two whole-scene direction fields from a published axis hierarchy."""

from collections import Counter, defaultdict
from fractions import Fraction
from itertools import pairwise
from math import fsum, isfinite

from .field_core import (
    EvidenceOutputChannel, EvidenceOutputProcessor, EvidenceOutputScale,
    EvidencePackageChannelReference, FieldResultStatus as Status,
)


_ALIGNMENT = EvidenceOutputScale(
    meaning="Mean directional agreement with active families across angular scales",
    scale_id="hierarchy-mean-family-alignment/1", units="dimensionless",
    normalization_method="Mean of family maxima of direction_alignment, integrated over [0,90) / 90",
    value_range=(0, 1), endpoint_meanings=("no alignment", "full alignment at every scale"),
)
_COUNT = EvidenceOutputScale(
    meaning="Effective number of distinct direction families using this group as an anchor",
    scale_id="hierarchy-effective-family-count/1", units="families",
    normalization_method="sum(width)^2 / sum(width^2), including singletons and full overlapping lifetimes",
)


def _family_weights(definitions, admitted):
    """Integrate one equal vote per active family and retain each full lifespan."""
    events = Counter()
    families = {}
    for record in definitions:
        data = record.observation
        anchors = tuple(sorted(data["anchor_group_ids"]))
        start = Fraction(*data["birth_exact"])
        stop = Fraction(*data["death_exact"])
        if (not anchors or len(set(anchors)) != len(anchors) or not admitted.issuperset(anchors)
                or anchors in families or not 0 <= start < stop <= 90):
            raise ValueError("Inconsistent direction family membership or lifespan")
        families[anchors] = (start, stop, record)
        events[start] += 1
        events[stop] -= 1

    # Integrate 1/K once. Prefix differences give each family's exact share
    # without rescanning every active family at every event for each target.
    active = 0
    integral = {0: Fraction(0)}
    for start, stop in pairwise(sorted(set(events) | {0, 90})):
        active += events[start]
        if active <= 0:
            raise ValueError("Uncovered hierarchy scale interval")
        integral[stop] = integral[start] + (stop - start) / (90 * active)

    weights = {}
    memberships = defaultdict(list)
    covered_to = defaultdict(int)
    for anchors, (start, stop, record) in sorted(families.items(), key=lambda item: item[1][0]):
        weights[anchors] = float(integral[stop] - integral[start])
        # A shared anchor contributes to every participating family in full.
        for group in anchors:
            if start > covered_to[group]:
                raise ValueError("Gap in the published families of an admitted axis")
            covered_to[group] = max(stop, covered_to[group])
            memberships[group].append((stop - start, record))
    if any(covered_to[group] != 90 for group in admitted):
        raise ValueError("Incomplete direction family coverage")
    return weights, memberships


def _alignment(cells, admitted, weights):
    """Use the stored unweighted alignment even when axis clarity is zero."""
    if cells.keys() != admitted:
        return None, "missing_direction_alignment"
    values = {}
    for anchor, cell in cells.items():
        value = cell.observation.get("direction_alignment")
        if (cell.status is not Status.COMPUTED or cell.observation.get("status") != "computed"
                or type(value) not in (float, int) or not isfinite(value) or not 0 <= value <= 1):
            return None, "unavailable_direction_alignment"
        values[anchor] = value
    # Float conversion of exact weights can put a perfect match one ulp above one.
    mean = fsum(weight * max(values[a] for a in anchors) for anchors, weight in weights.items())
    return min(1.0, mean), ""


def _fields(raw, _parameters):
    """Publish independent readings with explicit lineage to the same raw scene."""
    definitions = []
    cells = defaultdict(dict)
    scopes = []
    for record in raw.outputs:
        if record.channel == "axis_family_scope_diagnostics":
            scopes.append(record)
        elif record.channel == "axis_family_definition":
            definitions.append(record)
        elif record.channel == "axis_field_support" and record.observation is not None:
            data = record.observation
            row = cells[data["target_group_id"]]
            if data["anchor_group_id"] in row:
                raise ValueError("Duplicate target/anchor direction cell")
            row[data["anchor_group_id"]] = record
    if len(scopes) != 1:
        raise ValueError("A namespace-bound axis hierarchy publication is required")
    scope = scopes[0]
    info = scope.observation
    targets = {s.target["identity"]: s.target for s in raw.source_envelopes}
    admitted = set(info["admitted_anchor_ids"])
    excluded = {x["group_id"]: x["reason"] for x in info["excluded_anchors"]}
    if (set(info["scope_group_ids"]) != targets.keys() or admitted | excluded.keys() != targets.keys()
            or admitted.intersection(excluded)):
        raise ValueError("Hierarchy scope and original group roster disagree")

    reason = ""
    if len(definitions) != info["family_count"] or not info["complete_over_available_axes"] or any(
            d.status is not Status.COMPUTED or d.observation is None for d in definitions):
        reason = "incomplete_direction_families"
    elif any(r not in {"undefined_axis", "degenerate_axis", "orthogonal_frame_only"}
             for r in excluded.values()):
        reason = "incomplete_direction_sources"
    elif admitted:
        weights, memberships = _family_weights(definitions, admitted)

    def reference(record):
        """Bind each input to the actual package publication and target."""
        return EvidencePackageChannelReference(raw.package_id, raw.output_identity,
                                               record.target["identity"], record.channel)

    scope_ref = reference(scope)
    family_refs = {d.target["identity"]: reference(d) for d in definitions}
    all_families = (scope_ref, *family_refs.values())
    for group, target in sorted(targets.items()):
        unavailable = excluded.get(group, reason)
        metadata = {"axis_coverage": info["axis_coverage"], "family_count": info["family_count"],
                    "scene_namespace": scope.provenance["scene_namespace"], "clarity_weighted": False}
        alignment = count = None
        alignment_reason = unavailable
        alignment_refs = count_refs = all_families
        if not unavailable:
            own = memberships[group]
            widths = [width for width, _ in own]
            count = float(sum(widths) ** 2 / sum(width * width for width in widths))
            count_refs = (scope_ref, *(family_refs[d.target["identity"]] for _, d in own))
            metadata.update(participating_family_count=len(own),
                            has_companions=any(not d.observation["singleton_anchor"] for _, d in own))
            alignment, alignment_reason = _alignment(cells[group], admitted, weights)
            alignment_refs = (*all_families, *(reference(c) for c in cells[group].values()))

        for channel, value, scale, refs, failure in (
            ("mean_family_alignment", alignment, _ALIGNMENT, alignment_refs, alignment_reason),
            ("effective_family_count", count, _COUNT, count_refs, unavailable),
        ):
            yield EvidenceOutputChannel(
                target=target, channel=channel, observation=value, scale=scale,
                status=Status.NOT_AVAILABLE if failure else scope.status,
                explanation=failure or scope.explanation, derived_from=refs,
                source_ids=scope.source_ids, provenance=metadata,
            )


def build_group_field_hierarchy_processor() -> EvidenceOutputProcessor:
    """Enable both group fields on the existing namespace-bound Axis Potential package."""
    return EvidenceOutputProcessor(function_id="group_field_hierarchy_summary",
                                   version="group-field-hierarchy-summary/1", function=_fields)


__all__ = ["build_group_field_hierarchy_processor"]
