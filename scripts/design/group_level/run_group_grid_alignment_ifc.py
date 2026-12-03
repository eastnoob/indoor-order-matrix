"""Publish and plot Frame relationships using only the designated real IFC facts."""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import time

from shapely.geometry import box, shape

from adapters import ifc_bonsai
from features.field_core import (
    FieldQuery, _json_value, deserialize_evidence_package_output,
    serialize_evidence_package_output, serialize_evidence_processed_output,
)
from features.group_distance import _shape
from features.group_grid_alignment import read_axis_position
from features.group_grid_alignment_evidence_package import _validate_axis_sources, run_group_grid_alignment_package_from_retained_facts
from features.group_grid_alignment_processing import build_group_grid_alignment_processor
from features.scene_contract import AnalysisPlane
from scripts.design.group_level.run_group_distance_ifc import PINNED_SOURCE, retained_input, source_identity


ROOT = Path(__file__).resolve().parents[3]
IFC = PINNED_SOURCE
BUNDLE = ROOT.parent / ("order_analyzer_free_space_distance_bridge/outputs/design/"
                      "group_distance_ifc/run_v4_eight_neighbor/input_bundle.json")
BUNDLE_HASH = "28e5304317ef52519d4c6d8c37ff17495032ec331f63e8333d7f15df72a1f93d"
PCA_RECEIPT = Path("D:/temp/oa-current-modulation-20261118-d21ae16f/cache/sources/"
    "7687a0ae008ae80daef116503ab85e14ee6ce0192d3508c918ec54e38236a5d3/outputs/"
    "group-axis-potential/combined/raw/2b02484c77d50c94e94b872e515c13b4f6c35ea9656638f9e92fb66b1cbceafd/payload.json")
PCA_HASH = "abee922003cf6b37870ff9fc371263e7ff6b760ebb93c7423098e1fc45aac624"
REGISTRATION = ROOT / ".worktrees/group-distance-decay/.superpowers/sdd/distance-potential-input-alignment-20261115/compatibility-report.json"
REGISTRATION_HASH = "cba773eb7efebbb0e36b76db0f31a9d31ceed431572b41c927c2993773abe68d"


