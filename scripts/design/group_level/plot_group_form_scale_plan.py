"""Place saved Form + Scale observations directly on authenticated model plans.

This design renderer only consumes accepted viewer facts and saved Analysis
footprints. It does not calculate metrics, sample geometry, or infer distance.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.colors import Normalize
from matplotlib.path import Path as PlotPath
from matplotlib.patches import Patch, PathPatch
import matplotlib.patheffects as effects
import numpy as np
from shapely.geometry import LinearRing

from plot_group_form_scale_results import _load_view


INK = "#24394a"
REFERENCE = "#bce3de"
UNKNOWN = "#f3dfa1"
DIFFERENT = "#e4b590"
BACKGROUND = "#edf0f2"


def _hash(path):
    """Return a content hash for the exact file recorded in the figure receipt."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _quantity(quantity):
    """Read a published finite scalar without filling missing states with zero."""
    value = quantity.get("value") if isinstance(quantity, dict) else None
    return value if isinstance(quantity, dict) and quantity.get("status") == "computed" and isinstance(value, (int, float)) and math.isfinite(value) else None


def _number(quantity, digits=3):
    """Format a saved value while retaining an explicit gap for missing facts."""
    value = _quantity(quantity)
    return f"{value:.{digits}f}" if value is not None else "不可用"


def _font():
    """Use the installed CJK font so source-plan annotations remain readable."""
    candidate = Path("C:/Windows/Fonts/msyh.ttc")
    if candidate.exists():
        font_manager.fontManager.addfont(str(candidate))
        return font_manager.FontProperties(fname=str(candidate)).get_name()
    return "DejaVu Sans"


def _polygon_path(polygons):
    """Preserve exterior and hole rings in a single compound footprint path."""
    vertices, codes = [], []
    for polygon in polygons:
        # Opposite winding is needed because Matplotlib uses nonzero fill.
        for index, ring in enumerate([polygon["exterior"], *polygon.get("holes", [])]):
            points = np.asarray(ring, dtype=float)
            # Robust orientation avoids cancellation for tiny source holes at
            # large world coordinates; the stored vertices remain unchanged.
            if LinearRing(points).is_ccw != (index == 0):
                points = points[::-1]
            vertices.extend(points.tolist())
            codes.extend([PlotPath.MOVETO] + [PlotPath.LINETO] * (len(points) - 2) + [PlotPath.CLOSEPOLY])
    return PlotPath(vertices, codes)


def _footprint(ax, member, color, *, edge=INK, width=.55, hatch=None, zorder=2):
    """Draw the complete saved projected surface union at its true coordinates."""
    patch = PathPatch(_polygon_path(member["footprints"]), facecolor=color,
                      edgecolor=edge, linewidth=width, hatch=hatch, zorder=zorder)
    patch.set_gid(member["id"])
    ax.add_patch(patch)


def _group_bounds(group_id, geometry):
    """Return an annotation envelope without moving or resizing model geometry."""
    boxes = [member["plan_bounds"] for member in geometry["members"] if member["group_id"] == group_id]
    return [min(box[0] for box in boxes), min(box[1] for box in boxes),
            max(box[2] for box in boxes), max(box[3] for box in boxes)]


def _label(ax, text, point, *, size=8, color=INK, weight="normal", offset=(0, 0)):
    """Anchor readable display text to an actual model location."""
    artist = ax.annotate(text, point, xytext=offset, textcoords="offset points",
                         ha="center", va="center", fontsize=size, color=color,
                         weight=weight, zorder=8, annotation_clip=False)
    artist.set_path_effects([effects.withStroke(linewidth=2.8, foreground="white")])
    return artist


def _base(geometry, title, subtitle):
    """Build one shared equal-scale plane with its original metre coordinates."""
    fig, ax = plt.subplots(figsize=(15, 12))
    fig.subplots_adjust(left=.07, right=.91, top=.86, bottom=.13)
    fig.text(.07, .955, title, fontsize=22, color=INK, weight="bold")
    fig.text(.07, .919, subtitle, fontsize=11, color="#526779")
    boxes = [member["plan_bounds"] for member in geometry["members"]]
    bounds = [min(box[0] for box in boxes), min(box[1] for box in boxes),
              max(box[2] for box in boxes), max(box[3] for box in boxes)]
    ax.set(xlim=(bounds[0] - .55, bounds[2] + .55), ylim=(bounds[1] - .6, bounds[3] + .6),
           xlabel="分析平面轴 1（米）", ylabel="分析平面轴 2（米）")
    ax.set_aspect("equal", adjustable="box")
    ax.tick_params(colors="#6c7c88", labelsize=9)
    ax.set_axisbelow(True)
    ax.grid(color="#e4e9ed", linewidth=.55)
    for spine in ax.spines.values():
        spine.set_color("#d1d9df")
    fig.text(.07, .05, "真实模型摆位 · 37 原组 / 95 原成员 · Analysis / MassPatch 替身源面投影；非原详细 Body", fontsize=10, color="#526779")
    fig.text(.07, .027, "全部轮廓共用原世界米制坐标，仅投影一次。颜色读取已发布结果；图面不产生距离、邻域或新评分。", fontsize=9, color="#526779")
    return fig, ax


