"""Publish per-group means over registered independent Distance views."""

from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
import math

from .field_core import (
    EvidenceChannelReference, EvidenceOutputChannel, EvidenceOutputProcessor, EvidenceOutputScale,
    EvidencePackageChannelReference, FieldResultStatus as Status, _canonical_json, fingerprint_evidence_dependency,
)
from .group_distance_registration import (
    LEGACY_SCHEMA, PAIR_CHANNEL, SHARED_SCHEMA, PORTS, pair_identity, pair_members, pair_targets,
    uses_shared_registration, validate_registration,
)

_FUNCTION_ID = "group_mean_euclidean_distance"
_VERSION = "group-mean-euclidean-distance/1"
_CHANNEL = "mean_euclidean_distance_m"
_SCALE = EvidenceOutputScale(
    meaning="Mean Euclidean centroid distance to all other original groups",
    units="m", scale_id=_VERSION, normalization_method="Arithmetic mean over N - 1 peers",
)
_PATH_FUNCTION_ID = "group_mean_path_distance"
_PATH_VERSION = "group-mean-path-distance/1"
_PATH_CHANNEL = "mean_path_distance_m"
_PATH_SCALE = EvidenceOutputScale(
    meaning="Mean complete centroid-offset-plus-selected-Free-Space route distance to all other original groups",
    units="m", scale_id=_PATH_VERSION,
    normalization_method="Arithmetic mean over N - 1 peers; requires complete computed path readings",
)
_RELATIVE = {
    "euclidean_distance": ("group_relative_euclidean_proximity", "group-relative-euclidean-proximity/1"),
    "path_distance": ("group_relative_path_proximity", "group-relative-path-proximity/1"),
}
_REASONS = {
    "no_peers": "No other group to compare.",
    "incomplete_reference": "At least one group lacks a complete mean distance.",
    "zero_scale": "The median of group mean distances is zero.",
    None: "",
}


def is_group_relative_distance_recipe(contract, output):
    """Identify a registered group-scale recipe independently of the pair-scale recipes."""
    return (contract.package_id == "group-walk-distance"
            and _RELATIVE.get(contract.output_port) == (output.processor_id, output.processor_version))


def is_group_mean_distance_recipe(contract, output):
    """Limit the change of target kind to the registered independent distance recipe."""
    return (contract.package_id == "group-walk-distance" and contract.output_port == "euclidean_distance"
            and contract.schema_version in (LEGACY_SCHEMA, SHARED_SCHEMA) and output.processor_id == _FUNCTION_ID
            and output.processor_version == _VERSION)


def is_group_mean_path_distance_recipe(contract, output):
    """Limit path-mean group targets to this exact registered Distance recipe."""
    return (contract.package_id == "group-walk-distance" and contract.output_port == "path_distance"
            and contract.schema_version in (LEGACY_SCHEMA, SHARED_SCHEMA)
            and output.processor_id == _PATH_FUNCTION_ID and output.processor_version == _PATH_VERSION)


def _metres(value):
    """Reject booleans and invalid measurements without discarding real zero distances."""
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def _mean_metres(values):
    """Keep the original arithmetic unless a finite mean overflows its intermediate sum."""
    values = tuple(values)
    try:
        return math.fsum(values) / len(values)
    except OverflowError:
        # A convex combination of nonnegative measurements cannot exceed the largest.
        largest = max(values)
        return largest * (math.fsum(value / largest for value in values) / len(values))


