"""Build a finite ordinal-bay atlas from retained scene Grid observations."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from copy import deepcopy
from itertools import combinations, product
import math

import numpy as np
from shapely.errors import GEOSException
from shapely.geometry import LineString, Point, Polygon, shape

from .field_core import fingerprint_evidence_dependency
from .geometry_views import _project_to_plane
from .group_distance import _ordered
from .scene_contract import AnalysisPlane


ALGORITHM_VERSION = "grid-position-atlas/1"
SCHEMA_VERSION = "grid-position-atlas/v1"
RESIDUAL_POLICY = {
    "version": "grid-position-atlas-binary64-residual-admission/1",
    "absolute_m": 1e-9, "relative": 1e-12, "affine_absolute": 1e-10,
    "changes_coordinates": False, "support": "exact_closed_finite_polygons",
}
TRIANGLES = ((0, 1, 2), (0, 2, 3))
FAMILIES = ("UAxes", "VAxes")
CURVE_FACTS = ("curve_source_id", "curve_type", "curve_extraction_method", "curve_coordinate_scale_to_m")


class PositionAtlasUnavailable(ValueError):
    """Report an intact original scope with unsupported or unavailable geometry."""


def _identities(values, label):
    """Validate original identities without silently dropping duplicate bindings."""
    if (not isinstance(values, (list, tuple))
            or any(not isinstance(value, str) or not value.strip() for value in values)
            or len(set(values)) != len(values)):
        raise ValueError(f"{label} requires unique nonempty identities")
    return set(values)


def _original_groups(observation):
    """Check every original manifest/member binding before geometry admission."""
    scope = observation.get("source_scope", {})
    manifest, nodes = scope.get("group_members"), observation.get("groups")
    if not isinstance(manifest, (list, tuple)) or not isinstance(nodes, (list, tuple)):
        raise ValueError("the original group manifest and nodes are required")
    if any(not isinstance(row, Mapping) for row in (*manifest, *nodes)):
        raise ValueError("original group bindings must be mappings")
    declared = _identities([row.get("group_id") for row in manifest], "group manifest")
    supplied = _identities([row.get("group_id") for row in nodes], "group nodes")
    if supplied - declared:
        raise ValueError("group nodes exceed the original manifest")
    members, all_members = {}, []
    for row in manifest:
        own = row.get("member_ids")
        _identities(own, "original member bindings")
        if not own:
            raise ValueError("original groups require nonempty member bindings")
        members[row["group_id"]] = sorted(own)
        all_members.extend(own)
    _identities(all_members, "scene member bindings")
    for node in nodes:
        body = node.get("body")
        if isinstance(body, Mapping):
            if body.get("group_id") != node["group_id"]:
                raise ValueError("original Body group identity contradicts its node")
            own = body.get("source_refs")
            _identities(own, "Body member references")
            if sorted(own) != members[node["group_id"]]:
                raise ValueError("Body members contradict the original manifest")
            if (node.get("body_fingerprint") is not None
                    and node["body_fingerprint"] != fingerprint_evidence_dependency(body)):
                raise ValueError("original Body fingerprint contradicts its retained facts")
        anchor = node.get("centroid_anchor")
        audit = anchor.get("audit") if isinstance(anchor, Mapping) else None
        if isinstance(audit, Mapping) and "source_refs" in audit:
            own = audit["source_refs"]
            _identities(own, "centroid anchor member references")
            if sorted(own) != members[node["group_id"]]:
                raise ValueError("centroid anchor members contradict the original manifest")
        if isinstance(audit, Mapping):
            # The scene producer copies this audit coordinate verbatim; a different
            # supported point is not the original complete-Body centroid anchor.
            point, audited = anchor.get("centroid_xy"), audit.get("centroid")
            if point is not None and audited is not None:
                try:
                    point, audited = _coordinates(point, 2), _coordinates(audited, 2)
                except PositionAtlasUnavailable:
                    pass
                else:
                    if point != audited:
                        raise ValueError("centroid anchor coordinate contradicts its retained audit")
            if (isinstance(body, Mapping) and body.get("components")
                    and audit.get("centroid_source_ref") is not None
                    and audit["centroid_source_ref"] != "group-union:" +
                    fingerprint_evidence_dependency(_ordered(body["components"]))):
                raise ValueError("centroid anchor source contradicts its original Body")
    if supplied != declared:
        raise PositionAtlasUnavailable("original_manifest_nodes_are_missing")
    return sorted(nodes, key=lambda node: node["group_id"]), members


def _coordinates(value, dimensions):
    """Read finite numerical coordinates without accepting booleans or coercions."""
    if (not isinstance(value, (list, tuple)) or len(value) != dimensions
            or any(isinstance(number, bool) or not isinstance(number, (int, float))
                   or not math.isfinite(number) for number in value)):
        raise PositionAtlasUnavailable("finite_original_coordinates_are_required")
    return tuple(value)


def _residual(first, second):
    """Test binary64 consistency only; never replace either retained coordinate."""
    first, second = np.asarray(first, dtype=float), np.asarray(second, dtype=float)
    tolerance = RESIDUAL_POLICY["absolute_m"] + RESIDUAL_POLICY["relative"] * max(
        1.0, float(np.max(np.abs(first))), float(np.max(np.abs(second))))
    return float(np.max(np.abs(first - second))) <= tolerance


def _indexed(rows, key):
    """Require one retained record per identity in each geometry inventory."""
    if not isinstance(rows, (list, tuple)) or any(not isinstance(row, Mapping) for row in rows):
        raise PositionAtlasUnavailable("finite_source_inventory_is_missing")
    keys = [row.get(key) for row in rows]
    if (any(not isinstance(identity, str) or not identity for identity in keys)
            or len(set(keys)) != len(keys)):
        raise PositionAtlasUnavailable("finite_source_inventory_is_ambiguous")
    return dict(zip(keys, rows, strict=True))


def _source_axes(observation):
    """Authenticate world3D curves, their current projection and source-local order."""
    context, reference, scope = (observation.get(name) for name in
                                 ("grid_context", "grid_reference", "source_scope"))
    if not all(isinstance(item, Mapping) for item in (context, reference, scope)):
        raise PositionAtlasUnavailable("finite_grid_context_is_missing")
    grid = context.get("grid", {})
    provenance = grid.get("provenance", {})
    if (reference.get("status") != "computed" or reference.get("source_relative_complete") is not True
            or reference.get("untrusted_axes") or provenance.get("placement_reliable") is not True
            or provenance.get("length_unit") != "m"
            or reference.get("source_provenance") != provenance
            or reference.get("grid_id") != grid.get("id")
            or reference.get("source_id") != grid.get("source_id")
            or reference.get("selection_provenance") != context.get("reference_provenance")
            or scope.get("grid_id") != grid.get("id")
            or any(scope.get(name) != context.get(name)
                   for name in ("analysis_plane", "query", "source_identity"))):
        raise PositionAtlasUnavailable("complete_current_source_grid_binding_is_required")
    try:
        plane = AnalysisPlane.from_dict(context.get("analysis_plane"))
        reference_plane = AnalysisPlane.from_dict(reference.get("analysis_plane"))
        query_plane = AnalysisPlane.from_dict(context.get("query", {}).get("plane"))
    except (ValueError, TypeError, KeyError) as error:
        raise PositionAtlasUnavailable("declared_analysis_plane_is_unavailable") from error
    offset = _coordinates(context.get("origin_offset"), 2)
    if plane != reference_plane or plane != query_plane or list(offset) != reference.get("origin_offset"):
        raise PositionAtlasUnavailable("current_plane_or_offset_binding_conflicts")
    transform = provenance.get("world_transform")
    if not isinstance(transform, (list, tuple)) or len(transform) != 4:
        raise PositionAtlasUnavailable("reliable_source_world_transform_is_required")
    transform = np.asarray([_coordinates(row, 4) for row in transform], dtype=float)
    if not np.array_equal(transform[3], (0, 0, 0, 1)):
        raise PositionAtlasUnavailable("source_world_transform_must_be_affine")
    try:
        inverse = np.linalg.inv(transform)
    except np.linalg.LinAlgError as error:
        raise PositionAtlasUnavailable("source_world_transform_is_singular") from error
    if not np.isfinite(inverse).all() or not _residual(inverse @ transform, np.eye(4)):
        raise PositionAtlasUnavailable("source_world_transform_inverse_is_unreliable")
    declared = provenance.get("declared_axes")
    if (not isinstance(declared, Mapping) or set(declared) != {*FAMILIES, "WAxes"}
            or declared["WAxes"]):
        raise PositionAtlasUnavailable("exactly_two_source_axis_families_are_required")
    declarations = _indexed([row for family in FAMILIES for row in declared[family]], "axis_id")
    source = _indexed(context.get("axes"), "id")
    axes = _indexed(reference.get("axes"), "axis_id")
    refs = grid.get("axis_refs", ())
    if len(set(refs)) != len(refs) or set(refs) != set(source) or set(source) != set(axes) or set(axes) != set(declarations):
        raise PositionAtlasUnavailable("exact_source_axis_inventory_does_not_reconcile")
    orders, lines, depths = {family: [] for family in FAMILIES}, {}, []
    for identity, axis in axes.items():
        original, declaration = source[identity], declarations[identity]
        family = axis.get("family")
        if (family not in FAMILIES or original.get("list_identifier") != family
                or declaration.get("list_identifier") != family or declaration not in declared[family]
                or declaration.get("extraction_status") != "computed"
                or not axis.get("source_id") or axis["source_id"] != original.get("source_id")
                or axis["source_id"] != declaration.get("source_id")
                or axis.get("source_provenance") != original.get("provenance")
                or any(key not in declaration or declaration[key] != original.get("provenance", {}).get(key)
                       for key in CURVE_FACTS)):
            raise PositionAtlasUnavailable("axis_source_family_or_provenance_binding_conflicts")
        curve = original["provenance"]
        scale = curve.get("curve_coordinate_scale_to_m")
        if (curve.get("curve_type") != "IfcPolyline" or curve.get("curve_extraction_method") != "direct_ifc_polyline"
                or not isinstance(curve.get("curve_source_id"), str) or not curve["curve_source_id"]
                or isinstance(scale, bool) or not isinstance(scale, (int, float))
                or not math.isfinite(scale) or scale <= 0):
            raise PositionAtlasUnavailable("source_does_not_prove_an_exact_finite_polyline")
        points = original.get("curve_points")
        if not isinstance(points, (list, tuple)) or len(points) < 2:
            raise PositionAtlasUnavailable("original_world3d_curve_is_missing")
        points = [_coordinates(point, 3) for point in points]
        projected = [_project_to_plane(point, plane) for point in points]
        planar = [(point[0] + offset[0], point[1] + offset[1]) for point in projected]
        expected = LineString((min(planar), max(planar)))
        try:
            line = shape(axis["geometry"])
        except (KeyError, ValueError, TypeError) as error:
            raise PositionAtlasUnavailable("retained_axis_projection_is_missing") from error
        if (line.geom_type != "LineString" or len(line.coords) != 2 or line.length == 0
                or not _residual(sorted(line.coords), sorted(expected.coords))
                or any(not _residual(line.distance(Point(point)), 0) for point in planar)
                or any(not _residual(point[2], projected[0][2]) for point in projected)):
            raise PositionAtlasUnavailable("world3d_curve_does_not_match_retained_projection")
        world = np.c_[points, np.ones(len(points))]
        local = (inverse @ world.T).T
        if not _residual((transform @ local.T).T, world):
            raise PositionAtlasUnavailable("source_placement_roundtrip_is_unreliable")
        dimension = 1 if family == "UAxes" else 0
        orders[family].append((float(local[:, dimension].mean()), identity))
        lines[identity] = line
        depths.extend(point[2] for point in projected)
    if any(not _residual(depth, depths[0]) for depth in depths):
        raise PositionAtlasUnavailable("source_axes_do_not_share_one_analysis_depth")
    for family, values in orders.items():
        values.sort()
        if len(values) < 2 or len({value for value, _ in values}) != len(values):
            raise PositionAtlasUnavailable("source_local_axis_order_is_ambiguous")
        orders[family] = [identity for _, identity in values]
    return reference, axes, lines, orders


def _affine(point, chart):
    """Use named 00--11 triangles, preserving the binary64 evaluator result."""
    candidates = []
    for triangle in TRIANGLES:
        source = np.asarray([chart["corners_xy"][index] for index in triangle], dtype=float)
        target = np.asarray([chart["corners_canonical"][index] for index in triangle], dtype=float)
        weights = np.linalg.solve(np.vstack((source.T, np.ones(3))), np.r_[point, 1.0])
        candidates.append((weights @ target, float(min(weights))))
    value, minimum = max(candidates, key=lambda item: item[1])
    if minimum < -RESIDUAL_POLICY["affine_absolute"] or not np.isfinite(value).all():
        raise PositionAtlasUnavailable("finite_chart_affine_consistency_failed")
    return value


def _charts(reference, axes, lines, orders):
    """Bind a complete adjacent quad complex by exact retained corners and edges."""
    indices = {family: {identity: index for index, identity in enumerate(order)}
               for family, order in orders.items()}
    charts, polygons, vertices, edges, canonical_edges = [], [], {}, defaultdict(list), {}
    cells = _indexed(reference.get("cells"), "cell_id")
    for identity, cell in cells.items():
        if cell.get("status") != "computed" or cell.get("internal_residual_axis_ids"):
            raise PositionAtlasUnavailable("complete_cells_without_internal_residual_axes_are_required")
        try:
            polygon = shape(cell["geometry"])
        except (KeyError, ValueError, TypeError) as error:
            raise PositionAtlasUnavailable("finite_quad_geometry_is_missing") from error
        if (polygon.geom_type != "Polygon" or not polygon.is_valid or polygon.area <= 0
                or polygon.interiors or len(polygon.exterior.coords) != 5
                or not polygon.equals(polygon.convex_hull)):
            raise PositionAtlasUnavailable("every_finite_cell_must_be_a_convex_quad")
        ring = [tuple(point) for point in polygon.exterior.coords[:-1]]
        if any(len(point) != 2 for point in ring) or len(set(ring)) != 4:
            raise PositionAtlasUnavailable("four_distinct_planar_source_corners_are_required")
        turns = [(ring[(index + 1) % 4][0] - ring[index][0]) *
                 (ring[(index + 2) % 4][1] - ring[(index + 1) % 4][1]) -
                 (ring[(index + 1) % 4][1] - ring[index][1]) *
                 (ring[(index + 2) % 4][0] - ring[(index + 1) % 4][0]) for index in range(4)]
        if not (all(turn > 0 for turn in turns) or all(turn < 0 for turn in turns)):
            raise PositionAtlasUnavailable("source_quad_corners_must_be_strictly_convex")
        boundary = _indexed(cell.get("boundary_axes"), "axis_id")
        families = cell.get("axis_families", {})
        if set(families) != {*FAMILIES, "WAxes"} or families["WAxes"] or len(boundary) != 4:
            raise PositionAtlasUnavailable("each_quad_requires_two_axes_from_each_source_family")
        paired = {}
        for family in FAMILIES:
            ids = families[family]
            if (len(ids) != 2 or len(set(ids)) != 2 or any(key not in indices[family] for key in ids)):
                raise PositionAtlasUnavailable("cell_axis_family_binding_conflicts")
            paired[family] = sorted(indices[family][key] for key in ids)
            if paired[family][1] != paired[family][0] + 1:
                raise PositionAtlasUnavailable("cell_source_axes_are_not_adjacent")
        if set(boundary) != set(families["UAxes"] + families["VAxes"]) or any(
                row != axes.get(key) for key, row in boundary.items()):
            raise PositionAtlasUnavailable("cell_boundary_source_binding_conflicts")
        corners = defaultdict(dict)
        for first, second in zip(ring, ring[1:] + ring[:1], strict=True):
            candidates = [key for key in boundary if all(
                _residual(lines[key].distance(Point(point)), 0) for point in (first, second))]
            if len(candidates) != 1:
                raise PositionAtlasUnavailable("source_edge_axis_incidence_is_ambiguous")
            key = candidates[0]
            family = axes[key]["family"]
            for point in (first, second):
                if family in corners[point]:
                    raise PositionAtlasUnavailable("source_corner_family_incidence_conflicts")
                corners[point][family] = indices[family][key]
        if any(set(binding) != set(FAMILIES) for binding in corners.values()):
            raise PositionAtlasUnavailable("source_corner_is_not_one_U_V_intersection")
        by_index = {(binding["VAxes"], binding["UAxes"]): point for point, binding in corners.items()}
        x, y = paired["VAxes"][0], paired["UAxes"][0]
        canonical = [(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)]
        if set(by_index) != set(canonical):
            raise PositionAtlasUnavailable("source_corner_indices_contradict_the_cell")
        source = [by_index[key] for key in canonical]
        if any(Polygon([source[index] for index in triangle]).area <= 0 for triangle in TRIANGLES):
            raise PositionAtlasUnavailable("named_source_triangles_are_collapsed")
        chart = {"cell_id": identity, "origin": [x, y], "corners_xy": source,
                 "corners_canonical": canonical, "diagonal": "00--11",
                 "triangle_indices": [list(triangle) for triangle in TRIANGLES],
                 "axis_pairs": {family: [orders[family][index] for index in paired[family]] for family in FAMILIES}}
        for point, target in zip(source, canonical, strict=True):
            if target in vertices and vertices[target] != point:
                raise PositionAtlasUnavailable("shared_source_corners_are_not_exactly_identical")
            vertices[target] = point
        for index in range(4):
            edge = tuple(sorted((source[index], source[(index + 1) % 4])))
            target = tuple(sorted((canonical[index], canonical[(index + 1) % 4])))
            if target in canonical_edges and canonical_edges[target] != edge:
                raise PositionAtlasUnavailable("shared_source_edges_are_not_exactly_identical")
            canonical_edges[target] = edge
            edges[edge].append(chart)
        charts.append(chart)
        polygons.append(polygon)
    width, height = len(orders["VAxes"]) - 1, len(orders["UAxes"]) - 1
    origins = [tuple(chart["origin"]) for chart in charts]
    if len(set(origins)) != len(origins) or set(origins) != set(product(range(width), range(height))):
        raise PositionAtlasUnavailable("complete_adjacent_source_cell_inventory_is_required")
    if len(set(vertices.values())) != len(vertices):
        raise PositionAtlasUnavailable("one_source_corner_has_contradictory_canonical_bindings")
    if any(first.intersection(second).area > 0 for first, second in combinations(polygons, 2)):
        raise PositionAtlasUnavailable("finite_source_cells_overlap")
    for target, edge in canonical_edges.items():
        first, second = target
        boundary = (first[0] == second[0] and first[0] in (0, width)
                    or first[1] == second[1] and first[1] in (0, height))
        owners = edges[edge]
        if len(owners) != (1 if boundary else 2):
            raise PositionAtlasUnavailable("finite_source_edge_incidence_conflicts")
        if len(owners) == 2:
            for fraction in (0, .125, .5, .875, 1):
                point = (1 - fraction) * np.asarray(edge[0]) + fraction * np.asarray(edge[1])
                if max(abs(_affine(point, owners[0]) - _affine(point, owners[1]))) > RESIDUAL_POLICY["affine_absolute"]:
                    raise PositionAtlasUnavailable("shared_affine_edges_do_not_glue_continuously")
    return sorted(charts, key=lambda chart: tuple(chart["origin"])), len(vertices), edges


def build_position_atlas(observation) -> dict:
    """Return every original centroid in one finite source-relative ordinal chart.

    Original manifest contradictions are processing errors (``ValueError``).
    An intact scope whose geometry cannot be supported raises the distinct
    ``PositionAtlasUnavailable``; no convenient subset is ever returned.
    """
    if not isinstance(observation, Mapping):
        raise ValueError("a retained scene_grid_relation observation is required")
    nodes, members = _original_groups(observation)
    try:
        reference, axes, lines, orders = _source_axes(observation)
        charts, vertex_count, edges = _charts(reference, axes, lines, orders)
    except PositionAtlasUnavailable:
        raise
    except (KeyError, TypeError, IndexError, ValueError, GEOSException) as error:
        raise PositionAtlasUnavailable("finite_source_geometry_context_is_unavailable") from error
    records, occupancy = [], defaultdict(int)
    for node in nodes:
        body, anchor = node.get("body"), node.get("centroid_anchor")
        if (node.get("body_complete") is not True or not isinstance(body, Mapping)
                or not body.get("components") or body.get("status") not in {"available", "computed", "established"}
                or not node.get("body_fingerprint") or not isinstance(anchor, Mapping)
                or anchor.get("status") != "computed" or not isinstance(anchor.get("audit"), Mapping)
                or "source_refs" not in anchor["audit"]
                or anchor["audit"].get("centroid_source_ref") is None):
            raise PositionAtlasUnavailable("complete_original_body_and_centroid_anchor_are_required:" + node["group_id"])
        point = _coordinates(anchor.get("centroid_xy"), 2)
        _coordinates(anchor["audit"].get("centroid"), 2)
        covering = [chart for chart in charts if Polygon(chart["corners_xy"]).covers(Point(point))]
        if not covering:
            raise PositionAtlasUnavailable("original_centroid_is_outside_closed_finite_support:" + node["group_id"])
        mapped = [_affine(point, chart) for chart in covering]
        if any(max(abs(value - mapped[0])) > RESIDUAL_POLICY["affine_absolute"] for value in mapped[1:]):
            raise PositionAtlasUnavailable("shared_boundary_centroid_affine_values_conflict")
        for chart in covering:
            occupancy[chart["cell_id"]] += 1
        records.append({"group_id": node["group_id"], "member_ids": members[node["group_id"]],
                        "canonical_xy": mapped[0].tolist(), "centroid_xy": list(point),
                        "body_fingerprint": node["body_fingerprint"],
                        "anchor_fingerprint": fingerprint_evidence_dependency(anchor),
                        "covering_cell_ids": [chart["cell_id"] for chart in covering]})
    return deepcopy({"algorithm_version": ALGORITHM_VERSION, "schema_version": SCHEMA_VERSION,
        "residual_policy": RESIDUAL_POLICY, "ruler": "ordinal-bay-fraction L1",
        "groups": records, "origins": [chart["origin"] for chart in charts], "charts": charts,
        "diagnostics": {"group_count": len(records), "member_count": sum(map(len, members.values())),
            "axis_count": len(axes), "cell_count": len(charts), "vertex_count": vertex_count,
            "shared_edge_count": sum(len(owners) == 2 for owners in edges.values()),
            "boundary_edge_count": sum(len(owners) == 1 for owners in edges.values()),
            "empty_anchor_cell_ids": [chart["cell_id"] for chart in charts if not occupancy[chart["cell_id"]]],
            "ordered_axes": orders, "ordering": {"VAxes": "source-local +X", "UAxes": "source-local +Y"},
            "source_world_transform": observation["grid_context"]["grid"]["provenance"]["world_transform"],
            "analysis_plane": observation["grid_context"]["analysis_plane"],
            "origin_offset": observation["grid_context"]["origin_offset"]}})


__all__ = ["ALGORITHM_VERSION", "SCHEMA_VERSION", "RESIDUAL_POLICY", "PositionAtlasUnavailable", "build_position_atlas"]
