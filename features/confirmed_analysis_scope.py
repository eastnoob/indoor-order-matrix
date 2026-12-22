"""Current-consent gate and complete-original-group admission, before metrics.

This module does not create consent or restore it from a saved active flag.
Callers must supply freshly captured source/frame facts and the latest live
reducer state independently of ``domain_session``. Persist ``session_state``
from both a successful scope and a ``ConfirmedScopeError`` so observed input
invalidation cannot be undone by an A -> B -> A restoration.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from functools import cached_property
from math import isfinite

from shapely.errors import GEOSException
from shapely.geometry import mapping
from shapely.ops import unary_union

from ._analysis_domain_handoff import _polygon, _session, domain_handoff
from ._authored_group_inventory import _build_authored_group_inventory
from .field_core import _freeze, _json_value, fingerprint_evidence_dependency
from .geometry_substitutes import mass_patch_from_mesh
from .geometry_views import component_shape, plan_projection
from .neutral_scene_views import furniture_analysis_participation
from .scene_contract import AnalysisDomain, MeshGeometry3D, NeutralSceneV2


class ConfirmedScopeError(ValueError):
    """Refuse model-level work while exposing any observed reducer invalidation."""

    def __init__(self, reason: str, session_state: Mapping | None = None):
        """Preserve detached failure evidence for the live session owner."""
        super().__init__(reason)
        self.reason = reason
        self.session_state = _freeze(session_state) if session_state is not None else None


@dataclass(frozen=True)
class GroupScopeAdmission:
    """One original authored group's complete-footprint admission audit."""

    group_id: str
    member_ids: tuple[str, ...]
    status: str
    reason: str | None
    unresolved_member_ids: tuple[str, ...] = ()
    footprint: Mapping | None = None
    footprint_area_m2: float | None = None
    intersection_area_m2: float | None = None
    member_evidence: tuple = ()

    def __post_init__(self):
        """Detach nested geometry and member diagnostics from mutable containers."""
        for name in ("member_ids", "unresolved_member_ids", "footprint", "member_evidence"):
            object.__setattr__(self, name, _freeze(getattr(self, name)))


@dataclass(frozen=True)
class ConfirmedAnalysisScope:
    """A current domain, complete original groups and a prefiltered metric scene.

    ``original_scene`` is audit authority. Only ``metric_scene`` is intended
    for group source/envelope construction. It preserves complete admitted
    originals, their declared substitutes and structural/domain context; it
    does not retain the geometry of excluded furniture for later filtering.
    ``complete`` concerns admission coverage, never axis/height availability.
    """

    original_scene: NeutralSceneV2
    metric_scene: NeutralSceneV2
    analysis_domain: AnalysisDomain
    domain_geometries: tuple[MeshGeometry3D, ...]
    scope_polygon: Mapping
    admitted_group_ids: tuple[str, ...]
    group_admissions: tuple[GroupScopeAdmission, ...]
    binding: Mapping
    session_state: Mapping
    content_fingerprint: str
    complete: bool
    status: str

    def __post_init__(self):
        """Keep publication context immutable independently of the caller's session."""
        for name in ("scope_polygon", "binding", "session_state", "admitted_group_ids",
                     "group_admissions", "domain_geometries"):
            object.__setattr__(self, name, _freeze(getattr(self, name)))

    @cached_property
    def original_scene_fingerprint(self):
        """Keep the established order-sensitive model identity for this immutable snapshot."""
        return fingerprint_evidence_dependency(self.original_scene.to_dict())

    @cached_property
    def metric_scene_fingerprint(self):
        """Bind the complete canonical admitted geometry, including installed substitutes."""
        # Derived values are not dataclass fields: serialization never trusts a
        # supplied digest and replace() starts fresh even when the label is reused.
        return fingerprint_evidence_dependency(_scene_content(self.metric_scene))

    @cached_property
    def publication_reference(self):
        """Address complete owner evidence without carrying mesh or footprint arrays per row."""
        return _freeze({
            "schema": "current-complete-original-scope/3",
            # Owner labels need not be hashes. Keep all five addresses fixed-size.
            "fingerprint": fingerprint_evidence_dependency(self.content_fingerprint),
            "original_scene_fingerprint": self.original_scene_fingerprint,
            "metric_scene_fingerprint": self.metric_scene_fingerprint,
            # Bind the effective roster and domain as consumed, not just the owner's
            # declaration: the two can diverge even when a label is unchanged.
            "binding_fingerprint": fingerprint_evidence_dependency({
                "binding": self.binding,
                # The owner replays the event log before publication. Its action
                # IDs and timestamps can change without changing the decision.
                "session_state": {key: value for key, value in self.session_state.items() if key != "events"},
                "domain": self.analysis_domain.to_dict(), "domain_geometries": self.domain_geometries,
                "polygon": self.scope_polygon, "admitted_group_ids": sorted(self.admitted_group_ids),
                "complete": self.complete, "status": self.status,
            }),
            "admissions_fingerprint": fingerprint_evidence_dependency(
                sorted(self.group_admissions, key=lambda item: item.group_id)),
        })


