"""Bind the current free-space publication to the confirmed isovist observation domain."""

from collections.abc import Mapping
from dataclasses import replace
from time import perf_counter

from shapely.geometry import shape

from . import blender_analysis_result_wire as wire

if "." in (__package__ or ""):
    from ..features import analysis_requests as requests, free_space_evidence_package as package
    from ..features.confirmed_analysis_scope import ConfirmedAnalysisScope
    from ..features.field_core import EvidencePackageOutput, FieldQuery
    from ..features.field_core import fingerprint_evidence_dependency
    from ..features.isovist_inputs import IsovistCell, build_isovist_inputs, cell_bounds
    from ..features.analysis_requests import cell_center
    from ..features.package_analysis_context import resolve_package_analysis_context
else:
    from features import analysis_requests as requests, free_space_evidence_package as package
    from features.confirmed_analysis_scope import ConfirmedAnalysisScope
    from features.field_core import EvidencePackageOutput, FieldQuery
    from features.field_core import fingerprint_evidence_dependency
    from features.isovist_inputs import IsovistCell, build_isovist_inputs, cell_bounds
    from features.analysis_requests import cell_center
    from features.package_analysis_context import resolve_package_analysis_context


def free_space_scene(scope):
    """Prepare the full source scene with the exact confirmed domain meshes."""
    if not isinstance(scope, ConfirmedAnalysisScope):
        raise TypeError("a revalidated ConfirmedAnalysisScope is required")
    binding, scene = scope.binding, scope.original_scene
    if (not binding.get("confirmation") or binding["confirmation"] != scope.session_state.get("current_binding")
            or scope.session_state.get("invalidated") or binding["session_revision"] != scope.session_state["revision"]
            or wire.plain(binding["domain"]) != scope.analysis_domain.to_dict()
            or binding["scope_polygon"] != scope.scope_polygon
            or binding["admitted_group_ids"] != scope.admitted_group_ids
            or scene.context.analysis_plane != scope.metric_scene.context.analysis_plane
            or scene.context.analysis_length_unit != "m"):
        raise ValueError("inconsistent confirmation, domain, group or plane evidence")
    # Excluded furniture can still occupy cells. Only the target roster is filtered.
    meshes = {mesh.id: mesh for mesh in scene.geometries}
    if len(meshes) != len(scene.geometries):
        raise ValueError("ambiguous current geometry identity")
    for mesh in scope.domain_geometries:
        if mesh.id not in scope.analysis_domain.geometry_refs or meshes.setdefault(mesh.id, mesh) != mesh:
            raise ValueError("confirmed mesh conflicts with current source geometry")
    if not set(scope.analysis_domain.geometry_refs) <= meshes.keys():
        raise ValueError("confirmed domain is missing source geometry")
    return replace(scene, analysis_domain=scope.analysis_domain, geometries=tuple(meshes.values()))


def _publication(free_space, context):
    """Check the Boolean projection, including exact target addresses and channel lineage."""
    if isinstance(free_space, Mapping):
        if free_space.get("status", {}).get("freshness") != "fresh":
            raise ValueError("a fresh free-space publication is required")
        free_space = free_space["raw_output"]
    if (not isinstance(free_space, EvidencePackageOutput) or free_space.package_id != package.PACKAGE_ID
            or len(free_space.source_envelopes) != 1):
        raise ValueError("expected the raw free-space evidence package")
    source, = free_space.source_envelopes
    freshness = source.provenance.get("source_freshness")
    if freshness not in {"current", "supplied_scene"} or source.channel_set != (package.SOURCE_CHANNEL,):
        raise ValueError("current free-space source evidence is required")
    # Resolve a source query on its own. An explicit context would otherwise mask it.
    if source.query.plane is not None and resolve_package_analysis_context((source,)) != context:
        raise ValueError("free-space source plane differs from the current plane")
    document = source.value["channels"][0].observation["document"]
    expected = package.build_free_space_source_envelope(document, source_freshness=freshness)
    if free_space != package.build_free_space_evidence_package().evaluate((expected,), analysis_context=context):
        raise ValueError("free-space output differs from the exact cell projection")
    return free_space, source, document


