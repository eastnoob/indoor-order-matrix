"""Independent semantic distance publication and verified-adoption contracts."""

from dataclasses import replace
import json

import pytest

from features.field_core import FieldResultStatus
from features.group_distance_processing import build_group_mean_distance_processor
from features.output_port_cache import load_processed_port, serialize_processed_port_publication
from features.cache_paths import CacheAddress
from features.cache_store import CacheStore
from features.evidence_package_storage import legacy_candidate_contract, serialize_raw_output_bytes
from features import group_distance_evidence_package as owner
from features.group_distance_evidence_package import build_group_distance_parameter_snapshot, run_group_distance_package_from_retained_facts
from features import group_distance_output_ports as ports
from .test_evidence_package_output import _package_context
from .test_group_distance import _missing_bundle


def _bundle(total=1.0):
    """Vary policy with explicitly unavailable geometry rather than inventing a scene."""
    return replace(_missing_bundle(), clearance_policy={
        "min_left_m": 0.225, "min_right_m": 0.225, "min_total_m": total,
    })


def _parameters(bundle):
    """Resolve current intent independently through the existing package owner."""
    return build_group_distance_parameter_snapshot(bundle)


def _forbidden(*args, **kwargs):
    """Fail when an exact cache hit unexpectedly executes a producer."""
    pytest.fail("an independently cached producer ran again")


def test_euclidean_processing_controller_does_not_request_route_work(tmp_path, monkeypatch):
    """The optional selected processing entry can operate without any route selector."""
    store = CacheStore(tmp_path)
    bundle = _bundle()
    monkeypatch.setattr(ports, "evaluate_path_port", _forbidden)
    monkeypatch.setattr(ports, "distance_port_contracts", _forbidden)
    first = ports.run_euclidean_processed_port_from_retained_facts(bundle, store=store,
        parameters=_parameters(bundle), processor=None, analysis_context=_package_context())
    assert first.publication.raw_ref.output_port == "euclidean_distance"
    assert first.publication.processed_output.error_code == "OUTPUT_FUNCTION_NOT_CONFIGURED"
    monkeypatch.setattr(ports, "evaluate_euclidean_port_from_retained_facts", _forbidden)
    second = ports.run_euclidean_processed_port_from_retained_facts(bundle, store=store,
        parameters=_parameters(bundle), processor=None, analysis_context=_package_context())
    assert second.publication.raw_ref == first.publication.raw_ref
    assert len(store.list()) == 1


def test_euclidean_processing_controller_preserves_corrupt_raw_before_rebuild(tmp_path, monkeypatch):
    """A selected centroid storage failure rebuilds that item and retains rejected bytes."""
    store = CacheStore(tmp_path)
    bundle = _bundle()
    first = ports.run_euclidean_processed_port_from_retained_facts(bundle, store=store,
        parameters=_parameters(bundle), processor=None, analysis_context=_package_context())
    entry = store.list()[0]
    corrupted = entry.payload_paths[0].read_bytes() + b" "
    entry.payload_paths[0].write_bytes(corrupted)
    monkeypatch.setattr(ports, "evaluate_path_port", _forbidden)
    monkeypatch.setattr(ports, "distance_port_contracts", _forbidden)
    original = ports.evaluate_euclidean_port_from_retained_facts
    calls = []

    def evaluate(*args, **kwargs):
        """Count the one producer responsible for the corrupted selected raw address."""
        calls.append(args[0])
        return original(*args, **kwargs)

    monkeypatch.setattr(ports, "evaluate_euclidean_port_from_retained_facts", evaluate)
    repaired = ports.run_euclidean_processed_port_from_retained_facts(bundle, store=store,
        parameters=_parameters(bundle), processor=None, analysis_context=_package_context())
    assert repaired.publication.raw_ref == first.publication.raw_ref and calls == [bundle]
    assert [path.read_bytes() for path in (tmp_path / "quarantine").rglob("payload.json")] == [corrupted]


def test_policy_one_two_one_reuses_euclidean_and_restores_path(tmp_path, monkeypatch):
    """Only path versions depend on clearance policy and restoring values restores reuse."""
    store = CacheStore(tmp_path)
    first_bundle, second_bundle = _bundle(), _bundle(2.0)
    first = ports.run_group_distance_ports_from_retained_facts(first_bundle, store=store, parameters=_parameters(first_bundle), analysis_context=_package_context())
    monkeypatch.setattr(ports, "evaluate_euclidean_port_from_retained_facts", _forbidden)
    second = ports.run_group_distance_ports_from_retained_facts(second_bundle, store=store, parameters=_parameters(second_bundle), analysis_context=_package_context())
    assert second["euclidean_distance"].cache_hit is True
    assert second["path_distance"].cache_hit is False
    assert first["euclidean_distance"].publication.ref == second["euclidean_distance"].publication.ref
    assert first["path_distance"].publication.ref.identity != second["path_distance"].publication.ref.identity
    monkeypatch.setattr(ports, "evaluate_path_port", _forbidden)
    restored = ports.run_group_distance_ports_from_retained_facts(first_bundle, store=store, parameters=_parameters(first_bundle), analysis_context=_package_context())
    assert all(result.cache_hit for result in restored.values())
    assert restored["path_distance"].publication.ref == first["path_distance"].publication.ref