def _scene_content(scene: NeutralSceneV2) -> dict:
    """Canonicalize top-level rosters without changing mesh connectivity."""
    content = scene.to_dict()
    for name, records in content.items():
        if isinstance(records, list) and all(isinstance(record, dict) and "id" in record for record in records):
            content[name] = sorted(records, key=lambda record: record["id"])
    for group in content["authored_groups"]:
        group["member_refs"] = sorted(group["member_refs"])
    return content


def _structural_scene(scene: NeutralSceneV2, candidates=()) -> NeutralSceneV2:
    """Restrict reducer previews to domain/structural facts before group admission."""
    member_ids = {ref for group in scene.authored_groups if group.group_role == "furniture_group"
                  for ref in group.member_refs}
    sources = tuple(source for source in scene.source_objects
                    if source.id not in member_ids and source.source_role not in {"furniture", "analysis_substitute"})
    geometry_ids = {ref for source in sources for ref in source.geometry_refs}
    geometry_ids.update(scene.analysis_domain.geometry_refs if scene.analysis_domain else ())
    geometry_ids.update(ref for candidate in candidates
                        if isinstance(candidate.get("analysis_domain"), AnalysisDomain)
                        for ref in candidate["analysis_domain"].geometry_refs)
    geometry_ids.update(ref for opening in scene.openings for ref in opening.geometry_refs)
    # The reducer's preview uses ordinary neutral views. Strip furniture geometry
    # here so requalification cannot accidentally construct whole-scene metrics.
    return replace(scene, source_objects=sources, geometries=tuple(mesh for mesh in scene.geometries if mesh.id in geometry_ids),
                   authored_groups=(), surfaces=(), authored_affordances=())


def _revalidate_domain(scene, *, domain_session, current_session_state, current_source_revision,
                       current_frame_id, frame_request, candidates, b2, b2_request, domain_scene):
    """Replay existing consent against independently supplied current reducer inputs."""
    if not isinstance(domain_session, Mapping) or not isinstance(current_session_state, Mapping):
        raise ConfirmedScopeError("current_confirmation_required", current_session_state)
    if any(not isinstance(value, str) or not value.strip() for value in (current_source_revision, current_frame_id)):
        raise ConfirmedScopeError("independent_current_identities_required", current_session_state)
    domain_scene = scene if domain_scene is None else domain_scene
    if not isinstance(domain_scene, NeutralSceneV2):
        raise ConfirmedScopeError("current_domain_scene_required", current_session_state)
    if (domain_scene.context.analysis_plane != scene.context.analysis_plane
            or domain_scene.context.world_coordinate_system != scene.context.world_coordinate_system):
        raise ConfirmedScopeError("current_domain_scene_context_mismatch", current_session_state)
    try:
        current = domain_handoff(_structural_scene(domain_scene, candidates), candidates=candidates,
            session_state=_json_value(current_session_state), action=None,
            expected_session_revision=None, expected_source_revision=None,
            source_revision=current_source_revision, frame_id=current_frame_id,
            frame_request=frame_request, b2=b2, b2_request=b2_request)
    except (TypeError, ValueError, GEOSException) as error:
        raise ConfirmedScopeError("current_domain_revalidation_failed: " + str(error), current_session_state) from error
    state = current["session_state"]
    if current["current"]["status"] != "active":
        raise ConfirmedScopeError(str(current["current"]["reason"]), state)
    # Saved flags do not participate in authorization. These comparisons only
    # reject a stale or tampered transport after the independent replay succeeds.
    try:
        saved_domain = domain_session.get("analysis_domain")
        if isinstance(saved_domain, Mapping):
            saved_domain = AnalysisDomain.from_dict(_json_value(saved_domain))
        saved_meshes = tuple(mesh.to_dict() if isinstance(mesh, MeshGeometry3D) else _json_value(mesh)
                             for mesh in domain_session.get("domain_geometries", ()))
        same_payload = (saved_domain == current["analysis_domain"]
                        and _polygon(domain_session.get("scope_polygon")).equals(_polygon(current["scope_polygon"]))
                        and fingerprint_evidence_dependency(saved_meshes)
                        == fingerprint_evidence_dependency(tuple(mesh.to_dict() for mesh in current["domain_geometries"]))
                        and domain_session.get("session_revision") == current["session_revision"]
                        and _json_value(domain_session.get("provenance")) == _json_value(current["provenance"]))
    except (TypeError, ValueError, GEOSException):
        same_payload = False
    if not same_payload:
        # Replay the reducer's existing monotone event, rather than changing
        # only the projection flag. Persisted rejection must survive A-B-A,
        # including detected payload drift under incorrectly reused caller IDs.
        state = _session({"events": [*_json_value(state["events"]), {
            "action": {"kind": "input_invalidated", "candidate_version_id": state["current_version_id"]},
            "status": "observed", "reason": "current_input_changed"}]})
        raise ConfirmedScopeError("domain_session_payload_not_current", state)
    return current


