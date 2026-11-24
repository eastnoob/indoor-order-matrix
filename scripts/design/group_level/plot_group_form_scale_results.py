"""Export four static Form + Scale views from authenticated saved viewer facts.

This design-only presentation module reads an existing HTML evidence view and
its receipt. It does not import a metric kernel, read IFC, or recompute evidence.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import html
import json
import math
from pathlib import Path
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Patch
import numpy as np
from PIL import Image, ImageDraw, ImageFont


INK = "#203448"
MISSING = "#dfb6c7"
DIAGONAL = "#e2e6eb"
TYPE_COLORS = ("#0072b2", "#d55e00", "#009e73", "#cc79a7")


def _hash(path):
    """Authenticate exact saved file bytes without following their source links."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _reject_constant(value):
    """Reject nonfinite JSON inputs instead of confusing them with missing data."""
    raise ValueError(f"nonfinite JSON constant: {value}")


def _load_view(view_dir):
    """Read the saved embedded payload only after authenticating its old receipt."""
    html_path, receipt_path = view_dir / "index.html", view_dir / "view_receipt.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8-sig"), parse_constant=_reject_constant)
    if receipt.get("html_sha256") != _hash(html_path):
        raise ValueError("saved viewer HTML differs from its publication receipt")
    match = re.search(r'<script id="published-data" type="application/json">(.*?)</script>',
                      html_path.read_text(encoding="utf-8-sig"), re.S)
    if match is None:
        raise ValueError("saved viewer has no published-data block")
    payload = json.loads(match.group(1), parse_constant=_reject_constant)
    if len(payload["groups"]) != receipt["original_groups"]:
        raise ValueError("saved group coverage differs from the viewer receipt")
    if len(payload["pairs"]) != receipt["published_pairs"]:
        raise ValueError("saved pair coverage differs from the viewer receipt")
    if sum(len(pair["relations"]["rows"]) for pair in payload["pairs"]) != receipt["embedded_member_rows"]:
        raise ValueError("saved member-row coverage differs from the viewer receipt")
    return payload, receipt


def _value(quantity):
    """Expose a finite published computed quantity; preserve other states as gaps."""
    if isinstance(quantity, dict) and quantity.get("status") == "computed":
        value = quantity.get("value")
        if isinstance(value, (int, float)) and math.isfinite(value):
            return value
    return np.nan


def _save(fig, output_dir, stem, caption, records):
    """Save each figure as a visible PNG and inspectable vector SVG with hashes."""
    files = []
    for extension in ("png", "svg"):
        path = output_dir / f"{stem}.{extension}"
        fig.savefig(path, dpi=160, facecolor="white")
        files.append({"name": path.name, "sha256": _hash(path), "bytes": path.stat().st_size})
    records.append({"id": stem, "caption": caption, "files": files})
    plt.close(fig)


def _matrix_axes(ax, groups):
    """Label both matrix axes with every original group's stable viewer label."""
    ticks = np.arange(len(groups))
    labels = [group["label"] for group in groups]
    ax.set_xticks(ticks, labels, rotation=90, fontsize=8)
    ax.set_yticks(ticks, labels, fontsize=8)
    ax.tick_params(length=0)
    ax.set_xlabel("Original furniture group")
    ax.set_ylabel("Original furniture group")


def _matrices(payload):
    """Arrange published pair values by endpoint identity without recalculating them."""
    groups = payload["groups"]
    index = {group["id"]: i for i, group in enumerate(groups)}
    values = np.full((len(groups), len(groups)), np.nan)
    categories = np.full((len(groups), len(groups)), 3, dtype=int)
    category_ids = {"same": 0, "different": 1, "unknown": 2}
    seen = set()
    for pair in payload["pairs"]:
        i, j = index[pair["group_a"]], index[pair["group_b"]]
        key = tuple(sorted((i, j)))
        if i == j or key in seen:
            raise ValueError("duplicate or self pair in published observations")
        seen.add(key)
        form = pair["form"]
        value = _value({"status": form["status"], "value": form["observation"]})
        values[i, j] = values[j, i] = value
        channel = pair["composition"]
        observation = channel.get("observation") or {}
        conclusion = observation.get("conclusion")
        # Unknown is an explicit result, whereas absent/unusable observations
        # remain unavailable. Never derive composition from the plotted DF.
        if channel.get("status") in ("computed", "partial") and conclusion in category_ids:
            categories[i, j] = categories[j, i] = category_ids[conclusion]
    np.fill_diagonal(categories, 4)
    return values, categories


