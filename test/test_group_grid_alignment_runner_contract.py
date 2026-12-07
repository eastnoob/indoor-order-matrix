"""Separate authenticated retained containers from consumed Grid facts."""

from dataclasses import replace
import json
import sys
from types import SimpleNamespace

import pytest

from scripts.design.group_level import run_group_grid_alignment_ifc as runner
from features import group_grid_alignment_evidence_package as package
from features.field_core import (
    EvidenceChannelReference, EvidenceOutputChannel, EvidenceOutputScale, EvidencePackageOutput,
    FieldQuery, _json_value, build_field_result_cache_identity,
    deserialize_field_result_envelope, serialize_evidence_package_output,
)
from features.group_distance import GridDescriptor, GroupDistanceInput, GroupProjection, group_distance_input_fingerprints
from features.scene_contract import AuthoredGrid, AuthoredGridAxis
from .test_group_grid_alignment_package_contract import synthetic_frame_inputs


@pytest.fixture
def retained_runner(tmp_path, monkeypatch, synthetic_frame_inputs):
    """Authenticate small on-disk containers and mock only native IFC extraction."""
    fixture = synthetic_frame_inputs
    old = fixture["axis_envelopes"][0]
    # Cross the plain serialization boundary so runner objects use its namespace.
    source = deserialize_field_result_envelope(_json_value(old))
    source = replace(source, query=replace(source.query, frame="ifc-world-plan"))
    groups, sources = [], []
    for index in range(37):
        group_id = f"group:{index}"
        members = tuple(f"member:{index}:{member}" for member in range(3 if index < 21 else 2))
        groups.append(GroupProjection(group_id, _json_value(fixture["groups"][0].components), members))
        target = {"kind": "furniture_group", "id": group_id, "identity": group_id}
        observation = dict(source.value["channels"][0].observation)
        observation["member_bindings_audit"] = tuple({"original_source_id": member, "status": "accepted"} for member in members)
        del observation["member_bindings"]
        identity = build_field_result_cache_identity(target=target, query=source.query,
            channel_declarations=({"channel": "overall_group_axis"},), input_fingerprint="same-original-source",
            source_fingerprint="same-original-source", recipe_fingerprint="PCA", algorithm_version="fixture/1", schema_version="fixture/1")
        sources.append(replace(source, target=target, source_ids=(group_id, *members), cache_identity=identity,
            value={"channels": (replace(source.value["channels"][0], observation=observation),)}))
    plane = _json_value(source.query.plane)
    bundle = GroupDistanceInput(source_identity={"frame": "world", "project_global_id": "project",
        "ifc_source_identity": str(tmp_path / "derived.ifc"), "capture_digest": "unused"},
        analysis_plane=plane, domain={"id": "distance-only"}, grid=GridDescriptor("distance", "world", (0, 0), 1, 1, 1),
        groups=tuple(groups), physical_occupancy=(), unresolved_source_ids=(), unresolved_supports={},
        query=FieldQuery(frame="distance-only", domain_id="distance-domain"), query_context={},
        origin_offset=(0, 0), dependency_fingerprints={})
    source_identity = {"path": str(tmp_path / "original.ifc"), "bytes": 1, "sha256": "same-original-source"}
    registration = {"authentication": {"axis_source_sha256": source_identity["sha256"],
        "distance_source_binding": {"original_ifc": dict(source_identity),
            "retained_geometry_ifc": {"path": bundle.source_identity["ifc_source_identity"], "sha256": "derived-source"},
            "raw_step_entity_comparison": {"status": "verified"}}},
        "coordinate_mapping": {"distance_plane": plane, "old_axis_plane": plane,
            "distance_origin_offset": [0, 0], "origin_delta_in_plane_m": [0, 0],
            "origin_delta_world_m": [0, 0, 0],
            "applies_to": "full-height plan projections only; not finite-band occupancy equivalence"},
        "geometry_semantics": {"distance_groups": "Whole-height projected canonical-capture Body meshes, flattened per group then unioned for centroid; adapter _group_projections passes no height band and does not clip groups to S3."}}
    outputs = tuple(EvidenceOutputChannel(item.target, "unused_potential", {"value": 1}, "computed",
        EvidenceOutputScale("fixture"), (EvidenceChannelReference.from_envelope(item, "overall_group_axis"),))
        for item in sources)
    receipt = {"raw_output": serialize_evidence_package_output(EvidencePackageOutput(
        "group-axis-potential", "fixture", "1", tuple(sources), outputs)), "processed_output": None}
    for name in ("BUNDLE", "PCA_RECEIPT", "REGISTRATION"):
        monkeypatch.setattr(runner, name, tmp_path / (name + ".json"))
    monkeypatch.setattr(runner, "source_identity", lambda path: source_identity)
    model = SimpleNamespace(by_type=lambda kind: [SimpleNamespace(GlobalId="project")])
    monkeypatch.setattr(runner.ifc_bonsai, "_load_ifcopenshell", lambda: SimpleNamespace(open=lambda path: model))
    monkeypatch.setattr(runner.ifc_bonsai, "_native_length_unit", lambda model: (None, 1, None, None))
    grid = AuthoredGrid.from_dict(fixture["grid"].to_dict())
    axes = tuple(AuthoredGridAxis.from_dict(axis.to_dict()) for axis in fixture["axes"])
    monkeypatch.setattr(runner.ifc_bonsai, "_native_grid_records", lambda *args: ((grid,), axes, ()))
    monkeypatch.setattr(runner.ifc_bonsai, "_native_group_records", lambda model: tuple(
        SimpleNamespace(id=group.group_id, member_refs=group.source_refs, group_role="furniture_group") for group in groups))

    def write(trusted=True):
        """Refresh the bundle's own fingerprints and optionally independent trusted hashes."""
        nonlocal bundle
        fingerprints = group_distance_input_fingerprints(bundle)
        bundle = replace(bundle, grid=replace(bundle.grid, domain_fingerprint=fingerprints["domain"], occupancy_fingerprint=fingerprints["occupancy"]))
        bundle = replace(bundle, dependency_fingerprints=group_distance_input_fingerprints(bundle))
        for name, value, hash_name in (("BUNDLE", _json_value(bundle), "BUNDLE_HASH"),
                ("PCA_RECEIPT", receipt, "PCA_HASH"), ("REGISTRATION", registration, "REGISTRATION_HASH")):
            path = getattr(runner, name)
            path.write_text(json.dumps(value), encoding="utf-8")
            if trusted:
                monkeypatch.setattr(runner, hash_name, runner._hash(path))
    write()
    return SimpleNamespace(write=write, receipt=receipt, registration=registration,
        get_bundle=lambda: bundle, sources=tuple(sources),
        path=tmp_path / "cache.json")


