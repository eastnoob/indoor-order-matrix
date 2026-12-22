"""Exercise the shared scene source over current Distance and its two consumers."""

from dataclasses import replace

import pytest

from ..features import group_axis_output_ports as axis
from ..features import group_distance_output_ports as ports
from ..features import output_port_cache as cache
from ..features.current_scope_entry import current_distance_bundle
from ..features.field_core import EvidenceChannelReference, FieldResultStatus, _json_value
from ..features.group_distance_processing import build_group_mean_distance_processor
from .test_group_axis_current_owner import _modulation_options, _owner


def _publish(bundle, *, path=False):
    """Build the selected publication without any shared-store fallback."""
    evaluate = ports.evaluate_path_port if path else ports.evaluate_euclidean_port_from_retained_facts
    return evaluate(bundle, parameters=ports.owner.build_group_distance_parameter_snapshot(bundle),
                    analysis_context=_owner().scene.context if path else None)


def _scene(raw):
    """Require one and only one registration source, independently of result ordering."""
    scene, = (source for source in raw.source_envelopes if source.target["kind"] == "layout_scene")
    return scene


def _route_input(bundle):
    """Set three occupied squares on a five-cell strip with free shared access cells."""
    def rectangle(x, width):
        """Describe a footprint or the enclosing strip in the selected frame."""
        return {"exterior": ((x, .1), (x + width, .1), (x + width, .9), (x, .9))}

    groups = tuple(replace(group, components=(rectangle(2 * i + .1, .8),))
                   for i, group in enumerate(bundle.groups))
    occupancy = tuple({"id": group.group_id, "geometry_components": group.components,
                       "represented_source_ids": group.source_refs, "representation_status": "original",
                       "representation_provenance": {"representation_identifier": "Analysis"}}
                      for group in groups)
    context = {"domain_id": "strip", "frame": bundle.query.frame}
    bundle = replace(bundle, groups=groups, source_identity={"id": "native"},
                     domain={"id": "strip", "frame": bundle.query.frame, "components": (rectangle(0, 5),)},
                     query=replace(bundle.query, plane=None, domain_id="strip"), query_context=context,
                     physical_occupancy=occupancy, grid=replace(bundle.grid, n_cols=5), dependency_fingerprints={})
    inputs = ports.kernel.group_distance_input_fingerprints(bundle)
    bundle = replace(bundle, grid=replace(bundle.grid, domain_fingerprint=inputs["domain"],
                                          occupancy_fingerprint=inputs["occupancy"]),
                     query_context={**context, "analysis_plane_fingerprint": inputs["analysis_plane"]})
    return replace(bundle, dependency_fingerprints=ports.kernel.group_distance_input_fingerprints(bundle))