def _pair_lookup(payload, reference):
    """Index existing pairs around one explicit original group, keeping self absent."""
    lookup = {}
    for pair in payload["pairs"]:
        if pair["group_a"] == reference:
            lookup[pair["group_b"]] = pair
        elif pair["group_b"] == reference:
            lookup[pair["group_a"]] = pair
    return lookup


def _save(fig, output, stem, records, description, facts):
    """Export the exact plane as a standalone PNG and vector SVG with provenance."""
    files = []
    for suffix in ("png", "svg"):
        path = output / f"{stem}.{suffix}"
        fig.savefig(path, dpi=180, facecolor="white")
        files.append({"name": path.name, "sha256": _hash(path), "bytes": path.stat().st_size})
    plt.close(fig)
    records.append({"id": stem, "description": description, "files": files, "displayed_facts": facts})


def _df_plan(payload, geometry, reference, output, records):
    """Color actual footprints by published DF against the chosen original group."""
    group = next(group for group in payload["groups"] if group["id"] == reference)
    pairs = _pair_lookup(payload, reference)
    fig, ax = _base(geometry, f"模型平面 · 组间形态差异 DF", f"参照组：{group['label']}（绿色斜线）   |   每组家具的填色 = 与该参照组的已发布 DF")
    cmap, norm = matplotlib.colormaps["Blues"], Normalize(0, math.sqrt(2))
    facts = []
    for member in geometry["members"]:
        pair = pairs.get(member["group_id"])
        value = _quantity({"status": pair["form"]["status"], "value": pair["form"]["observation"]}) if pair else None
        own = member["group_id"] == reference
        color = REFERENCE if own else cmap(norm(value)) if value is not None else "#ddd4de"
        _footprint(ax, member, color, hatch="///" if own else None, width=1 if own else .55)
    for other in payload["groups"]:
        box, pair = _group_bounds(other["id"], geometry), pairs.get(other["id"])
        value = _quantity({"status": pair["form"]["status"], "value": pair["form"]["observation"]}) if pair else None
        text = f"{other['label']}\n参照" if other["id"] == reference else f"{other['label']}\n{value:.3f}" if value is not None else f"{other['label']}\n不可用"
        _label(ax, text, ((box[0] + box[2]) / 2, box[3]), size=7.6, weight="bold", offset=(0, 10))
        facts.append({"group_id": other["id"], "label": other["label"], "pair_id": pair["id"] if pair else None, "DF": value, "self_unpublished": other["id"] == reference})
    bar = fig.colorbar(matplotlib.cm.ScalarMappable(norm=norm, cmap=cmap), ax=ax, fraction=.027, pad=.025, shrink=.76)
    bar.set_label("DF · 越大形态差异越大", color=INK)
    bar.set_ticks([0, .25, .5, .75, 1, math.sqrt(2)], labels=["0", "0.25", "0.5", "0.75", "1", "√2"])
    fig.legend(handles=[Patch(facecolor=REFERENCE, edgecolor=INK, hatch="///", label=f"{group['label']} 参照自身：未发布自比较")], loc="upper left", bbox_to_anchor=(.07, .899), frameon=False, fontsize=10)
    _save(fig, output, "df_plan", records, "Saved DF against one explicit original reference, placed on actual source footprints; fixed 0…sqrt(2).", facts)


