"""Select and recheck the real geometry used by Trend and physical occupancy."""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace

from shapely.errors import GEOSException

from .analysis_substitute_discovery import (
    _geometry_rejection, _resolve_declared_representation, _unresolved,
)
from .evidence_preflight import CheckItem, REQUIRED
from .geometry_substitutes import mass_patch_from_mesh
from .geometry_views import plan_projection
from .neutral_scene_views import _is_original_physical_source, furniture_analysis_participation
from .scene_contract import NeutralSceneV2
from .substitute_contract import resolve_substitute_contract


@dataclass(frozen=True)
class GeometryChoice:
    """Keep provenance separate from a source object's unchanged geometry and declarations."""

    operation: str
    original_source_id: str
    selected_source: str | None
    representation: str
    geometry_refs: tuple[str, ...]
    coverage: tuple[str, ...]
    reason: str
    candidates: tuple[str, ...]
    world_z_m: float | None = None
    version: str = "evidence-geometry/1"


def geometry_choice(scene, member_id, operation):
    """Read a stored choice for audit. Consumers also verify it against current facts."""
    if not scene.context.capability_flags.get("evidence_geometry_selection"):
        return None
    owners = [item for item in scene.source_objects if item.id == member_id]
    if len(owners) != 1:
        return None
    data = owners[0].provenance.get("evidence_geometry", {}).get(operation)
    return GeometryChoice(**data) if data else None


def _bindings(source, consumer):
    """Find declarations that actually claim the requested operation."""
    raw = source.factual_properties.get("OM_FunctionSubstitutes")
    return tuple(item for item in raw if isinstance(item, Mapping) and item.get("consumer") == consumer
                 ) if isinstance(raw, (tuple, list)) else ()


def _coverage(scene):
    """Join forward and reverse claims so overlapping failures recover as one set."""
    targets = defaultdict(set)
    for source in scene.source_objects:
        for binding in _bindings(source, "physical_occupancy"):
            target = binding.get("substitute_id")
            if isinstance(target, str) and target:
                targets[target].add(source.id)
        facts = source.factual_properties.get("OM_PhysicalOccupancy")
        declared = facts.get("represented_source_ids") if isinstance(facts, Mapping) else None
        if source.source_role == "analysis_substitute" and isinstance(declared, (list, tuple)):
            targets[source.id].update(ref for ref in declared if isinstance(ref, str) and ref)
    owners = {}
    for target, ids in targets.items():
        # An owner bound to two different proxies links their full owner sets.
        group, candidates = set(ids), {target}
        for member in ids:
            if member in owners:
                group.update(owners[member][0])
                candidates.update(owners[member][1])
        for member in group:
            owners[member] = group, candidates
    return owners


def _frame_error(source, scene):
    """Reject contradictory placements, including unqualified native world transforms."""
    if any(item.code == "invalid_ifc_placement" for item in source.uncertainties):
        return "invalid_ifc_placement"
    for mesh in scene.geometries:
        if mesh.id not in source.geometry_refs:
            continue
        frame = mesh.local_to_world_provenance
        if (frame.get("transform_applied") is False or frame.get("coordinate_space", "world") != "world"
                or frame.get("world_transform_applied") is False):
            return "geometry_frame_unqualified"
    return None


def _use_error(scene, target, operation, query):
    """Check the selected projection moments or actual closed section before admitting it."""
    error = _frame_error(target, scene)
    if error or operation == "physical_occupancy":
        return error
    meshes = [mesh for mesh in scene.geometries if mesh.id in target.geometry_refs]
    try:
        if operation == "physical_occupancy_section":
            from .section_views import SECTION_ALGORITHM, exact_plane_section, section_query_height, section_record_rejection

            if len(meshes) != 1:
                return "unsafe_multi_mesh_section_combination"
            height = section_query_height(query)
            record = {"id": target.id, "section": exact_plane_section(
                mass_patch_from_mesh(meshes[0]), world_z_m=height),
                "section_evidence": {"source_object_id": target.id, "geometry_refs": target.geometry_refs,
                                     "algorithm": SECTION_ALGORITHM, "query": query}}
            return section_record_rejection(record, target.geometry_refs, query)
        from .group_self_description import _member_geometry

        components = [part for mesh in meshes for part in
                      plan_projection(mass_patch_from_mesh(mesh), scene.context.analysis_plane).components]
        _, error = _member_geometry({"id": target.id, "geometry_components": components,
                                     "geometry_refs": target.geometry_refs},
                                    scene.context.geometry_tolerance, local_moments=True)
        return error
    except (ValueError, GEOSException):
        return "geometry_query_failed"


