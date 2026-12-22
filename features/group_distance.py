"""Descriptive group distances over one explicit, immutable scene-view handoff."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, fields
from itertools import combinations, pairwise
import math
import platform
import time
import tracemalloc
from typing import Any

import networkx as nx
import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

from .field_core import FieldQuery, FieldStatus, _freeze, _json_value, fingerprint_evidence_dependency
from .free_space_field import FreeSpaceField

ALGORITHM_VERSION = "group-distance/2"
SCHEMA_VERSION = "group-distance/v2"
EDGE_SUPPORT_VERSION = "eight-neighbor-two-flank-occurrences/1"
CLEARANCE_ALGORITHM_VERSION = "group-distance/3"
CLEARANCE_SCHEMA_VERSION = "group-distance/v3"
CLEARANCE_EDGE_SUPPORT_VERSION = "eight-neighbor-two-flank-occurrences-directional-clearance/1"
CLEARANCE_POLICY_VERSION = "directional-clearance/1"
ARITHMETIC_VERSION = "networkx-binary64-left-add/1"
_ROOT = "virtual-source"


class _FrozenRecord:
    """Detach nested JSON inputs while preserving concrete immutable records."""

    def __post_init__(self) -> None:
        """Freeze each field so caller mutation cannot change a running query."""
        for member in fields(self):
            object.__setattr__(self, member.name, _freeze(getattr(self, member.name)))


@dataclass(frozen=True)
class GridDescriptor(_FrozenRecord):
    """Square cells in plane coordinates; rows advance Y and columns advance X."""

    grid_id: str
    frame: str
    origin: tuple[float, float]
    spacing: float
    n_rows: int
    n_cols: int
    row_axis: str = "+plane_y"
    column_axis: str = "+plane_x"
    cell_rule: str = "axis_aligned_square"
    domain_fingerprint: str = ""
    occupancy_fingerprint: str = ""


@dataclass(frozen=True)
class GroupProjection(_FrozenRecord):
    """One whole-group projection, retaining its explicit availability and sources."""

    group_id: str
    components: Any
    source_refs: Any
    status: str = "available"
    explanation: str = ""


@dataclass(frozen=True)
class GroupDistanceInput(_FrozenRecord):
    """Same-view geometry, occupancy, lattice and identity for one calculation."""

    source_identity: Any
    analysis_plane: Any
    domain: Any
    grid: GridDescriptor
    groups: tuple[GroupProjection, ...]
    physical_occupancy: Any
    unresolved_source_ids: tuple[str, ...]
    unresolved_supports: Any
    query: FieldQuery
    query_context: Any
    origin_offset: tuple[float, float]
    dependency_fingerprints: Any
    free_space_samples: Any = None
    clearance_policy: Any = None
    publication_scope: Any = None


@dataclass(frozen=True)
class GroupPairDistanceObservation(_FrozenRecord):
    """Independent raw readings and selected route for one unordered group pair."""

    pair_id: str
    group_ids: tuple[str, str]
    center_to_center_euclidean: Any
    centroid_free_space_hybrid: Any
    geometry_audit: Any
    route: Any
    lineage: Any
    dependencies: Any


@dataclass(frozen=True)
class EuclideanPairObservation(_FrozenRecord):
    """Retain the historical pair address with only centroid measurement evidence."""

    pair_id: str
    group_ids: tuple[str, str]
    reading: Any
    geometry_audit: Any


@dataclass(frozen=True)
class GroupDistanceResult(_FrozenRecord):
    """Complete pair scope, reusable manifest, and measured execution diagnostics."""

    observations: tuple[GroupPairDistanceObservation, ...]
    pair_index: Any
    manifest: Any
    diagnostics: Any


@dataclass(frozen=True)
class _ClearanceIndex:
    """Spatial index over exact physical and domain boundary segments."""

    segments: tuple[Any, ...]
    tree: Any
    coordinates: Any


def _boundary_segments(geometry: Any) -> tuple[LineString, ...]:
    """Flatten polygon and line rings into closed geometry boundary segments."""
    segments = []
    for ring in _clearance_rings(geometry):
        coordinates = tuple(ring.coords)
        segments.extend(LineString((first, second)) for first, second in pairwise(coordinates) if first != second)
    return tuple(segments)


def _build_clearance_index(blockers: Any, domain: Any) -> _ClearanceIndex:
    """Build one immutable boundary index shared by all constrained graph checks."""
    domain_boundary = domain.boundary if domain.geom_type in {"Polygon", "MultiPolygon"} else domain
    # Node crossings so the nearest segment stays fixed between angular vertex events.
    boundaries = [domain_boundary]
    if not blockers.is_empty:
        boundaries.append(blockers.boundary)
    return _segment_index(_boundary_segments(unary_union(boundaries)))


def _segment_index(segments: tuple) -> _ClearanceIndex:
    """Retain numeric endpoints beside the exact Shapely segment authority."""
    coordinates = np.asarray([tuple(segment.coords) for segment in segments], dtype=float).reshape((-1, 2, 2))
    return _ClearanceIndex(segments, STRtree(segments), coordinates)


def _local_clearance_index(index: _ClearanceIndex, bounds: tuple, radius: float) -> _ClearanceIndex:
    """Keep complete segments that could improve a finite true-distance upper bound."""
    if not math.isfinite(radius) or radius <= 0:
        return index
    area = box(bounds[0] - radius, bounds[1] - radius, bounds[2] + radius, bounds[3] + radius)
    return _segment_index(tuple(index.segments[int(i)] for i in sorted(index.tree.query(area))))


def _batch_clearance(points: Any, tangents: Any, index: _ClearanceIndex, extent: float) -> tuple:
    """Intersect normal rays in numeric batches and retain the nearest segment identity."""
    points, tangents = np.asarray(points, dtype=float), np.asarray(tangents, dtype=float)
    normals = np.column_stack((-tangents[:, 1], tangents[:, 0]))
    origins = np.repeat(points, 2, axis=0)
    directions = np.stack((normals, -normals), axis=1).reshape((-1, 2))
    values, nearest = _indexed_ray_hits(origins, directions, index, extent)
    return values.reshape((-1, 2)), nearest.reshape((-1, 2))


def _indexed_ray_hits(origins: Any, directions: Any, index: _ClearanceIndex, extent: float) -> tuple:
    """Intersect ordinary rays without widening parallel or near-parallel geometry."""
    if len(origins) > 64:
        # Bound temporary candidate pairs when a wide ray crosses a detailed scene.
        batches = [_indexed_ray_hits(origins[start:start + 64], directions[start:start + 64], index, extent)
                   for start in range(0, len(origins), 64)]
        return tuple(np.concatenate([batch[part] for batch in batches]) for part in (0, 1))
    values, nearest = np.full(len(origins), np.inf), np.full(len(origins), -1, dtype=int)
    if index.segments:
        ends = origins + directions * extent
        scale = np.maximum(1., np.maximum(np.max(np.abs(origins), axis=1), np.max(np.abs(ends), axis=1)))
        tolerance = 64 * np.finfo(float).eps * scale
        low, high = np.minimum(origins, ends) - tolerance[:, None], np.maximum(origins, ends) + tolerance[:, None]
        ray_ids, segment_ids = index.tree.query(shapely.box(low[:, 0], low[:, 1], high[:, 0], high[:, 1]))
        vectors = index.coordinates[segment_ids, 1] - index.coordinates[segment_ids, 0]
        offsets = index.coordinates[segment_ids, 0] - origins[ray_ids]
        rays = directions[ray_ids]
        denominator = rays[:, 0] * vectors[:, 1] - rays[:, 1] * vectors[:, 0]
        cross_offset = offsets[:, 0] * rays[:, 1] - offsets[:, 1] * rays[:, 0]
        with np.errstate(divide="ignore", invalid="ignore"):
            along = (offsets[:, 0] * vectors[:, 1] - offsets[:, 1] * vectors[:, 0]) / denominator
            fraction = cross_offset / denominator
        valid = ((denominator != 0) & (along >= 0) & (along <= extent)
                 & (fraction >= 0) & (fraction <= 1))
        collinear = (denominator == 0) & (cross_offset == 0)
        if np.any(collinear):
            first = np.sum(offsets * rays, axis=1) / np.sum(rays * rays, axis=1)
            second = first + np.sum(vectors * rays, axis=1) / np.sum(rays * rays, axis=1)
            near, far = np.minimum(first, second), np.maximum(first, second)
            collinear &= (far >= 0) & (near <= extent)
            along = np.where(collinear, np.maximum(near, 0.), along)
            valid |= collinear
        distances = np.maximum(along, 0.) * np.linalg.norm(rays, axis=1)
        np.minimum.at(values, ray_ids[valid], distances[valid])
        winners = valid & (distances == values[ray_ids])
        nearest[ray_ids[winners]] = segment_ids[winners]
    return values, nearest


def _vertex_event_values(points: Any, tangents: Any, vertices: Any, sides: Any, positions: Any,
                         index: _ClearanceIndex, extent: float) -> list:
    """Bind known boundary vertices to their own events without buffering ordinary rays."""
    if not len(points):
        return []
    distances, _ = _batch_clearance(points, tangents, index, extent)
    vertex_distances = np.linalg.norm(vertices - points, axis=1)
    distances[np.arange(len(points)), sides] = np.minimum(distances[np.arange(len(points)), sides], vertex_distances)
    return [(left, right, left + right, float(position), tuple(tangent), (int(side), float(distance)), tuple(point))
            for (left, right), position, tangent, side, distance, point
            in zip(distances, positions, tangents, sides, vertex_distances, points)]


def serialize_group_distance_result(result: GroupDistanceResult) -> dict[str, Any]:
    """Convert the typed immutable result to standard JSON-ready containers."""
    return {"group_ids": _json_value(result.manifest["group_ids"]), **_json_value(result)}


def _ordered(values: Any) -> tuple:
    """Canonicalize record order without changing record content or geometry."""
    return tuple(sorted(values or (), key=fingerprint_evidence_dependency))


def group_distance_input_fingerprints(bundle: GroupDistanceInput) -> dict[str, str]:
    """Hash explicit dependency contents; usable while assembling the handoff."""
    if not isinstance(bundle.origin_offset, (tuple, list)) or len(bundle.origin_offset) != 2 or any(
        isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
        for value in bundle.origin_offset
    ):
        raise ValueError("origin_offset must contain two finite real coordinates")
    if bundle.physical_occupancy is not None and (
        not isinstance(bundle.physical_occupancy, (tuple, list))
        or any(not isinstance(record, Mapping) for record in bundle.physical_occupancy)
    ):
        raise ValueError("physical_occupancy must be a sequence of record mappings or None")
    occupancy = {
        "physical_occupancy": None if bundle.physical_occupancy is None else _ordered(bundle.physical_occupancy),
        "unresolved_source_ids": sorted(bundle.unresolved_source_ids),
        "unresolved_supports": bundle.unresolved_supports,
    }
    # Legacy constructor bundles retain their saved fingerprint. Exact-result
    # consumers additionally bind every immutable sample and its publication ref.
    if bundle.free_space_samples is not None:
        occupancy["free_space_samples"] = bundle.free_space_samples
    groups = tuple({"group_id": group.group_id, "components": _ordered(group.components),
                    "source_refs": _ordered(group.source_refs), "status": group.status,
                    "explanation": group.explanation} for group in sorted(bundle.groups, key=lambda item: item.group_id))
    query = {member.name: getattr(bundle.query, member.name) for member in fields(bundle.query)}
    query.update(query_context=bundle.query_context, origin_offset=bundle.origin_offset,
                 algorithm_version=(bundle.query_context or {}).get("algorithm_version", "free-space-field/3"),
                 schema_version=(bundle.query_context or {}).get("schema_version", "free-space-field/2"),
                 unresolved_source_ids=sorted(bundle.unresolved_source_ids),
                 unresolved_supports=bundle.unresolved_supports,
                 occupancy_source_ids=sorted({owner for record in bundle.physical_occupancy or () for owner in record.get("represented_source_ids", ())}))
    query["index_convention"] = (bundle.grid.row_axis, bundle.grid.column_axis, bundle.grid.cell_rule)
    if bundle.clearance_policy is not None:
        query["clearance_policy"] = bundle.clearance_policy
    dependencies = {
        "source": bundle.source_identity, "analysis_plane": bundle.analysis_plane,
        "domain": bundle.domain, "occupancy": occupancy, "groups": groups,
        "query": query, "grid": bundle.grid,
    }
    if bundle.publication_scope is not None:
        # Current publication consent is separate from exact native sample facts.
        dependencies["publication_scope"] = bundle.publication_scope
    return {name: fingerprint_evidence_dependency(value) for name, value in dependencies.items()}


def _clearance_thresholds(policy: Any) -> tuple[float, float, float] | None:
    """Read the opt-in directional thresholds while leaving legacy input untouched."""
    if policy is None:
        return None
    if not isinstance(policy, Mapping):
        raise ValueError("clearance_policy must be a mapping or None")
    values = tuple(policy.get(name) for name in ("min_left_m", "min_right_m", "min_total_m"))
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0 for value in values):
        raise ValueError("clearance_policy thresholds must be finite nonnegative numbers")
    return tuple(float(value) for value in values)


def _shared_registration(bundle: GroupDistanceInput) -> bool:
    """Require matching compact scope claims without changing historical bundle semantics."""
    scope = bundle.publication_scope
    native = bundle.source_identity
    declared = native.get("current_scope") if isinstance(native, Mapping) else None
    if not any(isinstance(item, Mapping) and item.get("schema") == "current-complete-original-scope/3"
               for item in (scope, declared)):
        return False
    from .current_scope_entry import validate_scope_reference
    validate_scope_reference(scope)
    if isinstance(native, Mapping) and "current_scope" in native and declared != scope:
        raise ValueError("Distance source and publication scope differ")
    return True


def _factual_source_identity(bundle: GroupDistanceInput) -> dict:
    """Project source facts without attaching locator or live session details to centroid IDs."""
    source = bundle.source_identity
    if not isinstance(source, Mapping):
        raise ValueError("source_identity needs an explicit factual identity mapping")
    if source.get("project_global_id") and source.get("frame"):
        identity = {name: source[name] for name in ("project_global_id", "frame")}
    elif isinstance(source.get("id"), str) and source["id"].strip():
        identity = {"id": source["id"]}
    elif (isinstance(source.get("sha256"), str) and len(source["sha256"]) == 64
          and all(character in "0123456789abcdef" for character in source["sha256"])
          and type(source.get("bytes")) is int and source["bytes"] >= 0):
        identity = {name: source[name] for name in ("sha256", "bytes")}
    else:
        raise ValueError("source_identity has no supported explicit factual identity")
    # Preserve the native identity used to authenticate exact free-space samples.
    if bundle.publication_scope is not None:
        identity["current_scope"] = _json_value(bundle.publication_scope)
    elif "current_scope" in source:
        identity["current_scope"] = _json_value(source["current_scope"])
    return identity


def geometry_registration(bundle: GroupDistanceInput) -> dict:
    """Bind the two kernels and both semantic ports to the same endpoint registration."""
    plane = _json_value(bundle.analysis_plane)
    if plane is not None:
        if not isinstance(plane, Mapping):
            raise ValueError("analysis_plane must be a mapping or None")
        plane = {name: plane[name] for name in (
            "identity", "frame", "frame_id", "basis", "normal", "origin", "revision", "units") if name in plane}
    return {"source": _factual_source_identity(bundle), "analysis_plane": plane,
            "frame": bundle.query.frame, "origin_offset": bundle.origin_offset,
            "members": {group.group_id: _ordered(group.source_refs)
                        for group in sorted(bundle.groups, key=lambda item: item.group_id)}}


def _pair_source(bundle: GroupDistanceInput) -> Any:
    """Hash the current registration once per scope; retain native historical addresses."""
    if _shared_registration(bundle):
        return fingerprint_evidence_dependency(geometry_registration(bundle))
    return bundle.source_identity


def _pair_id(group_ids: tuple[str, str], source_identity: Any) -> str:
    """Derive a stable address without relying on separators in source identities."""
    return "group-pair:" + fingerprint_evidence_dependency({"source": source_identity, "group_ids": group_ids})[:24]


def _shape(components: Any):
    """Reject malformed components instead of silently dropping invalid polygons."""
    if not isinstance(components, (tuple, list)) or not components:
        raise ValueError("projection components must contain positive-area polygons")
    polygons = []
    for component in _ordered(components):
        if not isinstance(component, Mapping):
            raise ValueError("polygon component must be a mapping")
        rings = (component.get("exterior", ()), *component.get("holes", ()))
        for ring in rings:
            if len(ring) < 3 or any(len(point) != 2 or any(
                isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
                for value in point) for point in ring):
                raise ValueError("polygon rings require finite two-dimensional coordinates")
        polygon = Polygon(rings[0], rings[1:])
        if polygon.is_empty or not polygon.is_valid or polygon.area <= 0:
            raise ValueError("polygon component is invalid or has no area")
        polygons.append(polygon)
    geometry = unary_union(polygons)
    if geometry.is_empty or not geometry.is_valid or not math.isfinite(geometry.area):
        raise ValueError("union geometry is invalid")
    return geometry


def _group_geometry(group: GroupProjection) -> dict:
    """Keep one union centroid, including when it falls outside the group union."""
    if group.status in {"not_available", "missing"} or group.components is None:
        return {"status": "not_available", "explanation": group.explanation or "group projection is missing"}
    if group.status not in {"available", "computed", "established"}:
        return {"status": "invalid", "explanation": group.explanation or "group projection is invalid"}
    try:
        geometry = _shape(group.components)
        centroid = geometry.centroid
        if not all(math.isfinite(value) for value in centroid.coords[0]):
            raise ValueError("group centroid is not finite")
    except (TypeError, ValueError, IndexError) as exc:
        return {"status": "invalid", "explanation": str(exc)}
    audit = {"union_area": float(geometry.area),
             "component_count": len(geometry.geoms) if geometry.geom_type == "MultiPolygon" else 1,
             "centroid_inside_union": geometry.covers(centroid),
             "centroid_source_ref": "group-union:" + fingerprint_evidence_dependency(_ordered(group.components)),
             "centroid": tuple(centroid.coords[0]), "source_refs": group.source_refs}
    return {"status": "computed", "shape": geometry, "audit": audit}


def _euclidean_reading(first_geometry, second_geometry):
    """Share the original endpoint precedence and exact centroid distance formula."""
    statuses = {first_geometry["status"], second_geometry["status"]}
    status = "invalid" if "invalid" in statuses else "not_available" if "not_available" in statuses else "computed"
    reading = {"status": status, "value": None, "units": "m"}
    if status == "computed":
        reading.update(value=math.dist(first_geometry["audit"]["centroid"], second_geometry["audit"]["centroid"]),
                       centroid_source_refs=tuple(item["audit"]["centroid_source_ref"]
                                                  for item in (first_geometry, second_geometry)))
    return reading


def calculate_euclidean_pairs(bundle: GroupDistanceInput) -> tuple[EuclideanPairObservation, ...]:
    """Measure sorted group centroids without constructing route or occupancy state."""
    return _euclidean_pairs_with_geometry(bundle)[0]


def _euclidean_pairs_with_geometry(bundle: GroupDistanceInput) -> tuple[tuple[EuclideanPairObservation, ...], dict]:
    """Return the exact endpoint geometry used for every pair, including singleton scopes."""
    if not isinstance(bundle, GroupDistanceInput):
        raise TypeError("bundle must be a GroupDistanceInput")
    if any(not isinstance(group, GroupProjection) or not isinstance(group.group_id, str)
           or not group.group_id for group in bundle.groups):
        raise ValueError("groups require unique nonempty GroupProjection identities")
    groups = tuple(sorted(bundle.groups, key=lambda group: group.group_id))
    if len({group.group_id for group in groups}) != len(groups):
        raise ValueError("groups require unique nonempty GroupProjection identities")
    geometry = {group.group_id: _group_geometry(group) for group in groups}
    pair_source = _pair_source(bundle)
    result = []
    for first, second in combinations(groups, 2):
        ids = (first.group_id, second.group_id)
        audit = {identity: geometry[identity].get("audit", {
            "status": geometry[identity]["status"], "explanation": geometry[identity].get("explanation", "")})
            for identity in ids}
        result.append(EuclideanPairObservation(_pair_id(ids, pair_source), ids,
                      _euclidean_reading(geometry[ids[0]], geometry[ids[1]]), audit))
    return tuple(result), geometry


def _analysis_plane_binding_error(bundle: GroupDistanceInput, fingerprints: Mapping) -> str | None:
    """Bind a canonical camera plane to the constructor context without inventing its frame."""
    if (not isinstance(bundle.query_context, Mapping)
            or bundle.query_context.get("analysis_plane_fingerprint") != fingerprints["analysis_plane"]):
        return "analysis plane fingerprint binding is missing or does not match the handoff"
    plane = _json_value(bundle.analysis_plane)
    if (not isinstance(plane, Mapping) or plane.get("units", "m") != "m"
            or any(plane[name] != bundle.grid.frame for name in ("frame_id", "frame") if name in plane)):
        return "analysis plane frame or linear-unit handoff does not match"
    return None


def _validate_handoff(bundle: GroupDistanceInput, fingerprints: Mapping) -> tuple[str | None, str, Any]:
    """Check identities and exact grid coverage before permitting route claims."""
    grid, query = bundle.grid, bundle.query
    if nx.__version__ != "3.6.1":
        return "not_available", "the numerical contract requires NetworkX 3.6.1", None
    if bundle.domain is None:
        return "not_available", "analysis domain handoff is missing", None
    try:
        domain = _shape(bundle.domain.get("components"))
        if bundle.domain.get("status") == "invalid":
            raise ValueError("domain is explicitly invalid")
        if (isinstance(grid.spacing, bool) or grid.spacing <= 0 or not math.isfinite(grid.spacing)
                or len(grid.origin) != 2 or not all(math.isfinite(value) for value in grid.origin)
                or any(isinstance(value, bool) or not isinstance(value, int) or value <= 0 for value in (grid.n_rows, grid.n_cols))):
            raise ValueError("grid geometry is malformed")
        extent = box(*grid.origin, grid.origin[0] + grid.n_cols * grid.spacing,
                     grid.origin[1] + grid.n_rows * grid.spacing)
        if not all(math.isfinite(value) for value in extent.bounds):
            raise ValueError("grid bounds are not finite")
        FieldQuery(query.domain_id, query.frame, query.plane, query.height_band, query.demand, query.tolerance, query.revision)
    except (TypeError, ValueError, AttributeError, IndexError) as exc:
        return "invalid", str(exc), None
    if not bundle.source_identity or not bundle.analysis_plane or bundle.physical_occupancy is None:
        return "not_available", "source, plane or physical occupancy handoff is missing", domain
    if not extent.covers(domain):
        return "not_available", "grid rectangle does not cover the complete analysis domain", domain
    plane_error = _analysis_plane_binding_error(bundle, fingerprints)
    if plane_error:
        return "not_available", plane_error, domain
    if (grid.row_axis, grid.column_axis, grid.cell_rule) != ("+plane_y", "+plane_x", "axis_aligned_square"):
        return "not_available", "grid index convention does not match the declared plane", domain
    if (not grid.grid_id or not grid.frame or query.frame != grid.frame
            or bundle.domain.get("frame") != grid.frame or bundle.domain.get("id") != query.domain_id):
        return "not_available", "plane, domain, frame or linear-unit handoff does not match", domain
    if bundle.free_space_samples is not None:
        sample_error = _saved_samples_error(bundle)
        if sample_error:
            return "not_available", sample_error, domain
    elif any(value is not None for value in (query.plane, query.height_band, query.demand)):
        return "not_available", "only an explicit whole-height planar occupancy query is supported", domain
    if (grid.domain_fingerprint != fingerprints["domain"] or grid.occupancy_fingerprint != fingerprints["occupancy"]
            or not isinstance(bundle.dependency_fingerprints, Mapping)
            or any(bundle.dependency_fingerprints.get(name) != digest for name, digest in fingerprints.items())):
        return "not_available", "dependency fingerprints are missing or do not match input content", domain
    if not isinstance(bundle.query_context, Mapping) or bundle.query_context.get("domain_id") != query.domain_id or bundle.query_context.get("frame") != query.frame:
        return "not_available", "field constructor query context does not match the actual query", domain
    return None, "", domain


def _saved_samples_error(bundle: GroupDistanceInput) -> str | None:
    """Require the exact lattice/query/source binding of a saved bool field."""
    saved, grid = bundle.free_space_samples, bundle.grid
    if not isinstance(saved, Mapping) or saved.get("kind") != "exact_free_space_samples/1":
        return "saved free-space sample handoff is malformed"
    expected_grid = {"origin": grid.origin, "spacing": grid.spacing,
                     "n_rows": grid.n_rows, "n_cols": grid.n_cols}
    if (saved.get("lattice") != expected_grid or saved.get("query") != _freeze(_json_value(bundle.query))
            or saved.get("source_identity") != bundle.source_identity
            or saved.get("analysis_plane") != bundle.analysis_plane
            or saved.get("domain") != bundle.domain
            or bundle.origin_offset != (0, 0)):
        return "saved free-space lattice, query, plane, domain or source binding differs"
    reference = saved.get("result_ref", {})
    if (reference.get("kind") != "free_space_run" or not reference.get("result_id")
            or not isinstance(reference.get("digest"), str) or len(reference["digest"]) != 64
            or saved.get("freshness") not in {"current", "historical"}):
        return "saved free-space publication identity is incomplete"
    cells = saved.get("cells")
    if not isinstance(cells, (tuple, list)) or len(cells) != grid.n_rows * grid.n_cols:
        return "saved free-space sample coverage is incomplete"
    source_ids = saved.get("source_ids")
    if (not isinstance(source_ids, (tuple, list))
            or any(not isinstance(refs, (tuple, list)) or any(not isinstance(ref, str) for ref in refs)
                   for refs in source_ids) or not isinstance(saved.get("support_context"), Mapping)):
        return "saved free-space shared sample metadata is malformed"
    for index, cell in enumerate(cells):
        if not isinstance(cell, Mapping) or cell.get("cell_key") != divmod(index, grid.n_cols):
            return "saved free-space samples are not in exact lattice order"
        status, value = cell.get("status"), cell.get("value")
        source_ref = cell.get("source_refs")
        if (not isinstance(source_ref, Mapping) or set(source_ref) != {"table", "index"}
                or source_ref["table"] != "free_space_result.source_ids"
                or type(source_ref["index"]) is not int or not 0 <= source_ref["index"] < len(source_ids)):
            return "saved free-space source reference does not resolve"
        if (status not in {item.value for item in FieldStatus}
                or (value is not None and type(value) is not bool)
                or (status in {"established", "conditional"}) != (value is not None)
                or not cell.get("query_ref") or "support" not in cell
                or not isinstance(cell.get("explanation"), str)
                or status == "conditional" and not cell["explanation"].strip()):
            return "saved free-space value/status/sample metadata is invalid"
    return None


def _neighbors(cell: tuple[int, int], grid: GridDescriptor) -> tuple:
    """Return existing four-neighbor cells in canonical index order."""
    row, col = cell
    return tuple(sorted((r, c) for r, c in ((row - 1, col), (row + 1, col), (row, col - 1), (row, col + 1))
                        if 0 <= r < grid.n_rows and 0 <= c < grid.n_cols))


def _route_neighbors(cell: tuple[int, int], grid: GridDescriptor) -> tuple:
    """Return canonical eight-neighbor route indexes without changing access edges."""
    row, col = cell
    return tuple((r, c) for r in range(max(0, row - 1), min(grid.n_rows, row + 2))
                 for c in range(max(0, col - 1), min(grid.n_cols, col + 2)) if (r, c) != cell)


def _center(cell: tuple[int, int], grid: GridDescriptor) -> tuple[float, float]:
    """Read a cell center from the explicit lattice, without resampling geometry."""
    return grid.origin[0] + (cell[1] + 0.5) * grid.spacing, grid.origin[1] + (cell[0] + 0.5) * grid.spacing


def _cell_polygon(cell: tuple[int, int], grid: GridDescriptor):
    """Build the cell used by the same FreeSpaceField query."""
    row, col = cell
    return box(grid.origin[0] + col * grid.spacing, grid.origin[1] + row * grid.spacing,
               grid.origin[0] + (col + 1) * grid.spacing, grid.origin[1] + (row + 1) * grid.spacing)


def _graphs(bundle: GroupDistanceInput, domain: Any) -> tuple:
    """Query cells once, then build observed, optimistic and failure-frontier graphs."""
    grid, query = bundle.grid, bundle.query
    field = None if bundle.free_space_samples is not None else FreeSpaceField(domain=bundle.domain, origin=grid.origin, spacing=grid.spacing,
                           n_rows=grid.n_rows, n_cols=grid.n_cols, physical_occupancy=sorted(bundle.physical_occupancy, key=lambda item: item["id"]),
                           unresolved_source_ids=bundle.unresolved_source_ids, unresolved_supports=bundle.unresolved_supports,
                           query_context=bundle.query_context, frame=grid.frame, origin_offset=bundle.origin_offset,
                           algorithm_version=bundle.query_context.get("algorithm_version", "free-space-field/3"),
                           schema_version=bundle.query_context.get("schema_version", "free-space-field/2"))
    request = FieldQuery(query.domain_id, query.frame, query.plane, query.height_band, query.demand, query.tolerance, query.revision)
    samples, observed, optimistic, frontier = {}, nx.Graph(), nx.Graph(), nx.Graph()
    for row in range(grid.n_rows):
        for col in range(grid.n_cols):
            cell = row, col
            if bundle.free_space_samples is not None:
                samples[cell] = {**bundle.free_space_samples["cells"][row * grid.n_cols + col],
                                 "center": _center(cell, grid)}
            else:
                sample = field.evaluate(cell, request)
                samples[cell] = {"cell_key": cell, "query_ref": f"{grid.grid_id}:cell:{row}:{col}",
                                 "status": sample.status.value, "value": sample.value, "source_refs": sample.source_ids,
                                 "support": sample.support, "explanation": sample.explanation, "center": _center(cell, grid)}
            sample = samples[cell]
            if not domain.covers(Point(_center(cell, grid))):
                continue
            if sample["value"] is False and sample["status"] in {"established", "conditional"}:
                observed.add_node(cell)
                optimistic.add_node(cell)
                frontier.add_node(cell)
            elif sample["status"] == "unknown":
                optimistic.add_node(cell)
                frontier.add_node(cell)
            elif sample["status"] in {"invalid", "not_available"}:
                # Failed queries remain failures; this graph identifies their relevant frontier only.
                frontier.add_node(cell)
    for cell in sorted(frontier):
        for neighbor in _route_neighbors(cell, grid):
            if neighbor <= cell or neighbor not in frontier:
                continue
            guards = tuple(sorted(((cell[0], neighbor[1]), (neighbor[0], cell[1])))) if (
                cell[0] != neighbor[0] and cell[1] != neighbor[1]) else ()
            # A diagonal depends on both flanks even though its centerline visits neither.
            if any(guard not in frontier for guard in guards):
                continue
            segment = LineString((_center(cell, grid), _center(neighbor, grid)))
            if not domain.covers(segment):
                continue
            weight = math.dist(_center(cell, grid), _center(neighbor, grid))
            data = {"weight": weight, "edge_key": (cell, neighbor), "domain_covered": True,
                    "domain_fingerprint": grid.domain_fingerprint, "grid_id": grid.grid_id,
                    "occupancy_query_refs": (samples[cell]["query_ref"], samples[neighbor]["query_ref"]),
                    "guard_cell_keys": guards,
                    "guard_query_refs": tuple(samples[guard]["query_ref"] for guard in guards),
                    "edge_support_version": EDGE_SUPPORT_VERSION}
            frontier.add_edge(cell, neighbor, **data)
            if cell in optimistic and neighbor in optimistic and all(guard in optimistic for guard in guards):
                optimistic.add_edge(cell, neighbor, **data)
            if cell in observed and neighbor in observed and all(guard in observed for guard in guards):
                observed.add_edge(cell, neighbor, **data)
    return samples, *_constrained_graphs(bundle, domain, samples, (observed, optimistic, frontier))


def _accesses(group: GroupProjection, geometry: dict, domain: Any, grid: GridDescriptor, samples: dict, frontier: nx.Graph,
              constrained: bool = False) -> dict:
    """Keep every footprint/interface candidate and audit duplicate free-cell reduction."""
    clipped = geometry["shape"].intersection(domain)
    if clipped.area <= 0:
        return {"outside": True, "footprint_cells": (), "selected": {}, "candidates": (), "discarded": (), "query_cells": ()}
    footprint = tuple(cell for cell in sorted(samples) if _cell_polygon(cell, grid).intersection(clipped).area > 0)
    candidates, query_cells = [], set(footprint)
    centroid = geometry["audit"]["centroid"]
    for cell in footprint:
        for neighbor in _neighbors(cell, grid):
            query_cells.add(neighbor)
            if neighbor not in frontier:
                continue
            shared = _cell_polygon(cell, grid).intersection(_cell_polygon(neighbor, grid))
            endpoints = tuple(sorted(tuple(point) for point in shared.coords))
            midpoint = tuple(shared.interpolate(0.5, normalized=True).coords[0])
            free_center = _center(neighbor, grid)
            candidate = {"access_key": (group.group_id, cell, neighbor, endpoints), "group_id": group.group_id,
                         "footprint_cell": cell, "free_cell": neighbor, "shared_edge": endpoints,
                         "proxy_point": midpoint, "cell_center": free_center,
                         "offset": math.dist(centroid, midpoint) + math.dist(midpoint, free_center),
                         "query_ref": samples[neighbor]["query_ref"], "status": samples[neighbor]["status"]}
            if constrained:
                candidate.update(heading=_heading(_center(cell, grid), free_center),
                                 target_heading=_heading(free_center, _center(cell, grid)))
            candidates.append(candidate)
    selected, discarded = {}, []
    for candidate in sorted(candidates, key=lambda item: (item["offset"], item["access_key"])):
        cell = candidate["free_cell"]
        if cell in selected and not constrained:
            discarded.append(candidate)
        else:
            if constrained:
                selected[candidate["access_key"]] = candidate
                continue
            selected[cell] = candidate
    return {"outside": False, "footprint_cells": footprint, "selected": selected,
            "candidates": tuple(sorted(candidates, key=lambda item: item["access_key"])), "discarded": tuple(discarded),
            "query_cells": tuple(sorted(query_cells))}


def _heading(first: tuple[float, float], second: tuple[float, float]) -> tuple[float, float]:
    """Return a stable unit heading for a positive-length route segment."""
    dx, dy = second[0] - first[0], second[1] - first[1]
    length = math.hypot(dx, dy)
    if length <= 0 or not math.isfinite(length):
        raise ValueError("route heading requires two distinct points")
    return dx / length, dy / length


def _ray_distance(point: tuple[float, float], direction: tuple[float, float], blockers: Any, boundary: Any,
                  max_distance: float | None = None, index: _ClearanceIndex | None = None) -> float:
    """Measure the first positive hit on a normal ray against mass or domain boundary."""
    if index is not None and max_distance is not None:
        values, _ = _indexed_ray_hits(np.asarray([point]), np.asarray([direction]), index, max_distance)
        return min(float(values[0]), max_distance)
    if index is not None and max_distance is None:
        extent = max(boundary.bounds[2] - boundary.bounds[0], boundary.bounds[3] - boundary.bounds[1], 1.) * 4
        radius = min(.55, extent)
        # An exact first hit inside this radius cannot be superseded by any farther segment.
        while True:
            value = _ray_distance(point, direction, blockers, boundary, radius, index)
            if value < radius or radius >= extent:
                return value if value < radius else float("inf")
            radius = min(radius * 2, extent)
    extent = max_distance or max(boundary.bounds[2] - boundary.bounds[0], boundary.bounds[3] - boundary.bounds[1], 1.0) * 4.0
    end = (point[0] + direction[0] * extent, point[1] + direction[1] * extent)
    ray = LineString((point, end))
    hits = []
    domain_boundary = boundary.boundary if boundary.geom_type in {"Polygon", "MultiPolygon"} else boundary
    geometries = (index.segments[index_value] for index_value in index.tree.query(ray, predicate="intersects")) if index is not None else (blockers, domain_boundary)
    for geometry in geometries:
        intersection = ray.intersection(geometry)
        if intersection.is_empty:
            continue
        for candidate in getattr(intersection, "geoms", (intersection,)):
            if not hasattr(candidate, "coords"):
                continue
            for coordinate in candidate.coords:
                distance = math.hypot(coordinate[0] - point[0], coordinate[1] - point[1])
                hits.append(distance)
    return min(hits, default=max_distance if max_distance is not None else float("inf"))


def _clearance_rings(geometry: Any):
    """Yield polygon rings or indexed boundary segments for event partitioning."""
    for item in getattr(geometry, "geoms", (geometry,)):
        if hasattr(item, "exterior"):
            yield item.exterior
            yield from item.interiors
        elif item.geom_type in {"LineString", "LinearRing"}:
            yield item


def _clearance_at(point: tuple[float, float], tangent: tuple[float, float], blockers: Any, domain: Any,
                  max_distance: float | None = None, index: _ClearanceIndex | None = None) -> tuple[float, float, float]:
    """Return left, right and total cross-section clearance at one route position."""
    origin = Point(point)
    if blockers.covers(origin) or not domain.contains(origin):
        return 0.0, 0.0, 0.0
    left = (-tangent[1], tangent[0])
    right = (tangent[1], -tangent[0])
    left_distance = _ray_distance(point, left, blockers, domain, max_distance, index)
    right_distance = _ray_distance(point, right, blockers, domain, max_distance, index)
    return left_distance, right_distance, left_distance + right_distance


def _segment_positions(segment: LineString, blockers: Any, domain: Any) -> tuple[float, ...]:
    """Split a segment at projected polygon vertices so narrow interior bands are checked."""
    start = segment.coords[0]
    dx, dy = segment.coords[-1][0] - start[0], segment.coords[-1][1] - start[1]
    length_sq = dx * dx + dy * dy
    positions = {0.0, 1.0, 0.5}
    for geometry in (blockers, domain):
        for ring in _clearance_rings(geometry):
            for coordinate in ring.coords:
                t = ((coordinate[0] - start[0]) * dx + (coordinate[1] - start[1]) * dy) / length_sq
                if 0.0 < t < 1.0:
                    positions.add(float(t))
    events = sorted(positions)
    positions.update((first + (second - first) / 2 for first, second in zip(events, events[1:])))
    return tuple(sorted(positions))


def _edge_clearance(first: tuple[int, int], second: tuple[int, int], grid: GridDescriptor,
                    blockers: Any, domain: Any, thresholds: tuple[float, float, float],
                    max_distance: float | None = None, index: _ClearanceIndex | None = None,
                    screen_only: bool = False) -> dict | None:
    """Evaluate piecewise-affine directional clearance over a complete grid edge."""
    start, end = _center(first, grid), _center(second, grid)
    segment = LineString((start, end))
    if segment.crosses(blockers) or segment.within(blockers) or segment.touches(blockers):
        return None
    tangent = _heading(start, end)
    index = index or _build_clearance_index(blockers, domain)
    safe_radius = max(thresholds[0], thresholds[1], thresholds[2] / 2)
    if (screen_only and domain.contains(segment)
            and segment.distance(index.segments[int(index.tree.nearest(segment))]) >= safe_radius):
        return {}
    values = [(*_clearance_at(point, tangent, blockers, domain, max_distance, index), fraction * segment.length,
               tangent, None, tuple(point))
              for point, fraction in ((start, 0.0), (end, 1.0), (tuple(segment.interpolate(.5, normalized=True).coords[0]), .5))]
    seeds = tuple(values)
    if any(any(value[i] + 1e-12 < thresholds[i] for i in range(3)) for value in values):
        return None
    radius = max_distance if screen_only else max(min(value[i] for value in values) for i in range(3))
    local = _local_clearance_index(index, segment.bounds, radius)
    coordinates = local.coordinates.reshape((-1, 2))
    direction = np.asarray(end) - start
    projected = (coordinates - start) @ direction / float(direction @ direction)
    events = np.unique(np.r_[0., .5, 1., projected[(projected > 0) & (projected < 1)]])
    positions = np.unique(np.r_[events, (events[:-1] + events[1:]) / 2])
    points = np.asarray(start) + positions[:, None] * direction
    extent = max(domain.bounds[2] - domain.bounds[0], domain.bounds[3] - domain.bounds[1], 1.0) * 4
    distances, _ = _batch_clearance(points, np.tile(tangent, (len(points), 1)), local, extent)
    values.extend((left, right, left + right, float(position * segment.length), tangent, None, tuple(point))
                  for (left, right), position, point in zip(distances, positions, points))
    mask = (projected >= 0) & (projected <= 1)
    event_points = np.asarray(start) + projected[mask, None] * direction
    event_vertices = coordinates[mask]
    side = np.where((event_vertices - event_points) @ np.asarray((-tangent[1], tangent[0])) >= 0, 0, 1)
    values.extend(_vertex_event_values(event_points, np.tile(tangent, (len(event_points), 1)), event_vertices, side,
                                      projected[mask] * segment.length, local, extent))
    if not screen_only:
        chosen = [min(values, key=lambda value: value[i]) for i in range(3)]
        # Serialized minima are remeasured against the complete physical polygons.
        values = list(seeds)
        for record in chosen:
            position = record[3]
            # Reconstructing a diagonal event from its scalar distance can move
            # the origin by one ulp and lose the silhouette that generated it.
            left, right, _ = _clearance_at(record[6], tangent, blockers, domain, index=index)
            if record[5] is not None:
                side, distance = record[5]
                left, right = (min(left, distance), right) if side == 0 else (left, min(right, distance))
            values.append((left, right, left + right, position))
    limiting = min(values, key=lambda value: (value[2], value[0], value[1], value[3]))
    minimum_left = min(value[0] for value in values)
    minimum_right = min(value[1] for value in values)
    minimum_total = min(value[2] for value in values)
    epsilon = 1e-12
    if minimum_left + epsilon < thresholds[0] or minimum_right + epsilon < thresholds[1] or minimum_total + epsilon < thresholds[2]:
        return None
    if screen_only:
        return {}
    return {"min_left_m": minimum_left, "min_right_m": minimum_right, "min_total_m": minimum_total,
            "limiting_position_m": limiting[3], "limiting_left_m": limiting[0],
            "limiting_right_m": limiting[1], "limiting_total_m": limiting[2]}


def _turn_clearance(point: tuple[float, float], incoming: tuple[float, float], outgoing: tuple[float, float],
                    blockers: Any, domain: Any, thresholds: tuple[float, float, float],
                    max_distance: float | None = None, index: _ClearanceIndex | None = None,
                    screen_only: bool = False) -> dict | None:
    """Check each visibility interval, including its continuous total-width minimum."""
    a = math.atan2(incoming[1], incoming[0])
    b = math.atan2(outgoing[1], outgoing[0])
    delta = (b - a + math.pi) % (2 * math.pi) - math.pi
    index = index or _build_clearance_index(blockers, domain)
    safe_radius = max(thresholds[0], thresholds[1], thresholds[2] / 2)
    origin = Point(point)
    if (screen_only and domain.contains(origin) and not blockers.covers(origin)
            and origin.distance(index.segments[int(index.tree.nearest(origin))]) >= safe_radius):
        return {}
    values = [(*_clearance_at(point, (math.cos(a + delta * fraction), math.sin(a + delta * fraction)),
                             blockers, domain, max_distance, index), fraction,
               (math.cos(a + delta * fraction), math.sin(a + delta * fraction)))
              for fraction in (0.0, .5, 1.0)]
    seeds = tuple(values)
    if any(any(value[i] + 1e-12 < thresholds[i] for i in range(3)) for value in values):
        return None
    radius = max_distance if screen_only else max(min(value[i] for value in values) for i in range(3))
    local = _local_clearance_index(index, (*point, *point), radius)
    fractions = np.array([0., 1.])
    visible_ids = np.array([], dtype=int)
    if abs(delta) > 1e-12 and local.segments:
        # Only first-hit boundary changes can affect a minimum; occluded vertices
        # do not split visibility and otherwise create quadratic ray-query work.
        visibility = _turn_visibility_intervals(point, incoming, outgoing, local)
        all_angles = np.arctan2(local.coordinates[:, :, 1] - point[1], local.coordinates[:, :, 0] - point[0])
        spans = np.abs((all_angles[:, 1] - all_angles[:, 0] + math.pi) % (2 * math.pi) - math.pi)
        # Sub-ulp silhouettes have no representable open interval; their real
        # vertices still provide exact event candidates without widening a ray.
        collapsed = np.flatnonzero(spans <= 64 * np.finfo(float).eps)
        visible_ids = np.asarray(sorted({item[3] for item in visibility} | set(map(int, collapsed))), dtype=int)
        local = _segment_index(tuple(local.segments[item] for item in visible_ids))
        relative = local.coordinates.reshape((-1, 2)) - point
        vertex_angles = np.arctan2(relative[:, 1], relative[:, 0])
        directions = local.coordinates[:, 1] - local.coordinates[:, 0]
        segment_angles = np.arctan2(directions[:, 1], directions[:, 0])
        limits = [angle - side * math.pi / 2 for side, first, second, _ in visibility for angle in (first, second)]
        angles = np.r_[vertex_angles - math.pi / 2, vertex_angles + math.pi / 2,
                       segment_angles, segment_angles + math.pi, segment_angles - math.pi / 2, segment_angles + math.pi / 2, limits]
        raw = (angles - a) % (2 * math.pi) if delta > 0 else -((a - angles) % (2 * math.pi))
        events = raw / delta
        fractions = np.unique(np.r_[fractions, events[(events > 0) & (events < 1)]])
    midpoints = (fractions[:-1] + fractions[1:]) / 2
    samples = np.r_[fractions, midpoints]
    angles = a + delta * samples
    extent = max(domain.bounds[2] - domain.bounds[0], domain.bounds[3] - domain.bounds[1], 1.0) * 4
    tangents = np.column_stack((np.cos(angles), np.sin(angles)))
    distances, nearest = _batch_clearance(np.tile(point, (len(angles), 1)), tangents, local, extent)
    values.extend((left, right, left + right, float(fraction), tuple(tangent))
                  for (left, right), fraction, tangent in zip(distances, samples, tangents))
    if abs(delta) > 1e-12 and local.segments:
        vertex_fractions = ((vertex_angles - math.pi / 2 - a) % (2 * math.pi) / delta if delta > 0 else
                            -((a - vertex_angles + math.pi / 2) % (2 * math.pi)) / delta)
        right_fractions = ((vertex_angles + math.pi / 2 - a) % (2 * math.pi) / delta if delta > 0 else
                           -((a - vertex_angles - math.pi / 2) % (2 * math.pi)) / delta)
        vertex_fractions = np.r_[vertex_fractions, right_fractions]
        sides = np.r_[np.zeros(len(vertex_angles), dtype=int), np.ones(len(vertex_angles), dtype=int)]
        vertices = np.tile(local.coordinates.reshape((-1, 2)), (2, 1))
        mask = (vertex_fractions >= 0) & (vertex_fractions <= 1)
        vertices, sides, vertex_fractions = vertices[mask], sides[mask], vertex_fractions[mask]
        rays = vertices - point
        lengths = np.linalg.norm(rays, axis=1)
        nonzero = lengths > 0
        vertices, sides, vertex_fractions, rays, lengths = (item[nonzero] for item in (vertices, sides, vertex_fractions, rays, lengths))
        rays = rays / lengths[:, None]
        event_tangents = np.column_stack((rays[:, 1], -rays[:, 0])) * np.where(sides == 0, 1., -1.)[:, None]
        values.extend(_vertex_event_values(np.tile(point, (len(vertices), 1)), event_tangents, vertices, sides,
                                          vertex_fractions, local, extent))
    if abs(delta) > 1e-12:
        # Positive ray distances are secants on a fixed visibility interval; their sum is strictly convex.
        ids = nearest[len(fractions):]
        valid = np.all(ids >= 0, axis=1)
        if np.any(valid):
            segments = local.coordinates[ids[valid]]
            vectors = segments[:, :, 1] - segments[:, :, 0]
            normals = np.stack((-vectors[:, :, 1], vectors[:, :, 0]), axis=-1)
            constants = np.sum(normals * (segments[:, :, 0] - point), axis=-1)
            cosine = normals[:, :, 1] * (1., -1.)
            sine = -normals[:, :, 0] * (1., -1.)
            endpoints = a + delta * np.column_stack((fractions[:-1], fractions[1:]))[valid]
            low, high = np.min(endpoints, axis=1), np.max(endpoints, axis=1)

            def derivative(theta: Any) -> Any:
                """Differentiate the fixed two-segment total using one-sided interval limits."""
                denominator = cosine * np.cos(theta[:, None]) + sine * np.sin(theta[:, None])
                numerator = -cosine * np.sin(theta[:, None]) + sine * np.cos(theta[:, None])
                with np.errstate(divide="ignore", invalid="ignore"):
                    return np.sum(-constants * numerator / denominator ** 2, axis=1)

            bracket = (derivative(low) < 0) & (derivative(high) > 0)
            for _ in range(56):
                middle = (low + high) / 2
                negative = derivative(middle) < 0
                low = np.where(negative, middle, low)
                high = np.where(negative, high, middle)
            roots = ((low + high) / 2)[bracket]
            if len(roots):
                root_tangents = np.column_stack((np.cos(roots), np.sin(roots)))
                root_distances, _ = _batch_clearance(np.tile(point, (len(roots), 1)), root_tangents, local, extent)
                values.extend((left, right, left + right, float((angle - a) / delta), tuple(tangent))
                              for (left, right), angle, tangent in zip(root_distances, roots, root_tangents))
    if not screen_only:
        chosen = [min(values, key=lambda value: value[i]) for i in range(3)]
        values = list(seeds)
        for record in chosen:
            fraction = record[3]
            tangent = record[4] if len(record) > 4 else (math.cos(a + delta * fraction), math.sin(a + delta * fraction))
            left, right, _ = _clearance_at(point, tangent, blockers, domain, index=index)
            if len(record) > 5:
                side, distance = record[5]
                left, right = (min(left, distance), right) if side == 0 else (left, min(right, distance))
            values.append((left, right, left + right, fraction))
    minimum_left, minimum_right, minimum_total = (min(item[index] for item in values) for index in range(3))
    epsilon = 1e-12
    if minimum_left + epsilon < thresholds[0] or minimum_right + epsilon < thresholds[1] or minimum_total + epsilon < thresholds[2]:
        return None
    if screen_only:
        return {}
    limiting = min(values, key=lambda item: (item[2], item[0], item[1], item[3]))
    return {"min_left_m": minimum_left, "min_right_m": minimum_right, "min_total_m": minimum_total,
            "limiting_left_m": limiting[0], "limiting_right_m": limiting[1], "limiting_total_m": limiting[2],
            "limiting_angle_fraction": limiting[3]}


def _support_envelope(intervals: list, coordinate: Any) -> tuple:
    """Recover the first noded boundary on each open event interval."""
    events = {}
    for first, second, segment in intervals:
        if first < second:
            events.setdefault(first, [[], []])[0].append(segment)
            events.setdefault(second, [[], []])[1].append(segment)
    positions, active, envelope = sorted(events), [], []
    for first, second in pairwise(positions):
        additions, removals = events[first]
        for segment in removals:
            active.remove(segment)
        middle = first + (second - first) / 2
        # Noding makes the radial order invariant between vertex events. New
        # segments are inserted at an interior position, away from shared ends.
        for segment in additions:
            distance = coordinate(segment, middle)
            low, high = 0, len(active)
            while low < high:
                split = (low + high) // 2
                if (coordinate(active[split], middle), active[split]) < (distance, segment):
                    low = split + 1
                else:
                    high = split
            active.insert(low, segment)
        if not active:
            continue
        segment = active[0]
        if envelope and envelope[-1][2] == segment and envelope[-1][1] == first:
            envelope[-1] = envelope[-1][0], second, segment
        else:
            envelope.append((first, second, segment))
    return tuple(envelope)


def _side_sweep_cells(geometry: Any, grid: GridDescriptor) -> tuple:
    """Map positive swept area, or a degenerate ray's length, to retained cells."""
    if geometry.is_empty:
        return ()
    minimum_x, minimum_y, maximum_x, maximum_y = geometry.bounds
    first_row = max(0, math.floor((minimum_y - grid.origin[1]) / grid.spacing) - 1)
    last_row = min(grid.n_rows - 1, math.floor((maximum_y - grid.origin[1]) / grid.spacing))
    first_col = max(0, math.floor((minimum_x - grid.origin[0]) / grid.spacing) - 1)
    last_col = min(grid.n_cols - 1, math.floor((maximum_x - grid.origin[0]) / grid.spacing))
    cells = tuple((row, col) for row in range(first_row, last_row + 1)
                  for col in range(first_col, last_col + 1))
    if not cells:
        return ()
    polygons = np.asarray([_cell_polygon(cell, grid) for cell in cells], dtype=object)
    # A terminal point contributes neither area nor length. For a ray exactly
    # on a lattice boundary, both adjoining cells provide positive-length support.
    # Interior intersection dimension two tests positive area without constructing
    # thousands of overlays or discarding tiny parts through overlay cancellation.
    positive = (shapely.relate_pattern(geometry, polygons, "2********") if geometry.area > 0
                else shapely.length(shapely.intersection(polygons, geometry)) > 0)
    return tuple(cell for cell, included in zip(cells, positive) if included)


