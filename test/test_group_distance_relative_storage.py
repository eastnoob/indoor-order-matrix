"""Check group proximity receipts against independently expanded v1 publications."""

from copy import deepcopy
from dataclasses import replace
import hashlib
import json

import pytest

from ..features import field_core as core
from ..features import group_distance_output_ports as distance
from ..features import group_distance_processing as processing
from ..features import group_distance_proximity_storage as storage
from ..features import output_port_cache as ports
from ..features.cache_store import CacheStore
from ..features.current_scope_entry import current_distance_bundle
from .test_distance_shared_registration import _route_input
from .test_group_axis_current_owner import _owner
from .test_output_port_cache import _rewrite


def _cold(path, port, *, groups=3):
    """Publish a relative field alone, with an unreachable route in the three-group strip."""
    owner = _owner(third=groups >= 3)
    if groups == 4:
        # Four groups distinguish the group row count from the six raw references.
        base = owner.scene.authored_groups
        extra = replace(base[0], id="group_extra", source_id="group_extra")
        owner.scene = replace(owner.scene, authored_groups=(*base, extra))
    bundle = current_distance_bundle(owner.revalidate_current_scope())
    if port == "path_distance":
        bundle = _route_input(bundle)
    parameters = distance.owner.build_group_distance_parameter_snapshot(bundle)
    options = dict(store=CacheStore(path), parameters=parameters, port=port,
                   include_mean=False, include_relative=True, analysis_context=owner.scene.context)
    results = distance.run_distance_fields_from_retained_facts(bundle, **options)
    assert set(results) == {"relative"}
    cold = results["relative"]
    assert not cold.cache_hit and cold.status == "fresh"
    entry, = (item for item in options["store"].list() if item.address.layer == "processed")
    return bundle, options, cold.publication, entry


def _read(bundle, options, reference):
    """Reopen the stored version using independently declared intent for this port."""
    port, parameters = options["port"], options["parameters"]
    contract = distance.distance_port_contracts(bundle, parameters=parameters)[port]
    processor = (processing.build_group_relative_path_distance_processor() if port == "path_distance"
                 else processing.build_group_relative_distance_processor())
    return ports.load_processed_port(options["store"], reference, current_raw_contract=contract,
                                     requested_raw_parameters=parameters, processor=processor)


def _expanded(view):
    """Resolve only explicit index zero and reconstruct the original public byte contract."""
    logical = deepcopy(view)
    assert logical["schema"] == "group-relative-proximity-shared-lineage/v1"
    logical["schema"] = "evidence-processed-output/v1"
    shared = logical.pop("shared_lineage")
    assert set(shared) == {"derived_from", "source_ids"}
    for row in logical["outputs"]:
        assert row.keys().isdisjoint(shared)
        index = row.pop("lineage_ref")
        assert type(index) is int and index == 0
        row.update(shared)
    return logical


@pytest.mark.parametrize("port,groups", [
    ("euclidean_distance", 4), ("path_distance", 2), ("path_distance", 3),
])
def test_shared_group_sources_preserve_full_bytes_and_identity(tmp_path, port, groups):
    """Computed and legitimately missing values keep one immutable copy of all source facts."""
    bundle, options, cold, entry = _cold(tmp_path, port, groups=groups)
    document = json.loads(entry.payload_paths[0].read_bytes())
    assert document["schema"] == "semantic-output-receipt/v2"
    view = document["processed_view"]
    selected = ports.selected_processed_bytes(cold.processed_output)
    assert core._canonical_json(_expanded(view)).encode("utf-8") == selected
    assert cold.ref.payload_fingerprint == hashlib.sha256(selected).hexdigest()
    assert len(core._canonical_json(view).encode("utf-8")) < len(selected)

    # The raw publication is the authority for the scope, including shared members.
    parameters = options["parameters"]
    contract = distance.distance_port_contracts(bundle, parameters=parameters)[port]
    raw = ports.load_raw_port(options["store"], contract, requested_parameters=parameters).raw_view
    references = tuple(core.EvidencePackageChannelReference(
        raw.package_id, raw.output_identity, item.target["identity"], port) for item in raw.outputs)
    members = tuple(sorted({member for item in raw.outputs for member in item.source_ids}))
    assert len(references) == groups * (groups - 1) // 2
    options["store"] = CacheStore(tmp_path)
    restored = _read(bundle, options, cold.ref)
    warm = distance.run_distance_fields_from_retained_facts(bundle, **options)["relative"]
    assert warm.cache_hit and warm.publication == restored == cold
    for publication in (cold, restored, warm.publication):
        rows = publication.processed_output.outputs
        assert publication.ref == cold.ref
        assert len(rows) == groups
        assert rows[0].derived_from == references and rows[0].source_ids == members
        for row in rows:
            assert row.derived_from is rows[0].derived_from and row.source_ids is rows[0].source_ids
            assert (row.observation is None) == (port == "path_distance" and groups == 3)


