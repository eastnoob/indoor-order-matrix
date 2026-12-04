"""Show retained real Body direction estimates in the common metric frame.

This renderer consumes a separately recorded production replay. It does not
extract IFC, infer direction, qualify current consent or calculate layout scores.
"""

from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import patheffects, pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import numpy as np
from shapely.geometry import shape

from .render_group_local_trend_real_summary import _font, _place_labels, _polygon_patch


SCHEMA = "retained-wall-direction-replay/1"
VERSION = "wall-direction-body-replay-view/1"
ESTIMATED_KIND = "estimated_surface_pca_wall_longitudinal_axis"
COLORS = {"exact": "#24669a", "estimated": "#dc711b", "unavailable": "#b22f42", "excluded": "#a9b2bb"}


def _bytes(value):
    """Serialize small manifests deterministically while retaining Chinese labels."""
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def _state(wall):
    """Separate direction acquisition from domain admission and support status."""
    carriers = wall["after_fact"]["carriers"]
    if not carriers:
        return "unavailable"
    return "estimated" if any(item["kind"] == ESTIMATED_KIND for item in carriers) else "exact"


def _validate(report):
    """Refuse malformed drawing inputs rather than substituting approximate geometry."""
    if report.get("schema") != SCHEMA:
        raise ValueError("unsupported retained wall direction replay schema")
    seen = set()
    for wall in report["walls"]:
        if wall["wall_id"] in seen:
            raise ValueError("duplicate original wall identity")
        seen.add(wall["wall_id"])
        vertices = np.asarray(wall["mesh"]["vertices"], dtype=float)
        faces = wall["mesh"]["faces"]
        if (vertices.ndim != 2 or vertices.shape[1] != 3 or not len(vertices)
                or not np.isfinite(vertices).all()
                or any(len(face) != 3 or any(type(i) is not int or i < 0 or i >= len(vertices)
                                            for i in face) for face in faces)):
            raise ValueError("invalid supplied three-dimensional Body triangles")
        if wall["after_fact"]["wall_id"] != wall["wall_id"]:
            raise ValueError("direction fact differs from original Body owner")
        footprint = shape(wall["body_projection"])
        if not footprint.is_valid or footprint.is_empty or footprint.geom_type not in {"Polygon", "MultiPolygon"}:
            raise ValueError("invalid supplied original Body projection")
        for carrier in wall["after_fact"]["carriers"]:
            if "start" not in carrier or "end" not in carrier:
                raise ValueError("this replay view requires finite straight carriers")
            if not np.isfinite(np.asarray((carrier["start"], carrier["end"]), dtype=float)).all():
                raise ValueError("nonfinite supplied direction carrier")
    if not seen:
        raise ValueError("a retained replay must contain original walls")


def _counts(report):
    """Report direction and support availability as independent original-wall counts."""
    walls = report["walls"]
    counts = Counter(_state(wall) for wall in walls)
    admitted = [wall for wall in walls if wall["scope_status"] == "admitted"]
    return {"original_walls": len(walls), "groups": len(report["groups"]),
        "exact_directions": counts["exact"], "estimated_directions": counts["estimated"],
        "unavailable_directions": counts["unavailable"],
        "before_directions": sum(bool(wall["before_fact"]["carriers"]) for wall in walls),
        "admitted_walls": len(admitted),
        "admitted_directions": sum(bool(wall["after_fact"]["carriers"]) for wall in admitted),
        "admitted_computed_supports": sum(wall["after_fact"]["coverage"].get("support_status") == "computed"
                                          for wall in admitted),
        "admitted_computed_heights": sum(wall["after_fact"]["coverage"].get("height_status") == "computed"
                                         for wall in admitted),
        "excluded_walls": sum(wall["scope_status"] == "excluded" for wall in walls)}


def _member_shapes(report):
    """Retain complete source member footprints rather than a group bounding box."""
    for group in report["groups"]:
        for member in group["members"]:
            if member["footprint"] is not None:
                yield group, member, shape(member["footprint"])


def _bounds(report):
    """Fit all original Bodies, complete group members and the confirmed domain."""
    geometries = [shape(report["domain"]), *(shape(wall["body_projection"]) for wall in report["walls"])]
    geometries.extend(geometry for _, _, geometry in _member_shapes(report))
    left, bottom = min(item.bounds[0] for item in geometries), min(item.bounds[1] for item in geometries)
    right, top = max(item.bounds[2] for item in geometries), max(item.bounds[3] for item in geometries)
    pad = .055 * max(right - left, top - bottom)
    return left - pad, bottom - pad, right + pad, top + pad


