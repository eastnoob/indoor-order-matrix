"""Inspect retained A/B relations, node readings and scene coverage on the original plan."""

from __future__ import annotations

import argparse
from hashlib import sha256
from html import escape
from math import ceil, pi
import os
from pathlib import Path
from urllib.parse import quote

from shapely.geometry import shape

from .group_local_trend_saved import CONTROL, SAVED_V2, artifact_identity, json_bytes, load_saved_local_trend

if __package__.count(".") == 3:
    from ....features.group_local_trend_wall_geometry import AnalyticCircleCarrier, AnalyticLineCarrier
else:
    from features.group_local_trend_wall_geometry import AnalyticCircleCarrier, AnalyticLineCarrier


ENDPOINTS = {"A": ("Perpendicular axes", "Parallel axes"),
             "B": ("Diagonal axes", "Parallel or perpendicular axes")}
VIEW_VERSION = "group-local-trend-preview/3"
STREAMS = ("combined", "group", "wall", "core")
CONTRIBUTIONS = ("weighted_numerator", "weighted_denominator", "core_numerator", "core_mass")
LOW, HIGH = (244, 230, 169), (20, 76, 129)


def _anchor(row):
    """Map an exact long-table row ID to an HTML-safe destination."""
    return "row-" + sha256(row["row_id"].encode("utf-8")).hexdigest()


def _reading(row, *, compact=False):
    """Preserve an exact scalar in cards and use a short label inside the plan."""
    value = row["observation"]
    if value is None:
        return "Unavailable"
    return f"{value:.3f}" if compact else json_bytes(value).decode().strip()


def _color(value):
    """Map the published fixed 0–1 value to a common sequential palette."""
    return "#" + "".join(f"{round(lo + value * (hi - lo)):02x}" for lo, hi in zip(LOW, HIGH))


def _point(point):
    """Use round-trippable coordinates and flip only the drawing's vertical axis."""
    return f"{point[0]:.17g},{-point[1]:.17g}"


def _polygon_path(geometry):
    """Draw every exterior and hole from the saved Polygon or MultiPolygon."""
    polygons = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    return " ".join("M " + " L ".join(map(_point, ring)) + " Z" for polygon in polygons for ring in polygon)


def _support_points(definition, interval):
    """Locate proved finite support, sampling arcs for display only."""
    cls = AnalyticLineCarrier if definition["kind"] == "line" else AnalyticCircleCarrier
    carrier = cls(**{key: value for key, value in definition.items() if key != "kind"})
    start, end = interval["start"], interval["end"]
    count = 1 if cls is AnalyticLineCarrier else ceil((end - start) / carrier.radius / (pi / 60))
    return tuple(carrier.point_at(station) for station in
                 (start, *(start + (end - start) * i / count for i in range(1, count)), end))


def _wall_spans(plan):
    """Pair each proved support trace with its original-wall audit record."""
    for wall in plan["walls"]:
        carriers = {item["source_ref"]: item for item in wall["carriers"]}
        for interval in wall["support_intervals"]:
            yield wall, _support_points(carriers[interval["carrier_ref"]], interval)


def _view_box(plan, spans):
    """Fit both modes to complete members, the domain and proved wall support."""
    areas = [shape(plan["domain"])]
    areas.extend(shape(member["footprint"]) for group in plan["groups"] for member in group["members"]
                 if member["footprint"] is not None)
    left = min(area.bounds[0] for area in areas)
    bottom = min(area.bounds[1] for area in areas)
    right = max(area.bounds[2] for area in areas)
    top = max(area.bounds[3] for area in areas)
    for _, points in spans:
        for x, y in points:
            left, bottom = min(left, x), min(bottom, y)
            right, top = max(right, x), max(top, y)
    padding = max(right - left, top - bottom) * .07
    return left - padding, -top - padding, right - left + 2 * padding, top - bottom + 2 * padding


