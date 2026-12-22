"""Small dependency-inversion seam for current model publication entries."""

from __future__ import annotations

from typing import Any
from collections.abc import Mapping
from dataclasses import replace

from .field_core import _json_value, fingerprint_evidence_dependency

from .confirmed_analysis_scope import ConfirmedAnalysisScope


UNSPECIFIED = object()
# Preserve the historical booleans: False requests full /1 and True the Local Trend /2 view.
REFERENCE_SCOPE = object()


def revalidate_entry_owner(current_owner: Any) -> ConfirmedAnalysisScope:
    """Revalidate one live owner and return its immutable scope snapshot.

    The feature layer deliberately knows only this narrow port.  Concrete live
    observation and reducer persistence remain adapter responsibilities.
    """
    if current_owner is None:
        raise ValueError("current model owner is required")
    method = getattr(current_owner, "revalidate_current_scope", None)
    if not callable(method):
        raise TypeError("current_owner must implement revalidate_current_scope()")
    scope = method()
    if not isinstance(scope, ConfirmedAnalysisScope):
        raise TypeError("current owner must return ConfirmedAnalysisScope")
    if not scope.content_fingerprint:
        raise ValueError("current scope must carry a content fingerprint")
    return scope


def scope_metric_scene(current_owner: Any, scene: Any) -> tuple[ConfirmedAnalysisScope, Any]:
    """Return the validated scope and its complete admitted metric scene."""
    scope = revalidate_entry_owner(current_owner)
    if scene is not None and scene is not scope.original_scene and scene != scope.original_scene:
        raise ValueError("supplied scene does not match the current scope")
    return scope, scope.metric_scene


def scope_reference(scope):
    """Return a detached address; the owner retains the actual full snapshot."""
    return dict(scope.publication_reference)


def validate_scope_reference(reference):
    """Check the closed reference format; only a fresh owner can establish currentness."""
    digests = {"fingerprint", "metric_scene_fingerprint", "original_scene_fingerprint",
               "binding_fingerprint", "admissions_fingerprint"}
    if (not isinstance(reference, Mapping) or set(reference) != digests | {"schema"}
            or reference["schema"] != "current-complete-original-scope/3"
            or any(not isinstance(reference[key], str) or len(reference[key]) != 64
                   or any(char not in "0123456789abcdef" for char in reference[key]) for key in digests)):
        raise ValueError("Invalid current scope reference")


def resolve_scope_reference(reference, *, current_owner):
    """Reopen a reference only against a newly confirmed, independently matching source."""
    validate_scope_reference(reference)
    scope = revalidate_entry_owner(current_owner)
    require_same_facts(reference, scope_reference(scope), "Reference differs from current scope")
    return scope


def scope_binding(scope, *, compact=False):
    """Bind complete scope content, optionally retaining its full-scene digest."""
    if compact is REFERENCE_SCOPE:
        return scope_reference(scope)
    if type(compact) is not bool:
        raise TypeError("compact scope binding must be a boolean")
    binding = {"schema": "current-complete-original-scope/2" if compact else "current-complete-original-scope/1",
               "fingerprint": scope.content_fingerprint, "binding": _json_value(scope.binding),
               "admissions": _json_value(sorted(scope.group_admissions, key=lambda item: item.group_id)
                                         if compact else scope.group_admissions)}
    # Local-trend publications retain both complete scenes in their single scope
    # source. Per-group provenance can bind that exact content without copying
    # every mesh into every envelope; no currentness or geometry check is skipped.
    if compact:
        binding["metric_scene_fingerprint"] = scope.metric_scene_fingerprint
    else:
        binding["metric_scene"] = scope.metric_scene.to_dict()
    return binding


def scoped_identity(scope, *, compact_scope=False):
    """Derive the factual source namespace from independently observed scene content."""
    return {"id": "current-scene:" + scope.original_scene_fingerprint,
            "current_scope": scope_binding(scope, compact=compact_scope)}


def label_result(result, currentness, scope=None):
    """Annotate an outer result without rewriting retained producer receipt bytes."""
    audit = {"model_currentness": currentness}
    if scope is not None:
        audit["confirmed_scope"] = scope_reference(scope)
    if isinstance(result, dict):
        # Port dictionaries have no raw_output key. Label each outer PortRun.
        if result and all(hasattr(value, "cache_status") for value in result.values()):
            return {key: label_result(value, currentness, scope) for key, value in result.items()}
        return {**result, **audit}
    if hasattr(result, "cache_status"):
        return replace(result, cache_status={**result.cache_status, **audit})
    # A direct raw semantic port has no outer status container. Its input
    # contract and source provenance must carry this declaration instead.
    return result


