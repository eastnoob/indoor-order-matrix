"""In-process current capture/reducer owner for confirmed group publications.

The application supplies its capture operation and session object.  Receipts,
exported Regions and caller-supplied identity strings never substitute for the
current observation.  This module owns source/frame/request derivation.
"""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import re
from threading import RLock
from collections.abc import Mapping
from typing import TYPE_CHECKING

from .blender_analysis_capture import CanonicalCaptureInput, digest, freeze, plain
from .bonsai_live import StructuralContext, SupportBinding, load_bonsai_capture
from .blender_analysis_session import prepare_domain_revalidation_inputs

if TYPE_CHECKING:
    from ..features.analysis_requests import GridSampling
    from ..features.isovist_scene import SceneCoverageDeclaration

if "." in (__package__ or ""):
    from ..features.confirmed_analysis_scope import ConfirmedScopeError, prepare_confirmed_analysis_scope
    from ..features.field_core import FieldQuery, fingerprint_evidence_dependency
    from ..features._analysis_domain_handoff import _session
else:
    from features.confirmed_analysis_scope import ConfirmedScopeError, prepare_confirmed_analysis_scope
    from features.field_core import FieldQuery, fingerprint_evidence_dependency
    from features._analysis_domain_handoff import _session


class BonsaiScopeSession:
    """Authoritative latest event state with compare-and-store race protection."""

    def __init__(self, domain_session=None):
        """Retain active transport separately from monotonically observed events."""
        self._lock = RLock()
        self._epoch = 0
        self.domain_session = freeze(domain_session) if domain_session is not None else None
        self.session_state = freeze(domain_session.get("session_state")) if domain_session is not None else None
        self.confirmation_binding = freeze(domain_session.get("confirmation_binding")) if domain_session else None
        self.active = bool(domain_session and domain_session.get("current", {}).get("status") == "active")

    def _token(self):
        """Bind event content as well as epoch; invalidation need not change revision."""
        return self._epoch, fingerprint_evidence_dependency({"state": self.session_state,
                                                             "transport": self.domain_session})

    def snapshot(self):
        """Read one detached prior before an independently observed capture."""
        with self._lock:
            return self._token(), self.domain_session, self.session_state

    def install_domain_session(self, domain_session):
        """Install a newer UI/headless reducer result and supersede in-flight work."""
        with self._lock:
            self.domain_session = freeze(domain_session)
            self.session_state = freeze(domain_session["session_state"])
            self.confirmation_binding = freeze(domain_session.get("confirmation_binding"))
            self.active = domain_session.get("current", {}).get("status") == "active"
            self._epoch += 1

    def commit(self, token, state, *, accepted):
        """Commit an observation against the exact prior and return its fence."""
        with self._lock:
            if self._token() != token:
                raise ConfirmedScopeError("current_scope_session_changed_during_observation")
            if state is not None:
                self.session_state = freeze(state)
                self.active = bool(accepted)
                if not accepted:
                    self.confirmation_binding = None
            # An admission-only refusal still supersedes older captures, even
            # though it supplies no reducer state and leaves domain consent valid.
            self._epoch += 1
            return self._token()


