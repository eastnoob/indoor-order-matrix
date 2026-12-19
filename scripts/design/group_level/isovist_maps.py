"""Render the two retained coverage intervals and selected measured sight lines."""

import json
from math import dist
from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import LinearSegmentedColormap, to_rgba
from matplotlib.figure import Figure
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator
import numpy as np
from shapely import orient_polygons
from shapely.geometry import shape
from shapely.plotting import patch_from_polygon


INK, MUTED, PAPER = "#163041", "#506978", "#f9faf8"
MASS, PENDING, OUTSIDE, BLANK = "#b6c4cb", "#e8a156", "#d5dde1", "#dfd7e8"
RAY_COLORS = {"visible": "#007764", "occluded": "#bb3c24", "unknown": "#955600"}
COVERAGE = LinearSegmentedColormap.from_list(
    "coverage", ["#252958", "#2f5486", "#257d97", "#27a598", "#8bcc81", "#f5e779"])


def _local(plane, world):
    """Project a retained world-metre endpoint onto the declared plane."""
    return (np.asarray(plane.basis[:2]) @ (np.asarray(world) - plane.origin)).tolist()


def _examples(relations, plane):
    """Pick long, non-self examples for each saved status, plus one group witness."""
    pieces, records = relations["pieces"], relations["records"]
    chosen = {}
    for i, piece in enumerate(pieces):
        start = piece["eye_xyz"]
        if start is None:
            continue
        # The saved triangle uses the lower station index as the ray origin.
        for offset, code in enumerate(relations["pair_rows"][i]):
            j = i + offset
            end = pieces[j]["eye_xyz"]
            if not offset or end is None:
                continue
            length = dist(start, end)
            key = records[code]["status"]
            if length > chosen.get(key, (0,))[0]:
                chosen[key] = length, i, j, None, code, end
        for column, code in enumerate(relations["group_rows"][i]):
            # A sampled miss or aggregate cover has no measured target endpoint.
            end = records[code].get("witness_point_world_m")
            if end is not None and dist(start, end) > chosen.get("group", (0,))[0]:
                chosen["group"] = dist(start, end), i, column, relations["group_ids"][column], code, end
    examples = []
    for key in (*RAY_COLORS, "group"):
        if key not in chosen:
            continue
        length, i, j, group, code, end = chosen[key]
        record, start = records[code], pieces[i]["eye_xyz"]
        examples.append(dict(label=f"L{len(examples) + 1}", observer_index=i, target_index=j,
            group_id=group, record_index=code, status=record["status"], reason=record.get("reason"),
            from_id=pieces[i]["piece_id"], to_id=group if group is not None else pieces[j]["piece_id"],
            start_world_m=start, end_world_m=end, start_xy_m=_local(plane, start), end_xy_m=_local(plane, end),
            length_m=length, blocker=dict(record.get("blocker", {})), t=record.get("t"),
            witness=dict(record.get("witness", {})), affecting_sources=list(record.get("affecting_sources", ()))))
    return examples


def _sheet(number, title, inputs, scene):
    """Keep identical page geometry, units, eligibility facts and calculation policy."""
    page = Figure(figsize=(15, 9.6), facecolor=PAPER)
    FigureCanvasAgg(page)
    page.text(.055, .946, f"0{number}    /    DIRECT SIGHT", color="#097267", weight="bold", size=11)
    page.text(.055, .892, title, color=INK, weight="bold", size=26)
    area_label = ("Representative center-sample weight"
                  if inputs.observation_sampling_mode == "cell_center"
                  else "Confirmed free area")
    details = (f"Grid  {inputs.sampling.spacing:g} m      Eye height  {inputs.eye_height_m:g} m      "
               f"{area_label}  {inputs.known_area_m2:,.2f} m²      "
               f"Unknown eligibility  {inputs.unknown_area_m2:,.2f} m²")
    if inputs.conditions:
        details += "      Conditional free-space evidence"
    page.text(.056, .851, details, color=MUTED, size=11)
    # Zero support and unknown eligibility are different reasons to suppress normalization.
    if inputs.unknown_area_m2:
        note = "Unresolved eligibility prevents normalization."
    elif not inputs.pieces:
        note = "No free observer area. Coverage unavailable."
    elif inputs.floor_offset_m is None:
        note = "Floor datum unavailable. Eye locations unresolved."
    else:
        note = "Coordinates in metres on the analysis plane."
    page.text(.055, .035, note, color=MUTED, size=10)
    page.text(.946, .035, f"{len(scene.excluded)} external walls excluded    /    "
              f"{len(scene.missing)} missing sources    /    isovist-map-locators.json",
              ha="right", color=MUTED, size=9)
    return page