def mark_envelopes(envelopes, currentness, scope=None, *, compact_scope=False):
    """Keep raw observations intact while binding publication provenance/identity."""
    binding = None if scope is None else scope_binding(scope, compact=compact_scope)
    marked = []
    for envelope in envelopes:
        identity = dict(envelope.cache_identity)
        if scope is not None:
            from .field_core import build_field_result_cache_identity
            identity = build_field_result_cache_identity(target=envelope.target, query=envelope.query,
                channel_declarations=tuple({"channel": channel} for channel in envelope.channel_set),
                input_fingerprint=fingerprint_evidence_dependency({"original": identity["input_fingerprint"],
                                                                 "scope": binding}),
                source_fingerprint=identity["source_fingerprint"], recipe_fingerprint=identity["recipe_fingerprint"],
                algorithm_version=identity["algorithm_version"], schema_version=identity["schema_version"])
        marked.append(replace(envelope, cache_identity=identity,
            provenance={**envelope.provenance, "model_currentness": currentness,
                        **({"confirmed_scope": binding} if binding is not None else {})}))
    return tuple(marked)


def current_body_projections(scope):
    """Project complete admitted original Body independently of supplied group rows."""
    from .geometry_substitutes import mass_patch_from_mesh
    from .geometry_views import plan_projection
    from .group_distance import GroupProjection
    scene = scope.metric_scene
    objects = {source.id: source for source in scene.source_objects}
    meshes = {mesh.id: mesh for mesh in scene.geometries}
    groups = []
    for group in sorted(scene.authored_groups, key=lambda group: group.id):
        if group.id not in scope.admitted_group_ids:
            continue
        components = [component for member in group.member_refs for ref in objects[member].geometry_refs
                      for component in plan_projection(mass_patch_from_mesh(meshes[ref]),
                                                       scene.context.analysis_plane).components]
        # Preserve the same complete member parts as the native adapter. The
        # metric kernels union them when measuring area/centroid; no clipping or
        # topologically equivalent re-encoding may change the authenticated rows.
        groups.append(GroupProjection(group.id, components, tuple(group.member_refs)))
    return tuple(groups)


def require_same_facts(supplied, expected, message):
    """Reject convenient IDs or stale content before source and cache construction."""
    if fingerprint_evidence_dependency(supplied) != fingerprint_evidence_dependency(expected):
        raise ValueError(message)


def current_trend_sources(scope, supplied=None, *, query=None, compact_scope=REFERENCE_SCOPE, cache_directory=None):
    """Resolve directions for one validated snapshot and authenticate supplied facts."""
    from . import group_trend_alignment_field as trend
    from .field_core import FieldQuery
    sources = None if supplied is None else tuple(supplied)
    if sources is not None and not sources:
        raise ValueError("current trend source set cannot be empty")
    query = query or (sources[0].query if sources else FieldQuery(
        frame="world", plane=scope.metric_scene.context.analysis_plane))
    if _json_value(query.plane) != scope.metric_scene.context.analysis_plane.to_dict():
        raise ValueError("current trend query plane differs from the current scene")
    query = replace(query, plane=scope.metric_scene.context.analysis_plane)
    # The incoming identity may already bind a scope. Reusing it as the raw
    # fingerprint would produce a different cache key on every handoff.
    if sources is not None:
        binding = scope_binding(scope, compact=compact_scope)
        for source in sources:
            if source.provenance.get("model_currentness") != "current":
                raise ValueError("trend envelopes require a current scope publication")
            require_same_facts(source.provenance.get("confirmed_scope"), binding,
                               "trend envelopes differ from the current scope")
    if cache_directory is None:
        # Pure callers need only the existing in-memory source view.
        expected = trend._current_group_trend_intrinsic(
            scope.metric_scene, query=query, source_fingerprint=scoped_identity(scope, compact_scope=compact_scope)["id"])
        expected = mark_envelopes(expected, "current", scope, compact_scope=compact_scope)
    else:
        # Do not re-observe the owner or invoke the numerical kernel to validate a hit.
        from .group_trend_alignment_evidence_package import _run_group_trend_for_scope
        expected = _run_group_trend_for_scope(
            scope, query=query, cache_directory=cache_directory, compact_scope=compact_scope)["envelopes"]
    if sources is not None:
        # Cache IDs/provenance are not the authority: compare the full consumed
        # observations, member bindings, support, statuses and source inventory.
        facts = lambda rows: sorted(({name: _json_value(getattr(row, name)) for name in
            ("target", "query", "raw_status", "channel_set", "value", "support", "source_ids")}
            for row in rows), key=lambda row: row["target"]["id"])
        require_same_facts(facts(sources), facts(expected), "trend envelopes differ from current scoped facts")
    return expected


def normalize_envelopes(envelopes):
    """Use the shared receipt representation on cold and warm current paths."""
    from .field_core import deserialize_field_result_envelope
    return tuple(deserialize_field_result_envelope(_json_value(source)) for source in envelopes)


