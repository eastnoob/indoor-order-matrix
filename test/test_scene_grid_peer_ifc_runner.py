"""Verify explicit observed-peer selection and publication-driven runner outputs."""

from dataclasses import replace
import csv
import json
import sys
from xml.etree import ElementTree

from matplotlib import pyplot as plt
from matplotlib.path import Path as PlotPath
import pytest

from features.field_core import (
    EvidenceProcessedOutput, _json_value, deserialize_evidence_package_output,
    serialize_evidence_package_output, serialize_evidence_processed_output,
)
from scripts.design.group_level import run_scene_grid_relation_ifc as runner
from .test_scene_grid_relation_ifc_runner import (
    _forbidden, accepted_position_replay, accepted_replay, retained_runner,
    synthetic_frame_inputs,
)
from .test_scene_grid_relation import _group, _run
from ..features.field_core import serialize_evidence_package_output as serialize_fixture_output
from ..features.group_distance import GroupProjection
from ..features.scene_grid_relation_evidence_package import run_scene_grid_relation_package_from_retained_facts


PEER_SCALE = "grid-observed-peer-centroid-discrepancy/1"


@pytest.fixture
def peer_scene(synthetic_frame_inputs):
    """Publish two versus three real bay anchors with holed and disconnected Bodies."""
    inputs = synthetic_frame_inputs
    provenance = _json_value(inputs["grid"].provenance)
    provenance["world_transform"] = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    axes = tuple(replace(axis, curve_points=((0, axis.curve_points[0][1], 0), (20, axis.curve_points[0][1], 0)))
                 if axis.list_identifier == "UAxes" else axis for axis in inputs["axes"])
    source = next(axis for axis in axes if axis.id == "v10")
    extra = replace(source, id="v20", source_id="source:v20", branch_identifier="v20",
        curve_points=((20, 0, 0), (20, 10, 0)), provenance={**source.provenance, "curve_source_id": "curve:v20"})
    provenance["declared_axes"]["VAxes"].append({"axis_id": "v20", "source_id": "source:v20",
        "list_identifier": "VAxes", "extraction_status": "computed", **extra.provenance})
    inputs = {**inputs, "axes": (*axes, extra),
        "grid": replace(inputs["grid"], axis_refs=(*inputs["grid"].axis_refs, "v20"), provenance=provenance)}
    ring = GroupProjection("a:ring", ({"exterior": ((1, 1), (4, 1), (4, 4), (1, 4)),
        "holes": (((2, 2), (3, 2), (3, 3), (2, 3)),)},), ("a:member",))
    disconnected = replace(_group("b:disconnected", 5, 1), components=(
        *_group("first", 5, 1).components, *_group("second", 7, 1).components))
    _, grid, _ = _run(inputs, (ring, disconnected, _group("c:peer", 11, 3),
        _group("d:peer", 15, 1), _group("e:peer", 18, 7)))
    raw = run_scene_grid_relation_package_from_retained_facts(grid, scene_id="peer-visual-test",
        current_grid_sources=grid["raw_output"].source_envelopes, current_grid_contract=grid["contract"],
        package_planes=inputs["package_planes"])["raw_output"]
    # The runner receives the same authenticated serialization boundary as a saved publication.
    return deserialize_evidence_package_output(serialize_fixture_output(raw))


def _processed_peer(raw):
    """Use the real observed-peer processor and keep all publication identities intact."""
    from features.scene_grid_position_processing import build_scene_grid_position_processor

    processor = build_scene_grid_position_processor(method="peer-bay")
    serialized = serialize_evidence_package_output(raw)
    return EvidenceProcessedOutput(raw.package_id, raw.output_identity, serialized["payload_fingerprint"],
        processor.function_id, processor.version, processor.parameters,
        tuple(processor.function(raw, processor.parameters)), None)