def _member_footprint(scene, source, meshes):
    """Require all complete original Body refs, never a known partial union."""
    if furniture_analysis_participation(source) in {"excluded", "unknown"}:
        raise ValueError("original_member_participation_unavailable")
    if not source.geometry_refs or len(source.geometry_refs) != len(set(source.geometry_refs)):
        raise ValueError("missing_or_duplicate_original_geometry_refs")
    parts = []
    for ref in source.geometry_refs:
        matches = meshes.get(ref, ())
        if len(matches) != 1:
            raise ValueError("missing_or_ambiguous_original_geometry")
        mesh = matches[0]
        if (mesh.units != "m" or not mesh.local_to_world_provenance
                or mesh.local_to_world_provenance.get("world_transform_applied") is False):
            raise ValueError("unqualified_original_geometry_frame_or_units")
        components = plan_projection(mass_patch_from_mesh(mesh), scene.context.analysis_plane).components
        part = component_shape(components)
        if part is None or part.is_empty or not part.is_valid or part.area <= 0:
            raise ValueError("complete_original_footprint_unavailable")
        parts.append(part)
    return unary_union(parts)


def _admit_groups(scene, polygon):
    """Audit every original group using positive-area intersection, with no clipping."""
    inventory = _build_authored_group_inventory(replace(
        scene, authored_groups=tuple(replace(group, member_refs=tuple(sorted(group.member_refs)))
                                     for group in sorted(scene.authored_groups, key=lambda group: group.id))))
    sources, meshes = {}, {}
    for source in scene.source_objects:
        sources.setdefault(source.id, []).append(source)
    for mesh in scene.geometries:
        meshes.setdefault(mesh.id, []).append(mesh)
    if len({group.id for group in scene.authored_groups}) != len(scene.authored_groups):
        raise ConfirmedScopeError("ambiguous_original_group_identity")
    audit = []
    for group in sorted(scene.authored_groups, key=lambda item: item.id):
        members = tuple(sorted(set(group.member_refs)))
        if group.group_role != "furniture_group" or not members:
            audit.append(GroupScopeAdmission(group.id, members, "excluded",
                         "non_furniture_group_role" if members else "empty_group"))
            continue
        parts, evidence, unresolved = [], [], []
        for member_id in members:
            try:
                matches = sources.get(member_id, ())
                if len(matches) != 1:
                    raise ValueError("missing_or_ambiguous_original_member")
                source = matches[0]
                part = _member_footprint(scene, source, meshes)
                if not isfinite(part.area):
                    raise ValueError("nonfinite_original_footprint")
                parts.append(part)
                evidence.append({"member_id": member_id, "status": "computed", "geometry_refs": source.geometry_refs,
                                 "footprint": mapping(part)})
            except (ValueError, TypeError, GEOSException) as error:
                unresolved.append(member_id)
                evidence.append({"member_id": member_id, "status": "unresolved", "reason": str(error)})
        if unresolved:
            audit.append(GroupScopeAdmission(group.id, members, "unresolved", "incomplete_original_footprint",
                                            tuple(unresolved), member_evidence=tuple(evidence)))
            continue
        footprint = unary_union(parts)
        intersection = footprint.intersection(polygon)
        area = float(intersection.area)
        status = "admitted" if area > 0 else "boundary_only" if footprint.intersects(polygon) else "outside"
        audit.append(GroupScopeAdmission(group.id, members, status, None, footprint=mapping(footprint),
                                        footprint_area_m2=float(footprint.area), intersection_area_m2=area,
                                        member_evidence=tuple(evidence)))
    return tuple(audit), inventory


