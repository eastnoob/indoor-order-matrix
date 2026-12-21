"""Render Chinese A/B plan sheets from an independently pinned saved publication.

This display reads published values; it never calls the metric, current-scope
owner, IFC reader or cache. Body projection is display geometry only.
"""

from __future__ import annotations

import argparse
from collections import Counter
from math import cos, floor, log10, radians, sin
from pathlib import Path
from textwrap import fill

import matplotlib
matplotlib.use("Agg")
from matplotlib import colors, font_manager, patheffects, pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.path import Path as PlotPath
from matplotlib.patches import PathPatch, Patch
from shapely.geometry import shape
from shapely.geometry.polygon import orient

from .group_local_trend_saved import (
    CONTROL, artifact_identity, json_bytes, load_saved_local_trend,
)
from .render_group_local_trend_preview import _wall_spans

if __package__.count(".") == 3:
    from ....features.geometry_substitutes import mass_patch_from_mesh
    from ....features.geometry_views import component_shape, plan_projection
    from ....features.scene_contract import AnalysisPlane, MeshGeometry3D
else:
    from features.geometry_substitutes import mass_patch_from_mesh
    from features.geometry_views import component_shape, plan_projection
    from features.scene_contract import AnalysisPlane, MeshGeometry3D


VERSION = "group-local-trend-real-summary/1"
STREAMS = {"combined": "综合适配", "group": "家具组参照", "wall": "墙参照", "core": "等权方向一致性"}
STATES = {"computed": "完整", "partial": "部分证据", "not_available": "缺证", "invalid": "无效"}
REASONS = {
    "missing_overall_group_axis": "家具组方向缺失", "single_group_axis_required": "缺少唯一主轴",
    "missing_complete_group_influence": "家具组作用量不全", "missing_complete_wall_influence": "墙作用量不全",
    "incomplete_original_wall_length": "原墙支撑长度不全", "wall_scope_unresolved": "墙是否准入未确定",
    "incomplete_wall_weighted_length": "墙加权长度不全", "incomplete_wall_tangent_length": "墙切向长度不全",
    "wall_quadrature_width_target_unmet": "墙积分精度未达标", "numerical_width_target_unmet": "数值精度未达标",
    "numerical_certificate_unavailable": "数值误差未确认", "no_positive_common_denominator": "无正权重",
    "no_valid_original_group_nodes": "无可用组", "unresolved_original_group_admission": "原组准入未确定",
    "incomplete_or_unavailable_distance_scale": "距离尺度不全或不可用", "unavailable_geometry_scales": "几何尺度不可用",
}
CMAP = colors.LinearSegmentedColormap.from_list("local_trend", ("#f4e6a9", "#144c81"))


def _scope_observation(saved):
    """Locate the authenticated source scope already joined by the saved reader."""
    for envelope in saved.table["source_envelopes"].values():
        for channel in (envelope["envelope"]["value"] or {}).get("channels", ()):
            if channel["channel"] == "local_trend_scope_facts":
                return channel["observation"]
    raise ValueError("saved publication has no scope source")


def _wall_footprints(saved):
    """Project complete original wall Body meshes in the exact saved metre plane."""
    scene = _scope_observation(saved)["original_scene"]
    meshes = {mesh["id"]: mesh for mesh in scene["geometries"]}
    plane = AnalysisPlane.from_dict(saved.plan["plane"])
    result = {}
    for source in scene["source_objects"]:
        if source["source_role"] != "wall":
            continue
        parts = []
        for ref in source["geometry_refs"]:
            mesh = MeshGeometry3D.from_dict(meshes[ref])
            projected = component_shape(plan_projection(mass_patch_from_mesh(mesh), plane).components)
            if projected is not None:
                parts.append(projected)
        # This union is a drawing of the whole original Body, not an Axis proof.
        if parts:
            from shapely.ops import unary_union
            result[source["id"]] = unary_union(parts)
    return result


