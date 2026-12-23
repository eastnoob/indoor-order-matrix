"""Qualify original members, including explicit preflight surface selections."""

from collections.abc import Mapping

from .field_core import _json_value, fingerprint_evidence_dependency
from .group_form_scale import MemberGeometry, OVERLAP_POLICY
from .scene_contract import MeshGeometry3D, NeutralSceneV2


GEOMETRY_FAILURE = "form_scale_geometry_failure"
FORM_SELECTION = "complete-member-source-surfaces/v1"


def _selected_reason(fact, meshes, *, frame, member_id):
    """Bind an opted-in selection to its actual owner, world geometry and semantics."""
    name = fact.get("representation_identifier")
    if (name not in ("Analysis", "Body") or fact.get("original_member_id") != member_id
            or fact.get("consumer") != "group_form_scale" or fact.get("complete") is not True
            or fact.get("overlap_policy") != OVERLAP_POLICY or not fact.get("geometry_error")
            or not fact.get("source_sha256") or not fact.get("selection_policy")):
        return "incomplete Form selection or wrong original member"
    if (fact.get("coordinate_space") != "world" or fact.get("transform_applied") is not True
            or fact.get("frame") != "world" or (frame is not None and frame != fact["frame"])):
        return "Form selection does not bind the query world frame"
    # Body belongs to the original. No substitute object, role or repurposed
    # Analysis identifier is admissible on a fallback.
    if name == "Body":
        if (not fact.get("rejected_analysis") or fact.get("substitute_object_id") is not None
                or fact.get("substitute_kind") is not None or fact.get("analysis_role") is not None):
            return "Body selection requires original ownership and the rejected Analysis reason"
    elif (fact.get("substitute_object_id") != member_id + ":analysis"
          or fact.get("substitute_kind") != "MassPatch" or fact.get("rejected_analysis") is not None
          or fact.get("analysis_role") != "analysis_geometry_substitute"):
        return "Analysis selection requires the bound MassPatch owner"
    for key in ("form_scale_family", "form_scale_category"):
        semantic = fact.get(key)
        if (not isinstance(semantic, Mapping) or semantic.get("member_id") != member_id
                or semantic.get("source_namespace") != fact["source_sha256"]):
            return "Form semantic evidence does not bind this original and revision"
    refs = tuple(fact.get("representation_refs", ()))
    if (len(refs) != 1 or not meshes or any(not isinstance(mesh, MeshGeometry3D) for mesh in meshes)
            or tuple(fact.get("geometry_refs", ())) != tuple(mesh.id for mesh in meshes)
            or len(set(mesh.id for mesh in meshes)) != len(meshes)
            or not {member_id, refs[0], *(mesh.id for mesh in meshes)} <= set(fact.get("source_refs", ()))
            or any(mesh.source_representation_id != refs[0] or mesh.units != "m" or not mesh.triangle_indices
                   or mesh.tessellation_settings.get("representation_identifier") != name for mesh in meshes)
            or fact.get("mesh_fingerprint") != fingerprint_evidence_dependency(meshes)):
        return "Form selection differs from its qualified surface geometry"
    return None


def selected_form_member(source, qualification):
    """Use the same detached source surfaces during preflight and numeric dispatch."""
    if source is None or source.source_role != "furniture":
        raise ValueError("missing original furniture occurrence")
    fact = dict(qualification)
    meshes = tuple(fact.pop("selected_meshes", ()))
    reason = _qualification_reason(fact, meshes, frame="world", member_id=source.id)
    if reason:
        raise ValueError(reason)
    if (source.source_id != fact["original_source_id"] or source.type_ref != fact["form_scale_family"]["type_ref"]
            or source.world_transform != fact["world_transform"]
            or source.provenance.get("source_step_id") != fact["original_step_id"]):
        raise ValueError("Form selection differs from the current original occurrence")
    # Direct source extraction keeps referenced vertices that may have been
    # dropped by generic display tessellation. Never replay a placement here.
    provenance = {
        "geometry_qualification": fact, "qualification_reason": None,
        "source_object": source.to_dict(), "source_identity_refs": (source.id, source.source_id),
        "source_measure": {key: fact.get(key) for key in ("representation_identifier", "substitute_kind", "overlap_policy")},
        "form_scale_family": fact["form_scale_family"], "form_scale_category": fact["form_scale_category"],
        "transform_policy": "selected world-metre meshes, source placement already applied",
    }
    return MemberGeometry(source.id, meshes, source.type_ref, None, tuple(fact["source_refs"]), True, provenance)