def _composition_plan(payload, geometry, reference, output, records):
    """Map categorical published composition conclusions onto real furniture."""
    group = next(group for group in payload["groups"] if group["id"] == reference)
    pairs = _pair_lookup(payload, reference)
    colors = {"same": "#97cbb3", "different": DIFFERENT, "unknown": UNKNOWN, "not_available": "#ddd4de"}
    names = {"same": "同", "different": "异", "unknown": "? 未知", "not_available": "不可用"}
    fig, ax = _base(geometry, "模型平面 · 构成关系", f"参照组：{group['label']}（绿色斜线）   |   直接显示型号—有效规格构成结论，未知保留为未知")
    facts = []
    for member in geometry["members"]:
        pair = pairs.get(member["group_id"])
        conclusion = (pair["composition"].get("observation") or {}).get("conclusion", "not_available") if pair else None
        own = member["group_id"] == reference
        _footprint(ax, member, REFERENCE if own else colors.get(conclusion, "#ddd4de"), hatch="///" if own else ".." if conclusion == "unknown" else None)
    for other in payload["groups"]:
        box, pair = _group_bounds(other["id"], geometry), pairs.get(other["id"])
        conclusion = (pair["composition"].get("observation") or {}).get("conclusion", "not_available") if pair else None
        text = f"{other['label']}\n参照" if other["id"] == reference else f"{other['label']}\n{names.get(conclusion, '不可用')}"
        _label(ax, text, ((box[0] + box[2]) / 2, box[3]), size=7.6, weight="bold", offset=(0, 10))
        facts.append({"group_id": other["id"], "pair_id": pair["id"] if pair else None, "conclusion": conclusion})
    handles = [Patch(facecolor=REFERENCE, edgecolor=INK, hatch="///", label="参照自身：未发布"),
               Patch(facecolor=DIFFERENT, edgecolor=INK, label="异：different"),
               Patch(facecolor=UNKNOWN, edgecolor=INK, hatch="..", label="?：unknown"),
               Patch(facecolor=colors["same"], edgecolor=INK, label="同：same（本次 0 对）")]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(.07, .899), frameon=False, ncol=4, fontsize=10)
    _save(fig, output, "composition_plan", records, "Published composition categories relative to the explicit reference, with unknown and unpublished self distinguished.", facts)


def _description_plan(payload, geometry, output, records):
    """Show original group counts and each member height in their actual places."""
    member_facts = {member["id"]: member for group in payload["groups"] for member in group["members"]}
    heights = [_quantity(member["H"]) for member in member_facts.values()]
    upper = max(value for value in heights if value is not None)
    cmap, norm = matplotlib.colormaps["YlGnBu"], Normalize(0, upper)
    fig, ax = _base(geometry, "模型平面 · 原组与成员描述", "组号 / 原成员数标在各组原位；家具内数字为该成员已发布 H（米），不合成为组平均值")
    facts = []
    for member in geometry["members"]:
        source = member_facts[member["id"]]
        value = _quantity(source["H"])
        _footprint(ax, member, cmap(norm(value)) if value is not None else "#ddd4de")
        _label(ax, f"{value:.2f}" if value is not None else "?", member["label_point_m"], size=6.4)
        facts.append({"member_id": member["id"], "group_id": member["group_id"], "H": source["H"], "L": source["L"], "W": source["W"]})
    for group in payload["groups"]:
        box = _group_bounds(group["id"], geometry)
        _label(ax, f"{group['label']}\n{group['member_count']} 件", ((box[0] + box[2]) / 2, box[3]), size=7.6, weight="bold", offset=(0, 11))
    bar = fig.colorbar(matplotlib.cm.ScalarMappable(norm=norm, cmap=cmap), ax=ax, fraction=.027, pad=.025, shrink=.76)
    bar.set_label("成员 H（米）· 全部成员共用 0 起点", color=INK)
    _save(fig, output, "group_description_plan", records, "All original group counts and published member heights at their true model positions. Complete H/L/W retained in the manifest and interactive plan.", facts)


