"""Strictly replay accepted IFC Grid facts and publish a descriptive scene position view."""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import textwrap
import time

from shapely.geometry import shape

from features.field_core import (
    _json_value, serialize_evidence_package_output, serialize_evidence_processed_output,
)
from features.group_distance import _shape
from features.scene_grid_relation_evidence_package import run_scene_grid_relation_package_from_retained_facts
from scripts.design.group_level import run_group_grid_alignment_ifc as frame


ROOT = Path(__file__).resolve().parents[3]
ACCEPTED = ROOT.parent / ("order_analyzer_grid_evidence_20261120/outputs/design/"
                        "group_grid_alignment_ifc/run_20261120_two_channel_budget16384")
ACCEPTED_HASHES = {
    "frame_raw_cache.json": "f3ab0036b20f51d39e4d0d4a05b07f7b8620f1963058967cbc410f9c3080889a",
    "grid_direction_deviation.png": "f873ec24894dde64fa0e2ec674a31ee524d764cb98246db0ad552ecfeaffcc83",
    "grid_direction_deviation.svg": "5c1d231e6d5e816aa829f09ef39ae8a5ed2b1f860b486ef2e7269a4fa483c48a",
    "package_raw.json": "c0ac9f9d9628ec2904d6fabf55f0b6508c94d91af62c65200b87876e104c06ad",
    "package_processed.json": "ec74a5df5cee2826fb56695103744669229eb81990253a6af5f04f78b318f7a0",
}
_PEER_SCALE_ID = "grid-observed-peer-centroid-discrepancy/1"
_GAUSSIAN_SCALE_ID = "grid-rooted-gaussian-recurrence-discrepancy/2"
_GAUSSIAN_NORMALIZATION = "min_j,h (A+B-2*exp(-(pair_residual2+continuation_residual2)/(2*(.25*h)**2))*C)/(A+B)"
_GAUSSIAN_MEASUREMENT_SCOPE = (
    "centroid-only nearest observed multiscale rooted common-view recurrence under fixed whole-bay "
    "or third-supported axial subdivision Grid translations; "
    "full Bodies shown only as context"
)
_GAUSSIAN_NUMERICAL_SCOPE = (
    "all distinct original root pairs with both Gaussian self norms and cross overlap; "
    "original unit occurrences and signed root-relative coordinates retained; fixed h=1,.5,.25,.125; "
    "sigma=.25h, root radius=h, taper=.25h; minimum normalized pair/scale discrepancy per root"
)
_GAUSSIAN_APPLICABILITY = (
    "Complete rectangular Cartesian bay inventory; fixed spans satisfy 2*abs(t_x)<=W and 2*abs(t_y)<=H. "
    "Subdivision scales use one fixed axial step and a distinct third original root continuing the same step. "
    "Internal-axis crossings retain the fixed comparison inventory. Fewer than two roots, no admissible nonzero span "
    "or an outer-boundary/outside root produce complete-context reasoned nulls."
)
_PEER_MEASUREMENT_SCOPE = (
    "centroid-only observed subset compatibility with other actual occupied bays of at least the source count; "
    "full Bodies shown only as context"
)
_PEER_NUMERICAL_SCOPE = (
    "per root and eligible peer bay, minimum over complete injective matches of max(root bay-position L1 mismatch, "
    "mean other signed root-relative-vector L1 mismatch); e_i averages every eligible peer comparison"
)
_PEER_APPLICABILITY = (
    "Continuity only for fixed context inventories; crossing an axis can change context and peer selection. "
    "Shared-axis or ambiguous contexts and no suitable peer produce reasoned nulls; larger-peer counts and "
    "unused occurrences remain diagnostics."
)


def _accepted_artifacts() -> dict:
    """Reject changed accepted artifacts before copying or replaying any receipt."""
    manifest = json.loads((ACCEPTED / "manifest.json").read_text(encoding="utf-8"))
    for name, expected in ACCEPTED_HASHES.items():
        if frame._hash(ACCEPTED / name) != expected or manifest["artifacts"][name]["sha256"] != expected:
            raise ValueError(f"accepted artifact hash differs: {name}")
    return manifest


def _copy_direction(directory: Path) -> dict:
    """Copy the accepted direction view exactly, with before/after source checks."""
    receipt = {}
    for suffix in ("png", "svg"):
        name = f"grid_direction_deviation.{suffix}"
        source, destination = ACCEPTED / name, directory / name
        expected = ACCEPTED_HASHES[name]
        if frame._hash(source) != expected:
            raise ValueError(f"accepted artifact hash differs: {name}")
        shutil.copyfile(source, destination)
        if frame._hash(source) != expected or frame._hash(destination) != expected:
            raise ValueError(f"direction source or copy changed: {name}")
        receipt[name] = {"source_path": str(source), "sha256": expected,
                         "copied_path": str(destination), "bytes": destination.stat().st_size}
    return receipt


