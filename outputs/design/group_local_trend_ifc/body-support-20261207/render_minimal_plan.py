"""Draw corrected combined A/B scores on the retained original Body plan.

Only compact admissions and eleven retained wall meshes are read. No complete
saved publication, furniture mesh collection, or native host is opened.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from math import hypot
import sys
from types import SimpleNamespace

from shapely.geometry import Polygon, shape


SOURCE_DIR = Path(__file__).resolve().parent
W = SOURCE_DIR.parents[3]
P = W / ".superpowers/sdd/2026-12-02-group-local-trend-adaptation-implementation"
BASELINE = W / "outputs/design/group_local_trend_ifc/direction-use-20261205/scored-plan-recomputed"
sys.path.insert(0, str(W))

from scripts.design.group_level import render_group_local_trend_real_summary as view
from scripts.design.group_level.group_local_trend_saved import _wall_plan, json_bytes


def load_module(name, path):
    """Load the exact task helper without running its command-line entry point."""
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_json(path):
    """Read one bounded task-owned JSON document."""
    return json.loads(Path(path).read_bytes())


def digest(path):
    """Bind a compact artifact to its exact original bytes."""
    return sha256(Path(path).read_bytes()).hexdigest()


def old_rows(result):
    """Adapt task12 scalar values for the existing strict score binder."""
    rows = []
    for node in result["nodes"]:
        for stream in ("group", "wall", "combined", "core"):
            for mode in ("A", "B"):
                record = node[stream][mode]
                rows.append({"target": {"kind": "furniture_group", "id": node["group_id"]},
                    "channel": f"{stream}_{mode}", "observation": record["value"],
                    "status": record["status"]})
    for stream in ("group", "wall", "combined", "core"):
        for mode in ("A", "B"):
            record = result["scene"][stream][mode]
            rows.append({"target": {"kind": "layout_scene", "id": "retained-task12-scene"},
                "channel": f"scene_{stream}_{mode}", "observation": record["value"],
                "status": record["status"]})
    return rows


def plan_context(checkpoint, walls, receipt, baseline):
    """Rebuild task12's exact member outlines from its validated compact checkpoint."""
    scope = checkpoint["scope"]
    numeric = {item["group_id"]: item for item in checkpoint["groups"]}
    groups, audit = [], []
    for admission in scope["admissions"]:
        identity = admission["group_id"]
        evidence = {item["member_id"]: item for item in admission["member_evidence"]}
        if (identity not in numeric or admission["status"] != "admitted"
                or sorted(evidence) != admission["member_ids"]
                or admission["member_ids"] != sorted(numeric[identity]["member_ids"])):
            raise ValueError("compact original group/member drawing roster differs")
        members = []
        for member_id in admission["member_ids"]:
            proof = evidence[member_id]
            if proof["status"] != "computed" or not shape(proof["footprint"]).is_valid:
                raise ValueError("retained original Body footprint is unavailable or invalid")
            # These fields are copied by the original _group_plan from the same
            # admission proof. Reusing them avoids reloading its large 3D mesh.
            members.append({"member_id": member_id, "status": proof["status"],
                "reason": proof.get("reason"), "geometry_refs": proof["geometry_refs"],
                "footprint": proof["footprint"]})
        groups.append({"group_id": identity, "code": None, "status": admission["status"],
            "reason": admission["reason"], "footprint": admission["footprint"], "members": members})
        audit.append({"group_id": identity, "numeric_source": numeric[identity]})
    plane = receipt["extraction"]["plane"]
    plan = {"scope_fingerprint": scope["content_fingerprint"], "domain_id": scope["domain"]["id"],
        "plane": plane, "units": "m", "domain": scope["polygon"],
        "groups": groups, "walls": _wall_plan(walls, plane, scope)}
    return SimpleNamespace(plan=plan, audit={"groups": audit}, table={"rows": old_rows(baseline)},
        manifest_sha256=checkpoint["source_manifest_sha256"])