def _member_plan(payload, geometry, reference, target, row_index, output, records):
    """Anchor one complete canonical member relation to its actual two footprints."""
    pairs = _pair_lookup(payload, reference)
    pair = pairs[target]
    row = pair["relations"]["rows"][row_index]
    groups = {group["id"]: group for group in payload["groups"]}
    label_a, label_b = groups[pair["group_a"]]["label"], groups[pair["group_b"]]["label"]
    member_labels = {member["id"]: f"{group['label']}.{i}" for group in payload["groups"] for i, member in enumerate(group["members"], 1)}
    fig, ax = _base(geometry, "模型平面 · 成员形态与尺度", f"显示 {label_a} / {label_b} 的一行原成员关系；A / B 按已发布 canonical 组对方向，B/A 不随参照切换而倒置")
    # Reserve a separate strip for relation facts so they cannot cover metre axes.
    fig.subplots_adjust(bottom=.18)
    lookup = {member["id"]: member for member in geometry["members"]}
    colors = {row["member_a"]: "#4d92c8", row["member_b"]: "#e39b51"}
    for member in geometry["members"]:
        selected = member["id"] in colors
        _footprint(ax, member, colors.get(member["id"], BACKGROUND), edge=INK if selected else "#aab5bc", width=1.8 if selected else .4, zorder=4 if selected else 2)
    for group in payload["groups"]:
        box = _group_bounds(group["id"], geometry)
        _label(ax, group["label"], ((box[0] + box[2]) / 2, box[3]), size=7.5, offset=(0, 8))
    for side, key, shift in (("A", "member_a", (-95, -45)), ("B", "member_b", (95, 45))):
        member = lookup[row[key]]
        text = f"{side} · {member_labels[row[key]]}\n" + " / ".join(f"{axis} {_number(row[axis+'_'+side])}" for axis in ("H", "L", "W")) + " m"
        ax.annotate(text, member["label_point_m"], xytext=shift, textcoords="offset points", fontsize=9, color=INK,
                    ha="center", va="center", zorder=10,
                    bbox={"boxstyle": "round,pad=.5", "fc": "white", "ec": colors[row[key]], "lw": 1.6},
                    arrowprops={"arrowstyle": "-", "color": colors[row[key]], "lw": 1.5})
    ratios = "    ".join(f"r{axis} = {_number(row['r'+axis], 6)}" for axis in ("H", "L", "W"))
    fig.text(.09, .103, f"{member_labels[row['member_a']]} → {member_labels[row['member_b']]}    cF = {_number(row['cF'], 6)}（0…√2）      B/A：{ratios}", fontsize=11, color=INK,
             bbox={"boxstyle": "round,pad=.6", "fc": "#f4f7fa", "ec": "#d6e0e8"})
    _save(fig, output, "member_form_scale_plan", records, "One exact saved canonical member row, with both original endpoints and their substitute dimensions marked on the complete real model plan.", {"pair_id": pair["id"], "row_index": row_index, "row": row})


def main(argv=None):
    """Render four actual model-plan overlays from saved facts and geometry."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--view-dir", type=Path, required=True)
    parser.add_argument("--geometry", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--reference", default="G01")
    parser.add_argument("--target", default="G02")
    parser.add_argument("--row-index", type=int, default=0)
    args = parser.parse_args(argv)
    payload, receipt = _load_view(args.view_dir)
    geometry = json.loads(args.geometry.read_text(encoding="utf-8-sig"))
    published_owners = {member["id"]: group["id"] for group in payload["groups"] for member in group["members"]}
    published_ids = set(published_owners)
    geometry_owners = {member["id"]: member["group_id"] for member in geometry["members"]}
    if geometry_owners != published_owners or len(geometry["members"]) != len(published_ids):
        raise ValueError("plan geometry does not preserve the published original member scope")
    if geometry["source_identity"] != payload["source_identity"]:
        raise ValueError("plan geometry source identity differs from published facts")
    if geometry.get("coordinate_units") != "m" or geometry.get("analysis_plane", {}).get("origin") != payload["origin"] or geometry.get("analysis_plane", {}).get("basis") != payload["basis"]:
        raise ValueError("plan geometry differs from the published metre plane")
    labels = {group["label"]: group["id"] for group in payload["groups"]}
    reference, target = labels[args.reference], labels[args.target]
    if reference == target:
        raise ValueError("select two distinct original groups")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    records = []
    with plt.rc_context({"font.family": _font(), "axes.unicode_minus": False, "text.parse_math": False,
                         "svg.fonttype": "path"}):
        _df_plan(payload, geometry, reference, args.output_dir, records)
        _composition_plan(payload, geometry, reference, args.output_dir, records)
        _description_plan(payload, geometry, args.output_dir, records)
        _member_plan(payload, geometry, reference, target, args.row_index, args.output_dir, records)
    manifest = {"schema": "group-form-scale-static-plan/v1", "source_identity": payload["source_identity"],
                "reference_group": reference, "selected_pair_target": target, "selected_member_row": args.row_index,
                "source_view_receipt": receipt, "geometry_sha256": _hash(args.geometry),
                "script_sha256": _hash(Path(__file__)), "original_groups": len(payload["groups"]),
                "original_members": len(published_ids), "published_pairs": len(payload["pairs"]),
                "member_rows": sum(len(pair["relations"]["rows"]) for pair in payload["pairs"]),
                "geometry_scope": "complete selected Analysis triangles projected in their shared original metre plane",
                "normalization": "DF/cF fixed 0..sqrt(2); member H shown in metres on a zero-based linear scale",
                "figures": records}
    path = args.output_dir / "plan_static_manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps({"manifest": str(path), "figures": len(records), "original_groups": len(payload["groups"]), "original_members": len(published_ids)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