def _plan(page, rect, domain, bounds, inputs, values=None, bound=None):
    """Clip the exact categorical grid to the confirmed polygon, including all holes."""
    ax = page.add_axes(rect, aspect="equal", facecolor=PAPER)
    grid = inputs.sampling
    x, y = grid.origin
    image = np.zeros((grid.n_rows, grid.n_cols, 4))
    for cell in inputs.cells:
        if cell.value is None:
            color = OUTSIDE if cell.raw_status == "outside" else PENDING
        elif not cell.value:
            color = MASS if values is not None else "#dbe3e6"
        elif values is None:
            color = "white"
        else:
            reading = values[cell.target_id][bound]
            color = BLANK if reading is None else COVERAGE(float(reading))
        image[cell.row, cell.column] = to_rgba(color)
    edge = patch_from_polygon(domain, edgecolor=INK, facecolor="none", linewidth=1.1, zorder=3)
    ax.add_patch(edge)
    extent = (x, x + grid.spacing * grid.n_cols, y, y + grid.spacing * grid.n_rows)
    ax.imshow(image, origin="lower", extent=extent, interpolation="nearest", clip_path=edge)
    xmin, ymin, xmax, ymax = bounds
    pad = .045 * max(xmax - xmin, ymax - ymin)
    ax.set(xlim=(xmin - pad, xmax + pad), ylim=(ymin - pad, ymax + pad))
    for axis in (ax.xaxis, ax.yaxis):
        axis.set_major_locator(MaxNLocator(nbins=6))
    ax.tick_params(colors=MUTED, length=2, labelsize=9)
    ax.set_xlabel("x (m)", color=MUTED)
    ax.set_ylabel("y (m)", color=MUTED)
    ax.spines[:].set_color("#d2dcde")
    return ax


def _footprints(ax, groups, footprints, bound=None, labels=False):
    """Show full, admitted Body footprints as locators for the group readings."""
    placed = []
    if labels:
        ax.apply_aspect()
        points_per_pixel = 72 / ax.figure.dpi
    for item in groups:
        polygon = footprints[item["id"]]
        color = "none"
        if bound:
            color = BLANK if item[bound] is None else COVERAGE(float(item[bound]))
        ax.add_patch(patch_from_polygon(polygon, facecolor=color, edgecolor=INK,
                                        linewidth=.65, zorder=4))
        if labels:
            # Adjacent group centres may be closer than a label width. Stagger
            # their text in page units and keep the measured locator unchanged.
            x, y = ax.transData.transform(item["xy_m"]) * points_per_pixel
            for dy in (0, 10, -10, 20, -20):
                if all(abs(x-a) >= 17 or abs(y+dy-b) >= 10 for a, b in placed):
                    break
            placed.append((x, y+dy))
            ax.annotate(item["label"], item["xy_m"], xytext=(0, dy), textcoords="offset points",
                        size=6.5, weight="bold", ha="center", va="center", color=INK, zorder=5,
                        arrowprops=dict(arrowstyle="-", color=INK, lw=.65) if dy else None,
                        bbox=dict(facecolor="white", alpha=.88, edgecolor="none", pad=.6))


def _interval_sheet(kind, inputs, scene, domain, bounds, groups, footprints, field):
    """Draw the interval endpoints with a fixed shared scale and separate unavailable key."""
    cells = kind == "cells"
    page = _sheet(1 if cells else 2, "Free-space cells" if cells else "Original furniture groups",
                  inputs, scene)
    for x, name, label in ((.064, "lower", "Lower bound  /  confirmed visible"),
                           (.552, "upper", "Upper bound  /  visible + unresolved")):
        page.text(x, .789, label, size=14, color=INK, weight="bold")
        ax = _plan(page, [x, .21, .394, .545], domain, bounds, inputs, field[kind] if cells else None, name)
        _footprints(ax, groups, footprints, None if cells else name, labels=not cells)
    bar = page.add_axes([.064, .108, .394, .018])
    bar.imshow(np.linspace(0, 1, 256)[None], extent=(0, 1, 0, 1), aspect="auto", cmap=COVERAGE)
    bar.set(yticks=[], xticks=np.linspace(0, 1, 6))
    bar.spines[:].set_visible(False)
    bar.tick_params(colors=MUTED, labelsize=9, length=0)
    page.text(.064, .138, "Share of free observer area", color=INK, size=10)
    keys = [(MASS if cells else "#dbe3e6", "Occupied"), (PENDING, "Unknown eligibility"),
            (BLANK, "Unavailable")]
    page.legend(handles=[Patch(color=color, label=text) for color, text in keys], loc="center left",
                bbox_to_anchor=(.545, .119), ncol=3, frameon=False, labelcolor=INK, fontsize=10)
    return page


