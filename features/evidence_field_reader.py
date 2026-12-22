"""Select one existing evidence field without reprocessing, merging or rescaling it."""

from collections.abc import Mapping
from types import MappingProxyType

from .field_core import (
    EvidencePackageChannelReference, EvidencePackageOutput, EvidencePackageResolvedDependency,
    EvidenceProcessedOutput, _resolved_package_channel, _validate_processed_binding,
)


def read_evidence_field(
    raw_output: EvidencePackageOutput, *, channel: str, target_kind: str, package_freshness: str,
    processed_output: EvidenceProcessedOutput | None = None,
) -> Mapping[str, EvidencePackageResolvedDependency]:
    """Index every published target of one kind and channel, retaining each exact source address."""
    if not isinstance(raw_output, EvidencePackageOutput):
        raise TypeError("raw_output must be an EvidencePackageOutput")
    if package_freshness not in {"fresh", "stale", "unavailable"}:
        raise ValueError("package_freshness must be fresh, stale or unavailable")
    publication = raw_output
    port, processing_identity = "raw", None
    if processed_output is not None:
        # Bind the whole field to the exact source bytes once, before any target is selected.
        _validate_processed_binding(processed_output, raw_output)
        if processed_output.error_code is not None:
            raise ValueError(f"Cannot read failed processing: {processed_output.error_code}")
        publication = processed_output
        port, processing_identity = "processed", processed_output.processing_identity

    readings = {}
    for row in publication.outputs:
        # One channel can cover multiple domains, e.g. Isovist floor cells and furniture groups.
        if row.channel != channel or row.target["kind"] != target_kind:
            continue
        identity = row.target["identity"]
        ref = EvidencePackageChannelReference(
            raw_output.package_id, raw_output.output_identity, identity, channel,
            port=port, processing_identity=processing_identity)
        readings[identity] = _resolved_package_channel(ref, row, package_freshness)
    if not readings:
        raise ValueError(f"No {target_kind!r} targets publish {channel!r} on the selected {port} port")
    return MappingProxyType(readings)