def _legacy_members(raw, contract, *, port="euclidean_distance"):
    """Validate a historical inline roster and its complete selected-port pair scope."""
    from .group_distance_evidence_package import _as_status

    if port not in {"euclidean_distance", "path_distance"}:
        raise ValueError("Unknown Distance port for group mean")
    registration = raw.outputs[0].provenance.get("geometry_registration")
    if not isinstance(registration, Mapping) or not isinstance(registration.get("members"), Mapping):
        raise ValueError("Distance requires a registered group roster")
    fingerprint = fingerprint_evidence_dependency(registration)
    if contract is not None and fingerprint != contract.input_fingerprints.get("registration"):
        raise ValueError("Distance registration differs from the selected raw contract")
    members = registration["members"]
    if not members:
        raise ValueError("Empty scope: no registered furniture groups for mean distance")
    for source in raw.source_envelopes:
        query = source.query
        plane = query.plane
        # The native Free Space query includes a display name omitted by geometry_registration.
        if port == "path_distance" and isinstance(plane, Mapping):
            plane = {key: value for key, value in plane.items() if key != "name"}
        # Whole-height occupancy has no query plane. Its registration and exact
        # query are bound separately by the source identity checked below.
        whole_height = (port == "path_distance" and plane is None and query.height_band is None
                        and query.demand is None and source.provenance.get("free_space_result_ref") is None)
        if (query.frame != registration["frame"] or
                (not whole_height and _canonical_json(plane) != _canonical_json(registration["analysis_plane"]))):
            raise ValueError("Distance source queries differ from the registered plane or frame")
    # Derive the complete pair addresses before reading observations. A missing row
    # must never shrink the roster or let two measurements trade endpoints.
    expected = pair_targets(sorted(members), registration["source"])
    sources = {source.target["identity"]: source for source in raw.source_envelopes}
    for row in raw.outputs:
        provenance, observation = row.provenance, row.observation
        if (row.channel != port or provenance.get("schema_version") != LEGACY_SCHEMA
                or provenance.get("geometry_registration") != registration
                or provenance.get("analysis_plane") != registration["analysis_plane"]
                or provenance.get("dependency_fingerprints", {}).get("registration") != fingerprint):
            raise ValueError("Distance pairs require one registered analysis plane and group scope")
        if (not isinstance(observation, Mapping) or row.scale.units != "m" or observation.get("units") != "m"
                or not isinstance(observation.get("group_ids"), tuple)):
            raise ValueError("Distance observations require pair endpoints and metre units")
        pair = tuple(sorted(observation["group_ids"]))
        address = expected.pop(pair, None)
        if (row.target["kind"] != "furniture_group_pair" or row.target["id"] != address
                or row.target["identity"] != address):
            raise ValueError("Unexpected Distance pair or target address")
        status, value = observation["raw_status"], observation["value"]
        if (_as_status(status) is not row.status
                or (not pair and (status != "not_available" or value is not None))):
            raise ValueError("Inconsistent Distance status or value")
        if port == "euclidean_distance":
            # Legacy centroid views allow a flat observation with unordered endpoints.
            if status == "unreachable" or (value is not None and (status != "computed" or not _metres(value))):
                raise ValueError("Inconsistent Euclidean distance status or value")
            continue
        source = sources.pop(address, None)
        reading = observation.get("distance")
        if (source is None or source.target != row.target or observation.get("pair_id") != address
                or not isinstance(reading, Mapping) or reading.get("status") != status
                or type(reading.get("value")) is not type(value) or reading["value"] != value
                or reading.get("units") != "m"
                or (value is not None and (status not in {"computed", "partial"} or not _metres(value)))
                or (status == "computed" and value is None)):
            raise ValueError("Inconsistent path measurement")
        record, = source.value["channels"]
        if (record.observation["group_ids"] != pair or record.observation["pair_id"] != address
                or row.derived_from != (EvidenceChannelReference.from_envelope(source, PAIR_CHANNEL),)
                or _canonical_json(record.observation[PORTS[port]]) != _canonical_json(reading)
                or not source.raw_status == record.status == row.status or record.units != "m"
                or not row.source_ids == source.source_ids == record.source_ids == pair_members(pair, members)
                or not source.provenance == record.provenance == provenance
                or source.cache_identity != pair_identity(row.target, source.query, record.observation,
                    provenance["dependency_fingerprints"], provenance["algorithm_version"], LEGACY_SCHEMA)
                or (contract is not None and contract.input_fingerprints != provenance["dependency_fingerprints"])):
            raise ValueError("Path measurement differs from its source")
    if expected or (port == "path_distance" and sources):
        raise ValueError("Incomplete Distance pair scope")
    return members