def _samples(raw, source, document, scene, request, scope, *, _identity_reuse=None):
    """Reconcile each published locator against the current query and its exact wire sample."""
    from .free_space_evidence_package import _run_identity

    fingerprint, key, versions = _run_identity(scene, request, _identity_reuse)
    query = requests._request_query(request, key)
    expected = {"domain_identity": request.domain.to_dict(), "frame_key": query.frame,
                "request_source_fingerprint": fingerprint, "semantic_key": key,
                "project_source_identity": scene.context.world_coordinate_system}
    # The ordinary package has no native session receipt. Its exact bytes can be
    # opened for inspection, while current authority comes only from the supplied scope.
    snapshot = wire.open_analysis_result([document], result_ref=wire.ResultRef(**source.provenance["result_ref"]),
        context=wire.ResultReadContext(expected=expected, backend_versions=versions, allow_historical=True))
    binding = document["binding"]
    saved = document["tables"]["snapshot"]["request"]
    if (wire.plain(saved) != replace(request, request_id=document["result_id"]).to_dict()
            or binding.get("confirmation_binding", scope.binding["confirmation"]) != scope.binding["confirmation"]
            or replace(source.query, plane=query.plane) != query):
        raise ValueError("free-space request, query or domain binding differs from the current scope")
    # Package output order is lexical. Exact samples and cell indices are row-major.
    outputs = sorted(raw.outputs, key=lambda output: output.observation["cell_locator"]["cell_index"])
    planes = (None, source.query.plane, query.plane)
    for index, (sample, output) in enumerate(zip(wire.iter_analysis_samples(snapshot), outputs, strict=True)):
        data = output.observation
        locator = data["cell_locator"]
        row, column = divmod(index, request.sampling.n_cols)
        support, provenance = sample["support"], sample["provenance"]
        bounds = cell_bounds(request.sampling, row, column)
        occupancy_sample = {"mode": request.occupancy_mode}
        if request.occupancy_mode == "cell_center":
            occupancy_sample["point"] = cell_center(
                request.sampling.origin, request.sampling.spacing, row, column)
        if (any(type(locator[name]) is not int for name in ("cell_index", "row", "column"))
                or (locator["row"], locator["column"], locator["cell_index"]) != (row, column, index)
                or data["physical_occupancy"] is not sample["value"]
                or sample["status"] != data["raw_status"] or FieldQuery(**sample["query"]) != source.query):
            raise ValueError("free-space cell locator or query differs from the published sample")
        if (provenance.get("source_fingerprint") != fingerprint or provenance.get("semantic_key") != key
                or provenance.get("project_source_identity") != scene.context.world_coordinate_system
                or provenance.get("geometry_units") != "m" or provenance.get("area_units") != "m^2"
                or provenance.get("plane") not in planes or provenance.get("frame") != query.frame):
            raise ValueError("free-space sample differs from the current source or plane")
        if (not support or support["target"] != (row, column)
                or support["cell_bounds"] != bounds
                or support.get("occupancy_sample") != occupancy_sample
                or support["lattice"] != saved["sampling"] or support["frame"] != query.frame
                or support["plane"] not in planes or support["height_band"] != query.height_band
                or support["geometry_query"] != saved["geometry_query"]):
            raise ValueError("free-space cell differs from the current grid")
        yield IsovistCell(output.target["identity"], row, column, data["value"], data["raw_status"],
                          support["domain_intersection_area"], output.explanation, output.source_ids)


