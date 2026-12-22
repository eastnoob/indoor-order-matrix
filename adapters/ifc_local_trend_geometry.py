"""Conservative IFC wall geometry readers for local trend adaptation."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from fractions import Fraction
from math import atan2, cos, hypot, inf, isfinite, nextafter, sin, tau, ulp
from numbers import Real

import numpy as np
from typing import Any

from shapely.affinity import affine_transform
from shapely.errors import GEOSException
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box, mapping, shape
from shapely.ops import unary_union

from .ifc_analysis_geometry import _entity_ref, _identity_context, read_selected_analysis
from .ifc_wall_direction import estimate_surface_pca_axis

if __package__ == "adapters":
    from features.analysis_substitute_discovery import resolve_function_substitute
    from features.confirmed_analysis_scope import ConfirmedAnalysisScope
    from features.field_core import fingerprint_evidence_dependency
    from features.geometry_views import _project_to_plane, projected_triangle_components
    from features.group_local_trend_inputs import SelectedMemberAnalysis, _components
    from features._semantic_enclosure import _kind, _source_uncertainty_refusal
    from features.scene_contract import AnalysisPlane
    from features.group_local_trend_wall_geometry import (
        AnalyticCircleCarrier, AnalyticLineCarrier, OriginalWallFact, SupportInterval,
        canonicalize_wall_support, metric_line_parameter,
    )
else:
    from ..features.analysis_substitute_discovery import resolve_function_substitute
    from ..features.confirmed_analysis_scope import ConfirmedAnalysisScope
    from ..features.field_core import fingerprint_evidence_dependency
    from ..features.geometry_views import _project_to_plane, projected_triangle_components
    from ..features.group_local_trend_inputs import SelectedMemberAnalysis, _components
    from ..features._semantic_enclosure import _kind, _source_uncertainty_refusal
    from ..features.scene_contract import AnalysisPlane
    from ..features.group_local_trend_wall_geometry import (
        AnalyticCircleCarrier, AnalyticLineCarrier, OriginalWallFact, SupportInterval,
        canonicalize_wall_support, metric_line_parameter,
    )


def read_ifc_member_analysis(entity, *, member_id, substitute_id, source_id, length_scale,
                             world_transform, placement_error=None):
    """Bind every selected Analysis representation/item to one original trend member."""
    entity_owner = getattr(entity, "GlobalId", None)
    if not entity_owner or entity_owner != source_id:
        raise ValueError("exact Analysis source identity disagrees with the original IFC product")
    meshes, parts, failures, refs, _, complete = read_selected_analysis(
        entity, source_id=source_id, length_scale=length_scale, world_transform=world_transform,
        placement_error=placement_error)
    return SelectedMemberAnalysis(member_id, substitute_id, meshes, parts, failures, refs, complete, entity_owner)


def bind_selected_member_analysis(scope, selections):
    """Install exact meshes into the confirmed scope's existing exclusive trend targets."""
    if not isinstance(scope, ConfirmedAnalysisScope):
        raise TypeError("exact trend binding requires a ConfirmedAnalysisScope")
    scene = scope.metric_scene
    admitted = {member for group in scene.authored_groups if group.id in scope.admitted_group_ids
                for member in group.member_refs}
    updates, added = {}, {}
    selections = tuple(selections)
    if any(selection.member_id not in admitted for selection in selections):
        raise ValueError("exact trend binding requires an admitted original member")
    if len({selection.member_id for selection in selections}) != len(selections):
        raise ValueError("duplicate exact Analysis member binding")
    owners = {source.id: source for source in scene.source_objects}
    originals = {source.id: source for source in scope.original_scene.source_objects}
    existing = {mesh.id: mesh for mesh in scene.geometries}
    consumers = {}
    for source in scene.source_objects:
        for binding in source.factual_properties.get("OM_FunctionSubstitutes", ()):
            if isinstance(binding, Mapping):
                consumers.setdefault(binding.get("substitute_id"), []).append((source.id, binding.get("consumer")))
    for selection in selections:
        original = originals.get(selection.member_id)
        owner = owners.get(selection.member_id)
        if original is None or owner is None or original.source_id != selection.source_id or owner.source_id != selection.source_id:
            raise ValueError("exact Analysis selection must match the admitted original IFC owner")
        if not selection.complete:
            continue
        binding = resolve_function_substitute(scene, selection.member_id, "trend")
        if (binding.get("status") != "accepted" or binding.get("substitute_source_object_id") != selection.substitute_id
                or consumers.get(selection.substitute_id) != [(selection.member_id, "trend")]):
            raise ValueError("exact Analysis selection needs an exclusive typed trend substitute")
        if not selection.meshes:
            raise ValueError("complete exact Analysis selection must contain source meshes")
        target = owners[selection.substitute_id]
        refs = tuple(mesh.id for mesh in selection.meshes)
        for mesh in selection.meshes:
            if mesh.id in existing or mesh.id in added:
                if existing.get(mesh.id, added.get(mesh.id)) != mesh:
                    raise ValueError("exact Analysis source mesh identity conflicts with existing geometry")
            else:
                added[mesh.id] = mesh
        updates[target.id] = replace(target, geometry_refs=refs,
            provenance={**target.provenance, "exact_selected_representation_refs": selection.selected_refs,
                        "exact_analysis_owner_source_id": selection.source_id,
                        "exact_analysis_selection": "complete"})
        # The original Body remains the scope owner. Only the existing trend target and its audit binding change.
        properties = dict(owner.factual_properties)
        properties["OM_FunctionSubstitutes"] = tuple(
            {**record, "provenance": {**record["provenance"], "geometry_refs": refs,
                                     "exact_selected_representation_refs": selection.selected_refs}}
            if isinstance(record, Mapping) and record.get("substitute_id") == target.id and record.get("consumer") == "trend"
            else record for record in properties["OM_FunctionSubstitutes"])
        updates[owner.id] = replace(owner, factual_properties=properties)
    if not updates:
        return scope
    metric_scene = replace(scene, geometries=(*scene.geometries, *added.values()),
                           source_objects=tuple(updates.get(source.id, source) for source in scene.source_objects))
    # Preserve the authoritative scope receipt and separately bind the new metric-scene content.
    exact_fingerprint = fingerprint_evidence_dependency(tuple(sorted(selections, key=lambda item: item.member_id)))
    return replace(scope, metric_scene=metric_scene,
                   binding={**scope.binding, "exact_trend_selection": exact_fingerprint},
                   content_fingerprint=fingerprint_evidence_dependency({"confirmed_body_scope": scope.content_fingerprint,
                                                                        "metric_trend_selection": exact_fingerprint}))


def _line_from_mapping(value: Mapping[str, Any], source_ref: str) -> AnalyticLineCarrier | None:
    """Decode an explicitly authored finite line without geometric guessing."""
    if value.get("kind") not in {"line", "polyline_segment"}:
        return None
    if "start" not in value or "end" not in value:
        return None
    return AnalyticLineCarrier(
        tuple(value["start"]),
        tuple(value["end"]),
        str(value.get("source_ref", source_ref)),
        float(value.get("parameter_start", 0.0)),
        float(value["parameter_end"]) if value.get("parameter_end") is not None else None,
    )


def _polyline_from_mapping(value: Mapping[str, Any], source_ref: str) -> tuple[AnalyticLineCarrier, ...]:
    """Decode each finite segment of an explicitly authored polyline."""
    if value.get("kind") not in {"polyline", "indexed_polyline", "composite"}:
        return ()
    points = tuple(value.get("points", ()))
    if len(points) < 2:
        return ()
    return tuple(
        AnalyticLineCarrier(
            tuple(points[index]),
            tuple(points[index + 1]),
            str(value.get("source_ref", source_ref)) + f":segment-{index}",
        )
        for index in range(len(points) - 1)
    )


