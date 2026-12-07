"""Verify raw-only scene replay and a position view drawn from published observations."""

from dataclasses import replace
import csv
import json
import sys
from types import SimpleNamespace
from xml.etree import ElementTree

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.path import Path as PlotPath
import pytest
from shapely.geometry import MultiPolygon, Polygon, box

from features import group_grid_alignment_evidence_package as grid_package
from features import group_self_description
from features.field_core import (
    EvidenceProcessedOutput, _json_value, deserialize_evidence_package_output,
    serialize_evidence_package_output, serialize_evidence_processed_output,
)
from scripts.design.group_level import run_scene_grid_relation_ifc as runner
from .test_group_grid_alignment_package_contract import synthetic_frame_inputs
from .test_group_grid_alignment_runner_contract import retained_runner
from .test_scene_grid_relation import _group, _run
from ..features.field_core import serialize_evidence_package_output as serialize_fixture_output
from ..features.group_distance import GroupProjection
from ..features.scene_grid_relation_evidence_package import run_scene_grid_relation_package_from_retained_facts


@pytest.fixture
def published_scene(synthetic_frame_inputs):
    """Publish a ring, disconnected Body, partial-coverage Body and missing endpoint."""
    ring = Polygon(((1, 1), (4, 1), (4, 4), (1, 4)), holes=(((2, 2), (3, 2), (3, 3), (2, 3)),))
    disconnected = MultiPolygon((box(5, 1, 6, 2), box(7, 1, 8, 2)))
    groups = []
    for identity, geometry in (("a:ring", ring), ("b:disconnected", disconnected), ("c:partial", box(9, 1, 11, 2))):
        parts = (geometry,) if geometry.geom_type == "Polygon" else geometry.geoms
        groups.append(GroupProjection(identity, tuple({"exterior": tuple(part.exterior.coords),
            "holes": tuple(tuple(interior.coords) for interior in part.interiors)} for part in parts), (identity + ":member",)))
    groups.append(GroupProjection("d:missing", None, ("d:member",), status="not_available", explanation="fixture missing Body"))
    relation, grid, _ = _run(synthetic_frame_inputs, tuple(groups))
    raw = run_scene_grid_relation_package_from_retained_facts(grid, scene_id="visual-test", current_grid_sources=grid["raw_output"].source_envelopes,
        current_grid_contract=grid["contract"], package_planes=synthetic_frame_inputs["package_planes"])["raw_output"]
    assert runner._relation(raw) == relation
    return raw


def _forbidden(*args, **kwargs):
    """Detect work that strict receipt reuse or rendering must never perform."""
    raise AssertionError("prohibited Grid/PCA/processing work")


def test_published_view_retains_holes_components_edges_and_explicit_states(published_scene, monkeypatch):
    """A ring hole, disconnected component, null endpoint and partial share remain distinct."""
    monkeypatch.setattr(grid_package.kernel, "calculate_group_grid_alignment", _forbidden)
    monkeypatch.setattr(group_self_description, "_covariance_axis", _forbidden)
    fig, metadata = runner._plot_position(published_scene)
    try:
        fig.canvas.draw()
        ax, rules, shares = fig.axes
        patches = {patch.get_gid(): patch for patch in ax.patches}
        assert sum(code == PlotPath.MOVETO for code in patches["body-G01"].get_path().codes) == 2
        assert "body-G02-component-2" in patches
        assert metadata["drawn_edge_count"] == 3 and metadata["null_edge_count"] == 3
        assert sum(line.get_gid() is not None and line.get_gid().startswith("pair-") for line in ax.lines) == 3
        assert len(metadata["group_labels"]) == 4
        texts = [text.get_text() for text in shares.texts]
        assert any("50.0%" in text and "?" in text for text in texts)
        assert "? whole-Body share unknown" in texts
        assert "C/P/P" in texts and "?/?/?" in texts
        assert any("U1 / U2" in text.get_text() and "V1 / V2" in text.get_text() for text in rules.texts)
        assert any("d1(p), d2(p)" in text.get_text() for text in rules.texts)
        assert metadata["pair_orientation"] == "sorted group_ids[1] minus group_ids[0]"
    finally:
        plt.close(fig)


