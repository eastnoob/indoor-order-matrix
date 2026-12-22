"""Exercise current distance reuse without weakening numerical or storage admission."""

from collections import Counter
from contextlib import contextmanager
from dataclasses import replace

import pytest

from ..features import group_axis_output_ports as axis_ports
from ..features import group_distance_output_ports as distance_ports
from ..features import field_core
from ..features import output_port_cache as ports
from ..features.cache_store import CacheStore
from ..features.current_scope_entry import current_distance_bundle
from ..features.group_distance_processing import build_group_mean_distance_processor
from .test_group_axis_current_owner import _modulation_options, _owner


def _forbidden(*args, **kwargs):
    """Fail if saved current evidence is rebuilt instead of independently checked."""
    pytest.fail("rebuilt the complete Euclidean pair publication")


@pytest.fixture(autouse=True)
def _isolate_recent_computation(monkeypatch):
    """Make every test establish its own independent in-process calculation proof."""
    monkeypatch.setattr(distance_ports, "_recent_euclidean_computation", None, raising=False)


@pytest.mark.parametrize("recipe", ("mean", "proximity"))
def test_current_processed_distance_rechecks_version_without_redecoding(tmp_path, monkeypatch, recipe):
    """Keep the handoff version check without nesting raw and processed identity locks."""
    owner = _owner(third=True)
    bundle = current_distance_bundle(owner.revalidate_current_scope())
    parameters = distance_ports.owner.build_group_distance_parameter_snapshot(bundle)
    contract = distance_ports.euclidean_port_contract(bundle, parameters=parameters)
    processor = (build_group_mean_distance_processor() if recipe == "mean" else
                 distance_ports.owner.build_euclidean_symmetric_reciprocal_proximity_processor(
                     expected_target_ids=contract.target_ids))
    store = CacheStore(tmp_path)
    options = dict(current_owner=owner, store=store, parameters=parameters, processor=processor)
    cold = distance_ports.run_euclidean_processed_port(**options)
    reads, decodes = Counter(), Counter()
    original_get, original_decode = store.get, ports._decode_raw_port
    original_lock, held = store.identity_lock, []

    @contextmanager
    def lock(address, **kwargs):
        """Reject a raw-to-processed lock edge, including internal put/quarantine locks."""
        if address.layer == "processed":
            assert not any(selected.layer == "raw" for selected in held)
        with original_lock(address, **kwargs):
            held.append(address)
            try:
                yield
            finally:
                held.pop()

    def read(address, **kwargs):
        """Count real storage admission, including the independent processed lookup."""
        reads[address] += 1
        return original_get(address, **kwargs)

    def decode(payload):
        """Count typed reconstruction without replacing payload validation."""
        publication = original_decode(payload)
        decodes[publication.ref.address] += 1
        return publication

    monkeypatch.setattr(store, "get", read)
    monkeypatch.setattr(store, "identity_lock", lock)
    monkeypatch.setattr(ports, "_decode_raw_port", decode)
    monkeypatch.setattr(distance_ports, "evaluate_euclidean_port_from_retained_facts", _forbidden)
    monkeypatch.setattr(distance_ports.kernel, "calculate_euclidean_pairs", _forbidden)
    warm = distance_ports.run_euclidean_processed_port(**options)
    assert warm.cache_hit and warm.publication == cold.publication
    assert reads[warm.publication.raw_ref.address] == 2
    assert decodes[warm.publication.raw_ref.address] == 1
    assert reads[warm.publication.ref.address] == 1
    assert owner.events == ["revalidate"] * 3