def _registered_members(raw, contract, port):
    """Validate the complete registration under the selected raw port contract."""
    if uses_shared_registration(raw) or (contract is not None and contract.schema_version == SHARED_SCHEMA):
        if contract is not None and contract.output_port != port:
            raise ValueError("Registered Distance validation requires its selected port contract")
        return validate_registration(raw, contract, port=port)["members"]
    return _legacy_members(raw, contract, port=port)


def _incident_pairs(raw, *, contract=None, port="euclidean_distance"):
    """Bind every validated raw measurement once to both incident groups."""
    members = _registered_members(raw, contract, port)
    if not members:
        raise ValueError("Empty scope: no registered furniture groups for mean distance")
    incident = {group: {} for group in members}
    for row in raw.outputs:
        reference = EvidencePackageChannelReference(raw.package_id, raw.output_identity,
                                                    row.target["identity"], row.channel)
        # The singleton's empty-pair record provides lineage but never a peer.
        for group in row.observation["group_ids"] or members:
            incident[group][reference] = row.observation["value"]
    return members, incident


def _incident_path_pairs(raw, *, contract=None):
    """Bind exact route statuses and reasons to both registered endpoint groups."""
    members = _registered_members(raw, contract, "path_distance")
    if not members:
        raise ValueError("Empty scope: no registered furniture groups for mean path distance")
    incident = {group: {} for group in members}
    for row in raw.outputs:
        reference = EvidencePackageChannelReference(raw.package_id, raw.output_identity,
                                                    row.target["identity"], row.channel)
        reading = row.observation["distance"]
        item = {"raw_status": row.observation["raw_status"], "value": row.observation["value"],
                "reason": reading.get("reason") or row.explanation}
        # Retain partial numeric values for audit, but do not count them as complete paths.
        for group in row.observation["group_ids"] or members:
            incident[group][reference] = item
    return members, incident


def _coverage(group_ids, readings):
    """Describe the fixed denominator even when incident measurements are missing."""
    denominator = len(group_ids) - 1
    missing = tuple(ref.target_identity for ref, value in readings.items() if denominator and value is None)
    status = Status.PARTIAL if missing else Status.COMPUTED
    if not denominator:
        status = Status.NOT_AVAILABLE
    return status, {"group_ids": group_ids, "denominator": denominator,
                    "observed_count": denominator - len(missing), "missing_pair_ids": missing}


def _group_means(raw, _parameters, *, contract=None):
    """Accumulate both ends of each measurement without changing a missing peer's weight."""
    members, incident = _incident_pairs(raw, contract=contract)
    group_ids = tuple(sorted(members))
    membership_counts = Counter(member for refs in members.values() for member in set(refs))
    source_ids = tuple(sorted({source for row in raw.outputs for source in row.source_ids}))
    for group, readings in incident.items():
        status, coverage = _coverage(group_ids, readings)
        if status is Status.NOT_AVAILABLE:
            value, reason = None, "No other group to compare."
        elif status is Status.PARTIAL:
            value, reason = None, "Missing Euclidean distances to required peers."
        else:
            value, reason = _mean_metres(readings.values()), ""
        # Shared originals remain distinct registered groups, with their dependence visible.
        shared = {member for member in members[group] if membership_counts[member] > 1}
        if shared:
            reason = (reason + " Groups sharing members are not independent.").strip()
        yield EvidenceOutputChannel(
            target={"kind": "furniture_group", "id": group, "identity": group}, channel=_CHANNEL,
            observation=value, status=status, scale=_SCALE, derived_from=tuple(readings),
            source_ids=source_ids, explanation=reason,
            provenance={**coverage, "shared_member_ids": tuple(sorted(shared))})