def _hash(path: Path) -> str:
    """Stream fingerprints without keeping the IFC's bytes in memory."""
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _read_authenticated(path: Path, expected: str) -> dict:
    """Require the accepted retained artifact before reading its facts."""
    if _hash(path) != expected:
        raise ValueError(f"retained input hash differs: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, value: object) -> None:
    """Write finite JSON while preserving explicit unavailable values as null."""
    path.write_text(json.dumps(_json_value(value), indent=2, sort_keys=True,
                               allow_nan=False, ensure_ascii=False) + "\n", encoding="utf-8")


def load_frame_inputs() -> dict:
    """Authenticate one source Grid, retained full Body and the same original PCA."""
    source = source_identity(IFC)
    body_data = _read_authenticated(BUNDLE, BUNDLE_HASH)
    bundle = retained_input(BUNDLE)
    potential = deserialize_evidence_package_output(_read_authenticated(PCA_RECEIPT, PCA_HASH)["raw_output"])
    registration = _read_authenticated(REGISTRATION, REGISTRATION_HASH)
    plane = AnalysisPlane.from_dict({key: body_data["analysis_plane"][key]
        for key in ("name", "identity", "revision", "origin", "basis")})

    module = ifc_bonsai._load_ifcopenshell()
    model = module.open(str(IFC))
    _, scale, _, _ = ifc_bonsai._native_length_unit(model)
    grids, axes, uncertainty = ifc_bonsai._native_grid_records(model, scale, module)
    native_groups = {item.id: item for item in ifc_bonsai._native_group_records(model)
                     if item.group_role == "furniture_group"}
    if len(grids) != 1 or uncertainty:
        raise ValueError("the confirmed unique source Grid must be completely readable")
    group_ids = {group.group_id for group in bundle.groups}
    sources = potential.source_envelopes
    if (potential.package_id != "group-axis-potential" or len(group_ids) != 37
            or len(sources) != 37 or group_ids != set(native_groups)
            or group_ids != {item.target["id"] for item in sources}):
        raise ValueError("source, Body and original PCA group inventories must agree")

    query = FieldQuery(frame="ifc-world-plan", plane=plane.to_dict(),
        height_band=None, domain_id=None, revision="group-grid-alignment-full-body-v1",
        demand={"projection": "full_height_body_union", "reference_grid_id": grids[0].id})
    _validate_axis_sources(sources, bundle.groups, {"original_ifc": source}, query)
    source_by_group = {item.target["id"]: item for item in sources}
    unique_members = set()
    for group in bundle.groups:
        pca = source_by_group[group.group_id]
        records = [item for item in pca.value["channels"] if item.channel == "overall_group_axis"]
        if len(records) != 1 or records[0].status.value != "computed":
            raise ValueError("each real group must retain its one computed original axis")
        members = set(group.source_refs)
        if (members != set(native_groups[group.group_id].member_refs)
                or group.status != "available"):
            raise ValueError("original member identities, Body completeness or PCA source differ")
        _shape(group.components)
        unique_members.update(members)
        # Only normal translation is accepted for these full-height XY projections.
        original_plane = pca.query.plane
        if (_json_value(original_plane["basis"]) != _json_value(plane.basis)
                or _json_value(original_plane) != registration["coordinate_mapping"]["old_axis_plane"]
                or any(sum((plane.origin[i] - original_plane["origin"][i]) * direction[i]
                           for i in range(3)) != 0 for direction in plane.basis[:2])
                or pca.query.domain_id is not None or pca.query.height_band is not None):
            raise ValueError("retained PCA plane/query cannot be registered as the same XY projection")
    mapping = registration["coordinate_mapping"]
    authentication = registration["authentication"]
    binding = authentication["distance_source_binding"]
    body_source = bundle.source_identity
    projects = model.by_type("IfcProject")
    full_height = "full-height plan projections only; not finite-band occupancy equivalence"
    body_semantics = ("Whole-height projected canonical-capture Body meshes, flattened per group then unioned for centroid; "
                      "adapter _group_projections passes no height band and does not clip groups to S3.")
    if (len(unique_members) != 95 or tuple(bundle.origin_offset) != (0, 0)
            or mapping["origin_delta_in_plane_m"] != [0, 0]
            or mapping["distance_plane"] != _json_value(bundle.analysis_plane)
            or mapping["distance_origin_offset"] != _json_value(bundle.origin_offset)
            or mapping["origin_delta_world_m"] != [plane.origin[i] - original_plane["origin"][i] for i in range(3)]
            or mapping["applies_to"] != full_height
            or registration["geometry_semantics"]["distance_groups"] != body_semantics
            or authentication["axis_source_sha256"] != source["sha256"]
            or binding["original_ifc"]["sha256"] != source["sha256"]
            or Path(body_source["ifc_source_identity"]).resolve() != Path(binding["retained_geometry_ifc"]["path"]).resolve()
            or binding["raw_step_entity_comparison"]["status"] != "verified"
            or body_source["frame"] != "world" or len(projects) != 1
            or body_source["project_global_id"] != projects[0].GlobalId):
        raise ValueError("accepted Body/Analysis registration no longer applies")

    # Authenticate whole containers above, but hash only the facts Grid consumes.
    # Capture-wide fingerprints also cover unrelated occupancy/inventory changes.
    original_content = {"sha256": source["sha256"]}
    registration_facts = {"original_ifc_sha256": source["sha256"],
        "original_entities_preserved": binding["raw_step_entity_comparison"]["status"],
        "distance_plane": mapping["distance_plane"], "old_axis_plane": mapping["old_axis_plane"],
        "distance_origin_offset": mapping["distance_origin_offset"],
        "origin_delta_in_plane_m": mapping["origin_delta_in_plane_m"],
        "origin_delta_world_m": mapping["origin_delta_world_m"], "applies_to": full_height}
    return {"grid": grids[0], "axes": axes, "groups": bundle.groups,
        "axis_envelopes": sources, "query": query, "package_planes": (plane,),
        "source_identity": {"original_ifc": original_content,
            "body_capture": {key: body_source[key] for key in ("frame", "project_global_id")}},
        "reference_provenance": {"selection": "user_confirmed_unique_source_grid_for_this_analysis",
            "native_furniture_grid_ownership_claimed": False, "source_ifc": original_content},
        "body_provenance": {"estimand": "full_height_body_projection_union",
            "clipped_to_occupancy_band_or_analysis_domain": False,
            "registration": registration_facts,
            "analysis_and_body_representations_identical": False},
        "group_completeness": {group_id: True for group_id in group_ids},
        "origin_offset": bundle.origin_offset}


def _channels(raw_output) -> dict:
    """Read published raw channels, so plotting cannot bypass the package result."""
    grouped = {}
    for output in raw_output.outputs:
        grouped.setdefault(output.target["id"], {})[output.channel] = _json_value(output.observation)
    return grouped


def _parts(geometry):
    """Yield true polygon components while retaining their interior rings."""
    if geometry.geom_type == "Polygon":
        yield geometry
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            yield from _parts(part)


def _draw_area(ax, geometry, *, facecolor, edgecolor, alpha=1, linewidth=.6, zorder=2,
               hatch=None, gid=None):
    """Draw compound polygon paths with actual holes instead of filling an envelope."""
    from matplotlib.path import Path as PlotPath
    from matplotlib.patches import PathPatch
    from shapely.geometry.polygon import orient

    for component_index, polygon in enumerate(_parts(geometry)):
        polygon = orient(polygon, sign=1)
        # SVG IDs address one component; preserve the group prefix across disconnected Bodies.
        component_gid = gid if gid is None or component_index == 0 else f"{gid}-component-{component_index + 1}"
        paths = [PlotPath(list(ring.coords), [PlotPath.MOVETO] +
                          [PlotPath.LINETO] * (len(ring.coords) - 2) + [PlotPath.CLOSEPOLY])
                 for ring in (polygon.exterior, *polygon.interiors)]
        ax.add_patch(PathPatch(PlotPath.make_compound_path(*paths), facecolor=facecolor,
            edgecolor=edgecolor, alpha=alpha, linewidth=linewidth, zorder=zorder, hatch=hatch, gid=component_gid))


def _draw_axes(ax, reference, *, labels=True):
    """Show each original finite source axis once, retaining its real U/V family."""
    counts, axis_labels = Counter(), {}
    for axis in reference["axes"]:
        family = axis["family"][0]
        counts[family] += 1
        label = f"{family}{counts[family]}"
        axis_labels[axis["axis_id"]] = label
        coordinates = list(shape(axis["geometry"]).coords)
        color = "#2474a8" if family == "U" else "#b86113"
        ax.plot(*zip(*coordinates), color=color, linewidth=1.25, zorder=1)
        if labels:
            ax.annotate(label, coordinates[-1], xytext=(3, 3), textcoords="offset points",
                        color=color, fontsize=8, clip_on=True)
    return axis_labels


def _format_mean(value):
    """Keep missing directional means distinct from a numeric zero."""
    return "unavailable" if value is None else " / ".join(f"{item:.2f}" for item in value)


def visualize_frame(inputs: dict, raw_output, directory: Path) -> dict:
    """Render all original groups, then explain one actual multi-bay group in detail."""
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from matplotlib.lines import Line2D

    readings = _channels(raw_output)
    ids = sorted(readings)
    labels = {group_id: f"G{index:02d}" for index, group_id in enumerate(ids, 1)}
    geometry = {group.group_id: _shape(group.components) for group in inputs["groups"]}
    reference = readings[ids[0]]["grid_reference"]["reference"]
    # Choose an actual clearly shared footprint as the explanatory example only.
    # This display choice is neither a grouping decision nor an output score.
    focus_id = max(ids, key=lambda group_id: (
        len([entry for entry in readings[group_id]["bay_overlap"]["entries"] if entry["area_m2"] > 0]),
        -(readings[group_id]["bay_overlap"].get("maximum_bay_share") or 0), geometry[group_id].area))

    fig, ax = plt.subplots(figsize=(16, 8), layout="constrained")
    _draw_axes(ax, reference)
    for cell_index, cell in enumerate(reference["cells"], 1):
        point = shape(cell["geometry"]).representative_point()
        ax.text(point.x, point.y, f"B{cell_index}", color="#64748b", alpha=.8,
                fontsize=8, ha="center", va="center", zorder=0)
    for group_id in ids:
        focused = group_id == focus_id
        _draw_area(ax, geometry[group_id], facecolor="#d8b4fe" if focused else "#d6d9df",
                   edgecolor="#7e22ce" if focused else "#333b44", linewidth=1 if focused else .45)
        point = geometry[group_id].representative_point()
        ax.annotate(labels[group_id], (point.x, point.y), xytext=(3, 3), textcoords="offset points",
                    fontsize=7, color="#6b21a8" if focused else "#26313c")
    ax.set_title("Real IFC Frame overview: 37 original furniture groups, 9 finite axes, 10 bays\n"
                 "Blue: actual U axes | Orange: actual V axes | Grey: full Body footprints (holes retained)",
                 loc="left", fontsize=13, linespacing=1.6)
    ax.set(xlabel="Analysis-plane X (m)", ylabel="Analysis-plane Y (m)")
    ax.set_aspect("equal")
    ax.margins(.05)
    ax.grid(alpha=.12)
    for suffix in ("png", "svg"):
        fig.savefig(directory / f"frame_overview.{suffix}", dpi=180)
    plt.close(fig)

    group = readings[focus_id]
    area, direction = group["bay_overlap"], group["direction_deviation"]
    fig, (ax, text_ax) = plt.subplots(1, 2, figsize=(15, 8), layout="constrained",
                                    gridspec_kw={"width_ratios": [1.25, 1]})
    axis_labels = _draw_axes(ax, reference, labels=False)
    colors = ("#bfdbfe", "#fed7aa", "#ddd6fe", "#fde68a")
    occupied = [entry for entry in area["entries"] if entry["area_m2"] > 0]
    bay_labels = {cell["cell_id"]: f"B{index}" for index, cell in enumerate(reference["cells"], 1)}
    lines = [f"{labels[focus_id]} - original group (not split into new groups)", "",
             f"Full Body union: {area['group_area_m2']:.4f} m2",
             f"Established bay coverage: {100 * area['coverage']:.2f}%", "",
             "Actual occupied area by bay:"]
    for index, entry in enumerate(occupied):
        domain = shape(entry["intersection"])
        _draw_area(ax, domain, facecolor=colors[index % len(colors)], edgecolor="#25313d", linewidth=.9)
        label = bay_labels[entry["cell_id"]]
        lines.append(f"  {label}: {entry['area_m2']:.4f} m2 = {100 * entry['group_share']:.2f}% of group")
    if not shape(area["unestablished_geometry"]).is_empty:
        _draw_area(ax, shape(area["unestablished_geometry"]), facecolor="#f3f4f6", edgecolor="#6b7280")
    axis = direction.get("axis", {})
    if axis.get("status") == "computed":
        source_center = axis["descriptor"]["center"]
        length = max(geometry[focus_id].bounds[2] - geometry[focus_id].bounds[0],
                     geometry[focus_id].bounds[3] - geometry[focus_id].bounds[1]) * .55
        for angle, color in ((axis["main_angle_degrees"], "#a21caf"),
                             (axis["companion_angle_degrees"], "#047857")):
            dx, dy = length * math.cos(math.radians(angle)), length * math.sin(math.radians(angle))
            ax.plot([source_center[0] - dx, source_center[0] + dx],
                    [source_center[1] - dy, source_center[1] + dy], color=color, linewidth=2.5, zorder=5)
        lines += ["", "Same original PCA pair at every occupied location:",
                  f"  Main / companion: {axis['main_angle_degrees']:.2f} / {axis['companion_angle_degrees']:.2f} deg",
                  f"  Original clarity: {axis['clarity']:.4f}",
                  f"  Covered mean deviations: {_format_mean(direction.get('covered_mean_degrees'))} deg",
                  f"  Whole-group means: {_format_mean(direction.get('whole_group_mean_degrees'))} deg",
                  f"  Numerical method: {direction.get('method', 'unavailable')}"]
    if occupied:
        largest = max(occupied, key=lambda entry: entry["area_m2"])
        point = shape(largest["intersection"]).representative_point()
        ax.scatter([point.x], [point.y], s=44, color="#111827", marker="x", zorder=6)
        ax.annotate("P", (point.x, point.y), xytext=(5, 5), textcoords="offset points", fontsize=10)
        lines += ["", f"P = one actual occupied point in {bay_labels[largest['cell_id']]}",
                  "Example of retained position fields; not a group mean:"]
        for channel in ("axis_position_u", "axis_position_v"):
            entry = next(item for item in group[channel]["entries"] if item["cell_id"] == largest["cell_id"])
            sample = read_axis_position(entry, (point.x, point.y))
            if sample["status"] == "computed":
                first, second = sample["distances"]
                lines += [f"  {axis_labels[first['axis_id']]} / {axis_labels[second['axis_id']]} distances: "
                          f"{first['distance_m']:.3f} / {second['distance_m']:.3f} m",
                          f"    d1 / (d1+d2) = {sample['ratio']:.4f}"]
    bounds = [shape(cell["geometry"]).bounds for cell in reference["cells"]
              if cell["cell_id"] in {entry["cell_id"] for entry in occupied}]
    bounds.append(geometry[focus_id].bounds)
    ax.set_xlim(min(bound[0] for bound in bounds) - .5, max(bound[2] for bound in bounds) + .5)
    ax.set_ylim(min(bound[1] for bound in bounds) - .5, max(bound[3] for bound in bounds) + .5)
    viewport = box(ax.get_xlim()[0], ax.get_ylim()[0], ax.get_xlim()[1], ax.get_ylim()[1])
    for axis_record in reference["axes"]:
        visible = shape(axis_record["geometry"]).intersection(viewport)
        if visible.geom_type == "LineString" and visible.length > 0:
            label_point = visible.interpolate(.05, normalized=True)
            ax.annotate(axis_labels[axis_record["axis_id"]], (label_point.x, label_point.y),
                        xytext=(4, 4), textcoords="offset points", fontsize=9,
                        color="#2474a8" if axis_record["family"] == "UAxes" else "#b86113")
    for cell in reference["cells"]:
        if cell["cell_id"] in {entry["cell_id"] for entry in occupied}:
            label_point = shape(cell["geometry"]).representative_point()
            ax.text(label_point.x, label_point.y, bay_labels[cell["cell_id"]],
                    color="#64748b", fontsize=11, ha="center", va="center")
    ax.set_aspect("equal")
    ax.set(xlabel="Analysis-plane X (m)", ylabel="Analysis-plane Y (m)",
           title=f"{labels[focus_id]}: occupied bay pieces and the same whole-group axes")
    ax.legend(handles=[Line2D([0], [0], color="#a21caf", lw=2, label="PCA main"),
                       Line2D([0], [0], color="#047857", lw=2, label="Same PCA companion")],
              loc="best", fontsize=8)
    text_ax.set_axis_off()
    text_ax.text(0, .98, "\n".join(lines), va="top", fontsize=10, linespacing=1.5)
    text_ax.text(0, .02, "Colors identify occupied bays. No good/bad threshold or score.\n"
                 "Distances and deviations describe separate relations to real IFC axes.",
                 va="bottom", fontsize=9, color="#475569")
    for suffix in ("png", "svg"):
        fig.savefig(directory / f"frame_focus.{suffix}", dpi=180)
    plt.close(fig)

    with (directory / "group_readings.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("label", "group_id", "body_area_m2", "occupied_bays", "bay_coverage",
                         "main_angle_deg", "companion_angle_deg", "clarity", "main_mean_deg",
                         "companion_mean_deg", "direction_status", "direction_coverage"))
        for group_id in ids:
            group = readings[group_id]
            bay, deviation = group["bay_overlap"], group["direction_deviation"]
            axes = deviation.get("axis", {})
            means = deviation.get("whole_group_mean_degrees") or [None, None]
            writer.writerow((labels[group_id], group_id, bay["group_area_m2"],
                len([entry for entry in bay["entries"] if entry["area_m2"] > 0]), bay["coverage"],
                axes.get("main_angle_degrees"), axes.get("companion_angle_degrees"), axes.get("clarity"),
                *means, deviation["status"], group["direction_coverage"].get("coverage")))
    return {"focus_group_id": focus_id, "focus_label": labels[focus_id], "group_labels": labels,
            "overview": str(directory / "frame_overview.png"), "focus": str(directory / "frame_focus.png")}


