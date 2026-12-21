"""Publish one direction repetition value per original group from saved Axis gaps."""

import json
from math import fsum, radians, sin

from . import group_axis_potential_field as axis
from .field_core import (
    EvidenceOutputChannel, EvidenceOutputProcessor, EvidenceOutputScale,
    EvidencePackageChannelReference, FieldResultStatus as Status,
)


_SCALE = EvidenceOutputScale(
    meaning="Mean directional repetition among other eligible furniture groups",
    scale_id="group-axis-repetition/1", units="dimensionless",
    normalization_method="Mean of 1 - sin(undirected gap), with zero votes from zero-clarity peers",
    value_range=(0, 1), endpoint_meanings=("no directional repetition", "all peers parallel and positive"),
)


def _scope(raw, coverage, diagnostics):
    """Check the full roster and distinguish confirmed exclusions from unknown axes."""
    axis._require_common_axis_plane(raw.source_envelopes)
    sources = {s.target["id"]: s for s in raw.source_envelopes}
    if (len(sources) != len(raw.source_envelopes)
            or len({s.target["identity"] for s in sources.values()}) != len(sources)
            or any(s.target["kind"] != "furniture_group" for s in sources.values())):
        raise ValueError("Expected distinct original furniture groups")
    lineage = {group: axis._axis_reference(source) for group, source in sources.items()}
    expected_refs = set(lineage.values())
    for record in (coverage, diagnostics):
        if (record.target != axis.AGGREGATE_TARGET or record.status is not Status.COMPUTED
                or set(record.derived_from) != expected_refs):
            raise ValueError("Axis summary does not cover the source roster")
    info = coverage.observation
    excluded = {item["group_id"]: item["reason"] for item in diagnostics.observation["excluded"]}
    if (info["total_group_count"] != len(sources) or info["valid_axis_count"] != len(sources) - len(excluded)
            or info["coverage"] != info["valid_axis_count"] / len(sources)
            or sorted(info["excluded_group_ids"]) != sorted(excluded) or info["excluded_axis_count"] != len(excluded)
            or diagnostics.observation["excluded_axis_count"] != len(excluded)
            or len(diagnostics.observation["excluded"]) != len(excluded) or excluded.keys() - sources.keys()):
        raise ValueError("Axis coverage and exclusions disagree")

    endpoints, omitted, unknown = {}, {}, {}
    for group, source in sources.items():
        endpoint = endpoints[group] = axis._relation_endpoint(source)
        _, reason = axis._axis_observation(source)
        if excluded.get(group) != reason:
            raise ValueError("Axis exclusion disagrees with the source direction")
        # Legacy diagnostics may call absent data degenerate. Only an explicit
        # geometric finding removes a peer from every group's denominator.
        state = endpoint["direction_status"]
        if (reason in ("undefined_axis", "degenerate_axis") and state == reason.removesuffix("_axis")
                or reason == "orthogonal_frame_only" and state == "computed"):
            omitted[group] = reason
        elif reason or state != "computed" or not axis._valid_relation_number(endpoint["angle"], 0, 180):
            unknown[group] = ("unknown_axis_direction" if reason in (None, "undefined_axis", "degenerate_axis")
                              else reason)
    return sources, lineage, endpoints, omitted, unknown


def _pair(record, lineage, endpoints):
    """Use the typed address even if a gap observation is unavailable."""
    address = record.target["identity"]
    a, b = json.loads(address)
    if (record.target["kind"] != "furniture_group_pair" or record.target["id"] != address
            or a >= b or address != json.dumps([a, b], ensure_ascii=False, separators=(",", ":"))
            or set(record.derived_from) != {lineage[a], lineage[b]}):
        raise ValueError("Invalid axis pair address or source references")
    data = record.observation
    if not data:
        return a, b, None
    left, right = data["group_a"], data["group_b"]
    if (data["pair_id"] != address or {left, right} != {a, b}
            or data["endpoint_a"] != endpoints[left] or data["endpoint_b"] != endpoints[right]):
        raise ValueError("Gap endpoints do not match the original groups")
    gap = data["value"]
    if record.status is not Status.COMPUTED or data["status"] != "computed" or gap is None:
        return a, b, None
    if not axis._valid_relation_number(gap, 0, 90):
        raise ValueError("Invalid undirected axis gap")
    return a, b, gap


