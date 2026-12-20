"""Describe whole furniture groups against source-proven finite IFC grid axes.

This kernel consumes facts already supplied by adapters and package callers. It
does not load IFC, extract furniture, recompute PCA, select a Grid, or cache data.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
import math
from itertools import combinations, pairwise

from shapely import constrained_delaunay_triangles
from shapely.errors import GEOSException
from shapely.geometry import LineString, Point, Polygon, mapping, shape
from shapely.ops import polygonize_full, unary_union

from .field_core import EvidenceChannelReference, FieldResultEnvelope, _json_value, fingerprint_evidence_dependency
from .geometry_views import _project_to_plane
from .group_distance import GroupProjection, _shape
from .scene_contract import AnalysisPlane, AuthoredGrid, AuthoredGridAxis


ALGORITHM_VERSION = "group-grid-alignment/3"
INTEGRATION_MAX_TRIANGLES = 4096
CHANNELS = ("grid_reference", "bay_overlap", "axis_position_u", "axis_position_v",
            "direction_coverage", "direction_deviation")


def calculate_group_grid_alignment(
    grid: AuthoredGrid,
    axes: Iterable[AuthoredGridAxis],
    groups: Iterable[GroupProjection],
    axis_envelopes: Iterable[FieldResultEnvelope] = (),
    *,
    analysis_plane: AnalysisPlane,
    origin_offset: tuple[float, float] = (0.0, 0.0),
    integration_max_triangles: int = INTEGRATION_MAX_TRIANGLES,
    reference_provenance: Mapping | None = None,
    group_completeness: Mapping[str, bool] | None = None,
) -> dict:
    """Return source-relative cells and six independent readings per original group.

    Group components are in ``analysis_plane`` coordinates plus ``origin_offset``;
    axis world coordinates receive that same projection and translation. Explicit
    ``group_completeness`` is required for whole-group denominators and means.
    Source freshness/registration authentication belongs to the package caller.
    """
    if not isinstance(grid, AuthoredGrid) or not isinstance(analysis_plane, AnalysisPlane):
        raise TypeError("grid and analysis_plane must be authored typed facts")
    if (len(origin_offset) != 2 or any(not _finite(value) for value in origin_offset)
            or type(integration_max_triangles) is not int or integration_max_triangles < 1):
        raise ValueError("a finite XY offset and positive integer integration budget are required")
    groups, sources = tuple(groups), tuple(axis_envelopes)
    if any(not isinstance(group, GroupProjection) for group in groups):
        raise TypeError("groups must contain GroupProjection facts")
    if len({group.group_id for group in groups}) != len(groups):
        raise ValueError("each original group must appear once")
    if any(not isinstance(source, FieldResultEnvelope) for source in sources):
        raise TypeError("axis_envelopes must contain FieldResultEnvelope values")
    completeness = dict(group_completeness or {})
    if any(type(value) is not bool for value in completeness.values()):
        raise ValueError("group completeness declarations must be boolean")
    reference, local_axes, cells = _grid_reference(grid, tuple(axes), analysis_plane, origin_offset)
    reference["selection_provenance"] = dict(reference_provenance or {})
    reference["analysis_plane"] = analysis_plane.to_dict()
    reference["origin_offset"] = list(origin_offset)
    results = {}
    for group in sorted(groups, key=lambda item: item.group_id):
        group_sources = tuple(source for source in sources if source.target.get("id") == group.group_id)
        results[group.group_id] = _group_relations(
            group, group_sources, completeness.get(group.group_id, False), reference,
            local_axes, cells, analysis_plane, integration_max_triangles)
    return _json_value({"algorithm_version": ALGORITHM_VERSION, "reference": reference,
                        "integration_max_triangles": integration_max_triangles, "groups": results})


def read_axis_position(position_entry: Mapping, point: tuple[float, float]) -> dict:
    """Read finite-axis distances at an occupied position from a published domain."""
    if len(point) != 2 or any(not _finite(value) for value in point):
        raise ValueError("point must contain two finite coordinates")
    location = Point(point)
    if not shape(position_entry["domain"]).covers(location):
        return _reading("not_available", "point_is_outside_this_occupied_position_domain")
    records = position_entry.get("axes", ())
    distances = [{"axis_id": axis["axis_id"], "distance_m": location.distance(shape(axis["geometry"]))}
                 for axis in records]
    if len(distances) == 2 and all(item["distance_m"] == 0 for item in distances):
        return _reading("partial", "both_axis_distances_are_zero", distances=distances, ratio=None)
    if position_entry.get("status") != "computed" or len(distances) != 2:
        return _reading("not_available", "a_reliable_named_axis_pair_is_not_established",
                        distances=distances, ratio=None)
    first, second = (item["distance_m"] for item in distances)
    return _reading("computed" if first + second > 0 else "partial",
                    "" if first + second > 0 else "both_axis_distances_are_zero",
                    distances=distances, ratio=first / (first + second) if first + second else None,
                    ratio_definition="d1/(d1+d2)", point=list(point))


def _finite(value: object) -> bool:
    """Reject boolean and nonfinite scalar facts before geometry or arithmetic."""
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def _reading(status: str, reason: str = "", **values: object) -> dict:
    """Keep known structured facts alongside each reading's own availability."""
    return {"status": status, "reason": reason, **values}