def summary_data(saved):
    """Keep published readings and source coverage keyed by original group and stream."""
    labels = {identity: f"G{index:02d}" for index, identity in enumerate(
        sorted(group["group_id"] for group in saved.plan["groups"]), 1)}
    nodes, scene, coverage = {}, {}, {}
    node_channels = {f"{stream}_{mode}" for stream in STREAMS for mode in ("A", "B")}
    scene_channels = {f"scene_{channel}" for channel in node_channels}
    for row in saved.table["rows"]:
        target, channel = row["target"], row["channel"]
        if target["kind"] == "furniture_group":
            if channel in node_channels:
                nodes.setdefault(target["id"], {})[channel] = row
            elif channel == "node_diagnostics":
                # A and B share source coverage, but their numerical limits are independent.
                node = row["observation"] or {}
                coverage[target["id"]] = {stream: node.get(stream, {}).get("coverage") for stream in STREAMS}
        elif target["kind"] == "layout_scene" and channel in scene_channels:
            scene[channel] = row
    return {"schema": VERSION, "origin": saved.manifest["origin"],
            "saved_manifest_sha256": saved.manifest_sha256,
            "saved_output_identity": saved.manifest["output_identity"],
            "source": saved.manifest["source"], "plane": saved.plan["plane"], "units": "m",
            "domain_id": saved.plan["domain_id"], "scope_fingerprint": saved.plan["scope_fingerprint"],
            "labels": labels, "group_admissions": {
                group["group_id"]: group["status"] for group in saved.plan["groups"]},
            "member_ids": sorted({member["member_id"] for group in saved.plan["groups"]
                                  for member in group["members"]}),
            "nodes": nodes, "scene": scene, "node_coverage": coverage,
            "wall_states": {wall["wall_id"]: {**{key: wall[key] for key in
                ("scope_status", "support_status", "status", "failures")},
                "has_direction": bool(wall["carriers"])}
                for wall in saved.plan["walls"]}}


def _polygon_patch(geometry, **kwargs):
    """Preserve every connected component and hole in a matplotlib compound path."""
    polygons = list(geometry.geoms) if geometry.geom_type == "MultiPolygon" else [geometry]
    vertices, codes = [], []
    for polygon in polygons:
        for ring in (orient(polygon).exterior, *orient(polygon).interiors):
            points = list(ring.coords)
            vertices.extend(points)
            codes.extend([PlotPath.MOVETO, *([PlotPath.LINETO] * (len(points) - 2)), PlotPath.CLOSEPOLY])
    return PathPatch(PlotPath(vertices, codes), **kwargs)


def _font():
    """Use an installed CJK font so exported PNGs retain readable Chinese labels."""
    known = Path("C:/Windows/Fonts/msyh.ttc")
    if known.exists():
        font_manager.fontManager.addfont(str(known))
        return font_manager.FontProperties(fname=str(known)).get_name()
    for candidate in ("Microsoft YaHei", "Noto Sans CJK SC", "SimHei", "WenQuanYi Zen Hei"):
        if candidate in {font.name for font in font_manager.fontManager.ttflist}:
            return candidate
    raise ValueError("a CJK font is required for the Chinese summary")


def _bounds(saved, walls):
    """Fit the complete model, including whole admitted members crossing the domain."""
    areas = [shape(saved.plan["domain"]), *walls.values()]
    areas.extend(shape(member["footprint"]) for group in saved.plan["groups"]
                 for member in group["members"] if member["footprint"] is not None)
    left, bottom = min(area.bounds[0] for area in areas), min(area.bounds[1] for area in areas)
    right, top = max(area.bounds[2] for area in areas), max(area.bounds[3] for area in areas)
    pad = max(right - left, top - bottom) * .055
    return left - pad, bottom - pad, right + pad, top + pad


def _reading(row):
    """Round only the display label and retain partial status beside its value."""
    if row is None or row["observation"] is None:
        return "—"
    return f'{row["observation"]:.3f}' + ("*" if row["status"] != "computed" else "")


def _scene_caption(row):
    """Use the published scene roster, never a recount of the visible footprints."""
    receipt = row["provenance"].get("numerical_receipt") or {}
    observed = receipt.get("observed_groups", "未知")
    expected = receipt.get("expected_groups", "未知")
    # Unknown rosters are not evidence of zero missing or partial groups.
    partial, omitted = (len(receipt[key]) if receipt.get(key) is not None else "未知"
                        for key in ("partial_group_ids", "omitted_group_ids"))
    complete = (row["status"] == "computed" and observed != "未知" and observed == expected
                and partial == omitted == 0)
    mean = "完整均值" if complete else "可用组均值"
    value = f"{mean} {_reading(row)}" if row["observation"] is not None else "均值不可用"
    return (f"{value}   ·   有值 {observed}/{expected} 组，其中部分 {partial} 组"
            f"   ·   缺失 {omitted} 组")