def _members(source):
    """Read original furniture IDs from current or retained Trend binding audits."""
    audit = source.provenance
    bindings = audit.get("member_bindings_audit", audit.get("member_bindings", ()))
    return {item["original_source_id"] for item in bindings if item.get("original_source_id")}


def _fields(raw, _parameters):
    """Visit each published gap once and allocate its directed votes to both endpoints."""
    coverage, = (r for r in raw.outputs if r.channel == "coverage")
    diagnostics, = (r for r in raw.outputs if r.channel == "excluded_axis_diagnostics")
    sources, lineage, endpoints, omitted, unknown = _scope(raw, coverage, diagnostics)

    def reference(record):
        """Point to the exact raw output used in this calculation."""
        return EvidencePackageChannelReference(raw.package_id, raw.output_identity,
                                               record.target["identity"], record.channel)

    scope_refs = (reference(coverage), reference(diagnostics))
    refs = {g: list(scope_refs) for g in sources}
    members = {g: _members(source) for g, source in sources.items()}
    shared = {g: {} for g in sources}
    votes = {g: {} for g in sources}
    pair_count = 0
    for record in raw.outputs:
        if record.channel != "axis_angle_gap":
            continue
        a, b, gap = _pair(record, lineage, endpoints)
        pair_count += 1
        if a in omitted or b in omitted:
            continue
        common = members[a] & members[b]
        if common:
            shared[a][b] = shared[b][a] = tuple(sorted(common))
        ref = reference(record)
        # Avoid subtracting nearly equal values near 90 degrees. The Axis
        # alignment helper also preserves an exact zero at a right angle.
        value = None
        if gap is not None and a not in unknown and b not in unknown:
            value = axis._direction_alignment(gap) / (1.0 + sin(radians(gap)))
        for group, peer in ((a, b), (b, a)):
            # The validated peer axis proves a zero vote even without a gap.
            # Only the reverse vote may still depend on that missing measurement.
            if peer not in unknown and endpoints[peer]["clarity"] == 0:
                votes[group][peer] = 0.0
                if gap is None:
                    continue
            elif value is not None:
                votes[group][peer] = value
            refs[group].append(ref)

    # The raw contract enforces unique target/channel addresses. Canonical
    # pair IDs plus the full count prove that no expected pair was dropped.
    if pair_count != len(sources) * (len(sources) - 1) // 2:
        raise ValueError("Incomplete axis pair roster")
    eligible = sources.keys() - omitted.keys()
    for group, source in sorted(sources.items()):
        peers = sorted(eligible - {group}) if group in eligible else []
        count = len(peers)
        known = len(votes[group])
        total = fsum(votes[group].values())
        metadata = {
            "peer_group_ids": peers, "excluded_groups": omitted,
            "denominator": count, "known_count": known, "coverage": known / count if count else None,
            "clarity": endpoints[group]["clarity"], "clarity_weighted": False,
            "zero_clarity_peer_ids": [p for p in peers if p not in unknown and endpoints[p]["clarity"] == 0],
            "missing_peer_ids": [p for p in peers if p not in votes[group]],
            "shared_members_by_peer": shared[group],
        }
        if shared[group]:
            metadata["dependency"] = "Groups with shared original members are not independent repetitions."
        value, status, reason = None, Status.NOT_AVAILABLE, omitted.get(group) or unknown.get(group)
        if not reason:
            if not count:
                reason = "no_comparable_peers"
            elif known < count:
                # Unknown peers retain one possible vote each in the fixed denominator.
                status, reason = Status.PARTIAL, "incomplete_peer_directions"
                metadata.update(lower_bound=total / count, upper_bound=(total + (count - known)) / count)
            else:
                value, status, reason = total / count, Status.COMPUTED, ""
        yield EvidenceOutputChannel(
            target=source.target, channel="axis_direction_repetition", observation=value, status=status,
            scale=_SCALE, derived_from=tuple(refs[group]), source_ids=coverage.source_ids,
            provenance=metadata, explanation=reason,
        )


def build_group_axis_repetition_processor() -> EvidenceOutputProcessor:
    """Enable continuous direction repetition on base or namespace-bound Axis output."""
    return EvidenceOutputProcessor(function_id="group_axis_repetition", version="group-axis-repetition/1",
                                   function=_fields)


__all__ = ["build_group_axis_repetition_processor"]