def _parts(geometry: object) -> tuple:
    """Flatten collection geometry without discarding polygon holes."""
    if geometry.is_empty:
        return ()
    return tuple(geometry.geoms) if hasattr(geometry, "geoms") else (geometry,)


def _line_fact(axis: AuthoredGridAxis, declaration: Mapping, plane: AnalysisPlane, offset: tuple) -> tuple:
    """Admit only source-proven finite straight axes, never straight-looking samples."""
    provenance = axis.provenance
    for name in ("curve_source_id", "curve_type", "curve_extraction_method", "curve_coordinate_scale_to_m"):
        if name not in declaration or declaration[name] != provenance.get(name):
            raise ValueError("axis_curve_provenance_does_not_match_declaration")
    if (provenance.get("curve_type") != "IfcPolyline"
            or provenance.get("curve_extraction_method") != "direct_ifc_polyline"
            or not isinstance(provenance.get("curve_source_id"), str)
            or not provenance["curve_source_id"]
            or not _finite(provenance.get("curve_coordinate_scale_to_m"))
            or provenance["curve_coordinate_scale_to_m"] <= 0):
        raise ValueError("source_does_not_prove_an_exact_finite_polyline")
    points = tuple(_project_to_plane(point, plane) for point in axis.curve_points)
    start = points[0]
    second = next((point for point in points[1:] if point != start), None)
    if second is None:
        raise ValueError("axis_has_zero_length")
    vector = tuple(second[index] - start[index] for index in range(3))
    for point in points:
        delta = tuple(point[index] - start[index] for index in range(3))
        if any(vector[(index + 1) % 3] * delta[(index + 2) % 3]
               != vector[(index + 2) % 3] * delta[(index + 1) % 3] for index in range(3)):
            raise ValueError("exact_polyline_is_not_straight")
    if any(point[2] != start[2] for point in points):
        raise ValueError("axis_is_not_parallel_to_the_analysis_plane")
    planar = [(point[0] + offset[0], point[1] + offset[1]) for point in points]
    # Collinear redundant vertices do not create new axes or change their finite extent.
    endpoints = min(planar), max(planar)
    line = LineString(endpoints)
    if line.length == 0:
        raise ValueError("axis_projection_has_zero_length")
    dx, dy = endpoints[1][0] - endpoints[0][0], endpoints[1][1] - endpoints[0][1]
    return ({"axis_id": axis.id, "source_id": axis.source_id, "family": axis.list_identifier,
             "geometry": mapping(line), "angle_degrees": math.degrees(math.atan2(dy, dx)) % 180,
             "source_provenance": dict(provenance)}, line, start[2])


