"""Render actual package summaries with their original whole, covered and null Bodies."""

from dataclasses import replace
import csv
from xml.etree import ElementTree

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.colors import to_rgba
from matplotlib.path import Path as PlotPath
import pytest
from shapely.geometry import MultiPolygon, Polygon, box

from ..features import group_grid_alignment_evidence_package as package
from ..features.field_core import build_field_result_cache_identity
from ..features.group_grid_alignment_processing import build_group_grid_alignment_processor
from scripts.design.group_level import run_group_grid_alignment_ifc as runner
from .test_group_grid_alignment_package_contract import synthetic_frame_inputs


@pytest.fixture
def rendered_inputs(synthetic_frame_inputs):
    """Run real publication and processing for a ring, crossed boundary and outside Body."""
    inputs = synthetic_frame_inputs
    original_group, = inputs["groups"]
    original_source, = inputs["axis_envelopes"]
    geometries = {
        "group:ring": Polygon(((1, 1), (3, 1), (3, 3), (1, 3)),
                              holes=(((1.5, 1.5), (2.5, 1.5), (2.5, 2.5), (1.5, 2.5)),)),
        "group:partial": box(9, 1, 11, 3),
        "group:null": box(12, 1, 13, 2),
    }
    groups, sources = [], []
    for group_id, geometry in geometries.items():
        target = {"kind": "furniture_group", "id": group_id, "identity": group_id}
        groups.append(replace(original_group, group_id=group_id, components=({
            "exterior": tuple(geometry.exterior.coords),
            "holes": tuple(tuple(ring.coords) for ring in geometry.interiors)},)))
        identity = build_field_result_cache_identity(target=target, query=original_source.query,
            channel_declarations=({"channel": "overall_group_axis"},),
            input_fingerprint="same-original-source", source_fingerprint="same-original-source",
            recipe_fingerprint="original-PCA", algorithm_version="fixture/1", schema_version="fixture/1")
        sources.append(replace(original_source, target=target,
            source_ids=(group_id, *original_group.source_refs), cache_identity=identity))
    inputs = {**inputs, "groups": tuple(groups), "axis_envelopes": tuple(sources),
              "group_completeness": {group_id: True for group_id in geometries}}
    result = package.run_group_grid_alignment_package_from_retained_facts(**inputs,
        output_processor=build_group_grid_alignment_processor(integration_max_triangles=128))
    assert result["processed_output"].error_code is None
    return inputs, result["raw_output"], result["processed_output"]


def test_actual_figures_keep_fixed_scale_scope_holes_axes_and_every_target(rendered_inputs):
    """A real colored canvas must distinguish covered/null scope and retain the ring hole."""
    inputs, raw, processed = rendered_inputs
    figures, limits = [], []
    try:
        for channel in ("axis_distance_imbalance", "paired_direction_deviation"):
            fig, ax = runner._plot_processed_channel(inputs, raw, processed, channel)
            figures.append(fig)
            fig.canvas.draw()
            limits.append((ax.get_xlim(), ax.get_ylim()))
            colorbar = fig.axes[1]._colorbar
            assert (colorbar.norm.vmin, colorbar.norm.vmax) == (0, 1)
            assert "larger" in colorbar.ax.get_ylabel().lower()
            assert {text.get_text() for text in ax.texts} >= {"G01", "G02", "G03"}
            patches = {patch.get_gid(): patch for patch in ax.patches}
            assert set(patches) == {group.group_id for group in inputs["groups"]}
            assert patches["group:partial"].get_hatch() == "///"
            assert patches["group:null"].get_hatch() == "xxx"
            assert patches["group:null"].get_facecolor() == to_rgba("#e5e7eb")
            assert patches["group:ring"].get_hatch() is None
            assert list(patches["group:ring"].get_path().codes).count(PlotPath.MOVETO) == 2
            pixel_x, pixel_y = map(round, ax.transData.transform((2.2, 2.2)))
            canvas = fig.canvas.buffer_rgba()
            assert all(canvas[canvas.shape[0] - pixel_y, pixel_x, component] > 240 for component in range(3))
            finite = [tuple(line.get_xdata()) for line in ax.lines]
            assert sorted(finite) == sorted(((0, 10), (0, 10), (0, 0), (10, 10)))
            assert ax.get_xlim()[1] > 13 and ax.get_ylim()[1] > 10
        assert limits[0] == limits[1]
    finally:
        for figure in figures:
            plt.close(figure)


def test_processed_export_contains_two_views_and_exact_scalar_csv(rendered_inputs, tmp_path):
    """The export must save two actual views and every value/status/raw address without rounding."""
    inputs, raw, processed = rendered_inputs
    visual = runner.visualize_processed_frame(inputs, raw, processed, tmp_path)
    expected = {"grid_position_imbalance.png", "grid_position_imbalance.svg",
                "grid_direction_deviation.png", "grid_direction_deviation.svg",
                "group_processed_readings.csv"}
    assert {path.name for path in tmp_path.iterdir()} == expected
    assert all((tmp_path / name).stat().st_size > 100 for name in expected)
    assert len(visual["group_labels"]) == 3
    with (tmp_path / "group_processed_readings.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = {(row["group_id"], row["channel"]): row for row in csv.DictReader(stream)}
    assert len(rows) == 6
    for record in processed.outputs:
        row = rows[record.target["id"], record.channel]
        assert row["status"] == record.status.value
        assert row["scope"] == record.provenance["scope"]
        assert row["raw_output_identity"] == raw.output_identity
        assert row["processing_identity"] == processed.processing_identity
        assert row["scale_id"] == record.scale.scale_id
        assert row["units"] == "dimensionless"
        assert (row["value"] == "" if record.observation is None else float(row["value"]) == record.observation)


def test_disconnected_body_components_have_unique_svg_ids(tmp_path):
    """Real SVG components keep the original group prefix without duplicate XML IDs."""
    body = MultiPolygon((box(0, 0, 1, 1), box(2, 0, 3, 1)))
    fig, (ax, legacy_ax) = plt.subplots(1, 2)
    try:
        runner._draw_area(ax, body, facecolor="blue", edgecolor="black", gid="group:disconnected")
        runner._draw_area(legacy_ax, body, facecolor="gray", edgecolor="black")
        path = tmp_path / "disconnected.svg"
        fig.savefig(path)
        ids = [node.attrib["id"] for node in ElementTree.parse(path).iter() if "id" in node.attrib]
        assert len(ids) == len(set(ids))
        group_ids = [identity for identity in ids if identity.startswith("group:disconnected")]
        assert len(group_ids) == 2 and "group:disconnected" in group_ids
        assert all(patch.get_gid() is None for patch in legacy_ax.patches)
    finally:
        plt.close(fig)