@pytest.mark.parametrize("recipe", ("mean", "proximity"))
@pytest.mark.parametrize("reject", (False, True))
def test_warm_distance_processing_rechecks_selected_source_context(tmp_path, monkeypatch, recipe, reject):
    """The original raw-source plane gate must precede every processed-cache warm hit."""
    options = _modulation_options(_owner(third=True), tmp_path)
    processor = (build_group_mean_distance_processor() if recipe == "mean"
                 else options["distance_processor"])
    arguments = dict(current_owner=options["current_owner"], store=options["store"],
                     parameters=options["requested_distance_parameters"], processor=processor)
    cold = distance_ports.run_euclidean_processed_port(**arguments)
    events = []
    original_resolve = ports.resolve_package_analysis_context
    original_get = options["store"].get

    def resolve(sources, **kwargs):
        """Exercise the real source resolver, including a selected-environment rejection."""
        assert tuple(sources) == options["distance_raw"].raw_view.source_envelopes
        events.append("source-context")
        if reject:
            raise ValueError("selected raw analysis context rejected")
        return original_resolve(sources, **kwargs)

    def get(address, **kwargs):
        """Forbid reading a processed result before validating its selected raw context."""
        if address.layer == "processed":
            assert events == ["source-context"]
            events.append("processed-read")
        return original_get(address, **kwargs)

    monkeypatch.setattr(ports, "resolve_package_analysis_context", resolve)
    monkeypatch.setattr(options["store"], "get", get)
    if reject:
        with pytest.raises(ValueError, match="selected raw analysis context rejected"):
            distance_ports.run_euclidean_processed_port(**arguments)
        assert events == ["source-context"]
    else:
        warm = distance_ports.run_euclidean_processed_port(**arguments)
        assert warm.cache_hit and warm.publication == cold.publication
        assert events == ["source-context", "processed-read"]


def test_current_modulation_checks_saved_values_without_rebuilding_pairs(tmp_path, monkeypatch):
    """A trusted recent computation skips all repeated union and distance arithmetic."""
    options = _modulation_options(_owner(third=True), tmp_path)
    cold = axis_ports.run_group_axis_output_ports(**options)
    monkeypatch.setattr(distance_ports, "evaluate_euclidean_port_from_retained_facts", _forbidden)
    monkeypatch.setattr(distance_ports.kernel, "calculate_euclidean_pairs", _forbidden)
    monkeypatch.setattr(distance_ports, "_selected_publication", _forbidden)
    monkeypatch.setattr(distance_ports.kernel, "_group_geometry", _forbidden)
    monkeypatch.setattr(distance_ports.kernel, "_euclidean_reading", _forbidden)
    warm = axis_ports.run_group_axis_output_ports(**options)
    for port in cold:
        assert warm[port].cache_hit
        assert ports.serialize_raw_port_publication(warm[port].publication) == (
            ports.serialize_raw_port_publication(cold[port].publication))


@pytest.mark.parametrize("recent", (False, True))
@pytest.mark.parametrize("damage", ("value", "centroid", "output_metadata"))
def test_resealed_stored_euclidean_forgery_is_not_current_evidence(tmp_path, monkeypatch, damage, recent):
    """Even self-consistent stored receipts need values derived from current Body."""
    options = _modulation_options(_owner(third=True), tmp_path / "original")
    scope = options["current_owner"].revalidate_current_scope()
    bundle = current_distance_bundle(scope)
    raw = options["distance_raw"]
    rows = []
    for source in raw.raw_view.source_envelopes:
        if source.target["kind"] == "layout_scene":
            continue
        selected = source.value["channels"][0].observation
        reading = dict(selected["center_to_center_euclidean"])
        audits = {key: dict(value) for key, value in selected["geometry_audit"].items()}
        if not rows:
            if damage == "value":
                reading["value"] += 1.0
            elif damage == "centroid":
                first, second = selected["group_ids"]
                audits[first]["centroid"] = (999.0, 999.0)
                reading["value"] = distance_ports.kernel.math.dist(
                    audits[first]["centroid"], audits[second]["centroid"])
        rows.append(dict(group_ids=selected["group_ids"], center_to_center_euclidean=reading,
                         geometry_audit=audits))
    forged = distance_ports._selected_publication(bundle, options["requested_distance_parameters"],
                                                  raw.contract, rows)
    if damage == "output_metadata":
        first, *rest = forged.raw_view.outputs
        forged = replace(forged, raw_view=replace(forged.raw_view, outputs=(
            replace(first, explanation="uncomputed replacement metadata"), *rest)))
    store = CacheStore(tmp_path / "forged")
    ports.save_raw_port(store, forged)
    processed = ports.run_port_processor(forged, distance_ports.owner.build_group_distance_evidence_package(
        output_processor=options["distance_processor"]), store=store,
        current_raw_contract=forged.contract, requested_raw_parameters=options["requested_distance_parameters"],
        analysis_context=scope.metric_scene.context)
    if not recent:
        monkeypatch.setattr(distance_ports, "_recent_euclidean_computation", None, raising=False)
    # A failed comparison must never enroll the rejected publication as proof.
    for _ in range(2):
        with pytest.raises(ValueError, match="current Euclidean facts"):
            axis_ports.run_group_axis_output_ports(**{**options, "store": store,
                "distance_raw": forged, "distance_processed": processed.publication})
    assert not store.list(package_id=axis_ports.potential.PACKAGE_ID)