def _forbidden(*args, **kwargs):
    """Fail when a rejected or cached request reaches expensive work."""
    raise AssertionError("unexpected extraction, kernel or cache write")


@pytest.mark.parametrize("change", ("receipt", "bundle_encoding", "distance_only", "report", "derived_container"))
def test_unused_authenticated_container_changes_reuse_grid(retained_runner, monkeypatch, change):
    """Authenticated but unconsumed bytes never invalidate the complete Grid result."""
    state = retained_runner
    initial = runner.load_frame_inputs()
    first = runner.run_group_grid_alignment_package_from_retained_facts(**initial, cache_path=state.path)
    if change == "receipt":
        state.receipt["processed_output"] = {"unused": "changed"}
        state.receipt["metadata"] = {"unused_potential_channel": [1, 2]}
        raw = runner.deserialize_evidence_package_output(state.receipt["raw_output"])
        state.receipt["raw_output"] = serialize_evidence_package_output(replace(raw,
            outputs=tuple(replace(output, observation={"unused_potential": 2}) for output in raw.outputs)))
    elif change == "report":
        state.registration["diagnostics"] = {"formatting": "changed"}
    elif change == "derived_container":
        state.registration["authentication"]["distance_source_binding"]["retained_geometry_ifc"]["sha256"] = "new-unused-drawing-bytes"
    state.write()
    if change == "bundle_encoding":
        runner.BUNDLE.write_text(json.dumps(json.loads(runner.BUNDLE.read_text()), indent=4), encoding="utf-8")
        monkeypatch.setattr(runner, "BUNDLE_HASH", runner._hash(runner.BUNDLE))
    elif change == "distance_only":
        bundle = runner.retained_input(runner.BUNDLE)
        changed = replace(bundle, query=replace(bundle.query, domain_id="another-distance-domain"),
            domain={"id": "another-domain"}, physical_occupancy=({"represented_source_ids": ["other"]},),
            source_identity={**bundle.source_identity, "capture_digest": "different-unused-inventory"})
        fingerprints = group_distance_input_fingerprints(changed)
        changed = replace(changed, grid=replace(changed.grid, domain_fingerprint=fingerprints["domain"], occupancy_fingerprint=fingerprints["occupancy"]))
        changed = replace(changed, dependency_fingerprints=group_distance_input_fingerprints(changed))
        runner.BUNDLE.write_text(json.dumps(_json_value(changed)), encoding="utf-8")
        monkeypatch.setattr(runner, "BUNDLE_HASH", runner._hash(runner.BUNDLE))
    current = runner.load_frame_inputs()
    monkeypatch.setattr(package.kernel, "calculate_group_grid_alignment", _forbidden)
    monkeypatch.setattr(package, "save_raw_output", _forbidden)
    second = runner.run_group_grid_alignment_package_from_retained_facts(**current, cache_path=state.path)
    assert second["cache_key"] == first["cache_key"]
    assert second["cache_hit"] and second["raw_output"] == first["raw_output"]
    assert current["axis_envelopes"] == initial["axis_envelopes"]
    assert all(source in second["raw_output"].source_envelopes for source in current["axis_envelopes"])


