"""Prepare file-world Free Space inputs and bind the resulting cells to Path Distance."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from hashlib import sha256
import math

from shapely.geometry import shape

from . import blender_analysis_result_wire as wire
from .bonsai_live import SupportBinding, geometry_digest, validate_support_binding
from .bonsai_space_authoring import LENGTH_TOLERANCE, horizontal_upper_surface
from .free_space_distance import _exact_distance_samples
from .free_space_evidence_package import run_free_space_package
from .free_space_isovist import _publication, _samples, free_space_scene

if "." in __package__:
    from ..features import analysis_requests as requests, current_scope_entry as entry
    from ..features.cache_store import CacheStore
    from ..features.evidence_geometry_selection import prepare_geometry
    from ..features.geometry_substitutes import mass_patch_from_mesh
    from ..features.geometry_views import component_shape, plan_projection
    from ..features.group_distance import group_distance_input_fingerprints
    from ..features.group_distance_evidence_package import build_group_distance_parameter_snapshot
    from ..features.group_distance_output_ports import run_distance_fields
    from ..features.output_port_cache import OutputPortRef
    from ..features.package_analysis_context import resolve_package_analysis_context
else:
    from features import analysis_requests as requests, current_scope_entry as entry
    from features.cache_store import CacheStore
    from features.evidence_geometry_selection import prepare_geometry
    from features.geometry_substitutes import mass_patch_from_mesh
    from features.geometry_views import component_shape, plan_projection
    from features.group_distance import group_distance_input_fingerprints
    from features.group_distance_evidence_package import build_group_distance_parameter_snapshot
    from features.group_distance_output_ports import run_distance_fields
    from features.output_port_cache import OutputPortRef
    from features.package_analysis_context import resolve_package_analysis_context


@dataclass(frozen=True)
class RoutePlan:
    """Pin the full occupancy scene, selected support and exact request before the gate."""

    scene: requests.NeutralSceneV2
    request: requests.AnalysisRequest
    floor_offset_m: float
    scope_ref: Mapping
    support_id: str
    occupancy_updates: tuple = ()

    def apply_occupancy_checks(self, rows):
        """Report only the final choice for each set crossing the confirmed boundary."""
        revised = {row.objects for row in self.occupancy_updates}
        return [row for row in rows if not (
            row.rule == "occupancy" and row.stage == "scene" and row.objects in revised
        )] + list(self.occupancy_updates)


def _scoped_occupancy(scene, excluded):
    """Requalify a shared proxy if the chosen room excludes just some of its owners."""
    mixed = set()
    for source in scene.source_objects:
        choice = source.provenance.get("evidence_geometry", {}).get("physical_occupancy")
        if choice and source.id not in excluded and excluded.intersection(choice["coverage"]):
            mixed.add(tuple(choice["coverage"]))
    if not mixed:
        return scene, ()
    # A shared mesh cannot shed the slab or a boundary wall. Reuse the full
    # selector to verify all original Bodies before the first cache access.
    prepared, rows = prepare_geometry(scene)
    updates = tuple(row for row in rows if row.rule == "occupancy" and row.objects in mixed)
    if {row.objects for row in updates} != mixed:
        raise ValueError("incomplete support-qualified occupancy inventory")
    return prepared, updates


def _floor(scene, domain, support_id):
    """Qualify one actual same-level slab and measure its upper surface in world metres."""
    provenance = scene.analysis_domain.provenance
    boundary = set(provenance.get("source_refs", ())) | set(provenance.get("boundary_member_source_ids", ()))
    levels = {item.level_ref for item in scene.source_objects if item.level_ref
              and (item.source_id in boundary or item.id in boundary)}
    # Vertical overlap alone cannot choose a storey in a multi-level file.
    if not levels:
        levels = set(scene.context.level_references)
    if len(levels) > 1:
        raise ValueError("confirmed room does not establish one support storey")
    candidates = [source for source in scene.source_objects if source.source_role in {"slab", "floor"}
                  and (support_id is None or support_id in (source.id, source.source_id))
                  and (not levels or source.level_ref in levels)]
    if len(candidates) != 1:
        raise ValueError("select one unambiguous support slab in the current file")
    source, = candidates
    meshes = [mesh for mesh in scene.geometries if mesh.id in source.geometry_refs]
    if (not source.source_id or sum(item.source_id == source.source_id for item in scene.source_objects) != 1
            or len(source.geometry_refs) != 1 or len(meshes) != 1):
        raise ValueError("support slab requires an exact source and one complete mesh")
    mesh, = meshes
    frame = mesh.local_to_world_provenance
    plane = scene.context.analysis_plane
    if (frame.get("coordinate_space", "world") != "world"
            or frame.get("transform_applied", frame.get("world_transform_applied")) is not True
            or frame.get("world_transform_applied") is False
            or frame.get("source_global_id", source.source_id) != source.source_id
            or any(item.code == "invalid_ifc_placement" for item in source.uncertainties)
            or math.dist(plane.basis[2], (0, 0, 1)) > 1e-9):
        raise ValueError("support requires a verified world mesh and an upward horizontal plane")
    top = horizontal_upper_surface({"vertices": mesh.vertices, "triangles": mesh.triangle_indices,
                                    "is_closed": mesh.is_closed, "is_manifold": mesh.is_manifold,
                                    "units": mesh.units})
    # Test the measured top faces, so a wider base cannot conceal a gap at floor level.
    faces = tuple(face for face in mesh.triangle_indices
                  if all(abs(mesh.vertices[index][2] - top) <= LENGTH_TOLERANCE for index in face))
    surface = replace(mesh, triangle_indices=faces, normals=(), is_closed=False)
    coverage = plan_projection(mass_patch_from_mesh(surface), plane)
    if not component_shape(coverage.components).buffer(scene.context.geometry_tolerance).covers(domain):
        raise ValueError("selected support surface does not cover the confirmed room")
    return source, top - plane.origin[2]


def prepare_route(scope, *, spacing_m, support_id=None):
    """Validate the domain, actual floor and route lattice without opening a cache or field."""
    if type(spacing_m) not in (int, float) or not math.isfinite(spacing_m) or spacing_m <= 0:
        raise ValueError("spacing_m must be finite and positive")
    scene = free_space_scene(scope)
    domain = shape(scope.scope_polygon)
    source, offset = _floor(scene, domain, support_id)
    x, y, right, top = domain.bounds
    sampling = requests.GridSampling((x, y), spacing_m, math.ceil((top - y) / spacing_m),
                                    math.ceil((right - x) / spacing_m))
    reference = wire.freeze(entry.scope_reference(scope))
    # Use the immutable file scene identity already computed by the scope owner.
    # Explicit membership removes only this support from the occupancy inventory.
    fingerprint = reference["original_scene_fingerprint"]
    binding = SupportBinding(source.id, scene.context.world_coordinate_system["project_global_id"],
        source.source_class, source.geometry_refs, geometry_digest(scene, source), fingerprint,
        f"file-support:{source.id}")
    audit = validate_support_binding(scope.original_scene, binding, capture_fingerprint=fingerprint)
    if audit["status"] != "validated":
        raise ValueError("selected support does not match the current file slab")
    provenance = scope.analysis_domain.provenance
    members = tuple(provenance.get("boundary_member_source_ids", ()))
    if source.source_id not in members and source.id not in members:
        members += (source.source_id,)
    qualified = replace(scope.analysis_domain, provenance={**provenance, "support_binding_audit": audit,
                        "boundary_member_source_ids": members})
    child = replace(scene, analysis_domain=qualified)
    excluded = requests._scope_exclusions(child)[0]
    if source.id not in excluded:
        raise ValueError("selected support slab did not qualify for occupancy exclusion")
    child, updates = _scoped_occupancy(child, excluded)
    request = requests.AnalysisRequest("ifc-file-free-space", scene.context.analysis_plane,
                                       qualified, sampling, occupancy_mode="cell_center")
    return RoutePlan(child, request, offset, reference, source.id, updates)


def _check_plan(route, scope):
    """Reject a stale scope or altered child before any package or cache lookup."""
    if (route.scope_ref != entry.scope_reference(scope)
            or route != prepare_route(scope, spacing_m=route.request.sampling.spacing, support_id=route.support_id)):
        raise ValueError("route differs from the verified file scope or support")


def _distance_inputs(route, scope, publication):
    """Reconcile every Boolean projection with the checked scene and the exact wire table."""
    context = resolve_package_analysis_context(analysis_context=route.scene.context)
    raw, source, document = _publication(publication, context)
    # Share the Isovist consumer checks, including cell order, sample status, point,
    # source fingerprint and full request. The output projection inverts occupancy.
    for _ in _samples(raw, source, document, route.scene, route.request, scope):
        pass
    identity = route.scene.context.world_coordinate_system
    expected = {"project_source_identity": identity, "domain_identity": route.request.domain.to_dict()}
    # The document has no live-capture receipt. File currentness comes from
    # the revalidated owner and the exact producer handoff above.
    snapshot = wire.open_analysis_result([document], result_ref=wire.ResultRef(**source.provenance["result_ref"]),
        context=wire.ResultReadContext(expected=expected, backend_versions=requests._backend_versions(),
                                       allow_historical=True))
    bundle = _exact_distance_samples(snapshot, meshes=scope.domain_geometries,
        confirmation=scope.binding["confirmation"], source_identity=identity)
    bundle = replace(bundle, groups=entry.current_body_projections(scope), dependency_fingerprints={})
    return replace(bundle, dependency_fingerprints=group_distance_input_fingerprints(bundle)), document


def run_route(route, scope, *, cache_directory):
    """Run or verify the shared publication once after admission and export exact path cells."""
    _check_plan(route, scope)
    publication = run_free_space_package(route.scene, route.request, cache_directory=cache_directory)
    bundle, _ = _distance_inputs(route, scope, publication)
    return publication, bundle


def run_checked_path(route, scope, publication, bundle, *, current_owner, cache_directory):
    """Use the checked file publication as the sole upstream of the current path port."""
    _check_plan(route, scope)
    current = entry.resolve_scope_reference(route.scope_ref, current_owner=current_owner)
    expected, document = _distance_inputs(route, current, publication)
    if expected != bundle:
        raise ValueError("path bundle differs from the checked Free Space publication")
    payload = wire.canonical_json(document).encode("utf-8")
    reference = OutputPortRef(document["identity"]["request_source_fingerprint"], "free-space",
                              "combined", document["digest"], "raw", sha256(payload).hexdigest())

    def validate(candidate, context):
        """Accept only the exact wire bytes just verified independently of the port store."""
        if context.address != reference.address or candidate != payload:
            raise ValueError("path upstream differs from the verified Free Space cells")

    class PathOwner:
        """Retain the independently checked input through the public current-owner entry."""

        def revalidate_current_scope(self):
            """Ask the file owner to revalidate again before Distance reads any result."""
            return entry.resolve_scope_reference(route.scope_ref, current_owner=current_owner)

        def prepare_distance_inputs(self, verified):
            """Expose only this exact publication for the owner's revalidated scope."""
            if entry.scope_reference(verified) != route.scope_ref:
                raise ValueError("path owner scope changed")
            return expected

    store = CacheStore(cache_directory)
    store.put(reference.address, contract={"schema": "ifc-file-free-space/1",
              "result_ref": wire.plain(bundle.free_space_samples["result_ref"])},
              payload=payload, payload_format="blender-analysis-result/v1", validator=validate)
    parameters = build_group_distance_parameter_snapshot(bundle)
    return run_distance_fields(current_owner=PathOwner(), store=store, parameters=parameters,
        port="path_distance", include_relative=True, free_space_ref=reference, free_space_validator=validate)