def _plot_processed_channel(inputs, raw_output, processed_output, channel):
    """Color original Bodies on a fixed ruler while keeping null and covered scope visible."""
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import Normalize
    from matplotlib.patches import Patch

    titles = {
        "axis_distance_imbalance": ("Position B: mean dual-family axis-distance imbalance", "B", "imbalance"),
        "paired_direction_deviation": ("Direction D: paired total angular deviation / 90", "D", "deviation"),
    }
    title, symbol, meaning = titles[channel]
    geometry = {group.group_id: _shape(group.components) for group in inputs["groups"]}
    records = {record.target["id"]: record for record in processed_output.outputs if record.channel == channel}
    if set(records) != set(geometry):
        raise ValueError("processed view must represent every original Body group")
    ids = sorted(geometry)
    reference = _channels(raw_output)[ids[0]]["grid_reference"]["reference"]
    fig, ax = plt.subplots(figsize=(16, 9), layout="constrained")
    _draw_axes(ax, reference)
    norm, cmap = Normalize(vmin=0, vmax=1), plt.get_cmap("viridis")
    for index, group_id in enumerate(ids, 1):
        record = records[group_id]
        missing = record.observation is None
        covered = record.provenance["scope"] != "whole"
        # Scope is categorical: a near-one area ratio cannot turn covered evidence into whole.
        _draw_area(ax, geometry[group_id], facecolor="#e5e7eb" if missing else cmap(norm(record.observation)),
            edgecolor="#374151", linewidth=.7, hatch="xxx" if missing else "///" if covered else None,
            gid=group_id)
        point = geometry[group_id].representative_point()
        ax.annotate(f"G{index:02d}", (point.x, point.y), xytext=(3, 3), textcoords="offset points",
            fontsize=7, color="#111827", zorder=5,
            bbox={"facecolor": "white", "edgecolor": "none", "alpha": .7, "pad": .3})
    # Both views include the same full Bodies and the actual finite source endpoints.
    bounds = [item.bounds for item in geometry.values() if not item.is_empty]
    bounds += [shape(axis["geometry"]).bounds for axis in reference["axes"]]
    x0, y0 = min(item[0] for item in bounds), min(item[1] for item in bounds)
    x1, y1 = max(item[2] for item in bounds), max(item[3] for item in bounds)
    padding = .05 * max(x1 - x0, y1 - y0)
    ax.set_xlim(x0 - padding, x1 + padding)
    ax.set_ylim(y0 - padding, y1 + padding)
    ax.set_aspect("equal")
    ax.set(xlabel="Analysis-plane X (m)", ylabel="Analysis-plane Y (m)")
    ax.set_title(f"{title}\n{len(ids)} original furniture groups | full Body footprints, holes retained | "
                 "actual finite U/V axes", loc="left", fontsize=13, linespacing=1.6)
    ax.grid(alpha=.12)
    colorbar = fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=ax, shrink=.75, pad=.025)
    colorbar.set_label(f"{symbol} (dimensionless, fixed 0–1)\nlarger = more {meaning}", fontsize=10)
    ax.legend(handles=[Patch(facecolor="white", edgecolor="#374151", label="whole scope"),
        Patch(facecolor="white", edgecolor="#374151", hatch="///", label="covered scope only"),
        Patch(facecolor="#e5e7eb", edgecolor="#374151", hatch="xxx", label="null / unavailable")],
        loc="lower left", fontsize=8, framealpha=.95)
    return fig, ax