def _group_paths(group, row, font, href_prefix, pattern):
    """Give every member the same published original-group reading."""
    admitted = row is not None
    fill = _color(row["observation"]) if admitted and row["observation"] is not None else (
        f"url(#{pattern})" if admitted else "#e9e9ec")
    state = row["status"] if admitted else group["status"]
    dash = ' stroke-dasharray="4 3"' if state in {"partial", "unresolved", "boundary_only", "not_available"} else ""
    group_id = escape(group["group_id"], quote=True)
    label = escape(group["code"] or group["group_id"])
    text = f"{label} · {_reading(row, compact=True)}" if admitted else f"{label} · {escape(state)}"
    if admitted and state != "computed" and row["observation"] is not None:
        text += f" · {escape(state)}"
    paths = []
    for member in group["members"]:
        if member["footprint"] is None:
            continue
        identity = escape(member["member_id"], quote=True)
        paths.append(f'<path data-member="{identity}" d="{_polygon_path(member["footprint"])}" '
                     f'fill="{fill}" fill-rule="evenodd" stroke="#34434d" stroke-width="1.15" '
                     f'vector-effect="non-scaling-stroke"{dash}><title>{text} · {identity}</title></path>')
    if group["footprint"] is not None:
        point = shape(group["footprint"]).representative_point()
        paths.append(f'<text x="{point.x:.15g}" y="{-point.y:.15g}" text-anchor="middle" '
                     f'font-size="{font:.8g}" fill="#182831" stroke="white" stroke-width=".26em" '
                     f'stroke-linejoin="round" paint-order="stroke" font-weight="650">{text}</text>')
    element = f'<g data-group="{group_id}" data-status="{escape(state)}">{"".join(paths)}</g>'
    return f'<a href="{href_prefix}#{_anchor(row)}">{element}</a>' if admitted else element


def _drawing(plan):
    """Establish one viewport for every reading, including full crossings and wall support."""
    spans = tuple(_wall_spans(plan))
    box = _view_box(plan, spans)
    # Paint audit geometry beneath the original admitted Body in every view.
    groups = sorted(plan["groups"], key=lambda item: item["status"] == "admitted")
    frame = (f'<rect x="{box[0]}" y="{box[1]}" width="{box[2]}" height="{box[3]}" fill="#fff"/>'
             f'<path d="{_polygon_path(plan["domain"])}" data-domain="{escape(plan["domain_id"])}" '
             'fill="#eff5f4" fill-rule="evenodd" stroke="#285852" stroke-width="1.8" '
             'vector-effect="non-scaling-stroke"/>')
    return box, max(box[2:]) / 89, groups, spans, frame


def _svg_open(plan, box, title, attributes):
    """Identify the original metre plane and preserve its aspect ratio for each view."""
    extent = " ".join(f"{item:.17g}" for item in box)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'class="plan" role="img" aria-label="{escape(title)}" viewBox="{extent}" '
            f'data-plane="{escape(plan["plane"]["identity"])}" data-units="{escape(plan["units"])}" {attributes} '
            f'preserveAspectRatio="xMidYMid meet" font-family="system-ui, sans-serif"><title>{escape(title)}</title>')


def _wall_path(wall, points, *, highlight=False):
    """Draw only the proved support intervals and retain their original wall identity."""
    coordinates = " ".join(map(_point, points))
    identity = escape(wall["wall_id"])
    label = escape(f'{wall["wall_id"]} · {wall["support_status"]}')
    dash = ' stroke-dasharray="6 3"' if wall["support_status"] != "computed" else ""
    stroke, width = ("#9a3000", 4.5) if highlight else ("#a64128", 2.7)
    return (f'<polyline data-wall="{identity}" points="{coordinates}" stroke="{stroke}" stroke-width="{width}" '
            f'vector-effect="non-scaling-stroke" stroke-linecap="round" fill="none"{dash}><title>{label}</title></polyline>')


def _plan_svg(saved, mode, *, href_prefix, stream="combined", drawing=None):
    """Draw one stream's saved node readings with a shared fixed scale and viewport."""
    box, font, groups, spans, frame = _drawing(saved.plan) if drawing is None else drawing
    channel = f"{stream}_{mode}"
    pattern = f"unavailable-{mode}" if stream == "combined" else f"unavailable-{channel}"
    rows = {row["target"]["id"]: row for row in saved.table["rows"]
            if row["target"]["kind"] == "furniture_group" and row["channel"] == channel}
    output = [_svg_open(saved.plan, box, f"{stream.title()} nodes in mode {mode}", f'data-view="{channel}"'),
              f'<defs><pattern id="{pattern}" width="{font:.8g}" height="{font:.8g}" '
              'patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
              '<rect width="100%" height="100%" fill="#e0e5e9"/>'
              f'<path d="M 0 0 V {font:.8g}" stroke="#7d8994" stroke-width="{font / 4:.8g}"/>'
              '</pattern></defs>', frame]
    output.extend(_group_paths(group, rows.get(group["group_id"]), font, href_prefix, pattern) for group in groups)
    output.extend(_wall_path(wall, points) for wall, points in spans)
    return "\n".join([*output, "</svg>"])