def test_shapely_version_invalidates_path_and_restores_cached_refs(tmp_path, monkeypatch):
    """A numerical dependency change misses; restoring it reuses the original saved bytes."""
    store = CacheStore(tmp_path)
    bundle = _bundle()
    parameters = _parameters(bundle)
    first = ports.run_group_distance_ports_from_retained_facts(bundle, store=store, parameters=parameters, analysis_context=_package_context())
    original_bytes = {entry.address: entry.payload_paths[0].read_bytes() for entry in store.list()}
    version = ports.kernel.shapely.__version__
    monkeypatch.setattr(ports.kernel.shapely, "__version__", version + "-changed")
    changed = ports.run_group_distance_ports_from_retained_facts(bundle, store=store, parameters=parameters, analysis_context=_package_context())
    assert all(not result.cache_hit for result in changed.values())
    assert changed["path_distance"].publication.ref != first["path_distance"].publication.ref
    monkeypatch.setattr(ports.kernel.shapely, "__version__", version)
    monkeypatch.setattr(ports, "evaluate_euclidean_port_from_retained_facts", _forbidden)
    monkeypatch.setattr(ports, "evaluate_path_port", _forbidden)
    restored = ports.run_group_distance_ports_from_retained_facts(bundle, store=store, parameters=parameters, analysis_context=_package_context())
    assert all(result.cache_hit for result in restored.values())
    assert {port: result.publication.ref for port, result in restored.items()} == {
        port: result.publication.ref for port, result in first.items()}
    assert {entry.address: entry.payload_paths[0].read_bytes() for entry in store.list()
            if entry.address in original_bytes} == original_bytes


def test_runner_adopts_combined_entry_before_any_semantic_producer(tmp_path, monkeypatch):
    """Reopen an original B receipt before projecting either standalone view."""
    bundle = _bundle()
    run_group_distance_package_from_retained_facts(bundle, cache_directory=tmp_path, temporary_cache_root=tmp_path, analysis_context=_package_context())
    store = CacheStore(tmp_path)
    entry = next(item for item in store.list() if item.address.output_port == "combined")
    original = entry.payload_paths[0].read_bytes()
    monkeypatch.setattr(ports, "evaluate_euclidean_port_from_retained_facts", _forbidden)
    monkeypatch.setattr(ports, "evaluate_path_port", _forbidden)
    result = ports.run_group_distance_ports_from_retained_facts(bundle, store=store, parameters=_parameters(bundle), legacy_entry=entry, analysis_context=_package_context())
    assert all(item.cache_hit and item.cache_reuse == "legacy_adopted" for item in result.values())
    assert all(item.publication.parameter_snapshot == _parameters(bundle) for item in result.values())
    assert entry.payload_paths[0].read_bytes() == original
    assert len(store.list()) == 3


def test_owner_bundle_disagreement_rejected_before_publication(tmp_path):
    """Current intent cannot silently differ from the bundle supplied to the producer."""
    with pytest.raises(ValueError, match="parameters"):
        ports.run_group_distance_ports_from_retained_facts(_bundle(), store=CacheStore(tmp_path), parameters=_parameters(_bundle(2.0)), analysis_context=_package_context())


def test_euclidean_source_locator_is_not_a_calculation_input():
    """Recognized factual project identity excludes absolute locator and capture session."""
    first = replace(_bundle(), source_identity={"project_global_id": "project", "frame": "world", "ifc_source_identity": "P:/a.ifc", "capture_digest": "a"})
    second = replace(first, source_identity={**first.source_identity, "ifc_source_identity": "Q:/b.ifc", "capture_digest": "b"})
    a = ports.evaluate_euclidean_port_from_retained_facts(first, parameters=_parameters(first), analysis_context=_package_context())
    b = ports.evaluate_euclidean_port_from_retained_facts(second, parameters=_parameters(second), analysis_context=_package_context())
    assert a.ref == b.ref


@pytest.mark.parametrize("changed", ["parameters", "source"])
def test_combined_projection_rejects_wrong_current_context(tmp_path, monkeypatch, changed):
    """A valid old receipt cannot authenticate a different current source or intent."""
    bundle = _bundle()
    run_group_distance_package_from_retained_facts(bundle, cache_directory=tmp_path, temporary_cache_root=tmp_path, analysis_context=_package_context())
    store = CacheStore(tmp_path)
    entry = next(iter(store.list()))
    original = entry.payload_paths[0].read_bytes()
    current = (_bundle(2.0) if changed == "parameters" else
               replace(bundle, source_identity={"id": "different-source"}))
    monkeypatch.setattr(ports, "evaluate_euclidean_port_from_retained_facts", _forbidden)
    monkeypatch.setattr(ports, "evaluate_path_port", _forbidden)
    with pytest.raises(ValueError):
        ports.run_group_distance_ports_from_retained_facts(current, store=store, parameters=_parameters(current), legacy_entry=entry, analysis_context=_package_context())
    assert all(item.address.output_port == "combined" for item in store.list())
    assert entry.payload_paths[0].read_bytes() == original


