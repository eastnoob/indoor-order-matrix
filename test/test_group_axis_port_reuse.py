"""Check single-read reuse while preserving selected bytes and upstream admission."""

from collections import Counter

import pytest

from ..features import group_axis_output_ports as axis_ports
from ..features import group_axis_potential_field as axis
from ..features import group_distance_output_ports as distance_ports
from ..features import output_port_cache as ports
from ..features.cache_store import CacheStore
from ..features.current_scope_entry import current_distance_bundle, current_trend_sources, normalize_envelopes
from ..features.group_axis_potential_field import build_group_axis_parameter_snapshot
from ..features.group_distance_evidence_package import build_group_distance_parameter_snapshot
from .test_group_axis_current_owner import _modulation_options, _owner


@pytest.mark.parametrize("mode", ["distance", "pure", "modulated"])
def test_warm_ports_read_each_selected_receipt_once(tmp_path, monkeypatch, mode):
    """Count reads and decodes independently, including required upstream validation."""
    owner = _owner(third=mode == "modulated")
    if mode == "distance":
        bundle = current_distance_bundle(owner.revalidate_current_scope())
        options = dict(bundle=bundle, store=CacheStore(tmp_path),
                       parameters=build_group_distance_parameter_snapshot(bundle))
        run = distance_ports.run_group_distance_ports_from_retained_facts
    else:
        options = (_modulation_options(owner, tmp_path) if mode == "modulated" else
                   dict(current_owner=owner, store=CacheStore(tmp_path),
                        parameters=build_group_axis_parameter_snapshot(distance_modulation_enabled=False)))
        run = axis_ports.run_group_axis_output_ports
    cold = run(**options)
    store = options["store"]
    original_get, original_decode = store.get, ports._decode_raw_port
    original_processed = ports._validated_processed_port
    reads, decodes, processed_decodes = Counter(), Counter(), Counter()

    def read(address, **kwargs):
        """Count selected reads without replacing the real storage validator."""
        reads[address] += 1
        return original_get(address, **kwargs)

    def decode(payload):
        """Count successful typed decodes of the actual validated payloads."""
        publication = original_decode(payload)
        decodes[publication.ref.address] += 1
        return publication

    def decode_processed(payload, context, raw):
        """Count typed processed validation separately from raw dependency reads."""
        publication = original_processed(payload, context, raw)
        processed_decodes[publication.ref.address] += 1
        return publication

    monkeypatch.setattr(store, "get", read)
    monkeypatch.setattr(ports, "_decode_raw_port", decode)
    monkeypatch.setattr(ports, "_validated_processed_port", decode_processed)
    warm = run(**options)
    assert warm.keys() == cold.keys()
    for key, original in cold.items():
        reused = warm[key]
        assert reused.cache_hit and reused.cache_reuse == "exact_hit"
        assert reused.cache_location == original.cache_location
        assert reused.status == original.status and reused.cache_status == original.cache_status
        assert ports.serialize_raw_port_publication(reused.publication) == ports.serialize_raw_port_publication(original.publication)
        # Storage still checks live upstream availability. Identical bytes in
        # that second check must reuse this call's successful typed decode.
        expected_reads = 2 if mode == "modulated" and key == "axis_potential" else 1
        address = original.publication.ref.address
        assert (reads[address], decodes[address]) == (expected_reads, 1)
    if mode == "modulated":
        raw = options["distance_raw"].ref.address
        processed = options["distance_processed"].ref.address
        assert (reads[raw], decodes[raw]) == (2, 1)
        assert reads[processed] == 2
        assert processed_decodes[processed] == 1


@pytest.mark.parametrize("modulated", [False, True])
def test_axis_package_rejects_prior_version_and_retains_its_receipt(tmp_path, monkeypatch, modulated):
    """Identical sources must miss the pre-fix version, then reuse the new publication."""
    owner = _owner(third=modulated)
    options = {"cache_directory": tmp_path}
    run = axis.run_group_axis_potential_package
    version = "axis-with-relations-v2"
    if modulated:
        # Combined modulation is a retained-facts route. Use a verified Euclidean pair set.
        facts = _modulation_options(owner, tmp_path / "distance")
        options["distance_modulation"] = axis_ports.bind_port_distance_modulation(
            facts["distance_raw"], facts["distance_processed"], store=facts["store"],
            processor=facts["distance_processor"], current_raw_contract=facts["current_distance_contract"],
            requested_raw_parameters=facts["requested_distance_parameters"],
            compatibility=facts["compatibility"], dependency_graph=facts["dependency_graph"])
        run = axis.run_group_axis_potential_package_from_retained_facts
        # Retained input uses the saved plane mapping, just like a warm read.
        options["source_envelopes"] = normalize_envelopes(current_trend_sources(owner.revalidate_current_scope()))
        version += "+distance-modulation-1"
    else:
        options["current_owner"] = owner
    with monkeypatch.context() as prior:
        prior.setattr(axis, "OUTPUT_FUNCTION_VERSION", "axis-with-relations-v1")
        old = run(**options)
    receipt = tmp_path / (old["cache_key"] + ".json")
    saved = receipt.read_bytes()
    cold = run(**options)
    assert not cold["cache_hit"] and cold["cache_key"] != old["cache_key"]
    assert cold["contract"]["algorithm_version"] == cold["raw_output"].output_function_version == version
    warm = run(**options)
    assert warm["cache_hit"] and warm["raw_output"] == cold["raw_output"]
    assert receipt.read_bytes() == saved


def test_axis_version_invalidates_both_selected_ports(tmp_path, monkeypatch):
    """The modulated address must track the pure axis version even with unchanged distances."""
    options = _modulation_options(_owner(third=True), tmp_path)
    with monkeypatch.context() as prior:
        prior.setattr(axis, "OUTPUT_FUNCTION_VERSION", "axis-with-relations-v1")
        old = axis_ports.run_group_axis_output_ports(**options)
    saved = {path: path.read_bytes() for entry in options["store"].list(package_id=axis.PACKAGE_ID)
             for path in (entry.receipt_path, *entry.payload_paths)}
    cold = axis_ports.run_group_axis_output_ports(**options)
    warm = axis_ports.run_group_axis_output_ports(**options)
    for name in ("axis_potential", "distance_modulated_axis_support"):
        assert not cold[name].cache_hit
        assert cold[name].publication.ref.address != old[name].publication.ref.address
        assert warm[name].cache_hit and warm[name].publication == cold[name].publication
    upstreams = cold["distance_modulated_axis_support"].publication.contract.upstream_refs
    assert cold["axis_potential"].publication.ref in upstreams
    assert saved and all(path.read_bytes() == data for path, data in saved.items())