def validate_group_mean_distance_targets(raw, output):
    """Check saved and newly written targets against raw facts without reprocessing means."""
    members, incident = _incident_pairs(raw.raw_view, contract=raw.contract)
    if len(output.outputs) != len(members):
        raise ValueError("Mean distance must cover every registered group")
    group_ids = tuple(sorted(members))
    for row in output.outputs:
        group = row.target["identity"]
        if (row.target["kind"] != "furniture_group" or row.target["id"] != group or group not in members
                or row.channel != _CHANNEL or row.scale.units != "m"):
            raise ValueError("Invalid mean distance group target or channel")
        # The core already verifies unique target/channel addresses and exact raw references.
        readings = incident[group]
        if set(row.derived_from) != readings.keys():
            raise ValueError("Mean distance must cite exactly the group's incident pairs")
        status, coverage = _coverage(group_ids, readings)
        if any(row.provenance.get(key) != value for key, value in coverage.items()):
            raise ValueError("Mean distance coverage differs from the registered pairs")
        valid_value = _metres(row.observation) if status is Status.COMPUTED else row.observation is None
        if row.status is not status or not valid_value:
            raise ValueError("Mean distance does not match registered peer availability")


def _path_coverage(group_ids, readings):
    """Keep the fixed peer denominator and expose every non-computed route status."""
    denominator = len(group_ids) - 1
    incomplete = tuple(reference.target_identity for reference, reading in readings.items()
                       if denominator and (reading["raw_status"] != "computed"
                                           or not _metres(reading["value"])))
    status = Status.NOT_AVAILABLE if not denominator else (
        Status.PARTIAL if incomplete else Status.COMPUTED)
    statuses = tuple({"pair_id": reference.target_identity,
                      "raw_status": reading["raw_status"], "reason": reading["reason"]}
                     for reference, reading in readings.items())
    return status, {
        "group_ids": group_ids,
        "denominator": denominator,
        "observed_count": denominator - len(incomplete),
        "incomplete_pair_ids": incomplete,
        "pair_statuses": statuses,
    }


def _path_incomplete_explanation(readings, coverage):
    """Name the raw status and retained reason for each peer that blocks a mean."""
    if not coverage["incomplete_pair_ids"]:
        return "No other group to compare." if coverage["denominator"] == 0 else ""
    by_pair = {reference.target_identity: reading for reference, reading in readings.items()}
    details = []
    for pair_id in coverage["incomplete_pair_ids"]:
        reading = by_pair[pair_id]
        reason = f": {reading['reason']}" if reading["reason"] else ""
        details.append(f"{pair_id} ({reading['raw_status']}{reason})")
    return "Mean path distance unavailable; incomplete required peer routes: " + "; ".join(details) + "."


def _group_path_means(raw, _parameters, *, contract=None):
    """Average only complete route readings while retaining every required peer."""
    members, incident = _incident_path_pairs(raw, contract=contract)
    group_ids = tuple(sorted(members))
    membership_counts = Counter(member for refs in members.values() for member in set(refs))
    sources_by_pair = {row.target["identity"]: row.source_ids for row in raw.outputs}
    for group, readings in incident.items():
        status, coverage = _path_coverage(group_ids, readings)
        value = (_mean_metres(reading["value"] for reading in readings.values())
                 if status is Status.COMPUTED else None)
        reason = _path_incomplete_explanation(readings, coverage)
        shared = {member for member in members[group] if membership_counts[member] > 1}
        if shared:
            reason = (reason + " Groups sharing members are not independent.").strip()
        sources = tuple(sorted({source for reference in readings for source in sources_by_pair[reference.target_identity]}))
        yield EvidenceOutputChannel(
            target={"kind": "furniture_group", "id": group, "identity": group},
            channel=_PATH_CHANNEL, observation=value, status=status, scale=_PATH_SCALE,
            derived_from=tuple(readings), source_ids=sources, explanation=reason,
            provenance={**coverage, "shared_member_ids": tuple(sorted(shared))})