def test_combined_without_original_snapshot_stays_historical(tmp_path, monkeypatch):
    """A valid pre-A B receipt is retained without borrowing today's owner defaults."""
    bundle = _bundle()
    current, _ = owner._run_contract(bundle, None)
    historical = legacy_candidate_contract(current)
    address = CacheAddress(owner._distance_source_fingerprint(historical), owner.PACKAGE_ID,
                           "combined", "raw", historical["package_identity"])
    payload = serialize_raw_output_bytes(cache_key=address.identity, contract=historical,
                                         raw_output=owner.evaluate_group_distance_package(bundle, analysis_context=_package_context()))
    store = CacheStore(tmp_path)
    entry = store.put(address, contract=historical, payload=payload,
                      payload_format="evidence-package-cache/v1",
                      validator=owner._distance_raw_validator(owner.build_group_distance_evidence_package(), historical))
    assert "parameter_snapshot" not in historical
    monkeypatch.setattr(ports, "evaluate_euclidean_port_from_retained_facts", _forbidden)
    monkeypatch.setattr(ports, "evaluate_path_port", _forbidden)
    with pytest.raises(ValueError):
        ports.run_group_distance_ports_from_retained_facts(bundle, store=store, parameters=_parameters(bundle), legacy_entry=entry, analysis_context=_package_context())
    assert store.list() == (entry,)
    assert entry.payload_paths[0].read_bytes() == payload


def test_combined_projection_rejects_changed_payload_before_publication(tmp_path):
    """Integrity failure in the original bytes cannot become a semantic receipt."""
    bundle = _bundle()
    run_group_distance_package_from_retained_facts(bundle, cache_directory=tmp_path, temporary_cache_root=tmp_path, analysis_context=_package_context())
    store = CacheStore(tmp_path)
    entry = next(iter(store.list()))
    entry.payload_paths[0].write_bytes(entry.payload_paths[0].read_bytes() + b" ")
    with pytest.raises(ValueError):
        ports.project_verified_distance_ports(entry, bundle=bundle, parameters=_parameters(bundle), store=store, analysis_context=_package_context())
    assert not any(item.address.output_port != "combined" for item in store.list())


def test_direct_combined_projector_preserves_original_calculated_sources(tmp_path):
    """Current source labels remain separate from calculated historical snapshot audit."""
    bundle = _bundle()
    sources = {name: "historical-owner-selection" for name in _parameters(bundle).effective_parameters}
    run_group_distance_package_from_retained_facts(bundle, cache_directory=tmp_path, temporary_cache_root=tmp_path, parameter_sources=sources, analysis_context=_package_context())
    store = CacheStore(tmp_path)
    entry = next(iter(store.list()))
    selected = ports.project_verified_distance_ports(entry, bundle=bundle, parameters=_parameters(bundle), store=store, analysis_context=_package_context())
    assert set(selected) == {"euclidean_distance", "path_distance"}
    for publication in selected.values():
        assert set(publication.parameter_snapshot.parameter_sources.values()) == {"historical-owner-selection"}


def test_corrupt_semantic_entry_is_preserved_and_only_its_port_recomputed(tmp_path, monkeypatch):
    """Storage corruption is quarantined before one selected publication is replaced."""
    bundle = _bundle()
    store = CacheStore(tmp_path)
    first = ports.run_group_distance_ports_from_retained_facts(bundle, store=store, parameters=_parameters(bundle), analysis_context=_package_context())
    reference = first["euclidean_distance"].publication.ref
    entry = store.get(reference.address, validator=ports.validate_port_payload)
    corrupted = entry.payload_paths[0].read_bytes() + b" "
    entry.payload_paths[0].write_bytes(corrupted)
    monkeypatch.setattr(ports, "evaluate_path_port", _forbidden)
    second = ports.run_group_distance_ports_from_retained_facts(bundle, store=store, parameters=_parameters(bundle), analysis_context=_package_context())
    assert second["euclidean_distance"].cache_hit is False
    assert second["path_distance"].cache_hit is True
    assert second["euclidean_distance"].publication.ref == reference
    assert [path.read_bytes() for path in (tmp_path / "quarantine").rglob("payload.json")] == [corrupted]


@pytest.mark.parametrize("warm_semantic", [False, True])
def test_invalid_automatic_combined_does_not_block_independent_ports(tmp_path, monkeypatch, warm_semantic):
    """A damaged optional combined candidate neither blocks hits nor cold calculation."""
    bundle = _bundle()
    run_group_distance_package_from_retained_facts(bundle, cache_directory=tmp_path, temporary_cache_root=tmp_path, analysis_context=_package_context())
    store = CacheStore(tmp_path)
    combined = next(iter(store.list()))
    if warm_semantic:
        ports.run_group_distance_ports_from_retained_facts(bundle, store=store, parameters=_parameters(bundle), analysis_context=_package_context())
        monkeypatch.setattr(ports, "evaluate_euclidean_port_from_retained_facts", _forbidden)
        monkeypatch.setattr(ports, "evaluate_path_port", _forbidden)
    corrupted = combined.payload_paths[0].read_bytes() + b" "
    combined.payload_paths[0].write_bytes(corrupted)
    results = ports.run_group_distance_ports_from_retained_facts(bundle, store=store, parameters=_parameters(bundle), analysis_context=_package_context())
    assert all(result.cache_hit is warm_semantic for result in results.values())
    assert combined.payload_paths[0].read_bytes() == corrupted


