"""Prove complete direct IFC Body triangles against live evaluated geometry.

This bounded host supports only direct triangular polygonal face sets. It does
not infer equivalence between arbitrary display meshes and a selected Body.
"""

from __future__ import annotations

import hashlib
import json

import numpy as np


def mesh_digest(mesh):
    """Match the saved-reader stable Body hash without importing a geometry engine."""
    values = {"vertices": [list(map(float, point)) for point in mesh["vertices"]],
              "triangles": mesh.get("triangle_indices", mesh.get("triangles")),
              "units": mesh["units"], "world_transform": mesh.get("world_transform"),
              "blender_world_to_m": mesh.get("blender_world_to_m"),
              "transform_applied": mesh.get("transform_applied", mesh.get(
                  "local_to_world_provenance", {}).get("world_transform_applied"))}
    return hashlib.sha256(json.dumps(values, ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":")).encode()).hexdigest()


def direct_body(entity, scale):
    """Read every selected direct Body triangle in original representation order."""
    reps = tuple(rep for rep in entity.Representation.Representations
                 if rep.RepresentationIdentifier == "Body")
    if len(reps) != 1 or not reps[0].Items:
        raise ValueError("standalone host requires one nonempty native Body representation")
    vertices, triangles, items, offsets = [], [], [], []
    for item in reps[0].Items:
        if item.is_a() != "IfcPolygonalFaceSet" or getattr(item, "PnIndex", None) is not None:
            raise ValueError("standalone host supports direct polygonal Body face sets only")
        points = np.asarray(item.Coordinates.CoordList, dtype=float) * scale
        if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
            raise ValueError("invalid native Body coordinates")
        offset = len(vertices)
        offsets.append({"item_step": item.id(), "first_triangle": len(triangles)})
        for face in item.Faces:
            indices = tuple(face.CoordIndex)
            if len(indices) != 3 or getattr(face, "InnerCoordIndices", None):
                raise ValueError("standalone host supports triangular Body faces without holes")
            if any(type(index) is not int or index < 1 or index > len(points) for index in indices):
                raise ValueError("native Body triangle index is invalid")
            triangles.append(tuple(index - 1 + offset for index in indices))
            items.append(item.id())
        vertices.extend(points.tolist())
    if not triangles:
        raise ValueError("native Body has no triangles")
    selected = [{"representation": f"ifc-step:{reps[0].id()}",
                 "items": [f"ifc-step:{item.id()}" for item in reps[0].Items]}]
    return np.asarray(vertices), np.asarray(triangles, dtype=np.int64), selected, items, offsets


def indexed_body_mesh(points, triangles):
    """Merge exact aliases while retaining distinct corners in degenerate faces.

    Exact-coordinate sharing preserves valid wall adjacency. A degenerate face
    still needs three native vertex indices so Blender can retain its original
    triangle instance. Separate aliases never change its coordinates or area;
    the ordinary capture continues to report the actual degenerate topology.
    """
    unique, aliases = np.unique(np.asarray(points, dtype=float), axis=0, return_inverse=True)
    faces = aliases[np.asarray(triangles, dtype=np.int64)].copy()
    collapsed = np.flatnonzero((faces[:, 0] == faces[:, 1]) | (faces[:, 0] == faces[:, 2])
                              | (faces[:, 1] == faces[:, 2]))
    extra = []
    for face_index in collapsed:
        used = set()
        for corner in range(3):
            index = int(faces[face_index, corner])
            if index in used:
                extra.append(unique[index].tolist())
                faces[face_index, corner] = len(unique) + len(extra) - 1
            used.add(index)
    vertices = np.concatenate((unique, np.asarray(extra).reshape(-1, 3))) if extra else unique
    return vertices, faces, {"exact_coordinate_aliases_merged": len(points) - len(unique),
        "degenerate_faces_with_distinct_corner_aliases": len(collapsed),
        "additional_equal_coordinate_vertices": len(extra), "face_instances_removed": 0}


