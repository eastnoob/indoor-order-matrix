"""Read category and whole-set repetition from one complete Form + Scale v7 publication."""

import math

from . import group_form_scale_evidence_package as package
from . import group_form_scale_v7 as v7
from .field_core import (
    EvidenceChannelReference,
    EvidenceOutputChannel,
    EvidenceOutputProcessor,
    EvidenceOutputScale,
    FieldResultStatus as Status,
)


_PAIR_CHANNELS = frozenset(("composition_comparison", v7.CATEGORY_CHANNEL, v7.PAIRED_CHANNEL))
_CATEGORY = "category_count_repetition"
_WHOLE = "whole_group_form_scale_repetition"
_SCALES = {
    _CATEGORY: EvidenceOutputScale(
        "Mean category and count similarity to the other original groups",
        scale_id="group-form-scale.category-count-repetition/v1", units="dimensionless",
        normalization_method="sum(J) / (N - 1)", value_range=(0., 1.),
        endpoint_meanings=("no peer shares a category", "all peers have identical category counts")),
    _WHOLE: EvidenceOutputScale(
        "Mean whole-group form and scale similarity to the other original groups",
        scale_id="group-form-scale.whole-group-repetition-trial/v1", units="dimensionless",
        normalization_method="sum(J * P) / (N - 1)", value_range=(0., 1.),
        endpoint_meanings=("zero whole-group contribution from every peer",
                           "identical category counts and unit paired similarity for every peer")),
}


def _scope(raw):
    """Bind group descriptions and the three required pair records to the original inputs."""
    if (raw.package_id != package.PACKAGE_ID or raw.output_function != package.OUTPUT_FUNCTION_ID
            or raw.output_function_version != package.V7_OUTPUT_FUNCTION_VERSION):
        raise ValueError("Repetition requires a Form + Scale v7 publication")
    groups, pairs = {}, {}
    for row in raw.outputs:
        key = row.target["identity"]
        if row.channel == "group_description":
            groups[key] = row
        elif row.channel in _PAIR_CHANNELS:
            pairs.setdefault(key, {})[row.channel] = row
        else:
            continue
        if (row.provenance["schema_version"] != package.V7_OBSERVATION_SCHEMA
                or row.provenance["algorithm_version"] != v7.ALGORITHM):
            raise ValueError("Incompatible Form + Scale v7 evidence")

    # A filtered publication still contains the original groups. Never infer N from surviving edges.
    sources = {source.target["identity"]: source for source in raw.source_envelopes}
    if len(sources) != len(raw.source_envelopes) or groups.keys() != sources.keys():
        raise ValueError("Group descriptions must cover the original roster exactly")
    query = raw.source_envelopes[0].query
    for key, group in groups.items():
        source = sources[key]
        original = source.value["channels"][0].observation["group"]
        description = group.observation
        if (source.query != query or source.channel_set != (package.SOURCE_CHANNEL,)
                or group.target != source.target or group.target != package._target(key)
                or group.derived_from != (EvidenceChannelReference.from_envelope(source, package.SOURCE_CHANNEL),)
                or description["group_id"] != key or original["id"] != key
                or tuple(sorted(original["member_refs"])) != description["member_ids"]):
            raise ValueError("Group description disagrees with its original members or analysis context")
    if len(pairs) != math.comb(len(groups), 2):
        raise ValueError("Global repetition requires every unordered pair of original groups")
    return groups, pairs


def _unit(value):
    """Reject an invalid score or bound before averaging could conceal it."""
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not 0 <= value <= 1:
        raise ValueError("Expected a finite similarity in [0, 1]")
    return value


def _score(row, scale):
    """Only a published computed similarity supplies a point contribution."""
    if row.scale.scale_id != scale or row.scale.units != "dimensionless" or row.scale.value_range != (0., 1.):
        raise ValueError("Unexpected v7 similarity scale")
    return _unit(row.observation) if row.status is Status.COMPUTED else None