def _tag_conflicts(scene, source):
    """Find other native occurrences that can also claim this exported Tag."""
    tag = source.provenance.get("tag")
    if not isinstance(tag, str) or not tag.strip():
        return ()
    # A virtual Analysis record repeats the product's own provenance. Real
    # stand-alone proxies, including their GlobalIds, remain separate owners.
    return tuple(sorted(item.id for item in scene.source_objects
                        if item.id != source.id and tag in (item.source_id, item.provenance.get("tag"))
                        and not (item.source_role == "analysis_substitute"
                                 and item.source_id == f"{source.source_id}:analysis")))


def _bind_owner_tags(scene):
    """Retain ambiguity even if the conflicting occurrence is later outside the metric scope."""
    sources = []
    for item in scene.source_objects:
        conflicts = _tag_conflicts(scene, item) if _is_original_physical_source(item) else ()
        if conflicts != item.provenance.get("evidence_tag_conflicts", ()):
            provenance = dict(item.provenance)
            provenance.pop("evidence_tag_conflicts", None)
            if conflicts:
                provenance["evidence_tag_conflicts"] = conflicts
            item = replace(item, provenance=provenance)
        sources.append(item)
    return replace(scene, source_objects=tuple(sources))


def _ownership_error(scene, source, target, resolution):
    """Cross-check authored references, the native product and any declared reverse owner."""
    if target.provenance.get("analysis_binding_rejection"):
        return target.provenance["analysis_binding_rejection"]
    if resolution["operation"] == "trend":
        claims = [owner.id for owner in scene.source_objects for declaration in _bindings(owner, "trend")
                  if declaration.get("substitute_id") == target.id]
        if claims != [source.id]:
            return "nonexclusive_trend_binding"
        if set(target.geometry_refs) & set(source.geometry_refs):
            return "substitute_reuses_body_mesh"
        if target.source_id and target.source_id.endswith(":analysis") and target.source_id != f"{source.source_id}:analysis":
            return "source_owner_mismatch"
    for provenance in (resolution["provenance"], target.provenance):
        if "geometry_refs" in provenance and provenance["geometry_refs"] != target.geometry_refs:
            return "stale_substitute_geometry_refs"
        if provenance.get("world_transform_applied") is False:
            return "geometry_frame_unqualified"
        for name in ("source_global_id", "exact_analysis_owner_source_id"):
            if name in provenance and provenance[name] != source.source_id:
                return "source_owner_mismatch"
    for name, kind in (("OM_AnalysisRepresentation", "OM_SubstituteKind"), ("OM_AnalysisProxy", "OM_ProxyKind")):
        record = target.factual_properties.get(name)
        if not isinstance(record, Mapping):
            continue
        # A generated function binding cannot override incompatible declarations
        # on the actual geometry. Check authored exceptions against this use.
        binding = resolution["binding"]
        authored = {**binding, "source_object_id": source.id,
                    "substitute_kind": record.get(kind, binding["substitute_kind"]),
                    "analysis_role": record.get("OM_AnalysisRole", binding["analysis_role"])}
        if authored != binding:
            match = resolve_substitute_contract(authored, binding["consumer"])
            if match["status"] != "accepted":
                return match["reason_code"]
        if "OM_SourceGlobalId" in record:
            declared = record["OM_SourceGlobalId"]
            if not isinstance(declared, str) or not declared.strip():
                return "source_owner_mismatch"
            if declared != source.source_id:
                if declared != source.provenance.get("tag"):
                    return "source_owner_mismatch"
                if source.provenance.get("evidence_tag_conflicts") or _tag_conflicts(scene, source):
                    return "ambiguous_source_tag"
    return None