def _edge_side_sweep(first: tuple, second: tuple, context: Mapping) -> Any:
    """Build the full normal sweep from affine first-hit interval limits."""
    grid, index = context["grid"], context["index"]
    start, end = np.asarray(_center(first, grid)), np.asarray(_center(second, grid))
    tangent = (end - start) / np.linalg.norm(end - start)
    normal = np.asarray((-tangent[1], tangent[0]))
    relative = index.coordinates - start
    longitudinal, lateral = relative @ tangent, relative @ normal
    length = float(np.linalg.norm(end - start))
    pieces = []
    for side in (1., -1.):
        intervals = []
        for segment in np.flatnonzero(np.max(longitudinal, axis=1) > 0):
            low, high = sorted(longitudinal[segment])
            low, high = max(0., float(low)), min(length, float(high))
            if low >= high:
                continue
            middle = low + (high - low) / 2
            delta = longitudinal[segment, 1] - longitudinal[segment, 0]
            distance = lateral[segment, 0] + (middle - longitudinal[segment, 0]) / delta * (
                lateral[segment, 1] - lateral[segment, 0])
            if side * distance > 0:
                intervals.append((low, high, int(segment)))

        def distance_at(segment: int, position: float) -> float:
            """Interpolate the signed normal hit on one fixed boundary segment."""
            fraction = (position - longitudinal[segment, 0]) / (longitudinal[segment, 1] - longitudinal[segment, 0])
            return side * float(lateral[segment, 0] + fraction * (lateral[segment, 1] - lateral[segment, 0]))

        for low, high, segment in _support_envelope(intervals, distance_at):
            a, b = start + low * tangent, start + high * tangent
            pieces.append(Polygon((a, b, b + side * distance_at(segment, high) * normal,
                                   a + side * distance_at(segment, low) * normal)))
    return unary_union(pieces)


