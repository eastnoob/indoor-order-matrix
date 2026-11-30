"""Place saved Form + Scale observations directly on authenticated model plans.

This design renderer only consumes accepted viewer facts and saved Analysis
footprints. It does not calculate metrics, sample geometry, or infer distance.
"""

from __future__ import annotations

import argparse
import hashlib
import html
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
from PIL import Image, ImageDraw, ImageFont

try:
    from . import form_scale_display_semantics as display_semantics
    from .plot_group_form_scale_results import _df_range, _load_view
    from .view_group_form_scale_plan import validate_plan_geometry
except ImportError:
    import form_scale_display_semantics as display_semantics
    from plot_group_form_scale_results import _df_range, _load_view
    from view_group_form_scale_plan import validate_plan_geometry


INK = "#24394a"
REFERENCE = "#bce3de"
UNKNOWN = "#fff1cc"
DIFFERENT = "#9fc9e4"
SAME = "#b7dcca"
MISSING = "#dfb6c7"
BACKGROUND = "#edf0f2"
SCORE_TITLES = {"form": "成员形态相似度", "composition": "构成相似度",
                "overall": "家具组综合相似度", "paired": "已配对家具相似度"}
SCORE_STATES = {"not_evaluated": "未计算", "not_available": "不可用", "invalid": "无效",
                "partial": "部分覆盖", "unpublished": "未发布"}