def _select(scene, member, operation, query, *, coverage=None, excluded=()):
    """Validate one connected ownership set before returning any individual result."""
    members, candidates = {member}, set()
    if operation != "trend":
        if coverage is None:
            coverage = _coverage(scene)
        members, candidates = coverage.get(member, (members, candidates))
    owners = [item for item in scene.source_objects if item.id in members]
    if operation == "trend" and owners:
        candidates = {item["substitute_id"] for item in _bindings(owners[0], "trend")
                      if isinstance(item.get("substitute_id"), str)}
    ids = tuple(sorted(members))
    rejected = ""
    blocked = ""
    target = None
    resolutions = {}
    if len(owners) != len(members) or {item.id for item in owners} != members or any(
            not _is_original_physical_source(item) for item in owners):
        blocked = "missing_or_ambiguous_original_owner"
    elif operation == "trend" and furniture_analysis_participation(owners[0]) in ("excluded", "unknown"):
        blocked = "ineligible_original_member"
    elif len(candidates) > 1:
        rejected = "multiple_substitute_candidates"
    elif members.intersection(excluded) and members.difference(excluded):
        rejected = "mixed_domain_and_interior_coverage"
    else:
        for owner in owners:
            result = _resolve_declared_representation(scene, owner.id, operation, query=query)
            resolutions[owner.id] = result
            if result["status"] == "unresolved":
                rejected = result["reason"]
            elif result["status"] == "original":
                if candidates:
                    rejected = "missing_reverse_binding"
            elif result["coverage"] != ids or result.get("rejections"):
                rejected = "inconsistent_substitute_declarations"
            else:
                target = next(item for item in scene.source_objects if item.id == result["selected_source"])
                rejected = _ownership_error(scene, owner, target, result)
            if rejected:
                break
        if target and not rejected:
            rejected = _use_error(scene, target, operation, query)
    if not blocked and (not target or rejected):
        # Never use a shared proxy's partial coverage as evidence for its other owners.
        # Check every real Body before admitting even the first one to a consumer.
        target = None
        for owner in owners:
            if owner.provenance.get("representation_identifier", "Body") != "Body":
                blocked = "original_not_body"
            else:
                kind = "exact_world_plane_section" if operation == "physical_occupancy_section" else "plan_projection"
                blocked = (_geometry_rejection(scene, owner, kind, query)
                           or _use_error(scene, owner, operation, query))
            if blocked:
                blocked = f"{owner.id}: {blocked}"
                break
    owner = next((item for item in owners if item.id == member), None)
    selected = None if blocked else target or owner
    representation = "" if blocked else target.provenance["representation_identifier"] if target else "Body"
    reason = " / ".join(filter(None, (rejected, blocked)))
    choice = GeometryChoice(
        operation, member, selected.id if selected else None, representation,
        tuple(selected.geometry_refs) if selected else (), ids, reason, tuple(sorted(candidates)),
        query.get("world_z_m") if query else None)
    return choice, resolutions.get(member)


def _exclusions(scene):
    """Match the explicit support, boundary and storey exclusions used at execution."""
    from .analysis_requests import _scope_exclusions

    excluded = _scope_exclusions(scene)[0] if scene.analysis_domain is not None else set()
    excluded.update(item.id for item in scene.source_objects
                    if item.source_role in ("spatial_container", "spatial_zone", "grid")
                    or isinstance(item.factual_properties.get("analysis_scope_exclusion"), Mapping))
    return excluded


