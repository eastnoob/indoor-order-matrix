"""Shared IFC-native Form facts and independent exact-Analysis qualification.

Product names and ObjectType text do not establish furniture categories. Optional
family vocabularies must attest the exact source revision before this adapter
combines them with standard IFC enums.
"""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import replace

from .ifc_bonsai import (_native_property_definition_sources, _native_property_value, _native_source_id)
from .ifc_analysis_geometry import EXTRACTION_VERSION, _entity_ref

if "." in (__package__ or ""):
    from ..features.scene_contract import SourceObject, UncertaintyRecord
    from ..features.group_form_scale import OVERLAP_POLICY
else:
    from features.scene_contract import SourceObject, UncertaintyRecord
    from features.group_form_scale import OVERLAP_POLICY

IFC_FURNITURE_CATEGORIES = {
    "CHAIR": "chair", "TABLE": "table", "DESK": "desk", "BED": "bed",
    "FILECABINET": "cabinet", "SHELF": "shelf", "SOFA": "sofa",
}


def validate_category_mapping(payload, namespace):
    """Verify an optional family vocabulary against this exact IFC revision."""
    if not isinstance(payload, Mapping) or payload.get("source_sha256") != namespace:
        raise ValueError("category map must attest the exact source IFC SHA-256")
    categories = payload.get("categories")
    if (not isinstance(categories, Mapping) or any(
            not isinstance(key, str) or not key.strip() or key != key.strip()
            or not isinstance(value, str) or not value.strip() or value != value.strip()
            for key, value in categories.items())):
        raise ValueError("category map requires canonical nonempty family and category identifiers")
    return dict(categories)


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


def qualify_form_scale_analysis(*, member_id, source_id, substitute_id, meshes, selected_refs,
                                parts, complete, transform_applied, frame):
    """Construct the shared source-bearing receipt without borrowing Trend authority."""
    refs = list(dict.fromkeys([member_id, source_id, substitute_id, *selected_refs,
        *(part["source_part_ref"] for part in parts if "source_part_ref" in part),
        *(mesh.source_representation_id for mesh in meshes if mesh.source_representation_id)]))
    return {
        "original_member_id": member_id, "substitute_object_id": substitute_id,
        "consumer": "group_form_scale", "substitute_kind": "MassPatch",
        "analysis_role": "analysis_geometry_substitute", "overlap_policy": OVERLAP_POLICY,
        "geometry_refs": [mesh.id for mesh in meshes],
        "representation_refs": list(dict.fromkeys(mesh.source_representation_id for mesh in meshes)),
        "representation_identifier": "Analysis", "complete": complete,
        "coordinate_space": "world", "transform_applied": transform_applied, "frame": frame,
        "method": "existing Analysis triangular IfcPolygonalFaceSet; exact zero/duplicate accounting; SI/world conversion once",
        "version": EXTRACTION_VERSION, "source_refs": refs,
        "geometry_error": {
            "source_surface_conversion": (
                "all referenced coordinates and distinct positive source triangles retained; exact zero/duplicate accounting in source audit"
                if complete else "incomplete; inspect failed source parts and placement qualification"),
            "floating_point_conversion": "binary-float metre and placement operations; no certified error bound",
            "original_export_error": "unknown; original source triangles have no certified export error bound",
            "proxy_equivalence": "not required; quantities describe the saved Analysis substitute, not the detailed original object",
            "finite_sampling_error": "unknown; source context precision is not a sampling bound"}}


