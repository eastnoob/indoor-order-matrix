"""Check single-read reuse while preserving selected bytes and upstream admission."""

from collections import Counter

import pytest

from ..features import group_axis_output_ports as axis_ports
from ..features import group_distance_output_ports as distance_ports
from ..features import output_port_cache as ports
from ..features.cache_store import CacheStore
from ..features.current_scope_entry import current_distance_bundle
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
    reads, decodes = Counter(), Counter()

    def read(address, **kwargs):
        """Count selected reads without replacing the real storage validator."""
        reads[address] += 1
        return original_get(address, **kwargs)

    def decode(payload):
        """Count successful typed decodes of the actual validated payloads."""
        publication = original_decode(payload)
        decodes[publication.ref.address] += 1
        return publication

    monkeypatch.setattr(store, "get", read)
    monkeypatch.setattr(ports, "_decode_raw_port", decode)
    warm = run(**options)
    assert warm.keys() == cold.keys()
    for key, original in cold.items():
        reused = warm[key]
        assert reused.cache_hit and reused.cache_reuse == "exact_hit"
        assert reused.cache_location == original.cache_location
        assert reused.status == original.status and reused.cache_status == original.cache_status
        assert ports.serialize_raw_port_publication(reused.publication) == ports.serialize_raw_port_publication(original.publication)
        # Modulation independently checks its pure upstream, even after the pure hit.
        expected = 2 if mode == "modulated" and key == "axis_potential" else 1
        address = original.publication.ref.address
        assert (reads[address], decodes[address]) == (expected, expected)
