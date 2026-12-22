"""Publish current-owner path inputs from the authenticated shared Free Space producer.

Install ``CurrentFreeSpaceDistanceSource(sampling=..., store=..., cache_directory=...)``
as ``owner.distance_source``, then call ``source.run_distance_ports(current_owner=owner)``
or the ordinary ``run_group_distance_ports(current_owner=owner, store=source.store)``.
The provider verifies current inputs and exact shared samples before publishing a
new native-bound result; an authenticated occupancy hit never reruns occupancy.
"""

from __future__ import annotations

from dataclasses import asdict, replace
from hashlib import sha256

from . import blender_analysis_result_wire as wire
from . import blender_analysis_session as session
from . import free_space_evidence_package as producer
from .bonsai_live import (load_bonsai_capture, structural_b4_view, structural_source_facts,
                          _same_scene_value)
from .blender_analysis_capture import digest
from .free_space_isovist import _publication, _samples, free_space_scene
from .free_space_distance import (distance_input_from_current_free_space,
                                  build_distance_free_space_validator,
                                  _FrozenDistanceNativeRequest)

if "." in (__package__ or ""):
    from ..features import analysis_requests as requests
    from ..features.cache_store import CacheStore
    from ..features.cache_paths import CacheAddress
    from ..features.output_port_cache import OutputPortRef
    from ..features.package_analysis_context import resolve_package_analysis_context
else:
    from features import analysis_requests as requests
    from features.cache_store import CacheStore
    from features.cache_paths import CacheAddress
    from features.output_port_cache import OutputPortRef
    from features.package_analysis_context import resolve_package_analysis_context


