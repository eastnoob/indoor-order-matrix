"""Check the physical proximity receipt independently of its public v1 identity."""

from copy import deepcopy
from dataclasses import asdict, dataclass, replace
import hashlib
import json
from unittest.mock import Mock

import pytest

from ..features import field_core as core
from ..features import group_distance_evidence_package as recipes
from ..features import group_distance_output_ports as distance
from ..features import output_port_cache as ports
from ..features.cache_store import CacheStore
from ..features.current_scope_entry import current_distance_bundle
from .test_group_axis_current_owner import _owner
from .test_output_port_cache import _rewrite


def _cold(path, factory=recipes.build_euclidean_symmetric_reciprocal_proximity_processor, groups=3):
    """Produce real pair distances and a saved processed selection on a confirmed scene."""
    owner = _owner(third=True)
    # More authored groups can share the same original members. This grows the
    # number of pair addresses while keeping the number of source objects fixed.
    base = owner.scene.authored_groups
    extra = tuple(replace(base[i % len(base)], id=f"group_{i}", source_id=f"group_{i}")
                  for i in range(groups - len(base)))
    owner.scene = replace(owner.scene, authored_groups=base + extra)
    bundle = current_distance_bundle(owner.revalidate_current_scope())
    parameters = recipes.build_group_distance_parameter_snapshot(bundle)
    contract = distance.euclidean_port_contract(bundle, parameters=parameters)
    options = dict(current_owner=owner, store=CacheStore(path), parameters=parameters,
                   processor=factory(expected_target_ids=contract.target_ids))
    cold = distance.run_euclidean_processed_port(**options)
    assert not cold.cache_hit and cold.status == "fresh"
    entry, = (item for item in options["store"].list() if item.address.layer == "processed")
    return options, contract, cold.publication, entry


def _expanded_view(document):
    """Recover the logical v1 view from disk without calling the new reader."""
    assert document["schema"] == "semantic-output-receipt/v2"
    view = deepcopy(document["processed_view"])
    assert view["schema"] == "euclidean-proximity-shared-lineage/v1"
    view["schema"] = "evidence-processed-output/v1"
    shared = view.pop("shared_lineage")
    assert set(shared) == {"derived_from", "source_ids"}
    for row in view["outputs"]:
        assert row.keys().isdisjoint(shared)
        index = row.pop("lineage_ref")
        assert type(index) is int and index == 0
        row.update(shared)
    return view


def _forbidden(*args, **kwargs):
    """An exact hit must neither recalculate evidence nor republish the receipt."""
    pytest.fail("saved selection invoked a producer or cache writer")


def _read(options, contract, ref):
    """Reopen an exact stored reference using independent owner and recipe declarations."""
    return ports.load_processed_port(options["store"], ref, current_raw_contract=contract,
                                     requested_raw_parameters=options["parameters"],
                                     processor=replace(options["processor"], function=_forbidden))


@pytest.mark.parametrize("factory", [
    recipes.build_euclidean_median_proximity_processor,
    recipes.build_euclidean_linear_proximity_processor,
    recipes.build_euclidean_symmetric_reciprocal_proximity_processor,
])
def test_compact_and_historical_hits_preserve_the_same_full_selection(tmp_path, monkeypatch, factory):
    """A saved downstream reference must survive a change of physical representation."""
    options, contract, publication, entry = _cold(tmp_path, factory)
    raw = ports.load_raw_port(options["store"], contract, requested_parameters=options["parameters"])
    view = core.serialize_evidence_processed_output(publication.processed_output)
    selected = core._canonical_json(view).encode("utf-8")
    # Derive the original key and payload digest outside the new storage codec.
    processor = options["processor"]
    key = core.fingerprint_evidence_dependency({
        "schema": "semantic-output-processing/1", "raw_ref": asdict(raw.ref),
        "processor_id": processor.function_id, "processor_version": processor.version,
        "parameters": processor.parameters})
    ref = replace(raw.ref, layer="processed", identity=key, processing_identity=view["processing_identity"],
                  payload_fingerprint=hashlib.sha256(selected).hexdigest())
    assert publication.ref == ref and entry.address == ref.address
    document = json.loads(entry.payload_paths[0].read_bytes())
    assert core._canonical_json(_expanded_view(document)).encode("utf-8") == selected
    expected = tuple(core.EvidencePackageChannelReference(
        raw.raw_view.package_id, raw.raw_view.output_identity, target, "euclidean_distance")
        for target in contract.target_ids)
    monkeypatch.setattr(distance, "evaluate_euclidean_port_from_retained_facts", _forbidden)
    monkeypatch.setattr(options["store"], "put", _forbidden)
    options["processor"] = replace(processor, function=_forbidden)
    for historical in (False, True):
        if historical:
            # Re-create the pre-optimization envelope, including its real storage receipt.
            _rewrite(entry, {"schema": "semantic-output-receipt/v1", "layer": "processed",
                             "raw_ref": asdict(raw.ref), "ref": asdict(ref), "processed_view": view})
        paths = (entry.receipt_path, *entry.payload_paths)
        before = [path.read_bytes() for path in paths]
        hit = distance.run_euclidean_processed_port(**options)
        assert hit.cache_hit and hit.publication == publication and hit.publication.ref == ref
        assert _read(options, contract, ref) == publication
        assert [path.read_bytes() for path in paths] == before
        output = hit.publication.processed_output
        assert ports.selected_processed_bytes(output) == selected
        assert tuple(row.target["identity"] for row in output.outputs) == contract.target_ids
        for row in output.outputs:
            assert row.derived_from == expected
            assert row.source_ids == ("left_table", "middle_table", "right_table")