def _copy_direction_processed(directory: Path) -> dict:
    """Retain the accepted D publication as exact bytes without reprocessing it."""
    source = ACCEPTED / "package_processed.json"
    destination = directory / "accepted_grid_direction_processed.json"
    expected = ACCEPTED_HASHES[source.name]
    if frame._hash(source) != expected:
        raise ValueError("accepted artifact hash differs: package_processed.json")
    shutil.copyfile(source, destination)
    if frame._hash(source) != expected or frame._hash(destination) != expected:
        raise ValueError("accepted D publication source or copy changed")
    return {"source_path": str(source), "copied_path": str(destination),
            "sha256": expected, "bytes": destination.stat().st_size}


def _relation(raw_output) -> dict:
    """Read the single published scene observation rather than recreating its measurements."""
    output, = raw_output.outputs
    if output.channel != "scene_grid_relation" or output.target["kind"] != "layout_scene":
        raise ValueError("one published layout_scene/scene_grid_relation is required")
    return _json_value(output.observation)


def _labels(relation: dict) -> tuple[dict, dict, dict]:
    """Use the accepted sorted group order and original cell/axis order for stable display names."""
    groups = {node["group_id"]: f"G{index:02d}" for index, node in enumerate(relation["groups"], 1)}
    bays = {cell["cell_id"]: f"B{index:02d}" for index, cell in enumerate(relation["grid_reference"]["cells"], 1)}
    counts, axes = Counter(), {}
    for axis in relation["grid_reference"]["axes"]:
        family = axis["family"][0]
        counts[family] += 1
        axes[axis["axis_id"]] = f"{family}{counts[family]}"
    return groups, bays, axes