def _contributions(raw, groups, pair_id, records):
    """Read one unordered pair and keep evidence coverage separate from the J factor."""
    if records.keys() != _PAIR_CHANNELS:
        raise ValueError(f"Missing v7 comparison or similarity record for {pair_id}")
    comparison = records["composition_comparison"].observation
    a, b = comparison["group_a"], comparison["group_b"]
    if a == b or a not in groups or b not in groups or pair_id != package._pair_id(a, b):
        raise ValueError("Invalid or repeated original group pair")
    expected = set(groups[a].derived_from + groups[b].derived_from)
    target = package._target(pair_id, pair=True)
    if any(row.target != target or set(row.derived_from) != expected for row in records.values()):
        raise ValueError("Form + Scale pair evidence has different endpoints")

    category, paired = records[v7.CATEGORY_CHANNEL], records[v7.PAIRED_CHANNEL]
    j, p = _score(category, v7.CATEGORY_SCALE), _score(paired, v7.PAIRED_SCALE)
    proof = paired.provenance["paired_furniture_similarity"]
    shared = sorted(set(groups[a].observation["member_ids"]).intersection(groups[b].observation["member_ids"]))
    category_row = dict(target_identity=pair_id, shared_member_ids=shared,
                        category_status=category.status.value, category_reason=category.explanation,
                        value=j, invalid=category.status is Status.INVALID)
    if shared:
        category_row["limitation"] = "Shared members prevent interpreting this pair as an independent repetition."
    category_ref = package._raw_package_reference(raw, category)
    if j is None and not category_row["invalid"]:
        category_row.update(lower_bound=0., upper_bound=1.)

    # Keep the P address for inspection even when J alone proves a zero contribution.
    whole = dict(category_row, paired_status=paired.status.value, paired_state=proof["state"],
                 paired_reason=paired.explanation, assignment_unique=proof["assignment_unique"],
                 paired_locator={"target_identity": pair_id, "channel": paired.channel})
    refs = (category_ref,)
    if j == 0.:
        if comparison["category_count_overlap"]["exact"] != 0 or proof["state"] != "not_applicable":
            raise ValueError("Zero J requires confirmed absence of a common category")
    else:
        refs += (package._raw_package_reference(raw, paired),)
        whole["value"] = None
        if paired.status is Status.INVALID:
            whole["invalid"] = True
        elif j is not None and p is not None:
            whole["value"] = j * p
        elif j is not None:
            # With no measurement, only the unit range of P is known. Missing categories
            # retain the wider [0, 1] interval inherited from the category contribution.
            low, high = 0., 1.
            if proof["state"] == "bounded":
                low, high = _unit(proof["lower_bound"]), _unit(proof["upper_bound"])
                if low > high:
                    raise ValueError("Reversed paired-furniture bounds")
            whole.update(lower_bound=j * low, upper_bound=j * high)
    return a, b, {_CATEGORY: (category_row, (category_ref,)), _WHOLE: (whole, refs)}


def _mean(raw, group, name, contributions, denominator, source_ids):
    """Publish a full-scope mean or propagate uncertainty over the same fixed peers."""
    rows = [row for row, _ in contributions]
    refs = tuple(ref for _, lineage in contributions for ref in lineage)
    invalid = [row["target_identity"] for row in rows if row["invalid"]]
    observed = sum(row["value"] is not None for row in rows)
    provenance = dict(denominator=denominator, pairs=rows, invalid_pairs=invalid, calibration=v7.CALIBRATION,
                      coverage={"observed_pairs": observed, "expected_pairs": denominator})
    value = None
    if not denominator:
        refs = (package._raw_package_reference(raw, group),)
        status, explanation = Status.NOT_AVAILABLE, "No other original group is available."
    elif invalid:
        # An undefined comparison (e.g. two empty groups) has no valid interval to average.
        status = Status.INVALID if len(invalid) == denominator else Status.PARTIAL
        explanation = "Invalid group comparisons prevent a full-scope mean."
    elif observed < denominator:
        status, explanation = Status.PARTIAL, "Incomplete comparisons bound the full-scope mean."
        for bound in ("lower_bound", "upper_bound"):
            provenance[bound] = math.fsum(row.get(bound, row["value"]) for row in rows) / denominator
    else:
        status, explanation = Status.COMPUTED, ""
        value = math.fsum(row["value"] for row in rows) / denominator
    return EvidenceOutputChannel(target=group.target, channel=name, observation=value, status=status,
                                 scale=_SCALES[name], derived_from=refs, source_ids=source_ids,
                                 provenance=provenance, explanation=explanation)


def _fields(raw, _parameters):
    """Accumulate both contributions at both endpoints without revisiting member matches."""
    groups, pairs = _scope(raw)
    contributions = {key: {name: [] for name in _SCALES} for key in groups}
    for pair_id, records in pairs.items():
        a, b, readings = _contributions(raw, groups, pair_id, records)
        for key, peer in ((a, b), (b, a)):
            for name, (row, refs) in readings.items():
                contributions[key][name].append((dict(row, peer_id=peer), refs))

    source_ids = tuple(sorted({ref for group in groups.values() for ref in group.source_ids}))
    for key, group in groups.items():
        for name, rows in contributions[key].items():
            yield _mean(raw, group, name, rows, len(groups) - 1, source_ids)


def build_group_form_scale_repetition_processor() -> EvidenceOutputProcessor:
    """Enable both original-group repetition fields on the v7 processed port."""
    return EvidenceOutputProcessor(function_id="group_form_scale_repetition",
                                   version="group-form-scale-repetition/1", function=_fields)


__all__ = ["build_group_form_scale_repetition_processor"]