@pytest.mark.parametrize("port", ["euclidean_distance", "path_distance"])
def test_distance_fields_share_one_calculation_and_repair_only_the_missing_recipe(tmp_path, monkeypatch, port):
    """Two cold fields share a summary and a new store can reuse both without measuring again."""
    from ..features import group_distance_processing as processing

    owner = _owner(third=True)
    bundle = current_distance_bundle(owner.revalidate_current_scope())
    if port == "path_distance":
        bundle = _route_input(bundle)
    store = cache.CacheStore(tmp_path)
    options = dict(parameters=ports.owner.build_group_distance_parameter_snapshot(bundle),
                   port=port, include_relative=True, analysis_context=owner.scene.context)
    calls = []
    name = "_group_path_means" if port == "path_distance" else "_group_means"
    original = getattr(processing, name)

    def count(*args, **kwargs):
        """Count complete passes over the peer set, including partially available scopes."""
        calls.append(args[0])
        return original(*args, **kwargs)

    def forbidden(*args, **kwargs):
        """A changed recipe cannot require another occupancy or distance calculation."""
        pytest.fail("An available raw publication was recomputed")

    monkeypatch.setattr(processing, name, count)
    run = ports.run_distance_fields_from_retained_facts
    cold = run(bundle, store=store, **options)
    assert len(calls) == 1
    assert cold.keys() == {"mean", "relative"}
    assert all(not item.cache_hit and item.status == "fresh" for item in cold.values())
    assert cold["mean"].publication.raw_ref == cold["relative"].publication.raw_ref
    if port == "path_distance":
        assert sum(row.observation is None for row in cold["mean"].publication.processed_output.outputs) == 2
        assert all(row.observation is None for row in cold["relative"].publication.processed_output.outputs)
    monkeypatch.setattr(ports, "evaluate_path_port", forbidden)
    monkeypatch.setattr(ports, "evaluate_euclidean_port_from_retained_facts", forbidden)
    warm = run(bundle, store=cache.CacheStore(tmp_path), **options)
    assert len(calls) == 1
    assert all(item.cache_hit and item.publication == cold[key].publication for key, item in warm.items())
    for index, missing in enumerate(("relative", "mean"), start=2):
        entry, = (item for item in store.list() if item.address == cold[missing].publication.ref.address)
        entry.payload_paths[0].write_bytes(b"broken")
        repaired = run(bundle, store=store, **options)
        assert len(calls) == index
        assert {key for key, item in repaired.items() if not item.cache_hit} == {missing}
        assert all(item.publication == cold[key].publication for key, item in repaired.items())


def test_current_distance_fields_default_to_metres_and_keep_the_raw_reference(tmp_path):
    """Use the current centroid owner without route hooks and add only the explicitly requested field."""
    owner = _owner(third=True)
    bundle = current_distance_bundle(owner.revalidate_current_scope())
    options = dict(current_owner=owner, store=cache.CacheStore(tmp_path), port="euclidean_distance",
                   parameters=ports.owner.build_group_distance_parameter_snapshot(bundle))
    first = ports.run_distance_fields(**options)
    assert first.keys() == {"mean"} and first["mean"].cache_status["model_currentness"] == "current"
    assert len(options["store"].list()) == 2
    added = ports.run_distance_fields(**options, include_relative=True)
    assert added["mean"].cache_hit and not added["relative"].cache_hit
    assert first["mean"].publication.raw_ref == added["relative"].publication.raw_ref
    assert len(options["store"].list()) == 3


def test_historical_whole_height_paths_allow_omitted_query_plane_but_not_a_foreign_one(tmp_path):
    """The planar occupancy query uses the registered frame without selecting a height plane."""
    from ..features.group_distance_processing import build_group_mean_path_distance_processor

    owner = _owner(third=True)
    strip = _route_input(current_distance_bundle(owner.revalidate_current_scope()))
    historical = replace(strip, publication_scope=None, source_identity={"id": "historical"},
                         dependency_fingerprints={})
    historical = replace(historical, dependency_fingerprints=ports.kernel.group_distance_input_fingerprints(historical))
    assert historical.query.plane is None and historical.analysis_plane
    options = dict(parameters=ports.owner.build_group_distance_parameter_snapshot(historical),
                   port="path_distance", include_relative=True, analysis_context=owner.scene.context)
    cold = ports.run_distance_fields_from_retained_facts(historical, store=cache.CacheStore(tmp_path), **options)
    assert all(item.status == "fresh" for item in cold.values())
    means = cold["mean"].publication.processed_output.outputs
    assert [row.observation for row in means if row.status is FieldResultStatus.COMPUTED] == pytest.approx([2])
    assert sum(row.status is FieldResultStatus.PARTIAL for row in means) == 2
    assert all(row.observation is None for row in cold["relative"].publication.processed_output.outputs)
    warm = ports.run_distance_fields_from_retained_facts(historical, store=cache.CacheStore(tmp_path), **options)
    assert all(item.cache_hit and item.publication == cold[key].publication for key, item in warm.items())

    raw = _publish(historical, path=True).raw_view
    source, *others = raw.source_envelopes
    foreign = replace(source, query=replace(source.query, plane={"identity": "foreign"}))
    package = ports.owner.build_group_distance_evidence_package(output_processor=build_group_mean_path_distance_processor())
    rejected = package.process_output(replace(raw, source_envelopes=(foreign, *others)), package_freshness="fresh",
                                      analysis_context=owner.scene.context)
    assert rejected.error_code == "OUTPUT_PROCESSING_FAILED" and not rejected.outputs
    first, second, *rest = raw.outputs
    swapped = replace(raw, outputs=(replace(first, derived_from=second.derived_from),
                                    replace(second, derived_from=first.derived_from), *rest))
    rejected = package.process_output(swapped, package_freshness="fresh", analysis_context=owner.scene.context)
    assert rejected.error_code == "OUTPUT_PROCESSING_FAILED" and not rejected.outputs