def _turn_visibility_intervals(point: tuple, incoming: tuple, outgoing: tuple, index: _ClearanceIndex) -> tuple:
    """Return (side, normal-angle start, end, first-hit segment ID) intervals.

    Angles always increase and use the complete noded boundary index. A zero
    turn has no positive angular interval and returns an empty tuple.
    """
    a, b = math.atan2(incoming[1], incoming[0]), math.atan2(outgoing[1], outgoing[0])
    delta = (b - a + math.pi) % (2 * math.pi) - math.pi
    if delta == 0:
        return ()
    relative = index.coordinates - point
    vectors = relative[:, 1] - relative[:, 0]
    constants = relative[:, 0, 0] * vectors[:, 1] - relative[:, 0, 1] * vectors[:, 0]
    angles = np.arctan2(relative[:, :, 1], relative[:, :, 0])
    span = (angles[:, 1] - angles[:, 0]) % (2 * math.pi)
    starts = np.where(span <= math.pi, angles[:, 0], angles[:, 1])
    spans = np.minimum(span, 2 * math.pi - span)
    result = []
    for side in (1., -1.):
        low, high = sorted((a + side * math.pi / 2, a + delta + side * math.pi / 2))
        first = (starts - low) % (2 * math.pi) + low
        intervals = []
        for shift in (0., -2 * math.pi):
            begin = np.maximum(low, first + shift)
            end = np.minimum(high, first + spans + shift)
            intervals.extend((float(begin[segment]), float(end[segment]), int(segment))
                             for segment in np.flatnonzero(begin < end))

        def distance_at(segment: int, angle: float) -> float:
            """Order active noded segments by their positive radial intersection."""
            direction = math.cos(angle), math.sin(angle)
            denominator = direction[0] * vectors[segment, 1] - direction[1] * vectors[segment, 0]
            return float(constants[segment] / denominator)

        result.extend((int(side), begin, end, segment)
                      for begin, end, segment in _support_envelope(intervals, distance_at))
    return tuple(result)


