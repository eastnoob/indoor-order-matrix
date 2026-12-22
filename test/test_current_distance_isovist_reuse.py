"""Cross-consumer reuse keeps authenticated Free Space publications exact."""

from dataclasses import replace

import pytest

from ..adapters import blender_analysis_result_wire as wire
from ..adapters import blender_analysis_session as session
from ..adapters import free_space_evidence_package as producer
from ..adapters import free_space_isovist as isovist
from ..adapters.blender_analysis_capture import CanonicalCaptureInput
from ..adapters.bonsai_confirmed_scope_owner import (
    BonsaiConfirmedScopeOwner, BonsaiScopeObservation, BonsaiScopeSession,
)
from ..adapters.bonsai_live import load_bonsai_capture
from ..adapters.current_distance_source import CurrentFreeSpaceDistanceSource
from ..features import analysis_requests as requests
from ..features.cache_store import CacheStore
from ..features.isovist_evidence_package import run_isovist_package
from .test_blender_analysis_session import confirmation
from .test_current_distance_source import _current_owner, _forbid_occupancy
from .test_isovist_owner import observed
from .test_isovist_scene import model


def _ordered_owner(domain_position):
    """Confirm the same complete source with its IfcSpace first, middle or last."""
    _, observations, data = _current_owner()
    domain = data["records"].pop(0)
    data["records"].insert(domain_position, domain)
    captured = CanonicalCaptureInput(**data)
    context = observations[0].context
    options = dict(context=context, domain_source_id="g1", storey_ref="ifc-object:storey-1")
    live = load_bonsai_capture(captured, plane=context.analysis_plane)
    preview = session.evaluate_domain_request(live.scene, prior=None, action=None, **options)
    active = session.evaluate_domain_request(live.scene, prior=preview,
        action=confirmation(preview), **options)
    observation = BonsaiScopeObservation(captured, **options)
    return BonsaiConfirmedScopeOwner(capture_current=lambda: observation,
        session=BonsaiScopeSession(active))


def _cache_options(tmp_path, storage):
    """Use separate output storage and one flat or model-side numerical cache."""
    model_path = tmp_path / "room.ifc"
    if storage == "flat":
        directory = tmp_path / "occupancy"
        return {"cache_dir": directory}, {"cache_directory": directory}
    directory = model_path.with_suffix(".order_analyzer")
    first = {"cache_dir": directory} if storage == "flat-to-sidecar" else {"model_path": model_path}
    return first, {"cache_directory": directory, "model_path": model_path}


def _distance_source(tmp_path, options, sampling=None):
    """Match the public Isovist request tolerances without changing scene context."""
    return CurrentFreeSpaceDistanceSource(
        sampling=sampling or requests.GridSampling((0, 0), 1, 4, 4),
        store=CacheStore(tmp_path / "distance"), geometry_tolerance=.001,
        topology_tolerance=.001, **options)


def _document(raw):
    """Read the exact authenticated upstream document retained by the package."""
    return raw.source_envelopes[0].value["channels"][0].observation["document"]


def _cell_facts(document):
    """Compare every original sample's numerical and explanatory evidence."""
    return [wire.plain({key: sample[key] for key in
        ("status", "value", "source_ids", "support", "explanation")})
        for sample in (wire.decode_cell(document, row=cell["row"], column=cell["column"])
                       for cell in document["cells"])]


@pytest.mark.parametrize("domain_position", [0, 1, 2])
@pytest.mark.parametrize("storage", ["flat", "sidecar", "flat-to-sidecar"])
def test_isovist_warm_publication_remains_exact_for_distance(
        tmp_path, monkeypatch, domain_position, storage):
    """A domain mesh anywhere in the full source must not break a real warm path."""
    owner = _ordered_owner(domain_position)
    scope = owner.revalidate_current_scope()
    first_options, distance_options = _cache_options(tmp_path, storage)
    handed_off = []
    run_producer = producer.run_free_space_package

    def retain_current_scene(scene, request, **options):
        """Observe the actual producer handoff while preserving all real cache work."""
        handed_off.append(scene)
        return run_producer(scene, request, **options)

    monkeypatch.setattr(producer, "run_free_space_package", retain_current_scene)
    inputs, raw = isovist.current_isovist_free_space(scope,
        sampling=requests.GridSampling((0, 0), 1, 4, 4),
        floor_offset_m=0, eye_height_m=1.5, **first_options)
    before = wire.canonical_json(_document(raw))
    source = _distance_source(tmp_path, distance_options)
    owner.distance_source = source
    monkeypatch.setattr(requests, "execute_analysis_request", _forbid_occupancy)
    ports = source.run_distance_ports(current_owner=owner)
    output, = ports["path_distance"].publication.raw_view.outputs
    assert handed_off[0] == handed_off[1]
    assert source.cache_hit is True and source.snapshot.freshness == "current"
    assert output.observation["value"] == pytest.approx(2 + 2 * 2 ** .5)
    assert _cell_facts(source.snapshot.payload) == _cell_facts(_document(raw))
    assert wire.plain(source.current_observation["shared_result_ref"]) == wire.plain(inputs.result_ref)
    # The old publication must remain readable in its original consumer too.
    again, retained = isovist.current_isovist_free_space(scope,
        sampling=source.sampling, floor_offset_m=0, eye_height_m=1.5, **first_options)
    assert again.result_ref == inputs.result_ref
    assert wire.canonical_json(_document(retained)) == before