def _reference_details(coverage, labels):
    """Describe recorded source exceptions, keeping measured zero in the observed count."""
    if not coverage:
        return "未知", "参照未知"
    count = f'{coverage.get("observed_sources", "未知")}/{coverage.get("expected_sources", "未知")}'
    details = []
    for field, title in (("omitted_sources", "缺失参照"), ("partial_sources", "部分参照"),
                         ("zero_mass_sources", "零权重")):
        if coverage.get(field) is None:
            details.append(f"{title}未知")
            continue
        # The same failed pair appears from both ends. A pair failure does not
        # establish which endpoint lacks a direction.
        by_reason = {}
        for source in coverage[field]:
            key = source["source_id"]
            group = source["kind"] == "group"
            name = labels.get(key, key) if group else f"墙{key}"
            reason = source.get("reason")
            label = "组对方向缺失" if group and reason == "missing_overall_group_axis" else REASONS.get(reason, reason)
            by_reason.setdefault(label, []).append(name)
        for reason, names in by_reason.items():
            details.append(f"{title} {'、'.join(names)}" + (f"（{reason}）" if reason else ""))
    return count, "  ·  ".join(details) or "—"


def _other_reasons(rows):
    """Keep mode-specific limits separate from missing references and missing nodes."""
    notes = {}
    for mode, row in zip(("A", "B"), rows):
        receipt = row["provenance"].get("numerical_receipt") or {}
        reasons = receipt.get("reasons") or row["explanation"].split("; ")
        for reason in reasons:
            if reason and reason not in ("incomplete_reference_coverage", "incomplete_original_group_node_coverage"):
                notes.setdefault(REASONS.get(reason, reason), []).append(mode)
    return "  ·  ".join(f"{'/'.join(modes)} {reason}" for reason, modes in notes.items())


def _coverage_rows(data, stream):
    """Join both mode statuses to their common reference list by original group ID."""
    rows = [("原组", "A 状态", "B 状态", "已观测 / 应有", "参照明细（零权重计入已观测）", "其他原因")]
    for key in sorted(data["nodes"]):
        readings = [data["nodes"][key][f"{stream}_{mode}"] for mode in ("A", "B")]
        # A partial numerical result without a value belongs to the omitted
        # roster, unlike a partial score included in the mean.
        states = ["部分无值" if row["status"] == "partial" and row["observation"] is None
                  else STATES.get(row["status"], row["status"]) for row in readings]
        coverage = data["node_coverage"].get(key, {}).get(stream)
        count, details = _reference_details(coverage, data["labels"])
        rows.append((data["labels"][key], *states, count, fill(details, 64), fill(_other_reasons(readings) or "—", 32)))
    scenes = [data["scene"][f"scene_{stream}_{mode}"] for mode in ("A", "B")]
    reasons = _other_reasons(scenes)
    if reasons:
        rows.append(("均值", *(STATES[row["status"]] for row in scenes), "", "", fill(reasons, 32)))
    return rows


def _axis_segment(fact):
    """Draw a short orientation glyph from the published Analysis axis descriptor."""
    descriptor = fact.get("overall_group_axis", {})
    if descriptor.get("direction_status") != "computed" or fact.get("axis_center") is None:
        return None
    x, y = fact["axis_center"]
    angle = radians(descriptor["angle"])
    half = (fact.get("envelope_length_m") or .8) * .36
    dx, dy = cos(angle) * half, sin(angle) * half
    return ((x - dx, y - dy), (x + dx, y + dy))