def _turn_side_sweep(cell: tuple, incoming: tuple, outgoing: tuple, context: Mapping) -> Any:
    """Build each rotating-normal visibility fan to the full first physical hit."""
    point = np.asarray(_center(cell, context["grid"]))
    index, domain = context["index"], context["domain"]
    a, b = math.atan2(incoming[1], incoming[0]), math.atan2(outgoing[1], outgoing[0])
    delta = (b - a + math.pi) % (2 * math.pi) - math.pi
    if delta == 0:
        normal = np.asarray((-incoming[1], incoming[0]))
        extent = max(domain.bounds[2] - domain.bounds[0], domain.bounds[3] - domain.bounds[1], 1.) * 4
        endpoints = []
        for side in (1., -1.):
            ray = LineString((point, point + side * normal * extent))
            candidates = index.tree.query(ray, predicate="intersects")
            hits = shapely.intersection(ray, np.asarray(index.segments, dtype=object)[candidates])
            distance = float(np.min(shapely.distance(Point(point), hits)))
            endpoints.append(point + side * normal * distance)
        return LineString(endpoints)
    relative = index.coordinates - point
    vectors = relative[:, 1] - relative[:, 0]
    constants = relative[:, 0, 0] * vectors[:, 1] - relative[:, 0, 1] * vectors[:, 0]
    pieces = []
    for _, begin, end, segment in _turn_visibility_intervals(point, incoming, outgoing, index):
        directions = np.asarray(((math.cos(begin), math.sin(begin)), (math.cos(end), math.sin(end))))
        denominator = directions[:, 0] * vectors[segment, 1] - directions[:, 1] * vectors[segment, 0]
        distances = constants[segment] / denominator
        hits = point + distances[:, None] * directions
        pieces.append(Polygon((point, hits[0], hits[1])))
    return unary_union(pieces)


