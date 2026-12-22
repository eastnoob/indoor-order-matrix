"""Store shared Distance lineage once while preserving the complete logical v1 bytes."""

from dataclasses import fields
import hashlib
from typing import NamedTuple

from . import group_distance_processing as processing
from .field_core import (
    EvidenceOutputChannel, EvidenceOutputScale, EvidencePackageChannelReference,
    EvidenceProcessedOutput, FieldResultStatus, _canonical_json, _snapshot_record,
    _validate_processed_binding,
)


RECEIPT_SCHEMA = "semantic-output-receipt/v2"
_VIEW_SCHEMA = "euclidean-proximity-shared-lineage/v1"
_GROUP_VIEW_SCHEMA = "group-relative-proximity-shared-lineage/v1"
_CHANNELS = {
    ("euclidean_median_relative_proximity", "euclidean-median-relative-proximity/1"):
        "euclidean_relative_proximity",
    ("euclidean_linear_relative_proximity", "euclidean-linear-relative-proximity/1"):
        "euclidean_linear_relative_proximity",
    ("euclidean_symmetric_reciprocal_relative_proximity",
     "euclidean-symmetric-reciprocal-relative-proximity/1"):
        "euclidean_symmetric_reciprocal_relative_proximity",
}


def is_group_proximity(raw_ref, output):
    """Select successful group proximity recipes only on their own raw port."""
    return (output.error_code is None and output.parameter_snapshot is None
            and processing.is_group_relative_distance_recipe(raw_ref, output))


def is_proximity(raw_ref, output):
    """Allow shared storage only for registered pair or group proximity readings."""
    return is_group_proximity(raw_ref, output) or (
        raw_ref.package_id == "group-walk-distance" and raw_ref.output_port == "euclidean_distance"
        and output.error_code is None and output.parameter_snapshot is None
        and (output.processor_id, output.processor_version) in _CHANNELS)


def validate_scope(raw, output):
    """Bind both historical and compact readings to every original raw pair and member."""
    if is_group_proximity(raw.contract, output):
        # Every group cites every pair, but only the registered roster determines
        # how many rows there are and when the common reference is unavailable.
        return processing.validate_group_relative_distance_targets(raw, output)

    from .group_distance_evidence_package import _euclidean_proximity_scope

    # Reuse the producer's scope admission, without calculating a normalization
    # or calling the processor. A subset can have valid individual references.
    expected = output.parameters.get("expected_target_ids")
    if type(expected) is not tuple or any(type(identity) is not str for identity in expected):
        raise ValueError("Euclidean proximity requires its declared target scope")
    pairs, _, lineage, sources = _euclidean_proximity_scope(raw.raw_view, output.parameters)
    if len(pairs) != len(raw.raw_view.outputs) or len(output.outputs) != len(pairs):
        raise ValueError("Euclidean proximity must cover the complete pair scope")
    channel = _CHANNELS[output.processor_id, output.processor_version]
    first = output.outputs[0]
    if first.derived_from != lineage or first.source_ids != sources:
        raise ValueError("Euclidean proximity requires all raw pair references and member sources")
    # Raw and processed outputs are both sorted by their unique pair addresses.
    for row, pair in zip(output.outputs, pairs):
        if (row.target != pair.target or row.channel != channel or row.scale.scale_id != output.processor_version
                or row.provenance.get("method") != output.processor_id
                or row.provenance.get("algorithm_version") != output.processor_version
                or type(row.provenance.get("scope_pair_count")) is not int
                or row.provenance["scope_pair_count"] != len(pairs)):
            raise ValueError("Euclidean proximity target, channel or scope provenance differs")
        if (row.status is not FieldResultStatus.COMPUTED or type(row.observation) not in (int, float)
                or not 0 <= row.observation <= 1):
            raise ValueError("Euclidean proximity requires a computed reading in [0, 1]")
        if row.derived_from != first.derived_from or row.source_ids != first.source_ids:
            raise ValueError("Euclidean proximity rows must cite the same complete lineage")


class Encoding(NamedTuple):
    """Pair the compact projection with the digest of the original selected bytes."""

    view: dict
    selected_fingerprint: str


def _bytes(value):
    """Use the same Unicode, numeric and raw-reference encoding as the field core."""
    return _canonical_json(value).encode("utf-8")


