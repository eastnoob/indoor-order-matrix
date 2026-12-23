"""Read Form family and category evidence directly from the original IFC members."""

from collections import defaultdict
import json

from .ifc_analysis_geometry import _entity_ref
from .ifc_bonsai import (
    _native_group_records, _native_property_definition_sources, _native_property_value, _native_source_id,
)

VERIFIED_CATEGORY_MAPS = {
    "1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077": {
        "CHAIR_CozyChair": "chair", "CHAIR_NormalChair": "chair", "TABLE_StandardCaffeeTable": "table",
    },
}
IFC_FURNITURE_CATEGORIES = {
    "CHAIR": "chair", "TABLE": "table", "DESK": "desk", "BED": "bed",
    "FILECABINET": "cabinet", "SHELF": "shelf", "SOFA": "sofa",
}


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


def read_form_facts(model, source_sha256):
    """Return v7 facts by bare GlobalId for the complete original furniture inventory."""
    # Qualify type/label correspondences before any scope filtering so a conflicting
    # occurrence outside the confirmed region cannot validate a local family map.
    members = {ref.removeprefix("ifc-object:") for group in _native_group_records(model)
               if group.group_role == "furniture_group" for ref in group.member_refs}
    products = {}
    for product in model.by_type("IfcProduct"):
        key = _native_source_id(product)
        if key in members:
            if key in products:
                raise ValueError(f"duplicate Form member identity: {key}")
            products[key] = product
    if members - products.keys():
        raise ValueError(f"missing Form members: {sorted(members - products.keys())}")
    families = _native_family_facts(products, source_sha256, attest_model=True)
    categories = _native_category_facts(products, families, source_sha256, _category_mapping(None, source_sha256))
    return families, categories