def current_distance_bundle(scope, supplied=None, *, path=False, current_owner=None):
    """Build/validate current complete Body centroid inputs and exact path handoff."""
    from .group_distance import GroupDistanceInput, GridDescriptor, group_distance_input_fingerprints
    from .field_core import FieldQuery
    groups = current_body_projections(scope)
    if path:
        prepare = getattr(current_owner, "prepare_distance_inputs", None)
        if not callable(prepare):
            raise ValueError("current path distance requires owner-authenticated current free-space inputs")
        expected = prepare(scope)
        if not isinstance(expected, GroupDistanceInput):
            raise TypeError("prepare_distance_inputs must return GroupDistanceInput")
        require_same_facts(expected.groups, groups, "current free-space group projections differ from scope")
        if supplied is not None:
            require_same_facts(supplied, expected, "distance bundle differs from independently current free-space inputs")
        bundle = expected
    else:
        plane = scope.metric_scene.context.analysis_plane
        query = FieldQuery(frame="world", plane=plane)
        bundle = GroupDistanceInput(scoped_identity(scope, compact_scope=REFERENCE_SCOPE), plane.to_dict(), None,
            GridDescriptor("centroid-only", "world", (0., 0.), 1., 1, 1), groups,
            (), (), (), query, {}, (0., 0.), {})
        if supplied is not None:
            require_same_facts(supplied.groups, groups, "distance projections differ from complete current Body")
            if _json_value(supplied.analysis_plane) != plane.to_dict() or tuple(supplied.origin_offset) != (0., 0.):
                raise ValueError("distance projection registration differs from current scope")
            require_same_facts(supplied.source_identity, bundle.source_identity,
                               "distance source identity differs from current scope")
            require_same_facts(supplied.query, bundle.query, "distance query differs from current scope")
            bundle = replace(supplied, groups=groups)
    # Native exact samples bind source/query/domain verbatim. Scope is a separate
    # consumed publication dependency, never an extra key in their native source.
    bundle = replace(bundle, publication_scope=scope_reference(scope), dependency_fingerprints={})
    return replace(bundle, dependency_fingerprints=group_distance_input_fingerprints(bundle))


def current_grid_arguments(scope, *, grid=None, axes=None, groups=None, axis_envelopes=None,
                           source_identity=None, reference_provenance=None, body_provenance=None,
                           group_completeness=None, origin_offset=(0., 0.), query, trend_cache_directory=None, **options):
    """Derive authored Grid and complete Body inputs from the current owner scene."""
    scene = scope.metric_scene
    if _json_value(query.plane) != scene.context.analysis_plane.to_dict():
        raise ValueError("current Grid plane differs from the confirmed scope")
    query = replace(query, plane=scene.context.analysis_plane.to_dict())
    if options.get("analysis_context") is None and options.get("package_planes") is None:
        options["analysis_context"] = scene.context
    available = tuple(scene.authored_grids)
    if grid is None:
        if len(available) != 1:
            raise ValueError("current Grid reference is unavailable or requires an explicit selection")
        grid = available[0]
    else:
        matches = tuple(item for item in available if item.id == grid.id)
        if len(matches) != 1 or matches[0] != grid:
            raise ValueError("selected Grid differs from current authored reference")
    expected_axes = tuple(item for item in scene.authored_grid_axes if item.id in grid.axis_refs)
    if len(expected_axes) != len(grid.axis_refs):
        raise ValueError("current authored Grid axes are unavailable")
    if axes is not None:
        require_same_facts(tuple(axes), expected_axes, "Grid axes differ from current reference")
    expected_groups = current_body_projections(scope)
    if groups is not None:
        require_same_facts(tuple(groups), expected_groups, "Grid Body projections differ from current scope")
    completeness = {group.group_id: True for group in expected_groups}
    if group_completeness is not None:
        require_same_facts(group_completeness, completeness, "Grid completeness differs from current Body")
    if tuple(origin_offset) != (0., 0.):
        raise ValueError("current Grid requires exact common-plane registration")
    identity = scoped_identity(scope, compact_scope=REFERENCE_SCOPE)
    if source_identity is not None:
        require_same_facts(source_identity, identity, "Grid source identity differs from current scene")
    reference = {"method": "current_authored_grid", "grid": grid.to_dict(),
                 "axes": [axis.to_dict() for axis in expected_axes], "current_scope": scope_reference(scope)}
    body = {"method": "complete_original_body", "current_scope": scope_reference(scope)}
    if reference_provenance is not None:
        require_same_facts(reference_provenance, reference, "Grid reference provenance differs from current reference")
    if body_provenance is not None:
        require_same_facts(body_provenance, body, "Grid Body provenance differs from current scope")
    # Omission requests the current group directions. An explicit empty
    # selection keeps the authored Grid usable without a direction channel.
    supplied = None if axis_envelopes is None else tuple(axis_envelopes)
    trends = () if supplied == () else normalize_envelopes(current_trend_sources(
        scope, supplied, query=query, cache_directory=trend_cache_directory))
    return dict(grid=grid, axes=expected_axes, groups=expected_groups, axis_envelopes=trends,
                query=query, source_identity=identity, reference_provenance=reference,
                body_provenance=body, group_completeness=completeness, origin_offset=(0., 0.), **options)


__all__ = ["UNSPECIFIED", "REFERENCE_SCOPE", "resolve_scope_reference", "revalidate_entry_owner", "scope_metric_scene"]