def _circle_from_mapping(value: Mapping[str, Any], source_ref: str) -> AnalyticCircleCarrier | None:
    """Decode an explicitly authored circle or trimmed arc."""
    if value.get("kind") not in {"circle", "circular_arc"}:
        return None
    return AnalyticCircleCarrier(
        tuple(value["center"]),
        float(value["radius"]),
        float(value["start_angle"]),
        float(value["end_angle"]),
        str(value.get("source_ref", source_ref)),
        periodic=bool(value.get("periodic", False)),
        sense=int(value.get("sense", 1)),
        source_parameters=tuple(value.get("source_parameters", ())),
        angular_span=float(value["angular_span"]) if value.get("angular_span") is not None else None,
    )


def _strict_prism_axis(record: Mapping[str, Any]) -> AnalyticLineCarrier | None:
    """Accept a strict prism only when actual vertices and faces are supplied."""
    mesh = record.get("mesh")
    if not isinstance(mesh, Mapping):
        return None
    vertices = tuple(tuple(point) for point in mesh.get("vertices", ()))
    faces = tuple(tuple(face) for face in mesh.get("faces", ()))
    return prove_strict_prism_axis(
        vertices,
        faces,
        source_ref=str(mesh.get("source_ref", record.get("wall_id", "wall"))),
    )


def prove_strict_prism_axis(vertices, faces, *, source_ref):
    """Prove all six faces of an upright non-square box in the common frame."""
    if len(vertices) < 8 or len(faces) < 6 or not all(
        len(vertex) == 3 and all(isinstance(value, Real) and not isinstance(value, bool) and isfinite(value)
                                 for value in vertex) for vertex in vertices
    ):
        return None
    if any(len(face) < 3 or any(type(index) is not int or index < 0 or index >= len(vertices) for index in face)
           for face in faces):
        return None
    hull = MultiPoint([point[:2] for point in vertices]).convex_hull
    if hull.geom_type != "Polygon" or len(hull.exterior.coords) != 5:
        return None
    exact = tuple(tuple(Fraction(value) for value in point) for point in vertices)
    corners = tuple(tuple(map(Fraction, point)) for point in tuple(hull.exterior.coords)[:4])
    origin, first, opposite, second = corners
    u, v = tuple(b - a for a, b in zip(origin, first)), tuple(b - a for a, b in zip(origin, second))
    u2, v2 = sum(item * item for item in u), sum(item * item for item in v)
    if (sum(a * b for a, b in zip(u, v)) != 0 or u2 == v2
            or opposite != tuple(a + b + c for a, b, c in zip(origin, u, v))):
        return None
    zmin, zmax = min(point[2] for point in exact), max(point[2] for point in exact)
    if zmax == zmin:
        return None
    # Use exact coordinates for face assignment, then require each normalized face to cover the unit tile once.
    local = tuple((sum((point[i] - origin[i]) * u[i] for i in range(2)) / u2,
                   sum((point[i] - origin[i]) * v[i] for i in range(2)) / v2,
                   (point[2] - zmin) / (zmax - zmin)) for point in exact)
    if any(any(not 0 <= coordinate <= 1 for coordinate in point) for point in local):
        return None
    surfaces = {(dimension, plane): [] for dimension in range(3) for plane in (0, 1)}
    if set(index for face in faces for index in face) != set(range(len(vertices))):
        return None
    for face in faces:
        points = tuple(local[index] for index in face)
        if len(set(points)) != len(points):
            return None
        matches = [(dimension, plane) for dimension, plane in surfaces if all(point[dimension] == plane for point in points)]
        if len(matches) != 1:
            return None
        key = matches[0]
        flat = [tuple(value for dimension, value in enumerate(point) if dimension != key[0]) for point in points]
        piece = Polygon(flat)
        if not piece.is_valid or piece.area <= 0:
            return None
        if any(piece.intersection(existing).area > 0 for existing in surfaces[key]):
            return None
        surfaces[key].append(piece)
    unit_square = Polygon(((0, 0), (1, 0), (1, 1), (0, 1)))
    if any(not pieces or not unary_union(pieces).equals(unit_square) for pieces in surfaces.values()):
        return None
    long_edge, half_width = (u, v) if u2 > v2 else (v, u)
    start = tuple(a + b / 2 for a, b in zip(origin, half_width))
    end = tuple(a + b for a, b in zip(start, long_edge))
    endpoints = sorted((tuple(map(float, start)), tuple(map(float, end))))
    return AnalyticLineCarrier(*endpoints, source_ref, kind="derived_prismatic_wall_longitudinal_axis")


def _axis_mapping(value, wall_id):
    """Accept explicit transported analytic carriers or the scalar source wire format."""
    if isinstance(value, (tuple, list)) and all(isinstance(item, (AnalyticLineCarrier, AnalyticCircleCarrier)) for item in value):
        return tuple(value)
    if not isinstance(value, Mapping):
        return ()
    segments = _polyline_from_mapping(value, wall_id)
    if segments:
        return segments
    single = _line_from_mapping(value, wall_id) or _circle_from_mapping(value, wall_id)
    return (single,) if single else ()


def _support_item(item, carriers, source_refs):
    """Validate explicit carrier stations without guessing a multi-carrier assignment."""
    carrier_ref = item.get("carrier_ref")
    carrier = next((candidate for candidate in carriers if candidate.source_ref == carrier_ref), None)
    if carrier is None:
        raise ValueError("unresolved_support_carrier_mapping")
    if item.get("full_carrier") is True:
        return SupportInterval(carrier_ref, 0., carrier.length, tuple(item.get("source_refs", source_refs)),
                               tuple(item.get("ring_refs", ())), "full_finite_carrier")
    start, end = sorted((float(item["start"]), float(item["end"])))
    periodic = isinstance(carrier, AnalyticCircleCarrier) and carrier.periodic
    if (not periodic and (start < 0 or end > carrier.length)) or (periodic and end - start > carrier.length):
        raise ValueError("support_station_outside_finite_carrier")
    return SupportInterval(carrier_ref, item["start"], item["end"], tuple(item.get("source_refs", source_refs)),
                           tuple(item.get("ring_refs", ())), item.get("contact_kind", "positive_length"))


def _raw_wall(record):
    """Prepare source carriers and explicit interval evidence before geometric union."""
    wall_id = str(record.get("wall_id") or record.get("id") or "")
    if not wall_id:
        raise ValueError("wall_id is required")
    source_refs = tuple(str(item) for item in record.get("source_refs", (wall_id,)))
    failures = []
    direction_diagnostics = list(record.get("representation_failures", ()))
    carriers, proof, direction_estimation = (), None, None
    try:
        carriers = _axis_mapping(record.get("axis"), wall_id)
        if carriers:
            proof = "native_ifc_axis"
    except (ValueError, TypeError, KeyError, OverflowError) as error:
        direction_diagnostics.append({"reason": "wall_direction_decode_failed", "detail": str(error)})
    try:
        patch = record.get("longitudinal_patch")
        if not carriers and isinstance(patch, Mapping) and patch.get("source_ref") and patch.get("role") == "longitudinal_wall_surface":
            carriers = _axis_mapping(patch.get("carrier"), str(patch["source_ref"]))
            if carriers:
                proof = "source_bound_longitudinal_wall_surface"
        if not carriers:
            fallback = _strict_prism_axis(record)
            if fallback is not None:
                carriers, proof = (fallback,), "derived_prismatic_wall_longitudinal_axis"
            elif isinstance(record.get("mesh"), Mapping):
                mesh = record["mesh"]
                fallback, direction_estimation = estimate_surface_pca_axis(
                    mesh.get("vertices", ()), mesh.get("faces", ()),
                    source_ref=mesh.get("source_ref", wall_id))
                if fallback is not None:
                    carriers, proof = (fallback,), fallback.kind
        if len({item.source_ref for item in carriers}) != len(carriers):
            failures.append({"reason": "ambiguous_duplicate_axis_source_ref"})
            carriers = ()
    except (ValueError, TypeError, KeyError, OverflowError) as error:
        failures.append({"reason": "wall_direction_decode_failed", "detail": str(error)})
    if not carriers:
        failures.extend(direction_diagnostics)
        failures.append({"reason": "unsupported_wall_direction"})
    intervals = []
    for item in record.get("support_intervals", ()):
        try:
            intervals.append(_support_item(item, carriers, source_refs))
        except (ValueError, TypeError, KeyError, AttributeError) as error:
            failures.append({"reason": str(error), "support": item})
    return wall_id, source_refs, carriers, intervals, proof, failures, direction_estimation, direction_diagnostics