@pytest.mark.parametrize("change", ("body", "members", "source"))
def test_current_scope_drift_rejects_before_loading_saved_distance(tmp_path, monkeypatch, change):
    """A familiar group name never substitutes for independently current inputs."""
    options = _modulation_options(_owner(third=True), tmp_path)
    axis_ports.run_group_axis_output_ports(**options)
    owner = options["current_owner"]
    if change == "body":
        owner.scene = replace(owner.scene, geometries=tuple(
            replace(mesh, vertices=tuple((x + 1., y, z) for x, y, z in mesh.vertices))
            if mesh.id == "mesh_left" else mesh for mesh in owner.scene.geometries))
    elif change == "members":
        owner.scene = replace(owner.scene, authored_groups=tuple(
            replace(group, member_refs=("right_table",)) if group.id == "group_left" else group
            for group in owner.scene.authored_groups))
    else:
        owner.scope_arguments["current_source_revision"] = "new-source"
    monkeypatch.setattr(options["store"], "get", _forbidden)
    with pytest.raises(ValueError):
        axis_ports.run_group_axis_output_ports(**options)


@pytest.mark.parametrize("layer", ("raw", "processed"))
@pytest.mark.parametrize("damage", ("delete", "corrupt"))
def test_later_current_call_never_reuses_an_unavailable_dependency(tmp_path, layer, damage):
    """No decoded publication survives a call boundary after deletion or corruption."""
    options = _modulation_options(_owner(third=True), tmp_path)
    axis_ports.run_group_axis_output_ports(**options)
    publication = options["distance_raw"] if layer == "raw" else options["distance_processed"]
    store = options["store"]
    if damage == "delete":
        store.delete_exact(publication.ref.address)
    else:
        entry = next(entry for entry in store.list() if entry.address == publication.ref.address)
        entry.payload_paths[0].write_bytes(entry.payload_paths[0].read_bytes() + b" ")
    try:
        result = axis_ports.run_group_axis_output_ports(**options)
    except ValueError:
        return
    modulation = result["distance_modulated_axis_support"]
    assert not modulation.cache_hit and modulation.status == "unavailable"
    assert all(row.observation is None for row in modulation.publication.raw_view.outputs)


