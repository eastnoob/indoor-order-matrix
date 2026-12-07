"""Verify opt-in Grid processing and its independent saved-result lifecycle."""

from dataclasses import replace
import json

import pytest

from ..features import group_grid_alignment_evidence_package as package_module
from ..features.evidence_package_storage import load_raw_entry, save_raw_output
from ..features.field_core import (
    EvidencePackage, _json_value, deserialize_evidence_package_output,
    deserialize_evidence_processed_output, serialize_evidence_package_output,
)
from ..features.group_grid_alignment_processing import build_group_grid_alignment_processor
from .test_group_grid_alignment_package_contract import synthetic_frame_inputs


def _processor(budget=16):
    """Use the public recipe with a small complete-round mathematical budget."""
    return build_group_grid_alignment_processor(integration_max_triangles=budget)


def _forbidden_work(*args, **kwargs):
    """Fail if a cache hit or strict replay performs forbidden work."""
    raise AssertionError("unexpected producer, processor, cache read or save")


def _processed_path(raw_path, result):
    """Locate the contractually named sibling receipt for a returned processed result."""
    return raw_path.parent / ("processed-" + result["processed_output"].processing_identity + ".json")


def _changed_pca(inputs):
    """Change a consumed original descriptor while retaining its historical source identity."""
    source, = inputs["axis_envelopes"]
    record, = source.value["channels"]
    observation = {**record.observation, "descriptor": {**record.observation["descriptor"], "angle": 30}}
    changed = replace(source, value={"channels": (replace(record, observation=observation),)})
    return {**inputs, "axis_envelopes": (changed,)}


def test_factory_opt_in_processes_existing_raw_without_changing_it(synthetic_frame_inputs):
    """The factory must configure the public processing port without replacing raw publication."""
    raw = package_module.run_group_grid_alignment_package_from_retained_facts(**synthetic_frame_inputs)["raw_output"]
    before = serialize_evidence_package_output(raw)
    package = package_module.build_group_grid_alignment_evidence_package(output_processor=_processor())
    processed = package.process_output(raw, package_freshness="fresh",
                                       package_planes=synthetic_frame_inputs["package_planes"])
    assert processed.error_code is None
    readings = {output.channel: output.observation for output in processed.outputs}
    assert readings == pytest.approx({"axis_distance_imbalance": .7, "paired_direction_deviation": 0})
    assert serialize_evidence_package_output(raw) == before
    unsaved = package_module.run_group_grid_alignment_package_from_retained_facts(
        **synthetic_frame_inputs, output_processor=_processor())
    assert unsaved["processed_output"] == processed and unsaved["processed_cache_hit"] is False
    assert serialize_evidence_package_output(unsaved["raw_output"]) == before


def test_exact_hits_skip_raw_and_processed_callbacks_and_saves(synthetic_frame_inputs, tmp_path, monkeypatch):
    """Cold processing uses current freshness; a repeat authenticates both saved receipts without work."""
    path = tmp_path / "raw.json"
    processor = _processor()
    first = package_module.run_group_grid_alignment_package_from_retained_facts(
        **synthetic_frame_inputs, cache_path=path, output_processor=processor)
    assert first["cache_hit"] is first["processed_cache_hit"] is False
    assert first["cache_status"]["freshness"] == "unavailable"
    assert first["status"]["freshness"] == first["package_freshness"] == "fresh"
    assert first["processed_output"].error_code is None
    processed_path = _processed_path(path, first)
    saved = {item: item.read_bytes() for item in (path, processed_path)}
    for name in ("_output_records", "save_raw_output", "save_processed_output"):
        monkeypatch.setattr(package_module, name, _forbidden_work)
    monkeypatch.setattr(package_module.kernel, "calculate_group_grid_alignment", _forbidden_work)
    second = package_module.run_group_grid_alignment_package_from_retained_facts(
        **synthetic_frame_inputs, cache_path=path, require_raw_cache_hit=True,
        output_processor=replace(processor, function=_forbidden_work))
    assert second["cache_hit"] is second["processed_cache_hit"] is True
    assert second["raw_output"] == first["raw_output"]
    assert second["processed_output"] == first["processed_output"]
    assert second["cache_status"]["freshness"] == second["status"]["freshness"] == "fresh"
    assert {item: item.read_bytes() for item in saved} == saved
    assert set(tmp_path.iterdir()) == set(saved)