def _clipped_coordinates(geometry):
    """Read the vertices where an affine height function can reach an extremum."""
    if geometry.is_empty:
        return ()
    if geometry.geom_type == "Polygon":
        return tuple(geometry.exterior.coords)
    if geometry.geom_type in {"Point", "LineString"}:
        return tuple(geometry.coords)
    return tuple(point for part in geometry.geoms for point in _clipped_coordinates(part))


def _triangle_height_extrema(points, region, *, ring_contact):
    """Lift clipped planar points to one source triangle's common-up coordinates."""
    a, b, c = points
    ab, ac = tuple(q - p for p, q in zip(a, b)), tuple(q - p for p, q in zip(a, c))
    determinant = ab[0] * ac[1] - ab[1] * ac[0]
    if determinant:
        clipped = Polygon(tuple(point[:2] for point in points)).intersection(region)
        if not _positive_components(clipped, 1 if ring_contact else 2):
            return ()
        lower, upper = min(point[2] for point in points), max(point[2] for point in points)
        # A point clipped inside a triangle cannot exceed its vertex heights.
        # Clamp only this mathematical bound to contain interpolation roundoff.
        return tuple(min(upper, max(lower, a[2] +
                         ((x - a[0]) * (ab[2] * ac[1] - ac[2] * ab[1])
                          + (y - a[1]) * (ab[0] * ac[2] - ac[0] * ab[2])) / determinant))
                     for x, y in _clipped_coordinates(clipped))
    # A vertical triangle has several heights over one plan coordinate. Its
    # intersecting source edges contain the upper and lower extrema.
    if not _positive_components(MultiPoint(tuple(point[:2] for point in points)).convex_hull.intersection(region), 1):
        return ()
    values = []
    for start, end in ((a, b), (b, c), (c, a)):
        if start[:2] == end[:2]:
            if region.covers(Point(start[:2])):
                values.extend((start[2], end[2]))
            continue
        edge = LineString((start[:2], end[:2]))
        values.extend(start[2] + (end[2] - start[2]) * edge.project(Point(x, y), normalized=True)
                      for x, y in _clipped_coordinates(edge.intersection(region)))
    return tuple(values)


def _triangle_plane(points):
    """Find the exact plane of a nondegenerate triangle in represented source coordinates."""
    origin, first, last = points
    u, v = (tuple(value - base for value, base in zip(point, origin)) for point in (first, last))
    normal = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    scale = max(normal, key=abs)
    if not scale:
        return None
    normal = tuple(value / scale for value in normal)
    return normal, sum(value * coordinate for value, coordinate in zip(normal, origin))


def _convex_shell_faces(triangles, planes, indices):
    """Prove one closed, nonflat facet cover with no coincident surface area."""
    coordinates = {point for index in indices for point in triangles[index]}
    facets = {}
    for index in indices:
        facets.setdefault(planes[index], []).append(triangles[index])
    for (normal, offset), faces in facets.items():
        sides = {sum(value * coordinate for value, coordinate in zip(normal, point)) - offset
                 for point in coordinates}
        # Each source facet must bound the entire shell from one side and have
        # a vertex strictly behind it. This excludes flat and folded shells.
        if min(sides) < 0 < max(sides) or not any(sides):
            return False
        drop = max(range(3), key=lambda axis: abs(normal[axis]))
        tiles = []
        for face in faces:
            tile = Polygon(tuple(tuple(value for axis, value in enumerate(point) if axis != drop) for point in face))
            if not tile.is_valid or tile.area <= 0 or any(tile.intersection(other).area > 0 for other in tiles):
                return False
            tiles.append(tile)
    return True


def _closed_convex_body(triangles):
    """Recognize nondegenerate convex source shells by exact edges and supporting facets."""
    triangles = tuple(tuple(tuple(map(Fraction, point)) for point in face) for face in triangles)
    if len({frozenset(face) for face in triangles}) != len(triangles):
        return False
    planes = tuple(_triangle_plane(face) for face in triangles)
    if any(plane is None for plane in planes):
        return False
    edges = {}
    for index, (a, b, c) in enumerate(triangles):
        for edge in ((a, b), (b, c), (c, a)):
            # IFC can repeat coordinates in face-local vertex pools. Geometric
            # edges still have to meet exactly twice within a source shell.
            edges.setdefault(frozenset(edge), []).append(index)
    if any(len(incident) != 2 for incident in edges.values()):
        return False
    neighbors = [set() for _ in triangles]
    for first, second in edges.values():
        neighbors[first].add(second)
        neighbors[second].add(first)
    remaining = set(range(len(triangles)))
    while remaining:
        frontier = [remaining.pop()]
        component = []
        while frontier:
            face = frontier.pop()
            component.append(face)
            connected = remaining.intersection(neighbors[face])
            remaining.difference_update(connected)
            frontier.extend(connected)
        if not _convex_shell_faces(triangles, planes, component):
            return False
    return True


def _wall_body_outline(component_groups):
    """Combine complete per-mesh footprints, refusing missing or invalid components."""
    parts = []
    for components in component_groups:
        if not components:
            return None
        parts.extend(Polygon(part["exterior"], part["holes"]) for part in components)
    if not parts or not all(part.is_valid and part.area > 0 for part in parts):
        return None
    return unary_union(parts)


def _mesh_outline_matches(vertices, faces, face_counts, body):
    """Reconstruct the official footprint independently from the actual plane-local mesh."""
    # The neutral view projects each source separately before the wall union.
    # Preserve those overlay boundaries, including any per-mesh precision retry.
    if (not isinstance(face_counts, (tuple, list))
            or any(type(count) is not int or count <= 0 for count in face_counts)
            or sum(face_counts) != len(faces)):
        return False
    groups = []
    start = 0
    for count in face_counts:
        groups.append(projected_triangle_components(vertices, faces[start:start + count]))
        start += count
    outline = _wall_body_outline(groups)
    return outline is not None and outline.equals(body)