def _grid_reference(grid: AuthoredGrid, axes: tuple, plane: AnalysisPlane, offset: tuple) -> tuple:
    """Node only actual finite axes and retain every atomic face and boundary source."""
    reasons, local, identities, untrusted, conflicting = [], [], {}, [], set()
    provenance = grid.provenance
    declared = provenance.get("declared_axes")
    if (provenance.get("placement_reliable") is not True or provenance.get("length_unit") != "m"
            or not isinstance(declared, Mapping) or set(declared) != {"UAxes", "VAxes", "WAxes"}):
        reasons.append("complete_axis_inventory_or_reliable_world_metre_placement_is_missing")
    declarations = []
    if isinstance(declared, Mapping):
        for family in ("UAxes", "VAxes", "WAxes"):
            for row in declared.get(family, ()):
                if not isinstance(row, Mapping) or row.get("list_identifier") != family:
                    reasons.append("axis_declaration_family_is_invalid")
                else:
                    declarations.append(row)
    for axis in axes:
        if not isinstance(axis, AuthoredGridAxis):
            raise TypeError("axes must contain AuthoredGridAxis facts")
        if axis.id in identities and identities[axis.id] != axis:
            reasons.append("duplicate_axis_identity_has_conflicting_facts")
            conflicting.add(axis.id)
        identities[axis.id] = axis
    successful = {row.get("axis_id") for row in declarations if row.get("extraction_status") == "computed"}
    if successful != set(grid.axis_refs) or len({row.get("axis_id") for row in declarations}) != len(declarations):
        reasons.append("declared_and_successful_axis_inventory_does_not_reconcile")
    for declaration in declarations:
        axis_id = declaration.get("axis_id")
        axis = identities.get(axis_id)
        if declaration.get("extraction_status") != "computed" or axis is None:
            reasons.append("unlocated_failed_or_missing_axis_keeps_grid_admission_unknown")
            continue
        reason = ""
        if provenance.get("placement_reliable") is not True or provenance.get("length_unit") != "m":
            reason = "reliable_world_metre_placement_is_missing"
        elif axis.id in conflicting:
            reason = "duplicate_axis_identity_has_conflicting_facts"
        elif (not axis.source_id or axis.source_id != declaration.get("source_id")
                or axis.list_identifier != declaration.get("list_identifier")):
            reason = "axis_identity_or_family_conflicts_with_source_declaration"
        else:
            try:
                local.append(_line_fact(axis, declaration, plane, offset))
            except ValueError as error:
                reason = str(error)
        if reason:
            reasons.append(reason)
            untrusted.append({"axis_id": axis.id, "family": axis.list_identifier,
                              "original_axis": axis.to_dict(), "reason": reason})
    # Local coordinates and successful extraction alone never certify metric registration.
    retained_ids = {record["axis_id"] for record, _, _ in local} | {row["axis_id"] for row in untrusted}
    for axis in axes:
        if axis.id not in retained_ids:
            untrusted.append({"axis_id": axis.id, "family": axis.list_identifier,
                              "original_axis": axis.to_dict(), "reason": "axis_has_no_successful_reconciled_declaration"})
    if len({depth for _, _, depth in local}) > 1:
        reasons.append("axes_at_different_depths_cannot_form_one_projected_grid")
    edges = _source_edges(local)
    faces, cuts, dangles, invalid = polygonize_full([LineString(edge) for edge in edges])
    if not invalid.is_empty:
        reasons.append("invalid_finite_axis_rings")
    cells = []
    for face in sorted(_parts(faces), key=lambda item: item.normalize().wkb_hex):
        ring_edges = {tuple(sorted((tuple(first), tuple(second))))
                      for ring in (face.exterior, *face.interiors) for first, second in pairwise(ring.coords)}
        boundary_ids = set().union(*(edges.get(edge, set()) for edge in ring_edges))
        boundary_axes = [record for record, _, _ in local if record["axis_id"] in boundary_ids]
        # Use the same labelled noded graph as polygonization. Comparing rounded
        # crossings against unsplit source lines can falsely create interior tails.
        residual = sorted(set().union(*(ids for edge, ids in edges.items()
            if edge not in ring_edges and face.contains(LineString(edge).interpolate(.5, normalized=True)))))
        cell_reasons = list(dict.fromkeys(reasons))
        if residual:
            cell_reasons.append("positive_length_internal_axis_residual")
        if any(edge not in edges for edge in ring_edges):
            cell_reasons.append("cell_boundary_has_unreconciled_axis_lineage")
        cell_id = grid.id + ":cell:" + fingerprint_evidence_dependency(face.normalize().wkb_hex)[:20]
        families = {family: [axis["axis_id"] for axis in boundary_axes if axis["family"] == family]
                    for family in ("UAxes", "VAxes", "WAxes")}
        cell = {"cell_id": cell_id, "geometry": mapping(face), "area_m2": face.area,
                "status": "computed" if not cell_reasons else "not_available",
                "reasons": cell_reasons, "boundary_axes": boundary_axes, "axis_families": families,
                "internal_residual_axis_ids": residual}
        cells.append((cell, face))
    reference = {"grid_id": grid.id, "source_id": grid.source_id,
                 "status": "computed" if not reasons else "partial" if local else "not_available",
                 "reasons": list(dict.fromkeys(reasons)), "source_provenance": dict(provenance),
                 "axes": [record for record, _, _ in local], "untrusted_axes": untrusted,
                 "cells": [cell for cell, _ in cells],
                 "source_relative_complete": not reasons,
                 "topology": {"cuts": mapping(cuts), "dangles": mapping(dangles), "invalid_rings": mapping(invalid),
                              "method": "pairwise GEOS finite intersections; shared crossing nodes; inherited original-axis segment IDs",
                              "numeric_note": "IEEE finite GEOS operations; no application-level snapping, extension or threshold; GEOS robust overlay may snap on numerical failure; exact topology is not guaranteed"},
                 "admission_rule": "source-proven finite lines; all rings and positive-length internal residuals"}
    return reference, local, cells