def _clearance_side_support(context: dict, first: tuple, second: tuple, incoming: tuple | None = None) -> tuple:
    """Cache complete side dependencies separately from capped feasibility screens."""
    if incoming is None:
        key = tuple(sorted((first, second)))
        cache = context["edge_side_support"]
        if key not in cache:
            cache[key] = _side_sweep_cells(_edge_side_sweep(first, second, context), context["grid"])
    else:
        heading = _heading(_center(first, context["grid"]), _center(second, context["grid"]))
        key = first, tuple(sorted((incoming, heading)))
        cache = context["turn_side_support"]
        if key not in cache:
            cache[key] = _side_sweep_cells(_turn_side_sweep(first, incoming, heading, context), context["grid"])
    return cache[key]


def _constrained_graphs(bundle: GroupDistanceInput, domain: Any, samples: Mapping, base_graphs: tuple) -> tuple:
    """Expand the retained graph into heading states when directional policy is enabled."""
    thresholds = _clearance_thresholds(bundle.clearance_policy)
    if thresholds is None:
        return base_graphs
    blockers = unary_union([_shape(record.get("geometry_components")) for record in bundle.physical_occupancy
                            if record.get("geometry_components")])
    clearance_index = _build_clearance_index(blockers, domain)
    screening_distance = max(thresholds)
    observed_base, optimistic_base, frontier = base_graphs
    observed, optimistic = nx.DiGraph(), nx.DiGraph()
    # Geometry and policy are fixed for this calculation. Reuse exact witnesses
    # across the two support graphs, including failed geometric checks.
    edge_clearances, turn_clearances = {}, {}
    # Outside cells cannot support a positive interior sweep. Only genuinely
    # established interior samples permit deferring side enumeration to output.
    defer_side_support = all(sample["status"] == "established" or (
        sample["status"] == "outside" and _cell_polygon(cell, bundle.grid).intersection(domain).area == 0)
        for cell, sample in samples.items())
    witness_context = {"grid": bundle.grid, "blockers": blockers, "domain": domain, "thresholds": thresholds, "index": clearance_index,
                       "edge_witnesses": {}, "turn_witnesses": {}, "samples": samples,
                       "edge_side_support": {}, "turn_side_support": {}}
    for base in (observed_base, optimistic_base):
        target = observed if base is observed_base else optimistic
        target.graph["_clearance_context"] = witness_context
        directed = []
        for first, second, data in base.edges(data=True):
            for start, end in ((first, second), (second, first)):
                edge_key = start, end
                if edge_key not in edge_clearances:
                    edge_clearances[edge_key] = _edge_clearance(start, end, bundle.grid, blockers, domain, thresholds,
                                                               screening_distance, clearance_index, True)
                clearance = edge_clearances[edge_key]
                if clearance is None:
                    continue
                
                heading = _heading(_center(start, bundle.grid), _center(end, bundle.grid))
                sides = () if defer_side_support else _clearance_side_support(witness_context, start, end)
                if sides and frontier.has_edge(start, end):
                    metadata = frontier[start][end]
                    metadata["clearance_side_cell_keys"] = tuple(sorted(set(metadata.get("clearance_side_cell_keys", ())) | set(sides)))
                allowed = {"established", "conditional"} | ({"unknown"} if target is optimistic else set())
                if any(samples[cell]["status"] not in allowed for cell in sides):
                    continue
                clearance = {**clearance, "physical_witness_refs": tuple(record.get("id") for record in bundle.physical_occupancy if record.get("id")),
                             "domain_witness_ref": bundle.grid.domain_fingerprint or "analysis-domain",
                             "side_sample_cell_keys": sides}
                directed.append((start, end, heading, {**data, "clearance": clearance, "heading": heading,
                                                       "edge_support_version": CLEARANCE_EDGE_SUPPORT_VERSION,
                                                       "from_cell": start, "to_cell": end}))
        # Shared-edge accesses can supply a heading absent from every viable move.
        headings_by_cell = {cell: {(1., 0.), (-1., 0.), (0., 1.), (0., -1.)} for cell in base}
        for start, end, heading, data in directed:
            headings_by_cell.setdefault(start, set()).add(heading)
            headings_by_cell.setdefault(end, set()).add(heading)
        for cell, headings in headings_by_cell.items():
            target.add_nodes_from((cell, heading) for heading in headings)
        for start, end, heading, data in directed:
            # A source access seeds the outgoing heading; later states pay for every turn.
            for incoming in sorted(headings_by_cell.get(start, ()), key=repr):
                turn_key = start, incoming, heading
                if turn_key not in turn_clearances:
                    turn_clearances[turn_key] = _turn_clearance(_center(start, bundle.grid), incoming, heading, blockers, domain, thresholds,
                                                               screening_distance, clearance_index, True)
                turn = turn_clearances[turn_key]
                if turn is None:
                    continue
                sides = () if defer_side_support else _clearance_side_support(witness_context, start, end, incoming)
                if sides and start in frontier:
                    metadata = frontier.nodes[start]
                    metadata["clearance_side_cell_keys"] = tuple(sorted(set(metadata.get("clearance_side_cell_keys", ())) | set(sides)))
                if any(samples[cell]["status"] not in allowed for cell in sides):
                    continue
                turn = {**turn,
                        "physical_witness_refs": tuple(record.get("id") for record in bundle.physical_occupancy if record.get("id")),
                        "domain_witness_ref": bundle.grid.domain_fingerprint or "analysis-domain",
                        "side_sample_cell_keys": sides}
                target.add_edge((start, incoming), (end, heading), **{**data, "turn": turn})
    return (observed, optimistic, frontier)