@pytest.mark.parametrize("name", ("BUNDLE", "PCA_RECEIPT", "REGISTRATION"))
def test_untrusted_container_bytes_reject_before_extraction(retained_runner, monkeypatch, name):
    """Trusted expected hashes cannot be replaced by self-declared content identities."""
    path = getattr(runner, name)
    path.write_text(path.read_text() + " ", encoding="utf-8")
    monkeypatch.setattr(runner.ifc_bonsai, "_load_ifcopenshell", _forbidden)
    with pytest.raises(ValueError, match="retained input hash differs"):
        runner.load_frame_inputs()


@pytest.mark.parametrize("fault", ("original", "derived", "comparison", "offset", "old_plane", "full_height", "in_plane", "body_semantics"))
def test_forged_registration_rejects(retained_runner, monkeypatch, fault):
    """An authenticated report must still prove its actual source and coordinate bindings."""
    report = retained_runner.registration
    binding = report["authentication"]["distance_source_binding"]
    if fault == "original":
        binding["original_ifc"]["sha256"] = "forged-original"
    elif fault == "derived":
        binding["retained_geometry_ifc"]["path"] = "forged-derived.ifc"
    elif fault == "comparison":
        binding["raw_step_entity_comparison"]["status"] = "unverified"
    elif fault == "offset":
        report["coordinate_mapping"]["distance_origin_offset"] = [1, 0]
    elif fault == "old_plane":
        report["coordinate_mapping"]["old_axis_plane"] = {"origin": [1, 0, 0]}
    elif fault == "full_height":
        report["coordinate_mapping"]["applies_to"] = "finite-band only"
    elif fault == "in_plane":
        report["coordinate_mapping"]["origin_delta_in_plane_m"] = [1, 0]
    else:
        report["geometry_semantics"]["distance_groups"] = "cropped projection"
    retained_runner.write()
    monkeypatch.setattr(package, "load_raw_entry", _forbidden)
    with pytest.raises(ValueError):
        runner.load_frame_inputs()