@pytest.mark.parametrize("path", [False, True])
def test_registered_pairs_share_one_scene_and_keep_legacy_measurements(path, monkeypatch):
    """Both selected ports keep every kernel measurement but bind only one roster."""
    bundle = current_distance_bundle(_owner(third=True).revalidate_current_scope())
    if path:
        bundle = _route_input(bundle)
    historical = replace(bundle, publication_scope=None, source_identity={"id": "historical"},
                         dependency_fingerprints={})
    historical = replace(historical, dependency_fingerprints=ports.kernel.group_distance_input_fingerprints(historical))
    legacy = _publish(historical, path=path)
    assert legacy.contract.schema_version == "group-distance-semantic/v1"
    legacy_wire = cache.serialize_raw_port_publication(legacy)
    assert cache.serialize_raw_port_publication(cache._decode_raw_port(legacy_wire)) == legacy_wire
    original = ports.kernel._pair_id

    def pair_id(ids, source):
        """No kernel or publication pair may hash the scene mapping again."""
        assert isinstance(source, str) and len(source) == 64
        return original(ids, source)

    monkeypatch.setattr(ports.kernel, "_pair_id", pair_id)
    publication = _publish(bundle, path=path)
    assert publication.contract.schema_version == "group-distance-semantic/v2"
    assert publication.contract.identity != legacy.contract.identity
    raw = publication.raw_view
    assert len(raw.outputs) == 3 and len(raw.source_envelopes) == 4
    scene = _scene(raw)
    registration = scene.value["channels"][0].observation
    assert _json_value(registration) == _json_value(ports.geometry_registration(bundle))
    reference = EvidenceChannelReference.from_envelope(scene, "group_distance_geometry_registration")
    wire = cache.serialize_raw_port_publication(publication)
    assert wire.count(b'"members":') == wire.count(b'"current_scope":') == 1
    assert b'"metric_scene":' not in wire and b'"admissions":' not in wire
    assert cache.serialize_raw_port_publication(cache._decode_raw_port(wire)) == wire
    previous = {row.observation["group_ids"]: row for row in legacy.raw_view.outputs}
    for row in raw.outputs:
        ids = row.observation["group_ids"]
        assert row.status == previous[ids].status
        assert row.observation["distance"] == previous[ids].observation["distance"]
        assert reference in row.derived_from and len(row.derived_from) == 2
        assert row.target["id"] == original(ids, publication.contract.input_fingerprints["registration"])
    if path:
        assert sorted(row.observation["raw_status"] for row in raw.outputs) == [
            "computed", "computed", "unreachable"]
        assert {item.pair_id for item in ports.kernel.calculate_group_pair_distances(bundle).observations} == set(
            publication.contract.target_ids)
    else:
        assert {item.pair_id for item in ports.kernel.calculate_euclidean_pairs(bundle)} == set(
            publication.contract.target_ids)