def test_receipt_growth_tracks_pairs_instead_of_pair_cross_products(tmp_path):
    """Compare physical bytes as the number of distinct pair references grows."""
    sizes = []
    for groups in (6, 12):
        _, _, publication, entry = _cold(tmp_path / str(groups), groups=groups)
        count = groups * (groups - 1) // 2
        assert len(publication.processed_output.outputs) == count
        sizes.append(entry.payload_paths[0].stat().st_size / count)
    # A quadratic receipt would more than triple bytes per pair (15 -> 66 pairs).
    assert sizes[1] < 1.25 * sizes[0]


def test_replaced_observation_gets_its_own_logical_digest(tmp_path):
    """A copy sharing the recipe and addresses must not inherit the old byte digest."""
    options, contract, cold, _ = _cold(tmp_path)
    ref = cold.ref
    original = _read(options, contract, ref)
    output = original.processed_output
    first, *rest = output.outputs
    changed = replace(output, outputs=(replace(first, observation=0.25), *rest))
    copied = replace(original, processed_output=changed)
    digest = hashlib.sha256(ports.selected_processed_bytes(changed)).hexdigest()
    assert digest != ref.payload_fingerprint
    assert copied.ref == replace(ref, payload_fingerprint=digest)


def test_caller_provenance_cannot_pin_a_stale_reference(tmp_path):
    """Only decoded receipts guarantee that nested caller metadata stays immutable."""
    @dataclass(frozen=True)
    class Audit:
        """Model an external frozen record that rebuilds a mutable list on copy."""
        notes: list

        def __post_init__(self):
            """Keep the caller's container convention even when passed a frozen tuple."""
            object.__setattr__(self, "notes", list(self.notes))

    _, _, cold, _ = _cold(tmp_path)
    first, *rest = cold.processed_output.outputs
    row = replace(first, provenance={**first.provenance, "audit": Audit([])})
    output = replace(cold.processed_output, outputs=(row, *rest))
    publication = ports.ProcessedPortPublication(cold.raw_ref, output, cold.identity)
    before = publication.ref
    row.provenance["audit"].notes.append("revised")
    selected = ports.selected_processed_bytes(output)
    assert publication.ref != before
    assert publication.ref.payload_fingerprint == hashlib.sha256(selected).hexdigest()
    document = json.loads(ports.serialize_processed_port_publication(publication))
    assert core._canonical_json(_expanded_view(document)).encode("utf-8") == selected


def test_corrupt_compact_receipt_rebuilds_only_proximity(tmp_path, monkeypatch):
    """A read leaves damaged bytes in place until the owner repairs the selection."""
    options, contract, cold, entry = _cold(tmp_path)
    path, = entry.payload_paths
    original = path.read_bytes()
    # Break the shared reference without changing file size or refreshing the receipt.
    corrupt = original.replace(b'"lineage_ref":0', b'"lineage_ref":1', 1)
    assert corrupt != original
    path.write_bytes(corrupt)
    monkeypatch.setattr(distance, "evaluate_euclidean_port_from_retained_facts", _forbidden)
    assert _read(options, contract, cold.ref) is None
    assert path.read_bytes() == corrupt and not (tmp_path / "quarantine").exists()
    process = Mock(wraps=options["processor"].function)
    options["processor"] = replace(options["processor"], function=process)
    repaired = distance.run_euclidean_processed_port(**options)
    process.assert_called_once()
    assert not repaired.cache_hit and repaired.publication.ref == cold.ref
    assert [p.read_bytes() for p in (tmp_path / "quarantine").rglob("payload.json")] == [corrupt]
    assert _read(options, contract, cold.ref) == cold


