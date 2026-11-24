"""Export actual saved Analysis mesh projections for Form + Scale plan views.

Only authenticated saved JSON and its existing viewer receipt are read. Source
world/metre vertices already include placement; this helper never reads IFC,
replays placement, imports a scoring kernel, or replaces a shape by a convex hull.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

import numpy as np
import shapely
from shapely.geometry import Polygon
from shapely.ops import unary_union


def _reject_constant(value):
    """Reject nonfinite tokens before geometry or provenance is consumed."""
    raise ValueError(f"nonfinite JSON constant: {value}")


def _load(path):
    """Load an explicitly named saved artifact without following source links."""
    return json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=_reject_constant)


def _hash(path):
    """Fingerprint exact artifact bytes with bounded hashing memory."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _canonical_hash(value):
    """Match the existing plain-JSON field-core fingerprint convention."""
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _read_saved_sources(input_dir, view_dir):
    """Bind full cache meshes to the unchanged published-view content and inputs."""
    receipt_path, html_path = view_dir / "view_receipt.json", view_dir / "index.html"
    receipt = _load(receipt_path)
    if _hash(html_path) != receipt["html_sha256"]:
        raise ValueError("saved viewer differs from its publication receipt")
    match = re.search(r'<script id="published-data" type="application/json">(.*?)</script>',
                      html_path.read_text(encoding="utf-8-sig"), re.S)
    if match is None:
        raise ValueError("saved viewer has no published-data block")
    view = json.loads(match.group(1), parse_constant=_reject_constant)
    expected = {item["name"]: item["sha256"] for item in receipt["input_artifacts"]}
    for name in ("input_facts.json", "source_manifest.json"):
        if _hash(input_dir / name) != expected[name]:
            raise ValueError(f"saved source input differs from published evidence: {name}")
    cache = _load(input_dir / "raw_cache.json")
    raw = cache["raw_output"]
    if cache["receipt_fingerprint"] != _canonical_hash({key: value for key, value in cache.items() if key != "receipt_fingerprint"}):
        raise ValueError("cache receipt content fingerprint failed")
    if raw["payload_fingerprint"] != _canonical_hash({key: value for key, value in raw.items() if key != "payload_fingerprint"}):
        raise ValueError("cached raw content fingerprint failed")
    if (raw["payload_fingerprint"] != view["payload_fingerprint"]
            or raw["output_identity"] != view["output_identity"]):
        raise ValueError("cached full source meshes do not bind the published results")
    return raw, _load(input_dir / "input_facts.json"), _load(input_dir / "source_manifest.json"), view


def _footprints(geometry):
    """Preserve each projected polygon exterior and every interior ring."""
    if geometry.is_empty:
        return []
    if geometry.geom_type == "Polygon":
        parts = [geometry]
    elif geometry.geom_type == "MultiPolygon":
        parts = list(geometry.geoms)
    else:
        raise ValueError(f"projected triangle union has unsupported type: {geometry.geom_type}")
    parts.sort(key=lambda item: (*item.bounds, item.area))
    return [{"exterior": [list(point) for point in part.exterior.coords],
             "holes": [[list(point) for point in ring.coords] for ring in part.interiors]} for part in parts]


