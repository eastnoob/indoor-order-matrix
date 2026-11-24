"""Qualify original furniture members for complete-Body form/scale analysis."""

from collections.abc import Mapping

from .field_core import _json_value
from .group_form_scale import MemberBody
from .scene_contract import NeutralSceneV2


def _qualification_reason(qualification, meshes, *, frame=None):
    """Explain a failed explicit Body handoff without inventing representation facts."""
    if not isinstance(qualification, Mapping):
        return "explicit Body qualification is missing"
    for name in ("method", "version", "frame"):
        if not isinstance(qualification.get(name), str) or not qualification[name].strip():
            return f"Body qualification requires {name}"
    if qualification.get("representation_identifier") != "Body":
        return "selected representation is not explicitly Body"
    if qualification.get("coordinate_space") != "world" or qualification.get("transform_applied") is not True:
        return "Body must already be transformed into the common world frame"
    if frame is not None and qualification["frame"] != frame:
        return "Body frame differs from the query frame"
    if type(qualification.get("complete")) is not bool:
        return "Body completeness must be explicit"
    if not isinstance(qualification.get("geometry_error"), Mapping) or not qualification["geometry_error"]:
        return "Body geometry error must be recorded, including explicit unknown"
    refs = qualification.get("source_refs")
    if not isinstance(refs, (tuple, list)) or not refs or any(not isinstance(ref, str) or not ref for ref in refs):
        return "Body source references are missing"
    geometry_refs = qualification.get("geometry_refs")
    representation_refs = qualification.get("representation_refs")
    if (not isinstance(geometry_refs, (tuple, list)) or not geometry_refs
            or len(set(geometry_refs)) != len(geometry_refs)
            or set(geometry_refs) != {mesh.id for mesh in meshes}):
        return "selected Body geometry references do not match actual meshes"
    if (not isinstance(representation_refs, (tuple, list))
            or any(not mesh.source_representation_id for mesh in meshes)
            or set(representation_refs) != {mesh.source_representation_id for mesh in meshes}):
        return "selected Body representation references do not match actual meshes"
    return None


def form_scale_scene_inputs(scene, *, body_qualification):
    """Return original groups and explicit Body facts, keeping missing member slots.

    Neutral-scene geometry already carries its analysis units and applied placement.
    Source IFC units and object transforms are audit facts here, never instructions
    to transform those mesh vertices again. Analysis proxies need new qualification
    before they could serve this producer and are not an automatic fallback.
    """
    if not isinstance(scene, NeutralSceneV2):
        raise TypeError("scene must be a NeutralSceneV2")
    if not isinstance(body_qualification, Mapping):
        raise TypeError("body_qualification must be an explicit per-member mapping")
    groups = tuple(sorted((item for item in scene.authored_groups
                           if item.group_role in {"furniture", "furniture_group"}), key=lambda item: item.id))
    objects = {item.id: item for item in scene.source_objects}
    geometries = {item.id: item for item in scene.geometries}
    if len(objects) != len(scene.source_objects) or len(geometries) != len(scene.geometries):
        raise ValueError("scene object and geometry identities must be unique")
    members = {}
    for member_id in sorted({ref for group in groups for ref in group.member_refs}):
        source = objects.get(member_id)
        qualification = body_qualification.get(member_id)
        requested = qualification.get("geometry_refs", ()) if isinstance(qualification, Mapping) else ()
        selected = tuple(geometries[ref] for ref in requested if ref in geometries) if isinstance(requested, (list, tuple)) else ()
        reason = _qualification_reason(qualification, selected)
        if source is None:
            reason = "original member source object is missing"
        elif any(mesh.id not in source.geometry_refs for mesh in selected):
            reason = "selected Body mesh is not owned by the original member"
        provenance = {
            "body_qualification": _json_value(qualification),
            "qualification_reason": reason,
            "scene_context": scene.context.to_dict(),
            "source_object": source.to_dict() if source else None,
            "transform_policy": "neutral meshes already transformed; no placement or source-unit replay",
        }
        refs = tuple(qualification["source_refs"]) if reason is None else tuple(
            ref for ref in ((source.source_id if source else None), member_id) if ref)
        # A missing Body remains a member, so complete-group mass cannot silently shrink.
        variant = (qualification.get("variant_ref") if isinstance(qualification, Mapping)
                   and qualification.get("variant_qualified") is True
                   and qualification.get("variant_evidence") else None)
        members[member_id] = MemberBody(
            member_id, selected if reason is None else (), source.type_ref if source else None,
            variant, refs, bool(reason is None and qualification["complete"]), provenance)
    return groups, members


__all__ = ["form_scale_scene_inputs"]