def _plan(ax, report, bounds):
    """Draw exact supplied projections and finite undirected axis segments at metre scale."""
    ax.add_patch(_polygon_patch(shape(report["domain"]), facecolor="#eff6f1", edgecolor="#3f8b72", lw=1.2))
    for _, member, geometry in _member_shapes(report):
        patch = _polygon_patch(geometry, facecolor="#e5e9ec", edgecolor="#9da9b2", lw=.4, zorder=2)
        patch.set_gid("retained-member:" + member["member_id"])
        ax.add_patch(patch)
    labels = []
    for wall in sorted(report["walls"], key=lambda item: item["step_id"]):
        excluded = wall["scope_status"] == "excluded"
        state = _state(wall)
        color = COLORS["excluded"] if excluded else COLORS[state]
        geometry = shape(wall["body_projection"])
        patch = _polygon_patch(geometry, facecolor="#f2f3f4" if excluded else "#cdd5dc",
            edgecolor="#b1b9c0" if excluded else "#657580", lw=.6, zorder=3)
        patch.set_gid("original-wall-body:" + wall["wall_id"])
        ax.add_patch(patch)
        for carrier in wall["after_fact"]["carriers"]:
            xs, ys = zip(carrier["start"], carrier["end"])
            line = ax.plot(xs, ys, color=color, lw=2., linestyle="--" if excluded else "-", zorder=5,
                path_effects=[patheffects.Stroke(linewidth=3.3, foreground="white"), patheffects.Normal()])[0]
            line.set_gid("wall-axis:" + wall["wall_id"] + ":" + carrier["source_ref"])
        point = geometry.representative_point()
        label = str(wall["step_id"]) + (" 域外" if excluded else "")
        labels.append((wall["wall_id"], (point.x, point.y), label))
    ax.set_xlim(bounds[0], bounds[2])
    ax.set_ylim(bounds[1], bounds[3])
    ax.set_aspect("equal")
    ax.set_xlabel("分析平面 X / m")
    ax.set_ylabel("分析平面 Y / m")
    ax.set_title("原模型平面 · 墙纵向轴", loc="left", fontsize=14, pad=13)
    ax.grid(color="#d6dee3", lw=.4, alpha=.65)
    ax.tick_params(labelsize=9)
    _place_labels(ax, labels, prefix="wall-step", fontsize=8)


def _surface3d(ax, report, bounds):
    """Show full triangles and lift each plan direction to its Body mid-height."""
    all_vertices = np.vstack([np.asarray(wall["mesh"]["vertices"], dtype=float) for wall in report["walls"]])
    floor, ceiling = float(all_vertices[:, 2].min()), float(all_vertices[:, 2].max())
    for wall in report["walls"]:
        vertices = np.asarray(wall["mesh"]["vertices"], dtype=float)
        triangles = vertices[np.asarray(wall["mesh"]["faces"], dtype=int)]
        excluded = wall["scope_status"] == "excluded"
        color = COLORS["excluded"] if excluded else COLORS[_state(wall)]
        collection = Poly3DCollection(triangles, facecolors="#c4d0d8" if not excluded else "#e5e8eb",
            edgecolors="#8f9da7", linewidths=.12, alpha=.22 if not excluded else .12)
        collection.set_gid("original-wall-triangles:" + wall["wall_id"])
        ax.add_collection3d(collection)
        # This lift is only a direction glyph. Its z is not an inferred source
        # centreline and does not establish wall support or an authored IFC Axis.
        height = (float(vertices[:, 2].min()) + float(vertices[:, 2].max())) / 2
        for carrier in wall["after_fact"]["carriers"]:
            xs, ys = zip(carrier["start"], carrier["end"])
            line = ax.plot(xs, ys, (height, height), color=color, lw=2.3,
                           linestyle="--" if excluded else "-")[0]
            line.set_gid("midheight-axis-glyph:" + wall["wall_id"] + ":" + carrier["source_ref"])
    for _, _, geometry in _member_shapes(report):
        polygons = geometry.geoms if geometry.geom_type == "MultiPolygon" else (geometry,)
        for polygon in polygons:
            xs, ys = zip(*polygon.exterior.coords)
            ax.plot(xs, ys, [floor] * len(xs), color="#a2adb5", lw=.35, alpha=.6)
    domain = shape(report["domain"])
    polygons = domain.geoms if domain.geom_type == "MultiPolygon" else (domain,)
    for polygon in polygons:
        for ring in (polygon.exterior, *polygon.interiors):
            xs, ys = zip(*ring.coords)
            ax.plot(xs, ys, [floor] * len(xs), color="#3f8b72", lw=.9)
    dx, dy = bounds[2] - bounds[0], bounds[3] - bounds[1]
    dz = max(ceiling - floor, .1)
    ax.set_xlim(bounds[0], bounds[2])
    ax.set_ylim(bounds[1], bounds[3])
    ax.set_zlim(floor - .02 * dz, ceiling + .12 * dz)
    ax.set_box_aspect((dx, dy, 1.14 * dz))
    ax.view_init(elev=25, azim=-58)
    ax.set_xlabel("X / m", labelpad=6)
    ax.set_ylabel("Y / m", labelpad=6)
    ax.set_zlabel("共同 up / m", labelpad=3)
    ax.tick_params(labelsize=8, pad=1)
    ax.set_title("完整三维墙 Body · 中高位置示意方向", loc="left", fontsize=14, pad=13)