def projected_intervals(geometry, start, direction):
    """Project connected material or positive-length contact without filling gaps."""
    intervals = []

    def append_component(part):
        """Retain polygon and line extents while zero-dimensional contacts add no length."""
        if part.is_empty:
            return
        if part.geom_type == "Polygon":
            coordinates = part.exterior.coords
        elif part.geom_type == "LineString" and part.length > 0:
            coordinates = part.coords
        else:
            for child in getattr(part, "geoms", ()):
                append_component(child)
            return
        stations = [(point[0] - start[0]) * direction[0] + (point[1] - start[1]) * direction[1]
                    for point in coordinates]
        if max(stations) > min(stations):
            intervals.append((min(stations), max(stations)))

    append_component(geometry)
    merged = []
    for low, high in sorted(intervals):
        if merged and low <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], high)
        else:
            merged.append([low, high])
    return merged


def interval_overlap(intervals, low, high):
    """Measure projected material within a gap without adding endpoint contacts."""
    return sum(max(0., min(high, right) - max(low, left)) for left, right in intervals)


def gap_contact_geometry(footprint, domain, start, direction, low, high):
    """Audit the closed gap band, retaining any zero-length domain contacts."""
    normal = (-direction[1], direction[0])
    transverse = [(point[0] - start[0]) * normal[0] + (point[1] - start[1]) * normal[1]
                  for point in footprint.envelope.exterior.coords]
    low_offset, high_offset = min(transverse), max(transverse)

    def point(station, offset):
        """Convert exact longitudinal/transverse band bounds to the common plan."""
        return (start[0] + station * direction[0] + offset * normal[0],
                start[1] + station * direction[1] + offset * normal[1])

    band = Polygon([point(low, low_offset), point(high, low_offset),
                    point(high, high_offset), point(low, high_offset)])
    material = footprint.intersection(band)
    contact = material.intersection(domain)
    return {"complete_body_gap_band_area_m2": material.area,
        "domain_contact_type": contact.geom_type, "domain_contact_area_m2": contact.area,
        "domain_contact_length_m": contact.length, "domain_contact_geometry": contact.__geo_interface__}


def wall_material_summary(saved, walls):
    """Distinguish true Body gaps from exclusions retained in the confirmed domain."""
    result = []
    domain = shape(saved.plan["domain"])
    admitted = sorted(item["wall_id"] for item in saved.plan["walls"] if item["scope_status"] == "admitted")
    for wall in saved.plan["walls"]:
        if wall["wall_id"] not in admitted:
            continue
        carrier, footprint = wall["carriers"][0], walls[wall["wall_id"]]
        start, end = carrier["start"], carrier["end"]
        length = hypot(end[0] - start[0], end[1] - start[1])
        direction = ((end[0] - start[0]) / length, (end[1] - start[1]) / length)
        components = list(footprint.geoms) if footprint.geom_type == "MultiPolygon" else [footprint]
        full = projected_intervals(footprint, start, direction)
        related = projected_intervals(footprint.intersection(domain), start, direction)
        support = sorted((item["start"], item["end"]) for item in wall["support_intervals"])
        if len(related) != len(support) or any(abs(actual - expected) > 1e-9
                for actual_pair, expected_pair in zip(support, related)
                for actual, expected in zip(actual_pair, expected_pair)):
            raise ValueError("drawn support differs from independently projected Body/domain contact")
        gaps = []
        for (_, low), (high, _) in zip(support, support[1:]):
            if high > low:
                material = interval_overlap(full, low, high)
                related_material = interval_overlap(related, low, high)
                if related_material > 1e-9:
                    raise ValueError("visible support gap contains independently proved related material")
                gaps.append({"start_m": low, "end_m": high, "length_m": high - low,
                    "complete_body_projection_material_overlap_m": material,
                    "domain_related_material_overlap_m": related_material,
                    "gap_kind": "complete_body_absence" if material <= 1e-9 else "confirmed_domain_exclusion",
                    "body_absence_within_independent_length_tolerance_1e_9_m": material <= 1e-9,
                    **gap_contact_geometry(footprint, domain, start, direction, low, high)})
        result.append({"label": f"W{admitted.index(wall['wall_id']) + 1:02d}", "wall_id": wall["wall_id"],
            "body_projection_components": len(components), "full_body_longitudinal_intervals_m": full,
            "independent_domain_related_intervals_m": related,
            "current_related_support_intervals_m": support, "gaps_within_related_support_envelope": gaps})
    return result