def _plot_df(payload, values, output_dir, records):
    """Plot every published DF on its theoretical fixed zero-to-root-two ruler."""
    fig, ax = plt.subplots(figsize=(11, 10), layout="constrained")
    cmap = matplotlib.colormaps["Blues"].with_extremes(bad=MISSING)
    image = ax.imshow(np.ma.masked_invalid(values), cmap=cmap, vmin=0, vmax=math.sqrt(2), interpolation="nearest")
    for i in range(len(payload["groups"])):
        ax.add_patch(plt.Rectangle((i - .5, i - .5), 1, 1, color=DIAGONAL, linewidth=0))
    _matrix_axes(ax, payload["groups"])
    ax.set_title("Group form difference DF | all original group pairs\nAnalysis / MassPatch substitute surfaces; fixed scale", loc="left", fontsize=14, pad=16)
    fig.colorbar(image, ax=ax, fraction=.04, pad=.03, label="DF (dimensionless)", ticks=[0, .25, .5, .75, 1, math.sqrt(2)])
    ax.legend(handles=[Patch(color=DIAGONAL, label="Diagonal: no self-pair output"),
                       Patch(color=MISSING, label="Unavailable / not computed")],
              loc="upper center", bbox_to_anchor=(.5, -.11), frameon=False, ncol=2, fontsize=9)
    _save(fig, output_dir, "df_matrix", "All published original-group DF observations; symmetric display only; no thresholds, min-max rescaling or invented diagonal zeros.", records)


def _plot_composition(payload, categories, output_dir, records):
    """Preserve same, different and unknown as distinct categorical observations."""
    fig, ax = plt.subplots(figsize=(11, 10), layout="constrained")
    colors = ["#b7dcca", "#9fc9e4", "#fff1cc", MISSING, DIAGONAL]
    cmap = ListedColormap(colors)
    ax.imshow(categories, cmap=cmap, norm=BoundaryNorm(np.arange(-.5, 5, 1), 5), interpolation="nearest")
    symbols = ["S", "D", "?", "!", ""]
    for i in range(len(categories)):
        for j in range(len(categories)):
            ax.text(j, i, symbols[categories[i, j]], ha="center", va="center", fontsize=7, color=INK)
    _matrix_axes(ax, payload["groups"])
    counts = Counter((pair["composition"].get("observation") or {}).get("conclusion", "unavailable") for pair in payload["pairs"])
    ax.set_title("Composition comparison | all original group pairs\n"
                 f"Published pairs: same {counts['same']} / different {counts['different']} / unknown {counts['unknown']}",
                 loc="left", fontsize=14, pad=16)
    handles = [Patch(color=color, label=label) for color, label in zip(colors,
               ("S: same", "D: different", "?: unknown", "!: unavailable", "Diagonal: unpublished"))]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(.5, -.11), frameon=False, ncol=3, fontsize=9)
    _save(fig, output_dir, "composition_matrix", "Published composition conclusions only. Unknown effective variants remain unknown; D does not mean a DF threshold was crossed.", records)


def _type_key(payload):
    """Assign stable display codes to nominal types while retaining their full IDs."""
    refs = sorted({item.get("type_ref") or "unknown" for group in payload["groups"]
                   for item in group.get("type_counts") or ()})
    return [{"code": f"T{i+1:02d}", "type_ref": ref,
             "source_names": sorted({member.get("source_name") or "unnamed" for group in payload["groups"]
                                      for member in group["members"] if (member.get("type_ref") or "unknown") == ref})}
            for i, ref in enumerate(refs)]