def render_replay(report_path, output_directory, *, dpi=180):
    """Render one retained-source replay without overwriting any prior delivery."""
    report_path, directory = Path(report_path), Path(output_directory)
    raw = report_path.read_bytes()
    report = json.loads(raw)
    _validate(report)
    if directory.exists():
        raise FileExistsError(directory)
    counts, bounds = _counts(report), _bounds(report)
    directory.mkdir(parents=True, exist_ok=False)
    with plt.rc_context({"font.family": _font(), "axes.unicode_minus": False,
                         "svg.fonttype": "none", "text.parse_math": False}):
        fig = plt.figure(figsize=(20, 9), facecolor="white")
        grid = fig.add_gridspec(1, 2, left=.045, right=.985, bottom=.22, top=.79, wspace=.12,
                               width_ratios=(1.12, 1.))
        ax_plan = fig.add_subplot(grid[0, 0])
        ax_3d = fig.add_subplot(grid[0, 1], projection="3d")
        fig.suptitle("墙方向 / 严格棱柱 + 三维表面 PCA", x=.045, y=.965,
                     ha="left", fontsize=24, weight="bold", color="#16364a")
        fig.text(.045, .91,
            f'实际模型保留源回放  ·  墙方向 {counts["before_directions"]} → '
            f'{counts["exact_directions"] + counts["estimated_directions"]}/{counts["original_walls"]}'
            f'  ·  严格取得 {counts["exact_directions"]}  ·  三维估计 {counts["estimated_directions"]}'
            f'  ·  原家具组 {counts["groups"]}', fontsize=12, color="#405a6a")
        fig.text(.045, .866,
            f'域内墙方向 {counts["admitted_directions"]}/{counts["admitted_walls"]}'
            f'  ·  支撑证据完整 {counts["admitted_computed_supports"]}/{counts["admitted_walls"]}'
            f'  ·  高度证据完整 {counts["admitted_computed_heights"]}/{counts["admitted_walls"]}'
            f'  ·  域外墙 {counts["excluded_walls"]} 面单列', fontsize=11, color="#526b7a")
        _plan(ax_plan, report, bounds)
        _surface3d(ax_3d, report, bounds)
        handles = [Patch(facecolor="#eff6f1", edgecolor="#3f8b72", label="既有确认域"),
            Patch(facecolor="#cdd5dc", edgecolor="#657580", label="原墙 Body"),
            Line2D([], [], color=COLORS["exact"], lw=2, label="严格取得方向"),
            Line2D([], [], color=COLORS["estimated"], lw=2, label="三维 PCA 估计方向"),
            Line2D([], [], color=COLORS["excluded"], lw=2, linestyle="--", label="域外墙方向")]
        if counts["unavailable_directions"]:
            handles.append(Line2D([], [], color=COLORS["unavailable"], lw=2, label="方向不可用"))
        fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(.5, .125),
                   ncol=3, frameon=False, fontsize=10)
        fig.text(.045, .09,
            "先保留严格矩形棱柱结果；其余使用完整三角面的面积加权三维协方差，取厚度法向 × 共同 up。",
            fontsize=10, color="#405a6a")
        fig.text(.045, .055,
            "橙线是整个 Body 的最佳拟合方向，不能替代 authored IFC Axis；三维线抬至中高位置用于观察。"
            "方向、物理支撑与高度分别判定。", fontsize=9, color="#526b7a")
        fig.text(.045, .022,
            f'保留源回放，未声明新的原生采集或当前域确认  ·  平面 {report["plane"]["name"]}'
            f'  ·  单位 m  ·  输入 SHA-256 {sha256(raw).hexdigest()[:20]}…',
            fontsize=8, color="#708390")
        try:
            fig.savefig(directory / "wall_direction_3d.png", dpi=dpi, facecolor="white")
            fig.savefig(directory / "wall_direction_3d.svg", facecolor="white", metadata={"Date": None})
        finally:
            plt.close(fig)
    manifest = {"schema": VERSION, "input": str(report_path.resolve()),
        "input_sha256": sha256(raw).hexdigest(), "renderer_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "units": "m", "plane": report["plane"], "bounds_m": bounds, "counts": counts,
        "current_native_capture_claimed": False, "current_domain_revalidated": False,
        "wall_ids": sorted(wall["wall_id"] for wall in report["walls"]),
        "artifacts": {path.name: {"bytes": path.stat().st_size, "sha256": sha256(path.read_bytes()).hexdigest()}
                      for path in sorted(directory.iterdir())}}
    (directory / "manifest.json").write_bytes(_bytes(manifest))
    return manifest


def main(argv=None):
    """Render retained real-wall directions from a recorded production replay."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--dpi", type=int, default=180)
    arguments = parser.parse_args(argv)
    print(_bytes(render_replay(arguments.report, arguments.output, dpi=arguments.dpi)).decode(), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