def _place_labels(ax, labels, *, prefix, fontsize=7.5):
    """Choose small label offsets by measured overlap while leaving geometry fixed."""
    renderer = ax.figure.canvas.get_renderer()
    occupied = []
    for identity, point, text in labels:
        choices = []
        for dx, dy in ((0, 8), (0, -11), (14, 7), (-14, 7), (14, -10), (-14, -10), (0, 18)):
            label = ax.annotate(text, point, xytext=(dx, dy), textcoords="offset points",
                ha="center", va="center", fontsize=fontsize, color="#132937", zorder=8,
                path_effects=[patheffects.withStroke(linewidth=2.7, foreground="white")])
            bbox = label.get_window_extent(renderer).expanded(1.04, 1.06)
            overlap = sum(max(0, min(bbox.x1, other.x1) - max(bbox.x0, other.x0)) *
                          max(0, min(bbox.y1, other.y1) - max(bbox.y0, other.y0)) for other in occupied)
            choices.append((overlap, dx * dx + dy * dy, dx, dy, bbox))
            label.remove()
        _, _, dx, dy, bbox = min(choices, key=lambda item: item[:2])
        label = ax.annotate(text, point, xytext=(dx, dy), textcoords="offset points",
            ha="center", va="center", fontsize=fontsize, color="#132937", zorder=8,
            arrowprops={"arrowstyle": "-", "lw": .4, "color": "#8796a2", "shrinkA": 4, "shrinkB": 2},
            path_effects=[patheffects.withStroke(linewidth=2.7, foreground="white")])
        label.set_gid(prefix + ":label:" + identity)
        occupied.append(bbox)


def _wall_body_style(state):
    """Distinguish domain exclusion, absent direction and incomplete support."""
    if state.get("scope_status") == "excluded":
        return {"edgecolor": "#aeb8c0", "linestyle": "--", "alpha": .6}
    if not state.get("has_direction"):
        return {"edgecolor": "#bb4f45", "linestyle": "--"}
    if state.get("support_status") != "computed":
        return {"edgecolor": "#a77a5a", "linestyle": ":"}
    return {"edgecolor": "#5e6973", "linestyle": "-"}


def _plan_panel(ax, saved, data, walls, mode, stream, bounds):
    """Locate unchanged original Body outlines and exact saved readings in one mode."""
    domain = shape(saved.plan["domain"])
    ax.add_patch(_polygon_patch(domain, facecolor="#eff6f3", edgecolor="#448d7b", linewidth=1.1, zorder=0))
    wall_states = data["wall_states"]
    for identity, footprint in walls.items():
        patch = _polygon_patch(footprint, facecolor="#dce1e5", linewidth=.6, zorder=2,
            **_wall_body_style(wall_states.get(identity, {})))
        patch.set_gid(mode + ":wall-body:" + identity)
        ax.add_patch(patch)
    labels = []
    facts = {group["group_id"]: group["numeric_source"] for group in saved.audit["groups"]}
    for group in saved.plan["groups"]:
        identity = group["group_id"]
        row = data["nodes"].get(identity, {}).get(f"{stream}_{mode}")
        value = None if row is None else row["observation"]
        admitted = group["status"] == "admitted"
        fill = CMAP(value) if value is not None else "#e1e6ea" if admitted else "#f4f4f5"
        for member in group["members"]:
            if member["footprint"] is None:
                continue
            patch = _polygon_patch(shape(member["footprint"]), facecolor=fill,
                edgecolor="#38515d" if admitted else "#acb5bd", linewidth=.55,
                hatch="///" if admitted and value is None else None, zorder=3)
            patch.set_gid(mode + ":member:" + member["member_id"])
            ax.add_patch(patch)
        fact = facts[identity]
        segment = None if fact is None else _axis_segment(fact)
        if segment is not None:
            line = ax.plot(*zip(*segment), color="#172b38", lw=.8, alpha=.85, zorder=5)[0]
            line.set_gid(mode + ":axis:" + identity)
        if group["footprint"] is not None:
            point = shape(group["footprint"]).representative_point()
            state = {"boundary_only": "仅接边", "unresolved": "未解", "outside": "域外"}.get(
                group["status"], group["status"])
            text = data["labels"][identity] + "  " + (_reading(row) if admitted else state)
            labels.append((identity, (point.x, point.y), text))
    for wall, points in _wall_spans(saved.plan):
        line = ax.plot(*zip(*points), color="#bc5137", lw=1.5, zorder=4)[0]
        line.set_gid(mode + ":proved-support:" + wall["wall_id"])
    ax.set_xlim(bounds[0], bounds[2])
    ax.set_ylim(bounds[1], bounds[3])
    ax.set_aspect("equal")
    ax.tick_params(labelsize=8, length=2, color="#b0bac3")
    ax.grid(color="#cdd9df", lw=.4, alpha=.5, zorder=-1)
    for spine in ax.spines.values():
        spine.set_color("#d0dbe0")
    ax.set_xlabel("平面 X / m", fontsize=8)
    ax.set_ylabel("平面 Y / m", fontsize=8)
    endpoints = "0 = 垂直  ·  1 = 平行" if mode == "A" else "0 = 斜交  ·  1 = 平行或垂直"
    scene = data["scene"][f"scene_{stream}_{mode}"]
    # Anchor the caption to the panel slot even when a tall plan is narrow.
    slot = ax.get_position(original=True)
    ax.figure.text(slot.x0, slot.y1 + .14 / ax.figure.get_figheight(),
                   f"{mode} 模式   {endpoints}\n{_scene_caption(scene)}", fontsize=11,
                   linespacing=1.45, color="#20394b")
    ax.figure.canvas.draw()
    _place_labels(ax, labels, prefix=mode)
    # A physical scale bar shares the plane's metre coordinates and equal aspect.
    span = (bounds[2] - bounds[0]) * .15
    unit = 10 ** floor(log10(span))
    length = max(step for step in (1, 2, 5) if step * unit <= span) * unit
    x, y = bounds[0] + (bounds[2] - bounds[0]) * .04, bounds[1] + (bounds[3] - bounds[1]) * .06
    ax.plot([x, x + length], [y, y], color="#334a58", lw=2.5, zorder=9)
    ax.text(x + length / 2, y + (bounds[3] - bounds[1]) * .025, f"{length:g} m", ha="center", fontsize=8)