@pytest.mark.parametrize("fault", ["pair-schema", "expanded-v1", "missing-table", "missing-members", "inline-sources",
                                   "missing-index", "bool-index", "float-index", "invalid-index"])
def test_group_view_rejects_ambiguous_lineage(tmp_path, fault):
    """The shared table and each pointer are mandatory even if logical digests still agree."""
    bundle, options, cold, entry = _cold(tmp_path, "euclidean_distance")
    document = json.loads(entry.payload_paths[0].read_bytes())
    view = document["processed_view"]
    row = view["outputs"][-1]
    if fault == "pair-schema":
        # Here both tables have three rows, so the count cannot distinguish their schemas.
        view["schema"] = "euclidean-proximity-shared-lineage/v1"
    elif fault == "expanded-v1":
        document["schema"] = "semantic-output-receipt/v1"
        document["processed_view"] = _expanded(view)
    elif fault == "missing-table":
        del view["shared_lineage"]
    elif fault == "missing-members":
        del view["shared_lineage"]["source_ids"]
    elif fault == "inline-sources":
        row.update(view["shared_lineage"])
    elif fault == "missing-index":
        del row["lineage_ref"]
    else:
        row["lineage_ref"] = {"bool-index": False, "float-index": 0.0, "invalid-index": 1}[fault]
    _rewrite(entry, document)
    with pytest.raises((TypeError, ValueError)):
        _read(bundle, options, cold.ref)


@pytest.mark.parametrize("fault", ["missing-pair", "foreign-member", "missing-group", "other-port"])
def test_resealed_group_view_still_requires_its_complete_raw_scope(tmp_path, fault):
    """Even new logical and storage digests cannot authorize a subset or a foreign channel."""
    bundle, options, cold, entry = _cold(tmp_path, "path_distance")
    document = json.loads(entry.payload_paths[0].read_bytes())
    view = document["processed_view"]
    shared = view["shared_lineage"]
    if fault == "missing-pair":
        shared["derived_from"].pop()
    elif fault == "foreign-member":
        shared["source_ids"][-1] = "foreign"
    elif fault == "missing-group":
        view["outputs"].pop()
    else:
        _, _, other, other_entry = _cold(tmp_path / "other", "euclidean_distance")
        assert not storage.is_proximity(cold.raw_ref, other.processed_output)
        assert not storage.is_proximity(other.raw_ref, cold.processed_output)
        view["shared_lineage"] = json.loads(other_entry.payload_paths[0].read_bytes())[
            "processed_view"]["shared_lineage"]
    logical = _expanded(view)
    del logical["payload_fingerprint"]
    view["payload_fingerprint"] = logical["payload_fingerprint"] = core.fingerprint_evidence_dependency(logical)
    document["ref"]["payload_fingerprint"] = core.fingerprint_evidence_dependency(logical)
    _rewrite(entry, document)
    with pytest.raises((TypeError, ValueError)):
        _read(bundle, options, ports.OutputPortRef(**document["ref"]))


def test_changed_group_value_gets_a_new_digest(tmp_path):
    """A copied channel cannot retain the digest cached on a verified publication."""
    bundle, options, cold, _ = _cold(tmp_path, "euclidean_distance")
    original = _read(bundle, options, cold.ref)
    first, *others = original.processed_output.outputs
    changed = replace(original.processed_output, outputs=(replace(first, observation=0.125), *others))
    copied = replace(original, processed_output=changed)
    expected = hashlib.sha256(ports.selected_processed_bytes(changed)).hexdigest()
    assert copied.ref == replace(cold.ref, payload_fingerprint=expected)
    assert copied.ref != original.ref