def _repair(bundle, policy):
    """Retain an explicitly declared repair policy with unavailable route readings."""
    saved = ports.kernel.serialize_group_distance_result(ports.kernel.calculate_group_pair_distances(bundle))
    saved.update(schema_version="route-repair/2", method="contract-repair/1", policy=policy)
    for row in saved["observations"]:
        row["directional_repair"] = {"quality": "unresolved_unknown", "method": "contract-repair/1"}
    return saved


@pytest.mark.parametrize("repair_policy", [None, {"min_left_m": .225, "min_right_m": .225, "min_total_m": 2.0}])
def test_path_rejects_repair_policy_disagreement_before_publication(tmp_path, monkeypatch, repair_policy):
    """Historical repair policy must agree with independent current path owner intent."""
    bundle = _bundle()
    repair = _repair(bundle, repair_policy)
    store = CacheStore(tmp_path)
    monkeypatch.setattr(ports, "evaluate_euclidean_port_from_retained_facts", _forbidden)
    monkeypatch.setattr(ports, "evaluate_path_port", _forbidden)
    with pytest.raises(ValueError, match="repair.*policy"):
        ports.run_group_distance_ports_from_retained_facts(bundle, store=store, parameters=_parameters(bundle), repaired_result=repair, analysis_context=_package_context())
    assert not store.list()
    assert ports.euclidean_port_contract(bundle, parameters=_parameters(bundle)).output_port == "euclidean_distance"


@pytest.mark.parametrize("constrained", [False, True])
def test_path_accepts_matching_or_unconstrained_repair_policy(constrained):
    """The gate admits declared matching thresholds and the explicit None policy."""
    bundle = _bundle() if constrained else _missing_bundle()
    publication = ports.evaluate_path_port(bundle, parameters=_parameters(bundle),
                                            repaired_result=_repair(bundle, bundle.clearance_policy), analysis_context=_package_context())
    assert publication.ref.output_port == "path_distance"


def test_partial_saved_repair_is_rejected_before_any_semantic_publication(tmp_path, monkeypatch):
    """C declares the complete bundle pair scope while the combined API retains subsets."""
    bundle = _bundle()
    repair = _repair(bundle, bundle.clearance_policy)
    repair["observations"] = repair["observations"][:1]
    repair["manifest"].update(expected_pair_count=1,
                              expected_pair_ids=[row["pair_id"] for row in repair["observations"]])
    original, _ = owner._run_contract(bundle, repair)
    assert len(original["target_ids"]) == 1
    store = CacheStore(tmp_path)
    monkeypatch.setattr(ports, "evaluate_euclidean_port_from_retained_facts", _forbidden)
    monkeypatch.setattr(ports, "evaluate_path_port", _forbidden)
    with pytest.raises(ValueError, match="complete.*pair scope"):
        ports.run_group_distance_ports_from_retained_facts(bundle, store=store, parameters=_parameters(bundle), repaired_result=repair, analysis_context=_package_context())
    assert not store.list()


def test_delete_path_version_preserves_euclidean_and_other_path(tmp_path, monkeypatch):
    """Exact deletion preserves neighboring complete addresses and original selected bytes."""
    from features.output_port_cache import load_raw_port

    store = CacheStore(tmp_path)
    first_bundle, second_bundle = _bundle(), _bundle(2.0)
    first = ports.run_group_distance_ports_from_retained_facts(first_bundle, store=store, parameters=_parameters(first_bundle), analysis_context=_package_context())
    second = ports.run_group_distance_ports_from_retained_facts(second_bundle, store=store, parameters=_parameters(second_bundle), analysis_context=_package_context())
    removed = first["path_distance"].publication.ref
    expected = {item.publication.ref.address for item in (*first.values(), *second.values())}
    before = {entry.address: (entry.receipt_path.read_bytes(), entry.payload_paths[0].read_bytes())
              for entry in store.list()}
    listed = store.list(source_fingerprint=removed.source_fingerprint, package_id=removed.package_id)
    assert {item.address for item in listed if item.status == "complete"} == expected
    assert len(expected) == 3

    monkeypatch.setattr(ports, "evaluate_euclidean_port_from_retained_facts", _forbidden)
    monkeypatch.setattr(ports, "evaluate_path_port", _forbidden)
    assert store.delete_exact(removed.address) is True
    remaining = {entry.address: entry for entry in store.list()}
    assert set(remaining) == expected - {removed.address}
    assert all(entry.status == "complete" for entry in remaining.values())
    assert load_raw_port(store, first["path_distance"].publication.contract,
                         requested_parameters=_parameters(first_bundle)) is None
    restored = ports.run_group_distance_ports_from_retained_facts(second_bundle, store=store, parameters=_parameters(second_bundle), analysis_context=_package_context())
    assert all(item.cache_hit for item in restored.values())
    assert {name: item.publication.ref for name, item in restored.items()} == {
        name: item.publication.ref for name, item in second.items()}
    assert {address: (entry.receipt_path.read_bytes(), entry.payload_paths[0].read_bytes())
            for address, entry in remaining.items()} == {
        address: content for address, content in before.items() if address != removed.address}