def resolve_prepared_geometry(scene, member, operation, query):
    """Re-derive the decision to reject stale declarations, changed coverage or query."""
    choice = geometry_choice(scene, member, operation)
    if choice is None:
        return None
    effective_query = query if operation == "physical_occupancy_section" else None
    excluded = _exclusions(scene) if operation != "trend" and len(choice.coverage) > 1 else ()
    fresh, result = _select(scene, member, operation, effective_query, excluded=excluded)
    kind = {"trend": "plan_projection", "physical_occupancy": "whole_height_planar_mass_patch",
            "physical_occupancy_section": "exact_world_plane_section"}[operation]
    base = {"operation": operation, "original_source_id": member, "geometry_query": kind,
            "geometry_choice": asdict(choice)}
    if effective_query is not None:
        base["query"] = dict(effective_query)
    if choice != fresh or not choice.selected_source:
        reason = "stale_geometry_choice" if choice != fresh else choice.reason
        return _unresolved({**base, "required_coverage": choice.coverage}, reason, source_object_id=member)
    if choice.representation != "Body":
        return {**result, **base}
    owner = next(item for item in scene.source_objects if item.id == member)
    diagnostics = [{"reason": choice.reason, "candidates": choice.candidates}] if choice.reason else []
    return {**base, "source_object_id": member, "status": "original",
            "selected_source": member, "selected_geometry": choice.geometry_refs, "coverage": (member,),
            "provenance": {**owner.provenance, "representation_identifier": "Body"},
            "reason": "qualified_original_fallback" if diagnostics else "qualified_original_geometry",
            "selected_substitute_id": None, "substitute_source_object_id": None,
            "rejection_diagnostics": diagnostics, "rejections": diagnostics}


def _row(choice):
    """Report a finding against the original products, including all shared owners."""
    rule = "trend_geometry" if choice.operation == "trend" else "occupancy"
    if not choice.selected_source:
        level, message, remedy = "red", f"无法核实所需几何（{choice.reason}）", "核对原件、归属与世界坐标后重查"
    elif choice.reason:
        level, message = "yellow", f"替身不可用，原件已核实（{choice.reason}）"
        remedy = "修复替身及覆盖声明后重查"
    else:
        level, message, remedy = "green", "几何与归属已核实", ""
    return CheckItem(rule, level, message, REQUIRED[rule], choice.coverage, remedy,
                     selected=choice.representation, stage="scene")


def prepare_geometry(scene: NeutralSceneV2, *, query=None):
    """Return a new neutral snapshot with opt-in choices, leaving original refs intact."""
    if not isinstance(scene, NeutralSceneV2):
        raise TypeError("geometry selection requires a NeutralSceneV2")
    scene = _bind_owner_tags(scene)
    members = {ref for group in scene.authored_groups if group.group_role == "furniture_group"
               for ref in group.member_refs}
    excluded = _exclusions(scene)
    physical = {item.id for item in scene.source_objects if _is_original_physical_source(item)} - excluded
    coverage = _coverage(scene)
    choices = defaultdict(dict)
    rows = []
    operation = "physical_occupancy" if query is None else "physical_occupancy_section"
    for use, originals in (("trend", members), (operation, physical)):
        seen = set()
        for member in sorted(originals):
            choice, _ = _select(scene, member, use, None if use == "trend" else query,
                                coverage=coverage, excluded=excluded)
            choices[member][use] = asdict(choice)
            if member not in seen:
                rows.append(_row(choice))
                seen.update(choice.coverage)
        if not originals:
            rule = "trend_geometry" if use == "trend" else "occupancy"
            rows.append(CheckItem(rule, "green", "无适用对象", REQUIRED[rule], stage="scene"))
    sources = []
    for item in scene.source_objects:
        provenance = dict(item.provenance)
        provenance.pop("evidence_geometry", None)
        if item.id in choices:
            provenance["evidence_geometry"] = choices[item.id]
        sources.append(replace(item, provenance=provenance) if provenance != item.provenance else item)
    context = replace(scene.context, capability_flags={**scene.context.capability_flags,
                                                       "evidence_geometry_selection": True})
    return replace(scene, context=context, source_objects=tuple(sources)), tuple(rows)