def _metric_scene(scene, admitted_ids, current):
    """Preserve admitted originals and substitute closure before source construction."""
    groups = tuple(group for group in scene.authored_groups if group.id in admitted_ids)
    member_ids = {ref for group in groups for ref in group.member_refs}
    original_group_members = {ref for group in scene.authored_groups if group.group_role == "furniture_group"
                              for ref in group.member_refs}
    source_ids = member_ids | {source.id for source in scene.source_objects
        if source.id not in original_group_members and source.source_role not in {"furniture", "analysis_substitute"}}
    # Retain even currently unusable declared replacements: the downstream
    # resolver must see their real failure evidence, never fall back to Body.
    while True:
        previous = set(source_ids)
        for source in scene.source_objects:
            if source.id not in source_ids:
                continue
            bindings = source.factual_properties.get("OM_FunctionSubstitutes", ())
            if isinstance(bindings, (tuple, list)):
                source_ids.update(binding["substitute_id"] for binding in bindings
                                  if isinstance(binding, Mapping) and isinstance(binding.get("substitute_id"), str))
        if source_ids == previous:
            break
    sources = tuple(source for source in scene.source_objects if source.id in source_ids)
    surface_ids = {ref for source in sources for ref in source.surface_refs}
    surfaces = tuple(surface for surface in scene.surfaces if surface.id in surface_ids)
    openings = tuple(opening for opening in scene.openings if any(ref in source_ids for ref in opening.host_refs))
    affordances = tuple(zone for zone in scene.authored_affordances
                        if zone.source_furniture_refs and set(zone.source_furniture_refs) <= member_ids)
    domain = current["analysis_domain"]
    geometry_ids = {ref for owner in (*sources, *surfaces, *openings, *affordances, domain) for ref in owner.geometry_refs}
    geometry_map = {mesh.id: mesh for mesh in scene.geometries if mesh.id in geometry_ids}
    geometry_map.update({mesh.id: mesh for mesh in current["domain_geometries"]})
    return replace(scene, analysis_domain=domain, source_objects=sources, authored_groups=groups,
                   geometries=tuple(geometry_map[key] for key in sorted(geometry_map)), surfaces=surfaces,
                   openings=openings, authored_affordances=affordances)


def prepare_confirmed_analysis_scope(scene: NeutralSceneV2, *, domain_session: Mapping | None,
    current_session_state: Mapping | None, current_source_revision: str, current_frame_id: str,
    frame_request: Mapping, candidates: Sequence[Mapping] = (), b2: Mapping | None = None,
    b2_request: Mapping | None = None, domain_scene: NeutralSceneV2 | None = None) -> ConfirmedAnalysisScope:
    """Revalidate current consent, then admit complete original groups before metrics.

    ``domain_scene`` is the current reducer's source view (for example its B4
    structural view), if distinct from the full member scene. ``candidates``,
    ``b2`` and ``b2_request`` must likewise be independently current reducer
    inputs, never copied from a saved result to infer freshness. Source/frame
    revisions must be recomputed from current facts by the source owner because
    native Space and B4 use different existing source identity recipes. Actual
    request/context payloads also bind the content fingerprint; this does not
    authenticate a caller's arbitrarily reused identity strings. No automatic confirmation
    or whole-scene fallback is performed. Admission uses complete original
    Body projections; trend Analysis substitutes are preserved, not measured
    or substituted into that separate physical scope test.
    """
    if not isinstance(scene, NeutralSceneV2):
        raise TypeError("scene must be NeutralSceneV2")
    current = _revalidate_domain(scene, domain_session=domain_session,
        current_session_state=current_session_state, current_source_revision=current_source_revision,
        current_frame_id=current_frame_id, frame_request=frame_request, candidates=candidates,
        b2=b2, b2_request=b2_request, domain_scene=domain_scene)
    polygon = _polygon(current["scope_polygon"])
    admissions, inventory = _admit_groups(scene, polygon)
    admitted = tuple(item.group_id for item in admissions if item.status == "admitted")
    complete = not any(item.status == "unresolved" for item in admissions)
    prepared = _metric_scene(scene, admitted, current)
    binding = {"confirmation": current["session_state"]["current_binding"],
               "session_revision": current["session_revision"],
               "candidate_version_id": current["current"]["candidate_version_id"],
               "domain": current["analysis_domain"].to_dict(), "scope_polygon": mapping(polygon),
               "admitted_group_ids": admitted, "input_inventory": inventory,
               # Bind actual current payloads independently of opaque owner IDs.
               "current_inputs": {"frame_request": _json_value(frame_request),
                                  "b2_request": _json_value(b2_request),
                                  "domain_context": (scene if domain_scene is None else domain_scene).context.to_dict()},
               "recipe": "confirmed-complete-original-body-positive-area/1"}
    content = {"binding": binding, "scene": _scene_content(scene),
               "admissions": admissions, "domain_geometries": current["domain_geometries"]}
    return ConfirmedAnalysisScope(scene, prepared, current["analysis_domain"], tuple(current["domain_geometries"]),
        mapping(polygon), admitted, admissions, binding, current["session_state"],
        fingerprint_evidence_dependency(content), complete,
        "partial" if not complete else "computed" if admitted else "not_available")
