"""Exercise route means from real Free Space samples in a four-by-four room."""

from dataclasses import replace
from hashlib import sha256
from math import sqrt

import pytest

from adapters import blender_analysis_result_wire as wire
from adapters import blender_analysis_session as session
from adapters import free_space_distance as bridge
from features import group_distance_output_ports as ports
from features.cache_store import CacheStore
from features.field_core import (
    EvidencePackageChannelReference, FieldResultStatus, fingerprint_evidence_dependency,
)
from features.group_distance_evidence_package import build_group_distance_parameter_snapshot
from features.group_distance_processing import build_group_mean_path_distance_processor
from features.output_port_cache import OutputPortRef, load_raw_port
from .test_analysis_requests import _object, _plane
from .test_blender_analysis_session import _cache_payload, confirmation
from .test_bonsai_live import capture
from ..adapters.bonsai_live import StructuralContext


@pytest.fixture(scope="module")
def confirmed_room():
    """Confirm one authored space and preserve its geometry across sampling requests."""
    data = capture("furniture", "furniture", "furniture", "wall", "space").to_dict()
    groups = []
    for row, name, (x, y) in zip(data["records"][:3], "ABC", ((0, 0), (3, 0), (0, 2)), strict=True):
        row["mesh"] = _object(name, (x, y, 0, x + 1, y + 1, 1))[1].to_dict()
        groups.append({"id": name, "source_id": name, "member_refs": [row["id"]],
                       "group_role": "furniture_group", "provenance": {}})
    data["identity"]["authored_groups"] = groups
    # A wall clips cell (0, 1) without touching its center. Only the area test blocks direct A-B access.
    data["records"][3]["mesh"] = _object("wall", (1, 0, 0, 1.2, .2, 1), role="wall")[1].to_dict()
    space = data["records"][4]
    space.update(ifc_class="IfcSpace", level_ref="ifc-object:storey", container_refs=["ifc-object:storey"],
                 mesh=_object("space", (0, 0, 0, 4, 4, 3), role="space")[1].to_dict())
    domain = dict(kind="domain_session", canonical_capture=data, job_binding={"job_id": "room"},
                  context=StructuralContext.from_plane(_plane()).to_dict(),
                  domain_source_id=space["global_id"], storey_ref=space["level_ref"])
    initial = session._execute_workflow_payload(domain)["payload"]
    active = session._execute_workflow_payload(dict(domain, prior=initial, action=confirmation(initial)))
    return data, active


def _path_inputs(store, confirmed_room, mode):
    """Publish a retained wire result and open its exact samples through the distance adapter."""
    data, active = confirmed_room
    native = _cache_payload()
    native["canonical_capture"] = data
    native["request"].update(occupancy_mode=mode, domain=active["payload"]["analysis_domain"])
    native["domain_geometries"] = active["payload"]["domain_geometries"]
    native["job_binding"].update({key: active["binding"][key] for key in (
        "structural_context", "domain_source_id", "storey_ref", "domain_request_id",
        "domain_session_revision", "confirmation_binding", "space_binding")})
    document = session._execute_workflow_payload(native)
    result = wire.ResultRef(document["kind"], document["result_id"], document["digest"])
    context = wire.ResultReadContext(
        expected={"domain_identity": native["request"]["domain"], "request_identity": native["request"]["request_id"]},
        backend_versions=document["backend_versions"], require_confirmed_domain=True, allow_historical=True)
    snapshot = wire.open_analysis_result([document], result_ref=result, context=context)
    bundle = bridge.distance_input_from_free_space(snapshot, native)

    # The wire identity and the byte fingerprint both participate in route reuse.
    validator = bridge.build_distance_free_space_validator(bundle, native_request=native, context=context)
    payload = wire.canonical_json(document).encode("utf-8")
    reference = OutputPortRef(fingerprint_evidence_dependency(bundle.source_identity),
                              "blender-analysis", "combined", result.digest, "raw", sha256(payload).hexdigest())
    store.put(reference.address, contract={"result_ref": wire.plain(bundle.free_space_samples["result_ref"])},
              payload=payload, payload_format="json", validator=validator)
    return dict(bundle=bundle, store=store, parameters=build_group_distance_parameter_snapshot(bundle),
                free_space_ref=reference, free_space_validator=validator)