def validate_group_mean_path_distance_targets(raw, output):
    """Verify stored path means against exact raw routes and the fixed registered scope."""
    members, incident = _incident_path_pairs(raw.raw_view, contract=raw.contract)
    if len(output.outputs) != len(members):
        raise ValueError("Mean path distance must cover every registered group")
    group_ids = tuple(sorted(members))
    membership_counts = Counter(member for refs in members.values() for member in set(refs))
    sources_by_pair = {row.target["identity"]: row.source_ids for row in raw.raw_view.outputs}
    for row in output.outputs:
        group = row.target["identity"]
        if (row.target["kind"] != "furniture_group" or row.target["id"] != group or group not in members
                or row.channel != _PATH_CHANNEL or row.scale != _PATH_SCALE):
            raise ValueError("Invalid mean path distance group target or channel")
        readings = incident[group]
        if set(row.derived_from) != readings.keys():
            raise ValueError("Mean path distance must cite exactly the group's incident pairs")
        status, coverage = _path_coverage(group_ids, readings)
        if any(row.provenance.get(key) != value for key, value in coverage.items()):
            raise ValueError("Mean path distance coverage differs from the registered pairs")
        valid_value = _metres(row.observation) if status is Status.COMPUTED else row.observation is None
        reason = _path_incomplete_explanation(readings, coverage)
        shared = tuple(sorted({member for member in members[group] if membership_counts[member] > 1}))
        sources = tuple(sorted({source for ref in readings for source in sources_by_pair[ref.target_identity]}))
        if shared:
            reason = (reason + " Groups sharing members are not independent.").strip()
        if (row.status is not status or not valid_value or row.explanation != reason
                or row.provenance.get("shared_member_ids") != shared or row.source_ids != sources):
            raise ValueError("Mean path distance does not match registered peer availability or values")


def build_group_mean_distance_processor() -> EvidenceOutputProcessor:
    """Opt into mean Euclidean centroid distances on original group targets."""
    return EvidenceOutputProcessor(_FUNCTION_ID, _VERSION, _group_means)


def build_group_mean_path_distance_processor() -> EvidenceOutputProcessor:
    """Opt into complete peer means over the selected Distance route readings."""
    return EvidenceOutputProcessor(_PATH_FUNCTION_ID, _PATH_VERSION, _group_path_means)


def _reference(means):
    """Find the median only over the complete roster, preserving a measured zero."""
    if len(means) == 1:
        return None, "no_peers"
    if None in means:
        return None, "incomplete_reference"
    values = sorted(means)
    mid = len(values) // 2
    median = values[mid]
    if len(values) % 2 == 0:
        lower = values[mid - 1]
        total = lower + median
        median = total / 2 if math.isfinite(total) else lower / 2 + median / 2
    return median, "zero_scale" if median == 0 else None


def _relative_rows(raw, port, means):
    """Expose a common scope ruler with all contributing raw pairs on every target."""
    name, version = _RELATIVE[port]
    median, reason = _reference(tuple(means.values()))
    scale = EvidenceOutputScale(
        meaning=f"Proximity relative to the median group mean for {port}", units="1",
        scale_id=version, normalization_method="M / (M + D), M = median of all group mean distances",
        value_range=(0, 1), endpoint_meanings=("Infinite-distance limit", "Zero mean distance"))
    lineage = tuple(EvidencePackageChannelReference(raw.package_id, raw.output_identity,
                    row.target["identity"], row.channel) for row in raw.outputs)
    sources = tuple(sorted({source for row in raw.outputs for source in row.source_ids}))
    provenance = {
        "group_ids": tuple(sorted(means)), "median_m": median, "reason": reason,
        "mean_version": _PATH_VERSION if port == "path_distance" else _VERSION,
        "complete_group_count": sum(value is not None for value in means.values()),
        "denominator": len(means) - 1,
    }
    for group, distance in means.items():
        value = None
        if reason is None:
            # Scale only when the direct denominator would overflow.
            total = median + distance
            value = median / total if math.isfinite(total) else (median / 2) / (median / 2 + distance / 2)
        yield EvidenceOutputChannel(
            target={"kind": "furniture_group", "id": group, "identity": group}, channel=name,
            observation=value, status=Status.NOT_AVAILABLE if reason else Status.COMPUTED, scale=scale,
            derived_from=lineage, source_ids=sources, explanation=_REASONS[reason],
            provenance={**provenance, "mean_m": distance})