def test_shared_registration_preserves_peer_denominators_and_unavailable_endpoints():
    """Two missing distances retain their incident groups and their original denominator."""
    owner = _owner(third=True)
    bundle = current_distance_bundle(owner.revalidate_current_scope())
    first, *others = bundle.groups
    raw = _publish(replace(bundle, groups=(replace(first, components=None), *others)))
    restored = cache._decode_raw_port(cache.serialize_raw_port_publication(raw))
    package = ports.owner.build_group_distance_evidence_package(output_processor=build_group_mean_distance_processor())
    result = package.process_output(restored.raw_view, package_freshness="fresh", analysis_context=owner.scene.context)
    assert result.error_code is None and len(result.outputs) == 3
    for row in result.outputs:
        assert row.observation is None and row.status is FieldResultStatus.PARTIAL
        assert row.provenance["denominator"] == len(row.derived_from) == 2
        assert row.provenance["observed_count"] == (0 if row.target["id"] == first.group_id else 1)


def test_conflicting_or_incomplete_current_scope_cannot_use_legacy_addresses():
    """A v3 source claim must have the same independently supplied publication scope."""
    bundle = current_distance_bundle(_owner().revalidate_current_scope())
    for publication_scope in (None, {**bundle.publication_scope, "fingerprint": "foreign"}):
        with pytest.raises(ValueError, match="scope"):
            _publish(replace(bundle, publication_scope=publication_scope))


@pytest.mark.parametrize("port", ["axis_potential", "distance_modulated_axis_support"])
def test_axis_hit_rechecks_current_sources_after_resealing_scope(tmp_path, port):
    """The correct raw address cannot authorize a substituted confirmed Trend source."""
    options = _modulation_options(_owner(third=True), tmp_path)
    original = axis.run_group_axis_output_ports(**options)[port].publication
    first, *others = original.raw_view.source_envelopes
    scope = first.provenance["confirmed_scope"]
    assert scope["schema"] == "current-complete-original-scope/3"
    changed = replace(first, provenance={
        **first.provenance, "confirmed_scope": {**scope, "metric_scene_fingerprint": "a" * 64}})
    forged = replace(original, raw_view=replace(original.raw_view, source_envelopes=(changed, *others)))
    store = options["store"]
    store.quarantine(original.ref.address, reason="simulate an independently re-sealed input")
    cache.save_raw_port(store, forged)
    repaired = axis.run_group_axis_output_ports(**options)[port]
    assert not repaired.cache_hit and repaired.publication == original
    warm = axis.run_group_axis_output_ports(**options)[port]
    assert warm.cache_hit and warm.publication == original


@pytest.mark.parametrize("path", [False, True])
def test_distance_source_substitution_rejected_even_under_original_contract(tmp_path, path):
    """Re-sealing the compact scope cannot authorize a foreign scene on either port."""
    bundle = current_distance_bundle(_owner(third=True).revalidate_current_scope())
    original = _publish(_route_input(bundle) if path else bundle, path=path)
    raw = original.raw_view
    scene = _scene(raw)
    record, = scene.value["channels"]
    registration = _json_value(record.observation)
    registration["source"]["current_scope"]["metric_scene_fingerprint"] = "a" * 64
    forged = replace(scene, value={"channels": (replace(record, observation=registration),)})
    sources = tuple(forged if source is scene else source for source in raw.source_envelopes)
    changed = replace(original, raw_view=replace(raw, source_envelopes=sources))
    with pytest.raises(ValueError, match="registration"):
        cache.save_raw_port(cache.CacheStore(tmp_path), changed)


@pytest.mark.parametrize("field", ["pair_plane", "path_context", "path_reading"])
def test_registered_facts_preserve_wire_types(field):
    """Python considers True equal to 1; saved evidence must preserve the actual declaration."""
    bundle = current_distance_bundle(_owner(third=True).revalidate_current_scope())
    path = field.startswith("path_")
    if path:
        route = _route_input(bundle)
        bundle = replace(route, query_context={**route.query_context, "revision": 1}, dependency_fingerprints={})
    publication = _publish(bundle, path=path)
    raw = publication.raw_view
    if field == "path_reading":
        first, *others = raw.outputs
        observation = _json_value(first.observation)
        assert observation["distance"]["discrete_approximation"] is True
        observation["distance"]["discrete_approximation"] = 1
        changed = replace(raw, outputs=(replace(first, observation=observation), *others))
    else:
        if field == "path_context":
            source = _scene(raw)
            provenance = _json_value(source.provenance)
            provenance["query_context"]["revision"] = True
            replacement = replace(source, provenance=provenance)
        else:
            source = next(src for src in raw.source_envelopes if src.target["kind"] == "furniture_group_pair")
            plane = _json_value(source.query.plane)
            plane["origin"][0] = False
            replacement = replace(source, query=replace(source.query, plane=plane))
        changed = replace(raw, source_envelopes=tuple(
            replacement if src is source else src for src in raw.source_envelopes))
    assert changed == raw
    with pytest.raises(ValueError):
        cache._decode_raw_port(cache.serialize_raw_port_publication(replace(publication, raw_view=changed)))