def _qualification_reason(qualification, meshes, *, frame=None, member_id=None):
    """Explain a failed substitute handoff without borrowing another consumer's role."""
    if not isinstance(qualification, Mapping):
        return "explicit Analysis substitute qualification is missing"
    if qualification.get("version") == FORM_SELECTION:
        return _selected_reason(qualification, meshes, frame=frame, member_id=member_id)
    for name in ("method", "version", "frame", "original_member_id", "substitute_object_id"):
        if not isinstance(qualification.get(name), str) or not qualification[name].strip():
            return f"Analysis substitute qualification requires {name}"
    required = {"representation_identifier": "Analysis", "consumer": "group_form_scale",
                "substitute_kind": "MassPatch", "analysis_role": "analysis_geometry_substitute",
                "overlap_policy": OVERLAP_POLICY}
    for name, value in required.items():
        if qualification.get(name) != value:
            return f"Analysis substitute requires {name}={value}"
    if member_id is not None and qualification["original_member_id"] != member_id:
        return "Analysis substitute original_member_id differs from the original member"
    if qualification["substitute_object_id"] == qualification["original_member_id"]:
        return "Analysis substitute must have a separate source object identity"
    if qualification.get("coordinate_space") != "world" or qualification.get("transform_applied") is not True:
        return "Analysis substitute must already be transformed into the common world frame"
    if frame is not None and qualification["frame"] != frame:
        return "Analysis substitute frame differs from the query frame"
    if type(qualification.get("complete")) is not bool:
        return "Analysis substitute completeness must be explicit"
    if not isinstance(qualification.get("geometry_error"), Mapping) or not qualification["geometry_error"]:
        return "Analysis substitute geometry error must be recorded, including explicit unknown"
    refs = qualification.get("source_refs")
    if not isinstance(refs, (tuple, list)) or not refs or any(not isinstance(ref, str) or not ref for ref in refs):
        return "Analysis substitute source references are missing"
    geometry_refs = qualification.get("geometry_refs")
    representation_refs = qualification.get("representation_refs")
    if (not isinstance(geometry_refs, (tuple, list)) or not geometry_refs
            or any(not isinstance(ref, str) or not ref for ref in geometry_refs)
            or len(set(geometry_refs)) != len(geometry_refs)
            or set(geometry_refs) != {mesh.id for mesh in meshes}):
        return "selected Analysis geometry references do not match actual meshes"
    if (not isinstance(representation_refs, (tuple, list))
            or any(not isinstance(ref, str) or not ref for ref in representation_refs)
            or any(not mesh.source_representation_id for mesh in meshes)
            or set(representation_refs) != {mesh.source_representation_id for mesh in meshes}):
        return "selected Analysis representation references do not match actual meshes"
    return None