def wall_labels(ax, saved, walls, material):
    """Identify all eight contributing walls beside their real Body geometry."""
    center = shape(saved.plan["domain"]).centroid
    definitions = {item["wall_id"]: item for item in saved.plan["walls"]}
    for item in material:
        wall = definitions[item["wall_id"]]
        carrier = wall["carriers"][0]
        start, end = carrier["start"], carrier["end"]
        length = hypot(end[0] - start[0], end[1] - start[1])
        direction = ((end[0] - start[0]) / length, (end[1] - start[1]) / length)
        interval = max(wall["support_intervals"], key=lambda value: value["end"] - value["start"])
        station = (interval["start"] + interval["end"]) / 2
        point = (start[0] + station * direction[0], start[1] + station * direction[1])
        normal = (-direction[1], direction[0])
        if normal[0] * (point[0] - center.x) + normal[1] * (point[1] - center.y) < 0:
            normal = (-normal[0], -normal[1])
        label = ax.annotate(item["label"], point, xytext=(point[0] + .42 * normal[0], point[1] + .42 * normal[1]),
            ha="center", va="center", fontsize=7.5, color="#a43e29", zorder=10,
            bbox={"boxstyle": "round,pad=.17", "facecolor": "white", "edgecolor": "#e2b3a3", "lw": .5},
            arrowprops={"arrowstyle": "-", "lw": .55, "color": "#bc5137"})
        label.set_gid("contributing-wall-label:" + item["wall_id"])


def draw_plan(saved, data, walls, material, target):
    """Render current scores on unchanged metre geometry and check visible identities."""
    fig, axes = view.plt.subplots(1, 2, figsize=(20, 10), facecolor="white")
    fig.subplots_adjust(left=.045, right=.975, bottom=.22, top=.81, wspace=.10)
    fig.suptitle("本地趋势适配 / 家具与墙体综合", x=.045, y=.97, ha="left",
        fontsize=22, color="#16364a", weight="bold")
    fig.text(.045, .925, "完整墙体 Body 修正后重算 · 沿用原模型与原确认域", fontsize=11, color="#405a6a")
    fig.text(.045, .89, "37 个家具组 · 95 个原成员 · 8/8 入域墙参与加权 · 296/296 个组墙关系取得正权重",
        fontsize=10, color="#405a6a")
    bounds = view._bounds(saved, walls)
    artist_counts = {}
    for mode, ax in zip(("A", "B"), axes):
        view._plan_panel(ax, saved, data, walls, mode, "combined", bounds)
        wall_labels(ax, saved, walls, material)
        identifiers = [artist.get_gid() for artist in ax.get_children() if artist.get_gid()]
        counts = {kind: sum(item.startswith(mode + ":" + kind + ":") for item in identifiers)
            for kind in ("member", "wall-body", "label", "axis", "proved-support")}
        expected_supports = sum(len(item["support_intervals"]) for item in saved.plan["walls"])
        if counts != {"member": 95, "wall-body": 11, "label": 37, "axis": 37,
                      "proved-support": expected_supports}:
            raise ValueError("visible original geometry/label count differs: " + str(counts))
        artist_counts[mode] = counts
        count = sum(item.startswith("contributing-wall-label:") for item in identifiers)
        if count != 8:
            raise ValueError("not all eight contributing wall identities are visible")
        artist_counts[mode]["contributing-wall-label"] = count
    color_ax = fig.add_axes((.36, .157, .28, .015))
    bar = fig.colorbar(view.plt.cm.ScalarMappable(norm=view.colors.Normalize(0, 1), cmap=view.CMAP),
        cax=color_ax, orientation="horizontal", ticks=(0, .25, .5, .75, 1))
    bar.ax.tick_params(labelsize=8)
    bar.outline.set_edgecolor("#a9bac4")
    handles = [view.Patch(facecolor="#eff6f3", edgecolor="#448d7b", label="原确认域"),
        view.Patch(facecolor="#dce1e5", edgecolor="#5e6973", label="完整墙体 Body 投影"),
        view.Line2D([], [], color="#bc5137", lw=1.5, label="W01–W08：完整 Body 与域相关的材料支撑"),
        view.Patch(facecolor="#dce1e5", edgecolor="#aeb8c0", linestyle="--", label="域外墙"),
        view.Line2D([], [], color="#172b38", lw=.8, label="家具组 Analysis 主轴")]
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(.5, .083), ncol=3,
        frameon=False, fontsize=8.5, handlelength=2)
    fig.text(.045, .065, "颜色为每个家具组相对家具与墙的加权方向分数；高低表示方向适配，不表示整体布局质量。",
        fontsize=8.5, color="#405a6a")
    fig.text(.045, .039, "W03/W05 的 0.60 m 空隙为完整 Body 缺材；W04 的 0.15 m 间隙来自原确认域，仅端点接触，Body 本身连续。",
        fontsize=8.5, color="#405a6a")
    fig.text(.045, .016, "保留 Body 重算 · 非新宿主采集 · 原成员投影直接复用 task12 已验证输入 · 所有当前综合读数均完整",
        fontsize=7.5, color="#708390")
    try:
        fig.savefig(target, dpi=155, facecolor="white")
    finally:
        view.plt.close(fig)
    return bounds, artist_counts