@pytest.mark.parametrize("fault", ["missing", "roster", "reference", "endpoint", "source", "plane", "version",
                                   "audit", "no_channel", "no_value", "different_value"])
def test_resealed_registration_drift_fails_raw_readback_and_processing(fault):
    """Re-sealing ordinary transport hashes cannot supply missing registration evidence."""
    bundle = current_distance_bundle(_owner(third=True).revalidate_current_scope())
    publication = _publish(bundle)
    raw = publication.raw_view
    scene = _scene(raw)
    pairs = tuple(source for source in raw.source_envelopes if source != scene)
    first, *others = raw.outputs
    if fault == "missing":
        outputs = tuple(replace(row, derived_from=tuple(ref for ref in row.derived_from
                        if ref.target_identity != scene.target["id"])) for row in raw.outputs)
        raw = replace(raw, source_envelopes=pairs, outputs=outputs)
    elif fault == "roster":
        record, = scene.value["channels"]
        changed = replace(record, observation={**record.observation, "members": {"foreign": ("x",)}})
        raw = replace(raw, source_envelopes=(*pairs, replace(scene, value={"channels": (changed,)})))
    elif fault in ("source", "plane", "audit", "no_channel"):
        source, *rest = pairs
        if fault == "source":
            source = replace(source, source_ids=("foreign",))
        elif fault == "no_channel":
            outputs = tuple(replace(row, derived_from=tuple(ref for ref in row.derived_from
                            if ref.target_identity != source.target["id"])) for row in raw.outputs)
            raw = replace(raw, outputs=outputs)
            source = replace(source, raw_status=FieldResultStatus.NOT_AVAILABLE, explanation="missing",
                             value=None, channel_set=())
        elif fault == "audit":
            record, = source.value["channels"]
            changed = replace(record, observation={**record.observation, "geometry_audit": None})
            source = replace(source, value={"channels": (changed,)})
        else:
            source = replace(source, query=replace(source.query, plane={"identity": "foreign"}))
        raw = replace(raw, source_envelopes=(scene, source, *rest))
    else:
        if fault == "reference":
            first = replace(first, derived_from=others[0].derived_from)
        elif fault == "endpoint":
            first = replace(first, observation=others[0].observation)
        elif fault in ("no_value", "different_value"):
            observation = dict(first.observation)
            if fault == "no_value":
                del observation["value"]
            else:
                observation["value"] += 1
            first = replace(first, observation=observation)
        else:
            first = replace(first, provenance={**first.provenance, "schema_version": "group-distance-semantic/v1"})
        raw = replace(raw, outputs=(first, *others))
    resealed = replace(publication, raw_view=raw)
    with pytest.raises(ValueError):
        cache._decode_raw_port(cache.serialize_raw_port_publication(resealed))
    for processor in (build_group_mean_distance_processor(),
                      ports.owner.build_euclidean_symmetric_reciprocal_proximity_processor(
                          expected_target_ids=publication.contract.target_ids)):
        result = ports.owner.build_group_distance_evidence_package(output_processor=processor).process_output(
            raw, package_freshness="fresh", analysis_context=_owner(third=True).scene.context)
        assert result.error_code == "OUTPUT_PROCESSING_FAILED" and not result.outputs
