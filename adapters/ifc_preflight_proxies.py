"""Translate explicit IFC sidecar ownership into neutral occupancy bindings."""

from collections import defaultdict
from dataclasses import replace

from .ifc_analysis_geometry import _entity_ref, _identity_context
from .ifc_bonsai import _native_property_definition_sources, _native_property_value

if "." in __package__:
    from ..features.evidence_preflight import CheckItem, REQUIRED
    from ..features.neutral_scene_views import _is_original_physical_source
    from ..features.substitute_contract import load_substitute_registry, resolve_substitute_contract
else:
    from features.evidence_preflight import CheckItem, REQUIRED
    from features.neutral_scene_views import _is_original_physical_source
    from features.substitute_contract import load_substitute_registry, resolve_substitute_contract


def _claims(definitions):
    """Preserve disagreements within the winning scope instead of taking the last property."""
    values = defaultdict(list)
    for definition, scope, _ in definitions:
        for prop in definition.HasProperties:
            value = _native_property_value(prop)
            if isinstance(value, list):
                # A list names simultaneous owners. An enumeration only offers alternatives.
                value = tuple(value) if prop.is_a("IfcPropertyListValue") else None
            values[scope, prop.Name].append(value)
    claims = {}
    for _, name in values:
        entries = values.get(("occurrence", name), values.get(("type", name)))
        claims[name] = entries[0] if all(item == entries[0] for item in entries) else None
    return claims


def _originals(claim, products, sources):
    """Resolve exact GlobalIds or unique export Tags against the complete product inventory."""
    tokens = claim if isinstance(claim, tuple) else (claim,)
    owners = []
    for token in tokens:
        if not isinstance(token, str) or not token.strip() or len(products.get(token, ())) != 1:
            raise ValueError("原件标识缺失、找不到或不唯一")
        product, = products[token]
        owner = sources.get(product.GlobalId)
        if (owner is None or owner.provenance.get("source_step_id") != product.id()
                or not _is_original_physical_source(owner)
                or owner.source_role in {"spatial_container", "spatial_zone", "grid"}):
            raise ValueError("未对应唯一的实体原件")
        owners.append(owner.id)
    if not owners or len(set(owners)) != len(owners):
        raise ValueError("覆盖清单为空或重复引用原件")
    return tuple(sorted(owners))


def _candidate_error(product, target, claims, binding, registry):
    """Check the actual authored role and proxy surface before normalizing the operation."""
    authored = {**binding, "analysis_role": claims.get("OM_AnalysisRole")}
    contract = resolve_substitute_contract(authored, "physical_occupancy", registry)
    if contract["status"] != "accepted":
        return contract["reason_code"]
    if (claims.get("OM_VisibilityPolicy", "analysis_only") != "analysis_only"
            or str(claims.get("OM_Authoritative", False)).lower() != "false"):
        return "conflicting_proxy_policy"
    # The exporter's independent proxy carries its own Body. Never relabel an
    # original product's Body or transfer this permission to Trend or Isovist.
    reps = tuple(rep for rep in getattr(product.Representation, "Representations", ())
                 if rep.RepresentationIdentifier == "Body")
    if (len(reps) != 1 or not reps[0].Items
            or target.provenance.get("exact_selected_representation_refs") != (_entity_ref(reps[0]),)):
        return "unverified_proxy_body"
    try:
        _identity_context(reps[0])
    except ValueError:
        return "unverified_proxy_frame"
    return None


def prepare_proxies(model, scene):
    """Bind separate occupancy products while leaving geometry selection to prepare_geometry."""
    sources = {source.source_id: source for source in scene.source_objects}
    products = defaultdict(list)
    for product in model.by_type("IfcProduct"):
        for token in {product.GlobalId, getattr(product, "Tag", None)}:
            if token:
                products[token].append(product)
    registry = load_substitute_registry()
    changes, bindings, rows = {}, defaultdict(list), []
    for product in model.by_type("IfcBuildingElementProxy"):
        definitions = _native_property_definition_sources(product, "OM_AnalysisProxy")
        if not definitions:
            continue
        target = sources.get(product.GlobalId)
        key = f"ifc-object:{product.GlobalId}" if product.GlobalId else _entity_ref(product)
        try:
            claims = _claims(definitions)
            owners = _originals(claims.get("OM_SourceGlobalId"), products, sources)
            if (target is None or target.source_role != "analysis_substitute"
                    or target.provenance.get("source_step_id") != product.id()):
                raise ValueError("独立替身与场景交接不符")
        except ValueError as error:
            rows.append(CheckItem("proxy_owners", "red", f"独立占用替身归属不明，{error}",
                                  REQUIRED["occupancy"], (key,), "核对 OM_SourceGlobalId 与原件标识"))
            continue
        # A defective candidate remains a declared binding. This lets the
        # shared selector check all covered originals together before fallback.
        evidence = {"method": "ifc-sidecar-occupancy/1", "representation_identifier": "GeneratedProxy",
                    "native_representation_identifier": "Body", "source_step_id": product.id(),
                    "geometry_refs": target.geometry_refs, "declared_owner": claims["OM_SourceGlobalId"],
                    "declared_role": claims.get("OM_AnalysisRole")}
        binding = {"substitute_id": target.id, "consumer": "physical_occupancy",
                   "substitute_kind": claims.get("OM_ProxyKind"), "provenance": evidence,
                   "representation_identifier": "GeneratedProxy",
                   "analysis_role": registry["operations"]["physical_occupancy"]["input"]}
        error = _candidate_error(product, target, claims, {**binding, "source_object_id": owners[0]}, registry)
        facts = dict(target.factual_properties)
        if isinstance(claims["OM_SourceGlobalId"], tuple):
            # The neutral single-owner assertion is incompatible with list
            # syntax. Preserve the source list above and compare exact coverage.
            facts["OM_AnalysisProxy"] = {k: v for k, v in facts["OM_AnalysisProxy"].items()
                                         if k != "OM_SourceGlobalId"}
        facts["OM_PhysicalOccupancy"] = {"represented_source_ids": owners}
        provenance = {**target.provenance, **evidence}
        if error:
            provenance["analysis_binding_rejection"] = error
        changes[target.id] = replace(target, factual_properties=facts, provenance=provenance)
        for owner in owners:
            bindings[owner].append({**binding, "source_object_id": owner})
        rows.append(CheckItem("proxy_owners", "green", "独立占用替身的原件清单已核实",
                              REQUIRED["occupancy"], (key, *owners), selected="OM_SourceGlobalId"))
    if not changes:
        return scene, tuple(rows)
    # Preserve inline Trend bindings and every competing occupancy candidate.
    for source in scene.source_objects:
        if source.id in bindings:
            facts = dict(source.factual_properties)
            facts["OM_FunctionSubstitutes"] = (*facts.get("OM_FunctionSubstitutes", ()), *bindings[source.id])
            changes[source.id] = replace(source, factual_properties=facts)
    return replace(scene, source_objects=tuple(changes.get(obj.id, obj) for obj in scene.source_objects)), tuple(rows)