def _geometry_id(kind, identity):
    """Provide a stable SVG destination for an original group or wall ID."""
    return f'{kind}-{sha256(identity.encode("utf-8")).hexdigest()}'


def _relation_geometry(drawing):
    """Share one complete neutral plan and existing outlines across all relations."""
    _, font, groups, spans, frame = drawing
    base = [frame]
    outlines = []
    for group in groups:
        base.append(_group_paths(group, None, font, "", ""))
        identity = _geometry_id("group", group["group_id"])
        paths = [
            f'<path d="{_polygon_path(member["footprint"])}" fill="none" stroke="#176253" '
            'stroke-width="3" vector-effect="non-scaling-stroke"/>'
            for member in group["members"] if member["footprint"] is not None
        ]
        outlines.append(f'<g id="{identity}">{"".join(paths)}</g>')
    wall_outlines = {}
    for wall, points in spans:
        base.append(_wall_path(wall, points))
        wall_outlines.setdefault(wall["wall_id"], []).append(_wall_path(wall, points, highlight=True))
    outlines.extend(f'<g id="{_geometry_id("wall", identity)}">{"".join(paths)}</g>'
                    for identity, paths in wall_outlines.items())
    return '<defs><g id="relation-base">' + "".join(base) + "</g>" + "".join(outlines) + "</defs>"


def _relation_svg(plan, box, row, *, proved_wall):
    """Locate only the saved endpoints, leaving the neutral original plan intact."""
    anchor = _anchor(row)
    groups = row["pair_group_ids"] or [row["target"]["id"]]
    wall_id = row["wall_id"]
    title = _row_label(row)
    parts = [_svg_open(plan, box, title, f'data-relation-row="{anchor}"'),
             '<use href="#relation-base" xlink:href="#relation-base"/>', f'<a href="#{anchor}">']
    endpoints = [("group", identity) for identity in groups]
    # Missing wall support is reported beside the map. There is no guessed marker.
    if proved_wall:
        endpoints.append(("wall", wall_id))
    for kind, identity in endpoints:
        reference = _geometry_id(kind, identity)
        parts.append(f'<use data-original-{kind}="{escape(identity)}" href="#{reference}" xlink:href="#{reference}"/>')
    return "".join([*parts, "</a></svg>"])


def _audit_html(saved):
    """Expose unresolved members, exclusions and original-wall failures with their IDs."""
    groups = []
    for group in saved.audit["groups"]:
        admission = group["admission"]
        missing = [f'{item["member_id"]} ({item["body_evidence"].get("reason")})'
                   for item in group["members"] if item["body_evidence"]["status"] != "computed"]
        values = [group["group_id"], admission["status"], admission["reason"], ", ".join(missing)]
        groups.append("<tr>" + "".join(f"<td>{escape(str(value or ''))}</td>" for value in values) + "</tr>")
    walls = []
    for wall in saved.audit["walls"]:
        coverage = wall["coverage"]
        values = (wall["wall_id"], coverage["scope_status"], coverage.get("support_status"),
                  str(wall["supported_length_m"]), ", ".join(wall["source_refs"]),
                  ", ".join(str(item.get("reason", item)) for item in wall["failures"]))
        identity = _geometry_id("wall-audit", wall["wall_id"])
        walls.append(f'<tr id="{identity}">' +
                     "".join(f"<td>{escape(str(value or ''))}</td>" for value in values) + "</tr>")
    return ('<h2>Original group admissions</h2><table><thead><tr><th>Group</th><th>Admission</th>'
            '<th>Reason</th><th>Missing or excluded member geometry</th></tr></thead><tbody>'
            + "".join(groups) + '</tbody></table><h2>Original walls</h2><table><thead><tr>'
            '<th>Wall</th><th>Scope</th><th>Support</th><th>Proved length (m)</th><th>Sources</th>'
            '<th>Failures</th></tr></thead><tbody>' + "".join(walls) + '</tbody></table>')


def _row_label(row):
    """Name the original endpoints or target without altering its raw address."""
    if row["pair_group_ids"]:
        return " ↔ ".join(row["pair_group_ids"])
    if row["wall_id"] is not None:
        return f'{row["target"]["id"]} ↔ {row["wall_id"]}'
    return row["target"]["id"]


def _receipt_link(row):
    """Provide a direct same-document link for an exact published address."""
    return f'<a href="#{_anchor(row)}">Saved row and receipts</a>'