def _source_edges(local_axes: list) -> dict:
    """Carry original-axis labels through one shared finite-intersection graph."""
    points = {record["axis_id"]: set(tuple(point) for point in line.coords) for record, line, _ in local_axes}
    for (first, line_a, _), (second, line_b, _) in combinations(local_axes, 2):
        intersection = line_a.intersection(line_b)
        for part in _parts(intersection):
            coordinates = tuple(part.coords) if part.geom_type in {"Point", "LineString"} else ()
            points[first["axis_id"]].update(coordinates)
            points[second["axis_id"]].update(coordinates)
    edges = {}
    for record, line, _ in local_axes:
        start, end = tuple(line.coords)
        dx, dy = end[0] - start[0], end[1] - start[1]
        ordered = sorted(points[record["axis_id"]], key=lambda point: (point[0] - start[0]) * dx + (point[1] - start[1]) * dy)
        for first, second in pairwise(ordered):
            if first != second:
                edges.setdefault(tuple(sorted((first, second))), set()).add(record["axis_id"])
    return edges


def _group_axis(sources: tuple, plane: AnalysisPlane) -> dict:
    """Transform the supplied Trend direction only between parallel plane bases."""
    if len(sources) != 1:
        return _reading("ambiguous" if sources else "not_available", "one_original_group_axis_source_is_required")
    source = sources[0]
    records = [record for record in (source.value or {}).get("channels", ())
               if record.channel == "overall_group_axis"]
    if len(records) != 1:
        return _reading("not_available", "one_overall_group_axis_channel_is_required")
    record = records[0]
    descriptor = record.observation.get("descriptor") if isinstance(record.observation, Mapping) else None
    retained = {"source_reference": _json_value(EvidenceChannelReference.from_envelope(source, "overall_group_axis")),
                "source_query": _json_value(source.query), "descriptor": _json_value(descriptor)}
    if (record.status.value != "computed" or not isinstance(descriptor, Mapping)
            or descriptor.get("direction_status") != "computed"
            or not _finite(descriptor.get("angle")) or not _finite(descriptor.get("strength"))
            or not 0 <= descriptor["strength"] <= 1):
        return _reading("not_available", "original_group_direction_is_not_defined", **retained)
    source_plane = source.query.plane
    basis = source_plane.basis if isinstance(source_plane, AnalysisPlane) else (
        source_plane.get("basis") if isinstance(source_plane, Mapping) else None)
    if basis is None or len(basis) != 3:
        return _reading("not_available", "source_direction_plane_basis_is_missing", **retained)
    normal, target_normal = basis[2], plane.basis[2]
    if any(normal[(index + 1) % 3] * target_normal[(index + 2) % 3]
           != normal[(index + 2) % 3] * target_normal[(index + 1) % 3] for index in range(3)):
        return _reading("not_available", "nonparallel_planes_do_not_preserve_the_same_PCA_pair", **retained)
    theta = math.radians(descriptor["angle"])
    world = tuple(math.cos(theta) * basis[0][i] + math.sin(theta) * basis[1][i] for i in range(3))
    x, y = (sum(world[i] * direction[i] for i in range(3)) for direction in plane.basis[:2])
    # The fallback is an unordered orthogonal frame. Transform its representative
    # modulo 90 so turning the source basis cannot promote either side to a long axis.
    period = descriptor.get("period_degrees", 180)
    if period not in (90, 180):
        return _reading("not_available", "unsupported_original_group_direction_period", **retained)
    angle = math.degrees(math.atan2(y, x)) % period
    if period == 90:
        return _reading("computed", main_angle_degrees=angle, companion_angle_degrees=angle + 90,
                        period_degrees=90, clarity=descriptor["strength"],
                        companion_rule="orthogonal partner of the supplied Trend frame", **retained)
    return _reading("computed", main_angle_degrees=angle, companion_angle_degrees=(angle + 90) % 180,
                    clarity=descriptor["strength"], companion_rule="(main+90) mod 180; same PCA pair",
                    **retained)


