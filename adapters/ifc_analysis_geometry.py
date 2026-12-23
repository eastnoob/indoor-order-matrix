"""Exact transport of selected IFC source triangles and provenance."""

from __future__ import annotations

from collections import Counter

import numpy as np

try:
    from ..features.scene_contract import MeshGeometry3D
except ImportError:
    from features.scene_contract import MeshGeometry3D

EXTRACTION_VERSION = "exact-analysis-source-triangles-world/v3"
SOURCE_SURFACE_POLICY = "source-surfaces-retain-overlap/v1"
MEMBER_SELECTION = "ifc-member-analysis-then-body/v1"


def analysis_owner_counts(products):
    """Count possible original owners across both exported Tags and native GlobalIds."""
    # A Tag shared with another product's GlobalId is ambiguous even if no
    # other Tag repeats it. An occurrence with both values equal counts once.
    return Counter(key for product in products
                   for key in {product.GlobalId, getattr(product, "Tag", None)} if key)


def check_analysis_owner(product, owner_counts):
    """Check declarations at their winning scope before accepting an in-product Analysis."""
    from .ifc_bonsai import _native_property_definition_sources, _native_property_value

    # The normal OM projection collapses duplicate properties. Here contradictory
    # declarations must invalidate this substitute even when the last one looks valid.
    facts = {}
    for definition, scope, _ in _native_property_definition_sources(product, "OM_AnalysisRepresentation"):
        for prop in definition.HasProperties:
            facts.setdefault((scope, prop.Name), []).append(_native_property_value(prop))
    for key, expected in (("OM_SourceGlobalId", product.GlobalId), ("OM_SubstituteKind", "MassPatch"),
                          ("OM_AnalysisRole", "analysis_geometry_substitute")):
        values = facts.get(("occurrence", key), facts.get(("type", key), ()))
        for value in values:
            if value == expected:
                continue
            # Some exporters identify the original occurrence by a unique Tag.
            if (key == "OM_SourceGlobalId" and isinstance(value, str) and value.strip()
                    and value == product.Tag and owner_counts[value] == 1):
                continue
            raise ValueError(f"conflicting_analysis_binding:{key}={value!r}")


def _entity_ref(entity):
    """Retain the actual STEP reference of a selected source record."""
    return f"ifc-step:{entity.id()}"


def _identity_context(rep):
    """Qualify the reader's bounded identity-WCS support, including a parent context."""
    context = getattr(rep, "ContextOfItems", None)
    visited = set()
    while context is not None and id(context) not in visited:
        visited.add(id(context))
        placement = getattr(context, "WorldCoordinateSystem", None)
        if placement is not None:
            location = getattr(placement, "Location", None)
            axis = getattr(placement, "Axis", None)
            reference = getattr(placement, "RefDirection", None)
            # Omitted directions have these identity defaults under IFC semantics.
            origin = tuple(location.Coordinates) if location is not None else ()
            up = tuple(axis.DirectionRatios) if axis is not None else (0., 0., 1.)
            first = tuple(reference.DirectionRatios) if reference is not None else (1., 0., 0.)
            if origin != (0., 0., 0.) or up != (0., 0., 1.) or first != (1., 0., 0.):
                raise ValueError("nonidentity source context WCS is outside the exact reader")
            return _entity_ref(context)
        context = getattr(context, "ParentContext", None)
    raise ValueError("source context WCS could not be qualified")