def _relative_processor(port, summarize):
    """Keep relative readings directly bound to the selected raw publication."""
    def process(raw, parameters):
        """Convert after aggregation so that a near peer cannot change the ordering."""
        means = {row.target["id"]: row.observation for row in summarize(raw, parameters)}
        return _relative_rows(raw, port, means)

    return EvidenceOutputProcessor(*_RELATIVE[port], process)


def build_group_relative_distance_processor() -> EvidenceOutputProcessor:
    """Opt into dimensionless proximity using all complete Euclidean group means."""
    return _relative_processor("euclidean_distance", _group_means)


def build_group_relative_path_distance_processor() -> EvidenceOutputProcessor:
    """Opt into dimensionless proximity using all complete path group means."""
    return _relative_processor("path_distance", _group_path_means)


def run_group_field_processors(publication, run, *, include_mean, include_relative):
    """Run selected recipes against one verified raw view, sharing arithmetic only on misses."""
    port = publication.contract.output_port
    mean = (build_group_mean_path_distance_processor() if port == "path_distance"
            else build_group_mean_distance_processor())
    results = {}
    summary = None
    source = None

    def summarize(raw, parameters):
        """Rebuild missing summaries from the verified raw records, never from a stored mean."""
        nonlocal summary, source
        if summary is None:
            source = raw
            summary = tuple(mean.function(raw, parameters, contract=publication.contract))
        elif raw is not source:
            raise ValueError("Distance recipes require the same verified raw publication")
        # A mean hit is an independent result. Check its values before publishing a new ruler.
        if "mean" in results and results["mean"].cache_hit:
            saved = results["mean"].publication.processed_output.outputs
            if {r.target["id"]: r.observation for r in saved} != {r.target["id"]: r.observation for r in summary}:
                raise ValueError("Stored group means differ from the selected raw distances")
        return summary

    if include_mean:
        results["mean"] = run(replace(mean, function=summarize))
    if include_relative:
        results["relative"] = run(_relative_processor(port, summarize))
    return results


def validate_group_relative_distance_targets(raw, output):
    """Verify roster, coverage, ruler and full lineage without recomputing peer means."""
    port = raw.contract.output_port
    if (not is_group_relative_distance_recipe(raw.contract, output) or output.parameters
            or output.parameter_snapshot is not None or raw.contract.schema_version not in (LEGACY_SCHEMA, SHARED_SCHEMA)):
        raise ValueError("Invalid group relative distance recipe")
    path = port == "path_distance"
    bind = _incident_path_pairs if path else _incident_pairs
    coverage = _path_coverage if path else _coverage
    members, incident = bind(raw.raw_view, contract=raw.contract)
    means = {}
    for row in output.outputs:
        group = row.target["identity"]
        if group not in members or group in means or "mean_m" not in row.provenance:
            raise ValueError("Invalid group relative distance target or missing mean")
        status, _ = coverage(members, incident[group])
        distance = row.provenance["mean_m"]
        if (not _metres(distance) if status is Status.COMPUTED else distance is not None):
            raise ValueError("Group mean availability differs from its incident pairs")
        means[group] = distance
    if means.keys() != members.keys():
        raise ValueError("Group relative distance requires all registered groups")
    # A valid receipt still needs internally consistent metadata, including the common ruler.
    for row, expected in zip(output.outputs, _relative_rows(raw.raw_view, port, means), strict=True):
        if (row != expected or type(row.observation) is not type(expected.observation)
                or _canonical_json(row.provenance) != _canonical_json(expected.provenance)):
            raise ValueError("Group relative distance differs from the registered scope or scale")