def test_move_port_cache_reuses_without_producers(tmp_path, monkeypatch):
    """The existing migration API preserves exact refs and bytes before any calculation."""
    from features.output_port_cache import validate_port_payload

    source = CacheStore(tmp_path / "old")
    bundle = _bundle()
    original = ports.run_group_distance_ports_from_retained_facts(bundle, store=source, parameters=_parameters(bundle), analysis_context=_package_context())
    before = {entry.address: (entry.receipt_path.read_bytes(), entry.payload_paths[0].read_bytes())
              for entry in source.list()}
    monkeypatch.setattr(ports, "evaluate_euclidean_port_from_retained_facts", _forbidden)
    monkeypatch.setattr(ports, "evaluate_path_port", _forbidden)
    report = source.migrate_to(tmp_path / "new", validators={"group-walk-distance:raw": validate_port_payload})
    assert report.failed == () and set(report.copied) == set(before)
    assert report.old_directory_retained is True
    destination = CacheStore(tmp_path / "new")
    moved = ports.run_group_distance_ports_from_retained_facts(bundle, store=destination, parameters=_parameters(bundle), analysis_context=_package_context())
    assert all(item.cache_hit and item.cache_reuse == "migrated_reuse" for item in moved.values())
    assert {name: item.publication.ref for name, item in moved.items()} == {
        name: item.publication.ref for name, item in original.items()}
    for store in (source, destination):
        assert {entry.address: (entry.receipt_path.read_bytes(), entry.payload_paths[0].read_bytes())
                for entry in store.list()} == before


def _run_processor(store, processor, bundle):
    """Use the normal Euclidean entry to test both receipt validation paths."""
    return ports.run_euclidean_processed_port_from_retained_facts(
        bundle, store=store, parameters=_parameters(bundle), processor=processor,
        analysis_context=_package_context())


def test_mean_distance_accepts_exact_group_endpoints(tmp_path):
    """A pair-addressed raw publication can support an original-group field."""
    bundle, store = _bundle(), CacheStore(tmp_path)
    processor = build_group_mean_distance_processor()
    saved = _run_processor(store, processor, bundle).publication
    assert {row.target["id"] for row in saved.processed_output.outputs} == {"a", "b", "c"}
    assert all(row.observation is None and row.provenance["observed_count"] == 0
               for row in saved.processed_output.outputs)
    assert load_processed_port(store, saved.ref, processor=replace(processor, function=_forbidden),
        current_raw_contract=ports.euclidean_port_contract(bundle, parameters=_parameters(bundle)),
        requested_raw_parameters=_parameters(bundle)) == saved


def test_path_mean_processing_has_an_independent_warm_cache_entry(tmp_path):
    """The path processor must reuse only its path raw publication and exact recipe."""
    from features import group_distance_processing as processing

    factory = getattr(processing, "build_group_mean_path_distance_processor", None)
    runner = getattr(ports, "run_path_processed_port_from_retained_facts", None)
    assert callable(factory) and callable(runner), "Distance needs a path-only processed entry point"
    bundle, store = _bundle(), CacheStore(tmp_path)
    processor = factory()
    options = dict(bundle=bundle, store=store, parameters=_parameters(bundle),
                   analysis_context=_package_context())
    first = runner(**options, processor=processor)
    assert first.publication.raw_ref.output_port == "path_distance"
    assert {row.target["id"] for row in first.publication.processed_output.outputs} == {"a", "b", "c"}
    assert all(row.status is FieldResultStatus.PARTIAL and row.observation is None
               and row.provenance["denominator"] == 2 for row in first.publication.processed_output.outputs)
    second = runner(**options, processor=replace(processor, function=_forbidden))
    assert second.cache_hit and second.publication == first.publication
    assert {entry.address.layer for entry in store.list()} == {"raw", "processed"}


def test_path_mean_cache_rejects_pair_targets_after_valid_receipt_rewrite(tmp_path):
    """A self-consistent processed receipt cannot turn a group target into a pair."""
    from features import group_distance_processing as processing
    from .test_output_port_cache import _rewrite

    factory = getattr(processing, "build_group_mean_path_distance_processor")
    runner = getattr(ports, "run_path_processed_port_from_retained_facts")
    bundle, store = _bundle(), CacheStore(tmp_path)
    processor = factory()
    parameters = _parameters(bundle)
    saved = runner(bundle, store=store, parameters=parameters, processor=processor,
                   analysis_context=_package_context()).publication
    output = saved.processed_output
    first, *rest = output.outputs
    changed_row = replace(first, target={**first.target, "kind": "furniture_group_pair"})
    changed = replace(saved, processed_output=replace(output, outputs=(changed_row, *rest)))
    entry = next(item for item in store.list() if item.address.layer == "processed")
    _rewrite(entry, json.loads(serialize_processed_port_publication(changed)))
    contract = ports.distance_port_contracts(bundle, parameters=parameters)["path_distance"]
    with pytest.raises(ValueError, match="Invalid mean path distance group target or channel"):
        load_processed_port(store, changed.ref, processor=replace(processor, function=_forbidden),
            current_raw_contract=contract, requested_raw_parameters=parameters)