def _project_mesh(mesh, origin, basis):
    """Project all saved vertices once and union source triangles for display only."""
    settings = mesh.get("tessellation_settings") or {}
    if mesh.get("units") != "m" or settings.get("representation_identifier") != "Analysis":
        raise ValueError("plan geometry requires saved world/metre Analysis substitute meshes")
    if mesh.get("local_to_world_provenance", {}).get("method") != "exact-analysis-source-triangles-world/v3":
        raise ValueError("mesh lacks the accepted exact-source world-conversion provenance")
    world = np.asarray(mesh["vertices"], dtype=float)
    if world.ndim != 2 or world.shape[1] != 3 or not len(world) or not np.isfinite(world).all():
        raise ValueError("invalid saved world vertex coordinates")
    # Saved vertices already own SI/placement conversion. Subtract only the
    # declared plane origin, then express them in its two existing basis axes.
    plan = (world - origin) @ basis[:2].T
    triangles = mesh["triangle_indices"]
    polygons, degenerate = [], []
    for index, triangle in enumerate(triangles):
        if (len(triangle) != 3 or any(type(value) is not int or value < 0 or value >= len(world) for value in triangle)):
            raise ValueError("invalid saved source triangle index")
        points = plan[triangle]
        a, b, c = points
        determinant = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if determinant == 0:
            degenerate.append(index)
            continue
        polygon = Polygon(points)
        if not polygon.is_valid or polygon.area <= 0:
            raise ValueError("a nondegenerate projected source triangle is invalid")
        polygons.append(polygon)
    if not polygons:
        raise ValueError("saved member part has no positive-area plan projection")
    # This is the visible projected surface support, not an inferred closed
    # Body. Keep all source triangles alongside it, including edge-on faces.
    geometry = unary_union(polygons)
    if not geometry.is_valid:
        raise ValueError("source triangle union is invalid; no silent buffer repair is allowed")
    return {"id": mesh["id"], "source_representation_id": mesh.get("source_representation_id"),
            "source_mesh_sha256": _canonical_hash(mesh), "world_vertices_m": mesh["vertices"],
            "plan_vertices_m": plan.tolist(), "triangle_indices": triangles,
            "projected_degenerate_triangle_indices": degenerate,
            "source_triangle_count": len(triangles), "positive_projected_triangle_count": len(polygons),
            "footprints": _footprints(geometry),
            "local_to_world_provenance": mesh.get("local_to_world_provenance"),
            "tessellation_settings": settings}, geometry