def _related_line_height(mesh, plane_record, body, body_ref, carriers, mapped_contacts):
    """Measure related source-surface up span without imposing global solid convexity."""
    if not (body is not None and _height_source_in_frame(mesh, plane_record)
            and mesh.get("body_projection_ref") == body_ref and mapped_contacts and _same_line_group(carriers)):
        return None
    try:
        vertices = tuple(tuple(point) for point in mesh["vertices"])
        faces = tuple(tuple(face) for face in mesh["faces"])
        if not vertices or not faces or any(
            len(vertex) != 3 or any(not isinstance(value, Real) or isinstance(value, bool) or not isfinite(value)
                                    for value in vertex) for vertex in vertices
        ) or any(len(face) != 3 or any(type(index) is not int or not 0 <= index < len(vertices)
                                      for index in face) for face in faces):
            return None
    except (KeyError, TypeError, ValueError):
        return None
    triangles = tuple(tuple(vertices[index] for index in face) for face in faces)
    if (len({frozenset(face) for face in triangles}) != len(triangles)
            or any(_triangle_plane(face) is None for face in triangles)):
        return None
    if not _mesh_outline_matches(vertices, faces, mesh.get("body_face_counts", (len(faces),)), body):
        return None

    # The plan filter qualifies only the footprint. Even a vertical line or a
    # sub-threshold sliver can supply a genuine extremum over a mapped contact.
    projected = tuple(MultiPoint(tuple(point[:2] for point in face)).convex_hull for face in triangles)
    values = []
    seen = set()
    for _, _, piece in mapped_contacts:
        if piece.wkb in seen:
            continue
        seen.add(piece.wkb)
        ring_contact = piece.geom_type == "LineString"
        for face, projection in zip(triangles, projected):
            # Clip in the original common XY frame. Rotating an almost vertical
            # face into a PCA frame can amplify cancellation in height lifting.
            if not projection.intersects(piece):
                continue
            values.extend(_triangle_height_extrema(face, piece, ring_contact=ring_contact))
    if not values or not all(map(isfinite, values)):
        return None
    return max(values) - min(values)


def _height_source_in_frame(mesh, plane_record):
    """Require a metric source mesh identified in the same declared analysis frame."""
    if not isinstance(mesh, Mapping) or mesh.get("units") != "m" or not mesh.get("source_ref"):
        return False
    try:
        return AnalysisPlane.from_dict(mesh["analysis_plane"]) == AnalysisPlane.from_dict(plane_record)
    except (KeyError, TypeError, ValueError):
        return False


def _finish_wall(record, raw, *, scope, coverage, body=None, body_ref=None, mapped_contacts=()):
    """Canonicalize retained supports and preserve the original source interval audit."""
    wall_id, source_refs, carriers, intervals, proof, failures, direction_estimation, direction_diagnostics = raw
    unresolved = []
    canonical, union = canonicalize_wall_support(carriers, tuple(intervals), unresolved_intervals=unresolved)
    failures.extend({"reason": "unrepresentable_canonical_wall_support", "support": interval.to_dict()}
                    for interval in unresolved)
    support_status = "computed" if union and not failures else "partial" if union else "not_available"
    mesh = record.get("mesh")
    plane = record.get("analysis_plane")
    try:
        height = _related_line_height(mesh, plane, body, body_ref, carriers, mapped_contacts)
    except GEOSException:
        height = None
    height_proof = "common_up_on_mapped_physical_body" if height is not None else None
    if (union and "domain_ref" not in coverage and proof == "derived_prismatic_wall_longitudinal_axis"
            and _height_source_in_frame(mesh, plane)):
        elevations = tuple(point[2] for point in mesh["vertices"])
        height = max(elevations) - min(elevations)
        height_proof = "uniform_up_span_of_proved_prism_in_supplied_common_frame"
    if height is not None:
        # Proven geometric spans may retain NumPy scalar types. Normalize only
        # this producer-owned result before the neutral kernel's strict boundary.
        height = float(height)
        if not isfinite(height) or height < 0:
            height, height_proof = None, None
    height_source = mesh.get("source_ref", carriers[0].source_ref) if height is not None else None
    if union and height is None:
        failures.append({"reason": "unproven_related_wall_height"})
    status = ("not_evaluated" if scope == "excluded" else "computed" if support_status == "computed" and height is not None
              else "partial" if canonical or height is not None else "not_available")
    return OriginalWallFact(wall_id, status, canonical, union, height, (proof,) if proof else (),
                            {**dict(record.get("coverage", {})), **coverage, "scope_status": scope,
                             "metric_endpoint_policy": "finite_analytic_endpoints_v1", "support_status": support_status,
                             "total_supported_length_m": sum(item.length for item in union) if support_status == "computed" else None,
                             "height_status": "computed" if height is not None else "not_available", "height_source_ref": height_source,
                             "height_proof": height_proof,
                              "wall_geometry_policy": "related_body_longitudinal_projection_surface_up/2",
                              "height_measurement": "related_source_surface_up_span",
                              "direction_source_diagnostics": tuple(direction_diagnostics),
                             # Canonical JSON erases NumPy scalar identity; this
                             # policy also invalidates pre-normalization caches.
                             "height_scalar_policy": "proved_finite_builtin_float/1",
                             "declared_height_audit": {"value_m": record.get("height_m"), "source_ref": record.get("height_source_ref")},
                             "geometry_precision": record.get("geometry_precision", "exact_binary_input_no_snapping"),
                             **({"direction_estimation": direction_estimation,
                                 "geometry_precision": "exact_source_coordinates_with_estimated_direction"}
                                if direction_estimation is not None else {}),
                             "original_carriers": tuple(item.to_dict() for item in carriers),
                             "original_support_intervals": tuple(item.to_dict() for item in intervals)},
                            tuple(failures), source_refs)


def read_ifc_wall_fact(record: Mapping[str, Any]) -> OriginalWallFact:
    """Canonicalize already source-mapped facts without certifying their physical origin."""
    raw = _raw_wall(record)
    return _finish_wall(record, raw, scope="admitted" if raw[3] else "unresolved", coverage={})


def read_ifc_wall_facts(records):
    """Read and deterministically order pre-mapped original wall roster entries."""
    return tuple(read_ifc_wall_fact(record) for record in sorted(records, key=_wall_identity))


def _wall_identity(record):
    """Return the original wall identity shared by the source records."""
    return str(record.get("wall_id") or record.get("id") or "")


def _source_geometry(record, key, failures):
    """Read a source-identified polygonal physical support geometry in the current plane."""
    evidence = record.get(key)
    if evidence is None:
        return None, None
    try:
        reference = evidence["source_ref"]
        value = evidence["geometry"]
        polygon = value if hasattr(value, "geom_type") else shape(value)
        if not isinstance(reference, str) or not reference or (not polygon.is_empty and (not polygon.is_valid or polygon.geom_type not in {"Polygon", "MultiPolygon"})):
            raise ValueError("expected complete source-identified polygonal support")
        return polygon, reference
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        failures.append({"reason": "invalid_wall_support_source", "role": key, "detail": str(error)})
        return None, None


def _positive_components(geometry, dimension):
    """Collect positive area/length pieces, ignoring points and mixed zero measure."""
    if geometry.is_empty:
        return ()
    if geometry.geom_type == ("Polygon" if dimension == 2 else "LineString"):
        return (geometry,) if (geometry.area if dimension == 2 else geometry.length) > 0 else ()
    return tuple(item for member in getattr(geometry, "geoms", ()) for item in _positive_components(member, dimension))


def _piece_stations(carrier, piece):
    """Get the longitudinal station bounds of one connected physical support piece."""
    coordinates = piece.exterior.coords if piece.geom_type == "Polygon" else piece.coords
    stations = tuple(metric_line_parameter(carrier, tuple(point)) for point in coordinates)
    return min(stations), max(stations)


def _mapped_line_support(carrier, piece, source_polygon, source_ref, ring_ref, *, convex):
    """Transfer stations using a single connected source component and its actual contact."""
    first, last = _piece_stations(carrier, piece)
    start, end = max(0., first), min(carrier.length, last)
    if end <= start:
        return ()
    axis_piece = LineString((carrier.point_at(start), carrier.point_at(end)))
    # A convex source proves that the transverse segment from each contact
    # point to its axis station stays inside that same physical component.
    # Without that proof, only direct axis/contact overlap is certified.
    related = source_polygon if convex else piece
    intervals = []
    for covered in _positive_components(related.intersection(axis_piece), 1):
        first, last = _piece_stations(carrier, covered)
        lower, upper = max(start, first), min(end, last)
        if upper > lower:
            intervals.append(SupportInterval(carrier.source_ref, lower, upper, (source_ref,),
                                             (ring_ref,) if ring_ref else (),
                                             "positive_length_structural_contact" if ring_ref else "positive_area_interior_body"))
    return tuple(intervals)


