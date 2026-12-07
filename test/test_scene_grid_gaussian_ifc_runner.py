"""Verify explicit rooted Gaussian rendering, export and authenticated strict replay."""

import csv
from dataclasses import replace
import json
import sys
from xml.etree import ElementTree

from matplotlib import pyplot as plt
from matplotlib.path import Path as PlotPath
import pytest

from features.field_core import (
    EvidenceProcessedOutput, _json_value, serialize_evidence_package_output,
    serialize_evidence_processed_output,
)
from scripts.design.group_level import run_scene_grid_relation_ifc as runner
from .test_scene_grid_peer_ifc_runner import peer_scene
from .test_scene_grid_relation_ifc_runner import (
    _forbidden, accepted_position_replay, accepted_replay, retained_runner,
    synthetic_frame_inputs,
)


def _processed_gaussian(raw):
    """Process the actual authenticated package rather than constructing display-only records."""
    from features.scene_grid_position_processing import build_scene_grid_position_processor

    processor = build_scene_grid_position_processor(method="rooted-gaussian")
    serialized = serialize_evidence_package_output(raw)
    return EvidenceProcessedOutput(raw.package_id, raw.output_identity, serialized["payload_fingerprint"],
        processor.function_id, processor.version, processor.parameters,
        tuple(processor.function(raw, processor.parameters)), None)


def test_gaussian_selection_requires_processing_before_output_side_effects(tmp_path, monkeypatch):
    """Reject an unprocessed opt-in before source access or output creation."""
    monkeypatch.setattr(runner, "_accepted_artifacts", _forbidden)
    destination = tmp_path / "uncreated"
    with pytest.raises(ValueError, match="rooted-gaussian.*requires --process-position"):
        runner.run(destination, position_method="rooted-gaussian")
    assert not destination.exists()


def test_gaussian_cli_forwards_explicit_method(monkeypatch, tmp_path):
    """The CLI passes the opt-in through the established runner entry point."""
    observed = []
    monkeypatch.setattr(runner, "run", lambda path, **kwargs: observed.append((path, kwargs)))
    destination = tmp_path / "new"
    monkeypatch.setattr(sys, "argv", ["runner", "--output", str(destination),
        "--process-position", "--position-method", "rooted-gaussian"])
    runner.main()
    assert observed == [(destination, {"process_position": True,
        "reuse_scene_raw_cache": None, "position_method": "rooted-gaussian"})]


