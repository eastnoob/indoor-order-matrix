"""Publish per-group means over one registered independent Euclidean distance view."""

from collections import Counter
from collections.abc import Mapping
import math

from .field_core import (
    EvidenceOutputChannel, EvidenceOutputProcessor, EvidenceOutputScale,
    EvidencePackageChannelReference, FieldResultStatus as Status, fingerprint_evidence_dependency,
)
from .group_distance_registration import (
    LEGACY_SCHEMA, SHARED_SCHEMA, pair_targets, uses_shared_registration, validate_registration,
)

_FUNCTION_ID = "group_mean_euclidean_distance"
_VERSION = "group-mean-euclidean-distance/1"
_CHANNEL = "mean_euclidean_distance_m"
_SCALE = EvidenceOutputScale(
    meaning="Mean Euclidean centroid distance to all other original groups",
    units="m", scale_id=_VERSION, normalization_method="Arithmetic mean over N - 1 peers",
)


def is_group_mean_distance_recipe(contract, output):
    """Limit the change of target kind to the registered independent distance recipe."""
    return (contract.package_id == "group-walk-distance" and contract.output_port == "euclidean_distance"
            and contract.schema_version in (LEGACY_SCHEMA, SHARED_SCHEMA) and output.processor_id == _FUNCTION_ID
            and output.processor_version == _VERSION)


def _metres(value):
    """Reject booleans and invalid measurements without discarding real zero distances."""
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def _legacy_members(raw, contract):
    """Validate the inline roster and addresses in historical independent publications."""
    from .group_distance_evidence_package import _as_status

    registration = raw.outputs[0].provenance.get("geometry_registration")
    if not isinstance(registration, Mapping) or not isinstance(registration.get("members"), Mapping):
        raise ValueError("Euclidean distance requires a registered group roster")
    fingerprint = fingerprint_evidence_dependency(registration)
    if contract is not None and fingerprint != contract.input_fingerprints.get("registration"):
        raise ValueError("Euclidean registration differs from the selected raw contract")
    members = registration["members"]
    if not members:
        raise ValueError("Empty scope: no registered furniture groups for mean distance")
    # An explicit package context can bypass automatic query-plane selection.
    if any(source.query.plane != registration["analysis_plane"] or source.query.frame != registration["frame"]
           for source in raw.source_envelopes):
        raise ValueError("Euclidean source queries differ from the registered plane or frame")
    # Derive the complete pair addresses before reading observations. A missing row
    # must never shrink the roster or let two measurements trade endpoints.
    expected = pair_targets(sorted(members), registration["source"])
    for row in raw.outputs:
        provenance, observation = row.provenance, row.observation
        if (row.channel != "euclidean_distance" or provenance.get("schema_version") != LEGACY_SCHEMA
                or provenance.get("geometry_registration") != registration
                or provenance.get("analysis_plane") != registration["analysis_plane"]
                or provenance.get("dependency_fingerprints", {}).get("registration") != fingerprint):
            raise ValueError("Euclidean pairs require one registered analysis plane and group scope")
        if (not isinstance(observation, Mapping) or row.scale.units != "m" or observation.get("units") != "m"
                or not isinstance(observation.get("group_ids"), tuple)):
            raise ValueError("Euclidean observations require group endpoints and metre units")
        pair = tuple(sorted(observation["group_ids"]))
        address = expected.pop(pair, None)
        if (row.target["kind"] != "furniture_group_pair" or row.target["id"] != address
                or row.target["identity"] != address):
            raise ValueError("Unexpected Euclidean pair or target address")
        status, value = observation["raw_status"], observation["value"]
        if (status == "unreachable" or _as_status(status) is not row.status
                or (value is not None and (status != "computed" or not _metres(value)))
                or (not pair and (status != "not_available" or value is not None))):
            raise ValueError("Inconsistent Euclidean distance status or value")
    if expected:
        raise ValueError("Incomplete Euclidean pair scope")
    return members


def _incident_pairs(raw, *, contract=None):
    """Bind every validated raw measurement once to both incident groups."""
    if uses_shared_registration(raw) or (contract is not None and contract.schema_version == SHARED_SCHEMA):
        members = validate_registration(raw, contract)["members"]
    else:
        members = _legacy_members(raw, contract)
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


def _coverage(group_ids, readings):
    """Describe the fixed denominator even when incident measurements are missing."""
    denominator = len(group_ids) - 1
    missing = tuple(ref.target_identity for ref, value in readings.items() if denominator and value is None)
    status = Status.PARTIAL if missing else Status.COMPUTED
    if not denominator:
        status = Status.NOT_AVAILABLE
    return status, {"group_ids": group_ids, "denominator": denominator,
                    "observed_count": denominator - len(missing), "missing_pair_ids": missing}


def _group_means(raw, _parameters):
    """Accumulate both ends of each measurement without changing a missing peer's weight."""
    members, incident = _incident_pairs(raw)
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
            value, reason = math.fsum(readings.values()) / coverage["denominator"], ""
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


def build_group_mean_distance_processor() -> EvidenceOutputProcessor:
    """Opt into mean Euclidean centroid distances on original group targets."""
    return EvidenceOutputProcessor(_FUNCTION_ID, _VERSION, _group_means)