def _projected_line_support(carrier, piece, source_ref, ring_ref):
    """Project actual related material onto one finite wall direction without filling gaps."""
    first, last = _piece_stations(carrier, piece)
    start, end = max(0., first), min(carrier.length, last)
    if end <= start:
        return ()
    return (SupportInterval(carrier.source_ref, start, end, (source_ref,),
                            (ring_ref,) if ring_ref else (), "related_body_longitudinal_projection"),)


def _line_contact_complete(carriers, intervals, piece):
    """Verify complete station coverage for one previously qualified physical contact."""
    (axis,), coverage = canonicalize_wall_support(carriers, tuple(intervals))
    start, end = _piece_stations(axis, piece)
    if end <= start or len(coverage) != 1:
        return False
    have, = coverage
    if axis.kind != "estimated_surface_pca_wall_longitudinal_axis":
        # Compare native endpoint bounds before normalizing the direction. Exact
        # input-coordinate dot products distinguish a truly short Axis from
        # roundoff such as a rotated end face projecting just below station zero.
        origin = tuple(map(Fraction, axis.start))
        delta = tuple(Fraction(value) - base for value, base in zip(axis.end, origin))
        squared_length = sum(value * value for value in delta)
        coordinates = piece.exterior.coords if piece.geom_type == "Polygon" else piece.coords
        numerators = tuple(sum((Fraction(value) - base) * direction
                               for value, base, direction in zip(point, origin, delta))
                           for point in coordinates)
        if min(numerators) < 0 or max(numerators) > squared_length:
            return False
    # PCA endpoints are reconstructed from normalized source coordinates. Native
    # bounds were checked exactly above, so this operation-level roundoff bound
    # cannot conceal a genuinely short native Axis.
    magnitude = max(abs(start), abs(end), axis.length)
    return ((have.start <= start or _arithmetic_equal(have.start, start, magnitude))
            and (have.end >= end or _arithmetic_equal(have.end, end, magnitude)))


def _physical_contacts(physical, geometry, dimension):
    """Keep each positive contact paired with its own material component."""
    return tuple((piece, component) for component in _positive_components(physical, 2)
                 for piece in _positive_components(component.intersection(geometry), dimension))


def _domain_rings(domain, domain_ref):
    """Enumerate all exterior and interior rings of the confirmed polygon."""
    for index, polygon in enumerate(_positive_components(domain, 2)):
        prefix = f"{domain_ref}:polygon-{index}"
        yield f"{prefix}:outer", LineString(polygon.exterior.coords)
        for hole, interior in enumerate(polygon.interiors):
            yield f"{prefix}:hole-{hole}", LineString(interior.coords)


def _same_line_group(carriers):
    """Recognize multiple segments whose longitudinal mapping uses one precise supporting line."""
    if not carriers or not all(isinstance(item, AnalyticLineCarrier) for item in carriers):
        return False
    canonical, _ = canonicalize_wall_support(carriers, ())
    return len(canonical) == 1


def _station_locus_diagnostic(witness, carriers, pieces, physical, source_ref, ring_ref, failures):
    """Check containment of the locus without asserting a transverse station correspondence."""
    patch, patch_ref = _source_geometry(witness, "physical_patch", failures)
    mapping_ref = witness.get("source_mapping_ref")
    if patch is None or not physical.covers(patch) or not isinstance(mapping_ref, str) or not mapping_ref:
        raise ValueError("missing source-bound physical patch or mapping identity")
    related = unary_union(pieces)
    interval = _support_item({**witness, "source_refs": (source_ref, patch_ref, mapping_ref),
                              "ring_refs": (ring_ref,) if ring_ref else ()}, carriers, (source_ref,))
    carrier = next(item for item in carriers if item.source_ref == interval.carrier_ref)
    if isinstance(carrier, AnalyticLineCarrier):
        segment = LineString((carrier.point_at(interval.start), carrier.point_at(interval.end)))
        if patch.covers(segment) and related.covers(segment):
            return interval, "retained_line_segment"
    elif not ring_ref and related.covers(patch):
        x, y = carrier.center
        radius = carrier.radius
        # Bounding the circle proves locus containment only. The patch can
        # contain physical contact with no certified longitudinal assignment.
        bounds = (nextafter(x - radius, -inf), nextafter(y - radius, -inf),
                  nextafter(x + radius, inf), nextafter(y + radius, inf))
        if all(map(isfinite, bounds)) and patch.covers(box(*bounds)):
            return interval, "retained_circle_extent"
    raise ValueError("related physical patch does not prove the selected analytic stations")


def prepare_wall_support_roster(records, *, domain, domain_ref):
    """Resolve original-wall relevance and source support against one confirmed domain.

    Geometry records are qualified, current-plane Body projections and B4 physical
    sections. A single supporting line measures the longitudinal projection of
    actual material, including full-height Body boundary contacts. Mixed and
    curved carriers retain their separate parameter-mapping requirements.
    """
    domain = domain if hasattr(domain, "geom_type") else shape(domain)
    if not domain_ref or not domain.is_valid or domain.geom_type not in {"Polygon", "MultiPolygon"} or domain.area <= 0:
        raise ValueError("confirmed domain requires a valid named polygon")
    rings = tuple(_domain_rings(domain, domain_ref))
    prepared = []
    seen = set()
    for record in sorted(records, key=_wall_identity):
        raw = _raw_wall({**record, "support_intervals": ()})
        wall_id, _, carriers, intervals, _, failures, _, _ = raw
        if wall_id in seen:
            raise ValueError(f"duplicate original wall source: {wall_id}")
        seen.add(wall_id)
        body, body_ref = _source_geometry(record, "body_projection", failures)
        cut, cut_ref = _source_geometry(record, "physical_section", failures)
        contacts = []
        if body is not None:
            interior = _physical_contacts(body, domain, 2)
            if interior:
                contacts.append((interior, body, body_ref, None))
            # A selected cut can cross a window while sill/header material
            # still touches the domain boundary in the complete source Body.
            for ring_ref, ring in rings:
                boundary = _physical_contacts(body, ring, 1)
                if boundary:
                    contacts.append((boundary, body, body_ref, ring_ref))
        if cut is not None:
            for ring_ref, ring in rings:
                related = _physical_contacts(cut, ring, 1)
                if related:
                    contacts.append((related, cut, cut_ref, ring_ref))
        contact_audit, mapped_contacts = [], []
        single_line = _same_line_group(carriers)
        line_carriers = tuple(carrier for carrier in carriers if isinstance(carrier, AnalyticLineCarrier))
        for contact_components, physical, source_ref, ring_ref in contacts:
            mapped, witnesses, component_mappings = [], [], []
            for piece, component in contact_components:
                piece_runs = []
                for carrier in line_carriers:
                    runs = (_projected_line_support(carrier, piece, source_ref, ring_ref) if single_line else
                            _mapped_line_support(carrier, piece, component, source_ref, ring_ref, convex=False))
                    piece_runs.extend(runs)
                    mapped_contacts.extend((carrier, interval, piece) for interval in runs)
                zero_measure = single_line and all(
                    end <= start for start, end in (_piece_stations(carrier, piece) for carrier in line_carriers))
                complete = single_line and _line_contact_complete(line_carriers, piece_runs, piece)
                mapped.extend(piece_runs)
                component_mappings.append({"physical_contact": piece.wkt,
                                           "source_component": component.wkt,
                                            "mapping_status": ("zero_longitudinal_measure" if zero_measure else
                                                               "computed" if complete else "partial" if piece_runs else "not_available"),
                                           "source_support_intervals": tuple(run.to_dict() for run in piece_runs)})
            if not single_line:
                pieces = tuple(piece for piece, _ in contact_components)
                for witness in record.get("support_witnesses", ()):
                    if witness.get("source_ref") != source_ref or witness.get("ring_ref") != ring_ref:
                        continue
                    evidence = {"mapping_ref": witness.get("source_mapping_ref"), "carrier_ref": witness.get("carrier_ref")}
                    try:
                        checked_interval, proof = _station_locus_diagnostic(
                            witness, carriers, pieces, physical, source_ref, ring_ref, failures)
                        witnesses.append({**evidence, "proof": proof, "analytic_interval": checked_interval.to_dict()})
                    except (TypeError, KeyError, ValueError) as error:
                        failures.append({"reason": "unresolved_longitudinal_patch_mapping", "detail": str(error),
                                         "source_ref": source_ref, "ring_ref": ring_ref, **evidence})
                if witnesses:
                    failures.append({"reason": "unproven_physical_to_station_mapping",
                                     "source_ref": source_ref, "ring_ref": ring_ref})
            if mapped and any(item["mapping_status"] not in {"computed", "zero_longitudinal_measure"}
                              for item in component_mappings):
                failures.append({"reason": "partial_source_contact_mapping", "source_ref": source_ref, "ring_ref": ring_ref})
            if not mapped and any(item["mapping_status"] != "zero_longitudinal_measure" for item in component_mappings):
                failures.append({"reason": "unresolved_wall_domain_support", "source_ref": source_ref,
                                 "ring_ref": ring_ref})
            intervals.extend(mapped)
            contact_audit.append({"source_ref": source_ref, "ring_ref": ring_ref,
                                  "physical_contacts": tuple(piece.wkt for piece, _ in contact_components),
                                  "component_mappings": tuple(component_mappings),
                                  "station_locus_diagnostics": tuple(witnesses),
                                  "mapped_interval_count": len(mapped)})
        if body is None:
            failures.append({"reason": "missing_original_wall_body_projection"})
        if (body is None and cut is None and record.get("cut_status") not in
                {"below_or_outside_cut", "not_a_source_of_selected_contour"}):
            failures.append({"reason": "wall_cut_source_unresolved"})
        scope = "admitted" if contacts else "unresolved" if body is None or (cut is None and failures) else "excluded"
        if not contacts and body is not None and record.get("cut_status") in {"below_or_outside_cut", "not_a_source_of_selected_contour"}:
            scope = "excluded"
        prepared.append(_finish_wall(record, raw, scope=scope, body=body, body_ref=body_ref,
                          mapped_contacts=tuple(mapped_contacts), coverage={"domain_ref": domain_ref,
                          "domain_ring_refs": tuple(ref for ref, _ in rings), "contacts": tuple(contact_audit),
                          "body_projection_ref": body_ref, "physical_section_ref": cut_ref,
                          "cut_status": record.get("cut_status")}))
    return tuple(prepared)


