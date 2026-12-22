"""Bound raw-port reuse to verified objects, actual bytes and one owning call."""

from dataclasses import dataclass, replace
import json
from types import MappingProxyType

import pytest

import features.output_port_cache as ports
from features.cache_store import CacheStore
from features.evidence_package_parameters import ParameterSchema, ParameterSpec
from features.field_core import EvidenceOutputScale, FieldResultStatus, _canonical_json, _json_value
from .test_evidence_package_processing import _raw
from .test_output_port_cache import _context, _contract, _projection


def _publication():
    """Build a small selected publication through the existing contract fixture."""
    raw = _raw()
    return ports.bind_raw_port(_contract(raw), raw)


def _count_decodes(monkeypatch):
    """Count the real strict decoder without replacing any admission behavior."""
    original = ports._decode_raw_port
    calls = []

    def decode(payload):
        """Record each full decode and retain all original validation gates."""
        calls.append(payload)
        return original(payload)

    monkeypatch.setattr(ports, "_decode_raw_port", decode)
    return calls


def test_verified_raw_reference_reuses_encoding_without_changing_wire(monkeypatch):
    """A strict read must not re-encode its immutable selected view for each ref."""
    payload = ports.serialize_raw_port_publication(_publication())
    restored = ports._decode_raw_port(payload)
    before = _canonical_json(restored)
    calls = []
    original = ports.selected_raw_bytes

    def encode(raw):
        """Count actual selected-view encodings after the read has succeeded."""
        calls.append(raw)
        return original(raw)

    monkeypatch.setattr(ports, "selected_raw_bytes", encode)
    references = [restored.ref, restored.ref, ports.raw_port_ref(restored)]
    assert references[0] == references[1] == references[2]
    assert ports.serialize_raw_port_publication(restored) == payload
    assert _canonical_json(restored) == before
    assert set(_json_value(restored)) == {"contract", "raw_view", "parameter_snapshot"}
    assert calls == []


def test_verified_raw_read_freezes_nested_json_values():
    """Decoded references cannot outlive mutable nested observations or source facts."""
    original = _publication()
    raw = replace(original.raw_view, outputs=(replace(original.raw_view.outputs[0],
        observation={"rows": [{"value": 1}]}, provenance={"audit": {"steps": ["one"]}}),))
    publication = ports.bind_raw_port(original.contract, raw)
    restored = ports._decode_raw_port(ports.serialize_raw_port_publication(publication))
    output = restored.raw_view.outputs[0]
    assert output.observation["rows"][0]["value"] == 1
    assert output.provenance["audit"]["steps"] == ("one",)
    with pytest.raises(TypeError):
        output.observation["rows"][0]["value"] = 2
    with pytest.raises(TypeError):
        output.provenance["audit"]["steps"][0] = "two"
    with pytest.raises(TypeError):
        restored.raw_view.source_envelopes[0].cache_identity["identity"] = "other"


@pytest.mark.parametrize("container", ["list", "dict"])
def test_decoded_mutable_legacy_explanation_cannot_authorize_reference_reuse(container):
    """Legacy computed explanations may be mutable and must retain uncached refs."""
    publication = _publication()
    explanation = ["one"] if container == "list" else {"note": "one"}
    raw = replace(publication.raw_view, source_envelopes=(replace(
        publication.raw_view.source_envelopes[0], raw_status=FieldResultStatus.COMPUTED,
        explanation=explanation),))
    selected = ports.bind_raw_port(publication.contract, raw)
    restored = ports._decode_raw_port(ports.serialize_raw_port_publication(selected))
    before = restored.ref
    decoded = restored.raw_view.source_envelopes[0].explanation
    if container == "list":
        decoded.append("two")
    else:
        decoded["note"] = "two"
    assert restored.ref != before


@pytest.mark.parametrize("change", ["observation", "contract", "equal-instance"])
def test_replaced_raw_publication_requires_its_own_reference(monkeypatch, change):
    """Replacement must not inherit proof from an earlier decoded object."""
    restored = ports._decode_raw_port(ports.serialize_raw_port_publication(_publication()))
    previous = restored.ref
    changes = {}
    if change == "observation":
        changes["raw_view"] = replace(restored.raw_view, outputs=(replace(
            restored.raw_view.outputs[0], observation={"derived": "changed"}),))
    elif change == "contract":
        changes["contract"] = replace(restored.contract, output_port="other")
    changed = replace(restored, **changes)
    calls = []
    original = ports.selected_raw_bytes

    def encode(raw):
        """Count the independent reference calculation on the replacement."""
        calls.append(raw)
        return original(raw)

    monkeypatch.setattr(ports, "selected_raw_bytes", encode)
    current = changed.ref
    assert len(calls) == 1
    assert (current == previous) is (change == "equal-instance")


@dataclass(frozen=True)
class _ExternallyMutableScale(EvidenceOutputScale):
    """Model a legal external frozen subclass with an unfrozen additional field."""

    notes: object = None


@pytest.mark.parametrize("container", ["list", "mapping-proxy"])
def test_external_frozen_declaration_cannot_authorize_reference_reuse(container):
    """Frozen declarations and mapping proxies do not prove private ownership."""
    publication = _publication()
    backing = ["one"] if container == "list" else {"note": "one"}
    notes = backing if container == "list" else MappingProxyType(backing)
    scale = _ExternallyMutableScale(meaning="external", notes=notes)
    raw = replace(publication.raw_view, outputs=(replace(
        publication.raw_view.outputs[0], scale=scale),))
    external = ports.bind_raw_port(publication.contract, raw)
    before = external.ref
    if container == "list":
        backing.append("two")
    else:
        backing["note"] = "two"
    assert external.ref != before


