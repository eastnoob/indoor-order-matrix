"""Verify Frame publication/cache on only the unchanged designated IFC facts."""

from __future__ import annotations

from dataclasses import replace
import hashlib
import json
from pathlib import Path

import pytest

from ..features import group_grid_alignment_evidence_package as package_module
from ..features import group_self_description
from ..features.field_core import FieldQuery, deserialize_evidence_package_output, serialize_evidence_package_output
from .test_group_grid_alignment import retained_frame_inputs
from .test_ifc_grid_source_provenance import grid_source


@pytest.fixture(scope="module")
def frame_package_inputs(retained_frame_inputs):
    """Use current package raw sources with the already authenticated real geometry."""
    grid, axes, bundle, _, plane = retained_frame_inputs
    receipt = Path("D:/temp/oa-current-modulation-20261118-d21ae16f/cache/sources/"
        "7687a0ae008ae80daef116503ab85e14ee6ce0192d3508c918ec54e38236a5d3/outputs/"
        "group-axis-potential/combined/raw/2b02484c77d50c94e94b872e515c13b4f6c35ea9656638f9e92fb66b1cbceafd/payload.json")
    if not receipt.is_file():
        pytest.skip("The current authenticated original PCA package receipt is required")
    with receipt.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == "abee922003cf6b37870ff9fc371263e7ff6b760ebb93c7423098e1fc45aac624"
    raw = deserialize_evidence_package_output(json.loads(receipt.read_text(encoding="utf-8"))["raw_output"])
    query = FieldQuery(frame="ifc-world-plan", plane=plane.to_dict(), height_band=None,
        domain_id=None, demand={"projection": "full_height_body_union", "reference_grid_id": grid.id},
        revision="group-grid-alignment-full-body-v1")
    assert {source.target["id"] for source in raw.source_envelopes} == {group.group_id for group in bundle.groups}
    return {"grid": grid, "axes": axes, "groups": bundle.groups, "axis_envelopes": raw.source_envelopes,
        "query": query, "package_planes": (plane,), "source_identity": {
            "original_ifc": {"sha256": "1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077"},
            "body_capture": dict(bundle.source_identity)},
        "reference_provenance": {"selection": "user_confirmed_unique_source_grid_for_this_analysis",
                                 "native_furniture_grid_ownership_claimed": False},
        "body_provenance": {"estimand": "full_height_body_projection_union",
                            "body_and_analysis_are_separate_representations": True},
        "group_completeness": {group.group_id: True for group in bundle.groups},
        "origin_offset": bundle.origin_offset}


def _readings(output):
    """Index published channels without bypassing the package's output function."""
    return {(item.target["id"], item.channel): item for item in output.outputs}


def test_actual_package_preserves_original_sources_and_six_independent_channels(frame_package_inputs, monkeypatch):
    """Each original group keeps its existing PCA and gains only descriptive Frame channels."""
    def forbidden_pca(*args, **kwargs):
        """Fail if package integration attempts to create another group PCA."""
        raise AssertionError("Frame must reuse original whole-group PCA")
    monkeypatch.setattr(group_self_description, "_covariance_axis", forbidden_pca)
    result = package_module.run_group_grid_alignment_package_from_retained_facts(**frame_package_inputs)
    raw = result["raw_output"]
    assert result["processed_output"] is None
    assert len(raw.outputs) == 37 * 6
    assert len(raw.source_envelopes) == 74
    assert {item.channel for item in raw.outputs} == set(package_module.kernel.CHANNELS)
    assert {item.target["kind"] for item in raw.outputs} == {"furniture_group"}
    assert len({item.target["id"] for item in raw.outputs}) == 37
    assert all(source in raw.source_envelopes for source in frame_package_inputs["axis_envelopes"])
    for output in raw.outputs:
        assert output.provenance["descriptive_only"] is True
        assert output.provenance["processing_enabled"] is False
        assert output.scale.normalization_method is None
        assert output.scale.scale_id is None
        assert {ref.channel for ref in output.derived_from} == (
            {package_module.SOURCE_CHANNEL, "overall_group_axis"}
            if output.channel.startswith("direction_") else {package_module.SOURCE_CHANNEL})
    saved = serialize_evidence_package_output(raw)
    assert deserialize_evidence_package_output(saved) == raw
    json.dumps(saved, allow_nan=False)