def _position_entry(cell: Mapping | None, domain: object, family: str,
                    known_axes: list | None = None, untrusted_axes: Iterable[Mapping] = ()) -> dict:
    """Publish the occupied domain and named finite axes without inventing a position mean."""
    records = [axis for axis in (cell["boundary_axes"] if known_axes is None else known_axes)
               if axis["family"] == family]
    valid = (known_axes is None and domain.area > 0 and cell["status"] == "computed" and len(records) == 2)
    return _reading("computed" if valid else "not_available",
                    "" if valid else "exactly_two_reliable_original_family_axes_are_required",
                    cell_id=cell["cell_id"] if cell else None, family=family, axes=records,
                    untrusted_axes=[axis for axis in untrusted_axes if axis["family"] == family],
                    domain=mapping(domain), area_m2=domain.area,
                    rule="finite original-axis distance; ratio=d1/(d1+d2)")


def _direction_values(point: tuple, u_entry: Mapping, v_entry: Mapping, angle: float, *,
                      axis_lines=None, lines=None, gaps=None) -> dict:
    """Evaluate both complete U/V correspondences using the same local distance weights."""
    values, weights = {}, {}
    lines = {} if lines is None else lines
    gaps = {} if gaps is None else gaps
    location = Point(point)
    for family, entry in (("u", u_entry), ("v", v_entry)):
        # Resolve each family on first use. A failed U denominator must still
        # precede access to V, including in standalone point diagnostics.
        if family not in lines:
            lines[family] = tuple(axis_lines[axis["axis_id"]] if axis_lines is not None else shape(axis["geometry"])
                                  for axis in entry["axes"])
        distances = [location.distance(line) for line in lines[family]]
        denominator = sum(distances)
        if denominator == 0:
            raise ValueError("both_finite_axis_distances_are_zero")
        weights[family] = [distances[1] / denominator, distances[0] / denominator]
        if family not in gaps:
            gaps[family] = [_angle_gap(angle, axis["angle_degrees"]) for axis in entry["axes"]]
        values[family] = sum(weight * gap for weight, gap in zip(weights[family], gaps[family], strict=True))
    a, b = values["u"], values["v"]
    return {"main_deviation_degrees": min(a, b), "companion_deviation_degrees": 90 - max(a, b),
            "A": [a, 90 - b], "B": [b, 90 - a],
            "correspondence": "A" if a < b else "B" if b < a else "ambiguous",
            "main_axis_gaps_degrees": gaps, "weights": weights}


def _angle_gap(first: float, second: float) -> float:
    """Return the unsigned axis gap with zero and 180 degrees equivalent."""
    gap = abs(first - second) % 180
    return min(gap, 180 - gap)


def _triangle_children(triangle: tuple) -> tuple:
    """Refine a true domain triangle deterministically without changing its support."""
    a, b, c = triangle
    ab, bc, ca = (tuple((first[i] + second[i]) / 2 for i in range(2))
                  for first, second in ((a, b), (b, c), (c, a)))
    return (a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)