def test_path_mean_runner_requires_the_selected_free_space_raw_reference(tmp_path):
    """Saved Free Space samples cannot enter the path mean without their exact upstream port."""
    from features import group_distance_processing as processing

    factory = getattr(processing, "build_group_mean_path_distance_processor")
    runner = getattr(ports, "run_path_processed_port_from_retained_facts")
    bundle = replace(_bundle(), free_space_samples={"result_ref": "saved-free-space-result"})
    with pytest.raises(ValueError, match="saved samples require an exact raw free_space_ref"):
        runner(bundle, store=CacheStore(tmp_path), parameters=_parameters(bundle),
               processor=factory(), analysis_context=_package_context())


def test_path_mean_current_entry_revalidates_before_path_publication(tmp_path):
    """The path field uses the current complete Body and owner-authenticated route inputs."""
    from ..features.cache_store import CacheStore as CurrentStore
    from ..features.current_scope_entry import current_distance_bundle
    from ..features.field_core import FieldResultStatus as CurrentStatus
    from ..features.group_distance_evidence_package import build_group_distance_parameter_snapshot
    from ..features.group_distance_processing import build_group_mean_path_distance_processor
    from ..features.group_distance_output_ports import run_path_processed_port
    from .test_group_current_scope_gate import FixtureOwner

    class CurrentPathOwner(FixtureOwner):
        """Provide the route input preparation hook expected by the current owner gate."""

        def prepare_distance_inputs(self, scope):
            """Reuse the current Body projections while leaving route evidence unavailable."""
            return current_distance_bundle(scope)

    current = CurrentPathOwner()
    scope = current.revalidate_current_scope()
    bundle = current_distance_bundle(scope, path=True, current_owner=current)
    result = run_path_processed_port(current_owner=current,
        parameters=build_group_distance_parameter_snapshot(bundle), store=CurrentStore(tmp_path),
        processor=build_group_mean_path_distance_processor(),
        analysis_context=current.scene.context)
    assert result.status == "fresh"
    assert result.cache_status["model_currentness"] == "current"
    assert result.publication.raw_ref.output_port == "path_distance"
    assert {row.target["id"] for row in result.publication.processed_output.outputs} == {
        group.group_id for group in bundle.groups}
    assert len(bundle.groups) == 1
    row, = result.publication.processed_output.outputs
    assert row.status is CurrentStatus.NOT_AVAILABLE and row.observation is None
    assert row.provenance["denominator"] == row.provenance["observed_count"] == 0
    assert row.explanation == "No other group to compare."


@pytest.mark.parametrize("fault", ["foreign", "missing", "wrong-pairs", "wrong-channel", "pair-targets",
                                   "other-id", "other-version", "proximity"])
def test_mean_distance_rejects_invalid_group_publications(tmp_path, fault):
    """Only this recipe may switch scope, and only with complete incident lineage."""
    bundle, store = _bundle(), CacheStore(tmp_path)

    mean = build_group_mean_distance_processor()

    def faulty(raw, parameters):
        """Keep raw references valid so that only the target rule can reject the rows."""
        rows = list(mean.function(raw, mean.parameters))
        if fault == "foreign":
            rows[0] = replace(rows[0], target={"kind": "furniture_group", "id": "x", "identity": "x"})
        elif fault == "missing":
            rows.pop()
        elif fault == "wrong-pairs":
            rows[0] = replace(rows[0], derived_from=rows[1].derived_from)
        elif fault == "wrong-channel":
            rows[0] = replace(rows[0], channel="euclidean_relative_proximity")
        elif fault == "pair-targets":
            rows = [replace(row, target=item.target) for row, item in zip(rows, raw.outputs)]
        return rows

    processor = replace(mean, function=faulty)
    if fault == "other-id":
        processor = replace(processor, function_id="other")
    elif fault == "other-version":
        processor = replace(processor, version="other")
    elif fault == "proximity":
        contract = ports.euclidean_port_contract(bundle, parameters=_parameters(bundle))
        processor = replace(owner.build_euclidean_median_proximity_processor(
            expected_target_ids=contract.target_ids), function=faulty)
    with pytest.raises(ValueError):
        _run_processor(store, processor, bundle)
    assert [entry.address.layer for entry in store.list()] == ["raw"]