def _sight_sheet(inputs, scene, domain, bounds, groups, footprints, rays):
    """Plot measured lines with saved intersections and keys into the sidecar."""
    page = _sheet(3, "Selected sight lines", inputs, scene)
    ax = _plan(page, [.065, .157, .59, .625], domain, bounds, inputs)
    _footprints(ax, groups, footprints)
    labels = {item["id"]: item["label"] for item in groups}
    page.text(.708, .755, "Stored 3D segments", size=15, weight="bold", color=INK)
    page.text(.708, .717, "Circle   origin      Square   target      ×   blocker", size=10, color=MUTED)
    for n, ray in enumerate(rays):
        start, end = np.array(ray["start_xy_m"]), np.array(ray["end_xy_m"])
        color = "#3455a5" if ray["group_id"] is not None else RAY_COLORS[ray["status"]]
        ax.plot(*zip(start, end), color=color, lw=2,
                linestyle="--" if ray["status"] == "unknown" else "-", zorder=6)
        for point, marker in ((start, "o"), (end, "s")):
            ax.plot(*point, marker=marker, color=color, markeredgecolor=PAPER, ms=7, zorder=7)
        if ray["t"] is not None:
            ax.plot(*(start + ray["t"] * (end - start)), marker="x", color=INK, mew=2, ms=10, zorder=8)
        # Keep labels distinct when the longest rays share an observer.
        fraction = (.19, .48, .34, .29)[n]
        ax.annotate(ray["label"], start + fraction * (end - start), xytext=(3, 4),
                    textcoords="offset points", weight="bold", color=color, zorder=9,
                    bbox=dict(facecolor="white", edgecolor="none", alpha=.9, pad=1))
        y = .636 - .135 * n
        target = labels.get(ray["group_id"], f"Eye {ray['target_index']}")
        page.text(.708, y, f"{ray['label']}   {ray['status'].capitalize()}     {ray['length_m']:.2f} m",
                  color=color, weight="bold", size=13)
        page.text(.708, y - .035, f"Eye {ray['observer_index']}  →  {target}    /    record {ray['record_index']}",
                  color=INK, size=10)
        detail = (ray["blocker"] or ray["witness"]).get("source_id") or ray["reason"]
        if detail:
            page.text(.708, y - .063, detail[:44], color=MUTED, size=9)
    if not rays:
        page.text(.708, .638, "No measured segment available.", color=MUTED, size=11)
    page.text(.708, .105, "Distances are measured in 3D.\nThe plan shows their projections.",
              color=MUTED, size=10, linespacing=1.5)
    return page


def render_isovist_maps(output_dir, scope, inputs, scene, raw_output):
    """Write same-frame PNGs and exact cell, group and segment locators."""
    source, = raw_output.source_envelopes
    raw = source.value["channels"][0].observation
    if (scope.content_fingerprint != inputs.scope_fingerprint
            or raw["input"]["scope_fingerprint"] != scope.content_fingerprint
            or raw["scene"]["world_frame_identity"] != scene.world_frame_identity
            or raw["upstream_dependency"].get("package_freshness") in {"stale", "unavailable"}):
        raise ValueError("current scope, scene and free-space evidence are required for isovist maps")
    domain = orient_polygons(shape(scope.scope_polygon))
    footprints = {item.group_id: orient_polygons(shape(item.footprint))
                  for item in scope.group_admissions if item.status == "admitted"}
    field = raw["field"]
    if set(footprints) != set(field["groups"]) or set(footprints) != set(scene.groups):
        raise ValueError("group map requires the admitted original footprints")
    # Crossing groups retain their complete shape. Use one extent on all pages.
    limits = np.asarray([domain.bounds, *(item.bounds for item in footprints.values())])
    bounds = [*limits[:, :2].min(axis=0), *limits[:, 2:].max(axis=0)]
    groups = [dict(label=f"G{i:02d}", id=key, members=scene.groups[key],
                   xy_m=list(footprints[key].representative_point().coords[0]),
                   lower=field["groups"][key]["lower"], upper=field["groups"][key]["upper"])
              for i, key in enumerate(inputs.group_ids, 1)]
    cells = [dict(id=c.target_id, row=c.row, column=c.column, eligible=c.value,
                  raw_status=c.raw_status,
                  lower=field["cells"].get(c.target_id, {}).get("lower"),
                  upper=field["cells"].get(c.target_id, {}).get("upper")) for c in inputs.cells]
    rays = _examples(raw["relations"], inputs.plane)
    folder = Path(output_dir)
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for kind in ("cells", "groups", "sight-lines"):
        args = inputs, scene, domain, bounds, groups, footprints
        page = (_sight_sheet(*args, rays) if kind == "sight-lines"
                else _interval_sheet(kind, *args, field))
        paths.append(folder / f"isovist-{kind}.png")
        page.savefig(paths[-1], dpi=165)
        page.clear()
    paths.append(folder / "isovist-map-locators.json")
    index = dict(scope_fingerprint=inputs.scope_fingerprint, package_output=raw_output.output_identity,
                 plane=inputs.plane.to_dict(), bounds_m=bounds, grid=inputs.sampling.to_dict(),
                 cells=cells, groups=groups, rays=rays)
    paths[-1].write_text(json.dumps(index, ensure_ascii=False, allow_nan=False, indent=2), encoding="utf-8")
    return tuple(paths)