def _integrate_direction(pieces: list, angle: float, budget: int, *, axis_lines=None) -> dict:
    """Use direct area weights when proven constant, otherwise complete triangle rounds."""
    fixed, triangles, local_records = [0.0, 0.0], [], []
    total_area = sum(domain.area for _, domain, _, _ in pieces)
    # Adjacent cells share boundary records. A direction gap belongs to a
    # group and one axis, independent of cell or quadrature point.
    axis_gaps = {}

    def gap_for(axis):
        """Reuse the same reference within this group's integration only."""
        key = id(axis)
        if key not in axis_gaps:
            axis_gaps[key] = _angle_gap(angle, axis["angle_degrees"])
        return axis_gaps[key]

    for cell, domain, u_entry, v_entry in pieces:
        gaps = {family: [gap_for(axis) for axis in entry["axes"]]
                for family, entry in (("u", u_entry), ("v", v_entry))}
        local = {"cell_id": cell["cell_id"], "domain": mapping(domain), "area_m2": domain.area,
                 "axis_position_u": u_entry, "axis_position_v": v_entry,
                 "main_axis_gaps_degrees": gaps,
                 "correspondence_rule": "A=(a,90-b); B=(b,90-a); select the same complete row by a versus b"}
        if gaps["u"][0] == gaps["u"][1] and gaps["v"][0] == gaps["v"][1]:
            a, b = gaps["u"][0], gaps["v"][0]
            values = [min(a, b), 90 - max(a, b)]
            fixed = [fixed[i] + domain.area * values[i] for i in range(2)]
            local.update(method="constant_exact_area_weight", covered_mean_degrees=values,
                         A=[a, 90 - b], B=[b, 90 - a],
                         correspondence="A" if a < b else "B" if b < a else "ambiguous")
        else:
            # Canonical ring and triangle ordering keeps equivalent source serialization out of recipe identity.
            initial = tuple(constrained_delaunay_triangles(domain.normalize()).geoms)
            union = unary_union(initial)
            if union.symmetric_difference(domain).area != 0:
                return _reading("not_available", "triangle_partition_does_not_certify_the_complete_domain",
                                local_relations=local_records + [local])
            for triangle in sorted(initial, key=lambda item: item.normalize().wkb_hex):
                triangles.append((tuple(triangle.normalize().exterior.coords)[:3], len(local_records)))
            local.update(method="deterministic_triangle_centroid_rounds")
        local_records.append(local)
    metadata = {"method": "constant_exact_area_weight" if not triangles else "deterministic_triangle_centroid_rounds",
                "triangle_budget": budget, "completed_rounds": 0, "evaluation_count": 0,
                "refinement_difference_degrees": None, "local_relations": local_records,
                "initial_partition_identity": fingerprint_evidence_dependency(
                    [(triangle, pieces[index][2]["cell_id"], pieces[index][3]["cell_id"])
                     for triangle, index in triangles])}
    if not triangles:
        return _reading("computed", covered_mean_degrees=[value / total_area for value in fixed],
                        termination_reason="constant_field_direct_area_weight", approximate=False, **metadata)
    last = None
    try:
        # Reuse the exact finite lines that established the reference cells.
        # Standalone integration can reconstruct them from published geometry
        # only when a complete round fits the budget and a point needs them.
        prepared = [{} for _ in pieces]
        while metadata["evaluation_count"] + len(triangles) <= budget:
            integral = list(fixed)
            for triangle, index in triangles:
                _, _, u_entry, v_entry = pieces[index]
                center = tuple(sum(point[i] for point in triangle) / 3 for i in range(2))
                value = _direction_values(center, u_entry, v_entry, angle, axis_lines=axis_lines,
                                          lines=prepared[index], gaps=local_records[index]["main_axis_gaps_degrees"])
                area = Polygon(triangle).area
                integral[0] += area * value["main_deviation_degrees"]
                integral[1] += area * value["companion_deviation_degrees"]
            current = [value / total_area for value in integral]
            metadata["evaluation_count"] += len(triangles)
            metadata["completed_rounds"] += 1
            if last is not None:
                metadata["refinement_difference_degrees"] = [abs(current[i] - last[i]) for i in range(2)]
            last = current
            # Budget controls precision only; a partial round must never become a whole-domain mean.
            if metadata["evaluation_count"] + 4 * len(triangles) > budget:
                break
            triangles = [(child, index) for triangle, index in triangles for child in _triangle_children(triangle)]
    except ValueError as error:
        return _reading("not_available", str(error), covered_mean_degrees=None, approximate=True, **metadata)
    return _reading("computed" if last is not None else "not_available",
                    "" if last is not None else "budget_cannot_complete_the_initial_whole_domain_round",
                    covered_mean_degrees=last, approximate=True, termination_reason="triangle_evaluation_budget",
                    **metadata)


def _covered_domain(geometry: object, reference_cells: list) -> tuple:
    """Partition the original Body against admitted cells before clipping pieces."""
    reference = unary_union(reference_cells)
    remaining = geometry.difference(reference)
    # Re-unioning rounded clipped pieces can invent gaps inside a complete reference.
    covered = geometry if geometry.area > 0 and remaining.area == 0 else geometry.intersection(reference)
    return covered, remaining


def _body_shape(components: object) -> object:
    """Retain provable finite point/line Bodies without relaxing shared polygon parsing."""
    try:
        return _shape(components)
    except ValueError:
        if not isinstance(components, (list, tuple)) or not components:
            raise
    geometries = []
    for component in components:
        try:
            geometries.append(_shape((component,)))
            continue
        except ValueError:
            if not isinstance(component, Mapping):
                raise
        ring = component.get("exterior", ())
        if (component.get("holes", ()) or len(ring) < 3 or any(
                len(point) != 2 or any(not _finite(value) for value in point) for point in ring)):
            raise ValueError("degenerate Body requires a finite exterior ring without holes")
        start = ring[0]
        second = next((point for point in ring if point != start), None)
        if second is None:
            geometries.append(Point(start))
            continue
        dx, dy = second[0] - start[0], second[1] - start[1]
        # A zero signed polygon area does not prove collinearity (for example a bow-tie).
        if any(dx * (point[1] - start[1]) != dy * (point[0] - start[0]) for point in ring):
            raise ValueError("Body component is neither a valid polygon nor provably collinear")
        geometries.append(LineString((min(ring), max(ring))))
    return unary_union(geometries)