def _confirmed_b4_sections(scope, enclosure):
    """Qualify B4 source cuts by the precise contour, current plane and selected geometry."""
    candidate = scope.binding.get("candidate_version_id", "")
    if enclosure is None or not candidate.startswith("inferred:"):
        return None, "no_inferred_structural_contour"
    requested_scope = candidate.split(":", 2)[1]
    plane = scope.original_scene.context.analysis_plane
    from_json = type(plane).from_dict
    try:
        observed_plane = enclosure["request"]["analysis_plane"]
        if not isinstance(observed_plane, type(plane)):
            observed_plane = from_json(dict(observed_plane))
        contours = [item for item in enclosure["enclosure_contours"] if item.get("scope_ref") == requested_scope]
        if (observed_plane != plane or len(contours) != 1
                or not shape(contours[0]["geometry"]["geojson"]).equals(shape(scope.scope_polygon))):
            return None, "unresolved_selected_b4_contour"
        rows = {}
        for source in enclosure["sources"]:
            ref = source["source_ref"]
            if ref in rows:
                return None, "duplicate_b4_source_identity"
            rows[ref] = source
        return rows, str(contours[0]["id"])
    except (KeyError, TypeError, ValueError):
        return None, "unresolved_selected_b4_contour"


def prepare_confirmed_wall_support_roster(scope, *, source_directions=(), enclosure=None):
    """Prepare actual neutral Body projections and current source cuts for every original wall."""
    if not isinstance(scope, ConfirmedAnalysisScope):
        raise TypeError("wall support requires a ConfirmedAnalysisScope")
    scene = scope.original_scene
    if scene.context.analysis_length_unit != "m":
        raise ValueError("wall support requires metric neutral geometry")
    plane = scene.context.analysis_plane
    body_projections = _components(scene)
    meshes = {mesh.id: mesh for mesh in scene.geometries}
    rows, contour_ref = _confirmed_b4_sections(scope, enclosure)
    directions = {_wall_identity(record): record for record in source_directions}
    if len(directions) != len(source_directions):
        raise ValueError("duplicate original wall direction source")
    records = []
    for source in scene.source_objects:
        if _kind(source) != "wall" and (source.source_class or "").lower() not in {"ifcwall", "ifcwallstandardcase", "ifcwalltype"}:
            continue
        direction = directions.pop(source.id, {})
        refs = tuple(source.geometry_refs)
        record = {**{key: value for key, value in direction.items()
                     if key not in {"body_projection", "physical_section", "mesh", "analysis_plane"}},
                  "wall_id": source.id, "analysis_plane": plane.to_dict(), "source_refs": tuple(dict.fromkeys(
                     (source.id, *refs, *direction.get("source_refs", ())))),
                  "coverage": {**dict(direction.get("coverage", {})), "analysis_plane": plane.to_dict(),
                               "scope_content_fingerprint": scope.content_fingerprint, "contour_ref": contour_ref}}
        uncertainties = source.uncertainties + tuple(item for item in scene.uncertainties if source.id in item.source_refs)
        if (refs and _kind(source) == "wall" and not _source_uncertainty_refusal(uncertainties)
                and all(meshes.get(ref) is not None and meshes[ref].units == "m" and body_projections.get(ref) for ref in refs)):
            outline = _wall_body_outline(body_projections[ref] for ref in refs)
            if outline is not None:
                body_ref = f"{source.id}:whole-height-body"
                record["body_projection"] = {"source_ref": body_ref, "geometry": mapping(outline)}
            else:
                body_ref = None
            # Reuse complete source triangles in the common frame. Strict proof
            # takes priority; the 3D estimate preserves its separate provenance.
            vertices, faces = [], []
            for ref in refs:
                mesh = meshes[ref]
                faces.extend(tuple(index + len(vertices) for index in face) for face in mesh.triangle_indices)
                # Use the same accumulation order as the official projection:
                # a second matrix implementation can shift a tilted edge by one ulp.
                vertices.extend(_project_to_plane(point, plane) for point in mesh.vertices)
            record["mesh"] = {"vertices": tuple(vertices), "faces": tuple(faces), "source_ref": f"{source.id}:body-mesh",
                              "body_face_counts": tuple(len(meshes[ref].triangle_indices) for ref in refs),
                              "body_projection_ref": body_ref, "analysis_plane": plane.to_dict(), "units": "m"}
        if rows is not None:
            row = rows.get(source.id)
            if (row and row.get("kind") == "wall" and row.get("section_qualified")
                    and tuple(row.get("source", {}).get("geometry_refs", ())) == refs):
                record["physical_section"] = {"source_ref": f"{source.id}:B4:{contour_ref}:physical-section",
                                              "geometry": row["physical_section"]["geojson"]}
        elif contour_ref == "no_inferred_structural_contour" and scope.analysis_domain.selection_method != "explicit_session_confirmation_of_inferred_candidate":
            # Native Space boundary relations can supply exact physical section/patch witnesses explicitly.
            record["cut_status"] = direction.get("cut_status", "not_a_source_of_selected_contour")
            native_section = direction.get("native_boundary_section")
            if (isinstance(native_section, Mapping) and native_section.get("wall_id") == source.id
                    and native_section.get("domain_id") == scope.analysis_domain.id and native_section.get("boundary_relation_ref")):
                record["physical_section"] = native_section
        records.append(record)
    if directions:
        raise ValueError("wall direction evidence has no matching original scope source")
    return prepare_wall_support_roster(tuple(records), domain=scope.scope_polygon, domain_ref=scope.analysis_domain.id)