def read_exact_analysis_part(part, *, source_id, representation_ref, length_scale, world_transform,
                             retain_local_witness=False, representation_identifier="Analysis"):
    """Read existing source triangles without welding or retessellation.

    Degeneracy is tested in the exact binary-float source coordinates, before
    units or placement. Every face-referenced coordinate survives for dimensions;
    only exact-zero and exact physical duplicate triangles leave the surface list.
    Other overlapping and internal source surfaces remain; no solid union is made.
    """
    if representation_identifier not in {"Analysis", "Body"}:
        raise ValueError("invalid IFC surface identifier")
    body_triangles = representation_identifier == "Body" and part.is_a() == "IfcTriangulatedFaceSet"
    if not body_triangles and part.is_a() != "IfcPolygonalFaceSet":
        raise ValueError("only direct IfcPolygonalFaceSet source parts are supported")
    if getattr(part, "PnIndex", None) is not None:
        raise ValueError("PnIndex indirection is outside the exact reader")
    coordinates = np.asarray(part.Coordinates.CoordList, dtype=float)
    if coordinates.ndim != 2 or coordinates.shape[1] != 3 or not len(coordinates) or not np.isfinite(coordinates).all():
        raise ValueError("source coordinates must be a nonempty finite 3D sequence")
    scale = float(length_scale)
    matrix = np.asarray(world_transform, dtype=float)
    if not np.isfinite(scale) or scale <= 0 or matrix.shape != (4, 4) or not np.isfinite(matrix).all():
        raise ValueError("source scale and complete placement must be finite and valid")
    if not np.array_equal(matrix[3], (0., 0., 0., 1.)):
        raise ValueError("source placement must be an affine 4x4 matrix")
    faces = tuple(part.CoordIndex if body_triangles else getattr(part, "Faces", ()) or ())
    if not faces:
        raise ValueError(f"source {representation_identifier} part has no faces")

    # Binary-float denominators are powers of two: a common integer lattice
    # permits exact zero-area tests without epsilon, scaling or float cross loss.
    ratios = [[float(value).as_integer_ratio() for value in point] for point in coordinates]
    denominator = max(pair[1] for point in ratios for pair in point)
    exact = [tuple(numerator * (denominator // divisor) for numerator, divisor in point) for point in ratios]
    referenced, zero_faces, duplicates, unique, retained = set(), [], {}, {}, []
    for face_number, face in enumerate(faces, 1):
        if getattr(face, "InnerCoordIndices", None):
            raise ValueError("source face holes are outside the exact reader")
        indices = tuple(face if body_triangles else getattr(face, "CoordIndex", ()) or ())
        if len(indices) != 3:
            raise ValueError("nontriangular source faces are outside the exact reader")
        if any(isinstance(index, bool) or not isinstance(index, int) or index < 1 or index > len(coordinates) for index in indices):
            raise ValueError("source face index is outside its coordinate pool")
        triangle = tuple(index - 1 for index in indices)
        referenced.update(triangle)
        a, b, c = (exact[index] for index in triangle)
        u, v = tuple(b[i] - a[i] for i in range(3)), tuple(c[i] - a[i] for i in range(3))
        cross = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        if cross == (0, 0, 0):
            zero_faces.append(face_number)
            continue
        key = tuple(sorted((a, b, c)))
        if key in unique:
            duplicates[str(face_number)] = unique[key]
            continue
        unique[key] = face_number
        retained.append(triangle)
    if not retained:
        raise ValueError(f"source {representation_identifier} part has no distinct positive-area triangles")

    # Preserve source coordinate order, including coordinates referenced only by
    # zero/duplicate faces. Unused pool entries must not enlarge Analysis dimensions.
    source_indices = sorted(referenced)
    remap = {index: new for new, index in enumerate(source_indices)}
    triangles = tuple(tuple(remap[index] for index in triangle) for triangle in retained)
    local_m = coordinates[source_indices] * scale
    world = local_m @ matrix[:3, :3].T + matrix[:3, 3]
    if not np.isfinite(world).all():
        raise ValueError("source coordinate conversion produced nonfinite world coordinates")
    world_triangles = world[np.asarray(triangles)]
    areas = np.linalg.norm(np.cross(world_triangles[:, 1] - world_triangles[:, 0],
                                    world_triangles[:, 2] - world_triangles[:, 0]), axis=1)
    if not np.isfinite(areas).all() or np.any(areas == 0):
        raise ValueError("a positive source triangle became numerically degenerate in world coordinates")
    audit = {
        "source_part_ref": _entity_ref(part), "source_class": part.is_a(),
        "source_coordinate_count": len(coordinates), "referenced_coordinate_count": len(source_indices),
        "unreferenced_coordinate_numbers": [index + 1 for index in range(len(coordinates)) if index not in referenced],
        "source_face_count": len(faces), "exact_zero_face_numbers": zero_faces,
        "exact_duplicate_aliases": duplicates, "source_positive_face_instance_count": len(faces) - len(zero_faces),
        "retained_triangle_count": len(triangles),
        "zero_test": "exact binary-float source coordinates; common-power-of-two-denominator integer cross; before unit/placement conversion",
        "duplicate_test": "exact source-coordinate triangle equality ignoring winding; positive faces only; alias to first source face",
        "vertex_mapping": "mesh vertices follow source coordinate order excluding unreferenced_coordinate_numbers; numbers are 1-based",
        "triangle_mapping": "mesh triangles follow source face order excluding exact_zero_face_numbers and exact_duplicate_aliases keys; numbers are 1-based",
        "surface_operations": "no welding, tolerance removal, vertex replacement, remeshing or numerical-area threshold",
        "overlap_policy": SOURCE_SURFACE_POLICY,
        "overlap_scope": "positive overlapping and internal source faces retained; exact duplicate accounting is per source part; no Boolean union",
    }
    version = EXTRACTION_VERSION if representation_identifier == "Analysis" else "exact-body-source-triangles-world/v1"
    mesh = MeshGeometry3D(
        id=f"mesh:ifc-{representation_identifier.lower()}:{source_id}:{representation_ref}:{part.id()}",
        vertices=tuple(tuple(float(value) for value in point) for point in world),
        triangle_indices=triangles, normals=(), is_manifold=None,
        is_closed=getattr(part, "Closed", None),
        local_to_world_provenance={"method": version, "source_scale_to_metres": scale,
                                   "world_transform_applied": True,
                                   "world_transform_with_metre_translation": matrix.tolist(),
                                   "operation": "source coordinates times scale, then placement basis and metre translation exactly once",
                                   **({"form_scale_local_vertices_m": local_m.tolist()} if retain_local_witness else {})},
        source_representation_id=representation_ref,
        tessellation_settings={"method": f"existing {representation_identifier} direct source triangles", "version": version,
                               "representation_identifier": representation_identifier, "overlap_policy": SOURCE_SURFACE_POLICY,
                               "surface_accounting": audit}, units="m")
    return mesh, audit


def read_selected_analysis(entity, *, source_id, length_scale, world_transform, placement_error=None,
                           retain_local_witness=False, part_reader=read_exact_analysis_part):
    """Read all Analysis representations and items, retaining each failure and selection identity."""
    product_rep = getattr(entity, "Representation", None)
    analyses = tuple(rep for rep in (getattr(product_rep, "Representations", ()) or ())
                   if getattr(rep, "RepresentationIdentifier", None) == "Analysis")
    meshes, errors, parts, complete_analyses = [], [], [], 0
    if placement_error is not None:
        errors.append({"reason": "source_placement_failed", "detail": str(placement_error)})
    for rep in analyses:
        rep_ref = _entity_ref(rep)
        source_parts = tuple(getattr(rep, "Items", ()) or ())
        rep_complete = bool(source_parts)
        if not source_parts:
            errors.append({"reason": "empty_analysis_representation", "representation_ref": rep_ref, "detail": f"{rep_ref}: exact Analysis representation has no parts"})
        for part in source_parts:
            audit = {"selected_representation_ref": rep_ref, "source_part_ref": _entity_ref(part),
                     "representation_identifier": "Analysis", "representation_type": getattr(rep, "RepresentationType", None),
                     "context_ref": _entity_ref(rep.ContextOfItems) if getattr(rep, "ContextOfItems", None) else None}
            try:
                if placement_error is not None:
                    raise ValueError("complete source placement failed; identity fallback is unqualified")
                audit["qualified_identity_wcs_context_ref"] = _identity_context(rep)
                mesh, surface = part_reader(
                    part, source_id=source_id, representation_ref=rep_ref, length_scale=length_scale,
                    world_transform=world_transform, **({"retain_local_witness": True} if retain_local_witness else {}))
                meshes.append(mesh)
                audit.update(mesh_ref=mesh.id, actual_mesh_representation_ref=mesh.source_representation_id,
                             status="extracted", surface_accounting=surface)
            except (ValueError, TypeError, AttributeError, OverflowError) as error:
                rep_complete = False
                audit.update(mesh_ref=None, status="not_available", reason=str(error))
                errors.append({"reason": "analysis_part_failed", "representation_ref": rep_ref,
                               "source_part_ref": _entity_ref(part), "detail": f"{rep_ref}/{_entity_ref(part)}: {error}"})
            parts.append(audit)
        complete_analyses += int(rep_complete)
    complete = bool(analyses and complete_analyses == len(analyses) and placement_error is None)
    if not complete:
        errors.append({"reason": "incomplete_selected_analysis",
                       "detail": "one or more exact Analysis representations are missing or failed"})
    return (tuple(meshes), tuple(parts), tuple(errors), tuple(_entity_ref(rep) for rep in analyses),
            complete_analyses, complete)