def test_default_runner_does_no_processing_work(synthetic_frame_inputs, tmp_path, monkeypatch):
    """Existing raw-only callers must keep None and never enter processed storage or callbacks."""
    path = tmp_path / "raw.json"
    monkeypatch.setattr(EvidencePackage, "process_output", _forbidden_work)
    for name in ("load_processed_entry", "save_processed_output"):
        monkeypatch.setattr(package_module, name, _forbidden_work, raising=False)
    first = package_module.run_group_grid_alignment_package_from_retained_facts(**synthetic_frame_inputs, cache_path=path)
    saved = path.read_bytes()
    second = package_module.run_group_grid_alignment_package_from_retained_facts(**synthetic_frame_inputs, cache_path=path)
    assert first["processed_output"] is second["processed_output"] is None
    assert first["processed_cache_hit"] is second["processed_cache_hit"] is False
    assert second["cache_hit"] is True
    assert first["raw_output"] == second["raw_output"]
    assert path.read_bytes() == saved
    assert tuple(tmp_path.iterdir()) == (path,)


def test_opt_in_reuses_existing_raw_only_receipt(synthetic_frame_inputs, tmp_path, monkeypatch):
    """Enabling the processed port must not change or recalculate an accepted raw-only result."""
    path = tmp_path / "raw.json"
    original = package_module.run_group_grid_alignment_package_from_retained_facts(**synthetic_frame_inputs, cache_path=path)
    raw_bytes = path.read_bytes()
    for name in ("_output_records", "save_raw_output"):
        monkeypatch.setattr(package_module, name, _forbidden_work)
    monkeypatch.setattr(package_module.kernel, "calculate_group_grid_alignment", _forbidden_work)
    configured = package_module.run_group_grid_alignment_package_from_retained_facts(
        **synthetic_frame_inputs, cache_path=path, output_processor=_processor(), require_raw_cache_hit=True)
    assert configured["cache_hit"] is True and configured["processed_cache_hit"] is False
    assert configured["processed_output"].error_code is None
    assert configured["raw_output"] == original["raw_output"]
    assert configured["cache_key"] == original["cache_key"] and configured["contract"] == original["contract"]
    assert path.read_bytes() == raw_bytes


def test_processing_budget_changes_only_processed_identity(synthetic_frame_inputs, tmp_path, monkeypatch):
    """Independent recipe changes must reuse raw bytes and preserve earlier processed versions."""
    path = tmp_path / "raw.json"
    first = package_module.run_group_grid_alignment_package_from_retained_facts(
        **synthetic_frame_inputs, cache_path=path, output_processor=_processor(16))
    original_bytes = path.read_bytes()
    first_processed_path = _processed_path(path, first)
    first_processed_bytes = first_processed_path.read_bytes()
    for name in ("_output_records", "save_raw_output"):
        monkeypatch.setattr(package_module, name, _forbidden_work)
    monkeypatch.setattr(package_module.kernel, "calculate_group_grid_alignment", _forbidden_work)
    changed = package_module.run_group_grid_alignment_package_from_retained_facts(
        **synthetic_frame_inputs, cache_path=path, output_processor=_processor(64))
    assert changed["cache_hit"] is True and changed["processed_cache_hit"] is False
    assert changed["raw_output"] == first["raw_output"]
    assert changed["cache_key"] == first["cache_key"] and changed["contract"] == first["contract"]
    assert path.read_bytes() == original_bytes
    assert changed["processed_output"].processing_identity != first["processed_output"].processing_identity
    assert len(tuple(tmp_path.glob("processed-*.json"))) == 2
    monkeypatch.setattr(package_module, "save_processed_output", _forbidden_work)
    restored = package_module.run_group_grid_alignment_package_from_retained_facts(
        **synthetic_frame_inputs, cache_path=path,
        output_processor=replace(_processor(16), function=_forbidden_work))
    assert restored["processed_cache_hit"] is True
    assert restored["processed_output"] == first["processed_output"]
    assert first_processed_path.read_bytes() == first_processed_bytes