def _materialize_clearance(graph: nx.Graph, first: Any, second: Any) -> dict:
    """Resolve exact uncapped witnesses only for selected route geometry."""
    data = graph[first][second]
    context = graph.graph.get("_clearance_context")
    if context is None:
        return {**data, "from": first, "to": second}
    edge_key = data["from_cell"], data["to_cell"]
    edges, turns = context["edge_witnesses"], context["turn_witnesses"]
    if edge_key not in edges:
        edges[edge_key] = _edge_clearance(*edge_key, context["grid"], context["blockers"], context["domain"], context["thresholds"], index=context["index"])
    turn_key = data["from_cell"], first[1], data["heading"]
    if turn_key not in turns:
        turns[turn_key] = _turn_clearance(_center(data["from_cell"], context["grid"]), first[1], data["heading"],
                                          context["blockers"], context["domain"], context["thresholds"], index=context["index"])
    if edges[edge_key] is None or turns[turn_key] is None:
        raise ArithmeticError("selected constrained route failed its exact clearance recheck")
    samples = context["samples"]
    edge_sides = _clearance_side_support(context, *edge_key)
    turn_sides = _clearance_side_support(context, *edge_key, first[1])

    def support_record(keys: tuple) -> dict:
        """Bind exact side geometry to the immutable query records it depends on."""
        return {"side_sample_cell_keys": keys,
                "side_sample_query_refs": tuple(samples[key]["query_ref"] for key in keys if key in samples),
                "side_sample_statuses": tuple(samples[key]["status"] for key in keys if key in samples)}

    # Capped feasibility values are private and never enter retained witnesses.
    return {**data, "from": first, "to": second,
            "clearance": {**data["clearance"], **edges[edge_key], **support_record(edge_sides)},
            "turn": {**data["turn"], **turns[turn_key], **support_record(turn_sides)}}


