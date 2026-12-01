"""Run Analysis substitute form/scale recipes on original IFC furniture groups."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict, replace
from datetime import datetime, timezone
import hashlib
import importlib
import json
from pathlib import Path
import sys
from time import perf_counter
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adapters.ifc_bonsai import (  # noqa: E402
    _native_container_type_facts, _native_group_records, _native_length_unit,
    _native_property_definition_sources, _native_property_value, _native_source_id,
    _native_world_transform, _scene_from_records,
)
from features import group_form_scale_evidence_package as package  # noqa: E402
from features import group_form_scale_v4 as v4  # noqa: E402
from features import group_form_scale_v5 as v5  # noqa: E402
from features import group_form_scale_v6 as v6  # noqa: E402
from features import group_form_scale_v7 as v7  # noqa: E402
from features.field_core import FieldQuery, _json_value, serialize_evidence_package_output  # noqa: E402
from features.group_form_scale import FormScaleRecipe, MemberGeometry, OVERLAP_POLICY, SAMPLER  # noqa: E402
from features.group_form_scale_scene_input import form_scale_scene_inputs  # noqa: E402
from features.scene_contract import AnalysisPlane, MeshGeometry3D, SourceObject, UncertaintyRecord  # noqa: E402

SOURCE_ROOT = ROOT.parent.parent if ROOT.parent.name == ".worktrees" else ROOT
DEFAULT_IFC = SOURCE_ROOT / "outputs/full-rhino-ifc-2026-09-23/live-rhino-10500-furniture-groups.ifc"
EXTRACTION_VERSION = "exact-analysis-source-triangles-world/v3"
RECIPE_NAMES = tuple(FormScaleRecipe.__dataclass_fields__)
VERIFIED_CATEGORY_MAPS = {
    "1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077": {
        "CHAIR_CozyChair": "chair", "CHAIR_NormalChair": "chair", "TABLE_StandardCaffeeTable": "table",
    },
}
IFC_FURNITURE_CATEGORIES = {
    "CHAIR": "chair", "TABLE": "table", "DESK": "desk", "BED": "bed",
    "FILECABINET": "cabinet", "SHELF": "shelf", "SOFA": "sofa",
}


def _fingerprint(path):
    """Read a content revision without writing the original source."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    sha = digest.hexdigest()
    return {"path": str(Path(path).resolve()), "bytes": Path(path).stat().st_size,
            "sha256": sha, "revision": "sha256:" + sha}