def test_publication_values_drive_share_labels_and_exports(published_scene, tmp_path):
    """Plotting and exports retain a published share change without deriving replacement measurements."""
    observation = runner._relation(published_scene)
    observation["groups"][0]["grid_channels"]["bay_overlap"]["observation"]["entries"][0]["group_share"] = .375
    changed = replace(published_scene, outputs=(replace(published_scene.outputs[0], observation=observation),))
    fig, original = runner._plot_position(published_scene)
    plt.close(fig)
    fig, current = runner._plot_position(changed)
    try:
        assert any("37.5%" in text.get_text() for text in fig.axes[2].texts)
        assert original["cell_palette"] == current["cell_palette"]
        assert original["group_labels"] == current["group_labels"]
    finally:
        plt.close(fig)
    runner._export_relations(changed, tmp_path)
    local = json.loads((tmp_path / "local_axis_readings.json").read_text("utf-8"))
    assert local[0]["entries"] == observation["groups"][0]["grid_channels"]["axis_position_u"]["observation"]["entries"]
    assert json.loads((tmp_path / "pair_relations.json").read_text("utf-8")) == observation["pairs"]
    with (tmp_path / "pair_relations.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 6 and sum(row["distance_m"] == "" for row in rows) == 3
    ids = [item.get("id") for item in ElementTree.parse(tmp_path / "grid_position_relations.svg").iter() if item.get("id")]
    assert len(ids) == len(set(ids))


def test_pair_drawing_retains_second_minus_first_sign(synthetic_frame_inputs):
    """A separately known 3-4-5 fixture keeps endpoint order in the plotted edge."""
    relation, _, _ = _run(synthetic_frame_inputs, (_group("a", 1, 1), _group("b", 4, 5)))
    output = SimpleNamespace(outputs=(SimpleNamespace(channel="scene_grid_relation", target={"kind": "layout_scene"}, observation=relation),))
    fig, _ = runner._plot_position(output)
    try:
        line, = [line for line in fig.axes[0].lines if line.get_gid() == "pair-0001"]
        assert tuple(line.get_xdata()) == (1.5, 4.5)
        assert tuple(line.get_ydata()) == (1.5, 5.5)
        assert relation["pairs"][0]["delta_xy"] == [3, 4]
    finally:
        plt.close(fig)


@pytest.fixture
def accepted_replay(retained_runner, monkeypatch, tmp_path):
    """Retain an actual synthetic Grid receipt and bind all runner artifact checks to its bytes."""
    inputs = runner.frame.load_frame_inputs()
    accepted = tmp_path / "accepted"
    accepted.mkdir()
    result = runner.frame.run_group_grid_alignment_package_from_retained_facts(**inputs, cache_path=accepted / "frame_raw_cache.json")
    runner.frame._write_json(accepted / "package_raw.json", serialize_evidence_package_output(result["raw_output"]))
    (accepted / "package_processed.json").write_text("{}", encoding="utf-8")
    for suffix in ("png", "svg"):
        (accepted / f"grid_direction_deviation.{suffix}").write_bytes(("retained direction " + suffix).encode())
    hashes = {name: runner.frame._hash(accepted / name) for name in runner.ACCEPTED_HASHES}
    source = runner.frame.source_identity(runner.frame.IFC)
    runner.frame._write_json(accepted / "manifest.json", {"source": source,
        "artifacts": {name: {"sha256": value} for name, value in hashes.items()}})
    monkeypatch.setattr(runner, "ACCEPTED", accepted)
    monkeypatch.setattr(runner, "ACCEPTED_HASHES", hashes)
    return inputs, accepted, result


def test_strict_replay_copies_exact_direction_and_raw_without_grid_pca_or_processing(accepted_replay, monkeypatch, tmp_path):
    """A complete runner uses exact old bytes, scene cold/hit and all 666 canonical pairs."""
    inputs, accepted, upstream = accepted_replay
    loads = []

    def load_once():
        """Return current authenticated facts once, independently of retained raw contents."""
        loads.append(True)
        return inputs

    monkeypatch.setattr(runner.frame, "load_frame_inputs", load_once)
    monkeypatch.setattr(grid_package.kernel, "calculate_group_grid_alignment", _forbidden)
    monkeypatch.setattr(grid_package, "save_raw_output", _forbidden)
    monkeypatch.setattr(grid_package.EvidencePackage, "process_output", _forbidden)
    monkeypatch.setattr(group_self_description, "_covariance_axis", _forbidden)
    monkeypatch.setattr(runner, "_export_relations", lambda *args: {"separate_visual_test": True})
    destination = tmp_path / "delivery"
    manifest = runner.run(destination)
    assert len(loads) == 1
    assert manifest["groups"] == 37 and manifest["pair_count"] == 666
    assert [manifest["lifecycle"][key]["cache_hit"] for key in ("grid_first", "grid_repeat", "scene_first", "scene_repeat")] == [True, True, False, True]
    assert manifest["processed_output"] is None
    for name in ("frame_raw_cache.json", "grid_direction_deviation.png", "grid_direction_deviation.svg"):
        assert (destination / name).read_bytes() == (accepted / name).read_bytes()
    scene = json.loads((destination / "scene_raw.json").read_text("utf-8"))
    assert scene["outputs"][0]["observation"]["upstream_grid_output"] == serialize_evidence_package_output(upstream["raw_output"])
    assert not list(destination.glob("processed-*"))


@pytest.mark.parametrize("name", tuple(runner.ACCEPTED_HASHES))
def test_changed_accepted_artifact_rejects_before_source_loading(accepted_replay, monkeypatch, tmp_path, name):
    """The actual artifact trust boundary rejects tampered receipt or retained views before work."""
    _, accepted, _ = accepted_replay
    with (accepted / name).open("ab") as stream:
        stream.write(b"changed")
    monkeypatch.setattr(runner.frame, "load_frame_inputs", _forbidden)
    with pytest.raises(ValueError, match="accepted artifact hash differs"):
        runner.run(tmp_path / "rejected")
    assert not (tmp_path / "rejected").exists()


def test_changed_current_source_rejects_strict_replay_without_fallback(accepted_replay, monkeypatch, tmp_path):
    """Current Grid facts remain authoritative even when every retained byte is authentic."""
    inputs, _, _ = accepted_replay
    changed = {**inputs, "grid": replace(inputs["grid"], provenance={**inputs["grid"].provenance, "changed": True})}
    monkeypatch.setattr(runner.frame, "load_frame_inputs", lambda: changed)
    monkeypatch.setattr(grid_package.kernel, "calculate_group_grid_alignment", _forbidden)
    monkeypatch.setattr(grid_package, "save_raw_output", _forbidden)
    with pytest.raises(ValueError, match="requires a current raw cache hit"):
        runner.run(tmp_path / "stale")


def test_existing_delivery_directory_is_preserved(tmp_path, monkeypatch):
    """A prior delivery cannot be overwritten even before expensive source authentication."""
    marker = tmp_path / "keep.txt"
    marker.write_text("keep", encoding="utf-8")
    monkeypatch.setattr(runner, "_accepted_artifacts", _forbidden)
    with pytest.raises(FileExistsError):
        runner.run(tmp_path)
    assert marker.read_text("utf-8") == "keep"


def _fake_fit(monkeypatch, costs=None):
    """Keep synthetic runner checks deterministic without running any real37 optimization."""
    from features import grid_position_recurrence as solver

    calls = []

    def solve(points, origins):
        """Return explicit valid scalar provenance for the complete supplied test scope."""
        calls.append((points, origins))
        values = list(costs) if costs is not None else [(index + 1) / (len(points) + 1) for index in range(len(points))]
        assert len(values) == len(points)
        return {"status": "TARGET_REACHED", "profile_l": values, "profile_r": 0.0, "raw_vector": values,
            "algorithm_version": solver.ALGORITHM_VERSION, "numerical_recipe": dict(solver.NUMERICAL_RECIPE),
            "objective": sum(value ** 2 for value in values), "g_upper": 0.0, "primal_residual": 0.0,
            "maximum_raw_error_estimate": 0.0, "runtime_seconds": .001, "lp_calls": 1,
            "observation_count": len(points), "bay_count": len(origins), "active_support": 1,
            "maximum_corrected_support": 1, "maximum_support_with_new_vertex": 1}

    monkeypatch.setattr(solver, "solve_centroid_recurrence", solve)
    return calls


def _processed(raw):
    """Use the real package-owned publication callback and preserve its immutable metadata."""
    from features.scene_grid_position_processing import build_scene_grid_position_processor

    processor = build_scene_grid_position_processor()
    serialized = serialize_evidence_package_output(raw)
    return EvidenceProcessedOutput(raw.package_id, raw.output_identity, serialized["payload_fingerprint"],
        processor.function_id, processor.version, processor.parameters,
        tuple(processor.function(raw, processor.parameters)), None)


@pytest.fixture
def position_scene(synthetic_frame_inputs):
    """Publish holed/disconnected Bodies in one bay and retain a second actual empty bay."""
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
    _, grid, _ = _run(inputs, (ring, disconnected))
    raw = run_scene_grid_relation_package_from_retained_facts(grid, scene_id="position-visual-test",
        current_grid_sources=grid["raw_output"].source_envelopes, current_grid_contract=grid["contract"],
        package_planes=inputs["package_planes"])["raw_output"]
    # Exercise the runner's import namespace through the real publication boundary.
    return deserialize_evidence_package_output(serialize_fixture_output(raw))


def test_published_scalar_drives_fixed_map_csv_and_keeps_complete_geometry(position_scene, monkeypatch, tmp_path):
    """Published values, complete geometry and fixed endpoints survive rendering without scoring."""
    calls = _fake_fit(monkeypatch, (.25, .75))
    processed = _processed(position_scene)
    assert len(calls) == 1
    from features import grid_position_atlas, grid_position_recurrence, scene_grid_relation
    monkeypatch.setattr(grid_position_recurrence, "solve_centroid_recurrence", _forbidden)
    monkeypatch.setattr(grid_position_atlas, "build_position_atlas", _forbidden)
    monkeypatch.setattr(scene_grid_relation, "calculate_scene_grid_relation", _forbidden)
    monkeypatch.setattr(grid_package.kernel, "calculate_group_grid_alignment", _forbidden)
    monkeypatch.setattr(group_self_description, "_covariance_axis", _forbidden)
    before = (serialize_evidence_package_output(position_scene), serialize_evidence_processed_output(processed))
    fig, metadata = runner._plot_processed_position(position_scene, processed)
    try:
        fig.canvas.draw()
        ax, panel, caption, colorbar = fig.axes
        patches = {patch.get_gid(): patch for patch in ax.patches}
        assert sum(code == PlotPath.MOVETO for code in patches["position-body-G01"].get_path().codes) == 2
        assert "position-body-G02-component-2" in patches
        assert {key for key in patches if key.startswith("position-cell-")} == {"position-cell-B01", "position-cell-B02"}
        assert len(metadata["axis_labels"]) == 5 and len(ax.lines) == 5
        assert set(metadata["group_labels"].values()) == {"G01", "G02"}
        assert any("G01" in text.get_text() and "0.2" in text.get_text() for text in panel.texts)
        assert patches["position-body-G01"].get_facecolor() == pytest.approx(plt.get_cmap("viridis")(.2))
        assert colorbar.get_ylim() == (0, 1) and metadata["color_scale"] == [0, 1]
        assert "allocated equally" in caption.texts[0].get_text()
        assert "asymptotic ceiling" in caption.texts[0].get_text()
    finally:
        plt.close(fig)
    changed = replace(processed, outputs=tuple(replace(record, observation=.5,
        provenance={**record.provenance, "l_i": 1.0, "e_i": 1.0,
                    "numerical_diagnostics": {**record.provenance["numerical_diagnostics"], "objective": 2.0}})
        for record in processed.outputs))
    fig, changed_metadata = runner._plot_processed_position(position_scene, changed)
    try:
        assert fig.axes[-1].get_ylim() == (0, 1) and changed_metadata["color_scale"] == [0, 1]
        assert any("0.5" in text.get_text() for text in fig.axes[1].texts)
    finally:
        plt.close(fig)
    runner._export_processed_position(position_scene, processed, tmp_path)
    with (tmp_path / "group_centroid_recurrence_discrepancy.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert [float(row["value"]) for row in rows] == [record.observation for record in processed.outputs]
    assert [float(row["e_i"]) for row in rows] == [.25, .75]
    assert all(row["scale_id"] == "grid-centroid-recurrence-discrepancy/1" for row in rows)
    assert all(row["processing_identity"] == processed.processing_identity for row in rows)
    assert rows[0]["context_fingerprint"] == processed.outputs[0].provenance["context_fingerprint"]
    assert json.loads(rows[0]["derived_from"]) == _json_value(processed.outputs[0].derived_from)
    ids = [item.get("id") for item in ElementTree.parse(tmp_path / "grid_centroid_recurrence_discrepancy.svg").iter() if item.get("id")]
    assert len(ids) == len(set(ids))
    assert before == (serialize_evidence_package_output(position_scene), serialize_evidence_processed_output(processed))


def test_contextual_nulls_keep_every_original_label_body_and_reason(published_scene, monkeypatch, tmp_path):
    """An unavailable context retains all original panel rows, including a missing Body."""
    from features import grid_position_recurrence
    monkeypatch.setattr(grid_position_recurrence, "solve_centroid_recurrence", _forbidden)
    raw = deserialize_evidence_package_output(serialize_fixture_output(published_scene))
    processed = _processed(raw)
    assert all(record.observation is None for record in processed.outputs)
    fig, metadata = runner._plot_processed_position(raw, processed)
    try:
        assert len(metadata["group_labels"]) == 4
        panel = [text.get_text() for text in fig.axes[1].texts]
        assert all(any(f"G{index:02d}" in text and "null" in text and "[R1]" in text for text in panel) for index in range(1, 5))
        patches = {patch.get_gid(): patch for patch in fig.axes[0].patches}
        assert patches["position-body-G01"].get_hatch() == "xxx"
        assert "position-body-G02-component-2" in patches
        assert processed.outputs[0].explanation in " ".join(fig.axes[2].texts[0].get_text().split())
    finally:
        plt.close(fig)
    runner._export_processed_position(raw, processed, tmp_path)
    with (tmp_path / "group_centroid_recurrence_discrepancy.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 4 and all(row["value"] == "" and row["reason"] for row in rows)


def test_invalid_nonempty_body_nulls_render_export_and_keep_valid_body(synthetic_frame_inputs, monkeypatch, tmp_path):
    """An honestly invalid Body keeps all contextual-null rows and every usable Body."""
    from features import grid_position_recurrence, scene_grid_relation_evidence_package as scene_package

    inputs = synthetic_frame_inputs
    provenance = _json_value(inputs["grid"].provenance)
    provenance["world_transform"] = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    inputs = {**inputs, "grid": replace(inputs["grid"], provenance=provenance)}
    invalid = replace(_group("a:invalid", 1, 1), components=({
        "exterior": ((1, 1), (3, 3), (1, 3), (3, 1)), "holes": ()},))
    _, grid, _ = _run(inputs, (invalid, _group("b:valid", 5, 1)))
    scene = run_scene_grid_relation_package_from_retained_facts(grid, scene_id="invalid-body-rendering",
        current_grid_sources=grid["raw_output"].source_envelopes, current_grid_contract=grid["contract"],
        package_planes=inputs["package_planes"])
    raw = deserialize_evidence_package_output(serialize_fixture_output(scene["raw_output"]))
    monkeypatch.setattr(grid_position_recurrence, "solve_centroid_recurrence", _forbidden)
    processed = _processed(raw)
    reason = "complete_original_body_and_centroid_anchor_are_required:a:invalid"
    assert all(record.status.value == "not_available" and record.observation is None
               and record.explanation == reason for record in processed.outputs)
    before = (serialize_evidence_package_output(raw), serialize_evidence_processed_output(processed))
    for module, name in ((scene_package.kernel, "calculate_scene_grid_relation"),
                         (grid_package.kernel, "calculate_group_grid_alignment"),
                         (group_self_description, "_covariance_axis")):
        monkeypatch.setattr(module, name, _forbidden)
    fig, metadata = runner._plot_processed_position(raw, processed)
    try:
        fig.canvas.draw()
        assert metadata["group_labels"] == {"a:invalid": "G01", "b:valid": "G02"}
        patches = {patch.get_gid(): patch for patch in fig.axes[0].patches}
        assert "position-body-G01" not in patches
        assert patches["position-body-G02"].get_hatch() == "xxx"
        panel = [text.get_text() for text in fig.axes[1].texts]
        assert all(any(label in text and "null" in text and "[R1]" in text for text in panel)
                   for label in ("G01", "G02"))
        assert reason in " ".join(fig.axes[2].texts[0].get_text().split())
    finally:
        plt.close(fig)
    runner._export_processed_position(raw, processed, tmp_path)
    assert all((tmp_path / f"grid_centroid_recurrence_discrepancy.{suffix}").is_file()
               for suffix in ("png", "svg"))
    with (tmp_path / "group_centroid_recurrence_discrepancy.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert [row["group_id"] for row in rows] == ["a:invalid", "b:valid"]
    assert all(row["value"] == "" and row["status"] == "not_available" and row["reason"] == reason for row in rows)
    assert before == (serialize_evidence_package_output(raw), serialize_evidence_processed_output(processed))


@pytest.fixture
def accepted_position_replay(accepted_replay, monkeypatch):
    """Extend only local source placement, then retain authentic Grid and scene receipts."""
    from features import scene_grid_relation_evidence_package as scene_package

    inputs, accepted, _ = accepted_replay
    provenance = _json_value(inputs["grid"].provenance)
    provenance["world_transform"] = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    inputs = {**inputs, "grid": replace(inputs["grid"], provenance=provenance)}
    monkeypatch.setattr(runner.frame, "load_frame_inputs", lambda: inputs)
    grid = runner.frame.run_group_grid_alignment_package_from_retained_facts(**inputs, cache_path=accepted / "frame_raw_cache.json")
    runner.frame._write_json(accepted / "package_raw.json", serialize_evidence_package_output(grid["raw_output"]))
    hashes = {name: runner.frame._hash(accepted / name) for name in runner.ACCEPTED_HASHES}
    runner.frame._write_json(accepted / "manifest.json", {"source": runner.frame.source_identity(runner.frame.IFC),
        "artifacts": {name: {"sha256": digest} for name, digest in hashes.items()}})
    monkeypatch.setattr(runner, "ACCEPTED_HASHES", hashes)
    path = accepted / "scene_raw_cache.json"
    scene = scene_package.run_scene_grid_relation_package_from_retained_facts(grid, scene_id="designated-ifc-furniture-layout",
        current_grid_sources=grid["raw_output"].source_envelopes, current_grid_contract=grid["contract"],
        package_planes=inputs["package_planes"], cache_path=path)
    return inputs, accepted, path, scene


def test_strict_scene_replay_processes_once_then_reuses_exact_publications(accepted_position_replay, monkeypatch, tmp_path):
    """Synthetic37 uses strict scene hits and only one actual processing/save callback."""
    from features import grid_position_recurrence, scene_grid_relation_evidence_package as scene_package

    _, accepted, source, scene = accepted_position_replay
    raw_bytes = source.read_bytes()
    solves = _fake_fit(monkeypatch)
    original_run, original_save = runner.run_scene_grid_relation_package_from_retained_facts, scene_package.save_processed_output
    saves = []

    def save_once(*args, **kwargs):
        """Observe exactly one first-publication processed save."""
        saves.append(True)
        return original_save(*args, **kwargs)

    def scene_call(**kwargs):
        """Forbid processing and writes immediately after the first scene publication."""
        result = original_run(**kwargs)
        monkeypatch.setattr(grid_position_recurrence, "solve_centroid_recurrence", _forbidden)
        monkeypatch.setattr(scene_package.EvidencePackage, "process_output", _forbidden)
        monkeypatch.setattr(scene_package, "save_processed_output", _forbidden)
        return result

    monkeypatch.setattr(scene_package, "save_processed_output", save_once)
    monkeypatch.setattr(runner, "run_scene_grid_relation_package_from_retained_facts", scene_call)
    monkeypatch.setattr(scene_package.kernel, "calculate_scene_grid_relation", _forbidden)
    monkeypatch.setattr(scene_package, "save_raw_output", _forbidden)
    monkeypatch.setattr(scene_package.EvidencePackage, "evaluate", _forbidden)
    monkeypatch.setattr(grid_package.kernel, "calculate_group_grid_alignment", _forbidden)
    monkeypatch.setattr(grid_package, "save_raw_output", _forbidden)
    monkeypatch.setattr(group_self_description, "_covariance_axis", _forbidden)
    monkeypatch.setattr(runner, "_export_relations", lambda *args: {"legacy": "separately tested"})
    destination = tmp_path / "processed-delivery"
    manifest = runner.run(destination, process_position=True, reuse_scene_raw_cache=source)
    assert len(solves) == len(saves) == 1
    assert manifest["processed_output"]["status_counts"] == {"computed": 37}
    assert len(manifest["group_members"]) == 37
    assert sum(len(item["member_ids"]) for item in manifest["group_members"]) == 95
    assert [manifest["lifecycle"][key]["cache_hit"] for key in ("scene_first", "scene_repeat")] == [True, True]
    assert [manifest["lifecycle"][key]["processed_cache_hit"] for key in ("scene_first", "scene_repeat")] == [False, True]
    assert "space_grid_position_association" not in manifest
    assert manifest["processed_output"]["scale_id"] == "grid-centroid-recurrence-discrepancy/1"
    assert manifest["user_visual_review"] == "pending"
    assert (destination / "scene_raw_cache.json").read_bytes() == source.read_bytes() == raw_bytes
    assert json.loads((destination / "scene_raw.json").read_text("utf-8")) == serialize_evidence_package_output(scene["raw_output"])
    for name in ("grid_direction_deviation.png", "grid_direction_deviation.svg"):
        assert (destination / name).read_bytes() == (accepted / name).read_bytes()
    assert (destination / "accepted_grid_direction_processed.json").read_bytes() == (accepted / "package_processed.json").read_bytes()
    assert json.loads((destination / "scene_processed.json").read_text("utf-8"))["processing_identity"] == manifest["processed_output"]["processing_identity"]
    assert manifest["artifacts"]["accepted_grid_direction_processed.json"]["sha256"] == runner.ACCEPTED_HASHES["package_processed.json"]


@pytest.mark.parametrize("fault", ("corrupt", "current_scene"))
def test_strict_bad_scene_receipt_rejects_before_kernel_save_or_processing(accepted_position_replay, monkeypatch, tmp_path, fault):
    """A rejected explicit scene receipt never falls back to raw calculation or a score."""
    from features import grid_position_recurrence, scene_grid_relation_evidence_package as scene_package

    _, _, source, _ = accepted_position_replay
    if fault == "corrupt":
        source.write_text("not a receipt", encoding="utf-8")
    else:
        receipt = json.loads(source.read_text("utf-8"))
        receipt["cache_key"] = "another-current-scene"
        source.write_text(json.dumps(receipt), encoding="utf-8")
    source_bytes = source.read_bytes()
    for module, attribute in ((scene_package.kernel, "calculate_scene_grid_relation"), (scene_package, "save_raw_output"),
            (scene_package, "save_processed_output"), (scene_package.EvidencePackage, "evaluate"),
            (scene_package.EvidencePackage, "process_output"), (grid_package.kernel, "calculate_group_grid_alignment"),
            (grid_package, "save_raw_output"), (grid_position_recurrence, "solve_centroid_recurrence")):
        monkeypatch.setattr(module, attribute, _forbidden)
    destination = tmp_path / "rejected-scene"
    with pytest.raises(ValueError, match="requires a current raw cache hit"):
        runner.run(destination, process_position=True, reuse_scene_raw_cache=source)
    assert source.read_bytes() == source_bytes
    assert not list(destination.glob("processed-*"))
    assert not (destination / "scene_processed.json").exists()


def test_scene_receipt_reuse_without_processing_keeps_raw_only_metadata(accepted_position_replay, monkeypatch, tmp_path):
    """Explicit raw replay is independent of the optional position processor."""
    from features import scene_grid_position_processing, scene_grid_relation_evidence_package as scene_package

    _, _, source, _ = accepted_position_replay
    monkeypatch.setattr(scene_grid_position_processing, "build_scene_grid_position_processor", _forbidden)
    monkeypatch.setattr(scene_package.EvidencePackage, "process_output", _forbidden)
    monkeypatch.setattr(scene_package.kernel, "calculate_scene_grid_relation", _forbidden)
    monkeypatch.setattr(scene_package, "save_raw_output", _forbidden)
    monkeypatch.setattr(runner, "_export_relations", lambda *args: {"legacy": "separately tested"})
    destination = tmp_path / "raw-replay"
    manifest = runner.run(destination, reuse_scene_raw_cache=source)
    assert manifest["processed_output"] is None and "space_grid_position_association" in manifest
    assert [manifest["lifecycle"][key]["cache_hit"] for key in ("scene_first", "scene_repeat")] == [True, True]
    assert not list(destination.glob("processed-*"))
    assert not (destination / "scene_processed.json").exists()


def test_cli_passes_only_explicit_position_and_scene_replay_options(monkeypatch, tmp_path):
    """The two CLI flags reach the narrow runner interface with no implicit processing."""
    observed = []
    monkeypatch.setattr(runner, "run", lambda path, **kwargs: observed.append((path, kwargs)))
    source, destination = tmp_path / "source.json", tmp_path / "new"
    monkeypatch.setattr(sys, "argv", ["runner", "--output", str(destination), "--process-position", "--reuse-scene-raw-cache", str(source)])
    runner.main()
    assert observed == [(destination, {"process_position": True, "reuse_scene_raw_cache": source})]
    monkeypatch.setattr(sys, "argv", ["runner", "--output", str(destination)])
    runner.main()
    assert observed[-1] == (destination, {"process_position": False, "reuse_scene_raw_cache": None})
