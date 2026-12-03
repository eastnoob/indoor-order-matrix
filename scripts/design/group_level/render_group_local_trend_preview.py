"""Render retained A/B node readings over the authenticated original Body plan."""

from __future__ import annotations

import argparse
from hashlib import sha256
from html import escape
from math import ceil, pi
import os
from pathlib import Path
from urllib.parse import quote

from shapely.geometry import shape

from .group_local_trend_saved import VIEW_VERSION, CONTROL, artifact_identity, json_bytes, load_saved_local_trend

if __package__.count(".") == 3:
    from ....features.group_local_trend_wall_geometry import AnalyticCircleCarrier, AnalyticLineCarrier
else:
    from features.group_local_trend_wall_geometry import AnalyticCircleCarrier, AnalyticLineCarrier


ENDPOINTS = {"A": ("Perpendicular axes", "Parallel axes"),
             "B": ("Diagonal axes", "Parallel or perpendicular axes")}
LOW, HIGH = (244, 230, 169), (20, 76, 129)


def _anchor(row):
    """Map an exact long-table row ID to an HTML-safe destination."""
    return "row-" + sha256(row["row_id"].encode("utf-8")).hexdigest()


def _reading(row):
    """Display the saved scalar and status, retaining an accessible exact value."""
    value = row["observation"]
    return "Unavailable" if value is None else f"{value:.3f}"


def _color(value):
    """Map the published fixed 0–1 value to a common sequential palette."""
    return "#" + "".join(f"{round(lo + value * (hi - lo)):02x}" for lo, hi in zip(LOW, HIGH))


def _point(point):
    """Maintain equal scale and flip only the drawing's vertical axis."""
    return f"{point[0]:.15g},{-point[1]:.15g}"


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


def _group_paths(group, row, font, href_prefix, mode):
    """Give every member the same published original-group reading."""
    admitted = row is not None
    fill = _color(row["observation"]) if admitted and row["observation"] is not None else (
        f"url(#unavailable-{mode})" if admitted else "#e9e9ec")
    state = row["status"] if admitted else group["status"]
    dash = ' stroke-dasharray="4 3"' if state in {"partial", "unresolved", "boundary_only", "not_available"} else ""
    group_id = escape(group["group_id"], quote=True)
    label = escape(group["code"] or group["group_id"])
    text = f"{label} · {_reading(row)}" if admitted else f"{label} · {escape(state)}"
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


def _plan_svg(saved, mode, *, href_prefix):
    """Draw one mode's published combined node rows over bound geometry."""
    spans = tuple(_wall_spans(saved.plan))
    box = _view_box(saved.plan, spans)
    font = max(box[2:]) / 89
    rows = {row["target"]["id"]: row for row in saved.table["rows"]
            if row["target"]["kind"] == "furniture_group" and row["channel"] == f"combined_{mode}"}
    output = [f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Local trend mode {mode}" '
              f'viewBox="{" ".join(f"{item:.15g}" for item in box)}" preserveAspectRatio="xMidYMid meet" '
              f'font-family="system-ui, sans-serif">',
              f'<title>Combined reading in mode {mode}</title>',
              f'<defs><pattern id="unavailable-{mode}" width="{font:.8g}" height="{font:.8g}" '
              'patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
              '<rect width="100%" height="100%" fill="#e0e5e9"/>'
              f'<path d="M 0 0 V {font:.8g}" stroke="#7d8994" stroke-width="{font / 4:.8g}"/>'
              '</pattern></defs>',
              f'<rect x="{box[0]}" y="{box[1]}" width="{box[2]}" height="{box[3]}" fill="#fff"/>',
              f'<path d="{_polygon_path(saved.plan["domain"])}" fill="#eff5f4" fill-rule="evenodd" '
              'stroke="#285852" stroke-width="1.8" vector-effect="non-scaling-stroke"/>']
    # Draw the audit geometry beneath admitted originals. Either layer uses the
    # complete saved geometry, so a crossing member remains visibly uncut.
    for group in sorted(saved.plan["groups"], key=lambda item: item["status"] == "admitted"):
        output.append(_group_paths(group, rows.get(group["group_id"]), font, href_prefix, mode))
    for wall, points in spans:
        coordinates = " ".join(map(_point, points))
        label = escape(f'{wall["wall_id"]} · {wall["support_status"]}')
        dash = ' stroke-dasharray="6 3"' if wall["support_status"] != "computed" else ""
        output.append(f'<polyline points="{coordinates}" stroke="#a64128" stroke-width="2.7" '
                      f'vector-effect="non-scaling-stroke" stroke-linecap="round" fill="none"{dash}>'
                      f'<title>{label}</title></polyline>')
    return "\n".join([*output, "</svg>"])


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
        walls.append("<tr>" + "".join(f"<td>{escape(str(value or ''))}</td>" for value in values) + "</tr>")
    return ('<h2>Original group admissions</h2><table><thead><tr><th>Group</th><th>Admission</th>'
            '<th>Reason</th><th>Missing or excluded member geometry</th></tr></thead><tbody>'
            + "".join(groups) + '</tbody></table><h2>Original walls</h2><table><thead><tr>'
            '<th>Wall</th><th>Scope</th><th>Support</th><th>Proved length (m)</th><th>Sources</th>'
            '<th>Failures</th></tr></thead><tbody>' + "".join(walls) + '</tbody></table>')