def _assert_path_means(options, publication, ab):
    """Check group values and exact incident references against the room's known routes."""
    reference, parameters = options["free_space_ref"], options["parameters"]
    contract = ports.distance_port_contracts(options["bundle"], parameters=parameters,
                                             free_space_ref=reference)["path_distance"]
    raw = load_raw_port(options["store"], contract, requested_parameters=parameters)
    assert raw.ref == publication.raw_ref
    assert raw.contract.upstream_refs == (reference,)
    view = raw.raw_view
    # A and C share one access cell. B-C uses two unit offsets, one step and one diagonal.
    expected = {("A", "B"): ab, ("A", "C"): 2.0, ("B", "C"): 3 + sqrt(2)}
    pairs = {row.observation["group_ids"]: row for row in view.outputs}
    assert {pair: row.observation["value"] for pair, row in pairs.items()} == pytest.approx(expected)
    for row in pairs.values():
        assert row.channel == "path_distance" and row.observation["raw_status"] == "computed"
        assert row.provenance["free_space_result_ref"] == options["bundle"].free_space_samples["result_ref"]

    output = publication.processed_output
    assert output.error_code is None, output.explanation
    means = {row.target["id"]: row for row in output.outputs}
    assert set(means) == {"A", "B", "C"}
    for group, row in means.items():
        incident = [pair for pair in expected if group in pair]
        assert row.channel == "mean_path_distance_m" and row.scale.units == "m"
        assert row.status is FieldResultStatus.COMPUTED
        assert row.provenance["observed_count"] == row.provenance["denominator"] == 2
        assert row.observation == pytest.approx(sum(expected[pair] for pair in incident) / 2)
        assert set(row.derived_from) == {
            EvidencePackageChannelReference(view.package_id, view.output_identity,
                                            pairs[pair].target["identity"], "path_distance")
            for pair in incident
        }


def _forbidden(*args, **kwargs):
    """Catch unexpected distance or mean calculations even if a cache hit is reported."""
    pytest.fail("unexpected numerical work for the selected path publication")


def test_path_means_follow_free_space_and_reuse_each_saved_version(confirmed_room, tmp_path, monkeypatch):
    """A changed occupancy query shortens one route and restoring it needs no producer."""
    store = CacheStore(tmp_path)
    area = _path_inputs(store, confirmed_room, "free_component")
    center = _path_inputs(store, confirmed_room, "cell_center")
    processor = build_group_mean_path_distance_processor()
    run = ports.run_path_processed_port_from_retained_facts
    monkeypatch.setattr(ports.kernel, "_euclidean_reading", _forbidden)
    first = run(**area, processor=processor)
    assert not first.cache_hit
    _assert_path_means(area, first.publication, ab=5.0)

    changed = run(**center, processor=processor)
    assert not changed.cache_hit
    assert changed.publication.raw_ref != first.publication.raw_ref
    assert changed.publication.ref != first.publication.ref
    _assert_path_means(center, changed.publication, ab=3.0)

    # Both stored versions must be usable even after the other has been selected.
    monkeypatch.setattr(ports, "evaluate_path_port", _forbidden)
    for options, previous in ((area, first), (center, changed)):
        warm = run(**options, processor=replace(processor, function=_forbidden))
        assert warm.cache_hit and warm.cache_reuse == "exact_hit"
        assert warm.publication == previous.publication


def test_warm_path_means_recheck_native_free_space(confirmed_room, tmp_path, monkeypatch):
    """Cached means cannot bypass owner validation, exact bytes or upstream availability."""
    store = CacheStore(tmp_path)
    area = _path_inputs(store, confirmed_room, "free_component")
    center = _path_inputs(store, confirmed_room, "cell_center")
    run = ports.run_path_processed_port_from_retained_facts
    processor = build_group_mean_path_distance_processor()
    first = run(**area, processor=processor)
    assert first.publication.processed_output.error_code is None, first.publication.processed_output.explanation
    monkeypatch.setattr(ports, "evaluate_path_port", _forbidden)
    warm = dict(area, processor=replace(processor, function=_forbidden))

    # Only the validator changes here, so the selected cache addresses still match.
    with pytest.raises(ValueError, match="mismatched ResultRef"):
        run(**dict(warm, free_space_validator=center["free_space_validator"]))
    reference = area["free_space_ref"]
    wrong_bytes = replace(reference, payload_fingerprint=center["free_space_ref"].payload_fingerprint)
    with pytest.raises(ValueError, match="free_space_ref payload fingerprint differs"):
        run(**dict(warm, free_space_ref=wrong_bytes))
    assert run(**warm).publication == first.publication
    store.quarantine(reference.address, reason="simulate missing native result")
    with pytest.raises(ValueError, match="selected free-space publication is unavailable"):
        run(**warm)