def _reading_card(row):
    """Display the exact scalar, status and any published explanation."""
    value = row["observation"]
    swatch = "" if value is None else f'<i class="swatch" style="background:{_color(value)}" aria-hidden="true"></i>'
    reason = f'<p>{escape(row["explanation"])}</p>' if row["explanation"] else ""
    return f'<p>{swatch}<strong>{_reading(row)}</strong> · {escape(row["status"])}</p>{reason}'


def _compact_details(row):
    """Expose numerical bounds and direct lineage counts with no full source payloads."""
    provenance = row["provenance"]
    receipt = provenance.get("numerical_receipt") or {}
    bounds = receipt.get("bounds")
    note = f'<p>{escape(row["explanation"])}</p>' if row["explanation"] else ""
    if row["mode"] is not None and row["wall_id"] is None:
        note += f'<p>Reading <code>{_reading(row)}</code></p>'
    if bounds is not None:
        note += f'<p>Numerical bounds <code>{escape(json_bytes(bounds).decode().strip())}</code></p>'
    if row["channel"] == "scale_diagnostics":
        scales = row["observation"]
        for key, label in (("distance_scale", "Distance scale"), ("height_scale", "Height scale"),
                           ("length_scale", "Length scale")):
            value = scales[key]
            if type(value) in (float, int):
                note += f'<p>{label}: <code>{json_bytes(value).decode().strip()}</code></p>'
    return note + f'<p>Direct evidence links: {len(row["derived_from"])}</p>'


def _details_html(saved, *, include_debug_payloads):
    """Index every row with diagnostic links and explicit opt-in full row JSON."""
    details = []
    for row in saved.table["rows"]:
        anchor = _anchor(row)
        diagnostics = _anchor({"row_id": row["diagnostics_row_id"]})
        recipe = _anchor({"row_id": row["recipe_row_id"]})
        label = escape(f'{_row_label(row)} · {row["channel"]} · {row["status"]}')
        contents = (f'<pre id="{anchor}-payload">{escape(json_bytes(row).decode())}</pre>'
                    if include_debug_payloads else _compact_details(row))
        details.append(f'<article class="receipt" id="{anchor}"><a href="#{anchor}">{label}</a>'
                       f'<div class="payload"><p>Address <code>{escape(row["row_id"])}</code></p>'
                       f'<p><a href="#{diagnostics}">Diagnostics</a> · <a href="#{recipe}">Scale and recipe</a>'
                       ' · <a href="#saved-sources">Source and input receipts</a></p>'
                       f'{contents}</div></article>')
    return "".join(details)


def _scene_card(row):
    """Show one scene stream with its saved group coverage alongside its plan."""
    receipt = row["provenance"]["numerical_receipt"]
    groups = f'{receipt["observed_groups"]} of {receipt["expected_groups"]} original groups observed'
    coverage = [groups]
    for key, label in (("partial_group_ids", "Partial groups"), ("omitted_group_ids", "Omitted groups")):
        if receipt.get(key):
            coverage.append(f'{label} · {", ".join(receipt[key])}')
    return (f'<div data-scene-row="{_anchor(row)}"><h3>Scene · {escape(_row_label(row))}</h3>'
            f'{_reading_card(row)}<ul>' + "".join(f'<li>{escape(entry)}</li>' for entry in coverage)
            + f'</ul><p>{_receipt_link(row)}</p></div>')


def _wall_card(row, wall, proved):
    """Show each published contribution with its individual status and reasons."""
    fields = row["observation"]
    support = wall["support_status"]
    body = [f'<p>Contribution · {escape(row["status"])}<br>'
            f'Wall scope · {escape(wall["scope_status"])}'
            + (f'<br>Wall support · {escape(support)}' if support else "") + "</p>"]
    if not proved:
        body.append('<p>No proved support on this plan.</p>')
    if row["explanation"]:
        body.append(f'<p>{escape(row["explanation"])}</p>')
    if all(name in fields for name in CONTRIBUTIONS):
        body.append("<dl>")
        for name in CONTRIBUTIONS:
            record = fields[name]
            value = "Unavailable" if record["value"] is None else json_bytes(record["value"]).decode().strip()
            reasons = escape("; ".join(record["reasons"]))
            body.append(f'<dt><code>{name}</code></dt><dd>{value} · {escape(record["status"])}'
                        + (f'<br>{reasons}' if reasons else "") + "</dd>")
        body.append("</dl>")
    audit = _geometry_id("wall-audit", row["wall_id"])
    body.append(f'<p><a href="#{audit}">Original wall audit</a></p>')
    return "".join(body)