def ifc_model_digest(model):
    """Pin the open IFC state, including unsaved geometry and optical assignments."""
    return sha256(model.to_string().encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class IFCIsovistSource:
    """Current native model and owner evidence observed alongside the Body capture.

    The live provider records ``ifc_model_digest(model)`` as ``isovist_model_sha256``
    in the capture identity. Coverage, support and a floor datum each require
    separate evidence. Origin or product extents never imply these facts.
    """

    model: object
    sampling: GridSampling
    floor_offset_m: float | None = None
    eye_height_m: float = 1.5
    coverage: SceneCoverageDeclaration | None = None
    wall_external: Mapping[str, bool] | None = None
    support_binding: SupportBinding | None = None

    def __post_init__(self):
        """Detach boundary decisions from mutable application state."""
        if self.wall_external is not None:
            object.__setattr__(self, "wall_external", freeze(self.wall_external))
        if self.support_binding is not None and not isinstance(self.support_binding, SupportBinding):
            raise TypeError("isovist support requires a current SupportBinding")


@dataclass(frozen=True)
class BonsaiScopeObservation:
    """One coherent application capture and structural selection/configuration."""

    capture: CanonicalCaptureInput
    context: StructuralContext
    domain_source_id: str | None = None
    storey_ref: str | None = None
    space_binding: Mapping | None = None
    expected_capture_digest: str | None = None
    isovist: IFCIsovistSource | None = None


class BonsaiConfirmedScopeOwner:
    """Derive actual current scope from capture, context and authoritative session.

    ``capture_current`` is the application-owned live observation operation.
    ``analysis_source`` optionally owns exact per-admitted-member Analysis reads;
    its results are installed before the independently replayed final scope is
    returned.  A missing source stays unavailable, never borrows Body geometry.
    """

    def __init__(self, *, capture_current, session, analysis_source=None, distance_source=None):
        """Bind real observation/state owners without accepting prepared scope authority."""
        if not callable(capture_current) or not isinstance(session, BonsaiScopeSession):
            raise TypeError("current capture operation and BonsaiScopeSession are required")
        self.capture_current = capture_current
        self.session = session
        self.analysis_source = analysis_source
        self.distance_source = distance_source
        self._scope = None
        self._scope_token = None
        self._selections = ()
        self._prepared = None
        self._observation = None
        self._grid_publications = {}
        self._form_scale_inputs = None

    def revalidate_current_scope(self):
        """Capture, derive, replay and persist before any metric/cache transaction."""
        token, transport, latest = self.session.snapshot()
        observation = self.capture_current()
        if not isinstance(observation, BonsaiScopeObservation):
            raise TypeError("live capture must return BonsaiScopeObservation")
        if not isinstance(observation.capture, CanonicalCaptureInput) or not observation.capture.capture_complete:
            raise ValueError("complete canonical live capture is required")
        if not isinstance(observation.context, StructuralContext):
            raise TypeError("actual StructuralContext is required")
        if (observation.expected_capture_digest is not None
                and digest(observation.capture.to_dict()) != observation.expected_capture_digest):
            raise ValueError("current capture digest differs from the observed capture")
        # Body and reducer preparation use the exact same selected plane. No
        # retained normal translation or camera UUID is treated as registration.
        live = load_bonsai_capture(observation.capture, plane=observation.context.analysis_plane)
        try:
            prepared = prepare_domain_revalidation_inputs(live.scene, context=observation.context,
                domain_source_id=observation.domain_source_id, storey_ref=observation.storey_ref,
                space_binding=observation.space_binding)
        except ValueError as error:
            # A loaded complete observation can prove the selected input vanished
            # before reducer preparation succeeds. Persist that event with the
            # same full-prior CAS; incomplete captures above remain unobserved.
            state = latest
            if latest is not None and latest.get("current_version_id") is not None and not latest["invalidated"]:
                state = _session({"events": [*plain(latest["events"]), {
                    "action": {"kind": "input_invalidated", "candidate_version_id": latest["current_version_id"]},
                    "status": "observed", "reason": "current_input_changed"}]})
            self._commit_snapshot(token, state)
            raise ConfirmedScopeError(str(error), state) from error
        scene = prepared["full_scene"]
        arguments = dict(domain_session=transport, current_session_state=latest,
            current_source_revision=prepared["source_revision"], current_frame_id=prepared["frame_id"],
            frame_request=prepared["frame"], candidates=(), b2=prepared["b2"],
            b2_request=prepared["request"] if prepared["b2"] is not None else None,
            domain_scene=prepared["scene"])
        try:
            scope = prepare_confirmed_analysis_scope(scene, **arguments)
            selections = ()
            if self.analysis_source is not None:
                selections = tuple(self.analysis_source.read_current_member_analysis(scope))
                final = install_current_member_analysis(scope, selections)
                # Replay independently from current capture/reducer inputs and
                # reinstall the exact source selection before exposing the final
                # snapshot. Preparation cannot extend consent later.
                checked = install_current_member_analysis(prepare_confirmed_analysis_scope(scene, **arguments), selections)
                if fingerprint_evidence_dependency(final) != fingerprint_evidence_dependency(checked):
                    raise ValueError("final exact Analysis scope differs from independently replayed scope")
                scope = checked
        except ConfirmedScopeError as error:
            self._commit_snapshot(token, error.session_state)
            raise
        self._commit_snapshot(token, scope.session_state, scope=scope, selections=selections,
                              prepared=prepared, observation=observation)
        return scope

    def _commit_snapshot(self, token, state, *, scope=None, selections=(), prepared=None, observation=None):
        """Fence owner facts and persist only actual reducer transitions."""
        # Share the reducer lock so another thread cannot install a newer prior
        # between CAS and publication. The returned fence also detects a newer
        # reentrant operation completed inside a session commit integration hook.
        with self.session._lock:
            committed = self.session.commit(token, state, accepted=scope is not None)
            if self.session._token() != committed:
                raise ConfirmedScopeError("current_scope_session_changed_during_observation")
            self._scope, self._scope_token = scope, committed if scope is not None else None
            self._selections, self._prepared, self._observation = selections, prepared, observation
            self._form_scale_inputs = None

    def _require_snapshot(self, scope):
        """Read coherent preparation only while the exact scope still owns the session."""
        with self.session._lock:
            if (self._scope is None or scope is not self._scope or not self.session.active
                    or self._scope_token != self.session._token()):
                raise ValueError("preparation requires this owner's exact final current scope")
            return self._selections, self._prepared, self._observation

    def prepare_local_trend_inputs(self, scope, *, trend_cache_directory=None):
        """Prepare accepted Task4 inputs without another independent observation."""
        selections, prepared, _ = self._require_snapshot(scope)
        if "." in (__package__ or ""):
            from ..features.current_scope_entry import current_trend_sources, scoped_identity
            from ..features.group_local_trend_inputs import build_group_local_trend_facts
            from ..features.group_local_trend_evidence_package import LocalTrendCurrentInputs
        else:
            from features.current_scope_entry import current_trend_sources, scoped_identity
            from features.group_local_trend_inputs import build_group_local_trend_facts
            from features.group_local_trend_evidence_package import LocalTrendCurrentInputs
        from .ifc_local_trend_geometry import prepare_confirmed_wall_support_roster
        query = FieldQuery(frame="world", plane=scope.metric_scene.context.analysis_plane)
        trends = current_trend_sources(scope, query=query, compact_scope=True, cache_directory=trend_cache_directory)
        groups = build_group_local_trend_facts(scope, trend_envelopes=trends, trend_query=query,
                                               selected_analysis=selections)
        directions = (() if self.analysis_source is None else
                      self.analysis_source.read_current_wall_directions(scope))
        walls = prepare_confirmed_wall_support_roster(scope, source_directions=directions,
                                                     enclosure=prepared["b2"])
        return LocalTrendCurrentInputs(scope=scope, trend_query=query, trend_envelopes=trends,
            groups=groups, walls=walls, source_identity=scoped_identity(scope, compact_scope=True), selected_analysis=selections)

    def prepare_form_scale_qualification(self, scope):
        """Read only admitted owned Analysis evidence or preserve honest unavailability."""
        return self.prepare_form_scale_inputs(scope)[1]

    def prepare_form_scale_inputs(self, scope):
        """Prepare Form facts on demand without expanding another consumer's scene."""
        # The cache belongs to the scope installed under this same session lock.
        # Validate and select a cached value atomically with snapshot replacement.
        with self.session._lock:
            selections, _, _ = self._require_snapshot(scope)
            if self._form_scale_inputs is not None:
                return self._form_scale_inputs
        prepare = getattr(self.analysis_source, "read_current_form_scale_inputs", None)
        if callable(prepare):
            result = prepare(scope, selected_analysis=selections)
        else:
            qualification = getattr(self.analysis_source, "read_current_form_scale_qualification", None)
            result = (scope.metric_scene, qualification(scope) if callable(qualification) else {})
        # Native extraction and detachment may outlive the scope, so finish both
        # without blocking newer observations before checking publication authority.
        detached = (result[0], freeze(result[1]))
        with self.session._lock:
            self._require_snapshot(scope)
            # Preserve any preparation another reader published for this scope.
            if self._form_scale_inputs is None:
                self._form_scale_inputs = detached
            return self._form_scale_inputs

    def prepare_form_scale_namespace(self, scope):
        """Read the source namespace observed alongside this exact Body capture."""
        _, _, observation = self._require_snapshot(scope)
        identity = observation.capture.identity
        external = identity.get("external_dependencies", {})
        if not isinstance(external, Mapping):
            return None
        # A source conflict must not qualify categories from a different IFC.
        namespace = None
        for source, key in ((identity, "family_namespace"), (identity, "sha256"), (external, "linked_ifc")):
            if key not in source:
                continue
            value = source[key]
            if not isinstance(value, str) or not value.strip():
                return None
            if key != "family_namespace" and not re.fullmatch(r"[0-9a-fA-F]{64}", value):
                return None
            if namespace is not None and value != namespace:
                return None
            namespace = value
        return namespace

    def prepare_distance_inputs(self, scope):
        """Request exact current free-space handoff only after consent revalidation."""
        _, _, observation = self._require_snapshot(scope)
        if self.distance_source is None:
            raise ValueError("current confirmed free-space source is unavailable")
        result = self.distance_source.prepare_current_distance_inputs(scope, observation)
        self._require_snapshot(scope)
        return result

    def prepare_isovist_inputs(self, scope, *, observation_sampling_mode="cell_center",
                               **free_space_options):
        """Build occupancy and sight geometry under one current observation fence."""
        _, _, observation = self._require_snapshot(scope)
        if not isinstance(observation.isovist, IFCIsovistSource):
            raise ValueError("current native isovist source is unavailable")
        from .isovist_owner import assemble_isovist_inputs

        result = assemble_isovist_inputs(
            scope, observation, observation_sampling_mode=observation_sampling_mode, **free_space_options)
        # Native extraction can outlive the active domain selection. Refuse its
        # results if a newer observation or a UI event superseded this capture.
        self._require_snapshot(scope)
        return result

    def record_current_grid_publication(self, scope, result):
        """Retain exact current producer content outside the caller's result mapping."""
        self._require_snapshot(scope)
        if "." in (__package__ or ""):
            from ..features.field_core import serialize_evidence_package_output
        else:
            from features.field_core import serialize_evidence_package_output
        self._grid_publications[(scope.content_fingerprint, result["contract"]["package_identity"])] = (
            fingerprint_evidence_dependency(serialize_evidence_package_output(result["raw_output"])))

    def authenticate_current_grid_publication(self, scope, result, sources, contract):
        """Authenticate full upstream bytes from the independently retained owner receipt."""
        self._require_snapshot(scope)
        if "." in (__package__ or ""):
            from ..features.field_core import serialize_evidence_package_output
        else:
            from features.field_core import serialize_evidence_package_output
        expected = self._grid_publications.get((scope.content_fingerprint, contract["package_identity"]))
        actual = fingerprint_evidence_dependency(serialize_evidence_package_output(result["raw_output"]))
        if expected is None or actual != expected:
            raise ValueError("Grid content lacks its exact current owning publication receipt")


def install_current_member_analysis(scope, selections):
    """Install source-owned admitted Analysis targets before final replayed scope return.

    Canonical Body capture does not expose IFC Analysis as separate objects.
    Create only declared, exact source-owned targets from the admitted selection,
    retaining original Body and rejecting identity/mesh conflicts. No geometry is
    inferred from Body, and incomplete selections remain explicit missing facts.
    """
    from dataclasses import replace
    from .ifc_local_trend_geometry import bind_selected_member_analysis
    if "." in (__package__ or ""):
        from ..features.scene_contract import SourceObject
        from ..features.analysis_substitute_discovery import resolve_function_substitute
        from ..features.group_local_trend_inputs import SelectedMemberAnalysis
    else:
        from features.scene_contract import SourceObject
        from features.analysis_substitute_discovery import resolve_function_substitute
        from features.group_local_trend_inputs import SelectedMemberAnalysis
    scene = scope.metric_scene
    originals = {item.id: item for item in scene.source_objects}
    admitted = {member for group in scene.authored_groups if group.id in scope.admitted_group_ids
                for member in group.member_refs}
    selections = tuple(selections)
    if (any(not isinstance(item, SelectedMemberAnalysis) or item.member_id not in admitted for item in selections)
            or len({item.member_id for item in selections}) != len(selections)):
        raise ValueError("exact Analysis selections must uniquely cover admitted original members")
    updates, targets, meshes = {}, {}, {mesh.id: mesh for mesh in scene.geometries}
    for selection in selections:
        original = originals.get(selection.member_id)
        if original is None or original.source_id != selection.source_id:
            raise ValueError("exact Analysis selection has a different original source owner")
        if not selection.complete:
            continue
        if (selection.substitute_id == original.id or not selection.meshes
                or any(mesh.units != "m" or mesh.local_to_world_provenance.get("world_transform_applied") is not True
                       for mesh in selection.meshes)):
            raise ValueError("complete Analysis selection requires separate metric world geometry")
        if selection.substitute_id in originals:
            # Existing authored targets must satisfy their original typed
            # binding. A new prepared selection cannot rewrite another owner.
            current = resolve_function_substitute(scene, original.id, "trend")
            if current.get("status") != "accepted" or current.get("substitute_source_object_id") != selection.substitute_id:
                raise ValueError("exact Analysis target conflicts with existing authored source")
            continue
        if selection.substitute_id in targets:
            raise ValueError("exact Analysis target cannot be shared between original owners")
        refs = tuple(mesh.id for mesh in selection.meshes)
        for mesh in selection.meshes:
            if mesh.id in meshes and meshes[mesh.id] != mesh:
                raise ValueError("exact Analysis mesh identity conflicts with current geometry")
            meshes[mesh.id] = mesh
        provenance = {"representation_identifier": "Analysis", "source_global_id": selection.source_id,
            "extraction_method": "exact_current_ifc_Analysis", "world_transform_applied": True,
            "geometry_refs": refs, "exact_selected_representation_refs": selection.selected_refs}
        binding = {"substitute_id": selection.substitute_id, "source_object_id": original.id,
            "consumer": "trend", "substitute_kind": "MassPatch", "analysis_role": "analysis_geometry_substitute",
            "representation_identifier": "Analysis", "provenance": provenance}
        declarations = original.factual_properties.get("OM_FunctionSubstitutes", ())
        if any(isinstance(item, Mapping) and item.get("consumer") == "trend" for item in declarations):
            raise ValueError("current Analysis cannot replace an existing unresolved trend declaration")
        updates[original.id] = replace(original, factual_properties={**original.factual_properties,
            "OM_FunctionSubstitutes": (*declarations, binding)})
        targets[selection.substitute_id] = SourceObject(selection.substitute_id,
            source_role="analysis_substitute", geometry_refs=refs, provenance=provenance,
            factual_properties={"OM_AnalysisRepresentation": {
                "OM_SourceGlobalId": selection.source_id, "OM_SubstituteKind": "MassPatch",
                "OM_AnalysisRole": "analysis_geometry_substitute"}})
    if targets:
        metric = replace(scene, source_objects=tuple(updates.get(item.id, item) for item in scene.source_objects)
                         + tuple(targets.values()), geometries=tuple(meshes.values()))
        scope = replace(scope, metric_scene=metric)
    return bind_selected_member_analysis(scope, selections)