def _hash(path):
    """Return a content hash for the exact file recorded in the figure receipt."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _quantity(quantity):
    """Read a published finite scalar without filling missing states with zero."""
    value = quantity.get("value") if isinstance(quantity, dict) else None
    return value if isinstance(quantity, dict) and quantity.get("status") == "computed" and isinstance(value, (int, float)) and math.isfinite(value) else None


def _number(quantity, digits=3):
    """Format a saved value or its published evidence state."""
    value = _quantity(quantity)
    status = quantity.get("status") if isinstance(quantity, dict) else None
    return f"{value:.{digits}f}" if value is not None else SCORE_STATES.get(status, "不可用")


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


def _scope_caption(payload):
    """Keep nominal catalog counts distinct from original placement instances."""
    counts = payload["display_semantics"]["counts"]
    return (f"{counts['nominal_types']} 种名义型号 / {counts['nominal_compositions']} 种名义组合 / "
            f"{counts['group_instances']} 个摆放组实例 / {counts['member_instances']} 件成员实例")


def _base(geometry, title, subtitle, payload):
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
    fig.text(.07, .05, _scope_caption(payload) + " · Analysis / MassPatch 替身源面投影", fontsize=10, color="#526779")
    fig.text(.07, .027, "G 为原摆放组实例；T 为名义家具型号；C 为型号数量组合。名义组合相同不证明有效规格相同。", fontsize=9, color="#526779")
    return fig, ax


def _catalog_legend(fig, payload, kind):
    """Place a categorical nominal catalog outside the actual furniture plane."""
    fig.set_size_inches(18, 12)
    fig.subplots_adjust(right=.74)
    entries = payload["display_semantics"][kind]
    if kind == "types":
        labels = [f"{item['label']}\n{item['member_count']} 件成员实例" for item in entries]
        title = "名义家具型号（已有 type_ref）"
    else:
        labels = [f"{item['label']}\n{item['group_count']} 个摆放组实例" for item in entries]
        title = "名义组合（型号及其数量）"
    fig.legend(handles=[Patch(facecolor=item["color"], edgecolor=INK, label=label)
                        for item, label in zip(entries, labels)],
               title=title, loc="upper left", bbox_to_anchor=(.755, .865),
               frameon=False, fontsize=10, title_fontsize=11, labelspacing=1.6)
    counts = payload["display_semantics"]["counts"]
    fig.text(.765, .58, "G01… 为摆放组实例编号。\nT / C 是名义描述分类。\n"
             f"{counts['unqualified_variant_members']} 件成员有效规格未资格化；\n"
             "同 C 仍不能据此判为 same。\n\n全部轮廓保持原世界米制位置。\n未读取 IFC、重采样或新增评分。",
             fontsize=10, color="#526779", linespacing=1.7)


def _furniture_type_plan(payload, geometry, output, records):
    """Color every saved member footprint by its shared nominal furniture type."""
    fig, ax = _base(geometry, "模型平面 · 名义家具型号", "逐件标注原成员 Gxx.n 与 T 型号；颜色仅来自已有 type_ref，不由 DF 或尺寸推断。", payload)
    source_members = {member["id"]: member for group in payload["groups"] for member in group["members"]}
    types = {item["id"]: item for item in payload["display_semantics"]["types"]}
    facts = []
    for member in geometry["members"]:
        source = source_members[member["id"]]
        type_id = source["display"]["nominal_type_id"]
        color = types.get(type_id, {}).get("color", MISSING)
        _footprint(ax, member, color, hatch=".." if type_id is None else None)
        _label(ax, f"{source['display']['label']}\n{type_id or '型号未知'}", member["label_point_m"], size=6.2)
        facts.append({"member_id": member["id"], "group_id": member["group_id"],
                      "label": source["display"]["label"], "nominal_type_id": type_id,
                      "type_ref": source.get("type_ref"), "variant_ref": source.get("variant_ref"), "color": color})
    _catalog_legend(fig, payload, "types")
    _save(fig, output, "furniture_type_plan", records,
          "Nominal furniture types from existing type_ref on every actual member footprint. Gxx.n identifies a member instance and T identifies its nominal type; effective variant equality is not inferred.", facts)


def _nominal_composition_plan(payload, geometry, output, records):
    """Color placement instances by exact saved nominal type-count composition."""
    fig, ax = _base(geometry, "模型平面 · 名义型号数量组合", "同 C 只表示已有型号与件数相同；每个 G 仍是独立摆放实例，有效规格未知继续保留。", payload)
    groups = {group["id"]: group for group in payload["groups"]}
    compositions = {item["id"]: item for item in payload["display_semantics"]["compositions"]}
    facts = []
    for member in geometry["members"]:
        composition_id = groups[member["group_id"]]["display"]["nominal_composition_id"]
        _footprint(ax, member, compositions.get(composition_id, {}).get("color", MISSING),
                   hatch=".." if composition_id is None else None)
    for group in payload["groups"]:
        composition_id = group["display"]["nominal_composition_id"]
        box = _group_bounds(group["id"], geometry)
        _label(ax, f"{composition_id or '组合未知'} · 实例 {group['label']}\n{group['member_count']} 件",
               ((box[0] + box[2]) / 2, box[3]), size=7.5, weight="bold", offset=(0, 10))
        facts.append({"group_id": group["id"], "label": group["label"],
                      "nominal_composition_id": composition_id,
                      "nominal_type_counts": compositions.get(composition_id, {}).get("type_counts"),
                      "member_count": group["member_count"]})
    _catalog_legend(fig, payload, "compositions")
    type_names = "\n".join(f"{item['id']} = {item['name']}" for item in payload["display_semantics"]["types"])
    fig.text(.765, .37, type_names, fontsize=9, color=INK, linespacing=1.8)
    _save(fig, output, "nominal_composition_plan", records,
          "Exact nominal type-count compositions on original placement group instances. C is a nominal descriptor, distinct from the separately published type/effective-variant composition conclusion; matching C never converts unknown to same.", facts)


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
    observed = _df_range(payload)
    observed_text = f"{observed[0]:.6g}…{observed[1]:.6g}" if observed[0] is not None else "不可用"
    fig, ax = _base(geometry, "模型平面 · 连续形态差异 DF", f"参照实例 {group['label']}（绿色斜线） · 理论量尺 0…√2；全作用域实测 {observed_text}", payload)
    cmap, norm = matplotlib.colormaps["Blues"], Normalize(0, math.sqrt(2))
    facts = []
    for member in geometry["members"]:
        pair = pairs.get(member["group_id"])
        value = _quantity({"status": pair["form"]["status"], "value": pair["form"]["observation"]}) if pair else None
        own = member["group_id"] == reference
        color = REFERENCE if own else cmap(norm(value)) if value is not None else MISSING
        _footprint(ax, member, color, hatch="///" if own else None, width=1 if own else .55)
    for other in payload["groups"]:
        box, pair = _group_bounds(other["id"], geometry), pairs.get(other["id"])
        value = _quantity({"status": pair["form"]["status"], "value": pair["form"]["observation"]}) if pair else None
        text = f"实例 {other['label']}\n参照" if other["id"] == reference else f"实例 {other['label']}\n{value:.3f}" if value is not None else f"实例 {other['label']}\n不可用"
        _label(ax, text, ((box[0] + box[2]) / 2, box[3]), size=7.6, weight="bold", offset=(0, 10))
        facts.append({"group_id": other["id"], "label": other["label"], "pair_id": pair["id"] if pair else None, "DF": value, "self_unpublished": other["id"] == reference})
    bar = fig.colorbar(matplotlib.cm.ScalarMappable(norm=norm, cmap=cmap), ax=ax, fraction=.027, pad=.025, shrink=.76)
    bar.set_label("DF 连续数值 · 越大形态差异越大；不表示类型分类", color=INK)
    bar.set_ticks([0, .25, .5, .75, 1, math.sqrt(2)], labels=["0", "0.25", "0.5", "0.75", "1", "√2"])
    fig.legend(handles=[Patch(facecolor=REFERENCE, edgecolor=INK, hatch="///", label=f"{group['label']} 参照自身：未发布自比较")], loc="upper left", bbox_to_anchor=(.07, .899), frameon=False, fontsize=10)
    _save(fig, output, "df_plan", records, "Continuous saved DF against one explicit original placement instance, placed on actual source footprints. The fixed theoretical 0…sqrt(2) ruler is distinct from its observed range and does not classify furniture.", facts)


def _composition_plan(payload, geometry, reference, output, records):
    """Map categorical published composition conclusions onto real furniture."""
    group = next(group for group in payload["groups"] if group["id"] == reference)
    pairs = _pair_lookup(payload, reference)
    colors = {"same": SAME, "different": DIFFERENT, "unknown": UNKNOWN, "not_available": MISSING}
    names = {"same": "同", "different": "异", "unknown": "? 未知", "not_available": "不可用"}
    fig, ax = _base(geometry, "模型平面 · 已发布型号／有效规格构成结论", f"参照实例 {group['label']}（绿色斜线） · 保存的 same / different / unknown；与名义 C 组合分类分别显示", payload)
    facts = []
    for member in geometry["members"]:
        pair = pairs.get(member["group_id"])
        conclusion = (pair["composition"].get("observation") or {}).get("conclusion", "not_available") if pair else None
        own = member["group_id"] == reference
        _footprint(ax, member, REFERENCE if own else colors.get(conclusion, MISSING), hatch="///" if own else ".." if conclusion == "unknown" else None)
    for other in payload["groups"]:
        box, pair = _group_bounds(other["id"], geometry), pairs.get(other["id"])
        conclusion = (pair["composition"].get("observation") or {}).get("conclusion", "not_available") if pair else None
        text = f"实例 {other['label']}\n参照" if other["id"] == reference else f"实例 {other['label']}\n{names.get(conclusion, '不可用')}"
        _label(ax, text, ((box[0] + box[2]) / 2, box[3]), size=7.6, weight="bold", offset=(0, 10))
        facts.append({"group_id": other["id"], "pair_id": pair["id"] if pair else None, "conclusion": conclusion})
    handles = [Patch(facecolor=REFERENCE, edgecolor=INK, hatch="///", label="参照自身：未发布"),
               Patch(facecolor=DIFFERENT, edgecolor=INK, label="异：different"),
               Patch(facecolor=UNKNOWN, edgecolor=INK, hatch="..", label="?：unknown"),
               Patch(facecolor=colors["same"], edgecolor=INK, label="同：same")]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(.07, .899), frameon=False, ncol=4, fontsize=10)
    _save(fig, output, "composition_plan", records, "Saved type/effective-variant composition conclusions relative to an explicit placement instance. Unknown and unpublished self remain distinct; matching nominal C does not establish same.", facts)


def _similarity_plan(payload, geometry, reference, key, output, records):
    """Read one trial score onto the matching original footprints on a fixed ruler."""
    group = next(group for group in payload["groups"] if group["id"] == reference)
    pairs = _pair_lookup(payload, reference)
    scores = {group_id: pair["scores"][key] for group_id, pair in pairs.items()}
    is_v7 = payload["output_function_version"] == "7"
    if is_v7:
        title = {"composition": "类别与件数相似度", "paired": "已配对家具相似度"}[key]
        subtitle = ("按各类家具件数比较原组" if key == "composition"
                    else "同类家具一对一配对后的平均分")
        heading = f"模型平面 · {title}"
    else:
        title = SCORE_TITLES[key]
        subtitle = "保存的试算分数"
        heading = f"模型平面 · {title}（试算）"
    fig, ax = _base(geometry, heading,
                    f"参照实例 {group['label']}（绿色斜线） · 固定 0–1 · {subtitle} · 越深越相似", payload)
    cmap, norm = matplotlib.colormaps["Blues"], Normalize(0, 1)
    for member in geometry["members"]:
        owner = member["group_id"]
        score = scores.get(owner, {})
        value = score.get("observation")
        own = owner == reference
        color = REFERENCE if own else cmap(norm(value)) if value is not None else MISSING
        hatch = "///" if own else {"not_evaluated": "..", "partial": "//"}.get(score.get("status"))
        _footprint(ax, member, color, hatch=hatch, width=1 if own else .55)
    facts = []
    for other in payload["groups"]:
        identity = other["id"]
        box = _group_bounds(identity, geometry)
        score, pair = scores.get(identity), pairs.get(identity)
        value = score["observation"] if score else None
        details = (pair.get("overall_details") if key == "overall" else pair.get("paired_details")
                   if key == "paired" else None) if pair else None
        bound = details["upper_bound"] if details else None
        reading = ("参照" if identity == reference else f"{value:.3f}" if value is not None
                   else f"≤ {display_semantics.format_upper_bound(bound)}" if bound is not None
                   else "部分可用" if key == "paired" and score and score["status"] == "partial"
                   else SCORE_STATES[score["status"]] if score else SCORE_STATES["unpublished"])
        _label(ax, f"实例 {other['label']}\n{reading}", ((box[0] + box[2]) / 2, box[3]),
               size=7.6, weight="bold", offset=(0, 10))
        facts.append({"group_id": identity, "label": other["label"], "pair_id": pair["id"] if pair else None,
                      "score": score, "self_unpublished": identity == reference,
                      **({"overall_details": details} if key == "overall" and details is not None else {}),
                      **({"paired_details": pair.get("paired_details")} if pair and key == "paired" else {}),
                      **({"coverage": pair["form_details"]["coverage"]}
                         if pair and key == "form" and payload["output_function_version"] == "5" else {})})
    bar = fig.colorbar(matplotlib.cm.ScalarMappable(norm=norm, cmap=cmap), ax=ax, fraction=.027, pad=.025, shrink=.76)
    bar.set_label(title, color=INK)
    legends = [Patch(facecolor=REFERENCE, edgecolor=INK, hatch="///", label="参照实例"),
               Patch(facecolor=MISSING, edgecolor=INK, hatch="..", label="未计算"),
               Patch(facecolor=MISSING, edgecolor=INK, label="不可用／无效／未发布")]
    if key in {"overall", "paired"} or (key == "form" and payload["output_function_version"] == "5"):
        legends.append(Patch(facecolor=MISSING, edgecolor=INK, hatch="//", label="部分可用" if key in {"overall", "paired"} else "部分覆盖"))
    fig.legend(handles=legends, loc="upper left", bbox_to_anchor=(.07, .899), frameon=False,
               ncol=len(legends), fontsize=10)
    _save(fig, output, f"{key}_similarity_plan", records,
          f"{title} from the saved original group pair, mapped to the target's original metre footprints on a fixed 0–1 ruler.", facts)


def _description_plan(payload, geometry, output, records):
    """Show original group counts and each member height in their actual places."""
    member_facts = {member["id"]: member for group in payload["groups"] for member in group["members"]}
    heights = [_quantity(member["H"]) for member in member_facts.values()]
    upper = max((value for value in heights if value is not None), default=1) or 1
    cmap, norm = matplotlib.colormaps["YlGnBu"], Normalize(0, upper)
    fig, ax = _base(geometry, "模型平面 · 摆放实例与成员连续高度", "G 实例 / C 名义组合 / 件数标在原位；家具内为成员 T 型号与 H（米），颜色仅表示连续 H 数值。", payload)
    facts = []
    for member in geometry["members"]:
        source = member_facts[member["id"]]
        value = _quantity(source["H"])
        _footprint(ax, member, cmap(norm(value)) if value is not None else MISSING)
        text = f"{source['display']['nominal_type_id'] or '?'}\n{value:.2f}" if value is not None else "?"
        _label(ax, text, member["label_point_m"], size=6.1)
        facts.append({"member_id": member["id"], "group_id": member["group_id"], "display": source["display"], "H": source["H"], "L": source["L"], "W": source["W"]})
    for group in payload["groups"]:
        box = _group_bounds(group["id"], geometry)
        _label(ax, f"实例 {group['label']} · {group['display']['nominal_composition_id'] or '?'}\n{group['member_count']} 件", ((box[0] + box[2]) / 2, box[3]), size=7.6, weight="bold", offset=(0, 11))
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
    member_labels = {member["id"]: member["display"]["label"] for group in payload["groups"] for member in group["members"]}
    fig, ax = _base(geometry, "模型平面 · 成员形态与尺度", f"摆放实例 {label_a} / {label_b} 的一行原成员关系；A / B 依已发布 canonical 方向，B/A 不随参照切换而倒置。", payload)
    # Reserve a separate strip for relation facts so they cannot cover metre axes.
    fig.subplots_adjust(bottom=.18)
    lookup = {member["id"]: member for member in geometry["members"]}
    source_members = {member["id"]: member for group in payload["groups"] for member in group["members"]}
    types = {item["id"]: item for item in payload["display_semantics"]["types"]}
    # Color continues to identify the saved nominal type. Explicit A/B text
    # carries the canonical relation role even when both endpoints share a type.
    colors = {row[key]: types.get(source_members[row[key]]["display"]["nominal_type_id"], {}).get("color", MISSING)
              for key in ("member_a", "member_b")}
    for member in geometry["members"]:
        selected = member["id"] in colors
        _footprint(ax, member, colors.get(member["id"], BACKGROUND), edge=INK if selected else "#aab5bc", width=1.8 if selected else .4, zorder=4 if selected else 2)
    for group in payload["groups"]:
        box = _group_bounds(group["id"], geometry)
        _label(ax, f"实例 {group['label']}", ((box[0] + box[2]) / 2, box[3]), size=7.5, offset=(0, 8))
    for side, key, shift in (("A", "member_a", (-95, -45)), ("B", "member_b", (95, 45))):
        member = lookup[row[key]]
        source = source_members[row[key]]
        text = f"{side} · {member_labels[row[key]]} · {source['display']['nominal_type_id'] or '型号未知'}\n" + " / ".join(f"{axis} {_number(row[axis+'_'+side])}" for axis in ("H", "L", "W")) + " m"
        ax.annotate(text, member["label_point_m"], xytext=shift, textcoords="offset points", fontsize=9, color=INK,
                    ha="center", va="center", zorder=10,
                    bbox={"boxstyle": "round,pad=.5", "fc": "white", "ec": colors[row[key]], "lw": 1.6},
                    arrowprops={"arrowstyle": "-", "color": colors[row[key]], "lw": 1.5})
    ratios = "    ".join(f"r{axis} = {_number(row['r'+axis], 6)}" for axis in ("H", "L", "W"))
    bound = "1" if payload["output_function_version"] in {"4", "5", "6", "7"} else "√2"
    fig.text(.09, .103, f"{member_labels[row['member_a']]} → {member_labels[row['member_b']]}    cF = {_number(row['cF'], 6)}（0…{bound}）      B/A：{ratios}", fontsize=11, color=INK,
             bbox={"boxstyle": "round,pad=.6", "fc": "#f4f7fa", "ec": "#d6e0e8"})
    selected_types = {source_members[row[key]]["display"]["nominal_type_id"] for key in ("member_a", "member_b")}
    fig.legend(handles=[Patch(facecolor=item["color"], edgecolor=INK, label=item["label"])
                        for item in payload["display_semantics"]["types"] if item["id"] in selected_types],
               loc="upper left", bbox_to_anchor=(.07, .899), frameon=False, fontsize=9, ncol=2)
    _save(fig, output, "member_form_scale_plan", records, "One exact saved canonical member row on original placement instances. Endpoint fills use shared nominal T type colors; A/B labels identify canonical roles, and dimensions remain complete substitute extents.", {"pair_id": pair["id"], "row_index": row_index, "row": row})


def _delivery_assets(output, records, payload):
    """Lead v7 galleries with both main scores and preserve the full plan layout."""
    titles = {"nominal_composition_plan": "1  Nominal type-count compositions on placement instances",
              "furniture_type_plan": "2  Nominal furniture types on all member instances",
              "df_plan": "3  Continuous saved DF relative to one instance",
              "composition_plan": "4  Published type / effective-variant conclusions",
              "form_similarity_plan": "3  Member form similarity (trial)",
              "overall_similarity_plan": "3  家具组综合相似度（试算）",
              "composition_similarity_plan": "4  Composition similarity (trial)",
              "paired_similarity_plan": "5  Paired furniture similarity",
              "group_description_plan": "5  Original placement instances and member heights",
              "member_form_scale_plan": "6  Member form and scale relations"}
    if payload["output_function_version"] == "7":
        titles.update({"composition_similarity_plan": "1  类别与件数相似度",
                       "paired_similarity_plan": "2  已配对家具相似度",
                       "nominal_composition_plan": "3  名义型号数量组合",
                       "furniture_type_plan": "4  名义家具型号",
                       "group_description_plan": "5  摆放组实例与成员高度",
                       "member_form_scale_plan": "6  成员形态与尺度关系"})
    rows = math.ceil(len(records) / 2)
    canvas = Image.new("RGB", (1800, rows * 700 + 70), "#f1f5f9")
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 24)
        small_font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 21)
    except OSError:
        font = small_font = ImageFont.load_default()
    for index, record in enumerate(records):
        x, y = (index % 2) * 900, (index // 2) * 700
        draw.rounded_rectangle((x + 10, y + 10, x + 890, y + 690), radius=12, fill="white", outline="#ccd7e2")
        draw.text((x + 26, y + 25), titles[record["id"]], fill=INK, font=font)
        with Image.open(output / f"{record['id']}.png") as picture:
            picture.thumbnail((850, 600), Image.Resampling.LANCZOS)
            canvas.paste(picture.convert("RGB"), (x + (900 - picture.width) // 2, y + 75 + (600 - picture.height) // 2))
    draw.text((25, rows * 700 + 20), _scope_caption(payload), fill=INK, font=small_font)
    preview_path = output / "delivery_preview.png"
    canvas.save(preview_path)
    sections = []
    for record in records:
        stem = record["id"]
        sections.append(f'<section><h2>{html.escape(titles[stem])}</h2><p>{html.escape(record["description"])}</p>'
                        f'<p><a href="{stem}.png">Open full PNG</a> · <a href="{stem}.svg">Open vector SVG</a></p>'
                        f'<a href="{stem}.png"><img src="{stem}.png" alt="{html.escape(record["description"], quote=True)}"></a></section>')
    catalogs = ''.join(f"<li><span style=\"display:inline-block;width:1em;height:1em;background:{item['color']};border:1px solid #24394a\"></span> {html.escape(item['label'])}: {item['group_count']} placement group instances</li>"
                       for item in payload["display_semantics"]["compositions"])
    type_catalog = ''.join(f"<li><span style=\"display:inline-block;width:1em;height:1em;background:{item['color']};border:1px solid #24394a\"></span> {html.escape(item['label'])}: {item['member_count']} member instances</li>"
                           for item in payload["display_semantics"]["types"])
    explanation = ("两张主指标图均使用固定 0–1 色阶：类别与件数相似度、已配对家具相似度。"
                   if payload["output_function_version"] == "7" else
                   "Both trial scores use a fixed 0–1 ruler. Higher values indicate more similarity."
                   if payload["output_function_version"] in {"4", "5", "6"} else
                   "DF is continuous on the theoretical 0…√2 ruler.")
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Form + Scale | Nominal types and actual model plans</title><style>body{font:16px/1.6 "Segoe UI",sans-serif;color:#24394a;background:#f1f5f9;margin:0}main{max-width:1250px;margin:auto;padding:24px}'
            'section{background:white;padding:24px;margin:24px 0;border:1px solid #ccd7e2;border-radius:12px}img{display:block;max-width:100%;height:auto}a{color:#125b96}h1,h2{line-height:1.3}</style></head><body><main>'
            f'<h1>{"家具组两项主要指标 · 完整平面图" if payload["output_function_version"] == "7" else "Nominal furniture types, compositions and actual placement instances"}</h1>'
            f'<p>{html.escape(_scope_caption(payload))}</p><ul>{catalogs}</ul><ul>{type_catalog}</ul>'
            f'<p>G identifies an original placement group instance, T a nominal furniture type, and C its type-count composition. {explanation}</p>'
            '<p>All furniture retains its saved world/metre position. Geometry is the Analysis / MassPatch substitute projection. '
            '<a href="plan_static_manifest.json">Exact displayed facts and file hashes</a> · <a href="index.html">Interactive model plan</a></p>'
            + ''.join(sections) + '</main></body></html>')
    gallery_path = output / "static_gallery.html"
    gallery_path.write_text(page, encoding="utf-8")
    return [{"name": path.name, "sha256": _hash(path), "bytes": path.stat().st_size}
            for path in (preview_path, gallery_path)]


def main(argv=None):
    """Render six actual model-plan overlays from saved facts and nominal catalogs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--view-dir", type=Path, required=True)
    parser.add_argument("--geometry", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--reference", default="G01")
    parser.add_argument("--target", default="G02")
    parser.add_argument("--row-index", type=int, default=0)
    args = parser.parse_args(argv)
    payload, receipt = _load_view(args.view_dir)
    payload = display_semantics.with_display_semantics(payload)
    geometry = json.loads(args.geometry.read_text(encoding="utf-8-sig"))
    version = payload["output_function_version"]
    trial = version in {"4", "5", "6", "7"}
    score_keys = {"6": ("overall", "composition"), "7": ("composition", "paired")}.get(version, ("form", "composition"))
    validate_plan_geometry(payload, geometry)
    if not trial and geometry["source_identity"] != payload["source_identity"]:
        raise ValueError("plan geometry source identity differs from published facts")
    labels = {group["label"]: group["id"] for group in payload["groups"]}
    reference, target = labels[args.reference], labels[args.target]
    if reference == target:
        raise ValueError("select two distinct original groups")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if (args.output_dir / "plan_static_manifest.json").exists():
        raise FileExistsError("choose a new directory to preserve earlier static plan artifacts")
    records = []
    with plt.rc_context({"font.family": _font(), "axes.unicode_minus": False, "text.parse_math": False,
                         "svg.fonttype": "path"}):
        if version == "7":
            for key in score_keys:
                _similarity_plan(payload, geometry, reference, key, args.output_dir, records)
        _nominal_composition_plan(payload, geometry, args.output_dir, records)
        _furniture_type_plan(payload, geometry, args.output_dir, records)
        if trial and version != "7":
            for key in score_keys:
                _similarity_plan(payload, geometry, reference, key, args.output_dir, records)
        elif not trial:
            _df_plan(payload, geometry, reference, args.output_dir, records)
            _composition_plan(payload, geometry, reference, args.output_dir, records)
        _description_plan(payload, geometry, args.output_dir, records)
        _member_plan(payload, geometry, reference, target, args.row_index, args.output_dir, records)
    delivery_assets = _delivery_assets(args.output_dir, records, payload)
    manifest = {"schema": "group-form-scale-static-plan/v1", "source_identity": payload["source_identity"],
                "reference_group": reference, "selected_pair_target": target, "selected_member_row": args.row_index,
                "source_view_receipt": receipt, "geometry_sha256": _hash(args.geometry),
                "script_sha256": _hash(Path(__file__)), "original_groups": len(payload["groups"]),
                "display_semantics": payload["display_semantics"],
                "display_semantics_helper_sha256": _hash(Path(display_semantics.__file__)),
                "original_members": len(geometry["members"]), "published_pairs": len(payload["pairs"]),
                "member_rows": sum(len(pair["relations"]["rows"]) for pair in payload["pairs"]),
                "geometry_scope": "complete selected Analysis triangles projected in their shared original metre plane",
                "figures": records, "delivery_assets": delivery_assets}
    if trial:
        manifest.update(calibration=payload["calibration"], numeric_mode=payload["numeric_mode"],
                        score_display_ranges={key: [0, 1] for key in score_keys})
    else:
        manifest.update(normalization="DF/cF fixed 0..sqrt(2); member H shown in metres on a zero-based linear scale",
                        DF_observed_range=_df_range(payload), DF_color_meaning="continuous saved DF, never furniture classification")
    path = args.output_dir / "plan_static_manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps({"manifest": str(path), "figures": len(records), "original_groups": len(payload["groups"]), "original_members": manifest["original_members"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