def prepare_form_scale_scene(scene, *, products, namespace, selected_analysis, category_mapping=None):
    """Build a Form-only view from native original facts and already selected meshes.

    ``products`` covers the source grouping scope before admitted-member filtering,
    so a conflicting occurrence cannot disappear from family corroboration.
    ``category_mapping`` is optional and always includes its source_sha256 receipt.
    No geometry is read here and no Trend declaration is extended to another use.
    """
    if not isinstance(namespace, str) or not namespace.strip():
        raise ValueError("Form native facts require the observed source namespace")
    categories = {} if category_mapping is None else validate_category_mapping(category_mapping, namespace)
    families = _native_family_facts(products, namespace, attest_model=True)
    category_facts = _native_category_facts(products, families, namespace, categories)
    members = {key for group in scene.authored_groups for key in group.member_refs}
    selections = tuple(selected_analysis)
    if len({item.member_id for item in selections}) != len(selections):
        raise ValueError("duplicate selected Analysis original member")
    selected = {item.member_id: item for item in selections}
    if selected.keys() - members:
        raise ValueError("Form Analysis handoff contains a member outside this scope")
    objects = {item.id: item for item in scene.source_objects}
    geometries = {mesh.id: mesh for mesh in scene.geometries}
    qualification, additions, updates = {}, [], {}
    for member_id in sorted(members):
        original = objects.get(member_id)
        if original is None:
            continue
        product = products.get(original.source_id)
        if product is None:
            raise ValueError("current original IFC member is missing from the Form fact handoff")
        if getattr(product, "GlobalId", None) != original.source_id:
            raise ValueError("Form native product differs from the original source identity")
        family = families[original.source_id]
        if original.type_ref is not None and original.type_ref != family["type_ref"]:
            raise ValueError("captured original type reference conflicts with current native type")
        selection = selected.get(member_id)
        if selection is not None and selection.source_id != original.source_id:
            raise ValueError("Form Analysis handoff differs from the original source identity")
        analyses = tuple(rep for rep in (getattr(getattr(product, "Representation", None), "Representations", ()) or ())
                         if getattr(rep, "RepresentationIdentifier", None) == "Analysis")
        if selection is not None:
            native_refs = {_entity_ref(rep) for rep in analyses}
            expected_parts = {(_entity_ref(rep), _entity_ref(part)) for rep in analyses
                              for part in (getattr(rep, "Items", ()) or ())}
            actual_parts = {(part.get("selected_representation_ref"), part.get("source_part_ref"))
                            for part in selection.parts}
            selected_meshes = {mesh.id: mesh for mesh in selection.meshes}
            extracted_parts = {part.get("mesh_ref"): part for part in selection.parts
                               if part.get("status") == "extracted"}
            if (set(selection.selected_refs) != native_refs or actual_parts != expected_parts
                    or set(selected_meshes) != set(extracted_parts)
                    or any(mesh.source_representation_id not in native_refs or
                           extracted_parts[mesh.id].get("actual_mesh_representation_ref") != mesh.source_representation_id
                           for mesh in selection.meshes)):
                raise ValueError("selected Form Analysis representation evidence differs from current native source")
        # Missing in the native source differs from an observed representation
        # that vanished during handoff. Neither silently falls back to Body.
        availability = ("missing_in_source" if not analyses else
                        "handoff_missing" if selection is None else
                        "complete" if selection.complete else "read_failed")
        updates[member_id] = replace(original, type_ref=family["type_ref"], factual_properties={
            **original.factual_properties, "form_scale_family": family,
            "form_scale_category": category_facts[original.source_id],
            "form_scale_input_status": {"analysis": availability, "type": "present" if family["type_ref"] else "missing_in_source"}})
        substitute_id = f"{member_id}:exact-ifc-analysis:form-scale"
        meshes = () if selection is None else selection.meshes
        parts = (() if selection is None else selection.parts)
        if availability == "handoff_missing":
            parts = ({"status": "not_available", "reason": "native Analysis was observed but its selected mesh handoff is missing"},)
        for mesh in meshes:
            if mesh.id in geometries and geometries[mesh.id] != mesh:
                raise ValueError("Form selected mesh conflicts with current geometry identity")
            geometries[mesh.id] = mesh
        if substitute_id in objects:
            raise ValueError("independent Form substitute identity conflicts with an existing source object")
        additions.append(SourceObject(substitute_id, source_id=f"{original.source_id}:analysis:form-scale",
            source_role="analysis_substitute", geometry_refs=tuple(mesh.id for mesh in meshes),
            factual_properties={"OM_AnalysisRepresentation": {"OM_SourceGlobalId": original.source_id,
                "OM_SubstituteKind": "MassPatch", "OM_AnalysisRole": "analysis_geometry_substitute"}},
            provenance={"consumer": "group_form_scale", "representation_identifier": "Analysis",
                        "original_member_id": member_id, "analysis_parts": parts,
                        "input_status": availability, "method": EXTRACTION_VERSION},
            uncertainties=(() if meshes else (UncertaintyRecord("missing_geometry",
                "exact Analysis is unavailable; inspect input_status and source selection failures",
                (member_id, original.source_id), EXTRACTION_VERSION, "warning"),))))
        qualified_transform = all(mesh.units == "m" and
            mesh.local_to_world_provenance.get("world_transform_applied") is True for mesh in meshes)
        receipt = qualify_form_scale_analysis(member_id=member_id, source_id=original.source_id,
            substitute_id=substitute_id, meshes=meshes, selected_refs=selection.selected_refs if selection else (),
            parts=parts, complete=bool(selection and selection.complete), transform_applied=qualified_transform, frame="world")
        qualification[member_id] = {**receipt, "input_status": availability,
            "method": "independent Form qualification of exact selected IFC Analysis; geometry reused without rereading",
            "source_selection_failures": () if selection is None else selection.failures}
    view = replace(scene, source_objects=tuple(updates.get(item.id, item) for item in scene.source_objects) + tuple(additions),
                   geometries=tuple(geometries.values()))
    return view, qualification