def test_decode_reuse_never_hides_different_bytes_at_the_same_address(tmp_path):
    """One call's decoder handoff must still observe a replaced immutable version."""
    options = _modulation_options(_owner(third=True), tmp_path)
    original = options["distance_raw"]
    store, reads = options["store"], ports._PortReadSession()
    arguments = dict(requested_parameters=options["requested_distance_parameters"], _reads=reads)
    assert ports._read_raw_port(store, original.contract, **arguments) == original
    # Re-publish a different measurement consistently in both the source and
    # output. A scalar that contradicts its source is never a valid replacement.
    bundle = current_distance_bundle(options["current_owner"].revalidate_current_scope())
    rows = [dict(source.value["channels"][0].observation) for source in original.raw_view.source_envelopes
            if source.target["kind"] == "furniture_group_pair"]
    reading = rows[0]["center_to_center_euclidean"]
    rows[0]["center_to_center_euclidean"] = {**reading, "value": reading["value"] + 1.}
    changed = distance_ports._selected_publication(bundle, arguments["requested_parameters"], original.contract, rows)
    # An explicit replacement models a same-address version transition. The
    # semantic reader must decode it; current numerical admission is separate.
    store.quarantine(original.ref.address, reason="test explicit version replacement")
    ports.save_raw_port(store, changed)
    loaded = ports._read_raw_port(store, original.contract, **arguments)
    assert loaded == changed and loaded.ref != original.ref


def test_decode_reuse_cannot_skip_a_changed_storage_validation_context(tmp_path):
    """Identical bytes cannot authorize a different opaque storage contract."""
    options = _modulation_options(_owner(third=True), tmp_path)
    raw, store = options["distance_raw"], options["store"]
    entry = next(entry for entry in store.list() if entry.address == raw.ref.address)
    context = store._validation_context(entry.address, entry.receipt)
    payload = entry.payload_paths[0].read_bytes()
    reads = ports._PortReadSession()
    assert reads.raw(payload, context) == raw
    with pytest.raises(ValueError, match="storage contract"):
        reads.raw(payload, replace(context, contract={"foreign": "context"}))


@pytest.mark.parametrize("layer", ("raw", "processed"))
def test_decode_reuse_distinguishes_boolean_and_numeric_storage_contracts(tmp_path, layer):
    """Python-equal opaque contracts still need the decoder's canonical type distinction."""
    options = _modulation_options(_owner(third=True), tmp_path)
    raw, store = options["distance_raw"], options["store"]
    if layer == "processed":
        processor = replace(options["distance_processor"], parameters={
            **options["distance_processor"].parameters, "test_numeric_marker": 1})
        publication = ports.run_port_processor(raw,
            distance_ports.owner.build_group_distance_evidence_package(output_processor=processor),
            store=store, current_raw_contract=raw.contract,
            requested_raw_parameters=options["requested_distance_parameters"],
            analysis_context=options["current_owner"].scene.context).publication
    else:
        publication = raw
    entry = next(entry for entry in store.list() if entry.address == publication.ref.address)
    payload = entry.payload_paths[0].read_bytes()
    context = store._validation_context(entry.address, entry.receipt)
    changed = field_core._json_value(context.contract)
    if layer == "raw":
        assert changed["parameter_snapshot"]["effective_parameters"]["grid"]["n_rows"] == 1
        changed["parameter_snapshot"]["effective_parameters"]["grid"]["n_rows"] = True
    else:
        changed["parameters"]["test_numeric_marker"] = True
    other = replace(context, contract=changed)
    assert other == context
    reads = ports._PortReadSession()
    if layer == "raw":
        assert reads.raw(payload, context) == publication
        with pytest.raises(ValueError, match="storage contract"):
            reads.raw(payload, other)
    else:
        assert reads.processed(payload, context, raw) == publication
        with pytest.raises(ValueError, match="storage contract"):
            reads.processed(payload, other, raw)