def _state_accesses(accesses: Mapping, target: bool = False) -> dict:
    """Lift cell access records into heading states for constrained searches."""
    result = {}
    for key, access in accesses.items():
        cell = access.get("free_cell", key)
        heading = access.get("target_heading" if target else "heading")
        if heading is not None:
            result[(cell, tuple(heading))] = access
    return result


def _state_cell(node: Any) -> tuple[int, int]:
    """Read the lattice cell from either a legacy cell node or constrained state."""
    return node[0] if isinstance(node, tuple) and len(node) == 2 and isinstance(node[0], tuple) else node


def _recover_source(graph: nx.Graph, accesses: Mapping, samples: Mapping, optimistic: bool) -> tuple:
    """Recover deterministic representatives from exact NetworkX predecessor labels."""
    # A constrained source and target can share one free cell; retain its
    # heading state even when that cell has no positive-length graph edge.
    if graph.is_directed():
        # Access-only states obey the same occupancy gate as ordinary route centers.
        accesses = {state: access for state, access in accesses.items()
                    if (samples[_state_cell(state)]["status"] in {"established", "conditional"}
                        and samples[_state_cell(state)]["value"] is False)
                    or optimistic and samples[_state_cell(state)]["status"] == "unknown"}
        graph.add_nodes_from(cell for cell in accesses if cell not in graph)
    seeds = {cell: access for cell, access in accesses.items() if cell in graph}
    if not seeds:
        return {}, {}, {}
    graph.add_node(_ROOT)
    for cell in sorted(seeds):
        graph.add_edge(_ROOT, cell, weight=seeds[cell]["offset"])
    try:
        predecessors, distances = nx.dijkstra_predecessor_and_distance(graph, _ROOT, weight="weight")
        best, any_unknown = {}, {}
        for cell in sorted((node for node in distances if node != _ROOT), key=lambda node: (distances[node], node)):
            if not math.isfinite(distances[cell]):
                raise ArithmeticError("non-finite backend distance label")
            for neighbor, edge in graph[cell].items():
                if neighbor != _ROOT and not distances[cell] + edge["weight"] > distances[cell]:
                    raise ArithmeticError("physical edge does not strictly increase a binary64 label")
            choices, unknown_alternatives = [], []
            for parent in predecessors[cell]:
                if distances[parent] + graph[parent][cell]["weight"] != distances[cell]:
                    continue
                if parent == _ROOT:
                    previous = (0, 0, seeds[cell]["access_key"], ())
                    unknown_alternatives.append(False)
                    guards = ()
                    sides = ()
                else:
                    if distances[parent] >= distances[cell] or parent not in best:
                        raise ArithmeticError("tight physical predecessor is not an increasing DAG")
                    previous = best[parent]
                    transition = graph[parent][cell]
                    guards = transition.get("guard_cell_keys", ())
                    sides = tuple(sorted(set(transition.get("clearance", {}).get("side_sample_cell_keys", ())) |
                                         set(transition.get("turn", {}).get("side_sample_cell_keys", ()))))
                    unknown_alternatives.append(any_unknown[parent] or any(samples[node]["status"] == "unknown" for node in (*guards, *sides)))
                unknown, conditional, source, path = previous
                # Additive occurrences preserve optimal substructure when a flank repeats.
                support = (_state_cell(cell), *guards,
                           *tuple(node for node in sides if node not in {_state_cell(cell), *guards}))
                choices.append((unknown + sum(samples[node]["status"] == "unknown" for node in support),
                                conditional + sum(samples[node]["status"] == "conditional" for node in support), source, path + (cell,)))
            if not choices:
                raise ArithmeticError("backend label has no exactly replayable predecessor")
            best[cell] = min(choices, key=lambda label: label if optimistic else label[1:])
            any_unknown[cell] = samples[_state_cell(cell)]["status"] == "unknown" or any(unknown_alternatives)
        return distances, best, any_unknown
    finally:
        graph.remove_node(_ROOT)


def _arithmetic(source_offset: float, weights: tuple, target_offset: float, label: float) -> dict:
    """Verify exact backend replay and bound the explicit regrouping residual."""
    replay, route_sum = source_offset, 0.0
    for weight in weights:
        replay += weight
        route_sum += weight
    replay += target_offset
    recomposed = (source_offset + route_sum) + target_offset
    residual = label - recomposed
    k_eps = (len(weights) + 3) * 2.0 ** -52
    if k_eps >= 1:
        raise ArithmeticError("binary64 rounding bound is undefined")
    bound = 2 * k_eps / (1 - k_eps) * math.fsum((abs(source_offset), *(abs(weight) for weight in weights), abs(target_offset)))
    if not all(math.isfinite(value) for value in (label, replay, recomposed, residual, bound)) or replay != label or abs(residual) > bound:
        raise ArithmeticError("backend route replay or binary64 residual contract failed")
    return {"source_offset": source_offset, "route_edge_sum": route_sum, "target_offset": target_offset,
            "backend_hybrid_label": label, "canonical_recomposed_sum": recomposed,
            "residual": residual, "residual_ulp": residual / math.ulp(label), "rounding_bound": bound,
            "backend_replay": replay, "arithmetic_version": ARITHMETIC_VERSION}


def _target_route(graph: nx.Graph, target_accesses: Mapping, source_accesses: Mapping,
                  distances: Mapping, best: Mapping, any_unknown: Mapping, samples: Mapping,
                  optimistic: bool) -> dict | None:
    """Select one target candidate using the complete frozen binary64 ordering."""
    candidates = []
    for cell, target in sorted(target_accesses.items()):
        if cell in best:
            unknown, conditional, source_key, path = best[cell]
            label = distances[cell] + target["offset"]
            key = ((label, unknown, conditional, source_key, path, target["access_key"]) if optimistic else
                   (label, conditional, source_key, path, target["access_key"]))
            candidates.append((key, cell, target))
    if not candidates:
        return None
    key, cell, target = min(candidates, key=lambda item: item[0])
    unknown, conditional, source_key, path = best[cell]
    source = source_accesses[path[0]]
    edges = tuple(_materialize_clearance(graph, a, b) for a, b in pairwise(path))
    guard_occurrences = tuple(guard for edge in edges for guard in edge.get("guard_cell_keys", ()))
    guards = tuple(sorted(set(guard_occurrences)))
    cell_path = tuple(_state_cell(node) for node in path)
    side_cells = {cell for edge in edges for record in (edge.get("clearance", {}), edge.get("turn", {}))
                  for cell in record.get("side_sample_cell_keys", ())}
    support = tuple(sorted(set(cell_path) | set(guards) | side_cells))
    arithmetic = _arithmetic(source["offset"], tuple(edge["weight"] for edge in edges), target["offset"], key[0])
    clearance_records = tuple(edge["clearance"] for edge in edges if edge.get("clearance") is not None)
    clearance = None
    if clearance_records:
        turn_records = tuple(edge["turn"] for edge in edges if edge.get("turn") is not None)
        # Turns are part of the same route constraint and may be narrower than either adjacent edge.
        clearance_candidates = [(record, i, "edge") for i, record in enumerate(clearance_records)]
        clearance_candidates.extend((edge["turn"], i, "turn") for i, edge in enumerate(edges) if edge.get("turn") is not None)
        limiting, limiting_index, limiting_kind = min(clearance_candidates, key=lambda item: (
            item[0]["min_total_m"], item[0]["min_left_m"], item[0]["min_right_m"], item[1], item[2]))
        records = clearance_records + turn_records
        clearance = {"min_left_m": min(record["min_left_m"] for record in records),
                     "min_right_m": min(record["min_right_m"] for record in records),
                     "min_total_m": min(record["min_total_m"] for record in records),
                     "limiting_segment_index": limiting_index, "limiting_kind": limiting_kind,
                     "limiting_position_m": limiting.get("limiting_position_m", 0.0),
                     "limiting_angle_fraction": limiting.get("limiting_angle_fraction"),
                     "limiting_left_m": limiting["limiting_left_m"],
                     "limiting_right_m": limiting["limiting_right_m"],
                     "limiting_total_m": limiting["limiting_total_m"],
                     "edge_witnesses": clearance_records,
                     "turn_witnesses": turn_records,
                     "support_cell_keys": support,
                     "support_query_refs": tuple(samples[node]["query_ref"] for node in support),
                     "support_statuses": tuple(samples[node]["status"] for node in support)}
    route = {"value": key[0], "cell_keys": cell_path, "points": tuple(samples[_state_cell(node)]["center"] for node in path),
            "edges": edges, "source_access": source, "target_access": target,
            "conditional_cell_count": sum(samples[_state_cell(node)]["status"] == "conditional" for node in path),
            "unknown_cell_count": sum(samples[_state_cell(node)]["status"] == "unknown" for node in path),
            "conditional_support_occurrence_count": conditional, "unknown_support_occurrence_count": unknown,
            "conditional_guard_occurrence_count": sum(samples[node]["status"] == "conditional" for node in guard_occurrences),
            "unknown_guard_occurrence_count": sum(samples[node]["status"] == "unknown" for node in guard_occurrences),
            "guard_cell_keys": guards,
            "guard_query_refs": tuple(samples[node]["query_ref"] for node in guards),
            "support_cell_keys": support, "support_query_refs": tuple(samples[node]["query_ref"] for node in support),
            "conditional_support_cell_count": sum(samples[node]["status"] == "conditional" for node in support),
            "unknown_support_cells": tuple(node for node in support if samples[node]["status"] == "unknown"),
            "cells": tuple(samples[_state_cell(node)] for node in path), "arithmetic": arithmetic,
            "unknown_cells": tuple(_state_cell(node) for node in path if samples[_state_cell(node)]["status"] == "unknown"),
            "has_unknown_tie": any(any_unknown[end] for candidate, end, _ in candidates if candidate[0] == key[0]),
            }
    if graph.is_directed():
        route["state_keys"] = path
        route["clearance"] = clearance
    return route


def _failure_cells(first: dict, second: dict, component_failures: Mapping, samples: Mapping) -> tuple:
    """Limit failed queries to endpoint queries and their connected search frontier."""
    relevant = set(first["query_cells"]) | set(second["query_cells"])
    for access in (first, second):
        for key, candidate in access["selected"].items():
            cell = candidate.get("free_cell", key)
            relevant.update(component_failures.get(cell, ()))
    return tuple(samples[cell] for cell in sorted(relevant) if samples[cell]["status"] in {"invalid", "not_available"})