@pytest.mark.parametrize("change", [{"function_id": "custom-proximity"}, {"version": "candidate/2"}])
def test_unregistered_recipe_with_identical_output_still_uses_v1(tmp_path, change):
    """Shared arrays alone cannot opt another processor into the registered format."""
    options, contract, original, _ = _cold(tmp_path)
    options["processor"] = replace(options["processor"], **change)
    other = distance.run_euclidean_processed_port(**options).publication
    assert other.processed_output.outputs == original.processed_output.outputs
    entry, = (item for item in options["store"].list() if item.address == other.ref.address)
    assert json.loads(entry.payload_paths[0].read_bytes())["schema"] == "semantic-output-receipt/v1"
    assert _read(options, contract, other.ref) == other


@pytest.mark.parametrize("fault", [
    "missing-pair", "duplicate-pair", "foreign-member", "duplicate-member",
    "missing-output", "wrong-count", "wrong-channel", "one-local-v1-row",
])
def test_resealed_selection_must_still_cover_the_registered_scope(tmp_path, fault):
    """Integrity alone cannot prove that all rows cite the one global ruler."""
    options, contract, publication, entry = _cold(tmp_path)
    document = json.loads(entry.payload_paths[0].read_bytes())
    view = document["processed_view"]
    if fault == "one-local-v1-row":
        # The historical layout could hide a divergent final row after valid ones.
        document["schema"] = "semantic-output-receipt/v1"
        view = document["processed_view"] = core.serialize_evidence_processed_output(publication.processed_output)
        view["outputs"][-1]["derived_from"] = view["outputs"][-1]["derived_from"][-1:]
        logical = view
    else:
        shared = view["shared_lineage"]
        if fault == "missing-pair":
            shared["derived_from"].pop()
        elif fault == "duplicate-pair":
            shared["derived_from"][1] = shared["derived_from"][0]
        elif fault == "foreign-member":
            shared["source_ids"][-1] = "unregistered"
        elif fault == "duplicate-member":
            shared["source_ids"].append(shared["source_ids"][-1])
        elif fault == "missing-output":
            view["outputs"].pop()
        elif fault == "wrong-count":
            view["outputs"][-1]["provenance"]["scope_pair_count"] -= 1
        else:
            view["outputs"][-1]["channel"] = "euclidean_distance"
        logical = _expanded_view(document)
    # Repair both logical v1 digests and the physical receipt and request the
    # changed reference, so even a successful digest comparison cannot mask a fault.
    logical.pop("payload_fingerprint")
    view["payload_fingerprint"] = logical["payload_fingerprint"] = core.fingerprint_evidence_dependency(logical)
    document["ref"]["payload_fingerprint"] = core.fingerprint_evidence_dependency(logical)
    _rewrite(entry, document)
    ref = ports.OutputPortRef(**document["ref"])
    assert ref.address == entry.address
    with pytest.raises((TypeError, ValueError)):
        _read(options, contract, ref)


@pytest.mark.parametrize("index", [False, 0.0, -1, 1, None])
def test_invalid_shared_reference_is_not_an_implicit_default(tmp_path, index):
    """Even an unchanged logical digest cannot legitimize an ambiguous pointer."""
    options, contract, publication, entry = _cold(tmp_path)
    document = json.loads(entry.payload_paths[0].read_bytes())
    document["processed_view"]["outputs"][-1]["lineage_ref"] = index
    _rewrite(entry, document)
    with pytest.raises((TypeError, ValueError)):
        _read(options, contract, publication.ref)


def test_changed_registration_cannot_supply_an_old_upstream(tmp_path):
    """The same group and member sets can describe a different endpoint registration."""
    options, contract, original, entry = _cold(tmp_path)
    owner = options["current_owner"]
    groups = owner.scene.authored_groups
    owner.scene = replace(owner.scene, authored_groups=tuple(
        replace(group, member_refs=other.member_refs)
        for group, other in zip(groups, groups[1:] + groups[:1])))
    bundle = current_distance_bundle(owner.revalidate_current_scope())
    parameters = recipes.build_group_distance_parameter_snapshot(bundle)
    changed = distance.euclidean_port_contract(bundle, parameters=parameters)
    processor = recipes.build_euclidean_symmetric_reciprocal_proximity_processor(
        expected_target_ids=changed.target_ids)
    updated = dict(options, parameters=parameters, processor=processor)
    fresh = distance.run_euclidean_processed_port(**updated)
    assert not fresh.cache_hit and fresh.publication.raw_ref != original.raw_ref
    assert _read(updated, changed, original.ref) is None
    # Both raw entries really exist. Substituting one inside the other selection
    # must fail even if the storage address and the processed bytes still match.
    document = json.loads(entry.payload_paths[0].read_bytes())
    document["raw_ref"] = asdict(fresh.publication.raw_ref)
    _rewrite(entry, document)
    with pytest.raises(ValueError):
        _read(options, contract, original.ref)