def test_actual_cache_reuse_skips_kernel_and_changed_inputs_invalidate(frame_package_inputs, tmp_path, monkeypatch):
    """Retain raw reuse and report lifecycle decisions for actual dependency changes."""
    path = tmp_path / "frame_raw.json"
    first = package_module.run_group_grid_alignment_package_from_retained_facts(**frame_package_inputs, cache_path=path)
    assert first["cache_hit"] is False
    assert first["status"]["freshness"] == "fresh"
    with monkeypatch.context() as patch:
        def forbidden_geometry(*args, **kwargs):
            """Fail if a saved complete raw result is needlessly recalculated."""
            raise AssertionError("unchanged Frame cache hit must skip the numerical kernel")
        patch.setattr(package_module.kernel, "calculate_group_grid_alignment", forbidden_geometry)
        second = package_module.run_group_grid_alignment_package_from_retained_facts(**frame_package_inputs, cache_path=path)
        assert second["cache_hit"] and second["raw_output"] == first["raw_output"]
    target_id = frame_package_inputs["groups"][0].group_id
    incomplete = {**frame_package_inputs, "group_completeness": {
        **frame_package_inputs["group_completeness"], target_id: False}}
    changed = package_module.run_group_grid_alignment_package_from_retained_facts(**incomplete, cache_path=path)
    assert not changed["cache_hit"]
    assert changed["contract"]["package_identity"] != first["contract"]["package_identity"]
    assert _readings(changed["raw_output"])[target_id, "bay_overlap"].observation["group_area_m2"] is None
    changed_budget = package_module.run_group_grid_alignment_package_from_retained_facts(**frame_package_inputs,
        integration_max_triangles=package_module.kernel.INTEGRATION_MAX_TRIANGLES + 1, cache_path=path)
    assert not changed_budget["cache_hit"]
    assert changed_budget["contract"]["package_identity"] != first["contract"]["package_identity"]
    changed_reference = package_module.run_group_grid_alignment_package_from_retained_facts(
        **{**frame_package_inputs, "reference_provenance": {
            **frame_package_inputs["reference_provenance"], "selection_revision": "changed"}}, cache_path=path)
    assert not changed_reference["cache_hit"]
    assert changed_reference["contract"]["package_identity"] != first["contract"]["package_identity"]
    target_ids = sorted(group.group_id for group in frame_package_inputs["groups"])
    for result in (first, second, changed, changed_budget, changed_reference):
        assert result["cache_key"] == result["contract"]["package_identity"]
        assert result["status"]["freshness"] == result["package_freshness"] == "fresh"
        assert result["status"]["recompute_required"] is False
        assert result["status"]["reasons"] == result["status"]["affected_targets"] == []
        assert result["processed_output"] is None
    for result in (first, changed, changed_budget, changed_reference):
        assert result["cache_status"]["freshness"] == "unavailable"
        assert result["cache_status"]["recompute_required"] is True
        assert {reason["code"] for reason in result["cache_status"]["reasons"]} == {"package_missing"}
        assert result["cache_status"]["affected_targets"] == target_ids
    assert second["cache_status"]["freshness"] == "fresh"
    assert second["cache_status"]["recompute_required"] is False
    assert second["cache_status"]["reasons"] == second["cache_status"]["affected_targets"] == []


def test_missing_real_pca_retains_independent_area_and_position(frame_package_inputs):
    """One absent original direction does not erase the same group's other observations."""
    first = package_module.run_group_grid_alignment_package_from_retained_facts(**frame_package_inputs)["raw_output"]
    missing = frame_package_inputs["axis_envelopes"][0]
    changed = package_module.run_group_grid_alignment_package_from_retained_facts(**{
        **frame_package_inputs, "axis_envelopes": frame_package_inputs["axis_envelopes"][1:]})["raw_output"]
    baseline, readings = _readings(first), _readings(changed)
    for channel in ("grid_reference", "bay_overlap", "axis_position_u", "axis_position_v"):
        assert readings[missing.target["id"], channel].observation == baseline[missing.target["id"], channel].observation
    for channel in ("direction_coverage", "direction_deviation"):
        assert readings[missing.target["id"], channel].status.value == "not_available"
    assert len(changed.outputs) == 222