@pytest.mark.parametrize("override", [{"function_id": "other"}, {"version": "other"}], ids=["id", "version"])
@pytest.mark.parametrize("operation", ["write", "read"])
def test_mean_distance_rejects_unregistered_recipe_on_id_collision(tmp_path, override, operation):
    """A registered group sharing a pair's ID cannot bypass recipe selection."""
    from .test_output_port_cache import _rewrite

    bundle, store = _bundle(), CacheStore(tmp_path)
    collision = ports.kernel._pair_id(("a", "b"), bundle.source_identity)
    # The third group is 4 m and 5 m from a and b, respectively.
    groups = []
    for group, x, y in (("a", 0, 0), ("b", 3, 0), (collision, 0, 4)):
        ring = ((x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1))
        groups.append(ports.kernel.GroupProjection(group, ({"exterior": ring},), (group,)))
    bundle = replace(bundle, groups=tuple(groups))
    mean = build_group_mean_distance_processor()

    def select_collision(raw, parameters):
        """Isolate the one address that passes an identity-only check."""
        row = next(item for item in mean.function(raw, parameters) if item.target["identity"] == collision)
        assert row.observation == 4.5 and row.target["kind"] == "furniture_group"
        if operation == "read":
            # Seed a pair-addressed receipt, then change only the target kind on disk.
            pair = next(item for item in raw.outputs if item.target["identity"] == collision)
            row = replace(row, target=pair.target)
        return (row,)

    processor = replace(mean, function=select_collision, **override)
    if operation == "write":
        with pytest.raises(ValueError, match="target"):
            _run_processor(store, processor, bundle)
        assert [entry.address.layer for entry in store.list()] == ["raw"]
        return

    saved = _run_processor(store, processor, bundle).publication
    row, = saved.processed_output.outputs
    group = replace(row, target={**row.target, "kind": "furniture_group"})
    changed = replace(saved, processed_output=replace(saved.processed_output, outputs=(group,)))
    entry = next(item for item in store.list() if item.address.layer == "processed")
    _rewrite(entry, json.loads(serialize_processed_port_publication(changed)))
    with pytest.raises(ValueError, match="target"):
        load_processed_port(store, changed.ref, processor=replace(processor, function=_forbidden),
            current_raw_contract=ports.euclidean_port_contract(bundle, parameters=_parameters(bundle)),
            requested_raw_parameters=_parameters(bundle))


def test_mean_distance_singleton_and_empty_scope(tmp_path):
    """Only an actual group may cite the empty-pair record as evidence of no peers."""
    store, processor = CacheStore(tmp_path), build_group_mean_distance_processor()
    bundle = replace(_bundle(), groups=_bundle().groups[:1])
    run = _run_processor(store, processor, bundle)
    row, = run.publication.processed_output.outputs
    assert row.target["identity"] == bundle.groups[0].group_id
    assert row.status is FieldResultStatus.NOT_AVAILABLE and row.observation is None
    assert row.provenance["denominator"] == row.provenance["observed_count"] == 0
    assert len(row.derived_from) == 1 and row.derived_from[0].target_identity.startswith("empty-scope:")
    assert _run_processor(store, replace(processor, function=_forbidden), bundle).cache_hit
    empty = _run_processor(store, processor, replace(bundle, groups=()))
    output = empty.publication.processed_output
    assert empty.status == "unavailable" and not output.outputs and "empty" in output.explanation.lower()
    assert [e.address for e in store.list() if e.address.layer == "processed"] == [run.publication.ref.address]


@pytest.mark.parametrize("fault", ["foreign", "missing", "wrong-pairs", "wrong-kind", "extra-channel", "coverage", "singleton"])
def test_mean_distance_rejects_invalid_readback_with_valid_digests(tmp_path, fault):
    """A self-consistent stored receipt cannot redefine the roster or incident sources."""
    from .test_output_port_cache import _rewrite

    store, processor = CacheStore(tmp_path), build_group_mean_distance_processor()
    bundle = _bundle()
    # One original group deliberately shares its ID with a real pair target.
    collision = ports.kernel._pair_id(("a", "b"), bundle.source_identity)
    bundle = replace(bundle, groups=(replace(bundle.groups[0], group_id=collision), *bundle.groups[1:]))
    if fault == "singleton":
        bundle = replace(bundle, groups=bundle.groups[:1])
    saved = _run_processor(store, processor, bundle).publication
    output = saved.processed_output
    rows = list(output.outputs)
    index = next(i for i, row in enumerate(rows) if row.target["id"] == collision)
    row = rows[index]
    if fault == "foreign":
        rows[index] = replace(row, target={"kind": "furniture_group", "id": "x", "identity": "x"})
    elif fault == "missing":
        rows.pop()
    elif fault == "wrong-pairs":
        rows[index] = replace(row, derived_from=rows[0].derived_from)
    elif fault == "wrong-kind":
        rows[index] = replace(row, target={**row.target, "kind": "furniture_group_pair"})
    elif fault == "extra-channel":
        rows.append(replace(row, channel="extra"))
    elif fault == "coverage":
        rows[index] = replace(row, provenance={**row.provenance, "denominator": 1})
    elif fault == "singleton":
        rows[index] = replace(row, status=FieldResultStatus.PARTIAL)
    changed = replace(saved, processed_output=replace(output, outputs=tuple(rows)))
    entry = next(item for item in store.list() if item.address.layer == "processed")
    _rewrite(entry, json.loads(serialize_processed_port_publication(changed)))
    with pytest.raises(ValueError, match="Mean distance|mean distance"):
        load_processed_port(store, changed.ref, processor=replace(processor, function=_forbidden),
            current_raw_contract=ports.euclidean_port_contract(bundle, parameters=_parameters(bundle)),
            requested_raw_parameters=_parameters(bundle))