def _plot_position(raw_output):
    """Show complete published Bodies, categorical bay shares and occupied-domain axis rules."""
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from matplotlib.patches import Patch

    relation = _relation(raw_output)
    labels, bays, axes = _labels(relation)
    reference = relation["grid_reference"]
    colors = {identity: plt.get_cmap("tab20")(index % 20) for index, identity in enumerate(bays)}
    fig = plt.figure(figsize=(21, 12), layout="constrained")
    layout = fig.add_gridspec(2, 2, width_ratios=(1.9, 1), height_ratios=(3.2, 1))
    ax, rules, shares = fig.add_subplot(layout[0, 0]), fig.add_subplot(layout[1, 0]), fig.add_subplot(layout[:, 1])
    frame._draw_axes(ax, reference)
    for cell in reference["cells"]:
        geometry = shape(cell["geometry"])
        frame._draw_area(ax, geometry, facecolor=colors[cell["cell_id"]], edgecolor="#9ca3af",
                         alpha=.10, linewidth=.5, zorder=0, gid=f"cell-{bays[cell['cell_id']]}")
        point = geometry.representative_point()
        ax.text(point.x, point.y, bays[cell["cell_id"]], fontsize=9, color="#5b6470", ha="center", zorder=1)
    drawn_edges = 0
    for index, pair in enumerate(relation["pairs"]):
        if pair["status"] == "computed" and all(point is not None for point in pair["centroid_endpoints_xy"]):
            ax.plot(*zip(*pair["centroid_endpoints_xy"]), color="#334155", alpha=.035,
                    linewidth=.5, zorder=1, gid=f"pair-{index + 1:04d}")
            drawn_edges += 1
    for row, node in enumerate(relation["groups"]):
        identity, channels = node["group_id"], node["grid_channels"]
        overlap = channels["bay_overlap"]["observation"]
        body = node["body"]
        # Reconstruct only drawing paths from the published Body and intersections;
        # all shares, statuses, domains and endpoints come directly from the publication.
        if body["components"]:
            try:
                geometry = _shape(body["components"])
            except (ValueError, TypeError):
                geometry = None
            if geometry is not None:
                frame._draw_area(ax, geometry, facecolor="#e5e7eb", edgecolor="#26313c", linewidth=.6,
                    hatch="///" if overlap["status"] != "computed" else None, gid=f"body-{labels[identity]}")
                for entry_index, entry in enumerate(overlap.get("entries", ())):
                    if entry["area_m2"] > 0:
                        frame._draw_area(ax, shape(entry["intersection"]), facecolor=colors[entry["cell_id"]],
                            edgecolor="#374151", linewidth=.45, gid=f"share-{labels[identity]}-{entry_index + 1}")
                frame._draw_area(ax, geometry, facecolor="none", edgecolor="#26313c", linewidth=.7,
                                 zorder=4, gid=f"outline-{labels[identity]}")
                point = geometry.representative_point()
                ax.annotate(labels[identity], (point.x, point.y), xytext=(3, 3), textcoords="offset points",
                    fontsize=8, zorder=5, bbox={"facecolor": "white", "alpha": .75, "pad": .2, "edgecolor": "none"})
        left, share_text = 0, []
        for entry in overlap.get("entries", ()):
            share = entry["group_share"]
            if share is not None and share > 0:
                shares.barh(row, share, left=left, height=.72, color=colors[entry["cell_id"]], edgecolor="white")
                share_text.append(f"{bays[entry['cell_id']]} {share:.1%}")
                left += share
        coverage = overlap.get("coverage")
        if coverage is not None and coverage < 1:
            shares.barh(row, 1 - coverage, left=coverage, height=.72, color="#e5e7eb", hatch="///", edgecolor="#9ca3af")
            share_text.append(f"? {1 - coverage:.1%}")
        if share_text:
            shares.text(.5, row, " + ".join(share_text), ha="center", va="center", fontsize=8,
                bbox={"facecolor": "white", "alpha": .78, "pad": .3, "edgecolor": "none"})
        u, v = (channels[name]["observation"] for name in ("axis_position_u", "axis_position_v"))
        states = {"computed": "C", "partial": "P", "not_available": "?", "invalid": "!"}
        shares.text(1.025, row, "/".join(states.get(item["status"], "?") for item in (overlap, u, v)),
                    fontsize=8, va="center", family="monospace")
        if coverage is None:
            shares.text(.03, row, "? whole-Body share unknown", fontsize=8, va="center", color="#6b7280")
    ax.set(xlabel="Analysis-plane X (m)", ylabel="Analysis-plane Y (m)")
    ax.set_aspect("equal")
    ax.margins(.04)
    ax.grid(alpha=.10)
    ax.set_title(f"Complete Bodies in actual finite bays | {len(labels)} original groups\n"
        f"All {drawn_edges}/{len(relation['pairs'])} drawable centroid edges; delta = later G minus earlier G", loc="left", fontsize=12)
    shares.set(yticks=range(len(labels)), yticklabels=list(labels.values()), xlim=(0, 1.19),
               ylim=(len(labels) - .4, -.8), xticks=(0, .5, 1), xticklabels=("0%", "50%", "100%"))
    shares.tick_params(axis="y", labelsize=9)
    shares.set_title("Whole-group bay shares | area / complete Body area\n"
                     "Right: bay / U / V state   C computed   P partial   ? unknown   ! invalid", loc="left", fontsize=10)
    shares.grid(axis="x", alpha=.15)
    shares.set_axisbelow(True)
    for spine in shares.spines.values():
        spine.set_visible(False)
    rules.set_axis_off()
    rules.set_title("Named local position rules on occupied domains", loc="left", fontsize=12)
    for index, cell in enumerate(reference["cells"]):
        family_pairs = []
        for family in ("UAxes", "VAxes"):
            names = [axes[item["axis_id"]] for item in cell["boundary_axes"] if item["family"] == family]
            family_pairs.append(" / ".join(names) if len(names) == 2 else "pair unavailable")
        column, row = divmod(index, max(1, (len(bays) + 1) // 2))
        rules.plot([.015 + column * .5], [.895 - row * .13], marker="s", color=colors[cell["cell_id"]],
                   markersize=8, transform=rules.transAxes)
        rules.text(.03 + column * .5, .88 - row * .13,
            f"{bays[cell['cell_id']]}   U: {family_pairs[0]}    V: {family_pairs[1]}",
            color="#26313c", fontsize=10, transform=rules.transAxes)
    rules.text(.01, .09, "For each G and bay: occupied domain = complete Body intersection with that bay.\n"
        "At any occupied p, U and V each retain named finite-axis d1(p), d2(p) in metres; r(p)=d1/(d1+d2).\n"
        "Key applies to established pair domains; partial/unknown named facts remain in local_axis_readings.json / .csv.",
        fontsize=10, va="top", transform=rules.transAxes)
    ax.legend(handles=[Patch(facecolor="#e5e7eb", edgecolor="#374151", hatch="///",
        label="Unestablished remainder / available partial Body; unknown is not outside")],
        loc="lower left", fontsize=8)
    fig.suptitle("Scene position relations — structural description, no position scalar\n"
        "Cell colors identify bays; centroid edges are not full-Body boundary or path distances. Direction is a separate retained view.",
        fontsize=15, ha="left", x=.01)
    return fig, {"group_labels": labels, "bay_labels": bays, "axis_labels": axes,
        "cell_palette": {identity: list(color) for identity, color in colors.items()},
        "drawn_edge_count": drawn_edges, "null_edge_count": len(relation["pairs"]) - drawn_edges,
        "pair_orientation": "sorted group_ids[1] minus group_ids[0]", "state_order": ["bay_overlap", "axis_position_u", "axis_position_v"]}


def _export_relations(raw_output, directory: Path) -> dict:
    """Keep all inspectable group, bay, local-domain and canonical pair facts verbatim."""
    from matplotlib import pyplot as plt

    relation = _relation(raw_output)
    labels, bays, _ = _labels(relation)
    local, bay_rows = [], []
    for node in relation["groups"]:
        identity = node["group_id"]
        overlap = node["grid_channels"]["bay_overlap"]["observation"]
        bay_rows.append({"label": labels[identity], "group_id": identity,
                         "body_complete": node["body_complete"], **overlap})
        for channel in ("axis_position_u", "axis_position_v"):
            reading = node["grid_channels"][channel]["observation"]
            local.append({"label": labels[identity], "group_id": identity, "channel": channel, **reading})
    frame._write_json(directory / "group_bay_readings.json", bay_rows)
    frame._write_json(directory / "local_axis_readings.json", local)
    frame._write_json(directory / "pair_relations.json", relation["pairs"])
    with (directory / "group_bay_readings.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("label", "group_id", "status", "group_area_m2", "coverage", "reason", "kind", "bay", "entry_json"))
        for row in bay_rows:
            entries = [("admitted", entry) for entry in row.get("entries", ())]
            entries += [("candidate", entry) for entry in row.get("candidate_intersections", ())]
            for kind, entry in entries or [("no_entry", {})]:
                writer.writerow((row["label"], row["group_id"], row["status"], row.get("group_area_m2"),
                    row.get("coverage"), row.get("reason"), kind, bays.get(entry.get("cell_id")), json.dumps(entry, sort_keys=True)))
    with (directory / "local_axis_readings.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("label", "group_id", "channel", "status", "coverage", "reason", "entry_json"))
        for row in local:
            for entry in row.get("entries", ()) or [None]:
                writer.writerow((row["label"], row["group_id"], row["channel"], row["status"],
                    row.get("coverage"), row.get("reason"), json.dumps(entry, sort_keys=True)))
    with (directory / "pair_relations.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("pair_id", "first_group_id", "second_group_id", "status", "first_centroid_xy", "second_centroid_xy",
                         "delta_x_m", "delta_y_m", "distance_m", "reason", "measurement_scope", "lineage"))
        for pair in relation["pairs"]:
            writer.writerow((pair["pair_id"], *pair["group_ids"], pair["status"],
                *(json.dumps(point) for point in pair["centroid_endpoints_xy"]), *(pair["delta_xy"] or (None, None)),
                pair["distance_m"], pair["reason"], json.dumps(pair["measurement_scope"]), json.dumps(pair["lineage"], sort_keys=True)))
    fig, metadata = _plot_position(raw_output)
    for suffix in ("png", "svg"):
        fig.savefig(directory / f"grid_position_relations.{suffix}", dpi=160)
    plt.close(fig)
    return metadata


def _plot_processed_position(raw_output, processed_output):
    """Draw complete retained geometry using only the published per-group scalars."""
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import Normalize
    from matplotlib.patches import Patch
    from features.scene_grid_position_processing import validate_scene_grid_position_outputs

    validate_scene_grid_position_outputs(raw_output, processed_output.outputs)
    relation = _relation(raw_output)
    labels, bays, axes = _labels(relation)
    records = {record.target["id"]: record for record in processed_output.outputs}
    peer_method = next(iter(records.values())).scale.scale_id == _PEER_SCALE_ID
    gaussian_method = next(iter(records.values())).scale.scale_id == _GAUSSIAN_SCALE_ID
    reasons = dict.fromkeys(record.explanation for record in records.values() if record.observation is None)
    reasons = {reason: f"R{index}" for index, reason in enumerate(reasons, 1)}
    reason_lines = [textwrap.fill(f"{label}: {reason}", width=180) for reason, label in reasons.items()]
    caption_height = 1.4 + .18 * sum(line.count("\n") + 1 for line in reason_lines)
    fig = plt.figure(figsize=(22, 11 + caption_height), layout="constrained")
    layout = fig.add_gridspec(2, 2, width_ratios=(2.1, 1), height_ratios=(10, caption_height))
    ax, panel, caption = fig.add_subplot(layout[0, 0]), fig.add_subplot(layout[0, 1]), fig.add_subplot(layout[1, :])
    reference = relation["grid_reference"]
    frame._draw_axes(ax, reference)
    for cell in reference["cells"]:
        geometry = shape(cell["geometry"])
        frame._draw_area(ax, geometry, facecolor="#f8fafc", edgecolor="#94a3b8", linewidth=.6,
                         zorder=0, gid=f"position-cell-{bays[cell['cell_id']]}")
        point = geometry.representative_point()
        ax.text(point.x, point.y, bays[cell["cell_id"]], ha="center", fontsize=9, color="#64748b", zorder=1)
    norm, cmap = Normalize(vmin=0, vmax=1), plt.get_cmap("viridis")
    for node in relation["groups"]:
        identity = node["group_id"]
        record = records[identity]
        if node["body"]["components"]:
            try:
                geometry = _shape(node["body"]["components"])
            except (ValueError, TypeError):
                geometry = None
            if geometry is not None:
                frame._draw_area(ax, geometry,
                    facecolor="#e5e7eb" if record.observation is None else cmap(norm(record.observation)),
                    edgecolor="#26313c", linewidth=.7, hatch="xxx" if record.observation is None else None,
                    gid=f"position-body-{labels[identity]}")
                point = geometry.representative_point()
                ax.annotate(labels[identity], (point.x, point.y), xytext=(3, 3), textcoords="offset points",
                    fontsize=8, zorder=5, bbox={"facecolor": "white", "alpha": .8, "pad": .3, "edgecolor": "none"})
    ax.set(xlabel="Analysis-plane X (m)", ylabel="Analysis-plane Y (m)")
    ax.set_aspect("equal")
    ax.margins(.04)
    ax.grid(alpha=.1)
    ax.set_title(f"{len(labels)} original groups | complete Bodies, holes and components retained\n"
                 f"All {len(bays)} actual finite bays and {len(axes)} source axes", loc="left", fontsize=12)
    colorbar = fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=ax, shrink=.75, pad=.025,
                            ticks=(0, .25, .5, .75, 1))
    colorbar.set_label(("Multiscale rooted Gaussian centroid discrepancy" if gaussian_method else
                       "Observed-peer centroid discrepancy" if peer_method else "Centroid recurrence discrepancy")
                       + " (dimensionless)\nfixed 0–1; larger = more discrepancy")
    ax.legend(handles=[Patch(facecolor="#e5e7eb", edgecolor="#26313c", hatch="xxx", label="null; reason in panel")],
              loc="lower left", fontsize=8)
    panel.set_axis_off()
    panel.set_title("Original label     published value     status / null reason", loc="left", fontsize=11)
    for index, (identity, label) in enumerate(labels.items()):
        record = records[identity]
        value = "null" if record.observation is None else f"{record.observation:.9g}"
        reason = "" if record.observation is not None else f" [{reasons[record.explanation]}]"
        panel.text(.02, .97 - index * .94 / max(1, len(labels)),
                   f"{label:<5}  {value:>12}     {record.status.value}{reason}",
                   family="monospace", fontsize=9, va="top", transform=panel.transAxes)
    caption.set_axis_off()
    description = ("Centroid-only multiscale rooted Gaussian recurrence: s_i = min_j,h d_ijh; "
        "d_ijh = (A+B-2 exp(-(pair residual^2 + continuation residual^2)/(2 sigma^2)) C)/(A+B). "
        "A and B are both self norms; C is cross overlap.\n"
        "Compare complete signed root-relative point multisets with original unit occurrences, including multiplicities, "
        "under fixed nonzero Grid translations; no fitted registration.\n"
        "Fixed ordinal-bay scales h=1,.5,.25,.125: sigma=.25h, root radius=h, boundary taper=.25h. "
        "Whole-bay spans require 2|t_x|<=W and 2|t_y|<=H; fine scales use one axial step with a distinct "
        "third original root continuing before the source or after the peer.\n"
        "Zero means compatible Grid registration and matching weighted common-view multisets; larger means less nearest "
        "observed recurrence. Internal-axis crossings retain fixed comparisons; missing support gives reasoned nulls.\n"
        "Full Bodies are context, not a footprint score or physical displacement. "
        "No authored-intent, quality or confidence claim; direction D remains a separate retained view."
        if gaussian_method else "Centroid-only observed-peer recurrence: s_i = e_i / 2. "
        "Each e_i averages all eligible other occupied bay comparisons.\n"
        "Each comparison minimizes over complete injective matches: max(root bay-position L1 mismatch, "
        "mean other signed root-relative-vector L1 mismatch).\n"
        "Ruler: ordinal-bay-fraction L1; raw e_i is bounded by 2. Larger peers mean observed subset compatibility; "
        "count differences and unused occurrences remain diagnostics.\n"
        "Continuity only for fixed context inventories. Crossing an axis may change context and peer selection; "
        "shared-axis or ambiguous contexts and no suitable peer give reasoned nulls.\n"
        "Full Bodies are context, not a footprint score or physical displacement. "
        "No authored-intent, quality or confidence claim; direction D remains a separate retained view."
        if peer_method else "Centroid-only contextual recurrence: s_i = e_i / (1 + e_i), e_i = l_i + r/N. "
        "The fitted reference deficit r is allocated equally across all N original groups.\n"
        "Ruler before normalization: ordinal-bay-fraction L1. Zero = zero attributed discrepancy; "
        "one is an asymptotic ceiling, not calibrated disorder.\n"
        "Full Bodies are context, not a footprint score or physical displacement. "
        "No authored-intent, quality or confidence claim; direction D remains a separate retained view.")
    caption.text(0, 1, description
        + ("\n" + "\n".join(reason_lines) if reason_lines else ""),
        fontsize=10, va="top", transform=caption.transAxes)
    fig.suptitle(("Grid multiscale rooted Gaussian centroid discrepancy" if gaussian_method else
                  "Grid observed-peer centroid discrepancy" if peer_method else "Grid centroid recurrence discrepancy")
                 + " — published per-group position description",
                 fontsize=16, ha="left", x=.01)
    metadata = {"group_labels": labels, "bay_labels": bays, "axis_labels": axes,
                "color_scale": [0, 1], "null_reasons": reasons,
                "values": {identity: records[identity].observation for identity in labels}}
    if peer_method:
        metadata.update(scale_id=_PEER_SCALE_ID, normalization="e_i/2", numeric_scope=_PEER_NUMERICAL_SCOPE,
                        measurement_scope=_PEER_MEASUREMENT_SCOPE, applicability=_PEER_APPLICABILITY)
    elif gaussian_method:
        metadata.update(scale_id=_GAUSSIAN_SCALE_ID, normalization=_GAUSSIAN_NORMALIZATION,
                        numeric_scope=_GAUSSIAN_NUMERICAL_SCOPE,
                        measurement_scope=_GAUSSIAN_MEASUREMENT_SCOPE, applicability=_GAUSSIAN_APPLICABILITY)
    return fig, metadata


def _export_processed_position(raw_output, processed_output, directory: Path) -> dict:
    """Export exact publication values and lineage beside the fixed-scale position map."""
    from matplotlib import pyplot as plt

    fig, metadata = _plot_processed_position(raw_output, processed_output)
    for suffix in ("png", "svg"):
        fig.savefig(directory / f"grid_centroid_recurrence_discrepancy.{suffix}", dpi=180)
    plt.close(fig)
    records = {record.target["id"]: record for record in processed_output.outputs}
    peer_method = next(iter(records.values())).scale.scale_id == _PEER_SCALE_ID
    gaussian_method = next(iter(records.values())).scale.scale_id == _GAUSSIAN_SCALE_ID
    # Distinct provenance columns keep each published method's numerical meaning intact.
    profile_columns = (("gaussian_comparison",) if gaussian_method else
                       ("e_i", "peer_comparison") if peer_method else ("l_i", "r_over_n", "e_i"))
    with (directory / "group_centroid_recurrence_discrepancy.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("label", "group_id", "channel", "value", "status", "reason", "scale_id", "units",
            "raw_output_identity", "processing_identity", *profile_columns, "context_fingerprint",
            "member_ids", "member_fingerprint", "body_fingerprint", "anchor_fingerprint", "derived_from", "source_ids",
            "numerical_diagnostics", "recipe_versions"))
        for identity, label in metadata["group_labels"].items():
            record = records[identity]
            provenance = record.provenance
            profile = ((json.dumps(_json_value(provenance["gaussian_comparison"]), sort_keys=True),) if gaussian_method else
                       (provenance["e_i"], json.dumps(_json_value(provenance["peer_comparison"]), sort_keys=True))
                       if peer_method else tuple(provenance[key] for key in profile_columns))
            writer.writerow((label, identity, record.channel, record.observation, record.status.value,
                record.explanation, record.scale.scale_id, record.scale.units, raw_output.output_identity,
                processed_output.processing_identity, *profile, provenance["context_fingerprint"],
                json.dumps(_json_value(provenance["member_ids"])),
                *(provenance[key] for key in ("member_fingerprint", "body_fingerprint", "anchor_fingerprint")),
                json.dumps(_json_value(record.derived_from), sort_keys=True), json.dumps(_json_value(record.source_ids)),
                json.dumps(_json_value(provenance["numerical_diagnostics"]), sort_keys=True),
                json.dumps(_json_value(provenance["recipe_versions"]), sort_keys=True)))
    return metadata


def run(directory: Path, *, process_position: bool = False, reuse_scene_raw_cache: Path | None = None,
        position_method: str = "legacy") -> dict:
    """Replay current Grid/optional scene raw and explicitly opt in to position processing."""
    if position_method not in ("legacy", "peer-bay", "rooted-gaussian"):
        raise ValueError("position method must be 'legacy', 'peer-bay' or 'rooted-gaussian'")
    if position_method != "legacy" and not process_position:
        raise ValueError(f"{position_method} position method requires --process-position")
    directory = Path(directory).resolve()
    if directory.exists():
        raise FileExistsError(f"output directory must be new: {directory}")
    started = time.perf_counter()
    accepted_manifest = _accepted_artifacts()
    source_before = frame.source_identity(frame.IFC)
    inputs = frame.load_frame_inputs()
    scene_source = Path(reuse_scene_raw_cache).resolve() if reuse_scene_raw_cache is not None else None
    scene_source_bytes = scene_source.read_bytes() if scene_source is not None else None
    scene_source_hash = frame._hash(scene_source) if scene_source is not None else None
    print("Authenticated original IFC, complete Bodies and original PCA; replaying accepted Grid raw only", flush=True)
    directory.mkdir(parents=True, exist_ok=False)
    cache = directory / "frame_raw_cache.json"
    shutil.copyfile(ACCEPTED / cache.name, cache)
    if frame._hash(cache) != ACCEPTED_HASHES[cache.name]:
        raise ValueError("copied accepted raw receipt differs")
    # The existing strict entry rebuilds current sources/contract from authenticated
    # inputs before reuse; a mismatch cannot cold-compute Grid or run B/D processing.
    first_grid = frame.run_group_grid_alignment_package_from_retained_facts(**inputs, cache_path=cache,
        require_raw_cache_hit=True, output_processor=None)
    repeat_grid = frame.run_group_grid_alignment_package_from_retained_facts(**inputs, cache_path=cache,
        require_raw_cache_hit=True, output_processor=None)
    if (not first_grid["cache_hit"] or not repeat_grid["cache_hit"]
            or first_grid["raw_output"] != repeat_grid["raw_output"]
            or first_grid["processed_output"] is not None or repeat_grid["processed_output"] is not None):
        raise AssertionError("strict Grid raw-only replay did not preserve the accepted publication")
    upstream = serialize_evidence_package_output(first_grid["raw_output"])
    if upstream != json.loads((ACCEPTED / "package_raw.json").read_text(encoding="utf-8")):
        raise ValueError("replayed Grid publication differs from the accepted raw publication")
    scene_cache = directory / "scene_raw_cache.json"
    scene_reuse = None
    if scene_source_bytes is not None:
        scene_cache.write_bytes(scene_source_bytes)
        if frame._hash(scene_cache) != scene_source_hash:
            raise ValueError("copied scene raw receipt differs")
        scene_reuse = {"source_path": str(scene_source), "copied_path": str(scene_cache),
                       "sha256": scene_source_hash, "bytes": len(scene_source_bytes)}
    processor = None
    if process_position:
        from features.scene_grid_position_processing import build_scene_grid_position_processor
        processor = (build_scene_grid_position_processor(method=position_method) if position_method != "legacy"
                     else build_scene_grid_position_processor())
    scene_args = {"scene_id": "designated-ifc-furniture-layout", "grid_result": first_grid,
        "current_grid_sources": first_grid["raw_output"].source_envelopes,
        "current_grid_contract": first_grid["contract"], "package_planes": inputs["package_planes"],
        "cache_path": scene_cache}
    if process_position:
        scene_args["output_processor"] = processor
    if scene_source is not None:
        scene_args["require_raw_cache_hit"] = True
    first = run_scene_grid_relation_package_from_retained_facts(**scene_args)
    repeat = run_scene_grid_relation_package_from_retained_facts(**scene_args)
    if (first["cache_hit"] != (scene_source is not None) or not repeat["cache_hit"]
            or first["raw_output"] != repeat["raw_output"]):
        raise AssertionError("scene raw replay publication or required cache hits differ")
    processed = first["processed_output"]
    if process_position:
        if (processed is None or processed.error_code is not None or processed != repeat["processed_output"]
                or first["processed_cache_hit"] or not repeat["processed_cache_hit"]
                or first["status"]["freshness"] != "fresh" or repeat["status"]["freshness"] != "fresh"):
            raise AssertionError("position processing must publish identically on independent cache miss/hit")
    elif processed is not None or repeat["processed_output"] is not None:
        raise AssertionError("raw-only scene replay unexpectedly processed output")
    raw = first["raw_output"]
    relation = _relation(raw)
    if relation["upstream_grid_output"] != upstream:
        raise AssertionError("scene publication changed upstream raw lineage")
    count = len(relation["groups"])
    if len(relation["pairs"]) != count * (count - 1) // 2:
        raise AssertionError("scene pair scope is incomplete")
    frame._write_json(directory / "scene_raw.json", serialize_evidence_package_output(raw))
    frame._write_json(directory / "scene_contract.json", first["contract"])
    frame._write_json(directory / "grid_contract.json", first_grid["contract"])
    visual = _export_relations(raw, directory)
    direction = _copy_direction(directory)
    processed_visual = direction_processed = None
    if process_position:
        frame._write_json(directory / "scene_processed.json", serialize_evidence_processed_output(processed))
        processed_visual = _export_processed_position(raw, processed, directory)
        direction_processed = _copy_direction_processed(directory)
    source_after = frame.source_identity(frame.IFC)
    if (source_before != source_after or source_after != accepted_manifest["source"]
            or source_after["sha256"] != inputs["source_identity"]["original_ifc"]["sha256"]):
        raise AssertionError("original IFC identity changed")
    _accepted_artifacts()
    if frame._hash(cache) != ACCEPTED_HASHES[cache.name]:
        raise AssertionError("copied Grid raw receipt changed")
    if scene_reuse is not None and (frame._hash(scene_source) != scene_source_hash
                                   or frame._hash(scene_cache) != scene_source_hash):
        raise AssertionError("source or copied scene raw receipt changed")
    for path, expected in ((frame.BUNDLE, frame.BUNDLE_HASH), (frame.PCA_RECEIPT, frame.PCA_HASH),
                           (frame.REGISTRATION, frame.REGISTRATION_HASH)):
        if frame._hash(path) != expected:
            raise AssertionError(f"authenticated source input changed: {path}")
    lifecycle = {name: {key: value[key] for key in ("cache_hit", "cache_key", "status", "cache_status", "package_freshness")}
        for name, value in (("grid_first", first_grid), ("grid_repeat", repeat_grid), ("scene_first", first), ("scene_repeat", repeat))}
    if process_position:
        for name, value in (("scene_first", first), ("scene_repeat", repeat)):
            lifecycle[name]["processed_cache_hit"] = value["processed_cache_hit"]
    manifest = {"model_currentness": "historical",
        "source": source_after, "source_before_after_equal": True,
        "group_members": relation["source_scope"]["group_members"], "groups": count,
        "finite_axes": len(relation["grid_reference"]["axes"]), "cells": len(relation["grid_reference"]["cells"]),
        "pair_count": len(relation["pairs"]), "pair_status_counts": dict(Counter(pair["status"] for pair in relation["pairs"])),
        "units": {"coordinates": "analysis-plane m", "area": "m2", "bay_share": "dimensionless", "axis_ratio": "dimensionless"},
        "pair_order": "all unordered pairs of sorted original group_ids; delta_xy = second - first",
        "pair_rows_independent": False, "measurement_scope": relation["measurement_scope"], "path_distance": "excluded",
        "domain_binding": relation["domain_binding"], "estimand_scope": relation["estimand_scope"],
        "space_grid_position_association": {"observation": None, "status": "not_evaluated",
            "reason": "independent placement domain, structural reference estimand/null model and endpoint semantics are not authenticated"},
        "new_scene_direction_scalar": None, "processed_output": None,
        "transform_policy": {"groups_only_common_translation": "pair vectors/distances preserved; Grid-relative facts change",
            "joint_rigid_transform": "relations preserved; vector components transform with the frame"},
        "upstream": {"raw_output_identity": first_grid["raw_output"].output_identity,
            "raw_payload_fingerprint": upstream["payload_fingerprint"], "contract_identity": first_grid["contract"]["package_identity"],
            "receipt": {"source_path": str(ACCEPTED / cache.name), "copied_path": str(cache), "sha256": frame._hash(cache)},
            "original_pca_source_identities": [source.cache_identity["identity"] for source in inputs["axis_envelopes"]]},
        "inputs": {"body": {"path": str(frame.BUNDLE), "sha256": frame.BUNDLE_HASH},
            "pca": {"path": str(frame.PCA_RECEIPT), "sha256": frame.PCA_HASH},
            "registration": {"path": str(frame.REGISTRATION), "sha256": frame.REGISTRATION_HASH}},
        "scene_output_identity": raw.output_identity, "lifecycle": lifecycle, "visual": visual, "direction_reuse": direction,
        "direction_semantics": "Accepted per-group D = paired angular deviation total / 90; no new scene direction average",
        "coverage_convention": "unestablished remainder is unknown local reference, not automatically outside; missing shares stay null",
        "user_visual_review": "pending", "elapsed_seconds": time.perf_counter() - started,
        "artifacts": {path.name: {"sha256": frame._hash(path), "bytes": path.stat().st_size}
                      for path in directory.iterdir() if path.is_file()}}
    if scene_reuse is not None:
        manifest["scene_raw_receipt_reuse"] = scene_reuse
    if process_position:
        # The new per-group descriptive channel supersedes only the old raw-only
        # no-scalar rationale; it does not create a scene scalar or calibrate D.
        del manifest["space_grid_position_association"]
        manifest["processed_output"] = {"channels": len(processed.outputs),
            "channel": "centroid_recurrence_discrepancy", "scale_id": processed.outputs[0].scale.scale_id,
            "normalization": "e_i/(1+e_i)", "value_range": [0, 1], "units": "dimensionless",
            "raw_output_identity": processed.raw_output_identity, "raw_payload_fingerprint": processed.raw_payload_fingerprint,
            "processing_identity": processed.processing_identity, "processor_id": processed.processor_id,
            "processor_version": processed.processor_version, "parameters": _json_value(processed.parameters),
            "status_counts": dict(Counter(record.status.value for record in processed.outputs)),
            "group_diagnostics": {record.target["id"]: {"status": record.status.value, "value": record.observation,
                "reason": record.explanation, "derived_from": _json_value(record.derived_from),
                "source_ids": _json_value(record.source_ids), "provenance": _json_value(record.provenance)}
                for record in processed.outputs},
            "measurement_scope": "complete-context centroid recurrence; full Bodies shown only as context",
            "numerical_scope": "one complete original-group fit over every actual finite bay, including empty bays",
            "polarity": "larger means more descriptive discrepancy; one is an asymptotic ceiling"}
        if processed.outputs[0].scale.scale_id == _PEER_SCALE_ID:
            manifest["processed_output"].update(normalization="e_i/2", measurement_scope=_PEER_MEASUREMENT_SCOPE,
                numerical_scope=_PEER_NUMERICAL_SCOPE, applicability=_PEER_APPLICABILITY,
                polarity="larger means more observed-peer discrepancy; fixed endpoints 0 and 1 correspond to raw 0 and 2")
        elif processed.outputs[0].scale.scale_id == _GAUSSIAN_SCALE_ID:
            manifest["processed_output"].update(normalization=_GAUSSIAN_NORMALIZATION,
                measurement_scope=_GAUSSIAN_MEASUREMENT_SCOPE, numerical_scope=_GAUSSIAN_NUMERICAL_SCOPE,
                applicability=_GAUSSIAN_APPLICABILITY,
                polarity="larger means less nearest observed rooted common-view recurrence; fixed range 0 to 1")
        manifest["processed_visual"] = processed_visual
        manifest["direction_processed_reuse"] = direction_processed
    frame._write_json(directory / "manifest.json", manifest)
    print(json.dumps({"output": str(directory), "groups": count, "pairs": manifest["pair_count"],
        "grid_cache_hits": [True, True], "scene_cache_hits": [first["cache_hit"], repeat["cache_hit"]],
        "processed_output": None if processed is None else processed.processing_identity}, indent=2), flush=True)
    return manifest


def main() -> None:
    """Run the designated IFC replay into a new delivery directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--process-position", action="store_true", help="Process and draw published per-group centroid recurrence discrepancy")
    parser.add_argument("--position-method", choices=("legacy", "peer-bay", "rooted-gaussian"), default="legacy",
                        help="Choose the explicit position processor; nonlegacy methods require --process-position")
    parser.add_argument("--reuse-scene-raw-cache", type=Path,
                        help="Require exact current scene receipt reuse; never cold-compute on a miss")
    args = parser.parse_args()
    options = {"position_method": args.position_method} if args.position_method != "legacy" else {}
    run(args.output or ROOT / "outputs/design/scene_grid_relation_ifc" /
        datetime.now(timezone.utc).strftime("run_%Y%m%dT%H%M%SZ"),
        process_position=args.process_position, reuse_scene_raw_cache=args.reuse_scene_raw_cache, **options)


if __name__ == "__main__":
    main()