def _v1_fingerprints(header, rows, shared):
    """Hash the canonical v1 stream once, without expanding the two repeated arrays."""
    # Both hashes have the same sorted prefix through 'outputs'. Only the tail
    # of the selected view also includes the inner content fingerprint.
    before = {key: value for key, value in header.items() if key < "outputs"}
    after = {key: value for key, value in header.items() if key > "outputs"}
    digest = hashlib.sha256(_bytes(before)[:-1] + b',"outputs":[')
    arrays = {key: _bytes(value) for key, value in shared.items()}
    for index, row in enumerate(rows):
        digest.update(b",{" if index else b"{")
        for position, key in enumerate(sorted(row.keys() | arrays.keys())):
            digest.update((b"," if position else b"") + _bytes(key) + b":")
            digest.update(arrays[key] if key in arrays else _bytes(row[key]))
        digest.update(b"}")
    digest.update(b"],")
    inner = digest.copy()
    inner.update(_bytes(after)[1:])
    fingerprint = inner.hexdigest()
    digest.update(_bytes({**after, "payload_fingerprint": fingerprint})[1:])
    return fingerprint, digest.hexdigest()


def encode(output):
    """Project immutable channels into one lossless lineage table and local readings."""
    first = output.outputs[0]
    shared = {"derived_from": first.derived_from, "source_ids": first.source_ids}
    rows = []
    for row in output.outputs:
        # Never choose a representative if the declared dependencies diverge.
        if row.derived_from != first.derived_from or row.source_ids != first.source_ids:
            raise ValueError("Proximity rows must cite the same complete lineage")
        rows.append({f.name: getattr(row, f.name) for f in fields(row) if f.name not in shared})
    header = {f.name: getattr(output, f.name) for f in fields(output)
              if f.name not in ("outputs", "parameter_snapshot")}
    header.update(schema="evidence-processed-output/v1", processing_identity=output.processing_identity)
    inner, selected = _v1_fingerprints(header, rows, shared)
    # The caller admits only registered recipes. Select their wire format by
    # recipe, independent of any caller-supplied target kind or number of rows.
    schema = _VIEW_SCHEMA if (output.processor_id, output.processor_version) in _CHANNELS else _GROUP_VIEW_SCHEMA
    view = {**header, "schema": schema, "payload_fingerprint": inner,
            "shared_lineage": shared, "outputs": [{**row, "lineage_ref": 0} for row in rows]}
    return Encoding(view, selected)


def decode(view, raw):
    """Restore typed channels with shared immutable references; the caller verifies re-encoding."""
    if type(view) is not dict or view.get("schema") not in (_VIEW_SCHEMA, _GROUP_VIEW_SCHEMA):
        raise ValueError("Invalid shared proximity schema")
    data = dict(view)
    # Neither supplied digest is authoritative. The complete view, including
    # both declarations, must match the canonical encoding of the typed result.
    for key in ("schema", "processing_identity", "payload_fingerprint"):
        data.pop(key, None)
    shared = data.pop("shared_lineage", None)
    if (type(shared) is not dict or shared.keys() != {"derived_from", "source_ids"}
            or type(shared["derived_from"]) is not list or type(shared["source_ids"]) is not list):
        raise ValueError("Invalid shared proximity lineage")
    data = _snapshot_record(data, EvidenceProcessedOutput)
    # Both formats cite the entire raw scope. Only the pair format has one
    # output per raw measurement; group coverage is checked against registration.
    if len(shared["derived_from"]) != len(raw.raw_view.outputs):
        raise ValueError("Proximity lineage must cover every original pair")
    if view["schema"] == _VIEW_SCHEMA and len(data["outputs"]) != len(raw.raw_view.outputs):
        raise ValueError("Euclidean proximity must cover every original pair")
    lineage = tuple(EvidencePackageChannelReference(**_snapshot_record(ref, EvidencePackageChannelReference))
                    for ref in shared["derived_from"])
    sources = tuple(shared["source_ids"])
    rows = []
    for item in data["outputs"]:
        if (type(item) is not dict or type(item.get("lineage_ref")) is not int
                or item["lineage_ref"] != 0 or item.keys() & shared.keys()):
            raise ValueError("Proximity row requires only lineage_ref 0")
        row = {**item, **shared}
        del row["lineage_ref"]
        row = _snapshot_record(row, EvidenceOutputChannel)
        row["scale"] = EvidenceOutputScale(**_snapshot_record(row["scale"], EvidenceOutputScale))
        row.update(derived_from=lineage, source_ids=sources)
        rows.append(EvidenceOutputChannel(**row))
    data["outputs"] = tuple(rows)
    output = EvidenceProcessedOutput(**data)
    if (not is_proximity(raw.contract, output)
            or is_group_proximity(raw.contract, output) != (view["schema"] == _GROUP_VIEW_SCHEMA)):
        raise ValueError("Shared proximity schema does not match its registered port and processor")
    _validate_processed_binding(output, raw.raw_view)
    return output