def _details_html(saved):
    """Link both node modes to original row addresses and complete numerical receipts."""
    details = []
    for row in saved.table["rows"]:
        if row["target"]["kind"] != "furniture_group" or row["channel"] not in {"combined_A", "combined_B"}:
            continue
        identity = escape(row["target"]["id"])
        receipt = row["provenance"]["numerical_receipt"]
        ids = escape(", ".join(row["source_ids"]))
        details.append(f'<details id="{_anchor(row)}"><summary>{identity} · {row["channel"]} · '
                       f'{escape(_reading(row))} · {escape(row["status"])}</summary>'
                       f'<p>{escape(row["explanation"])}</p><p>Exact value '
                       f'<code>{escape(str(row["observation"]))}</code></p>'
                       f'<p>Row <code>{escape(row["row_id"])}</code></p><p>Sources {ids}</p>'
                       f'<pre>{escape(json_bytes(receipt).decode())}</pre></details>')
    return "".join(details)


def _legend(mode):
    """Label the two mode-specific endpoints and distinguish missing values."""
    lo, hi = ENDPOINTS[mode]
    return (f'<div class="legend"><span>0 · {lo}</span><i aria-hidden="true"></i>'
            f'<span>1 · {hi}</span></div><p class="key">Hatched fills mark unavailable readings. '
            'Dashed borders mark partial or uncertain observations. Gray footprints show excluded groups. '
            'Red lines show proved original-wall carrier support. Geometry uses equal scale in metres.</p>')


def _html(saved, directory):
    """Build a self-contained mode switch with relative links to retained artifacts."""
    source = saved.manifest["source"]
    origin = "Controlled fixture" if saved.manifest["origin"] == CONTROL else "Retained pinned IFC publication"
    relative = quote(Path(os.path.relpath(saved.directory.resolve(), directory.resolve())).as_posix())
    links = " · ".join(
        f'<a href="{relative}/{name}">{label}</a>' for name, label in
        (("long_results.json", "Long result table"), ("audit.json", "Complete audit"),
         ("raw_receipt.json", "Raw receipt"), ("manifest.json", "Manifest")))
    header = (f'<p>{origin} · Generation status {escape(saved.status["package_status"]["freshness"])} '
              f'· Plane {escape(saved.plan["plane"]["identity"])}</p>'
              f'<p>Manifest SHA-256 <code>{saved.manifest_sha256}</code><br>'
              f'Source SHA-256 <code>{escape(str(source.get("sha256", "unavailable")))}</code></p><p>{links}</p>')
    sections = "".join(f'<section class="mode-{mode}"><h2>Mode {mode} · Combined reading</h2>'
                       f'{_legend(mode)}{_plan_svg(saved, mode, href_prefix="")}'
                       f'<p><a href="mode_{mode}.svg">Open standalone mode {mode} plan</a></p></section>'
                       for mode in ("A", "B"))
    css = """
body{max-width:1150px;margin:2rem auto;padding:0 1rem;background:#f6f8fa;color:#22313c;font:16px system-ui,sans-serif}
h1,h2,p{margin:.6em 0} h1{font-size:2rem} a{color:#175488} code{overflow-wrap:anywhere}
section,details,table{background:white;border:1px solid #d5dfe4;border-radius:.4rem}
section{padding:1rem;margin:.8rem 0;display:none} svg{width:100%;max-height:580px}
.legend{display:flex;align-items:center;gap:.7rem;flex-wrap:wrap}.legend i{width:9rem;height:.7rem;background:linear-gradient(90deg,#f4e6a9,#144c81)}
.key{color:#455765;font-size:.91rem} label{margin-right:1rem}
#mode-A:checked ~ .mode-A,#mode-B:checked ~ .mode-B{display:block}
table{border-collapse:collapse;width:100%;font-size:.9rem;margin-bottom:1rem} td,th{text-align:left;padding:.4rem;vertical-align:top;border-bottom:1px solid #d5dfe4;overflow-wrap:anywhere}
details{padding:.6rem;margin:.4rem 0} details:target{outline:3px solid #175488} summary{cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere}
"""
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>Local trend adaptation</title><style>' + css + '</style></head><body>'
            '<h1>Local trend adaptation</h1>' + header
            + '<input type="radio" name="mode" id="mode-A" checked><label for="mode-A">Show mode A</label>'
            '<input type="radio" name="mode" id="mode-B"><label for="mode-B">Show mode B</label>'
            + sections + '<h2>Published node readings</h2>' + _details_html(saved) + _audit_html(saved)
            + '</body></html>\n')


def render_preview(saved_directory, output_directory, *, manifest_sha256):
    """Open the pinned saved publication before producing any preview files."""
    saved = load_saved_local_trend(saved_directory, manifest_sha256=manifest_sha256)
    directory = Path(output_directory)
    artifacts = {"index.html": _html(saved, directory).encode("utf-8")}
    for mode in ("A", "B"):
        artifacts[f"mode_{mode}.svg"] = _plan_svg(saved, mode, href_prefix="index.html").encode("utf-8")
    manifest = {"schema": VIEW_VERSION, "origin": saved.manifest["origin"],
                "saved_manifest_sha256": manifest_sha256, "saved_output_identity": saved.manifest["output_identity"],
                "renderer": saved.manifest["view"], "artifacts": {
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
    args = parser.parse_args(argv)
    print(json_bytes(render_preview(args.saved, args.output, manifest_sha256=args.manifest_sha256)).decode(), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