def main():
    """Bind compact geometry and actual current-kernel output before exporting one plan."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, default=SOURCE_DIR)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--replace", action="store_true", help="Refresh this task-owned three-file drawing only")
    args = parser.parse_args()
    inputs = args.input_dir.resolve()
    output = (args.output_dir or inputs / "combined-plan").resolve()
    output.mkdir(parents=True, exist_ok=True)
    existing = {path.name for path in output.iterdir()}
    if existing and (not args.replace or not existing <= {"combined_AB.png", "scores-summary.json", "index.html"}):
        raise FileExistsError("refusing to overwrite an existing minimal plan")
    receipt = read_json(inputs / "replay-receipt.json")
    checkpoint_path = P / "task-12-validated-inputs.json"
    if digest(checkpoint_path) != receipt["extraction"]["checkpoint_sha256"]:
        raise ValueError("task12 compact input checkpoint differs")
    for name in ("numerical-result.json", "corrected-wall-facts.json", "independent-check.json"):
        if digest(inputs / name) != receipt["files"][name]["sha256"]:
            raise ValueError("current result artifact differs: " + name)
    checkpoint = read_json(checkpoint_path)
    result, baseline = read_json(inputs / "numerical-result.json"), read_json(BASELINE / "numerical-result.json")
    baseline_summary = read_json(BASELINE / "scores-summary.json")
    if sha256(json_bytes({"nodes": baseline["nodes"], "scene": baseline["scene"]})).hexdigest() != baseline_summary["current_nodes_and_scene_sha256"]:
        raise ValueError("task12 numerical baseline differs from its published score binding")
    facts = read_json(inputs / "corrected-wall-facts.json")
    walls = {item["wall_id"]: item for item in facts}
    replay = load_module("body_replay_plan_source", SOURCE_DIR / "replay_wall_bodies.py")
    records, extraction = replay.selected_bodies(checkpoint)
    if extraction != receipt["extraction"]:
        raise ValueError("selected complete wall Body geometry differs from numerical replay")
    body_shapes = {item["wall_id"]: shape(item["body_projection"]["geometry"]) for item in records}
    if set(body_shapes) != set(walls):
        raise ValueError("wall drawing geometry roster differs")
    saved = plan_context(checkpoint, walls, receipt, baseline)
    binder = load_module("body_replay_plan_binding", P / "task-12-render-scored-plan.py")
    data, comparisons, scene_comparisons = binder._bound_data(saved, result)
    coverage = binder._coverage(saved, result)
    material = wall_material_summary(saved, body_shapes)
    observed_gaps = {item["label"]: [gap["gap_kind"] for gap in item["gaps_within_related_support_envelope"]]
                     for item in material if item["gaps_within_related_support_envelope"]}
    if observed_gaps != {"W03": ["complete_body_absence"] * 3,
                         "W04": ["confirmed_domain_exclusion"], "W05": ["complete_body_absence"]}:
        raise ValueError("actual gap evidence differs from the specific displayed caption")
    w04_gap = next(item for item in material if item["label"] == "W04")["gaps_within_related_support_envelope"][0]
    if (w04_gap["domain_contact_type"] != "MultiPoint"
            or w04_gap["domain_contact_area_m2"] != 0 or w04_gap["domain_contact_length_m"] != 0):
        raise ValueError("W04 no longer has the independently observed endpoint-only domain relation")
    if (coverage["walls_with_positive_weighted_contribution"] != 8
            or any(node["combined"][mode]["status"] != "computed" for node in result["nodes"] for mode in ("A", "B"))):
        raise ValueError("corrected combined coverage is incomplete")
    with view.plt.rc_context({"font.family": view._font(), "axes.unicode_minus": False, "text.parse_math": False}):
        bounds, artist_counts = draw_plan(saved, data, body_shapes, material, output / "combined_AB.png")
    summary = {"schema": "retained-corrected-body-combined-plan/1", "status": "pass",
        "renderer_sha256": digest(Path(__file__)),
        "native_capture_performed": False, "new_domain_confirmation": False, "bounds_m": bounds,
        "input_numerical_result_sha256": digest(inputs / "numerical-result.json"),
        "baseline_numerical_result_sha256": digest(BASELINE / "numerical-result.json"),
        "source_manifest_sha256": saved.manifest_sha256, "checkpoint_sha256": digest(checkpoint_path),
        "current_code_sha256": receipt["code_sha256"], "coverage": coverage, "visible_artist_counts": artist_counts,
        "wall_material_support": material,
        "geometry_policy": "Exact task12 original member Body footprints; current selected complete wall triangle projection unions",
        "groups": {identity: {"label": value["label"], "channels": {key: item for key, item in value["channels"].items()
            if key.startswith("combined_")}} for identity, value in comparisons.items()},
        "scene": {key: item for key, item in scene_comparisons.items() if key.startswith("scene_combined_")},
        "rendered_file": {"bytes": (output / "combined_AB.png").stat().st_size,
            "sha256": digest(output / "combined_AB.png")}}
    (output / "scores-summary.json").write_bytes(json_bytes(summary))
    scene_rows = "".join(f"<tr><td>{mode}</td><td>{baseline['scene']['combined'][mode]['value']:.6f}</td>"
        f"<td>{result['scene']['combined'][mode]['value']:.6f}</td><td>37/37 完整</td></tr>" for mode in ("A", "B"))
    wall_rows = "".join(f"<tr><td>{item['label']}</td><td>{item['wall_id'].removeprefix('ifc-object:')}</td>"
        f"<td>{sum(right - left for left, right in item['current_related_support_intervals_m']):.3f} m</td>"
        f"<td>{sum(gap['gap_kind'] == 'complete_body_absence' for gap in item['gaps_within_related_support_envelope'])}</td>"
        f"<td>{sum(gap['gap_kind'] == 'confirmed_domain_exclusion' for gap in item['gaps_within_related_support_envelope'])}</td>"
        '<td>37/37</td></tr>' for item in material)
    html = ('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>墙体 Body 修正后综合平面</title>'
        '<style>body{max-width:1600px;margin:24px auto;padding:0 18px;font:16px/1.6 sans-serif;color:#173548}'
        'img{width:100%;height:auto}table{border-collapse:collapse}td,th{padding:8px 18px;border:1px solid #ccd8df}</style>'
        '<h1>墙体 Body 修正后综合平面</h1><p>同一实际模型的保留几何重算。37 组、95 成员；8/8 入域墙参与加权，296/296 组墙关系取得正权重。</p>'
        '<img src="combined_AB.png" alt="修正墙体贡献后的家具与墙体综合 A/B 平面">'
        '<table><tr><th>模式</th><th>此前综合值</th><th>本次综合值</th><th>组覆盖</th></tr>' + scene_rows + '</table>'
        '<p>A：越平行越高。B：平行或垂直越高，斜交越低。颜色显示各组的方向适配分数。</p>'
        '<p>墙支撑使用完整三维 Body 投影与域相关的材料。W03 的三个、W05 的一个 0.60 m 纵向空隙在完整 Body 中无材料。'
        'W04 的 Body 连续；0.15 m 间隔位于原确认域排除处，与域仅两端点接触，长度与面积均为 0。'
        '该间隔保留原 B4 域关系的限制，并非缺少墙体方向、也不是 Body 贯穿全高的窗洞。'
        '有上下实体且与域相关的窗口可提供连续支撑。本次未扩大域、未回填，未新采集宿主。</p>'
        '<table><tr><th>墙标记</th><th>原墙 GlobalId</th><th>相关支撑长度</th><th>Body 真实间隙数</th><th>域关系间隙数</th><th>正权重组数</th></tr>' + wall_rows + '</table>'
        '<p>数值与原成员、墙体、当前状态的绑定检查：<a href="scores-summary.json">scores-summary.json</a></p></html>')
    (output / "index.html").write_text(html, encoding="utf-8")
    print(json.dumps({"stage": "minimal_combined_plan_pass", "output": str(output),
        "coverage": coverage, "visible_artist_counts": artist_counts}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