def _plot_groups(payload, types, output_dir, records):
    """Show every group count, nominal type count and each member's H/L/W."""
    groups = payload["groups"]
    fig, axes = plt.subplots(1, 5, figsize=(16, 14), sharey=True, layout="constrained",
                             gridspec_kw={"width_ratios": [.75, 1.2, 1, 1, 1]})
    y = np.arange(len(groups))
    counts = [group["member_count"] for group in groups]
    axes[0].barh(y, counts, color="#69829a", height=.55)
    for i, count in enumerate(counts):
        axes[0].text(count + .05, i, str(count), va="center", fontsize=9)
    axes[0].set_xlim(0, max(counts) * 1.3)
    axes[0].set_yticks(y, [group["label"] for group in groups])
    axes[0].set_title("Member count")
    left = np.zeros(len(groups))
    for k, item in enumerate(types):
        values = [sum(t["count"] for t in group.get("type_counts") or () if (t.get("type_ref") or "unknown") == item["type_ref"]) for group in groups]
        axes[1].barh(y, values, left=left, color=TYPE_COLORS[k % len(TYPE_COLORS)], height=.55, label=item["code"])
        left += values
    axes[1].set_xlim(0, max(counts) * 1.1)
    axes[1].set_title("Nominal types")
    axes[1].legend(loc="upper right", frameon=False, fontsize=9)
    for ax, dimension in zip(axes[2:], ("H", "L", "W")):
        valid_values = []
        for i, group in enumerate(groups):
            members = group["members"]
            # Deterministic row offsets expose coincident members without changing
            # the measured horizontal position or turning dots into a group bound.
            offsets = np.linspace(-.22, .22, len(members)) if len(members) > 1 else [0]
            for offset, member in zip(offsets, members):
                value = _value(member.get(dimension))
                if np.isfinite(value):
                    valid_values.append(value)
                    ax.scatter(value, i + offset, s=20, color="#214d77", marker="o", alpha=.85)
                else:
                    ax.text(.02, i + offset, "?", color="#8b3556", va="center")
        ax.set_title(f"Each member: {dimension}")
        ax.set_xlabel("metres")
        ax.set_xlim(0, max(valid_values, default=1) * 1.12)
        ax.grid(axis="x", alpha=.2)
    axes[0].invert_yaxis()
    for ax in axes[:2]:
        ax.set_xlabel("count")
        ax.grid(axis="x", alpha=.2)
    fig.suptitle("Group descriptions | all original groups and members\nAnalysis substitute dimensions; dots are individual members, not group extents", x=.02, ha="left", fontsize=16)
    key = " | ".join(f"{item['code']} = {' / '.join(item['source_names'])}" for item in types)
    fig.supxlabel(key + "\nNominal type colors do not establish an effective variant. Full identity/status/value tables: source_values.json", fontsize=10)
    _save(fig, output_dir, "group_description_overview", "All original groups and members; no dimension averages, group-envelope reinterpretation or effective-variant inference. Vertical member offsets serve display only.", records)


def _member_label(group, identity):
    """Give source members stable group-local labels for the displayed detail pair."""
    for i, member in enumerate(group["members"], 1):
        if member["id"] == identity:
            return f"{group['label']}.{i}", member.get("source_name") or identity
    return identity, identity