def test_corrupt_processed_receipt_reprocesses_only(synthetic_frame_inputs, tmp_path, monkeypatch):
    """A broken processed JSON file must not trigger raw evaluation or raw rewriting."""
    path = tmp_path / "raw.json"
    processor = _processor()
    first = package_module.run_group_grid_alignment_package_from_retained_facts(
        **synthetic_frame_inputs, cache_path=path, output_processor=processor)
    raw_bytes = path.read_bytes()
    _processed_path(path, first).write_bytes(b"{truncated")
    calls = []

    def reprocess(raw, parameters):
        """Record real callback execution while retaining the complete production processor."""
        calls.append(raw.output_identity)
        return processor.function(raw, parameters)

    for name in ("_output_records", "save_raw_output"):
        monkeypatch.setattr(package_module, name, _forbidden_work)
    monkeypatch.setattr(package_module.kernel, "calculate_group_grid_alignment", _forbidden_work)
    repaired = package_module.run_group_grid_alignment_package_from_retained_facts(
        **synthetic_frame_inputs, cache_path=path, output_processor=replace(processor, function=reprocess))
    assert repaired["cache_hit"] is True and repaired["processed_cache_hit"] is False
    assert repaired["processed_output"] == first["processed_output"]
    assert calls == [first["raw_output"].output_identity]
    assert path.read_bytes() == raw_bytes
    monkeypatch.setattr(package_module, "save_processed_output", _forbidden_work)
    restored = package_module.run_group_grid_alignment_package_from_retained_facts(
        **synthetic_frame_inputs, cache_path=path,
        output_processor=replace(processor, function=_forbidden_work))
    assert restored["processed_cache_hit"] is True
    assert restored["processed_output"] == first["processed_output"]


@pytest.mark.parametrize("dependency", ("body", "pca", "raw_budget"))
def test_raw_dependency_changes_invalidate_both_ports(synthetic_frame_inputs, tmp_path, dependency):
    """Changed consumed facts must not reuse either old raw or its descendant processed receipt."""
    path = tmp_path / "raw.json"
    first = package_module.run_group_grid_alignment_package_from_retained_facts(
        **synthetic_frame_inputs, cache_path=path, output_processor=_processor())
    old_processed_path = _processed_path(path, first)
    old_processed_bytes = old_processed_path.read_bytes()
    if dependency == "pca":
        inputs = _changed_pca(synthetic_frame_inputs)
    elif dependency == "raw_budget":
        inputs = {**synthetic_frame_inputs, "integration_max_triangles": 1}
    else:
        group, = synthetic_frame_inputs["groups"]
        inputs = {**synthetic_frame_inputs, "groups": (replace(group, components=(
            {"exterior": ((1, 1), (3, 1), (3, 2), (1, 2)), "holes": ()},)),)}
    changed = package_module.run_group_grid_alignment_package_from_retained_facts(
        **inputs, cache_path=path, output_processor=_processor())
    assert changed["cache_hit"] is changed["processed_cache_hit"] is False
    assert changed["cache_key"] != first["cache_key"]
    assert changed["raw_output"] != first["raw_output"]
    assert changed["processed_output"].error_code is None
    assert changed["processed_output"].processing_identity != first["processed_output"].processing_identity
    assert old_processed_path.read_bytes() == old_processed_bytes
    assert all(source in changed["raw_output"].source_envelopes for source in inputs["axis_envelopes"])