def _write_json(path, payload):
    """Persist finite JSON so missing quantities cannot become NaN or Infinity."""
    Path(path).write_text(json.dumps(_json_value(payload), indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def _entity_ref(entity):
    """Retain the actual STEP reference of a selected source record."""
    return f"ifc-step:{entity.id()}"


def _source_contexts(source):
    """Read authored coordinate facts without treating IFC precision as mesh error."""
    contexts = []
    for context in source.by_type("IfcGeometricRepresentationContext"):
        placement = getattr(context, "WorldCoordinateSystem", None)
        location = getattr(placement, "Location", None)
        axis = getattr(placement, "Axis", None)
        reference = getattr(placement, "RefDirection", None)
        contexts.append({"source_ref": _entity_ref(context), "ifc_class": context.is_a(),
                         "identifier": getattr(context, "ContextIdentifier", None),
                         "context_type": getattr(context, "ContextType", None),
                         "coordinate_space_dimension": getattr(context, "CoordinateSpaceDimension", None),
                         "precision_source_units": getattr(context, "Precision", None),
                         "world_coordinate_system": {
                             "location": list(location.Coordinates) if location else None,
                             "axis": list(axis.DirectionRatios) if axis else None,
                             "reference_direction": list(reference.DirectionRatios) if reference else None}})
    return contexts


def _plane(up):
    """Construct a right-handed horizontal display basis from an explicit unit up."""
    vertical = np.asarray(up, dtype=float)
    if (vertical.shape != (3,) or not np.isfinite(vertical).all()
            or abs(float(np.linalg.norm(vertical)) - 1.) > 1e-12):
        raise ValueError("up must be an explicit finite unit 3-vector")
    vertical = vertical / np.linalg.norm(vertical)
    axis = np.eye(3)[int(np.argmin(np.abs(vertical)))]
    horizontal = axis - np.dot(axis, vertical) * vertical
    horizontal /= np.linalg.norm(horizontal)
    second = np.cross(vertical, horizontal)
    return AnalysisPlane("explicit-up-horizontal", (0., 0., 0.),
                         tuple(tuple(float(x) for x in row) for row in (horizontal, second, vertical)),
                         "group-form-scale-explicit-up-horizontal/v1")


def _missing(member_id, reason):
    """Keep a source-bearing missing geometry record for an original member."""
    return UncertaintyRecord("missing_geometry", reason, (member_id,),
                             "group_form_scale_exact_analysis_extraction", "warning")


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
                             retain_local_witness=False):
    """Read existing Analysis source triangles without welding or retessellation.

    Degeneracy is tested in the exact binary-float source coordinates, before
    units or placement. Every face-referenced coordinate survives for dimensions;
    only exact-zero and exact physical duplicate triangles leave the surface list.
    Other overlapping and internal source surfaces remain; no solid union is made.
    """
    if part.is_a() != "IfcPolygonalFaceSet":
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
    faces = tuple(getattr(part, "Faces", ()) or ())
    if not faces:
        raise ValueError("source Analysis part has no faces")

    # Binary-float denominators are powers of two: a common integer lattice
    # permits exact zero-area tests without epsilon, scaling or float cross loss.
    ratios = [[float(value).as_integer_ratio() for value in point] for point in coordinates]
    denominator = max(pair[1] for point in ratios for pair in point)
    exact = [tuple(numerator * (denominator // divisor) for numerator, divisor in point) for point in ratios]
    referenced, zero_faces, duplicates, unique, retained = set(), [], {}, {}, []
    for face_number, face in enumerate(faces, 1):
        if getattr(face, "InnerCoordIndices", None):
            raise ValueError("source face holes are outside the exact reader")
        indices = tuple(getattr(face, "CoordIndex", ()) or ())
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
        raise ValueError("source Analysis part has no distinct positive-area triangles")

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
        "overlap_policy": OVERLAP_POLICY,
        "overlap_scope": "positive overlapping and internal source faces retained; exact duplicate accounting is per source part; no Boolean union",
    }
    mesh = MeshGeometry3D(
        id=f"mesh:ifc-analysis:{source_id}:{representation_ref}:{part.id()}",
        vertices=tuple(tuple(float(value) for value in point) for point in world),
        triangle_indices=triangles, normals=(), is_manifold=None,
        is_closed=getattr(part, "Closed", None),
        local_to_world_provenance={"method": EXTRACTION_VERSION, "source_scale_to_metres": scale,
                                   "world_transform_with_metre_translation": matrix.tolist(),
                                   "operation": "source coordinates times scale, then placement basis and metre translation exactly once",
                                   **({"form_scale_local_vertices_m": local_m.tolist()} if retain_local_witness else {})},
        source_representation_id=representation_ref,
        tessellation_settings={"method": "existing Analysis direct source triangles", "version": EXTRACTION_VERSION,
                               "representation_identifier": "Analysis", "overlap_policy": OVERLAP_POLICY,
                               "surface_accounting": audit}, units="m")
    return mesh, audit


def _native_family_facts(products, namespace, *, attest_model=False):
    """Read source family properties and corroborate them against occurrence type links."""
    by_type, by_family = defaultdict(set), defaultdict(set)
    rows = {}
    for source_id, product in products.items():
        types = {f"ifc-type:{_native_source_id(relating)}"
                 for relation in (getattr(product, "IsTypedBy", ()) or ())
                 if (relating := getattr(relation, "RelatingType", None)) is not None
                 and getattr(relating, "GlobalId", None)}
        labels, refs = set(), [source_id]
        for definition, _, _ in _native_property_definition_sources(product, "OM_Layout"):
            for prop in getattr(definition, "HasProperties", ()) or ():
                if getattr(prop, "Name", None) == "TypeFamilyId":
                    value = _native_property_value(prop)
                    if isinstance(value, str) and value.strip():
                        labels.add(value.strip())
                        refs.extend((_entity_ref(definition), _entity_ref(prop)))
        # A conflict on a typed occurrence also prevents using that type as a fallback elsewhere.
        for type_ref in types:
            by_type[type_ref].update(labels)
        for label in labels:
            by_family[label].update(types)
        type_ref = next(iter(types)) if len(types) == 1 else None
        rows[source_id] = (type_ref, labels, len(types) > 1, sorted(set(refs)))
    facts = {}
    for source_id, (type_ref, labels, multiple_types, refs) in rows.items():
        label = next(iter(labels)) if len(labels) == 1 else None
        linked = by_type[type_ref] if type_ref is not None else set()
        candidate = label if label is not None else next(iter(linked)) if len(linked) == 1 else None
        refs.extend([type_ref] if type_ref else [])
        corroborated = by_family[candidate] if candidate is not None else set()
        # An occurrence with no type link still inherits conflicts in its proposed mapping.
        conflicting_type = any(len(by_type[ref]) > 1 for ref in corroborated)
        conflict = multiple_types or len(labels) > 1 or len(linked) > 1 or len(corroborated) > 1 or conflicting_type
        qualified = not conflict and candidate is not None and len(corroborated) == 1
        if qualified:
            refs.extend(corroborated)
        facts[source_id] = {
            "source_namespace": namespace, "member_id": f"ifc-object:{source_id}",
            "family_id": candidate if qualified else None,
            "status": "conflict" if conflict else "qualified" if qualified else "missing",
            "source_refs": sorted(set(refs)), "type_ref": type_ref,
            "source_labels": sorted(labels), "method": "IFC OM_Layout.TypeFamilyId corroborated by source type links",
            # A family inherited by an occurrence without its own type link is insufficient for model equality.
            **({"nominal_model_id": candidate if qualified and type_ref in corroborated else None}
               if attest_model else {}),
            "reason": ("source family and IFC type relations disagree" if conflict else
                       None if qualified else "no source-qualified family mapping"),
        }
    return facts


def _category_mapping(path, namespace):
    """Load an explicit family map bound to exactly this revision of the IFC."""
    if path is None:
        return VERIFIED_CATEGORY_MAPS.get(namespace, {})
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or payload.get("source_sha256") != namespace:
        raise ValueError("category map must attest the exact source IFC SHA-256")
    categories = payload.get("categories")
    if (not isinstance(categories, dict) or any(
            not isinstance(key, str) or not key.strip() or key != key.strip()
            or not isinstance(value, str) or not value.strip() or value != value.strip()
            for key, value in categories.items())):
        raise ValueError("category map requires canonical nonempty family and category identifiers")
    return categories


def _native_category_facts(products, families, namespace, category_map):
    """Corroborate standard furniture enums and the revision-bound family vocabulary."""
    facts = {}
    for source_id, product in products.items():
        candidates = set()
        refs = {source_id}
        entities = [product, *(relation.RelatingType for relation in (getattr(product, "IsTypedBy", ()) or ())
                               if getattr(relation, "RelatingType", None) is not None)]
        enums = {getattr(entity, "PredefinedType", None) for entity in entities}
        for entity in entities:
            value = getattr(entity, "PredefinedType", None)
            if value in IFC_FURNITURE_CATEGORIES:
                candidates.add(IFC_FURNITURE_CATEGORIES[value])
                if entity is not product:
                    refs.add(_entity_ref(entity))
        family = families.get(source_id, {})
        family_id = family.get("family_id") if family.get("status") == "qualified" else None
        if family_id in category_map:
            candidates.add(category_map[family_id])
            refs.update((*family["source_refs"], f"category-map:{namespace}:{family_id}"))
        category = next(iter(candidates)) if len(candidates) == 1 else None
        facts[source_id] = {
            "source_namespace": namespace, "member_id": f"ifc-object:{source_id}", "category_id": category,
            "status": "qualified" if category else "conflict" if candidates else "missing",
            "method": "IFC furniture PredefinedType and revision-bound verified family categories",
            "source_refs": sorted(refs), "candidates": sorted(candidates),
            "source_values": sorted(value for value in enums if isinstance(value, str)),
            "reason": ("qualified category assertions disagree" if candidates else
                       "no recognized furniture enum or verified family mapping") if category is None else None,
        }
    return facts


def extract_scene(source, *, ifc_module, group_limit, all_groups, frame, up, up_source,
                  family_namespace=None, numeric_mode=None, pairs=None, numeric_pairs=(),
                  category_map=None, dimension_policy=None, output_version="3"):
    """Extract only existing Analysis parts under separate substitute ownership.

    Direct substitute source triangles bypass native tessellation. Source vertices
    enter metres once and then the complete placement, whose translation is
    already metres. Original objects retain identity/type/group membership;
    substitute objects own proxy geometry. Missing Analysis never falls back to Body.
    """
    if (all_groups is not True and group_limit is None) or (all_groups is True and group_limit is not None):
        raise ValueError("select --group-limit or --all-groups explicitly")
    if group_limit is not None and (isinstance(group_limit, bool) or group_limit < 1):
        raise ValueError("group_limit must be a positive integer")
    if not isinstance(frame, str) or not frame.strip() or not up_source.strip():
        raise ValueError("frame and up_source must be explicit nonempty strings")
    plane = _plane(up)
    units, scale, present, unit_facts = _native_length_unit(source)
    if not present:
        raise ValueError("the IFC does not declare a length unit; no metre fallback is qualified")
    all_authored = sorted((group for group in _native_group_records(source)
                           if group.group_role == "furniture_group"), key=lambda item: item.id)
    authored = tuple(all_authored if all_groups else all_authored[:group_limit])
    if not authored:
        raise ValueError("explicit selection contains no authored furniture groups")
    products = {_native_source_id(entity): entity for entity in source.by_type("IfcProduct")}
    member_ids = sorted({ref for group in authored for ref in group.member_refs})
    family_facts, category_facts = {}, {}
    needed = set(member_ids)
    if family_namespace is not None:
        # Corroborate a type over the source grouping scope before selecting any requested geometry.
        group_names = {_native_source_id(item): getattr(item, "Name", None) for item in source.by_type("IfcGroup")}
        authored = tuple(replace(group, provenance={**group.provenance, "source_name": group_names.get(group.source_id)})
                         for group in authored)
        source_member_ids = {ref.removeprefix("ifc-object:") for group in all_authored for ref in group.member_refs}
        original_products = {key: products[key] for key in sorted(source_member_ids & products.keys())}
        family_facts = _native_family_facts(original_products, family_namespace, attest_model=output_version == "7")
        if category_map is not None:
            category_facts = _native_category_facts(original_products, family_facts, family_namespace, category_map)
        family_objects = {key: MemberGeometry(key, (), fact["type_ref"], None, (key,), False,
                                             {v4.FAMILY_FACT: fact, **(
                                                 {v5.CATEGORY_FACT: category_facts[key.removeprefix("ifc-object:")]}
                                                 if category_map is not None else {})})
                          for key in member_ids
                          if (fact := family_facts.get(key.removeprefix("ifc-object:"))) is not None}
        request = dict(source_namespace=family_namespace, numeric_mode=numeric_mode, pairs=pairs,
                       numeric_pairs=numeric_pairs)
        if output_version == "7":
            *_, cases, needed = v7.plan_requests(authored, family_objects, **request)
            numeric_group_count = sum(any(block.eligible - block.equivalent for block in blocks.values())
                                      for _, _, blocks in cases.values()) if numeric_mode != "labels" else 0
        elif category_map is not None:
            *_, cases, dimensions, surfaces = v5.plan_requests(
                authored, family_objects, **request, dimension_policy=dimension_policy)
            needed = dimensions | surfaces
            numeric_group_count = sum(numeric_mode != "labels" for pair in cases
                                      if cases[pair][2] or cases[pair][0]["conclusion"] == "unknown")
        else:
            _, _, _, numeric_groups, needed = v4.plan_requests(authored, family_objects, **request)
            numeric_group_count = len(numeric_groups)
    geometries, objects, qualification, audits, missing = [], [], {}, {}, []
    for member_id in member_ids:
        global_id = member_id.removeprefix("ifc-object:")
        substitute_id = member_id + ":analysis"
        group_refs = tuple(group.id for group in authored if member_id in group.member_refs)
        entity = products.get(global_id)
        if entity is None:
            missing.append(member_id)
            objects.append(SourceObject(member_id, source_id=global_id, source_role="furniture",
                                        group_refs=group_refs,
                                        uncertainties=(_missing(member_id, "original IFC product is missing"),)))
            audits[member_id] = {"status": "not_available", "reason": "original IFC product is missing"}
            continue
        containers, level, type_ref = _native_container_type_facts(entity)
        factual_properties = {"source_name": getattr(entity, "Name", None)}
        if family_namespace is not None:
            factual_properties[v4.FAMILY_FACT] = family_facts[global_id]
        if category_map is not None:
            factual_properties[v5.CATEGORY_FACT] = category_facts[global_id]
        if member_id not in needed:
            reason = "Analysis geometry is outside the numeric request"
            objects.append(SourceObject(
                member_id, source_id=global_id, source_role="furniture", source_class=entity.is_a(),
                level_ref=level, container_refs=containers, type_ref=type_ref, group_refs=group_refs,
                factual_properties=factual_properties, uncertainties=(_missing(member_id, reason),)))
            audits[member_id] = {"status": "not_evaluated", "reason": reason, "type_ref": type_ref}
            continue
        product_rep = getattr(entity, "Representation", None)
        analyses = tuple(rep for rep in (getattr(product_rep, "Representations", ()) or ())
                       if getattr(rep, "RepresentationIdentifier", None) == "Analysis")
        meshes, errors, parts, complete_analyses = [], [], [], 0
        transform, placement_error = _native_world_transform(entity, float(scale), global_id)
        if placement_error is not None:
            errors.append(placement_error)
        for rep in analyses:
            rep_ref = _entity_ref(rep)
            source_parts = tuple(getattr(rep, "Items", ()) or ())
            rep_complete = bool(source_parts)
            if not source_parts:
                errors.append(_missing(member_id, f"{rep_ref}: exact Analysis representation has no parts"))
            for part in source_parts:
                audit = {"selected_representation_ref": rep_ref, "source_part_ref": _entity_ref(part),
                         "representation_identifier": "Analysis", "representation_type": getattr(rep, "RepresentationType", None),
                         "context_ref": _entity_ref(rep.ContextOfItems) if getattr(rep, "ContextOfItems", None) else None}
                try:
                    if placement_error is not None:
                        raise ValueError("complete source placement failed; identity fallback is unqualified")
                    audit["qualified_identity_wcs_context_ref"] = _identity_context(rep)
                    mesh, surface = read_exact_analysis_part(
                        part, source_id=global_id, representation_ref=rep_ref, length_scale=scale,
                        world_transform=transform, **({"retain_local_witness": True} if family_namespace is not None else {}))
                    meshes.append(mesh)
                    audit.update(mesh_ref=mesh.id, actual_mesh_representation_ref=mesh.source_representation_id,
                                 status="extracted", surface_accounting=surface)
                except (ValueError, TypeError, AttributeError, OverflowError) as error:
                    rep_complete = False
                    audit.update(mesh_ref=None, status="not_available", reason=str(error))
                    errors.append(_missing(member_id, f"{rep_ref}/{_entity_ref(part)}: {error}"))
                parts.append(audit)
            complete_analyses += int(rep_complete)
        complete = bool(analyses and complete_analyses == len(analyses) and placement_error is None)
        if not complete:
            errors.append(_missing(member_id, "one or more exact Analysis representations are missing or failed"))
        # The public original member is an identity-bearing owner, not a second
        # geometry owner. NeutralScene requires an explicit reason for no mesh.
        objects.append(SourceObject(member_id, source_id=global_id, source_role="furniture",
            source_class=entity.is_a(), world_transform=transform, level_ref=level,
            container_refs=containers, geometry_refs=(), type_ref=type_ref, group_refs=group_refs,
            factual_properties=factual_properties,
            provenance={"method": EXTRACTION_VERSION, "consumer": "group_form_scale",
                        "substitute_object_id": substitute_id, "original_geometry_policy": "identity only; Body is not read"},
            uncertainties=(_missing(member_id, "original identity retained; selected Analysis geometry is owned by a separate substitute"),)))
        objects.append(SourceObject(substitute_id, source_id=global_id + ":analysis", source_role="analysis_substitute",
            source_class=entity.is_a(), world_transform=transform, level_ref=level,
            container_refs=containers, geometry_refs=tuple(mesh.id for mesh in meshes),
            factual_properties={"OM_AnalysisRepresentation": {
                "OM_SourceGlobalId": global_id, "OM_SubstituteKind": "MassPatch",
                "OM_AnalysisRole": "analysis_geometry_substitute"}},
            provenance={"method": EXTRACTION_VERSION, "consumer": "group_form_scale",
                        "original_member_id": member_id, "representation_identifier": "Analysis",
                        "overlap_policy": OVERLAP_POLICY, "analysis_parts": parts,
                        "placement_policy": "source coordinate scale once; full basis and metre translation once"},
            uncertainties=tuple(errors)))
        geometries.extend(meshes)
        refs = list(dict.fromkeys([member_id, global_id, substitute_id, *(_entity_ref(rep) for rep in analyses),
                                   *(_entity_ref(part) for rep in analyses for part in (getattr(rep, "Items", ()) or ())),
                                   *(mesh.source_representation_id for mesh in meshes if mesh.source_representation_id)]))
        qualification[member_id] = {
            "original_member_id": member_id, "substitute_object_id": substitute_id,
            "consumer": "group_form_scale", "substitute_kind": "MassPatch",
            "analysis_role": "analysis_geometry_substitute", "overlap_policy": OVERLAP_POLICY,
            "geometry_refs": [mesh.id for mesh in meshes],
            "representation_refs": list(dict.fromkeys(mesh.source_representation_id for mesh in meshes)),
            "representation_identifier": "Analysis", "complete": complete,
            "coordinate_space": "world", "transform_applied": placement_error is None, "frame": frame,
            "method": "existing Analysis triangular IfcPolygonalFaceSet; exact zero/duplicate accounting; SI/world conversion once",
            "version": EXTRACTION_VERSION, "source_refs": refs,
            "geometry_error": {"source_surface_conversion": ("all referenced coordinates and distinct positive source triangles retained; exact zero/duplicate accounting in source audit"
                                                                 if complete else "incomplete; inspect failed source parts and placement qualification"),
                               "floating_point_conversion": "binary-float metre and placement operations; no certified error bound",
                               "original_export_error": "unknown; original source triangles have no certified export error bound",
                               "proxy_equivalence": "not required; quantities describe the saved Analysis substitute, not the detailed original object",
                               "finite_sampling_error": "unknown; source context precision is not a sampling bound"}}
        audits[member_id] = {"selected_analysis_count": len(analyses), "extracted_analysis_count": complete_analyses,
                            "selected_part_count": len(parts), "extracted_part_count": len(meshes),
                            "complete": complete, "parts": parts, "substitute_object_id": substitute_id,
                            "overlap_policy": OVERLAP_POLICY, "dimension_scope": "complete selected Analysis substitute extents",
                            "type_ref": type_ref, "source_name": getattr(entity, "Name", None)}
    scene = _scene_from_records(units, objects, geometries, authored_groups=authored, analysis_units="m")
    source_contexts = _source_contexts(source)
    world = {"method": "ifc_placement_resolution", "source_contexts": source_contexts,
             "source_geometry_coordinates": "world", "source_geometry_units": "m", "frame_declaration": frame,
             "source_unit_facts": unit_facts, "source_scale_to_metres_applied_once": float(scale),
             "explicit_up": list(up), "explicit_up_source": up_source}
    scene = replace(scene, context=replace(scene.context, world_coordinate_system=world, analysis_plane=plane))
    facts = {"ifc_schema": str(source.schema), "ifcopenshell_version": getattr(ifc_module, "version", None),
             "source_group_count": len(all_authored), "selected_group_ids": [group.id for group in authored],
             "selection": {"all_groups": all_groups, "stable_id_group_limit": group_limit,
                           "method": "original authored furniture groups sorted by stable ID"},
             "original_member_count": len(member_ids), "missing_original_member_ids": missing,
             "source_length_unit": units, "analysis_unit": "m", "extraction_version": EXTRACTION_VERSION,
             "source_contexts": source_contexts, "member_extraction": audits}
    if family_namespace is not None:
        facts.update(family_namespace=family_namespace, numeric_mode=numeric_mode,
                     family_facts={key: family_facts[key] for key in sorted(family_facts)},
                     selected_numeric_pair_count=numeric_group_count,
                     geometry_requested_member_count=len(needed))
    if category_map is not None:
        facts.update(category_facts=category_facts,
                     category_mapping={"source_sha256": family_namespace, "categories": category_map})
    return scene, qualification, facts


def run_package_replay(groups, members, *, recipe, up, up_source, scene, frame, source_identity, cache_path,
                       output_version="3", numeric_mode=None, numeric_pairs=(), dimension_policy=None):
    """Demonstrate a cold computation and warm raw hit with a forbidden warm kernel."""
    cache_path = Path(cache_path)
    if cache_path.exists():
        raise FileExistsError("cold replay requires a fresh cache path; choose a new output directory")
    query = FieldQuery(frame=frame, plane=scene.context.analysis_plane.to_dict(), revision=source_identity["revision"])
    sources = {name: f"CLI:--{name.replace('_', '-')} explicit engineering recipe; uncalibrated"
               for name in RECIPE_NAMES}
    sources.update(coordinate_context=f"explicit --up/--up-source ({up_source}); original source-context facts",
                   geometry_qualification=f"original exact source Analysis producer {EXTRACTION_VERSION}",
                   scope="CLI:explicit original-group selection; all unordered pairs in selected scope; no distance supplied",
                   sampling_method=f"locked kernel {SAMPLER}; overlap policy {OVERLAP_POLICY}; recorded NumPy version",
                   solver_methods="locked kernel SciPy assignment/HiGHS versions and explicit numerical controls")
    arguments = dict(up=up, recipe=recipe, parameter_sources=sources, query=query,
                     source_identity=source_identity, cache_path=cache_path, analysis_context=scene.context)
    is_trial = output_version in {"4", "5", "6", "7"}
    implementation = {"4": v4, "5": v5, "6": v5, "7": v7}.get(output_version, package.kernel)
    # Monitor the actual numerical entry point for the selected publication.
    entry_point = {v4: "calculate_group_form_scale_v4", v5: "calculate_group_form_scale_v5",
                   v7: "calculate_group_form_scale_v7"}.get(
        implementation, "calculate_group_form_scale")
    if is_trial:
        arguments.update(version=output_version, numeric_mode=numeric_mode, numeric_pairs=numeric_pairs)
        sources.update(sampling_method=f"{implementation.ALGORITHM}, order {v4.DEGREE}, provisional physical calibration",
                       scope=f"CLI:numeric mode {numeric_mode}; explicit additions {list(numeric_pairs)}")
        if implementation is v5:
            arguments["dimension_policy"] = dimension_policy
    started = perf_counter()
    with patch.object(implementation, entry_point, wraps=getattr(implementation, entry_point)) as counted:
        cold = package.run_group_form_scale_package(groups, members, **arguments)
        cold_call_count = counted.call_count
    cold_seconds = perf_counter() - started
    if cold["cache_hit"]:
        raise AssertionError("fresh raw cache unexpectedly reported a hit")
    started = perf_counter()
    # A hit flag alone does not prove the numerical kernel was actually skipped.
    with patch.object(implementation, entry_point, side_effect=AssertionError("warm replay executed kernel")) as forbidden:
        warm = package.run_group_form_scale_package(groups, members, **arguments)
        warm_call_count = forbidden.call_count
    warm_seconds = perf_counter() - started
    cold_raw = serialize_evidence_package_output(cold["raw_output"])
    warm_raw = serialize_evidence_package_output(warm["raw_output"])
    same_payload = cold_raw["payload_fingerprint"] == warm_raw["payload_fingerprint"]
    if not warm["cache_hit"] or warm_call_count or not same_payload:
        raise AssertionError("warm raw replay did not preserve the exact numerical receipt")
    return cold, {"cold_seconds": cold_seconds, "warm_seconds": warm_seconds,
                  "cold_cache_hit": cold["cache_hit"], "warm_cache_hit": warm["cache_hit"],
                  "cold_kernel_call_count": cold_call_count,
                  "warm_kernel_call_count": warm_call_count, "same_payload_fingerprint": same_payload,
                  "warm_cache_status": warm["cache_status"], "parameter_sources": sources,
                  **({"cold_numeric_work": cold["runtime"], "warm_numeric_work": warm["runtime"]} if is_trial else {}),
                  "timing_scope": "package publication/cache only; excludes IFC extraction, hashing and plotting"}


def _verify_exhaustive(groups, members, *, result, recipe, up, source_identity, numeric_mode, numeric_pairs,
                       output_version="4", dimension_policy=None):
    """Compare the paired output and all member explanations to a no-reuse numeric replay."""
    runtime = {}
    start = perf_counter()
    category_first = output_version in {"5", "6"}
    calculate = {"5": v5.calculate_group_form_scale_v5, "6": v5.calculate_group_form_scale_v5,
                 "7": v7.calculate_group_form_scale_v7}.get(output_version, v4.calculate_group_form_scale_v4)
    options = {"dimension_policy": dimension_policy} if category_first else {}
    exhaustive = calculate(
        groups, members, up=up, recipe=recipe, source_namespace=source_identity["sha256"],
        numeric_mode=numeric_mode, numeric_pairs=numeric_pairs, runtime=runtime, reuse=False, **options)
    actual = {(item.target["identity"], item.channel): item for item in result["raw_output"].outputs}
    checked_rows = 0
    scores = (package.V7_SCORES.items() if output_version == "7" else
              (("group_member_form_difference", "form"), ("group_member_form_similarity", "form_similarity"),
               ("group_composition_similarity", "composition_similarity")))
    composition_key = "category_count_overlap" if output_version == "7" else "assignment"
    for identity, pair in exhaustive["pairs"].items():
        for name, key in scores:
            item, expected = actual[identity, name], pair[key]
            if item.status.value != expected["status"] or item.observation != expected["value"]:
                raise AssertionError(f"no-reuse replay disagrees for {identity} / {name}")
            if ((output_version == "7" or (category_first and key == "form"))
                    and _json_value(item.provenance[key]) != expected):
                raise AssertionError(f"no-reuse replay disagrees for {identity} / {name} evidence")
        if output_version == "6":
            item = actual[identity, v6.CHANNEL]
            expected = v6.overall_similarity(pair)
            if (item.status.value != expected["status"] or item.observation != expected["value"]
                    or _json_value(item.provenance["overall_similarity"]) != expected):
                raise AssertionError(f"no-reuse replay disagrees for {identity} / {v6.CHANNEL}")
        for name, expected in (("composition_comparison", pair["composition"][composition_key]),
                               ("member_form_scale_relations", pair["relations"])):
            actual_observation = _json_value(actual[identity, name].observation)
            actual_fact = actual_observation[composition_key] if name == "composition_comparison" else actual_observation["relations"]
            if actual_fact != expected:
                raise AssertionError(f"no-reuse replay disagrees for {identity} / {name}")
        checked_rows += len(pair["relations"])
    return {"matches_publication": True, "pairs": len(exhaustive["pairs"]), "member_rows": checked_rows,
            "numeric_work": runtime, "seconds": perf_counter() - start,
            "method": "same trial recipe without reusing surface integrals, dimensions or member comparisons"}


def _input_facts(scene, qualification):
    """Summarize actual input identity, coordinates and coverage without duplicating mesh payloads."""
    return {"representation_identifier": "Analysis", "overlap_policy": OVERLAP_POLICY,
            "dimension_scope": "complete selected Analysis substitute extents, not original Body dimensions",
            "context": scene.context.to_dict(), "groups": [group.to_dict() for group in scene.authored_groups],
            "source_objects": [item.to_dict() for item in scene.source_objects],
            "geometry_qualification": qualification,
            "meshes": [{"id": mesh.id, "source_representation_id": mesh.source_representation_id,
                        "units": mesh.units, "vertex_count": len(mesh.vertices),
                        "triangle_count": len(mesh.triangle_indices),
                        "world_coordinate_min": np.min(mesh.vertices, axis=0).tolist(),
                        "world_coordinate_max": np.max(mesh.vertices, axis=0).tolist(),
                        "local_to_world_provenance": dict(mesh.local_to_world_provenance),
                        "tessellation_settings": dict(mesh.tessellation_settings)} for mesh in scene.geometries]}


def _coverage(result):
    """Read published coverage and solver diagnostics rather than recomputing geometry."""
    raw = result["raw_output"]
    descriptions = [item for item in raw.outputs if item.channel == "group_description"]
    forms = [item for item in raw.outputs if item.channel == "group_member_form_difference"]
    rows = [row for item in raw.outputs if item.channel == "member_form_scale_relations"
            for row in item.observation["relations"]]
    category_scores = [item for item in raw.outputs if item.channel == v7.CATEGORY_CHANNEL]
    return {"original_group_count": len(descriptions),
            "distinct_original_member_count": len({member["member_id"] for item in descriptions for member in item.observation["members"]}),
            "requested_group_pairs": len(category_scores) if raw.output_function_version == "7" else len(forms),
            "requested_member_rows": len(rows),
            "computed_member_form_rows": sum(row["cF"]["status"] == "computed" for row in rows),
            **({"score_states": {name: dict(Counter(item.status.value for item in raw.outputs if item.channel == name))
                                 for name in package.V7_SCORES}} if raw.output_function_version == "7" else {}),
            "pairs": [{"pair_id": item.target["identity"], "DF": item.observation,
                       "status": item.status.value, "form": dict(item.provenance["form"])} for item in forms],
            "spatial_context": [{"pair_id": item.target["identity"], "status": item.status.value,
                                 "observation": dict(item.observation)} for item in raw.outputs if item.channel == "spatial_context"]}


def _plot(scene, result, *, recipe, source_identity, path):
    """Show saved substitute samples with shared nominal-type identity colors."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    from scripts.design.group_level import form_scale_display_semantics as display_semantics

    # IFC GlobalIds contain '$'; literal labels must not become math markup.
    plt.rcParams["text.parse_math"] = False
    descriptions = {item.target["identity"]: item.observation for item in result["raw_output"].outputs
                    if item.channel == "group_description"}
    mesh_lookup = {mesh.id: mesh for mesh in scene.geometries}
    objects = {item.id: item for item in scene.source_objects}
    basis = np.asarray(scene.context.analysis_plane.basis)
    groups = scene.authored_groups
    # Use the same authoritative type references and sorted instance labels as
    # the result readers; group-local member order must not redefine identity color.
    group_labels = {identity: f"G{index:02d}" for index, identity in enumerate(sorted(group.id for group in groups), 1)}
    display = display_semantics.with_display_semantics({"groups": [
        {"id": group.id, "label": group_labels[group.id], "members": [
            {"id": member["member_id"], "type_ref": member.get("type_ref"),
             "variant_ref": member.get("variant_ref"),
             "source_name": objects[member["member_id"]].factual_properties.get("source_name")
                            if member["member_id"] in objects else None}
            for member in descriptions[group.id]["members"]]}
        for group in groups]})
    display_members = {group["id"]: {member["id"]: member["display"] for member in group["members"]}
                       for group in display["groups"]}
    types = display["display_semantics"]["types"]
    type_colors = {item["id"]: item["color"] for item in types}
    fig, axes = plt.subplots(len(groups), 2, figsize=(16, 5 * len(groups) + 1), squeeze=False)
    table = []
    for index, group in enumerate(groups):
        description = descriptions[group.id]
        for member in description["members"]:
            member_id = member["member_id"]
            identity = display_members[group.id][member_id]
            type_id = identity["nominal_type_id"]
            color = type_colors.get(type_id, "#dfb6c7")
            member_label = f"{identity['label']} / {type_id or '?'}"
            qualification = member.get("provenance", {}).get("geometry_qualification") or {}
            substitute = objects.get(qualification.get("substitute_object_id"))
            # The original member deliberately owns no geometry. Draw only the
            # separate Analysis owner referenced by this result's qualification.
            geometry_refs = substitute.geometry_refs if substitute is not None and substitute.source_role == "analysis_substitute" else ()
            vertices = [vertex for ref in geometry_refs for vertex in mesh_lookup[ref].vertices]
            samples = member["sampling"].get("points", ())
            for column, coordinate_pair in enumerate(((0, 1), (0, 2))):
                ax = axes[index, column]
                if vertices:
                    projected = np.asarray(vertices) @ basis.T
                    ax.scatter(projected[:, coordinate_pair[0]], projected[:, coordinate_pair[1]],
                               s=.4, color=color, alpha=.25, rasterized=True)
                    center = np.mean(projected, axis=0)
                    ax.annotate(member_label, (center[coordinate_pair[0]], center[coordinate_pair[1]]),
                                fontsize=10, weight="bold")
                if samples:
                    points = np.asarray(samples) @ basis.T
                    ax.scatter(points[:, coordinate_pair[0]], points[:, coordinate_pair[1]],
                               s=8, color=color, marker="x", alpha=.85, linewidths=.5)
            quantities = [f"{member[dim]['value']:.6g}" if member[dim]["value"] is not None
                          else member[dim]["status"] for dim in ("H", "L", "W")]
            table.append([member_label, member_id, *quantities])
        for column, title in enumerate(("Plan", "Side along explicit up")):
            ax = axes[index, column]
            ax.set_title(f"Placement instance {group_labels[group.id]} · {group.id}\n{title}; Analysis substitute vertices + surface samples", fontsize=9)
            ax.set_xlabel("horizontal basis 1 [m]")
            ax.set_ylabel("horizontal basis 2 [m]" if column == 0 else "explicit up [m]")
            ax.set_aspect("equal", adjustable="datalim")
            ax.grid(alpha=.2)
    counts = display["display_semantics"]["counts"]
    fig.suptitle(f"Actual IFC Analysis substitute/source samples | SHA256 {source_identity['sha256']}\n"
                 f"K={recipe.sample_count}, M={recipe.yaw_steps}, seed={recipe.sampling_seed}; "
                 f"{counts['nominal_types']} nominal types / {counts['group_instances']} placement group instances / {counts['member_instances']} member instances", fontsize=10)
    fig.legend(handles=[Patch(facecolor=item["color"], label=item["label"]) for item in types],
               title="T = nominal furniture type from type_ref; effective variants remain separate",
               loc="upper center", bbox_to_anchor=(.5, .955), frameon=False, fontsize=9, ncol=3)
    bottom = min(.32, .08 + .023 * len(table))
    fig.subplots_adjust(bottom=bottom, top=.88, hspace=.35, wspace=.2)
    table_ax = fig.add_axes([.08, .015, .84, bottom - .04])
    table_ax.axis("off")
    artist = table_ax.table(cellText=table, colLabels=["Member instance / type", "Original member ID", "Proxy H [m]", "Proxy L [m]", "Proxy W [m]"],
                            cellLoc="left", loc="center", colWidths=[.14, .45, .13, .13, .13])
    artist.auto_set_font_size(False)
    artist.set_fontsize(8)
    artist.scale(1, 1.25)
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return {"path": str(Path(path).resolve()), "sha256": _fingerprint(path)["sha256"],
            "analysis_layer": "all extracted world/metre Analysis substitute vertices; completeness retained per original member",
            "sample_layer": "published sampling.points in world metres, not normalized_points",
            "dimension_scope": "complete selected Analysis substitute extents, not original Body dimensions",
            "overlap_policy": OVERLAP_POLICY,
            "frame": scene.context.world_coordinate_system["frame_declaration"],
            "basis": scene.context.analysis_plane.to_dict(), "dimension_table": table,
            "display_semantics": display["display_semantics"],
            "display_semantics_helper_sha256": _fingerprint(Path(display_semantics.__file__))["sha256"]}


def _positive_int(value):
    """Reject a scope limit that would silently select no source groups."""
    result = int(value)
    if result < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return result


def _nonempty(value):
    """Require a usable human-readable source for the explicit vertical choice."""
    if not value.strip():
        raise argparse.ArgumentTypeError("must be a nonempty source explanation")
    return value


def build_parser():
    """Expose every numerical recipe control with no hidden all-scene or up default."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ifc", type=Path, default=DEFAULT_IFC)
    parser.add_argument("--output-dir", type=Path, required=True)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--group-limit", type=_positive_int)
    scope.add_argument("--all-groups", action="store_true")
    parser.add_argument("--up", type=float, nargs=3, required=True)
    parser.add_argument("--up-source", type=_nonempty, required=True)
    parser.add_argument("--output-version", choices=("3", "4", "5", "6", "7"), default="3",
                        help="7 publishes category-count overlap and matched-furniture quality independently")
    parser.add_argument("--numeric-mode", choices=v4.NUMERIC_MODES)
    parser.add_argument("--numeric-pair", nargs=2, action="append", default=(), metavar=("GROUP_A", "GROUP_B"),
                        help="Add a canonical original-ID pair to numerical auto mode")
    parser.add_argument("--verify-exhaustive", action="store_true",
                        help="Compare trial evidence to a replay without numerical memoization")
    parser.add_argument("--category-map", type=Path, help="v5–v7 JSON with source_sha256 and verified family categories")
    parser.add_argument("--dimension-policy", type=Path, help="v5/v6 sourced close, different and uncertainty JSON")
    integer_names = {"sample_count", "yaw_steps", "sampling_seed", "transport_max_iterations"}
    for name in RECIPE_NAMES:
        parser.add_argument("--" + name.replace("_", "-"), type=int if name in integer_names else float, required=True)
    return parser


def main(argv=None):
    """Execute the explicit IFC scope, emit reproducible raw evidence and verify replay."""
    parser = build_parser()
    args = parser.parse_args(argv)
    category_first = args.output_version in {"5", "6", "7"}
    is_trial = args.output_version in {"4", "5", "6", "7"}
    if not is_trial and (args.numeric_mode or args.numeric_pair or args.verify_exhaustive):
        parser.error("numeric options require --output-version 4 or later")
    if args.category_map and not category_first:
        parser.error("--category-map requires --output-version 5 or later")
    if args.dimension_policy and args.output_version not in {"5", "6"}:
        parser.error("--dimension-policy requires --output-version 5 or 6")
    if category_first and args.numeric_pair:
        parser.error("--numeric-pair applies to v4; later trials evaluate evidence gates for every selected pair")
    mode = (args.numeric_mode or "auto") if is_trial else None
    if args.numeric_pair and mode != "auto":
        parser.error("--numeric-pair requires auto mode")
    recipe = FormScaleRecipe(**{name: getattr(args, name) for name in RECIPE_NAMES})
    _plane(args.up)
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise FileExistsError("choose an empty output directory to preserve prior evidence")
    source_before = _fingerprint(args.ifc)
    policy = v5.validate_dimension_policy(json.loads(args.dimension_policy.read_text(encoding="utf-8"))
                                          if args.dimension_policy else None)
    frame = "ifc-common-world:" + source_before["sha256"]
    module = importlib.import_module("ifcopenshell")
    started = perf_counter()
    source = module.open(str(args.ifc))
    open_seconds = perf_counter() - started
    scope = {"family_namespace": source_before["sha256"], "numeric_mode": mode,
             "numeric_pairs": args.numeric_pair} if is_trial else {}
    if category_first:
        scope.update(category_map=_category_mapping(args.category_map, source_before["sha256"]),
                     dimension_policy=policy, output_version=args.output_version)
    scene, qualification, extraction = extract_scene(source, ifc_module=module,
        group_limit=args.group_limit, all_groups=args.all_groups, frame=frame,
        up=tuple(args.up), up_source=args.up_source, **scope)
    extraction_seconds = perf_counter() - started
    groups, members = form_scale_scene_inputs(scene, geometry_qualification=qualification)
    _write_json(output / "source_manifest.json", {"schema": "group-form-scale-ifc-source/v2",
                "representation_identifier": "Analysis", "overlap_policy": OVERLAP_POLICY,
                "source_identity": source_before, **extraction})
    _write_json(output / "input_facts.json", _input_facts(scene, qualification))
    result, replay = run_package_replay(groups, members, recipe=recipe, up=tuple(args.up),
        up_source=args.up_source, scene=scene, frame=frame, source_identity=source_before,
        cache_path=output / "raw_cache.json", output_version=args.output_version,
        numeric_mode=mode, numeric_pairs=args.numeric_pair, dimension_policy=policy)
    _write_json(output / "raw_output.json", serialize_evidence_package_output(result["raw_output"]))
    if is_trial:
        view = {"kind": "published-pair-scores", "calibration": v4.CALIBRATION,
                "rendering": "use the saved-pair and original-footprint readers"}
    else:
        view = _plot(scene, result, recipe=recipe, source_identity=source_before,
                     path=output / "analysis_samples_plan_side.png")
    exhaustive = (_verify_exhaustive(groups, members, result=result, recipe=recipe, up=tuple(args.up),
                                     source_identity=source_before, numeric_mode=mode, numeric_pairs=args.numeric_pair,
                                     output_version=args.output_version, dimension_policy=policy)
                  if args.verify_exhaustive else None)
    source_after = _fingerprint(args.ifc)
    if source_before != source_after:
        raise AssertionError("source IFC identity changed during the read-only run")
    report = {"schema": "group-form-scale-ifc-run/v2", "created_utc": datetime.now(timezone.utc).isoformat(),
              "extraction_version": EXTRACTION_VERSION, "representation_identifier": "Analysis",
              "overlap_policy": OVERLAP_POLICY, "dimension_scope": "complete selected Analysis substitute extents",
              "source_before": source_before, "source_after": source_after, "source_unchanged": True,
              "python_version": sys.version, "recipe": asdict(recipe), "explicit_up": args.up,
              "up_source": args.up_source, "frame": frame, "extraction_seconds": extraction_seconds,
              "replay": replay, "coverage": _coverage(result), "cache_key": result["cache_key"],
              "status": result["status"], "view": view,
              "scope_limit": "selected original groups only; engineering smoke, not whole-scene or architectural calibration",
              "geometry_error": {"source_surface_conversion": EXTRACTION_VERSION + "; exact face accounting in source_manifest and input_facts",
                                 "original_export_error": "unknown; no certified original source tessellation error bound",
                                 "proxy_equivalence": "not required; describes saved Analysis substitutes rather than original detailed geometry",
                                 "floating_point_conversion_error": "unknown; no certified bound for metre/placement arithmetic",
                                 "finite_sampling_error": "unknown; source precision does not certify sampling error"}}
    if is_trial:
        report.update(output_function_version=args.output_version, numeric_mode=mode,
                      calibration=v4.CALIBRATION, ifc_open_seconds=open_seconds,
                      extraction_after_open_seconds=extraction_seconds - open_seconds, exhaustive=exhaustive)
        report["geometry_error"].pop("finite_sampling_error")
        report["geometry_error"]["surface_integration"] = "order-four surface moments; calibration pending"
    if args.output_version in {"5", "6"}:
        report["dimension_policy"] = policy
    _write_json(output / "report.json", report)
    _write_json(output / "view_manifest.json", view)
    print(json.dumps({"output_directory": str(output), "source_unchanged": True,
                      "groups": len(groups), "members": len(members),
                      "member_rows": report["coverage"]["requested_member_rows"],
                      "cold_seconds": replay["cold_seconds"], "warm_seconds": replay["warm_seconds"],
                      "warm_kernel_call_count": replay["warm_kernel_call_count"]}, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