def visualize_processed_frame(inputs, raw_output, processed_output, directory):
    """Export two independent full-scene maps and exact scalar/status/lineage CSV rows."""
    from matplotlib import pyplot as plt

    labels = {group_id: f"G{index:02d}" for index, group_id in enumerate(
        sorted(group.group_id for group in inputs["groups"]), 1)}
    paths = {}
    for channel, name in (("axis_distance_imbalance", "grid_position_imbalance"),
                          ("paired_direction_deviation", "grid_direction_deviation")):
        fig, _ = _plot_processed_channel(inputs, raw_output, processed_output, channel)
        for suffix in ("png", "svg"):
            fig.savefig(directory / f"{name}.{suffix}", dpi=180)
        plt.close(fig)
        paths[channel] = str(directory / f"{name}.png")
    with (directory / "group_processed_readings.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("label", "group_id", "channel", "value", "status", "scope", "coverage", "scale_id",
                         "units", "raw_output_identity", "processing_identity", "derived_from", "source_ids", "explanation"))
        for record in sorted(processed_output.outputs, key=lambda item: (item.target["id"], item.channel)):
            writer.writerow((labels[record.target["id"]], record.target["id"], record.channel,
                record.observation, record.status.value, record.provenance["scope"], record.provenance["coverage"],
                record.scale.scale_id, record.scale.units, raw_output.output_identity, processed_output.processing_identity,
                json.dumps(_json_value(record.derived_from), sort_keys=True),
                json.dumps(_json_value(record.source_ids)), record.explanation))
    return {"group_labels": labels, "channels": paths, "color_scale": [0, 1],
            "scope_legend": {"solid": "whole", "///": "covered", "xxx": "null"}}