@pytest.mark.parametrize(("method", "process"), (("invalid", False), ("peer-bay", False)))
def test_invalid_peer_selection_rejects_before_output_side_effects(tmp_path, monkeypatch, method, process):
    """Reject unsupported or unprocessed peer requests before touching accepted inputs or output."""
    monkeypatch.setattr(runner, "_accepted_artifacts", _forbidden)
    destination = tmp_path / "uncreated"
    with pytest.raises(ValueError, match="position"):
        runner.run(destination, process_position=process, position_method=method)
    assert not destination.exists()


def test_peer_cli_forwards_only_explicit_nonlegacy_method(monkeypatch, tmp_path):
    """Peer selection is explicit while the legacy CLI call shape remains unchanged."""
    observed = []
    monkeypatch.setattr(runner, "run", lambda path, **kwargs: observed.append((path, kwargs)))
    destination = tmp_path / "new"
    monkeypatch.setattr(sys, "argv", ["runner", "--output", str(destination),
        "--process-position", "--position-method", "peer-bay"])
    runner.main()
    assert observed[-1] == (destination, {"process_position": True,
        "reuse_scene_raw_cache": None, "position_method": "peer-bay"})
    monkeypatch.setattr(sys, "argv", ["runner", "--output", str(destination), "--position-method", "legacy"])
    runner.main()
    assert observed[-1] == (destination, {"process_position": False, "reuse_scene_raw_cache": None})
    monkeypatch.setattr(sys, "argv", ["runner", "--position-method", "invalid"])
    with pytest.raises(SystemExit) as error:
        runner.main()
    assert error.value.code == 2