def _plot_member_detail(payload, pair, output_dir, records):
    """Show all selected-pair cF, endpoint dimensions and directed B/A ratios."""
    groups = {group["id"]: group for group in payload["groups"]}
    ga, gb = groups[pair["group_a"]], groups[pair["group_b"]]
    rows = pair["relations"]["rows"]
    labels = []
    for row in rows:
        a, aname = _member_label(ga, row["member_a"])
        b, bname = _member_label(gb, row["member_b"])
        labels.append(f"{a} / {b}\n{aname} / {bname}")
    fig, axes = plt.subplots(1, 5, figsize=(19, max(6, len(rows) * .8 + 2.5)),
                             sharey=True, layout="constrained",
                             gridspec_kw={"width_ratios": [1, 1, 1, 1, 1.4]})
    y = np.arange(len(rows))
    cf = [_value(row["cF"]) for row in rows]
    axes[0].barh(y, cf, height=.45, color="#315f91")
    axes[0].set_xlim(0, math.sqrt(2))
    axes[0].set_title("cF | fixed 0 to sqrt(2)")
    axes[0].set_xlabel("dimensionless")
    axes[0].set_yticks(y, labels, fontsize=8)
    for i, value in enumerate(cf):
        if np.isfinite(value):
            axes[0].text(value + .02, i, f"{value:.4f}", fontsize=8, va="center")
        else:
            axes[0].text(.03, i, "unavailable", fontsize=8, va="center")
    for ax, key in zip(axes[1:4], ("H", "L", "W")):
        valid_values = []
        for offset, side, color, marker in ((-.12, "A", "#0072b2", "o"), (.12, "B", "#d55e00", "s")):
            values = [_value(row[f"{key}_{side}"]) for row in rows]
            ax.scatter(values, y + offset, color=color, marker=marker, s=35, label=side)
            for i, value in enumerate(values):
                if np.isfinite(value):
                    valid_values.append(value)
                    ax.annotate(f"{value:.3f}", (value, i + offset), xytext=(4, 0), textcoords="offset points", fontsize=7, va="center")
                else:
                    ax.text(.02, i + offset, f"{side}: unavailable", fontsize=7, va="center")
        ax.set_xlim(0, max(valid_values, default=1) * 1.25)
        ax.set_title(f"{key} endpoints")
        ax.set_xlabel("metres")
        ax.legend(frameon=False, fontsize=9)
    for offset, key, color, marker in ((-.18, "rH", "#0072b2", "o"), (0, "rL", "#d55e00", "s"), (.18, "rW", "#009e73", "^")):
        values = [_value(row[key]) for row in rows]
        axes[4].scatter(values, y + offset, color=color, marker=marker, s=32, label=key[1:])
        for i, value in enumerate(values):
            if np.isfinite(value):
                axes[4].annotate(f"{value:.3f}", (value, i + offset), xytext=(4, 0), textcoords="offset points", fontsize=7, va="center")
            else:
                axes[4].text(.02, i + offset, f"{key}: unavailable", fontsize=7, va="center")
    axes[4].axvline(1, color="#69798a", linestyle="--", linewidth=1)
    ratios = [_value(row[key]) for row in rows for key in ("rH", "rL", "rW")]
    axes[4].set_xlim(0, max([1] + [value for value in ratios if np.isfinite(value)]) * 1.25)
    axes[4].set_title("Dimension ratios B / A")
    axes[4].set_xlabel("dimensionless; dashed line = equality")
    axes[4].legend(frameon=False, fontsize=9)
    for ax in axes:
        ax.grid(axis="x", alpha=.2)
    axes[0].invert_yaxis()
    fig.suptitle(f"Member form and scale | {ga['label']} (A) / {gb['label']} (B)\nAll {len(rows)} published member-pair rows; DF = {pair['form']['observation']:.6f}; no unique member correspondence implied", x=.02, ha="left", fontsize=15)
    fig.supxlabel("Deterministic first original group pair; display precision only. Exact values, IDs, statuses and reasons: source_values.json", fontsize=10)
    _save(fig, output_dir, "member_form_scale_detail", f"First published original pair {ga['label']} / {gb['label']}; every member relation retained. H/L/W are full Analysis substitute ranges, ratios retain canonical B/A direction.", records)