def test_plane_disagreement_fails_before_geometry(frame_package_inputs, monkeypatch):
    """A query for another plane cannot be calculated under the selected ancestor plane."""
    def forbidden_geometry(*args, **kwargs):
        """Ensure a rejected context never reaches geometry work."""
        raise AssertionError("inconsistent plane must fail before numerical work")
    monkeypatch.setattr(package_module.kernel, "calculate_group_grid_alignment", forbidden_geometry)
    plane = frame_package_inputs["package_planes"][0]
    changed_plane = replace(plane, revision=plane.revision + 1)
    with pytest.raises(ValueError, match="selected analysis plane"):
        package_module.run_group_grid_alignment_package_from_retained_facts(**{
            **frame_package_inputs, "query": replace(frame_package_inputs["query"], plane=changed_plane.to_dict())})


def test_same_group_id_with_wrong_actual_pca_source_is_rejected_before_cache(frame_package_inputs, monkeypatch):
    """Perturb source metadata only; matching real group IDs cannot authenticate old PCA."""
    source = frame_package_inputs["axis_envelopes"][0]
    changed = replace(source, cache_identity={**dict(source.cache_identity),
        "source_fingerprint": "other-source-revision"})
    def forbidden_lookup(*args, **kwargs):
        """A source mismatch must fail before either cache or geometry work."""
        raise AssertionError("mismatched original PCA source reached cache lookup")
    monkeypatch.setattr(package_module, "load_raw_entry", forbidden_lookup)
    monkeypatch.setattr(package_module.kernel, "calculate_group_grid_alignment", forbidden_lookup)
    with pytest.raises(ValueError, match="PCA source fingerprint"):
        package_module.run_group_grid_alignment_package_from_retained_facts(**{
            **frame_package_inputs, "axis_envelopes": (changed, *frame_package_inputs["axis_envelopes"][1:])},
            cache_path=Path("unused-rejected-source.json"))


def test_actual_pca_member_query_registration_is_required(frame_package_inputs, monkeypatch):
    """Reject mismatched same-source query scope without fabricating scene geometry."""
    source = frame_package_inputs["axis_envelopes"][0]
    changed = replace(source, query=replace(source.query, domain_id="other-analysis-scope"))
    def forbidden_geometry(*args, **kwargs):
        """Reject stale scope before doing geometry work."""
        raise AssertionError("mismatched PCA scope reached geometry")
    monkeypatch.setattr(package_module.kernel, "calculate_group_grid_alignment", forbidden_geometry)
    with pytest.raises(ValueError, match="PCA target/query"):
        package_module.run_group_grid_alignment_package_from_retained_facts(**{
            **frame_package_inputs, "axis_envelopes": (changed, *frame_package_inputs["axis_envelopes"][1:])})


def test_actual_pca_member_binding_mismatch_is_rejected(frame_package_inputs, monkeypatch):
    """A lost real member binding cannot silently produce a current whole-group direction."""
    source = frame_package_inputs["axis_envelopes"][0]
    records = []
    for record in source.value["channels"]:
        if record.channel == "overall_group_axis":
            record = replace(record, observation={**dict(record.observation),
                "member_bindings": record.observation["member_bindings"][1:]})
        records.append(record)
    changed = replace(source, value={"channels": tuple(records)})
    def forbidden_geometry(*args, **kwargs):
        """A Body/PCA membership mismatch must be rejected before geometry work."""
        raise AssertionError("mismatched PCA members reached geometry")
    monkeypatch.setattr(package_module.kernel, "calculate_group_grid_alignment", forbidden_geometry)
    with pytest.raises(ValueError, match="original member bindings"):
        package_module.run_group_grid_alignment_package_from_retained_facts(**{
            **frame_package_inputs, "axis_envelopes": (changed, *frame_package_inputs["axis_envelopes"][1:])})