def _isovist_scope_identities(scope, scene):
    """Derive stable identities from the revalidated scope and its declared world frame."""
    scope_fingerprint = getattr(scope, "content_fingerprint", None)
    context = getattr(scene, "context", None)
    world = getattr(context, "world_coordinate_system", None)
    units = getattr(context, "analysis_length_unit", None)
    if (not isinstance(scope_fingerprint, str) or not scope_fingerprint.strip()
            or not isinstance(world, Mapping) or not world or units != "m"):
        raise ValueError("confirmed scope must provide a stable identity and world-metre frame")
    source_scope_identity = "source-scope:" + fingerprint_evidence_dependency({
        "confirmed_scope_fingerprint": scope_fingerprint,
    })
    world_frame_identity = "world-frame:" + fingerprint_evidence_dependency({
        "world_coordinate_system": wire.plain(world),
        "length_unit": units,
        "coordinate_frame": "world",
    })
    return source_scope_identity, world_frame_identity


def isovist_inputs_from_free_space(scope, free_space, *, request, analysis_context=None,
                                   floor_offset_m=None, eye_height_m=1.5):
    """Read verified current free-space observations and bind original group targets."""
    scene = free_space_scene(scope)
    return _verified_inputs(scope, scene, free_space, request, analysis_context, floor_offset_m, eye_height_m)


def current_isovist_free_space(scope, *, sampling, floor_offset_m, eye_height_m,
                               observation_sampling_mode="cell_center", support_binding=None,
                               cache_dir=None, model_path=None, use_cache=True, runtime=None):
    """Run the shared occupancy producer with the selected observation support rule."""
    from .blender_analysis_session import _prepare_live_analysis
    from .free_space_evidence_package import (
        _canonical_free_space_scene, _free_space_source_binding, run_free_space_package,
    )

    start = perf_counter()
    scene = free_space_scene(scope)
    request = requests.AnalysisRequest("isovist-free-space", scene.context.analysis_plane,
                                       scope.analysis_domain, sampling,
                                       occupancy_mode=observation_sampling_mode)
    if support_binding is not None:
        # The live adapter verifies the selected floor against the unmodified
        # capture, then scopes out only that floor in the occupancy request.
        scene, request = _prepare_live_analysis(scope.original_scene, request=request,
            domain_geometries=scope.domain_geometries, support_binding=support_binding)
        if request.domain == scope.analysis_domain:
            raise ValueError("isovist floor support does not match the current capture")
    # Only the final support-qualified child defines this calculation. A disabled
    # model-side run still uses its portable identity without opening a store.
    if cache_dir is not None:
        model_path = None
    if not use_cache:
        if model_path is not None:
            binding = _free_space_source_binding(scene, model_path=model_path, root=None)
            scene = _canonical_free_space_scene(scene, binding)
        cache_dir = model_path = None
    publication, scene = run_free_space_package(
        scene, request, cache_directory=cache_dir, model_path=model_path, return_source_scene=True)
    inputs = _verified_inputs(scope, scene, publication, request, None, floor_offset_m, eye_height_m)
    if runtime is not None:
        runtime.update(free_space_cache_hit=publication["cache_hit"],
                       free_space_seconds=perf_counter() - start)
    return inputs, publication["raw_output"]


def _verified_inputs(scope, scene, free_space, request, analysis_context, floor_offset_m, eye_height_m):
    """Check publication facts against the exact request child assembled by this adapter."""
    context = resolve_package_analysis_context(
        analysis_context=scene.context if analysis_context is None else analysis_context)
    if (not isinstance(request, requests.AnalysisRequest) or request.domain != scene.analysis_domain
            or request.plane != scene.context.analysis_plane or context.primary_plane != request.plane
            or request.operation != "free_space" or request.demand is not None):
        raise ValueError("current free-space request, domain and plane must agree")
    raw, source, document = _publication(free_space, context)
    source_scope_identity, world_frame_identity = _isovist_scope_identities(scope, scene)
    return build_isovist_inputs(cells=_samples(raw, source, document, scene, request, scope),
        sampling=request.sampling, domain=shape(scope.scope_polygon), plane=request.plane,
        group_ids=scope.admitted_group_ids, scope_fingerprint=scope.content_fingerprint,
        result_ref=source.provenance["result_ref"], floor_offset_m=floor_offset_m, eye_height_m=eye_height_m,
        source_scope_identity=source_scope_identity, world_frame_identity=world_frame_identity,
        observation_sampling_mode=request.occupancy_mode)