@pytest.mark.parametrize("domain_position", [0, 1, 2])
@pytest.mark.parametrize("storage", ["flat", "sidecar"])
def test_distance_warm_publication_remains_exact_for_isovist(
        tmp_path, monkeypatch, domain_position, storage):
    """The reverse consumer order must reuse every cell without another executor call."""
    owner = _ordered_owner(domain_position)
    first_options, distance_options = _cache_options(tmp_path, storage)
    source = _distance_source(tmp_path, distance_options)
    owner.distance_source = source
    source.run_distance_ports(current_owner=owner)
    facts = _cell_facts(source.snapshot.payload)
    origin = wire.plain(source.current_observation["shared_result_ref"])
    monkeypatch.setattr(requests, "execute_analysis_request", _forbid_occupancy)
    inputs, raw = isovist.current_isovist_free_space(owner.revalidate_current_scope(),
        sampling=source.sampling, floor_offset_m=0, eye_height_m=1.5, **first_options)
    assert wire.plain(inputs.result_ref) == origin
    assert _cell_facts(_document(raw)) == facts


@pytest.mark.parametrize("domain_position", [0, 1])
@pytest.mark.parametrize("storage", ["flat", "sidecar", "flat-to-sidecar"])
def test_previous_domain_last_publication_keeps_its_identity_and_bytes(
        tmp_path, monkeypatch, domain_position, storage):
    """Old Distance geometry ordering stays reusable without rewriting original evidence."""
    owner = _ordered_owner(domain_position)
    scope = owner.revalidate_current_scope()
    first_options, distance_options = _cache_options(tmp_path, storage)
    source = _distance_source(tmp_path, distance_options)
    request = requests.AnalysisRequest("previous-distance", scope.metric_scene.context.analysis_plane,
        scope.analysis_domain, source.sampling, occupancy_mode="cell_center")
    previous_scene, effective = session._prepare_live_analysis(scope.original_scene,
        request=request, domain_geometries=scope.domain_geometries)
    options = ({"cache_directory": first_options["cache_dir"]} if "cache_dir" in first_options
               else first_options)
    previous = producer.run_free_space_package(previous_scene, effective, **options)
    raw = previous["raw_output"]
    before = wire.canonical_json(_document(raw))
    reference = raw.source_envelopes[0].provenance["result_ref"]
    owner.distance_source = source
    monkeypatch.setattr(requests, "execute_analysis_request", _forbid_occupancy)
    inputs, retained = isovist.current_isovist_free_space(scope,
        sampling=source.sampling, floor_offset_m=0, eye_height_m=1.5, **first_options)
    source.run_distance_ports(current_owner=owner)
    assert source.cache_hit is True
    assert wire.plain(inputs.result_ref) == wire.plain(reference)
    assert wire.plain(source.current_observation["shared_result_ref"]) == wire.plain(reference)
    assert wire.canonical_json(_document(retained)) == before
    assert _cell_facts(source.snapshot.payload) == _cell_facts(_document(raw))
    reopened = producer.run_free_space_package(previous_scene, effective, **options)
    assert wire.canonical_json(_document(reopened["raw_output"])) == before


@pytest.mark.parametrize("observed", [None, "floor"], indirect=True)
@pytest.mark.parametrize("storage", ["flat", "sidecar"])
def test_public_isovist_package_prewarms_distance_with_or_without_support(
        observed, tmp_path, monkeypatch, storage):
    """Real public Isovist preparation shares an exact result, including selected floors."""
    owner, current = observed
    if current[0].capture.records[-1]["ifc_class"] == "IfcSlab":
        scope = owner.revalidate_current_scope()
        binding = session._support_binding_from_source(scope.original_scene,
            source_id=current[0].capture.records[-1]["global_id"], storey_ref="storey",
            confirmation_id="selected-current-floor")
        current[0] = replace(current[0], isovist=replace(current[0].isovist, support_binding=binding))
    first_options, distance_options = _cache_options(tmp_path, storage)
    before = run_isovist_package(scene_id="cross-consumer", current_owner=owner, **first_options)
    source = _distance_source(tmp_path, distance_options, current[0].isovist.sampling)
    owner.distance_source = source
    monkeypatch.setattr(requests, "execute_analysis_request", _forbid_occupancy)
    source.run_distance_ports(current_owner=owner)
    assert source.cache_hit is True and source.snapshot.freshness == "current"
    assert wire.plain(source.current_observation["shared_result_ref"]) == wire.plain(before.inputs.result_ref)
    assert len(source.bundle.free_space_samples["cells"]) == 9