def _sheet(saved, data, walls, stream, directory, *, dpi):
    """Export paired A/B maps with a fixed scale and the complete original model."""
    # Grow the sheet below the fixed-size maps so long source lists never
    # squeeze the plan, overlap the legend or change the physical scale.
    rows = _coverage_rows(data, stream)
    heights = [.27 + .21 * max(cell.count("\n") for cell in row) for row in rows]
    height = 9.15 + sum(heights)
    fig, axes = plt.subplots(1, 2, figsize=(20, height), facecolor="white")
    fig.subplots_adjust(left=.045, right=.975, bottom=1 - 7.2 / height, top=1 - 1.8 / height, wspace=.10)
    bounds = _bounds(saved, walls)
    origin = "受控夹具 · 非实际模型" if saved.manifest["origin"] == CONTROL else "实际 IFC 模型"
    fig.suptitle(f'本地趋势适配 / {STREAMS[stream]}', x=.045, y=1 - .24 / height, ha="left", fontsize=23,
                 color="#16364a", weight="bold")
    admissions = Counter(data["group_admissions"].values())
    proved = sum(wall["support_status"] == "computed" for wall in saved.plan["walls"])
    fig.text(.045, 1 - .84 / height, f'{origin}   ·   原家具组 {len(data["labels"])}   ·   原成员 {len(data["member_ids"])}'
        f'   ·   准入 {admissions["admitted"]} 组   ·   墙支撑证据完整 {proved}/{len(saved.plan["walls"])}',
        fontsize=11, color="#405a6a")
    for mode, ax in zip(("A", "B"), axes):
        _plan_panel(ax, saved, data, walls, mode, stream, bounds)
    color_ax = fig.add_axes((.36, 1 - 7.84 / height, .28, .13 / height))
    colorbar = fig.colorbar(plt.cm.ScalarMappable(norm=colors.Normalize(0, 1), cmap=CMAP),
                           cax=color_ax, orientation="horizontal", ticks=(0, .25, .5, .75, 1))
    colorbar.ax.tick_params(labelsize=8)
    colorbar.outline.set_edgecolor("#a9bac4")
    handles = [Patch(facecolor="#eff6f3", edgecolor="#448d7b", label="确认分析域"),
        Patch(facecolor="#dce1e5", edgecolor="#bb4f45", linestyle="--", label="墙方向缺失"),
        Patch(facecolor="#dce1e5", edgecolor="#a77a5a", linestyle=":", label="有方向 / 支撑不完整"),
        Patch(facecolor="#dce1e5", edgecolor="#aeb8c0", linestyle="--", label="域外墙"),
        Line2D([], [], color="#bc5137", lw=1.5, label="已证明的墙支撑"),
        Line2D([], [], color="#172b38", lw=.8, label="家具组 Analysis 主轴"),
        Patch(facecolor="#e1e6ea", hatch="///", edgecolor="#38515d", label="该项缺证")]
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(.5, 1 - 8.43 / height), ncol=7,
               frameon=False, fontsize=9, handlelength=2)
    top = 8.5
    for index, (row, row_height) in enumerate(zip(rows, heights)):
        y = 1 - (top + row_height) / height
        if index % 2 == 0:
            fig.add_artist(plt.Rectangle((.045, y), .93, row_height / height, transform=fig.transFigure,
                facecolor="#e4eef2" if index == 0 else "#f4f8fa", edgecolor="none"))
        for x, cell in zip((.05, .10, .16, .22, .31, .745), row):
            fig.text(x, y + row_height / (2 * height), cell, va="center", fontsize=9, color="#20394b",
                     weight="bold" if index == 0 else "normal")
        top += row_height
    source = saved.manifest["source"].get("sha256") or "controlled-fixture"
    fig.text(.045, .40 / height, "G 编号与既有 Form + Scale 一致，表示原组实例。* 表示部分证据。灰色组按标注未纳入。"
        "颜色仅表示图题所列适配分值，不能当作整体布局优劣。", fontsize=8, color="#526b7a")
    if stream == "core":
        fig.text(.045, .24 / height, "不含参照优先级：每家具组单位质量；每原墙总质量 1，墙内按可靠支撑长度积分，缺证保留原份额。",
                 fontsize=8, color="#526b7a")
    fig.text(.045, .08 / height, f'源 {source[:16]}…  ·  结果 {saved.manifest["output_identity"][:16]}…'
             f'  ·  平面 {saved.plan["plane"]["name"]}  ·  几何与分值均取自保存结果', fontsize=7.5, color="#708390")
    try:
        fig.savefig(directory / f"{stream}_AB.png", dpi=dpi, facecolor="white")
        fig.savefig(directory / f"{stream}_AB.svg", facecolor="white", metadata={"Date": None})
    finally:
        plt.close(fig)
    return bounds