def _form_scale_scene_inputs_intrinsic(scene, *, geometry_qualification):
    """Accept explicit preflight inputs or the historical separate substitute.

    Source IFC units and object transforms remain audit facts. Neutral substitute
    vertices already carry applied placement and analysis units. Overlap/internal
    source faces are retained by the declared surface measure; this handoff neither
    builds a Boolean union nor substitutes another representation when Analysis is
    absent. Original group/member/type identities remain the analysis endpoints.
    """
    if not isinstance(scene, NeutralSceneV2):
        raise TypeError("scene must be a NeutralSceneV2")
    if not isinstance(geometry_qualification, Mapping):
        raise TypeError("geometry_qualification must be an explicit per-member mapping")
    groups = tuple(sorted((item for item in scene.authored_groups
                           if item.group_role in {"furniture", "furniture_group"}), key=lambda item: item.id))
    objects = {item.id: item for item in scene.source_objects}
    geometries = {item.id: item for item in scene.geometries}
    if len(objects) != len(scene.source_objects) or len(geometries) != len(scene.geometries):
        raise ValueError("scene object and geometry identities must be unique")
    members = {}
    for member_id in sorted({ref for group in groups for ref in group.member_refs}):
        source = objects.get(member_id)
        qualification = geometry_qualification.get(member_id)
        if isinstance(qualification, Mapping) and qualification.get("version") == FORM_SELECTION:
            members[member_id] = selected_form_member(source, qualification)
            continue
        substitute_id = qualification.get("substitute_object_id") if isinstance(qualification, Mapping) else None
        substitute = objects.get(substitute_id) if isinstance(substitute_id, str) else None
        requested = qualification.get("geometry_refs", ()) if isinstance(qualification, Mapping) else ()
        selected = tuple(geometries[ref] for ref in requested if isinstance(ref, str) and ref in geometries) if isinstance(requested, (list, tuple)) else ()
        reason = _qualification_reason(qualification, selected, member_id=member_id)
        if source is None:
            reason = "original member source object is missing"
        elif substitute is None:
            reason = "separate Analysis substitute source object is missing"
        elif substitute.source_role != "analysis_substitute" or substitute.id == member_id:
            reason = "selected source object is not a separate analysis_substitute"
        elif set(substitute.geometry_refs) != {mesh.id for mesh in selected}:
            reason = "selected Analysis meshes do not exactly match the substitute owner's geometry"
        else:
            facts = substitute.factual_properties.get("OM_AnalysisRepresentation")
            if (not isinstance(facts, Mapping) or not source.source_id
                    or facts.get("OM_SourceGlobalId") != source.source_id
                    or facts.get("OM_SubstituteKind") != "MassPatch"
                    or facts.get("OM_AnalysisRole") != "analysis_geometry_substitute"):
                reason = "Analysis substitute source identity, kind or role does not bind the original member"
        provenance = {
            "geometry_qualification": _json_value(qualification), "qualification_reason": reason,
            "scene_context": scene.context.to_dict(), "source_object": source.to_dict() if source else None,
            "substitute_object": substitute.to_dict() if substitute else None,
            "source_identity_refs": [ref for ref in (member_id, source.source_id if source else None,
                                                     substitute_id, substitute.source_id if substitute else None)
                                     if isinstance(ref, str) and ref],
            "source_measure": {"representation_identifier": "Analysis", "substitute_kind": "MassPatch",
                               "overlap_policy": OVERLAP_POLICY,
                               "meaning": "retained source surfaces include overlapping/internal faces; not a union exterior"},
            "transform_policy": "neutral substitute meshes already transformed; no placement or source-unit replay",
        }
        if source is not None:
            parts = (substitute.provenance.get("analysis_parts") or ()) if substitute is not None else ()
            failed_part = next((part["reason"] for part in parts if isinstance(part, Mapping)
                                and part.get("status") != "extracted" and isinstance(part.get("reason"), str)), None)
            attempted = bool(requested) or (isinstance(qualification, Mapping)
                                           and qualification.get("transform_applied") is False)
            # Preserve a rejected claim or source part separately from absent Analysis evidence.
            if reason and attempted:
                provenance[GEOMETRY_FAILURE] = reason
            elif failed_part:
                provenance[GEOMETRY_FAILURE] = failed_part
        if source is not None:
            # Semantic evidence belongs to the original member, independent of the substitute.
            for key in ("form_scale_family", "form_scale_category"):
                if key in source.factual_properties:
                    provenance[key] = _json_value(source.factual_properties[key])
        refs = tuple(qualification["source_refs"]) if reason is None else tuple(
            ref for ref in ((source.source_id if source else None), member_id,
                            substitute_id, substitute.source_id if substitute else None) if isinstance(ref, str) and ref)
        # A missing substitute remains an original member, preserving complete-group mass.
        variant = (qualification.get("variant_ref") if isinstance(qualification, Mapping)
                   and qualification.get("variant_qualified") is True
                   and qualification.get("variant_evidence") else None)
        members[member_id] = MemberGeometry(
            member_id, selected if reason is None else (), source.type_ref if source else None,
            variant, refs, bool(reason is None and qualification["complete"]), provenance)
    return groups, members


def form_scale_scene_inputs_from_retained_facts(scene, *, geometry_qualification):
    """Prepare explicit historical Analysis facts without current-consent claims."""
    return _form_scale_scene_inputs_intrinsic(scene, geometry_qualification=geometry_qualification)


def form_scale_scene_inputs(scene=None, *, current_owner, geometry_qualification=None):
    """Admit on original Body before requesting owned Analysis qualification."""
    from .current_scope_entry import scope_metric_scene, require_same_facts
    scope, scene = scope_metric_scene(current_owner, scene)
    prepare = getattr(current_owner, "prepare_form_scale_qualification", None)
    if not callable(prepare):
        raise ValueError("current Form + Scale requires source-owned Analysis qualification")
    expected = prepare(scope)
    if geometry_qualification is not None:
        require_same_facts(geometry_qualification, expected, "Analysis qualification differs from current owner")
    return _form_scale_scene_inputs_intrinsic(scene, geometry_qualification=expected)


__all__ = ["form_scale_scene_inputs", "form_scale_scene_inputs_from_retained_facts"]