def test_gaussian_plot_and_csv_retain_complete_bodies_and_published_values(peer_scene, tmp_path):
    """Real processing owns all colors and provenance while ring holes and components remain drawn."""
    from features.scene_grid_gaussian_position_processing import SCALE_ID

    processed = _processed_gaussian(peer_scene)
    records = {record.target["id"]: record for record in processed.outputs}
    assert all(record.observation is not None and record.scale.scale_id == SCALE_ID
        for record in processed.outputs)
    before = (serialize_evidence_package_output(peer_scene), serialize_evidence_processed_output(processed))
    fig, metadata = runner._plot_processed_position(peer_scene, processed)
    try:
        fig.canvas.draw()
        ax, panel, caption, colorbar = fig.axes
        patches = {patch.get_gid(): patch for patch in ax.patches}
        assert sum(code == PlotPath.MOVETO for code in patches["position-body-G01"].get_path().codes) == 2
        assert "position-body-G02-component-2" in patches
        assert colorbar.get_ylim() == (0, 1) and metadata["color_scale"] == [0, 1]
        assert len(metadata["group_labels"]) == 5 and len(metadata["bay_labels"]) == 2
        assert metadata["scale_id"] == SCALE_ID
        assert metadata["normalization"] == runner._GAUSSIAN_NORMALIZATION
        for identity, label in metadata["group_labels"].items():
            record = records[identity]
            assert metadata["values"][identity] == record.observation
            assert patches[f"position-body-{label}"].get_facecolor() == pytest.approx(
                plt.get_cmap("viridis")(record.observation))
            assert any(label in text.get_text() and f"{record.observation:.9g}" in text.get_text()
                for text in panel.texts)
        description = " ".join(caption.texts[0].get_text().split())
        assert "both self norms" in description and "multiplicities" in description
        assert "nonzero Grid translations" in description and "Internal-axis crossings" in description
        assert "sigma=.25" in description and "nearest observed recurrence" in description
        assert "h=1,.5,.25,.125" in description and "third original root" in description
        assert "min_j,h" in metadata["normalization"]
        assert all(term not in description for term in ("e_i / 2", "r/N", "l_i", "injective", "asymptotic"))
        assert "Gaussian" in fig._suptitle.get_text() and "Gaussian" in colorbar.get_ylabel()
    finally:
        plt.close(fig)
    runner._export_processed_position(peer_scene, processed, tmp_path)
    with (tmp_path / "group_centroid_recurrence_discrepancy.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 5
    assert all(column not in rows[0] for column in ("l_i", "r_over_n", "e_i", "peer_comparison"))
    for row in rows:
        record = records[row["group_id"]]
        assert row["value"] == str(record.observation)
        assert json.loads(row["gaussian_comparison"]) == _json_value(record.provenance["gaussian_comparison"])
        assert row["scale_id"] == SCALE_ID and row["processing_identity"] == processed.processing_identity
        assert row["context_fingerprint"] == record.provenance["context_fingerprint"]
        assert json.loads(row["derived_from"]) == _json_value(record.derived_from)
        assert json.loads(row["recipe_versions"]) == _json_value(record.provenance["recipe_versions"])
    ids = [item.get("id") for item in ElementTree.parse(tmp_path / "grid_centroid_recurrence_discrepancy.svg").iter()
        if item.get("id")]
    assert len(ids) == len(set(ids))
    assert before == (serialize_evidence_package_output(peer_scene), serialize_evidence_processed_output(processed))


@pytest.mark.parametrize("supported", (False, True))
def test_gaussian_replay_preserves_raw_direction_and_miss_hit_lifecycle(accepted_position_replay, monkeypatch, tmp_path, supported):
    """Strict synthetic37 reuses accepted raw and D while publication runs only once."""
    from features import scene_grid_position_processing as processing
    from features import scene_grid_relation_evidence_package as scene_package
    from features.scene_grid_gaussian_position_processing import SCALE_ID

    inputs, accepted, source, _ = accepted_position_replay
    if supported:
        # A second real source cell enables comparison without altering original group or member facts.
        origin = next(axis for axis in inputs["axes"] if axis.id == "v0")
        middle = replace(origin, id="v5", source_id="source:v5", branch_identifier="v5",
            curve_points=((5, 0, 0), (5, 10, 0)),
            provenance={**origin.provenance, "curve_source_id": "curve:v5"})
        provenance = _json_value(inputs["grid"].provenance)
        provenance["declared_axes"]["VAxes"].append({"axis_id": "v5", "source_id": "source:v5",
            "list_identifier": "VAxes", "extraction_status": "computed", **middle.provenance})
        inputs = {**inputs, "axes": (*inputs["axes"], middle),
            "grid": replace(inputs["grid"], axis_refs=(*inputs["grid"].axis_refs, "v5"), provenance=provenance)}
        monkeypatch.setattr(runner.frame, "load_frame_inputs", lambda: inputs)
        grid = runner.frame.run_group_grid_alignment_package_from_retained_facts(**inputs, cache_path=accepted / "frame_raw_cache.json")
        runner.frame._write_json(accepted / "package_raw.json", serialize_evidence_package_output(grid["raw_output"]))
        hashes = {name: runner.frame._hash(accepted / name) for name in runner.ACCEPTED_HASHES}
        runner.frame._write_json(accepted / "manifest.json", {"source": runner.frame.source_identity(runner.frame.IFC),
            "artifacts": {name: {"sha256": digest} for name, digest in hashes.items()}})
        monkeypatch.setattr(runner, "ACCEPTED_HASHES", hashes)
        scene_package.run_scene_grid_relation_package_from_retained_facts(grid, scene_id="designated-ifc-furniture-layout",
            current_grid_sources=grid["raw_output"].source_envelopes, current_grid_contract=grid["contract"],
            package_planes=inputs["package_planes"], cache_path=source)
    factory = processing.build_scene_grid_position_processor
    original_run, original_save = runner.run_scene_grid_relation_package_from_retained_facts, scene_package.save_processed_output
    selections, saves = [], []

    def select(**kwargs):
        """Observe the explicit method without replacing the package implementation."""
        selections.append(kwargs)
        return factory(**kwargs)

    def save_once(*args, **kwargs):
        """Count the one fresh processed publication before warm readback."""
        saves.append(True)
        return original_save(*args, **kwargs)

    def scene_call(**kwargs):
        """The warm cache may validate Gaussian facts but cannot process or save again."""
        result = original_run(**kwargs)
        monkeypatch.setattr(scene_package.EvidencePackage, "process_output", _forbidden)
        monkeypatch.setattr(scene_package, "save_processed_output", _forbidden)
        return result

    monkeypatch.setattr(processing, "build_scene_grid_position_processor", select)
    monkeypatch.setattr(scene_package, "save_processed_output", save_once)
    monkeypatch.setattr(runner, "run_scene_grid_relation_package_from_retained_facts", scene_call)
    monkeypatch.setattr(scene_package.kernel, "calculate_scene_grid_relation", _forbidden)
    monkeypatch.setattr(scene_package, "save_raw_output", _forbidden)
    monkeypatch.setattr(scene_package.EvidencePackage, "evaluate", _forbidden)
    monkeypatch.setattr(runner, "_export_relations", lambda *args: {"legacy": "separately tested"})
    destination = tmp_path / "gaussian-delivery"
    manifest = runner.run(destination, process_position=True, position_method="rooted-gaussian", reuse_scene_raw_cache=source)
    assert selections == [{"method": "rooted-gaussian"}] and len(saves) == 1
    output = manifest["processed_output"]
    assert output["scale_id"] == SCALE_ID and output["normalization"] == runner._GAUSSIAN_NORMALIZATION
    assert output["value_range"] == [0, 1]
    assert output["status_counts"] == ({"computed": 37} if supported else {"not_available": 37})
    description = json.dumps(output)
    assert all(term not in description for term in ("r_over_n", "r/N", "e_i/2", "injective", "asymptotic"))
    assert "nearest observed" in output["measurement_scope"] and "both Gaussian self norms" in output["numerical_scope"]
    assert "Internal-axis crossings" in output["applicability"]
    assert "distinct third original root" in output["applicability"]
    assert manifest["groups"] == 37 and manifest["pair_count"] == 666
    assert sum(len(item["member_ids"]) for item in manifest["group_members"]) == 95
    assert [manifest["lifecycle"][key]["cache_hit"] for key in ("scene_first", "scene_repeat")] == [True, True]
    assert [manifest["lifecycle"][key]["processed_cache_hit"] for key in ("scene_first", "scene_repeat")] == [False, True]
    assert (destination / "scene_raw_cache.json").read_bytes() == source.read_bytes()
    for name in ("frame_raw_cache.json", "grid_direction_deviation.png", "grid_direction_deviation.svg"):
        assert (destination / name).read_bytes() == (accepted / name).read_bytes()
    assert (destination / "accepted_grid_direction_processed.json").read_bytes() == (accepted / "package_processed.json").read_bytes()
    assert manifest["processed_visual"]["scale_id"] == SCALE_ID
    assert manifest["processed_visual"]["color_scale"] == [0, 1]
    assert len(manifest["processed_visual"]["null_reasons"]) == (0 if supported else 1)
    with (destination / "group_centroid_recurrence_discrepancy.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 37
    for row in rows:
        record = output["group_diagnostics"][row["group_id"]]
        assert row["value"] == (str(record["value"]) if supported else "")
        assert row["status"] == ("computed" if supported else "not_available")
        assert json.loads(row["gaussian_comparison"]) == record["provenance"]["gaussian_comparison"]