def _relations_html(saved, drawing, mode_rows):
    """Keep all relations selectable, with highlights and original IDs beside their readings."""
    walls = {wall["wall_id"]: wall for wall in saved.plan["walls"]}
    proved = {wall["wall_id"] for wall, _ in drawing[3]}
    pairs, contributions = [], []
    for row in mode_rows:
        wall_id = row["wall_id"]
        proved_wall = wall_id in proved
        if wall_id is not None:
            card = _wall_card(row, walls[wall_id], proved_wall)
            sections = contributions
        elif row["pair_group_ids"]:
            card = _reading_card(row)
            sections = pairs
        else:
            continue
        plan = _relation_svg(saved.plan, drawing[0], row, proved_wall=proved_wall)
        sections.append(f'<details class="relation"><summary>{escape(_row_label(row))} · {escape(row["status"])}'
                        f'</summary><div class="plan-card">{plan}'
                        f'<div>{card}<p>{_receipt_link(row)}</p></div></div></details>')
    return ('<h3>Original group pairs</h3>' + ("".join(pairs) or '<p>No published original group pairs.</p>')
            + '<h3>Original group–wall contributions</h3>'
            + ("".join(contributions) or '<p>No published original group–wall contributions.</p>'))


def _mode_html(saved, drawing, mode):
    """Show all four node and corresponding scene streams in one mode."""
    sections = []
    mode_rows = [row for row in saved.table["rows"] if row["mode"] == mode]
    scene_rows = {row["channel"]: row for row in mode_rows if row["target"]["kind"] == "layout_scene"}
    for stream in STREAMS:
        scene = scene_rows[f"scene_{stream}_{mode}"]
        opened = " open" if stream == "combined" else ""
        sections.append(f'<details{opened}><summary>{stream.title()} nodes and scene</summary>'
                        f'<div class="plan-card">{_plan_svg(saved, mode, href_prefix="", stream=stream, drawing=drawing)}'
                        f'{_scene_card(scene)}</div></details>')
    return (f'<section class="mode mode-{mode}"><h2>Mode {mode}</h2>{_legend(mode)}'
            f'{"".join(sections)}<p><a href="mode_{mode}.svg">Standalone combined plan for mode {mode}</a></p>'
            f'{_relations_html(saved, drawing, mode_rows)}</section>')


def _legend(mode):
    """Label the two mode-specific endpoints and distinguish missing values."""
    lo, hi = ENDPOINTS[mode]
    return (f'<div class="legend"><span>0 · {lo}</span><i aria-hidden="true"></i>'
            f'<span>1 · {hi}</span></div><p class="key">Hatched fills mark unavailable readings. '
            'Dashed borders mark partial or uncertain observations. Gray footprints show excluded groups. '
            'Red lines show proved original-wall carrier support. Relation outlines identify the selected '
            'originals. Geometry uses equal scale in metres. The color scale applies to scalar readings.</p>')