def render_summary(saved_directory, output_directory, *, manifest_sha256, dpi=180):
    """Verify the independent pin before rendering four saved A/B comparison sheets."""
    saved = load_saved_local_trend(saved_directory, manifest_sha256=manifest_sha256)
    directory = Path(output_directory)
    if directory.exists():
        raise FileExistsError(directory)
    data = summary_data(saved)
    walls = _wall_footprints(saved)
    data["projected_wall_ids"] = sorted(walls)
    directory.mkdir(parents=True, exist_ok=False)
    with plt.rc_context({"font.family": _font(), "axes.unicode_minus": False,
                         "text.parse_math": False, "svg.fonttype": "none"}):
        for stream in STREAMS:
            data["bounds_m"] = _sheet(saved, data, walls, stream, directory, dpi=dpi)
    (directory / "summary.json").write_bytes(json_bytes(data))
    title = "受控夹具 · 非实际模型" if saved.manifest["origin"] == CONTROL else "实际模型"
    html = (f'<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>{title}本地趋势适配</title>'
        '<style>body{font:16px system-ui;max-width:1600px;margin:2rem auto;color:#16364a}img{width:100%}'
        f'section{{margin:2rem 0}}a{{color:#175488}}</style><h1>本地趋势适配 · {title}平面</h1>'
        '<p>图面读取同一份保存结果；完整原家具 Body 与确认域保持米制等比例。G 编号表示原组实例。</p>'
        + ''.join(f'<section><h2>{name}</h2><a href="{stream}_AB.svg"><img src="{stream}_AB.png" '
                  f'alt="{name} A/B 平面对照"></a></section>' for stream, name in STREAMS.items())
        + '<p><a href="summary.json">完整分值、状态、原始地址与来源</a></p></html>')
    (directory / "index.html").write_text(html, encoding="utf-8")
    artifacts = {path.name: artifact_identity(path.read_bytes()) for path in sorted(directory.iterdir())}
    manifest = {"schema": VERSION, "origin": saved.manifest["origin"],
        "saved_manifest_sha256": saved.manifest_sha256, "source": saved.manifest["source"],
        "saved_output_identity": saved.manifest["output_identity"], "plane": saved.plan["plane"],
        "renderer": artifact_identity(Path(__file__).read_bytes()), "artifacts": artifacts}
    (directory / "manifest.json").write_bytes(json_bytes(manifest))
    return manifest


def main(argv=None):
    """Render an authenticated actual or explicitly marked controlled publication."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saved", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--dpi", type=int, default=180)
    args = parser.parse_args(argv)
    print(json_bytes(render_summary(args.saved, args.output, manifest_sha256=args.manifest_sha256,
                                   dpi=args.dpi)).decode(), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