def test_mean_distance_requires_registration_from_the_port_contract(tmp_path):
    """Matching registration declarations inside the selected view alone are insufficient."""
    bundle, store = _bundle(), CacheStore(tmp_path)
    params = _parameters(bundle)
    raw = ports.evaluate_euclidean_port_from_retained_facts(
        bundle, parameters=params, analysis_context=_package_context())
    contract = replace(raw.contract, input_fingerprints={**raw.contract.input_fingerprints, "registration": "x"})
    raw = replace(raw, contract=contract)
    ports.save_raw_port(store, raw)
    package = owner.build_group_distance_evidence_package(output_processor=build_group_mean_distance_processor())
    with pytest.raises(ValueError, match="registration"):
        ports.run_port_processor(raw, package, store=store, current_raw_contract=contract,
            requested_raw_parameters=params, analysis_context=_package_context())
    assert [item.address.layer for item in store.list()] == ["raw"]


def test_mean_distance_current_owner_reuses_raw_and_processed_without_routes(tmp_path, monkeypatch):
    """Cold distance, recipe switch and warm read all use the current owner gate."""
    from ..features import group_distance_output_ports as current_ports
    from ..features.cache_store import CacheStore as CurrentStore
    from ..features.current_scope_entry import current_distance_bundle
    from ..features.group_distance_processing import build_group_mean_distance_processor as current_mean_processor
    from .test_group_axis_current_owner import _owner

    current = _owner(third=True)
    bundle = current_distance_bundle(current.revalidate_current_scope())
    store = CurrentStore(tmp_path)
    parameters = current_ports.owner.build_group_distance_parameter_snapshot(bundle)
    options = dict(current_owner=current, parameters=parameters, store=store)
    processor = current_mean_processor()
    monkeypatch.setattr(current_ports, "evaluate_path_port", _forbidden)
    monkeypatch.setattr(current_ports, "_verify_free_space", _forbidden)
    monkeypatch.setattr(current_ports.kernel, "calculate_group_pair_distances", _forbidden)
    cold = current_ports.run_euclidean_processed_port(**options, processor=processor)
    assert cold.status == "fresh" and not cold.cache_hit
    assert cold.cache_status["model_currentness"] == "current"
    rows = cold.publication.processed_output.outputs
    assert {row.target["id"] for row in rows} == {group.group_id for group in bundle.groups}
    assert all(row.observation > 0 and len(row.derived_from) == 2 for row in rows)

    monkeypatch.setattr(current_ports.kernel, "_group_geometry", _forbidden)
    monkeypatch.setattr(current_ports.kernel, "calculate_euclidean_pairs", _forbidden)
    contract = current_ports.euclidean_port_contract(bundle, parameters=parameters)
    proximity = current_ports.owner.build_euclidean_symmetric_reciprocal_proximity_processor(
        expected_target_ids=contract.target_ids)
    other = current_ports.run_euclidean_processed_port(**options, processor=proximity)
    assert not other.cache_hit and other.status == "fresh"
    assert other.publication.raw_ref == cold.publication.raw_ref
    assert {row.target["id"] for row in other.publication.processed_output.outputs} == set(contract.target_ids)
    warm = current_ports.run_euclidean_processed_port(**options, processor=replace(processor, function=_forbidden))
    assert warm.cache_hit and warm.publication == cold.publication
    assert current.events == ["revalidate"] * 4
    assert len(store.list()) == 3

    # A broken receipt only invalidates the mean; its raw and proximity siblings survive.
    entry = next(item for item in store.list() if item.address == cold.publication.ref.address)
    damaged = entry.payload_paths[0].read_bytes() + b" "
    entry.payload_paths[0].write_bytes(damaged)
    repaired = current_ports.run_euclidean_processed_port(**options, processor=processor)
    assert not repaired.cache_hit and repaired.publication == cold.publication
    assert [path.read_bytes() for path in (tmp_path / "quarantine").rglob("payload.json")] == [damaged]
    assert {item.address for item in store.list()} == {
        cold.publication.raw_ref.address, other.publication.ref.address, cold.publication.ref.address}


def test_mean_distance_cannot_modulate_axis_proximity(tmp_path, monkeypatch):
    """A valid mean-distance publication cannot substitute for the old pair scale."""
    from ..features import group_distance_output_ports as current_ports
    from ..features.group_axis_output_ports import run_group_axis_output_ports
    from ..features.group_distance_processing import build_group_mean_distance_processor as current_mean_processor
    from .test_group_axis_current_owner import _modulation_options, _owner

    options = _modulation_options(_owner(third=True), tmp_path)
    processor = current_mean_processor()
    # Only distance cache reuse skips the producer. The axis owner independently
    # checks current Body geometry before binding a processed channel.
    with monkeypatch.context() as guard:
        guard.setattr(current_ports.kernel, "calculate_euclidean_pairs", _forbidden)
        mean = current_ports.run_euclidean_processed_port(current_owner=options["current_owner"],
            parameters=options["requested_distance_parameters"], store=options["store"], processor=processor)
    assert mean.publication.raw_ref == options["distance_raw"].ref
    with pytest.raises(ValueError, match="symmetric reciprocal Euclidean proximity"):
        run_group_axis_output_ports(**{**options, "distance_processor": processor,
                                       "distance_processed": mean.publication})
