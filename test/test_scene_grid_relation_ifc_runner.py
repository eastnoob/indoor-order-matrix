"""Verify raw-only scene replay and a position view drawn from published observations."""

from dataclasses import replace
import csv
import json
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
from features.field_core import serialize_evidence_package_output
from scripts.design.group_level import run_scene_grid_relation_ifc as runner
from .test_group_grid_alignment_package_contract import synthetic_frame_inputs
from .test_group_grid_alignment_runner_contract import retained_runner
from .test_scene_grid_relation import _group, _run
from ..features.group_distance import GroupProjection
from ..features.scene_grid_relation_evidence_package import run_scene_grid_relation_package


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
    raw = run_scene_grid_relation_package(grid, scene_id="visual-test", current_grid_sources=grid["raw_output"].source_envelopes,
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
    result = runner.frame.run_group_grid_alignment_package(**inputs, cache_path=accepted / "frame_raw_cache.json")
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