class CurrentFreeSpaceDistanceSource:
    """Own exact current publication, read context and storage validation together."""

    def __init__(self, *, sampling, store, cache_directory=None, model_path=None,
                 geometry_query=None, support_binding=None, occupancy_mode="cell_center",
                 height_band_datum=None, geometry_tolerance=None, topology_tolerance=None):
        """Configure a generic request; source facts and consent always come from the owner."""
        if not isinstance(sampling, requests.GridSampling) or not isinstance(store, CacheStore):
            raise TypeError("GridSampling and a publication CacheStore are required")
        self.sampling, self.store = sampling, store
        self.cache_directory, self.model_path = cache_directory, model_path
        self.geometry_query = geometry_query or requests.GeometryQuery()
        self.support_binding, self.occupancy_mode = support_binding, occupancy_mode
        self.height_band_datum = height_band_datum
        self.geometry_tolerance, self.topology_tolerance = geometry_tolerance, topology_tolerance
        self.free_space_ref = self.free_space_validator = None
        self.bundle = self.snapshot = self.current_observation = None
        self.issued_request = self.effective_request = self.native_request = None
        self.cache_hit = False

    def prepare_current_distance_inputs(self, scope, observation):
        """Verify shared computation against current facts, then bind exact distance samples."""
        from .bonsai_confirmed_scope_owner import BonsaiScopeObservation

        if not isinstance(observation, BonsaiScopeObservation):
            raise TypeError("an independently captured BonsaiScopeObservation is required")
        # Capture-derived binding is independent of any saved result, including
        # canonical portable identities used only for shared calculation reuse.
        capture = observation.capture.to_dict()
        plane = scope.metric_scene.context.analysis_plane
        live = load_bonsai_capture(observation.capture, plane=plane)
        if not _same_scene_value(live.scene, scope.original_scene):
            raise ValueError("current capture differs from the exact confirmed scope source")
        confirmation = wire.plain(scope.binding["confirmation"])
        token = digest({"scope": scope.content_fingerprint, "capture": capture,
                        "sampling": self.sampling.to_dict(), "query": self.geometry_query.to_dict(),
                        "mode": self.occupancy_mode, "datum": self.height_band_datum})
        issued = requests.AnalysisRequest("current-distance:" + token, plane, scope.analysis_domain,
            self.sampling, geometry_query=self.geometry_query, occupancy_mode=self.occupancy_mode,
            height_band_datum=self.height_band_datum,
            geometry_tolerance=(scope.original_scene.context.geometry_tolerance
                if self.geometry_tolerance is None else self.geometry_tolerance),
            topology_tolerance=(scope.original_scene.context.topology_tolerance
                if self.topology_tolerance is None else self.topology_tolerance))
        support = self.support_binding
        if callable(support):
            support = support(scope, observation)
        elif support is None:
            support = getattr(observation.isovist, "support_binding", None)
        # Always prepare from the issued request. Reusing the effective request
        # would apply support twice and change its exact domain provenance.
        child, effective = session._prepare_live_analysis(scope.original_scene, request=issued,
            domain_geometries=scope.domain_geometries, support_binding=support, require_current_support=True)
        previous_child = child
        if support is None:
            # Isovist retains the full capture's mesh order when no floor is
            # selected. Preserve that same handoff after native input checks;
            # moving an existing domain mesh changes the wire source identity.
            child = replace(child, geometries=free_space_scene(scope).geometries)
        context = resolve_package_analysis_context(analysis_context=child.context)
        identity_reuse = producer._FreeSpaceIdentityReuse()
        options = dict(cache_directory=self.cache_directory, model_path=self.model_path,
                       return_source_scene=True, analysis_context=context, _identity_reuse=identity_reuse)
        publication, calculation_scene = producer.run_free_space_package(child, effective, **options)
        # Older Distance publications used the validated preparation order.
        # Both candidates come from this complete capture, never saved source facts.
        expected_scenes = [child, previous_child]
        if self.model_path is not None:
            source_binding = producer._free_space_source_binding(child, model_path=self.model_path, root=None)
            expected_scenes.extend(producer._canonical_free_space_scene(candidate, source_binding)
                                   for candidate in (child, previous_child))
        if not any(_same_scene_value(calculation_scene, candidate)
                   for candidate in expected_scenes):
            raise ValueError("shared free-space source scene differs from independently current inputs")
        raw, source, saved = _publication(publication, context)
        # Verify request, source, versions, every Boolean output and every exact
        # wire sample before a historical calculation can support this run.
        tuple(_samples(raw, source, saved, calculation_scene, effective, scope,
                       _identity_reuse=identity_reuse))
        # JSON storage sorts mapping keys; normalize both cold and warm inputs
        # before reference-table encoding so equivalent samples keep one ref.
        saved = wire.load_json(wire.canonical_json(saved))
        fingerprint, semantic_key, versions = producer._run_identity(calculation_scene, effective, identity_reuse)
        if saved["tables"]["snapshot"]["source_fingerprint"] != fingerprint:
            raise ValueError("shared free-space source differs from current observation")
        structural = structural_b4_view(live.scene, context=observation.context)
        facts = {"project_source_identity": wire.plain(live.scene.context.world_coordinate_system),
            "authored_groups": [group.to_dict() for group in live.scene.authored_groups],
            "canonical_structural_fingerprint": digest({"sources": structural_source_facts(structural),
                                                        "context": observation.context.to_dict()}),
            "canonical_full_fingerprint": live.full_fingerprint,
            "plane_uuid": plane.identity, "plane_revision": plane.revision,
            "structural_frame_key": observation.context.structural_frame_key,
            "structural_context": observation.context.to_dict(),
            "calculation_source_identity": wire.plain(calculation_scene.context.world_coordinate_system)}
        binding = {**facts, "job_id": "current-distance-job:" + token,
            "domain_request_id": confirmation["request_id"],
            "domain_session_revision": scope.binding["session_revision"],
            "confirmation_binding": confirmation, "semantic_key": semantic_key,
            "issued_request": issued.to_dict(),
            "support_binding": None if support is None else asdict(support),
            "operation": effective.operation, "query_key": effective.geometry_query.to_dict(),
            "backend_versions": versions,
            "frame_key": requests._request_query(effective, semantic_key).frame}
        # Detach the independently captured native input once before its first
        # consumer. Its own computed digest binds publication and storage checks;
        # no supplied summary can stand in for the complete captured facts.
        native = _FrozenDistanceNativeRequest({"kind": "free_space_run", "job_binding": binding,
            "canonical_capture": capture, "request": effective.to_dict(),
            "domain_geometries": [mesh.to_dict() for mesh in scope.domain_geometries]})
        binding = wire.plain(native["job_binding"])
        facts["capture_digest"] = native.capture_digest
        # This is a new publication from verified samples, with the original
        # calculation reference retained rather than changing historical flags.
        run = session._cached_run(saved, effective, versions)
        origin = {"kind": saved["kind"], "result_id": saved["result_id"], "digest": saved["digest"]}
        current_snapshot = replace(run.snapshot, provenance={**run.snapshot.provenance,
            "project_source_identity": facts["project_source_identity"],
            "calculation_source_identity": facts["calculation_source_identity"],
            "calculation_origin_result_ref": origin})
        run = replace(run, snapshot=current_snapshot,
            field=session._CachedSamples(saved, current_snapshot, run.query))
        document = session.serialize_analysis_result(run, job_id=binding["job_id"],
            plane_uuid=plane.identity, plane_revision=plane.revision,
            domain_request_id=binding["domain_request_id"],
            domain_session_revision=binding["domain_session_revision"], binding=binding)
        document["identity"].update({key: facts[key] for key in
            ("project_source_identity", "canonical_full_fingerprint", "canonical_structural_fingerprint")})
        # Lookup timing and hit/miss describe this invocation, not its evidence.
        # Keeping them outside these immutable bytes preserves exact warm refs.
        document["content_cache"] = {
            "content_key": publication["cache_key"], "origin_result_ref": origin}
        document["digest"] = wire.document_digest(document)
        wire.validate_document(document)
        observation_receipt = {"digest": document["digest"], "binding": binding, "verified": True,
            "capture_digest": facts["capture_digest"], "scope_fingerprint": scope.content_fingerprint,
            "shared_result_ref": origin}
        expected = {"project_source_identity": facts["project_source_identity"],
            "request_source_fingerprint": fingerprint, "semantic_key": semantic_key,
            "domain_identity": effective.domain.to_dict(), "plane_uuid": plane.identity,
            "plane_revision": plane.revision, "domain_request_id": binding["domain_request_id"],
            "domain_session_revision": binding["domain_session_revision"]}
        read_context = wire.ResultReadContext(expected=expected, backend_versions=versions,
            require_current=True, require_confirmed_domain=True, current_observation=observation_receipt)
        reference = wire.ResultRef(document["kind"], document["result_id"], document["digest"])
        snapshot = wire.open_analysis_result([document], result_ref=reference, context=read_context)
        bundle = distance_input_from_current_free_space(snapshot, native, scope=scope)
        validator = build_distance_free_space_validator(bundle, native_request=native, context=read_context)
        payload = wire.canonical_json(document).encode("utf-8")
        source_fingerprint = digest(facts["project_source_identity"])
        address = CacheAddress(source_fingerprint, "blender-analysis", "combined", "raw", reference.digest)
        self.store.put(address, contract={"result_ref": asdict(reference)},
            payload=payload, payload_format="blender-analysis-result/v1", validator=validator)
        self.free_space_ref = OutputPortRef(source_fingerprint=source_fingerprint,
            package_id="blender-analysis", output_port="combined", layer="raw", identity=reference.digest,
            payload_fingerprint=sha256(payload).hexdigest())
        self.free_space_validator = validator
        self.bundle, self.snapshot = bundle, snapshot
        self.current_observation = wire.freeze(observation_receipt)
        self.issued_request, self.effective_request = issued, effective
        self.native_request, self.cache_hit = native.payload, publication["cache_hit"]
        return bundle

    def run_distance_ports(self, *, current_owner, **options):
        """Invoke the production current entry with this source and its publication store."""
        if getattr(current_owner, "distance_source", None) is not self:
            raise ValueError("the current owner must own this distance source")
        if "." in (__package__ or ""):
            from ..features.group_distance_output_ports import run_group_distance_ports
        else:
            from features.group_distance_output_ports import run_group_distance_ports
        options.setdefault("store", self.store)
        return run_group_distance_ports(current_owner=current_owner, **options)