def _delivery_assets(output_dir, records):
    """Create a labeled thumbnail sheet and an ordinary image gallery for opening."""
    titles = {"df_matrix": "1  DF relationship matrix", "composition_matrix": "2  Composition relationship matrix",
              "group_description_overview": "3  Group descriptions: all 37 groups", "member_form_scale_detail": "4  Member form and scale: G01 / G02"}
    canvas = Image.new("RGB", (1800, 1440), "#f1f5f9")
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 25)
        small_font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 20)
    except OSError:
        font = small_font = ImageFont.load_default()
    for index, record in enumerate(records):
        x, y = (index % 2) * 900, (index // 2) * 700
        draw.rounded_rectangle((x + 10, y + 10, x + 890, y + 690), radius=12, fill="white", outline="#ccd7e2")
        draw.text((x + 28, y + 24), titles[record["id"]], fill=INK, font=font)
        with Image.open(output_dir / f"{record['id']}.png") as image:
            image.thumbnail((850, 600), Image.Resampling.LANCZOS)
            canvas.paste(image.convert("RGB"), (x + (900 - image.width) // 2, y + 75 + (600 - image.height) // 2))
    draw.text((25, 1405), "Four saved-result views | open the separate PNG / SVG files for readable full-size figures", fill=INK, font=small_font)
    preview_path = output_dir / "delivery_preview.png"
    canvas.save(preview_path)
    sections = []
    for record in records:
        stem = record["id"]
        sections.append(f'<section><h2>{html.escape(titles[stem])}</h2><p>{html.escape(record["caption"])}</p>'
                        f'<p><a href="{stem}.png">Open full PNG</a> · <a href="{stem}.svg">Open vector SVG</a></p>'
                        f'<a href="{stem}.png"><img src="{stem}.png" alt="{html.escape(record["caption"], quote=True)}"></a></section>')
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Form + Scale | Four result views</title><style>body{font:16px/1.6 "Segoe UI",sans-serif;color:#203448;background:#f1f5f9;margin:0}main{max-width:1250px;margin:auto;padding:24px}'
            'section{background:white;padding:24px;margin:24px 0;border:1px solid #ccd7e2;border-radius:12px}img{display:block;max-width:100%;height:auto}a{color:#125b96}h1,h2{line-height:1.3}</style></head><body><main>'
            '<h1>Form + Scale: four actual result views</h1><p>37 original groups · 95 original members · 666 group pairs · 4386 member-pair rows.</p>'
            '<p>DF and cF use the fixed 0 to √2 range. Composition preserves unknown. Dimensions describe Analysis / MassPatch substitutes. Member detail shows every row of G01 / G02.</p>'
            '<p><a href="source_values.json">Exact plotted values, IDs and statuses</a> · <a href="figure_manifest.json">Source and file hash manifest</a></p>'
            + ''.join(sections) + '<p>Spatial contexts remain unavailable; no spatial relationship plot is inferred. The saved sampling recipe is exploratory, not a calibrated architectural scale.</p></main></body></html>')
    gallery_path = output_dir / "index.html"
    gallery_path.write_text(page, encoding="utf-8")
    return [{"name": path.name, "sha256": _hash(path), "bytes": path.stat().st_size} for path in (preview_path, gallery_path)]


def main(argv=None):
    """Export four standalone static views with exact data and provenance manifests."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--view-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    view_dir, output_dir = args.view_dir.resolve(), args.output_dir.resolve()
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError("choose a new output directory to preserve existing artifacts")
    output_dir.mkdir(parents=True, exist_ok=True)
    payload, receipt = _load_view(view_dir)
    if not payload["groups"] or not payload["pairs"]:
        raise ValueError("static delivery requires saved groups and pairs")
    types = _type_key(payload)
    values, categories = _matrices(payload)
    selected = payload["pairs"][0]
    source_values = {"schema": "group-form-scale-static-source-values/v1",
                     "groups": [{**group, "members": [{key: value for key, value in member.items() if key != "sampling"}
                                                        for member in group["members"]]} for group in payload["groups"]],
                     "pairs": [{key: value for key, value in pair.items() if key != "form_details"} for pair in payload["pairs"]],
                     "selected_pair_id": selected["id"], "nominal_type_key": types,
                     "recipe": payload["recipe"], "input_files": payload["files"]}
    data_path = output_dir / "source_values.json"
    data_path.write_text(json.dumps(source_values, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    records = []
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
                         "axes.labelcolor": INK, "axes.titlecolor": INK, "svg.fonttype": "none"}):
        _plot_df(payload, values, output_dir, records)
        _plot_composition(payload, categories, output_dir, records)
        _plot_groups(payload, types, output_dir, records)
        _plot_member_detail(payload, selected, output_dir, records)
    delivery_assets = _delivery_assets(output_dir, records)
    manifest = {"schema": "group-form-scale-static-figures/v1", "script_sha256": _hash(Path(__file__)),
                "source_view": str(view_dir / "index.html"), "source_view_sha256": _hash(view_dir / "index.html"),
                "source_receipt_sha256": _hash(view_dir / "view_receipt.json"), "source_values_sha256": _hash(data_path),
                "original_groups": len(payload["groups"]), "original_members": sum(len(group["members"]) for group in payload["groups"]),
                "published_pairs": len(payload["pairs"]), "published_member_rows": payload["member_row_count"],
                "selected_pair_id": selected["id"], "selected_pair_member_rows": len(selected["relations"]["rows"]),
                "DF_display_range": [0, math.sqrt(2)], "diagonal": "unpublished; never substituted with zero",
                "composition_counts": dict(Counter((pair["composition"].get("observation") or {}).get("conclusion", "unavailable") for pair in payload["pairs"])),
                "spatial_status_counts": dict(Counter(pair["spatial"]["status"] for pair in payload["pairs"])),
                "metric_recomputation": False, "source_ifc_read": False, "input_artifacts": receipt["input_artifacts"],
                "figures": records, "delivery_assets": delivery_assets, "limitations": ["K128/M36 is an exploratory saved recipe, not a calibrated default.",
                    "Substitute surfaces retain overlap/internal faces; dimensions are not detailed Body dimensions.",
                    "Static member detail selects the first original pair by saved order; all pair rows remain in source_values.json and the interactive viewer.",
                    "Spatial facts retain their published status; no distances or reference field are manufactured."]}
    manifest_path = output_dir / "figure_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"output_directory": str(output_dir), "figures": len(records), "manifest_sha256": _hash(manifest_path),
                      "groups": manifest["original_groups"], "members": manifest["original_members"], "pairs": manifest["published_pairs"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