@pytest.mark.parametrize("evict", ("restart", "other_computation"))
def test_missing_recent_proof_runs_strict_producer_once(tmp_path, monkeypatch, evict):
    """Disk receipts alone require one independent calculation, then zero numerical calls."""
    options = _modulation_options(_owner(third=True), tmp_path)
    scope = options["current_owner"].revalidate_current_scope()
    bundle = current_distance_bundle(scope)
    if evict == "restart":
        monkeypatch.setattr(distance_ports, "_recent_euclidean_computation", None, raising=False)
    else:
        other = replace(bundle, query=replace(bundle.query, revision="other-actual-input"))
        distance_ports.evaluate_euclidean_port_from_retained_facts(
            other, parameters=options["requested_distance_parameters"])
    calls = Counter()

    def count(name, function):
        """Observe the real producer and kernels without substituting their results."""
        def observed(*args, **kwargs):
            """Count one invocation and keep its original validation and arithmetic."""
            calls[name] += 1
            return function(*args, **kwargs)
        return observed

    for module, name in ((distance_ports, "evaluate_euclidean_port_from_retained_facts"),
                         (distance_ports.kernel, "_group_geometry"),
                         (distance_ports.kernel, "_euclidean_reading")):
        monkeypatch.setattr(module, name, count(name, getattr(module, name)))
    cold = axis_ports.run_group_axis_output_ports(**options)
    assert calls == {"evaluate_euclidean_port_from_retained_facts": 1,
                     "_group_geometry": 3, "_euclidean_reading": 3}
    monkeypatch.setattr(distance_ports.kernel, "_group_geometry", _forbidden)
    monkeypatch.setattr(distance_ports.kernel, "_euclidean_reading", _forbidden)
    warm = axis_ports.run_group_axis_output_ports(**options)
    assert calls["evaluate_euclidean_port_from_retained_facts"] == 1
    assert all(warm[name].publication == run.publication for name, run in cold.items())


def test_recent_proof_binds_actual_inputs_and_failed_calls_cannot_replace_it(tmp_path, monkeypatch):
    """Contract aliases, context changes and failed producers cannot reuse or create proof."""
    options = _modulation_options(_owner(third=True), tmp_path)
    scope = options["current_owner"].revalidate_current_scope()
    bundle = current_distance_bundle(scope)
    parameters, raw = options["requested_distance_parameters"], options["distance_raw"]
    matches = distance_ports._matches_recent_euclidean_computation
    assert matches(raw, bundle, parameters=parameters)
    other = replace(bundle, query=replace(bundle.query, revision="same-contract-new-input"))
    assert distance_ports.euclidean_port_contract(other, parameters=parameters) == raw.contract
    assert not matches(raw, other, parameters=parameters)
    plane = replace(scope.metric_scene.context.analysis_plane,
                    revision=scope.metric_scene.context.analysis_plane.revision + 1)
    assert not matches(raw, bundle, parameters=parameters,
                       analysis_context=replace(scope.metric_scene.context, analysis_plane=plane))
    audit = distance_ports.owner.build_group_distance_parameter_snapshot(
        bundle, parameter_sources={"grid": "independent-other-audit"})
    assert not matches(raw, bundle, parameters=audit)
    mismatch = distance_ports.owner.build_group_distance_parameter_snapshot(
        replace(bundle, query_context={"different": "current intent"}))
    with pytest.raises(ValueError, match="current bundle"):
        distance_ports.evaluate_euclidean_port_from_retained_facts(bundle, parameters=mismatch)
    with pytest.raises(TypeError):
        matches(raw, bundle, parameters=parameters, analysis_context=object())
    with pytest.raises(TypeError):
        distance_ports.evaluate_euclidean_port_from_retained_facts(bundle, parameters=None)
    assert matches(raw, bundle, parameters=parameters)

    def fail(*args, **kwargs):
        """Represent a failed independent computation that must not update the proof."""
        raise ValueError("independent calculation failed")

    monkeypatch.setattr(distance_ports.kernel, "calculate_euclidean_pairs", fail)
    with pytest.raises(ValueError, match="independent calculation failed"):
        distance_ports.evaluate_euclidean_port_from_retained_facts(other, parameters=parameters)
    assert matches(raw, bundle, parameters=parameters)
    assert not matches(raw, other, parameters=parameters)