def test_external_publication_subclass_cannot_supply_verified_reference():
    """A caller-defined namesake property must not act as decoder-issued proof."""
    publication = _publication()
    expected = publication.ref
    claimed_reference = replace(expected, payload_fingerprint="a" * 64)

    class ClaimedRawPublication(ports.RawPortPublication):
        """Expose a false private-slot namesake through an external subclass."""

        @property
        def _verified_ref(self):
            """Claim verification without the strict JSON decoder ever running."""
            return claimed_reference

    external = ClaimedRawPublication(publication.contract, publication.raw_view)
    assert external.ref == expected
    assert ports.raw_port_ref(external) == expected


@pytest.mark.parametrize("cold", [False, True])
def test_one_raw_write_decodes_once_but_reads_each_saved_payload(tmp_path, monkeypatch, cold):
    """Write validation can reuse decoding while retaining staged and final byte reads."""
    store = CacheStore(tmp_path / "cold" if cold else tmp_path)
    publication = _publication()
    calls = _count_decodes(monkeypatch)
    read_storage = store._read_storage
    actual_payloads = []

    def read(address, *, directory=None):
        """Observe real storage reads after all existing wrapper and byte checks."""
        result = read_storage(address, directory=directory)
        if result is not None:
            actual_payloads.append(result[1])
        return result

    monkeypatch.setattr(store, "_read_storage", read)
    entry = ports.save_raw_port(store, publication)
    payload = entry.payload_paths[0].read_bytes()
    assert actual_payloads == [payload, payload]
    assert calls == [payload]
    assert payload == ports.serialize_raw_port_publication(publication)


def test_separate_raw_writes_validate_independently(tmp_path, monkeypatch):
    """An earlier successful save cannot authorize a later owning invocation."""
    store = CacheStore(tmp_path)
    publication = _publication()
    calls = _count_decodes(monkeypatch)
    first = ports.save_raw_port(store, publication)
    second = ports.save_raw_port(store, publication)
    assert first.payload_paths[0].read_bytes() == second.payload_paths[0].read_bytes()
    assert len(calls) == 2


def test_raw_read_session_distinguishes_exact_bytes_and_auth_context(monkeypatch):
    """Equal logical JSON or a different authentication context require another decode."""
    publication = _publication()
    payload = ports.serialize_raw_port_publication(publication)
    context = _context(publication)
    calls = _count_decodes(monkeypatch)
    session = ports._PortReadSession()
    original = session.raw(payload, context)
    assert session.raw(payload, replace(context)) is original
    assert session.raw(b" " + payload, context).ref == original.ref
    assert session.raw(payload, replace(context, auth_key_id="other", auth_key=b"key")).ref == original.ref
    assert len(calls) == 3


def test_raw_read_session_rejects_bool_integer_context_alias(monkeypatch):
    """Python bool/int equality must not reuse a differently typed owner contract."""
    raw = _raw()
    snapshot = ParameterSchema(raw.package_id, "flag/1", (ParameterSpec("flag", bool, True),)).resolve()
    contract = replace(_contract(raw), parameter_projection=_projection(snapshot, ["flag"]))
    publication = ports.bind_raw_port(contract, raw, parameter_snapshot=snapshot)
    payload = ports.serialize_raw_port_publication(publication)
    context = _context(publication)
    changed = _json_value(context.contract)
    changed["port_contract"]["parameter_projection"]["values"]["flag"] = 1
    changed_context = replace(context, contract=changed)
    assert changed_context == context
    calls = _count_decodes(monkeypatch)
    session = ports._PortReadSession()
    session.raw(payload, context)
    with pytest.raises(ValueError, match="storage contract"):
        session.raw(payload, changed_context)
    assert len(calls) == 2


@pytest.mark.parametrize("change", ["bytes", "address", "contract"])
def test_raw_read_session_rechecks_tampering_after_success(monkeypatch, change):
    """A previous decode cannot mask payload, address or contract replacement."""
    publication = _publication()
    payload = ports.serialize_raw_port_publication(publication)
    context = _context(publication)
    calls = _count_decodes(monkeypatch)
    session = ports._PortReadSession()
    session.raw(payload, context)
    if change == "bytes":
        document = json.loads(payload)
        document["ref"]["payload_fingerprint"] = "a" * 64
        payload = _canonical_json(document).encode()
    elif change == "address":
        context = replace(context, address=replace(context.address, output_port="other"))
    else:
        context = replace(context, contract={})
    with pytest.raises(ValueError):
        session.raw(payload, context)
    assert len(calls) == 2


def test_raw_read_session_does_not_cache_validation_exceptions(monkeypatch):
    """An exception cannot seed successful reuse for the same bytes and context."""
    publication = _publication()
    payload = ports.serialize_raw_port_publication(publication)
    context = replace(_context(publication), contract={})
    calls = _count_decodes(monkeypatch)
    session = ports._PortReadSession()
    for _ in range(2):
        with pytest.raises(ValueError, match="storage contract"):
            session.raw(payload, context)
    assert len(calls) == 2