def test_saved_json_preserves_exact_original_pca_and_raw_channel_lineage(synthetic_frame_inputs, tmp_path):
    """Processed readback must bind the saved raw result and its untouched original PCA envelope."""
    path = tmp_path / "raw.json"
    source, = synthetic_frame_inputs["axis_envelopes"]
    result = package_module.run_group_grid_alignment_package_from_retained_facts(
        **synthetic_frame_inputs, cache_path=path, output_processor=_processor())
    raw_payload = json.loads(path.read_text(encoding="utf-8"))["raw_output"]
    original_json = _json_value(source)
    assert original_json in raw_payload["source_envelopes"]
    raw = deserialize_evidence_package_output(raw_payload)
    processed = deserialize_evidence_processed_output(
        json.loads(_processed_path(path, result).read_text(encoding="utf-8")), raw_output=raw)
    assert raw == result["raw_output"] and processed == result["processed_output"]
    assert source in raw.source_envelopes
    raw_records = {record.channel: record for record in raw.outputs}
    assert {record.channel: tuple(ref.channel for ref in record.derived_from) for record in processed.outputs} == {
        "axis_distance_imbalance": ("axis_position_u", "axis_position_v"),
        "paired_direction_deviation": ("direction_coverage", "direction_deviation"),
    }
    for output in processed.outputs:
        for reference in output.derived_from:
            assert (reference.package_id, reference.output_identity, reference.target_identity) == (
                raw.package_id, raw.output_identity, source.target["identity"])
            if reference.channel.startswith("direction_"):
                pca_reference, = (item for item in raw_records[reference.channel].derived_from
                                  if item.channel == "overall_group_axis")
                assert pca_reference.result_identity == source.cache_identity["identity"]
                assert pca_reference.target_identity == source.target["identity"]


def test_processing_errors_are_empty_uncached_and_never_raw_fallback(synthetic_frame_inputs, tmp_path, monkeypatch):
    """Failed processing must preserve reusable raw while every later request retries the transform."""
    path = tmp_path / "raw.json"
    calls = []

    def fail_processing(raw, parameters):
        """Fail the optional transform after recording its real raw input."""
        calls.append(raw.output_identity)
        raise ValueError("controlled processing failure")

    processor = replace(_processor(), function=fail_processing)
    monkeypatch.setattr(package_module, "save_processed_output", _forbidden_work, raising=False)
    first = package_module.run_group_grid_alignment_package_from_retained_facts(
        **synthetic_frame_inputs, cache_path=path, output_processor=processor)
    raw_bytes = path.read_bytes()
    second = package_module.run_group_grid_alignment_package_from_retained_facts(
        **synthetic_frame_inputs, cache_path=path, output_processor=processor)
    for result in (first, second):
        assert result["processed_cache_hit"] is False
        assert result["processed_output"].error_code == "OUTPUT_PROCESSING_FAILED"
        assert result["processed_output"].outputs == ()
        assert result["raw_output"].outputs
    assert second["cache_hit"] is True
    assert calls == [first["raw_output"].output_identity] * 2
    assert path.read_bytes() == raw_bytes
    assert not tuple(tmp_path.glob("processed-*.json"))