def _canonical_triangles(vertices, triangles):
    """Ignore vertex aliases, face order and winding while retaining multiplicity."""
    coordinates = np.asarray(vertices, dtype=float)
    indices = np.asarray(triangles, dtype=np.int64)
    if coordinates.ndim != 2 or coordinates.shape[1] != 3 or not np.isfinite(coordinates).all():
        raise ValueError("live Body coordinates are invalid")
    if indices.ndim != 2 or indices.shape[1] != 3 or np.any(indices < 0) or np.any(indices >= len(coordinates)):
        raise ValueError("live Body triangles are invalid")
    faces = coordinates[indices]
    order = np.lexsort((faces[:, :, 2], faces[:, :, 1], faces[:, :, 0]), axis=1)
    faces = np.take_along_axis(faces, order[:, :, None], axis=1).reshape(-1, 9)
    return faces[np.lexsort(tuple(faces[:, index] for index in range(8, -1, -1)))]


def prove_body_geometry(native_local_m, native_triangles, placement_world_m, captured_mesh,
                        *, live_local_m=None, live_triangles=None):
    """Require every native triangle and bound only Blender binary32 conversion error.

    The geometric bound is deliberately derived from the actual coordinates and
    transform. It is a representation parity tolerance, never a perceptual or
    analysis-domain tolerance. Live local geometry is compared in binary32 first
    so nearby independent vertices cannot acquire a tolerance-based alias.
    """
    local = np.asarray(native_local_m, dtype=float)
    matrix = np.asarray(placement_world_m, dtype=float)
    if matrix.shape != (4, 4) or not np.isfinite(matrix).all() or not np.array_equal(matrix[3], [0, 0, 0, 1]):
        raise ValueError("native Body placement is invalid")
    if captured_mesh.get("units") != "m" or captured_mesh.get("transform_applied") is not True:
        raise ValueError("captured Body must be transformed world metres")
    native32 = local.astype(np.float32).astype(float)
    if live_local_m is not None:
        expected = _canonical_triangles(native32, native_triangles)
        actual = _canonical_triangles(live_local_m, live_triangles)
        if expected.shape != actual.shape or not np.array_equal(expected, actual):
            raise ValueError("live Body does not contain every native binary32 triangle")
    world = local @ matrix[:3, :3].T + matrix[:3, 3]
    live = _canonical_triangles(captured_mesh["vertices"], captured_mesh.get(
        "triangle_indices", captured_mesh.get("triangles")))
    native_world = _canonical_triangles(world, native_triangles)
    if live.shape != native_world.shape:
        raise ValueError("live Body triangle multiplicity differs from complete native Body")
    # Eight binary32 rounding units cover local cast, matrix entries, three
    # products and translation; compare actual world errors with this bound.
    bound = float(8 * np.finfo(np.float32).eps * max(
        1., np.max(np.abs(local)) * np.max(np.sum(np.abs(matrix[:3, :3]), axis=1))
        + np.max(np.abs(matrix[:3, 3]))))
    error = float(np.max(np.abs(live - native_world)))
    # Our source-installed live mesh retains source face order. An independent
    # indexed correspondence avoids lexicographic instability where binary32
    # rounds nearly equal X coordinates into a tie with different Y values.
    raw_faces = np.asarray(captured_mesh.get("triangle_indices", captured_mesh.get("triangles")), dtype=np.int64)
    if np.asarray(native_triangles).shape == raw_faces.shape:
        aligned = np.asarray(captured_mesh["vertices"], dtype=float)[raw_faces]
        expected_aligned = world[np.asarray(native_triangles, dtype=np.int64)]
        error = min(error, float(np.max(np.abs(aligned - expected_aligned))))
    if error > bound:
        raise ValueError(f"live Body world geometry differs from native source: {error} > {bound}")
    return {"native_triangles": len(native_triangles), "live_triangles": len(live),
            "maximum_world_coordinate_error_m": error, "binary32_error_bound_m": bound,
            "parity_policy": "all source triangle instances; binary32 local identity; bounded world transform"}
