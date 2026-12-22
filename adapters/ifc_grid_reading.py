"""Read and authenticate authored IFC Grid facts independently of physical occupancy.

Shared IFC identity, unit and placement helpers are supplied by the physical
adapter so their implementation bytes remain part of its numerical dependency.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from hashlib import sha256
import json
import math
from typing import Any

if "." in (__package__ or ""):
    from ..features.scene_contract import AuthoredGrid, AuthoredGridAxis, UncertaintyRecord
else:
    from features.scene_contract import AuthoredGrid, AuthoredGridAxis, UncertaintyRecord


GRID_CAPTURE_VERSION = "ifc-authored-grid-capture/1"
GRID_CAPTURE_FIELDS = ("authored_grids", "authored_grid_axes", "authored_grid_inventory")


def _native_curve_points(
    curve: object,
    length_scale: float,
    ifc_module: Any,
) -> tuple[tuple[tuple[float, float, float], ...], Mapping[str, object] | None]:
    """Extract an IFC curve as ordered local points or structured failure details."""
    if curve is None or not callable(getattr(curve, "is_a", None)):
        return (), {"failure_type": "missing_axis_curve"}
    if curve.is_a() == "IfcPolyline":
        points: list[tuple[float, float, float]] = []
        for point in getattr(curve, "Points", ()) or ():
            coordinates = tuple(getattr(point, "Coordinates", ()) or ())
            if len(coordinates) == 2:
                coordinates = (*coordinates, 0.0)
            if len(coordinates) != 3:
                return (), {"failure_type": "invalid_polyline_coordinate_count"}
            points.append(
                tuple(float(value) * length_scale for value in coordinates)
            )
        if len(points) < 2:
            return (), {"failure_type": "insufficient_polyline_points"}
        return tuple(points), None
    try:
        tessellation = ifc_module.geom.create_shape(
            ifc_module.geom.settings(),
            curve,
        )
        geometry = getattr(tessellation, "geometry", tessellation)
        raw_vertices = tuple(geometry.verts)
        raw_edges = tuple(geometry.edges)
    except Exception as error:
        return (), {
            "failure_type": type(error).__name__,
            "failure_message": str(error),
            "curve_type": curve.is_a(),
        }
    if len(raw_vertices) % 3 or len(raw_edges) % 2:
        return (), {
            "failure_type": "malformed_curve_tessellation",
            "curve_type": curve.is_a(),
        }
    vertices = tuple(
        tuple(
            # IfcOpenShell tessellation already normalizes native curve
            # coordinates to SI metres, unlike direct IfcPolyline access.
            float(raw_vertices[offset + component])
            for component in range(3)
        )
        for offset in range(0, len(raw_vertices), 3)
    )
    ordered_indices = _ordered_curve_vertex_indices(len(vertices), raw_edges)
    if ordered_indices is None:
        return (), {
            "failure_type": "disconnected_curve_tessellation",
            "curve_type": curve.is_a(),
        }
    return tuple(vertices[index] for index in ordered_indices), None


def _ordered_curve_vertex_indices(
    vertex_count: int,
    raw_edges: tuple[int, ...],
) -> tuple[int, ...] | None:
    """Reconstruct one deterministic connected path from tessellated edge pairs."""
    if vertex_count < 2 or not raw_edges:
        return None
    adjacency: dict[int, list[int]] = {index: [] for index in range(vertex_count)}
    edges: set[tuple[int, int]] = set()
    for offset in range(0, len(raw_edges), 2):
        start, end = int(raw_edges[offset]), int(raw_edges[offset + 1])
        if start == end or not (0 <= start < vertex_count and 0 <= end < vertex_count):
            return None
        edge = (min(start, end), max(start, end))
        edges.add(edge)
        adjacency[start].append(end)
        adjacency[end].append(start)
    active = {index for index, neighbours in adjacency.items() if neighbours}
    if not active or any(len(adjacency[index]) not in (1, 2) for index in active):
        return None
    endpoints = sorted(index for index in active if len(adjacency[index]) == 1)
    if len(endpoints) not in (0, 2):
        return None
    current = endpoints[0] if endpoints else min(active)
    result = [current]
    unused = set(edges)
    while unused:
        candidates = sorted(
            neighbour
            for neighbour in adjacency[current]
            if (min(current, neighbour), max(current, neighbour)) in unused
        )
        if not candidates:
            return None
        next_vertex = candidates[0]
        unused.remove((min(current, next_vertex), max(current, next_vertex)))
        result.append(next_vertex)
        current = next_vertex
    return tuple(result) if set(result) >= active else None


def _transform_points(
    points: tuple[tuple[float, float, float], ...],
    matrix: tuple[tuple[float, float, float, float], ...],
) -> tuple[tuple[float, float, float], ...]:
    """Apply one resolved homogeneous transform to ordered curve points."""
    return tuple(
        tuple(
            sum(matrix[row][column] * point[column] for column in range(3))
            + matrix[row][3]
            for row in range(3)
        )
        for point in points
    )


def _native_grid_records(
    source: object,
    length_scale: float,
    ifc_module: Any,
    *,
    source_id: Callable,
    world_transform: Callable,
    curve_points: Callable,
    adapter_version: str,
) -> tuple[
    tuple[AuthoredGrid, ...],
    tuple[AuthoredGridAxis, ...],
    tuple[UncertaintyRecord, ...],
]:
    """Map explicit IFC grid axes and retain the full source extraction inventory."""
    grids: list[AuthoredGrid] = []
    axes: list[AuthoredGridAxis] = []
    uncertainties: list[UncertaintyRecord] = []
    for grid in source.by_type("IfcGrid"):
        grid_id = source_id(grid)
        grid_transform, grid_placement_uncertainty = world_transform(
            grid,
            length_scale,
            grid_id,
        )
        if grid_placement_uncertainty is not None:
            uncertainties.append(grid_placement_uncertainty)
        axis_refs: list[str] = []
        declared_axes: dict[str, list[dict[str, object]]] = {}
        for collection_name in ("UAxes", "VAxes", "WAxes"):
            declared_axes[collection_name] = []
            for axis in getattr(grid, collection_name, ()) or ():
                step_id = axis.id()
                axis_id = f"ifc-grid-axis:{grid_id}:{step_id}"
                curve = getattr(axis, "AxisCurve", None)
                curve_type = curve.is_a() if callable(getattr(curve, "is_a", None)) else None
                curve_source = {
                    "curve_source_id": (
                        f"ifc-step:{curve.id()}"
                        if callable(getattr(curve, "id", None)) else None
                    ),
                    "curve_type": curve_type,
                    "curve_extraction_method": (
                        "direct_ifc_polyline" if curve_type == "IfcPolyline"
                        else "ifcopenshell_tessellation" if curve_type else None
                    ),
                    "curve_coordinate_scale_to_m": (
                        length_scale if curve_type == "IfcPolyline" else 1.0
                    ),
                }
                # Record declarations before extraction so a failed axis cannot
                # make an incomplete source grid look complete downstream.
                declared_axis = {
                    "axis_id": axis_id,
                    "source_id": f"ifc-step:{step_id}",
                    "list_identifier": collection_name,
                    **curve_source,
                }
                declared_axes[collection_name].append(declared_axis)
                points, curve_error = curve_points(
                    curve,
                    length_scale,
                    ifc_module,
                )
                declared_axis["extraction_status"] = "computed" if points else "not_available"
                if not points:
                    declared_axis["failure_details"] = dict(curve_error or {})
                    uncertainties.append(
                        UncertaintyRecord(
                            code="unsupported_grid_axis_curve",
                            message="IFC grid axis curve could not be extracted.",
                            source_refs=(f"ifc-step:{axis.id()}", grid_id),
                            operation="ifc_grid_axis_extraction",
                            severity="warning",
                            details={
                                "adapter": adapter_version,
                                **dict(curve_error or {}),
                            },
                        )
                    )
                    continue
                points = _transform_points(points, grid_transform)
                same_sense = bool(getattr(axis, "SameSense", True))
                if not same_sense:
                    points = tuple(reversed(points))
                axis_refs.append(axis_id)
                axes.append(
                    AuthoredGridAxis(
                        id=axis_id,
                        source_id=f"ifc-step:{step_id}",
                        curve_points=points,
                        branch_identifier=None,
                        list_identifier=collection_name,
                        same_sense=same_sense,
                        provenance={
                            "method": "ifc4_grid_axis_curve",
                            "schema": "IFC4",
                            "axis_tag": getattr(axis, "AxisTag", None),
                            **curve_source,
                        },
                    )
                )
        grids.append(
            AuthoredGrid(
                id=f"ifc-grid:{grid_id}",
                source_id=grid_id,
                axis_refs=tuple(axis_refs),
                provenance={
                    "method": "ifc4_grid",
                    "schema": "IFC4",
                    "declared_axes": declared_axes,
                    "world_transform": grid_transform,
                    # Identity on extraction failure preserves source facts but
                    # must not certify their world-coordinate placement.
                    "placement_reliable": grid_placement_uncertainty is None,
                    "length_unit": "m",
                },
            )
        )
    return tuple(grids), tuple(axes), tuple(uncertainties)


def _grid_capture_digest(facts: Mapping[str, object]) -> str:
    """Bind the complete Grid handoff without hashing its own receipt field."""
    inventory = dict(facts["authored_grid_inventory"])
    inventory.pop("content_sha256", None)
    payload = {"authored_grids": facts["authored_grids"],
               "authored_grid_axes": facts["authored_grid_axes"],
               "authored_grid_inventory": inventory}
    return sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"),
                             allow_nan=False, default=dict).encode()).hexdigest()


def capture_native_grid_facts(
    source: object,
    *,
    source_id: Callable,
    length_unit: Callable,
    grid_records: Callable,
    load_ifcopenshell: Callable,
) -> dict[str, object]:
    """Read native Grid facts independently of furniture tessellation or Blender.

    The same extraction is used at capture start, finalization and file reopen.
    An unavailable unit or failed inventory never becomes an observed absence.
    """
    inventory = {"version": GRID_CAPTURE_VERSION, "status": "failed",
                 "declared_grid_source_ids": [], "source_unit": None,
                 "uncertainties": []}
    facts = {"authored_grids": [], "authored_grid_axes": [],
             "authored_grid_inventory": inventory}
    try:
        declared = tuple(source.by_type("IfcGrid"))
        inventory["declared_grid_source_ids"] = [source_id(grid) for grid in declared]
        if declared:
            token, scale, present, metadata = length_unit(source)
            inventory["source_unit"] = {"token": token, "scale_to_metres": scale,
                                        "declared": present, "metadata": metadata}
            if not present:
                raise ValueError("authored Grid requires a declared IFC length unit")
            grids, axes, uncertainties = grid_records(source, scale, load_ifcopenshell())
            facts["authored_grids"] = [grid.to_dict() for grid in grids]
            facts["authored_grid_axes"] = [axis.to_dict() for axis in axes]
            inventory["uncertainties"] = [item.to_dict() for item in uncertainties]
            inventory["status"] = "complete"
        else:
            inventory["status"] = "absent"
        # A native parser can return individually typed records that conflict
        # as a handoff, for example when IFC repeats one axis declaration.
        # Apply the consumer's exact checks before certifying this inventory.
        inventory["content_sha256"] = _grid_capture_digest(facts)
        restore_captured_grid_facts(facts)
    except Exception as error:
        # Keep a failed source inventory explicit so unrelated physical analysis
        # can continue without certifying an empty or metre-guessed Grid.
        if facts["authored_grids"] or facts["authored_grid_axes"]:
            inventory["rejected_facts"] = {"authored_grids": facts["authored_grids"],
                                           "authored_grid_axes": facts["authored_grid_axes"]}
        facts["authored_grids"], facts["authored_grid_axes"] = [], []
        inventory["status"] = "failed"
        inventory["error"] = {"failure_type": type(error).__name__,
                              "failure_message": str(error)}
    inventory["content_sha256"] = _grid_capture_digest(facts)
    return facts


def restore_captured_grid_facts(facts: Mapping[str, object]) -> tuple[
    tuple[AuthoredGrid, ...], tuple[AuthoredGridAxis, ...]
]:
    """Validate a complete detached Grid handoff before restoring typed records."""
    if any(name not in facts for name in GRID_CAPTURE_FIELDS):
        raise ValueError("authored Grid capture inventory is incomplete")
    inventory = facts["authored_grid_inventory"]
    if (not isinstance(inventory, Mapping) or inventory.get("version") != GRID_CAPTURE_VERSION
            or inventory.get("status") not in {"complete", "absent", "failed"}
            or inventory.get("content_sha256") != _grid_capture_digest(facts)):
        raise ValueError("authored Grid capture inventory differs from its content receipt")
    grids = tuple(AuthoredGrid.from_dict(item) for item in facts["authored_grids"])
    axes = tuple(AuthoredGridAxis.from_dict(item) for item in facts["authored_grid_axes"])
    grid_ids, axis_ids = [grid.id for grid in grids], [axis.id for axis in axes]
    if len(set(grid_ids)) != len(grid_ids) or len(set(axis_ids)) != len(axis_ids):
        raise ValueError("authored Grid capture contains duplicate identities")
    if inventory["status"] != "complete":
        if grids or axes or (inventory["status"] == "absent" and inventory.get("declared_grid_source_ids")):
            raise ValueError("unavailable authored Grid inventory contains usable records")
        return grids, axes
    unit = inventory.get("source_unit")
    if (not isinstance(unit, Mapping) or unit.get("declared") is not True
            or type(unit.get("scale_to_metres")) not in (int, float)
            or not math.isfinite(unit["scale_to_metres"]) or unit["scale_to_metres"] <= 0):
        raise ValueError("authored Grid capture requires verified source units")
    if tuple(grid.source_id for grid in grids) != tuple(inventory.get("declared_grid_source_ids", ())):
        raise ValueError("authored Grid inventory differs from its source declarations")
    by_id = {axis.id: axis for axis in axes}
    referenced = []
    for grid in grids:
        declarations = grid.provenance.get("declared_axes")
        if not isinstance(declarations, Mapping):
            raise ValueError("authored Grid capture is missing axis declarations")
        computed = []
        for family in ("UAxes", "VAxes", "WAxes"):
            for declaration in declarations.get(family, ()):
                if declaration.get("extraction_status") != "computed":
                    continue
                axis = by_id.get(declaration.get("axis_id"))
                if (axis is None or axis.source_id != declaration.get("source_id")
                        or axis.list_identifier != family):
                    raise ValueError("authored Grid capture lost a declared axis")
                computed.append(axis.id)
        if tuple(computed) != grid.axis_refs:
            raise ValueError("authored Grid axis references differ from its declarations")
        referenced.extend(grid.axis_refs)
    if sorted(referenced) != sorted(axis_ids):
        raise ValueError("authored Grid capture contains unbound axes")
    return grids, axes