@pytest.mark.parametrize("fact", ("body", "pca", "grid", "query", "completeness", "registration", "source"))
def test_consumed_facts_never_reuse_grid(retained_runner, fact):
    """Every consumed fact remains a dependency after the authenticated runner boundary."""
    inputs = runner.load_frame_inputs()
    first = runner.run_group_grid_alignment_package_from_retained_facts(**inputs, cache_path=retained_runner.path)
    changed = dict(inputs)
    if fact == "body":
        group, *others = inputs["groups"]
        changed["groups"] = (replace(group, explanation="new consumed explanation"), *others)
    elif fact == "pca":
        source, *others = inputs["axis_envelopes"]
        record, = source.value["channels"]
        observation = dict(record.observation)
        observation["descriptor"] = {**observation["descriptor"], "angle": 15}
        changed["axis_envelopes"] = (replace(source,
            value={"channels": (replace(record, observation=observation),)}), *others)
    elif fact == "grid":
        changed["grid"] = replace(inputs["grid"], provenance={**inputs["grid"].provenance, "source_revision": 2})
    elif fact == "query":
        changed["query"] = replace(inputs["query"], revision="changed-full-body-query")
    elif fact == "completeness":
        changed["group_completeness"] = {**inputs["group_completeness"], inputs["groups"][0].group_id: False}
    elif fact == "registration":
        changed["body_provenance"] = {**inputs["body_provenance"], "registration": {
            **inputs["body_provenance"]["registration"], "old_axis_plane": {"origin": [0, 0, 1]}}}
    else:
        changed["source_identity"] = {**inputs["source_identity"], "original_ifc": {"sha256": "other-original"}}
        with pytest.raises(ValueError, match="PCA source fingerprint"):
            runner.run_group_grid_alignment_package_from_retained_facts(**changed, cache_path=retained_runner.path)
        return
    result = runner.run_group_grid_alignment_package_from_retained_facts(**changed, cache_path=retained_runner.path)
    assert result["cache_hit"] is False
    assert result["cache_key"] != first["cache_key"]


def test_bundle_internal_fingerprints_remain_enforced(retained_runner, monkeypatch):
    """An updated trusted container SHA does not waive retained numerical integrity."""
    data = json.loads(runner.BUNDLE.read_text())
    data["groups"][0]["explanation"] = "unbound Body mutation"
    runner.BUNDLE.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(runner, "BUNDLE_HASH", runner._hash(runner.BUNDLE))
    monkeypatch.setattr(runner.ifc_bonsai, "_load_ifcopenshell", _forbidden)
    with pytest.raises(ValueError, match="saved dependency fingerprints"):
        runner.load_frame_inputs()


def test_cli_strict_replay_copies_receipt_and_reuses_both_layers(retained_runner, monkeypatch, tmp_path):
    """A new replay directory must process exact accepted bytes without any raw kernel or save."""
    inputs = runner.load_frame_inputs()
    accepted = runner.run_group_grid_alignment_package_from_retained_facts(**inputs, cache_path=retained_runner.path)
    source_bytes = retained_runner.path.read_bytes()
    destination = tmp_path / "processed-run"
    monkeypatch.setattr(package.kernel, "calculate_group_grid_alignment", _forbidden)
    monkeypatch.setattr(package, "save_raw_output", _forbidden)
    loads = []

    def authenticated_once():
        """Observe the one authenticated input handoff while retaining all real gates."""
        loads.append(True)
        return inputs

    monkeypatch.setattr(runner, "load_frame_inputs", authenticated_once)
    monkeypatch.setattr(runner, "visualize_frame", lambda *args: {"legacy": "separately verified"})
    monkeypatch.setattr(sys, "argv", ["runner", "--output", str(destination),
        "--reuse-raw-cache", str(retained_runner.path), "--processing-integration-max-triangles", "16"])
    runner.main()
    assert len(loads) == 1
    assert retained_runner.path.read_bytes() == source_bytes
    assert (destination / "frame_raw_cache.json").read_bytes() == source_bytes
    raw = runner.deserialize_evidence_package_output(json.loads((destination / "package_raw.json").read_text("utf-8")))
    assert raw == accepted["raw_output"]
    manifest = json.loads((destination / "manifest.json").read_text("utf-8"))
    assert manifest["first_cache_hit"] is manifest["repeat_cache_hit"] is True
    assert manifest["first_processed_cache_hit"] is False
    assert manifest["repeat_processed_cache_hit"] is True
    assert manifest["processed_output"]["channels"] == 74
    assert manifest["processed_output"]["parameters"] == {"integration_max_triangles": 16}
    assert manifest["raw_receipt_reuse"]["source_sha256"] == runner._hash(retained_runner.path)
    assert manifest["raw_receipt_reuse"]["copied_sha256"] == runner._hash(destination / "frame_raw_cache.json")