def main() -> None:
    """Authenticate once, process the current raw publication and retain inspectable evidence."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--reuse-raw-cache", type=Path,
                        help="Require this retained raw receipt to match current sources; never cold-compute on a miss")
    parser.add_argument("--processing-integration-max-triangles", type=int, default=4096,
                        help="Independent processed B integration budget (default: 4096)")
    args = parser.parse_args()
    directory = (args.output or ROOT / "outputs/design/group_grid_alignment_ifc" /
                 datetime.now(timezone.utc).strftime("run_%Y%m%dT%H%M%SZ")).resolve()
    if directory.exists():
        raise FileExistsError(f"output directory must be new: {directory}")
    processor = build_group_grid_alignment_processor(
        integration_max_triangles=args.processing_integration_max_triangles)
    started = time.perf_counter()
    source_before = source_identity(IFC)
    inputs = load_frame_inputs()
    print("Authenticated designated IFC, 37 original groups and same-source Body/PCA inputs", flush=True)
    cache_path = directory / "frame_raw_cache.json"
    reuse = None
    source_path = args.reuse_raw_cache.resolve() if args.reuse_raw_cache is not None else None
    source_bytes = source_path.read_bytes() if source_path is not None else None
    directory.mkdir(parents=True, exist_ok=False)
    if source_bytes is not None:
        # Preserve the accepted source receipt byte-for-byte; processed siblings belong only to the new run.
        cache_path.write_bytes(source_bytes)
        reuse = {"source_path": str(source_path), "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
                 "source_bytes": len(source_bytes), "copied_path": str(cache_path),
                 "copied_sha256": _hash(cache_path), "copied_bytes": cache_path.stat().st_size}
    try:
        first = run_group_grid_alignment_package_from_retained_facts(**inputs, cache_path=cache_path, output_processor=processor,
                                                require_raw_cache_hit=source_path is not None)
    except ValueError:
        if source_bytes is not None:
            cache_path.unlink()
            directory.rmdir()
        raise
    second = run_group_grid_alignment_package_from_retained_facts(**inputs, cache_path=cache_path, output_processor=processor,
                                             require_raw_cache_hit=source_path is not None)
    if (not second["cache_hit"] or not second["processed_cache_hit"]
            or first["raw_output"] != second["raw_output"]
            or first["processed_output"] != second["processed_output"]):
        raise AssertionError("unchanged inputs must reuse identical raw and processed outputs")
    raw = first["raw_output"]
    processed = first["processed_output"]
    if processed is None or processed.error_code is not None:
        raise AssertionError("configured Grid processing must return a successful publication")
    _write_json(directory / "package_raw.json", serialize_evidence_package_output(raw))
    _write_json(directory / "package_contract.json", first["contract"])
    _write_json(directory / "package_processed.json", serialize_evidence_processed_output(processed))
    visuals = visualize_frame(inputs, raw, directory)
    processed_visuals = visualize_processed_frame(inputs, raw, processed, directory)
    source_after = source_identity(IFC)
    if source_after != source_before or source_after["sha256"] != inputs["source_identity"]["original_ifc"]["sha256"]:
        raise AssertionError("IFC source changed during Frame analysis")
    if reuse is not None and (_hash(source_path) != reuse["source_sha256"]
                             or _hash(cache_path) != reuse["source_sha256"]):
        raise AssertionError("retained raw receipt or exact copied receipt changed during processing")
    readings = _channels(raw)
    reference = next(iter(readings.values()))["grid_reference"]["reference"]
    body_audit = _read_authenticated(BUNDLE, BUNDLE_HASH)
    summary = {"model_currentness": "historical",
        "groups": len(readings), "channels": len(raw.outputs), "sources": len(raw.source_envelopes),
        "kernel_algorithm_version": raw.outputs[0].provenance["algorithm_version"],
        "finite_axes": len(reference["axes"]), "cells": len(reference["cells"]),
        "source_relative_complete": reference["source_relative_complete"],
        "topology_method": reference["topology"]["method"],
        "topology_numeric_note": reference["topology"]["numeric_note"],
        "direction_numerics": {"method_counts": dict(Counter(
            values["direction_deviation"].get("method", "not_available") for values in readings.values())),
            "approximate_group_count": sum(values["direction_deviation"].get("approximate", False)
                                           for values in readings.values()),
            "triangle_evaluation_budget": first["contract"]["parameter_snapshot"]
                ["calculated_parameters"]["integration_max_triangles"]},
        "channel_status_counts": {channel: dict(Counter(values[channel]["status"] for values in readings.values()))
            for channel in next(iter(readings.values()))}, "first_cache_hit": first["cache_hit"],
        "repeat_cache_hit": second["cache_hit"],
        "first_processed_cache_hit": first["processed_cache_hit"],
        "repeat_processed_cache_hit": second["processed_cache_hit"], "source_before_after_equal": True,
        "raw_receipt_reuse": reuse,
        "package_lifecycle": {name: {key: result[key] for key in (
            "status", "cache_status", "cache_key", "cache_hit", "processed_cache_hit")}
                              for name, result in (("first", first), ("repeat", second))},
        "source": source_after, "inputs": {"body_bundle": {"path": str(BUNDLE), "sha256": BUNDLE_HASH,
            "source_identity": body_audit["source_identity"], "query_at_capture": body_audit["query"]},
            "pca_receipt": {"path": str(PCA_RECEIPT), "sha256": PCA_HASH},
            "registration": {"path": str(REGISTRATION), "sha256": REGISTRATION_HASH}},
        "elapsed_seconds": time.perf_counter() - started, "visuals": visuals,
        "processed_visuals": processed_visuals,
        "processed_output": {"channels": len(processed.outputs), "raw_output_identity": raw.output_identity,
            "raw_payload_fingerprint": processed.raw_payload_fingerprint,
            "processing_identity": processed.processing_identity, "processor_id": processed.processor_id,
            "processor_version": processed.processor_version, "parameters": dict(processed.parameters),
            "channel_status_counts": {channel: dict(Counter(record.status.value for record in processed.outputs
                if record.channel == channel)) for channel in sorted({record.channel for record in processed.outputs})},
            "pca_source_result_identities": [source.cache_identity["identity"] for source in inputs["axis_envelopes"]],
            "group_diagnostics": {group_id: {record.channel: {
                **{key: record.provenance.get(key) for key in ("scope", "coverage", "coverage_complete",
                    "group_area_m2", "covered_area_m2", "numerical_diagnostics")}, "explanation": record.explanation}
                for record in processed.outputs if record.target["id"] == group_id}
                for group_id in sorted(readings)},
            "scope_note": "covered means strict whole-domain proof was not established; no actual-outside inference",
            "approximation_note": "B refinement differences are not error bounds; D retains raw approximation diagnostics"},
        "user_visual_review": "pending",
        "scope": "designated finite straight source grid; full-height Body plus original Analysis PCA",
        "untested_actual_cases": ["curved source grid", "general multi-grid automatic selection",
                                  "materially varying directions in a nonorthogonal source grid"],
        "artifacts": {path.name: {"sha256": _hash(path), "bytes": path.stat().st_size}
                      for path in directory.iterdir() if path.is_file() and path.name != "manifest.json"}}
    _write_json(directory / "manifest.json", summary)
    print(json.dumps({"output": str(directory), "groups": summary["groups"], "channels": summary["channels"],
                      "cells": summary["cells"], "cache_reused": second["cache_hit"], "visuals": visuals}, indent=2), flush=True)


if __name__ == "__main__":
    main()