def _group_relations(group: GroupProjection, sources: tuple, complete: bool, reference: dict,
                     axes: list, cells: list, plane: AnalysisPlane, budget: int) -> dict:
    """Keep each original group's area, position and direction availability independent."""
    channels = {"grid_reference": _reading(reference["status"], ";".join(reference["reasons"]),
                                           grid_id=reference["grid_id"], reference=reference)}
    base = {"group_id": group.group_id, "source_ids": list(group.source_refs),
            "body_complete": complete, "channels": channels}
    if group.components is None or group.status in {"missing", "not_available"}:
        for channel in CHANNELS[1:]:
            channels[channel] = _reading("not_available", group.explanation or "group_body_projection_is_missing")
        return base
    if group.status not in {"available", "computed", "established", "partial"}:
        for channel in CHANNELS[1:]:
            channels[channel] = _reading("invalid", group.explanation or "group_body_projection_is_invalid")
        return base
    complete = complete and group.status != "partial"
    base["body_complete"] = complete
    try:
        geometry = _body_shape(group.components)
    except (ValueError, TypeError, IndexError) as error:
        for channel in CHANNELS[1:]:
            channels[channel] = _reading("invalid", str(error))
        return base
    base["geometry"] = mapping(geometry)
    zero_area = geometry.area == 0
    if zero_area:
        base["body_components"] = group.components
    group_area = geometry.area if complete else None
    entries, candidate_entries, u_entries, v_entries, direction_pieces = [], [], [], [], []
    reliable_cells, direction_cells = [], []
    position_cells = {"UAxes": [], "VAxes": []}
    for cell, polygon in cells:
        domain = geometry.intersection(polygon)
        if domain.is_empty:
            continue
        entry = {"cell_id": cell["cell_id"], "intersection": mapping(domain), "area_m2": domain.area,
                 "group_share": domain.area / group_area if group_area else None,
                 "axis_families": cell["axis_families"], "status": cell["status"], "reasons": cell["reasons"]}
        if cell["status"] != "computed":
            candidate_entries.append(entry)
            continue
        entries.append(entry)
        if domain.area == 0:
            continue
        reliable_cells.append(polygon)
        u_entry, v_entry = _position_entry(cell, domain, "UAxes"), _position_entry(cell, domain, "VAxes")
        for family, entry, position_entries in (("UAxes", u_entry, u_entries), ("VAxes", v_entry, v_entries)):
            if entry["status"] == "computed":
                position_entries.append(entry)
                position_cells[family].append(polygon)
        # W or coincident sources remain in lineage; they cannot silently become a two-family frame.
        paired = (u_entry["status"] == v_entry["status"] == "computed"
                  and not cell["axis_families"]["WAxes"]
                  and len(cell["boundary_axes"]) == 4)
        if paired:
            direction_pieces.append((cell, domain, u_entry, v_entry))
            direction_cells.append(polygon)
    reliable_union, uncovered = _covered_domain(geometry, reliable_cells)
    coverage_complete = complete and not zero_area and uncovered.area == 0
    coverage = ((1.0 if coverage_complete else reliable_union.area / group_area)
                if group_area and reference["source_relative_complete"] else None)
    area_reasons = []
    if zero_area:
        area_reasons.append("zero_area_body_has_no_area_ratios_or_means")
    if not complete or not reference["source_relative_complete"]:
        area_reasons.append("body_or_source_relative_reference_is_incomplete")
    # A known axis inventory does not certify every local cell's admission.
    # Zero-area contacts do not leave any occupied area distribution unknown.
    if any(entry["area_m2"] > 0 for entry in candidate_entries):
        area_reasons.append("local_cell_admission_is_incomplete")
    area_status = "partial" if area_reasons else "computed"
    channels["bay_overlap"] = _reading(area_status,
        ";".join(area_reasons),
        group_area_m2=group_area, known_geometry_area_m2=geometry.area, entries=entries,
        candidate_intersections=candidate_entries, covered_area_m2=reliable_union.area,
        coverage=coverage, coverage_complete=coverage_complete, unestablished_geometry=mapping(uncovered),
        remainder_meaning="local_reference_not_established; not automatically outside_the_building_grid",
        maximum_bay_share=max((entry["group_share"] for entry in entries), default=None)
            if group_area and area_status == "computed" else None)
    for channel, family, position_entries in (("axis_position_u", "UAxes", u_entries),
                                               ("axis_position_v", "VAxes", v_entries)):
        position_union, remaining = _covered_domain(geometry, position_cells[family])
        # Facts-only domains exclude this family's admitted pair domain, even when
        # the other family has different validity or a candidate contains residual axes.
        pair_reference = unary_union(position_cells[family])
        for cell, polygon in cells:
            domain = geometry.intersection(polygon).difference(pair_reference)
            if not domain.is_empty:
                position_entries.append(_position_entry(cell, domain, family,
                    [record for record, _, _ in axes], reference["untrusted_axes"]))
        open_domain = geometry.difference(unary_union([polygon for _, polygon in cells])).difference(pair_reference)
        if not open_domain.is_empty:
            position_entries.append(_position_entry(None, open_domain, family,
                [record for record, _, _ in axes], reference["untrusted_axes"]))
        valid = not position_union.is_empty
        known_distances = any(entry["axes"] for entry in position_entries)
        status = ("computed" if complete and not zero_area and remaining.area == 0
                  else "partial" if valid or known_distances else "not_available")
        reason = "zero_area_body_has_no_area_ratios_or_means" if zero_area else "paired_position_reference_is_not_complete"
        channels[channel] = _reading(status, "" if status == "computed" else reason,
            entries=position_entries, group_area_m2=group_area, covered_area_m2=position_union.area,
            coverage=(1.0 if remaining.area == 0 else position_union.area / group_area) if group_area else None,
            unestablished_geometry=mapping(remaining))
    axis = _group_axis(sources, plane)
    direction_union, direction_remainder = _covered_domain(geometry, direction_cells)
    if zero_area:
        reason = "zero_area_body_has_no_area_ratios_or_means"
        channels["direction_coverage"] = _reading("not_available", reason, coverage=None,
            coverage_complete=False, domain=mapping(direction_union), covered_area_m2=0,
            group_area_m2=group_area, unestablished_geometry=mapping(direction_remainder))
        channels["direction_deviation"] = _reading("not_available", reason, axis=axis,
            covered_mean_degrees=None, whole_group_mean_degrees=None)
        return base
    if axis["status"] != "computed":
        channels["direction_coverage"] = _reading("not_available", axis["reason"], coverage=None, domain=None,
                                                 geometric_paired_domain=mapping(direction_union))
        channels["direction_deviation"] = _reading(axis["status"], axis["reason"], axis=axis,
            covered_mean_degrees=None, whole_group_mean_degrees=None)
        return base
    direction_complete = complete and direction_remainder.area == 0
    direction_coverage = (1.0 if direction_complete else direction_union.area / group_area) if group_area else None
    channels["direction_coverage"] = _reading("computed" if direction_complete else "partial" if direction_pieces else "not_available",
        "" if direction_complete else "paired_direction_domain_does_not_cover_the_complete_group",
        domain=mapping(direction_union) if reference["source_relative_complete"] else None,
        known_paired_domain=mapping(direction_union), covered_area_m2=direction_union.area,
        group_area_m2=group_area,
        coverage=direction_coverage if reference["source_relative_complete"] else None,
        coverage_complete=direction_complete,
        unestablished_geometry=mapping(direction_remainder))
    if not direction_pieces:
        channels["direction_deviation"] = _reading("not_available", "no_reliable_positive_area_direction_domain",
            axis=axis, covered_mean_degrees=None, whole_group_mean_degrees=None)
        return base
    try:
        result = _integrate_direction(direction_pieces, axis["main_angle_degrees"], budget,
                                      axis_lines={record["axis_id"]: line for record, line, _ in axes})
    except (GEOSException, ArithmeticError, ValueError) as error:
        # A numerical integration failure must not erase known area/position evidence.
        result = _reading("not_available", "direction_integration_failed:" + str(error),
                          covered_mean_degrees=None)
    result["axis"] = axis
    result["whole_group_mean_degrees"] = result.get("covered_mean_degrees") if direction_complete else None
    if result["status"] == "computed" and not direction_complete:
        result["status"], result["reason"] = "partial", "mean_refers_only_to_the_covered_occupied_domain"
    channels["direction_deviation"] = result
    return base


__all__ = ["ALGORITHM_VERSION", "CHANNELS", "INTEGRATION_MAX_TRIANGLES",
           "calculate_group_grid_alignment", "read_axis_position"]