def read_ifc_wall_axis(entity, *, wall_id, length_scale, world_transform, plane, placement_error=None, angular_scale=1.):
    """Read every native Axis representation and item with source geometry and placement lineage."""
    product = getattr(entity, "Representation", None)
    axes = tuple(rep for rep in (getattr(product, "Representations", ()) or ())
                 if getattr(rep, "RepresentationIdentifier", None) == "Axis")
    carriers, failures, audits = [], [], []
    try:
        convert = _curve_converter(length_scale, world_transform, plane)
    except (TypeError, ValueError) as error:
        convert, placement_error = None, error
    for rep in axes:
        ref = _entity_ref(rep)
        items = tuple(getattr(rep, "Items", ()) or ())
        if not items:
            failures.append({"reason": "empty_axis_representation", "representation_ref": ref})
        for item in items:
            item_ref = _entity_ref(item)
            evidence = {"representation_ref": ref, "curve_ref": item_ref, "ifc_class": _ifc_kind(item)}
            try:
                if placement_error is not None:
                    raise ValueError("IFC wall placement could not be qualified")
                evidence["context_ref"] = _identity_context(rep)
                context = rep.ContextOfItems
                evidence["declared_context_precision_source_units"] = getattr(context, "Precision", None)
                decoded = _decode_curve(item, item_ref, convert, angular_scale)
                carriers.extend(decoded)
                evidence["carriers"] = tuple(part.to_dict() for part in decoded)
            except (AttributeError, ValueError, TypeError, OverflowError, ZeroDivisionError) as error:
                failures.append({**evidence, "reason": "native_axis_curve_unavailable", "detail": str(error)})
            audits.append(evidence)
    if not axes:
        audits.append({"status": "native_axis_absent"})
    return {"wall_id": wall_id, "axis": tuple(carriers) if not failures else (),
            "source_refs": (wall_id, *(_entity_ref(rep) for rep in axes),
                            *(_entity_ref(item) for rep in axes for item in rep.Items)),
            "representation_failures": tuple(failures), "coverage": {"native_axis_parts": tuple(audits),
            "axis_length_scale_to_metres": length_scale, "axis_angle_scale_to_radians": angular_scale,
            "axis_world_transform": tuple(tuple(row) for row in world_transform) if world_transform is not None else None,
            "axis_plane": plane.to_dict() if plane is not None else None}}


def _ifc_kind(entity):
    """Read an IFC class name from a source entity or a fixture."""
    return entity.is_a() if callable(getattr(entity, "is_a", None)) else type(entity).__name__


def _xyz(values):
    """Expand a finite IFC 2D/3D source tuple without changing units."""
    coordinates = tuple(float(value) for value in values)
    if len(coordinates) not in (2, 3) or not all(map(isfinite, coordinates)):
        raise ValueError("invalid IFC point or direction coordinates")
    return np.array(coordinates if len(coordinates) == 3 else (*coordinates, 0.))


def _unit(values):
    """Normalize a qualified direction while rejecting zero vectors."""
    length = np.linalg.norm(values)
    if not isfinite(length) or length <= 0:
        raise ValueError("degenerate IFC direction")
    return values / length


def _arithmetic_equal(left, right, magnitude):
    """Allow only the roundoff of the finite coordinate operations used here."""
    return abs(left - right) <= 16 * ulp(float(magnitude))


def _line_parts(points, source_ref):
    """Retain every nondegenerate ordered edge as an analytic segment."""
    if len(points) < 2:
        raise ValueError("IFC polyline requires two points")
    return tuple(AnalyticLineCarrier(tuple(first[:2]), tuple(second[:2]), f"{source_ref}:segment-{index}")
                 for index, (first, second) in enumerate(zip(points, points[1:])))


def _indexed_arc(points, source_ref):
    """Decode an indexed arc through the three authored points, retaining its sense."""
    first, middle, last = (np.asarray(point) for point in points)
    if not first[2] == middle[2] == last[2]:
        raise ValueError("indexed arc plane does not preserve a circle in the analysis plane")
    u, v = middle[:2] - first[:2], last[:2] - first[:2]
    determinant = 2 * (u[0] * v[1] - u[1] * v[0])
    if determinant == 0.:
        raise ValueError("indexed arc points are collinear")
    radial = np.array(((np.dot(u, u) * v[1] - np.dot(v, v) * u[1]) / determinant,
                       (u[0] * np.dot(v, v) - v[0] * np.dot(u, u)) / determinant))
    center = first[:2] + radial
    start, pivot, finish = (atan2(*(point[:2] - center)[::-1]) for point in points)
    sense = 1 if (pivot - start) % tau < (finish - start) % tau else -1
    return AnalyticCircleCarrier(tuple(center), float(np.linalg.norm(radial)), float(start),
                                 float(start + ((finish - start) * sense) % tau), source_ref, sense=sense,
                                 source_parameters=(start, pivot, finish))


def _trim_values(selects, inverse, angular_scale, master):
    """Decode parameter or Cartesian trims, checking both when both are present."""
    parameters, positions = [], []
    for selection in selects or ():
        if hasattr(selection, "Coordinates"):
            positions.append(inverse(_xyz(selection.Coordinates)))
        else:
            number = float(getattr(selection, "wrappedValue", selection)) * angular_scale
            if not isfinite(number):
                raise ValueError("IFC trim parameter is not finite")
            parameters.append(number)
    preferred = positions if master == "CARTESIAN" else parameters
    alternate = parameters if master == "CARTESIAN" else positions
    if not preferred and master in ("CARTESIAN", "PARAMETER"):
        raise ValueError("declared IFC trim representation is missing")
    values = preferred or alternate
    if not values:
        raise ValueError("missing IFC curve trim")
    return values[0], tuple(parameters + positions)