def build_plan_geometry(input_dir, view_dir):
    """Retain original group/member identities and their actual world plan geometry."""
    raw, facts, manifest, view = _read_saved_sources(input_dir, view_dir)
    if facts.get("representation_identifier") != "Analysis" or manifest.get("representation_identifier") != "Analysis":
        raise ValueError("saved inputs do not declare the required Analysis substitute representation")
    group_facts = {group["id"]: group for group in facts["groups"]}
    source_objects = {item["id"]: item for item in facts["source_objects"]}
    views = {group["id"]: group for group in view["groups"]}
    group_inputs, members, contexts = {}, {}, []
    for envelope in raw["source_envelopes"]:
        observation = envelope["value"]["channels"][0]["observation"]
        group = observation["group"]
        if group["id"] in group_inputs or group != group_facts.get(group["id"]):
            raise ValueError("duplicate or changed original group source envelope")
        group_inputs[group["id"]] = group
        contexts.append(observation["context"])
        supplied = {member["member_id"]: member for member in observation["members"]}
        if set(supplied) != set(group["member_refs"]):
            raise ValueError("source envelope member identities do not cover its original group")
        for member_id, member in supplied.items():
            if member_id in members:
                raise ValueError("member occurs in more than one selected original group")
            members[member_id] = (group["id"], member)
    if not contexts or any(context != contexts[0] for context in contexts[1:]):
        raise ValueError("saved groups do not share one exact computation context")
    context = contexts[0]
    plane = context["analysis_plane"]
    if (plane["basis"] != view["basis"] or plane["origin"] != view["origin"]
            or context["source_identity"] != manifest["source_identity"]
            or context["source_identity"] != view["source_identity"]):
        raise ValueError("geometry source/plane differs from the published values")
    if set(group_inputs) != set(views) or set(group_inputs) != set(group_facts):
        raise ValueError("original group scope differs between cache, facts and results")
    origin, basis = np.asarray(plane["origin"], dtype=float), np.asarray(plane["basis"], dtype=float)
    if origin.shape != (3,) or basis.shape != (3, 3) or not np.isfinite(origin).all() or not np.isfinite(basis).all():
        raise ValueError("invalid declared projection frame")
    groups, projected_members = [], []
    for group_id in sorted(group_inputs):
        group, group_view = group_inputs[group_id], views[group_id]
        member_ids = sorted(group["member_refs"])
        if member_ids != sorted(member["id"] for member in group_view["members"]):
            raise ValueError("viewer member identities differ from the saved mesh scope")
        groups.append({"id": group_id, "label": group_view["label"], "member_ids": member_ids})
        for member_number, member_id in enumerate(member_ids, 1):
            _, member = members[member_id]
            source = source_objects[member_id]
            substitute = member.get("provenance", {}).get("substitute_object") or {}
            if (not member.get("complete") or substitute.get("source_role") != "analysis_substitute"
                    or substitute.get("id") == member_id or not member.get("meshes")):
                raise ValueError("member lacks a complete separate Analysis substitute")
            meshes, geometries = [], []
            for mesh in member["meshes"]:
                projected, geometry = _project_mesh(mesh, origin, basis)
                meshes.append(projected)
                geometries.append(geometry)
            geometry = unary_union(geometries)
            if not geometry.is_valid:
                raise ValueError("member projection union is invalid")
            footprints = _footprints(geometry)
            bounds = list(geometry.bounds)
            center = [(bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2]
            projected_members.append({"id": member_id, "group_id": group_id, "group_label": group_view["label"],
                "label": f"{group_view['label']}.{member_number}",
                "source_name": source.get("factual_properties", {}).get("source_name"),
                "type_ref": member.get("type_ref"), "variant_ref": member.get("variant_ref"),
                "complete": member["complete"], "substitute_id": substitute["id"],
                "source_refs": member.get("source_refs"), "geometry_qualification": member["provenance"].get("geometry_qualification"),
                "plan_bounds": bounds, "label_point_m": center, "plan_center": center,
                "footprints": footprints, "polygons": footprints, "meshes": meshes})
    all_bounds = np.asarray([member["plan_bounds"] for member in projected_members])
    bounds = [float(all_bounds[:, 0].min()), float(all_bounds[:, 1].min()),
              float(all_bounds[:, 2].max()), float(all_bounds[:, 3].max())]
    inputs = {str(path.resolve()): _hash(path) for path in
              (input_dir / "raw_cache.json", input_dir / "input_facts.json", input_dir / "source_manifest.json",
               view_dir / "index.html", view_dir / "view_receipt.json")}
    return {"schema": "group-form-scale-plan-geometry/v1", "coordinate_units": "m",
            "representation_identifier": "Analysis", "substitute_kind": "MassPatch",
            "frame": context["frame"], "analysis_plane": plane, "source_identity": context["source_identity"],
            "basis": plane["basis"], "origin": plane["origin"], "groups": groups, "members": projected_members,
            "plan_bounds": bounds, "input_hashes": inputs,
            "input_files": [{"path": path, "sha256": digest} for path, digest in inputs.items()],
            "published_output_identity": view["output_identity"], "published_payload_fingerprint": view["payload_fingerprint"],
            "counts": {"groups": len(groups), "members": len(projected_members),
                       "meshes": sum(len(member["meshes"]) for member in projected_members),
                       "source_triangles": sum(mesh["source_triangle_count"] for member in projected_members for mesh in member["meshes"]),
                       "positive_projected_triangles": sum(mesh["positive_projected_triangle_count"] for member in projected_members for mesh in member["meshes"])},
            "provenance": {"source": "authenticated saved raw-cache source envelopes; no IFC read",
                "projection": "(world_vertex_m - declared_plane_origin_m) dot declared first two basis axes; once only",
                "transform_replay": False, "metric_recomputation": False, "convex_hull": False,
                "display_footprint": "GEOS union of every positive-area projected source triangle; all holes/disconnected parts retained",
                "edge_on_triangles": "zero projected-area triangle indices and complete original/projected arrays are retained; no threshold",
                "label_point": "projected footprint bounds center for text placement only; not a scored centroid",
                "retained_layers": "each source part has its own footprint and complete world-height/triangle arrays; member footprint combines plan support only",
                "background_scope": "original-position furniture Analysis substitutes only; no walls or room boundary occur in this saved cache",
                "overlap_policy": manifest.get("overlap_policy"), "shapely_version": shapely.__version__,
                "geos_version": shapely.geos_version_string,
                "precision": "binary64 source coordinates and GEOS overlay; no snapping grid, simplification, convexification or topology repair"}}


def main(argv=None):
    """Write the actual source plan projection without replacing any saved result."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--view-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    output_dir = args.output_dir.resolve()
    path = output_dir / "plan_geometry.json"
    if path.exists():
        raise FileExistsError("preserve the existing plan geometry; choose a new output directory")
    payload = build_plan_geometry(args.input_dir.resolve(), args.view_dir.resolve())
    output_dir.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"path": str(path), "sha256": _hash(path), "counts": payload["counts"],
                      "plan_bounds": payload["plan_bounds"], "script_sha256": _hash(Path(__file__))}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