@pytest.mark.parametrize("fault", ("missing", "no_path", "corrupt", "stale_contract", "mismatched_sources"))
def test_strict_raw_replay_rejects_miss_before_any_work(synthetic_frame_inputs, tmp_path, monkeypatch, fault):
    """Strict replay must reject absent, invalid, stale and independently mismatched raw receipts."""
    path = tmp_path / "raw.json"
    if fault not in {"missing", "no_path"}:
        inputs = {**synthetic_frame_inputs, "integration_max_triangles": 1} if fault == "stale_contract" else synthetic_frame_inputs
        initial = package_module.run_group_grid_alignment_package_from_retained_facts(**inputs, cache_path=path)
        if fault == "corrupt":
            path.write_bytes(b"{truncated")
        elif fault == "mismatched_sources":
            # A self-consistent receipt is still unusable when independently current sources differ.
            raw = initial["raw_output"]
            sources = tuple(replace(source, provenance={**source.provenance, "saved_only_audit": True})
                            if "overall_group_axis" in source.channel_set else source
                            for source in raw.source_envelopes)
            save_raw_output(path, cache_key=initial["cache_key"], contract=initial["contract"],
                            raw_output=replace(raw, source_envelopes=sources))
            lookup = load_raw_entry(path, cache_key=initial["cache_key"], contract=initial["contract"],
                                    package=package_module.build_group_grid_alignment_evidence_package())
            assert lookup is not None and lookup.raw_output.source_envelopes != raw.source_envelopes
    saved_bytes = path.read_bytes() if path.exists() else None
    for name in ("_output_records", "save_raw_output", "load_processed_entry", "save_processed_output"):
        monkeypatch.setattr(package_module, name, _forbidden_work, raising=False)
    monkeypatch.setattr(package_module.kernel, "calculate_group_grid_alignment", _forbidden_work)
    with pytest.raises(ValueError, match="raw cache hit"):
        package_module.run_group_grid_alignment_package_from_retained_facts(
            **synthetic_frame_inputs, cache_path=None if fault == "no_path" else path,
            output_processor=replace(_processor(), function=_forbidden_work), require_raw_cache_hit=True)
    assert (path.read_bytes() if path.exists() else None) == saved_bytes
    assert not tuple(tmp_path.glob("processed-*.json"))


@pytest.mark.parametrize("has_processed_cache", (False, True))
def test_processing_receives_current_publication_status(
        synthetic_frame_inputs, tmp_path, monkeypatch, has_processed_cache):
    """The package must forward its current lifecycle decision instead of hardcoding fresh."""
    path = tmp_path / "raw.json"
    if has_processed_cache:
        existing = package_module.run_group_grid_alignment_package_from_retained_facts(
            **synthetic_frame_inputs, cache_path=path, output_processor=_processor())
        processed_path = _processed_path(path, existing)
        processed_bytes = processed_path.read_bytes()
    evaluate = package_module.evaluate_evidence_package_freshness

    def current_stale(*, cached_contract, current_contract):
        """Exercise the current-status handoff independently of the ordinary lookup decision."""
        status = evaluate(cached_contract=cached_contract, current_contract=current_contract)
        if cached_contract is current_contract:
            return {**status, "freshness": "stale", "recompute_required": True}
        return status

    monkeypatch.setattr(package_module, "evaluate_evidence_package_freshness", current_stale)
    result = package_module.run_group_grid_alignment_package_from_retained_facts(
        **synthetic_frame_inputs, cache_path=path,
        output_processor=replace(_processor(), function=_forbidden_work))
    assert result["cache_status"]["freshness"] == ("fresh" if has_processed_cache else "unavailable")
    assert result["status"]["freshness"] == result["package_freshness"] == "stale"
    assert result["processed_cache_hit"] is False
    assert result["processed_output"].error_code == "OUTPUT_SOURCE_NOT_FRESH"
    assert result["processed_output"].outputs == ()
    if has_processed_cache:
        assert processed_path.read_bytes() == processed_bytes
    else:
        assert not tuple(tmp_path.glob("processed-*.json"))


def test_strict_raw_replay_also_applies_without_processing(synthetic_frame_inputs, tmp_path, monkeypatch):
    """Raw-only strict callers must reject misses instead of silently entering the producer."""
    monkeypatch.setattr(package_module, "_output_records", _forbidden_work)
    monkeypatch.setattr(package_module, "save_raw_output", _forbidden_work)
    with pytest.raises(ValueError, match="raw cache hit"):
        package_module.run_group_grid_alignment_package_from_retained_facts(
            **synthetic_frame_inputs, cache_path=tmp_path / "absent.json", require_raw_cache_hit=True)