def _decode_curve(curve, source_ref, convert, angular_scale):
    """Decode a complete native curve or raise a reason for the unsupported item."""
    kind = _ifc_kind(curve)
    if kind == "IfcPolyline":
        return _line_parts(tuple(convert(_xyz(point.Coordinates)) for point in curve.Points), source_ref)
    if kind == "IfcIndexedPolyCurve":
        pool = tuple(convert(_xyz(point)) for point in curve.Points.CoordList)
        if not curve.Segments:
            return _line_parts(pool, source_ref)
        result = []
        for index, selection in enumerate(curve.Segments):
            indices = tuple(selection.wrappedValue)
            if len(indices) < 2 or any(value < 1 or value > len(pool) for value in indices):
                raise ValueError("invalid IFC indexed-curve segment indices")
            points = tuple(pool[value - 1] for value in indices)
            ref = f"{source_ref}:indexed-{index}"
            if _ifc_kind(selection) == "IfcArcIndex" and len(points) == 3:
                result.append(_indexed_arc(points, ref))
            elif _ifc_kind(selection) == "IfcLineIndex":
                result.extend(_line_parts(points, ref))
            else:
                raise ValueError("unsupported IFC indexed segment")
        return tuple(result)
    if kind == "IfcCompositeCurve":
        result = []
        for index, segment in enumerate(curve.Segments):
            child = segment.ParentCurve
            ref = f"{source_ref}:composite-{index}"
            if callable(getattr(child, "id", None)):
                ref += f":{_entity_ref(child)}"
            parts = _decode_curve(child, ref, convert, angular_scale)
            result.extend(parts if segment.SameSense else tuple(_reverse(item) for item in reversed(parts)))
        if not result:
            raise ValueError("IFC composite curve is empty")
        return tuple(result)
    if kind == "IfcTrimmedCurve":
        basis = curve.BasisCurve
        first, last = curve.Trim1, curve.Trim2
        sense = 1 if curve.SenseAgreement else -1
        master = getattr(curve, "MasterRepresentation", None)
    else:
        basis, first, last, master, sense = curve, None, None, None, 1
    if _ifc_kind(basis) == "IfcLine" and kind == "IfcTrimmedCurve":
        origin = _xyz(basis.Pnt.Coordinates)
        direction = _unit(_xyz(basis.Dir.Orientation.DirectionRatios)) * float(basis.Dir.Magnitude)
        squared_length = float(np.dot(direction, direction))
        if squared_length <= 0:
            raise ValueError("invalid IFC line vector magnitude")

        def inverse(point):
            """Recover the line's native parameter from a Cartesian trim point."""
            parameter = float(np.dot(point - origin, direction) / squared_length)
            if not all(_arithmetic_equal(a, b, max(abs(a), abs(b), np.linalg.norm(point - origin)))
                       for a, b in zip(point, origin + parameter * direction)):
                raise ValueError("Cartesian trim is off the IFC line")
            return parameter

        a, aw = _trim_values(first, inverse, 1., master)
        b, bw = _trim_values(last, inverse, 1., master)
        if (b - a) * sense <= 0:
            raise ValueError("inconsistent IFC line trim orientation")
        if any(not _arithmetic_equal(value, parameter, max(abs(value), abs(parameter)))
               for values, parameter in ((aw, a), (bw, b)) for value in values):
            raise ValueError("conflicting IFC line trim witnesses")
        start, end = (tuple(convert(origin + value * direction)[:2]) for value in (a, b))
        return (AnalyticLineCarrier(start, end, source_ref, min(a, b), max(a, b), parameter_sense=sense),)
    if _ifc_kind(basis) == "IfcCircle":
        placement = basis.Position
        origin = _xyz(placement.Location.Coordinates)
        axis = getattr(placement, "Axis", None)
        normal = _unit(_xyz(axis.DirectionRatios)) if axis is not None else np.array((0., 0., 1.))
        direction = getattr(placement, "RefDirection", None)
        first_axis = _xyz(direction.DirectionRatios) if direction is not None else np.array((1., 0., 0.))
        first_axis = _unit(first_axis - np.dot(first_axis, normal) * normal)
        second_axis = np.cross(normal, first_axis)
        radius = float(basis.Radius)
        if not isfinite(radius) or radius <= 0:
            raise ValueError("invalid IFC circle radius")
        center = convert(origin)
        first_vector = convert(origin + radius * first_axis) - center
        second_vector = convert(origin + radius * second_axis) - center
        world_radius = float(np.linalg.norm(first_vector[:2]))
        magnitude = max(world_radius, float(np.linalg.norm(second_vector[:2])))
        if (not _arithmetic_equal(world_radius, magnitude, magnitude)
                or not _arithmetic_equal(float(np.linalg.norm(second_vector[:2])), world_radius, magnitude)
                or not _arithmetic_equal(float(np.dot(first_vector[:2], second_vector[:2])), 0., magnitude * magnitude)
                or any(not _arithmetic_equal(float(vector[2]), 0., magnitude) for vector in (first_vector, second_vector))):
            raise ValueError("circle placement does not preserve a circle in the analysis plane")
        phase = atan2(first_vector[1], first_vector[0])
        cross = first_vector[0] * second_vector[1] - first_vector[1] * second_vector[0]
        reflection = 1 if cross > 0 else -1
        if not cross:
            raise ValueError("degenerate circle projection")
        if kind != "IfcTrimmedCurve":
            return (AnalyticCircleCarrier(tuple(center[:2]), world_radius, phase, phase + tau, source_ref,
                                         periodic=True, sense=reflection),)

        def inverse(point):
            """Recover native angular position and prove membership in the basis circle."""
            radial = point - origin
            x, y = float(np.dot(radial, first_axis)), float(np.dot(radial, second_axis))
            if (not _arithmetic_equal(float(np.dot(radial, normal)), 0., radius)
                    or not _arithmetic_equal(hypot(x, y), radius, radius)):
                raise ValueError("Cartesian trim is off the IFC circle")
            return atan2(y, x)

        a, aw = _trim_values(first, inverse, angular_scale, master)
        b, bw = _trim_values(last, inverse, angular_scale, master)
        if any(not (_arithmetic_equal(cos(value), cos(parameter), 1.) and _arithmetic_equal(sin(value), sin(parameter), 1.))
               for values, parameter in ((aw, a), (bw, b)) for value in values):
            raise ValueError("conflicting IFC circular trim witnesses")
        sweep = ((b - a) * sense) % tau
        if sweep == 0. and abs(b - a) == tau:
            sweep = tau
        start = phase + reflection * a
        # Store angular span independently of tangent sense, with the original trim parameters in lineage.
        return (AnalyticCircleCarrier(tuple(center[:2]), world_radius, start, start + sweep, source_ref,
                                     periodic=sweep == tau, sense=reflection * sense, source_parameters=(a, b)),)
    raise ValueError(f"unsupported finite IFC curve: {kind}")


def _reverse(carrier):
    """Reverse a composite segment without changing its finite geometric support."""
    if isinstance(carrier, AnalyticLineCarrier):
        return replace(carrier, start=carrier.end, end=carrier.start, parameter_sense=-carrier.parameter_sense)
    start = carrier.start_angle + carrier.sense * carrier.sweep
    return replace(carrier, start_angle=start, end_angle=start + carrier.sweep, angular_span=carrier.sweep, sense=-carrier.sense)


def _curve_converter(length_scale, world_transform, plane):
    """Apply source units, product placement and the common analysis basis exactly once."""
    matrix = np.asarray(world_transform if world_transform is not None else np.eye(4), dtype=float)
    if not isfinite(length_scale) or length_scale <= 0 or matrix.shape != (4, 4) or not np.isfinite(matrix).all():
        raise ValueError("invalid IFC Axis scale or placement")
    if not np.array_equal(matrix[3], (0., 0., 0., 1.)):
        raise ValueError("IFC Axis placement must be affine")
    basis = np.asarray(plane.basis if plane is not None else np.eye(3), dtype=float)
    origin = np.asarray(plane.origin if plane is not None else (0., 0., 0.), dtype=float)

    def convert(point):
        """Convert an IFC source position to local metric analysis coordinates."""
        return basis @ (matrix[:3, :3] @ (point * length_scale) + matrix[:3, 3] - origin)

    return convert


def read_ifc_curve_entity(curve, *, source_ref, length_scale=1., world_transform=None, plane=None, angular_scale=1.):
    """Return a complete analytic decode, or no carriers for an unsupported source curve."""
    try:
        return _decode_curve(curve, source_ref, _curve_converter(length_scale, world_transform, plane), angular_scale)
    except (AttributeError, TypeError, ValueError, OverflowError, ZeroDivisionError):
        return ()


__all__ = [
    "SelectedMemberAnalysis", "bind_selected_member_analysis", "prepare_confirmed_wall_support_roster", "prepare_wall_support_roster",
    "prove_strict_prism_axis", "read_ifc_curve_entity", "read_ifc_wall_axis", "read_ifc_member_analysis", "read_ifc_wall_fact", "read_ifc_wall_facts",
]