def test_recent_proof_retains_only_two_existing_fingerprints(tmp_path):
    """Keep a constant-size proof instead of retaining serialized scenes or publications."""
    options = _modulation_options(_owner(third=True), tmp_path)
    proof = distance_ports._recent_euclidean_computation
    assert type(proof) is tuple and len(proof) == 2
    assert all(type(value) is str and len(value) == 64
               and set(value) <= set("0123456789abcdef") for value in proof)
    assert proof[1] == field_core.fingerprint_evidence_dependency(options["distance_raw"])


def test_recent_proof_does_not_serialize_unconsumed_route_details(tmp_path, monkeypatch):
    """Optional Euclidean proof must not introduce serialization of unused route geometry."""
    options = _modulation_options(_owner(third=True), tmp_path)
    scope = options["current_owner"].revalidate_current_scope()
    bundle = replace(current_distance_bundle(scope), domain={"route_only": "domain"},
                     free_space_samples={"unconsumed_details": (1, 2, 3)})
    original_json = field_core._json_value

    def json_value(value):
        """Detect traversal of unrelated inputs without changing valid immutable facts."""
        if value is bundle.domain or value is bundle.free_space_samples:
            pytest.fail("Euclidean proof serialized unconsumed route details")
        return original_json(value)

    monkeypatch.setattr(field_core, "_json_value", json_value)
    raw = distance_ports.evaluate_euclidean_port_from_retained_facts(
        bundle, parameters=options["requested_distance_parameters"])
    assert raw == options["distance_raw"]
    assert distance_ports._matches_recent_euclidean_computation(
        raw, bundle, parameters=options["requested_distance_parameters"])


def test_distance_handoff_rejects_a_replaced_raw_version(tmp_path, monkeypatch):
    """The second storage check detects a changed version after releasing the raw lock."""
    options = _modulation_options(_owner(third=True), tmp_path)
    original = options["distance_raw"]
    row, *rest = original.raw_view.outputs
    changed = replace(original, raw_view=replace(original.raw_view, outputs=(
        replace(row, explanation="replacement version"), *rest)))
    store, original_get = options["store"], options["store"].get
    calls = 0

    def get(address, **kwargs):
        """Replace validated bytes exactly between initial admission and processor handoff."""
        nonlocal calls
        if address == original.ref.address:
            calls += 1
            if calls == 2:
                store.quarantine(address, reason="test handoff replacement")
                ports.save_raw_port(store, changed)
        return original_get(address, **kwargs)

    monkeypatch.setattr(store, "get", get)
    with pytest.raises(ValueError, match="current raw contract"):
        distance_ports.run_euclidean_processed_port(current_owner=options["current_owner"],
            store=store, parameters=options["requested_distance_parameters"],
            processor=options["distance_processor"])
    assert calls == 2


@pytest.mark.parametrize("entry", ("raw", "binder", "current_axis"))
def test_public_entries_reject_caller_decode_sessions(tmp_path, monkeypatch, entry):
    """No public API can accept a caller's replacement for the real storage validators."""
    options = _modulation_options(_owner(third=True), tmp_path)
    monkeypatch.setattr(options["store"], "get", _forbidden)
    with pytest.raises(TypeError, match="_reads"):
        if entry == "raw":
            ports.load_raw_port(options["store"], options["current_distance_contract"],
                requested_parameters=options["requested_distance_parameters"], _reads=object())
        elif entry == "binder":
            axis_ports.bind_port_distance_modulation(options["distance_raw"], options["distance_processed"],
                store=options["store"], processor=options["distance_processor"],
                current_raw_contract=options["current_distance_contract"],
                requested_raw_parameters=options["requested_distance_parameters"],
                compatibility=options["compatibility"], dependency_graph=options["dependency_graph"],
                _reads=object())
        else:
            axis_ports.run_group_axis_output_ports(**options, _reads=object())