def test_peer_plot_and_csv_use_real_published_values_and_complete_bodies(peer_scene, monkeypatch, tmp_path):
    """The real mixed publication supplies colors, labels, nulls, formula and peer lineage."""
    from features import grid_position_peer_recurrence as solver

    processed = _processed_peer(peer_scene)
    records = {record.target["id"]: record for record in processed.outputs}
    assert sum(record.observation is not None for record in processed.outputs) == 2
    assert [record.observation for record in processed.outputs if record.observation is not None] == pytest.approx([.1, .05])
    assert all(record.scale.scale_id == PEER_SCALE for record in processed.outputs)
    assert all(record.observation == record.provenance["e_i"] / 2
        for record in processed.outputs if record.observation is not None)
    monkeypatch.setattr(solver, "solve_peer_bay_recurrence", _forbidden)
    before = (serialize_evidence_package_output(peer_scene), serialize_evidence_processed_output(processed))
    fig, metadata = runner._plot_processed_position(peer_scene, processed)
    try:
        fig.canvas.draw()
        ax, panel, caption, colorbar = fig.axes
        patches = {patch.get_gid(): patch for patch in ax.patches}
        assert sum(code == PlotPath.MOVETO for code in patches["position-body-G01"].get_path().codes) == 2
        assert "position-body-G02-component-2" in patches
        assert len(metadata["group_labels"]) == 5 and len(metadata["bay_labels"]) == 2
        assert colorbar.get_ylim() == (0, 1) and metadata["color_scale"] == [0, 1]
        assert metadata["scale_id"] == PEER_SCALE and metadata["normalization"] == "e_i/2"
        for identity, label in metadata["group_labels"].items():
            record = records[identity]
            value = "null" if record.observation is None else f"{record.observation:.9g}"
            assert any(label in text.get_text() and value in text.get_text() for text in panel.texts)
            if record.observation is not None:
                assert patches[f"position-body-{label}"].get_facecolor() == pytest.approx(
                    plt.get_cmap("viridis")(record.observation))
            else:
                assert patches[f"position-body-{label}"].get_hatch() == "xxx"
        description = " ".join(caption.texts[0].get_text().split())
        assert "e_i / 2" in description and "complete injective" in description
        assert "observed subset compatibility" in description and "fixed context" in description
        assert "Crossing" in description and "axis" in description
        assert all(term not in description for term in ("r/N", "allocated equally", "asymptotic ceiling", "l_i"))
        assert "observed-peer" in fig._suptitle.get_text().lower()
        assert "observed-peer" in colorbar.get_ylabel().lower()
    finally:
        plt.close(fig)
    runner._export_processed_position(peer_scene, processed, tmp_path)
    with (tmp_path / "group_centroid_recurrence_discrepancy.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 5 and "l_i" not in rows[0] and "r_over_n" not in rows[0]
    for row in rows:
        record = records[row["group_id"]]
        assert row["value"] == ("" if record.observation is None else str(record.observation))
        assert row["e_i"] == ("" if record.observation is None else str(record.provenance["e_i"]))
        assert json.loads(row["peer_comparison"]) == _json_value(record.provenance["peer_comparison"])
        assert row["scale_id"] == PEER_SCALE and row["processing_identity"] == processed.processing_identity
        assert row["context_fingerprint"] == record.provenance["context_fingerprint"]
        assert json.loads(row["derived_from"]) == _json_value(record.derived_from)
        assert json.loads(row["recipe_versions"]) == _json_value(record.provenance["recipe_versions"])
    ids = [item.get("id") for item in ElementTree.parse(tmp_path / "grid_centroid_recurrence_discrepancy.svg").iter() if item.get("id")]
    assert len(ids) == len(set(ids))
    assert before == (serialize_evidence_package_output(peer_scene), serialize_evidence_processed_output(processed))


def test_peer_replay_selects_processor_and_publishes_actual_method_manifest(accepted_position_replay, monkeypatch, tmp_path):
    """Strict replay selects peer processing once and retains exact accepted raw and direction bytes."""
    from features import scene_grid_position_processing as processing
    from features import scene_grid_relation_evidence_package as scene_package

    _, accepted, source, _ = accepted_position_replay
    original_factory = processing.build_scene_grid_position_processor
    calls = []

    def factory(**kwargs):
        """Observe the explicit method forwarded through the existing factory seam."""
        calls.append(kwargs)
        return original_factory(**kwargs)

    monkeypatch.setattr(processing, "build_scene_grid_position_processor", factory)
    monkeypatch.setattr(scene_package.kernel, "calculate_scene_grid_relation", _forbidden)
    monkeypatch.setattr(scene_package, "save_raw_output", _forbidden)
    monkeypatch.setattr(runner, "_export_relations", lambda *args: {"legacy": "separately tested"})
    destination = tmp_path / "peer-delivery"
    manifest = runner.run(destination, process_position=True, position_method="peer-bay", reuse_scene_raw_cache=source)
    assert calls == [{"method": "peer-bay"}]
    output = manifest["processed_output"]
    assert output["scale_id"] == PEER_SCALE and output["normalization"] == "e_i/2"
    assert output["processor_id"] == "scene_grid_observed_peer_recurrence"
    assert output["processor_version"] == "scene-grid-observed-peer-processing/1"
    assert output["value_range"] == [0, 1]
    assert output["status_counts"] == {"not_evaluated": 37}
    description = json.dumps(output)
    assert all(term not in description for term in ("r_over_n", "r/N", "QP", "asymptotic"))
    assert "observed subset compatibility" in output["measurement_scope"]
    assert "complete injective" in output["numerical_scope"]
    assert "fixed context" in output["applicability"] and "axis" in output["applicability"]
    assert [manifest["lifecycle"][key]["cache_hit"] for key in ("scene_first", "scene_repeat")] == [True, True]
    assert [manifest["lifecycle"][key]["processed_cache_hit"] for key in ("scene_first", "scene_repeat")] == [False, True]
    assert (destination / "scene_raw_cache.json").read_bytes() == source.read_bytes()
    for name in ("frame_raw_cache.json", "grid_direction_deviation.png", "grid_direction_deviation.svg"):
        assert (destination / name).read_bytes() == (accepted / name).read_bytes()
    assert (destination / "accepted_grid_direction_processed.json").read_bytes() == (accepted / "package_processed.json").read_bytes()