@pytest.mark.parametrize("fault", ("corrupt", "current_source"))
def test_cli_replay_rejects_without_cold_fallback(retained_runner, monkeypatch, tmp_path, fault):
    """Malformed or current-source-incompatible receipts cannot produce processed artifacts."""
    inputs = runner.load_frame_inputs()
    runner.run_group_grid_alignment_package_from_retained_facts(**inputs, cache_path=retained_runner.path)
    if fault == "corrupt":
        retained_runner.path.write_text("not a receipt", encoding="utf-8")
    else:
        inputs = {**inputs, "grid": replace(inputs["grid"], provenance={
            **inputs["grid"].provenance, "current_fact": "changed"})}
    source_bytes = retained_runner.path.read_bytes()
    monkeypatch.setattr(runner, "load_frame_inputs", lambda: inputs)
    monkeypatch.setattr(package.kernel, "calculate_group_grid_alignment", _forbidden)
    monkeypatch.setattr(package, "save_raw_output", _forbidden)
    monkeypatch.setattr(package.EvidencePackage, "process_output", _forbidden)
    destination = tmp_path / "rejected"
    monkeypatch.setattr(sys, "argv", ["runner", "--output", str(destination),
        "--reuse-raw-cache", str(retained_runner.path)])
    with pytest.raises(ValueError, match="requires a current raw cache hit"):
        runner.main()
    assert retained_runner.path.read_bytes() == source_bytes
    assert not destination.exists()


def test_cli_refuses_an_existing_output_directory(retained_runner, monkeypatch, tmp_path):
    """Replay must preserve retained runs rather than mixing new results into them."""
    destination = tmp_path / "retained"
    destination.mkdir()
    marker = destination / "keep.txt"
    marker.write_text("retained bytes", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["runner", "--output", str(destination),
        "--reuse-raw-cache", str(retained_runner.path)])
    with pytest.raises(FileExistsError):
        runner.main()
    assert marker.read_text("utf-8") == "retained bytes"


def test_cli_default_cold_path_keeps_raw_publication_and_default_processing_budget(retained_runner, monkeypatch, tmp_path):
    """An omitted replay flag still calculates raw once and uses the independent 4096 default."""
    inputs = runner.load_frame_inputs()
    expected = runner.run_group_grid_alignment_package_from_retained_facts(**inputs)["raw_output"]
    monkeypatch.setattr(runner, "load_frame_inputs", lambda: inputs)
    monkeypatch.setattr(runner, "visualize_frame", lambda *args: {"legacy": "separately verified"})
    monkeypatch.setattr(runner, "visualize_processed_frame", lambda *args: {"views": "separately verified"})
    destination = tmp_path / "cold"
    monkeypatch.setattr(sys, "argv", ["runner", "--output", str(destination)])
    runner.main()
    raw = runner.deserialize_evidence_package_output(json.loads((destination / "package_raw.json").read_text("utf-8")))
    assert raw == expected
    manifest = json.loads((destination / "manifest.json").read_text("utf-8"))
    assert manifest["first_cache_hit"] is False and manifest["repeat_cache_hit"] is True
    assert manifest["raw_receipt_reuse"] is None
    assert manifest["processed_output"]["parameters"] == {"integration_max_triangles": 4096}