def _component_failure_cells(frontier: nx.Graph, samples: Mapping) -> dict:
    """Include flank and side failures without connecting their cells as routes."""
    failures = {}
    for component in nx.connected_components(frontier):
        support = set(component)
        support.update(guard for cell in component for edge in frontier[cell].values() for guard in edge.get("guard_cell_keys", ()))
        support.update(side for cell in component for side in frontier.nodes[cell].get("clearance_side_cell_keys", ()))
        support.update(side for cell in component for edge in frontier[cell].values() for side in edge.get("clearance_side_cell_keys", ()))
        failed = tuple(sorted(cell for cell in support if samples[cell]["status"] in {"invalid", "not_available"}))
        failures.update((cell, failed) for cell in component)
    return failures


def calculate_group_pair_distances(input_bundle: GroupDistanceInput, *, include_euclidean: bool = True) -> GroupDistanceResult:
    """Calculate every unordered pair, batching each graph by source group."""
    if not isinstance(input_bundle, GroupDistanceInput):
        raise TypeError("input_bundle must be a GroupDistanceInput")
    bundle = input_bundle
    if not all(isinstance(group, GroupProjection) and isinstance(group.group_id, str) and group.group_id for group in bundle.groups):
        raise ValueError("groups require nonempty identities and GroupProjection records")
    groups = tuple(sorted(bundle.groups, key=lambda group: group.group_id))
    if len({group.group_id for group in groups}) != len(groups):
        raise ValueError("group identities must be unique")
    started, owns_trace = time.perf_counter(), not tracemalloc.is_tracing()
    if owns_trace:
        tracemalloc.start()
    try:
        return _calculate(bundle, groups, started, include_euclidean=include_euclidean)
    finally:
        if owns_trace:
            tracemalloc.stop()


def _calculate(bundle: GroupDistanceInput, groups: tuple, started: float, *, include_euclidean: bool = True) -> GroupDistanceResult:
    """Keep one source search state alive at a time and assemble typed pair output."""
    try:
        fingerprints = group_distance_input_fingerprints(bundle)
    except (TypeError, ValueError) as exc:
        # Malformed metadata must still reach complete pair output and independent centroid evaluation.
        fingerprints, global_status, global_explanation, domain = {}, "invalid", str(exc), None
    else:
        global_status, global_explanation, domain = _validate_handoff(bundle, fingerprints)
    geometry = {group.group_id: _group_geometry(group) for group in groups}
    pairs = tuple(combinations((group.group_id for group in groups), 2))
    samples, access, routes, graph_stats, search_failures = {}, {}, {}, {}, {}
    graphs, component_failures = None, {}
    if global_status is None:
        try:
            samples, observed, optimistic, frontier = _graphs(bundle, domain)
            graphs = (observed, optimistic, frontier)
            if samples and all(sample["status"] == "invalid" for sample in samples.values()):
                global_status, global_explanation = "invalid", "the frozen occupancy field rejects every query"
            # Component failure membership is shared across pairs; it never turns failures into route nodes.
            component_failures = _component_failure_cells(frontier, samples)
            for group in groups:
                if geometry[group.group_id]["status"] == "computed":
                    access[group.group_id] = _accesses(group, geometry[group.group_id], domain, bundle.grid, samples, frontier,
                                                        bundle.clearance_policy is not None)
            for mode, graph in (("observed", observed), ("optimistic", optimistic)):
                runs = 0
                constrained = bundle.clearance_policy is not None
                for index, source in enumerate(groups[:-1]):
                    if source.group_id not in access or access[source.group_id]["outside"]:
                        continue
                    try:
                        source_selected = (_state_accesses(access[source.group_id]["selected"]) if constrained
                                           else access[source.group_id]["selected"])
                        if any(cell in graph for cell in source_selected):
                            runs += 1
                        distances, best, unknown = _recover_source(graph, source_selected, samples, mode == "optimistic")
                        for target in groups[index + 1:]:
                            if target.group_id in access and not access[target.group_id]["outside"]:
                                target_selected = (_state_accesses(access[target.group_id]["selected"], target=True)
                                                   if constrained else access[target.group_id]["selected"])
                                routes.setdefault((source.group_id, target.group_id), {})[mode] = _target_route(
                                    graph, target_selected, source_selected,
                                    distances, best, unknown, samples, mode == "optimistic")
                        del distances, best, unknown
                    except ArithmeticError as exc:
                        search_failures[(source.group_id, mode)] = str(exc)
                graph_stats[mode] = {"nodes": graph.number_of_nodes(), "edges": graph.number_of_edges(), "source_runs": runs}
        except (TypeError, ValueError, KeyError) as exc:
            global_status, global_explanation = "invalid", str(exc)
    observations, pair_index = [], []
    pair_source = _pair_source(bundle)
    # Pair lineage reads only its endpoints, never the entire group roster.
    source_refs = {group.group_id: group.source_refs for group in groups}
    for ids in pairs:
        first, second = (geometry[identity] for identity in ids)
        audits = {identity: geometry[identity].get("audit", {"status": geometry[identity]["status"], "explanation": geometry[identity].get("explanation", "")}) for identity in ids}
        endpoint_statuses = {first["status"], second["status"]}
        endpoint_status = "invalid" if "invalid" in endpoint_statuses else "not_available" if "not_available" in endpoint_statuses else None
        # Route-only misses reuse geometry for endpoint offsets without measuring the independent channel.
        euclidean = _euclidean_reading(first, second) if include_euclidean else None
        selected, lower, failures, explanation = None, None, (), global_explanation
        status = "invalid" if "invalid" in {global_status, endpoint_status} else global_status or endpoint_status
        if status is None:
            a, b = (access[identity] for identity in ids)
            failures = _failure_cells(a, b, component_failures, samples)
            failure_statuses = {sample["status"] for sample in failures}
            numerical = [reason for (source, mode), reason in search_failures.items() if source == ids[0]]
            if "invalid" in failure_statuses or numerical:
                status, explanation = "invalid", "; ".join(numerical) or "invalid occupancy query in pair dependency frontier"
            elif "not_available" in failure_statuses:
                status, explanation = "not_available", "unavailable occupancy query in pair dependency frontier"
            elif a["outside"] or b["outside"]:
                status, explanation = "outside", "group footprint has no positive-area domain intersection"
            else:
                selected = routes.get(ids, {}).get("observed")
                lower = routes.get(ids, {}).get("optimistic")
                if selected is not None:
                    tau = max(math.ulp(selected["value"]), math.ulp(lower["value"]) if lower else 0, math.ulp(bundle.grid.spacing))
                    status = "partial" if selected["conditional_support_cell_count"] or lower and selected["value"] - lower["value"] > tau else "computed"
                else:
                    status = "unknown" if lower is not None else "unreachable"
                    if status == "unreachable" and bundle.clearance_policy is not None:
                        explanation = "no route in the retained grid satisfies the directional-clearance model"
        hybrid = {"status": status, "value": selected["value"] if selected else None, "units": "m", "reason": explanation,
                  "optimistic_lower_bound": lower["value"] if lower else None, "discrete_approximation": True,
                  "conditional_cell_count": selected["conditional_cell_count"] if selected else None,
                  "unknown_cell_count": lower["unknown_cell_count"] if lower else None,
                  "conditional_support_occurrence_count": selected["conditional_support_occurrence_count"] if selected else None,
                  "unknown_support_occurrence_count": lower["unknown_support_occurrence_count"] if lower else None,
                  "conditional_support_cell_count": selected["conditional_support_cell_count"] if selected else None,
                  "unknown_support_cell_count": len(lower["unknown_support_cells"]) if lower else None,
                  "arithmetic": selected["arithmetic"] if selected else None,
                  "tie_uncertainty": bool(selected and lower and lower["has_unknown_tie"] and abs(selected["value"] - lower["value"]) <= max(math.ulp(selected["value"]), math.ulp(lower["value"]), math.ulp(bundle.grid.spacing)))}
        if bundle.clearance_policy is not None:
            hybrid["clearance_policy"] = bundle.clearance_policy
            hybrid["clearance"] = selected.get("clearance") if selected else None
        if selected:
            hybrid.update(source_centroid_to_access_offset=selected["arithmetic"]["source_offset"],
                          free_space_route_distance=selected["arithmetic"]["route_edge_sum"], target_access_to_centroid_offset=selected["arithmetic"]["target_offset"])
            selected = {**selected, "source_centroid": audits[ids[0]]["centroid"], "target_centroid": audits[ids[1]]["centroid"]}
        pair_id = _pair_id(ids, pair_source)
        lineage = {"group_source_refs": {identity: source_refs[identity] for identity in ids},
                   "failed_queries": failures,
                   "observed_query_refs": selected["support_query_refs"] if selected else (),
                   "optimistic_lower_bound": lower,
                   "access_audit": {identity: {name: access[identity][name] for name in ("footprint_cells", "candidates", "discarded")} for identity in ids if identity in access}}
        observations.append(GroupPairDistanceObservation(pair_id, ids, euclidean, hybrid, audits, selected, lineage, fingerprints))
        pair_index.append({"pair_id": pair_id, "group_ids": ids, "observation_index": len(observations) - 1})
    _, peak = tracemalloc.get_traced_memory()
    constrained = bundle.clearance_policy is not None
    manifest = {"algorithm_version": CLEARANCE_ALGORITHM_VERSION if constrained else ALGORITHM_VERSION,
                "schema_version": CLEARANCE_SCHEMA_VERSION if constrained else SCHEMA_VERSION,
                "edge_support_version": CLEARANCE_EDGE_SUPPORT_VERSION if constrained else EDGE_SUPPORT_VERSION,
                "arithmetic_version": ARITHMETIC_VERSION, "source_identity": bundle.source_identity,
                "analysis_plane": bundle.analysis_plane, "domain": bundle.domain, "grid": bundle.grid,
                "query": bundle.query, "query_context": bundle.query_context, "origin_offset": bundle.origin_offset, "units": "m", "group_ids": tuple(group.group_id for group in groups),
                "expected_pair_ids": tuple(item["pair_id"] for item in pair_index), "expected_pair_count": len(pairs),
                "dependency_fingerprints": fingerprints, "cell_samples": tuple(samples[cell] for cell in sorted(samples)),
                "python_version": platform.python_version(), "networkx_version": nx.__version__}
    if constrained:
        manifest["clearance_policy_version"] = CLEARANCE_POLICY_VERSION
        manifest["clearance_policy"] = bundle.clearance_policy
    if bundle.free_space_samples is not None:
        manifest["free_space_result"] = {key: bundle.free_space_samples[key] for key in
            ("result_ref", "freshness", "identity", "backend_versions", "content_cache", "calculation_provenance",
             "source_ids", "support_context")}
    diagnostics = {"global_status": global_status, "global_explanation": global_explanation,
                   "graphs": graph_stats, "source_batched": True, "second_dijkstra": False,
                   "runtime_s": time.perf_counter() - started, "tracemalloc_peak_bytes": peak,
                   "numerical_contract_failures": tuple({"source_group_id": key[0], "mode": key[1], "explanation": reason} for key, reason in sorted(search_failures.items())),
                   "observed_statuses": tuple(sorted({item.centroid_free_space_hybrid["status"] for item in observations}))}
    return GroupDistanceResult(tuple(observations), pair_index, manifest, diagnostics)