def _html(saved, directory, drawing, *, include_debug_payloads):
    """Build the offline plan and receipt browser with relative links to saved artifacts."""
    source = saved.manifest["source"]
    origin = "Controlled fixture" if saved.manifest["origin"] == CONTROL else "Retained pinned IFC publication"
    relative = quote(Path(os.path.relpath(saved.directory.resolve(), directory.resolve())).as_posix())
    files = (("manifest.json", "Manifest and bound source receipts"),) if saved.manifest["schema"] == SAVED_V2 else (
        ("long_results.json", "Long result table"), ("audit.json", "Complete audit"),
         ("raw_receipt.json", "Raw and source receipts"), ("input_receipt.json", "Input receipt"),
         ("contract.json", "Dependency contract"), ("manifest.json", "Manifest"))
    links = " · ".join(f'<a href="{relative}/{name}">{label}</a>' for name, label in files)
    header = (f'<p>{origin} · Generation status {escape(saved.status["package_status"]["freshness"])} '
              f'· Plane {escape(saved.plan["plane"]["identity"])}</p>'
              f'<p>Manifest SHA-256 <code>{saved.manifest_sha256}</code><br>'
              f'Source SHA-256 <code>{escape(str(source.get("sha256") or "unavailable"))}</code></p>'
              f'<p id="saved-sources">{links}</p>')
    sections = "".join(_mode_html(saved, drawing, mode) for mode in ("A", "B"))
    css = """
body{max-width:1150px;margin:2rem auto;padding:0 1rem;background:#f6f8fa;color:#22313c;font:16px system-ui,sans-serif}
h1,h2,p{margin:.6em 0} h1{font-size:2rem} a{color:#175488} code{overflow-wrap:anywhere}
.mode,details,table{background:white;border:1px solid #d5dfe4;border-radius:.4rem}
.mode{padding:1rem;margin:.8rem 0;display:none}.plan{width:100%;max-height:580px}
.legend{display:flex;align-items:center;gap:.7rem;flex-wrap:wrap}.legend i{width:9rem;height:.7rem;background:linear-gradient(90deg,#f4e6a9,#144c81)}
.key{color:#455765;font-size:.91rem} label{margin-right:1rem}
#mode-A:checked ~ .mode-A,#mode-B:checked ~ .mode-B{display:block}
.plan-card{display:grid;grid-template-columns:minmax(0,3fr) minmax(0,2fr);gap:1rem;align-items:start;margin-top:.7rem}
.swatch{display:inline-block;width:1em;height:1em;border:1px solid #34434d;margin-right:.4em;vertical-align:middle}
@media(max-width:700px){.plan-card{grid-template-columns:minmax(0,1fr)}}
table{border-collapse:collapse;width:100%;font-size:.9rem;margin-bottom:1rem} td,th{text-align:left;padding:.4rem;vertical-align:top;border-bottom:1px solid #d5dfe4;overflow-wrap:anywhere}
details,.receipt{padding:.6rem;margin:.4rem 0}summary{cursor:pointer}
.receipt:target,tr:target{outline:3px solid #175488}.receipt:not(:target) .payload{display:none}
pre{white-space:pre-wrap;overflow-wrap:anywhere}
"""
    # Reuse the same neutral geometry for each linkable pair to keep the page
    # proportional to the number of readings, even with a large original roster.
    geometry = ('<svg xmlns="http://www.w3.org/2000/svg" width="0" height="0" aria-hidden="true" '
                'data-geometry="original">' + _relation_geometry(drawing) + '</svg>')
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>Local trend adaptation</title><style>' + css + '</style></head><body>'
            '<h1>Local trend adaptation</h1>' + header + geometry
            + '<input type="radio" name="mode" id="mode-A" checked><label for="mode-A">Show mode A</label>'
            '<input type="radio" name="mode" id="mode-B"><label for="mode-B">Show mode B</label>'
            + sections + _audit_html(saved) + '<h2>Saved addresses and receipts</h2>'
            + _details_html(saved, include_debug_payloads=include_debug_payloads)
            + '</body></html>\n')


def render_preview(saved_directory, output_directory, *, manifest_sha256, include_debug_payloads=False):
    """Open the pinned saved publication before producing any preview files."""
    saved = load_saved_local_trend(saved_directory, manifest_sha256=manifest_sha256)
    directory = Path(output_directory)
    drawing = _drawing(saved.plan)
    if type(include_debug_payloads) is not bool:
        raise ValueError("include_debug_payloads must be a boolean")
    artifacts = {"index.html": _html(saved, directory, drawing,
        include_debug_payloads=include_debug_payloads).encode("utf-8")}
    for mode in ("A", "B"):
        artifacts[f"mode_{mode}.svg"] = _plan_svg(saved, mode, href_prefix="index.html", drawing=drawing).encode("utf-8")
    # Record the renderer actually used separately from the saved publisher's
    # enrolled view identity, so an accepted older output keeps its provenance.
    renderer = {"version": VIEW_VERSION, "implementation": artifact_identity(Path(__file__).read_bytes())}
    manifest = {"schema": VIEW_VERSION, "origin": saved.manifest["origin"],
                "saved_manifest_sha256": manifest_sha256, "saved_output_identity": saved.manifest["output_identity"],
                "saved_view": saved.manifest["view"], "renderer": renderer,
                "options": {"include_debug_payloads": include_debug_payloads}, "artifacts": {
                    name: artifact_identity(payload) for name, payload in artifacts.items()}}
    directory.mkdir(parents=True, exist_ok=False)
    for name, payload in artifacts.items():
        (directory / name).write_bytes(payload)
    (directory / "manifest.json").write_bytes(json_bytes(manifest))
    return manifest


def main(argv=None):
    """Open one authenticated retained publication and write its preview."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saved", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--include-debug-payloads", action="store_true")
    args = parser.parse_args(argv)
    print(json_bytes(render_preview(args.saved, args.output, manifest_sha256=args.manifest_sha256,
        include_debug_payloads=args.include_debug_payloads)).decode(), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
