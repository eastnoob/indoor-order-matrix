"""Bind the established current-owner package APIs to one inspected file snapshot."""
from pathlib import Path

from . import ifc_preflight_route as route_jobs
from .ifc_preflight_consumers import prepare_checked_isovist

if "." in __package__:
    from ..features import (cache_store, current_scope_entry as entry, field_core, group_axis_potential_field as axis,
        group_axis_repetition_processing as repetition, group_distance_evidence_package as distance,
        group_distance_output_ports as ports, group_distance_processing as distance_processing,
        group_field_hierarchy_processing as hierarchy,
        group_form_scale, group_form_scale_evidence_package as form, group_form_scale_processing,
        group_geometry_relation_field as geometry, group_grid_alignment_evidence_package as grid,
        group_grid_alignment_processing as grid_processing,
        group_local_trend_evidence_package as local, group_local_trend_inputs as local_inputs,
        group_trend_alignment_evidence_package as trend, isovist_evidence_package as isovist,
        scene_grid_relation_evidence_package as scene_grid)
else:
    from features import (cache_store, current_scope_entry as entry, field_core, group_axis_potential_field as axis,
        group_axis_repetition_processing as repetition, group_distance_evidence_package as distance,
        group_distance_output_ports as ports, group_distance_processing as distance_processing,
        group_field_hierarchy_processing as hierarchy,
        group_form_scale, group_form_scale_evidence_package as form, group_form_scale_processing,
        group_geometry_relation_field as geometry, group_grid_alignment_evidence_package as grid,
        group_grid_alignment_processing as grid_processing,
        group_local_trend_evidence_package as local, group_local_trend_inputs as local_inputs,
        group_trend_alignment_evidence_package as trend, isovist_evidence_package as isovist,
        scene_grid_relation_evidence_package as scene_grid)


class _Owner:
    """Hold only this invocation's scope, selections and upstream receipts."""

    def __init__(self, snapshot):
        """Bind the checked plane and source before a producer can request them."""
        self.snapshot = snapshot
        self.identity = snapshot.report.source_sha256
        self.plane = snapshot.scope.metric_scene.context.analysis_plane
        self.query = field_core.FieldQuery(frame="world", plane=self.plane)
        self.grid_receipt = self.free_space = self.trend = None

    def revalidate_current_scope(self):
        """Reject stale file content before even warm cache reads."""
        if not self.snapshot.is_current():
            raise ValueError("current IFC or confirmation has changed")
        return self.snapshot.scope

    def _require(self, scope):
        """Restrict all owner methods to the admitted snapshot used for this batch."""
        if scope is not self.snapshot.scope:
            raise ValueError("scope differs from the checked file")

    def prepare_form_scale_qualification(self, scope):
        """Return the selected original or Analysis geometry and source-qualified type facts."""
        self._require(scope)
        return self.snapshot.form

    def prepare_form_scale_namespace(self, scope):
        """Bind category mappings to the checked file revision."""
        self._require(scope)
        return self.identity

    def prepare_local_trend_inputs(self, scope, *, trend_cache_directory=None):
        """Use Local Trend's existing compact query on this batch's measured directions."""
        self._require(scope)
        trends = entry.current_trend_sources(scope, query=self.query, compact_scope=True,
                                             cache_directory=trend_cache_directory)
        groups = local_inputs.build_group_local_trend_facts(
            scope, trend_envelopes=trends, trend_query=self.query, selected_analysis=self.snapshot.selections)
        return local.LocalTrendCurrentInputs(scope, self.query, trends, groups, self.snapshot.walls,
            entry.scoped_identity(scope, compact_scope=True), self.snapshot.selections)

    def prepare_isovist_inputs(self, scope, *, observation_sampling_mode="cell_center", runtime=None, **options):
        """Consume the exact upstream occupancy result without initiating a second run."""
        self._require(scope)
        route = self.snapshot.route
        if runtime is not None:
            runtime["free_space_cache_hit"] = self.free_space.get("cache_hit", False)
        return prepare_checked_isovist(scope, self.snapshot.sight, (route, self.free_space),
            eye_height_m=self.snapshot.eye_height_m, floor_offset_m=route.floor_offset_m,
            observation_sampling_mode=observation_sampling_mode)

    def _receipt(self, result):
        """Authenticate the complete current Grid publication independently of its path."""
        raw = field_core.serialize_evidence_package_output(result["raw_output"])
        return result["contract"]["package_identity"], field_core.fingerprint_evidence_dependency(raw)

    def record_current_grid_publication(self, scope, result):
        """Keep a detached producer receipt for Scene Grid."""
        self._require(scope)
        self.grid_receipt = self._receipt(result)

    def authenticate_current_grid_publication(self, scope, result, sources, contract):
        """Reject stale or foreign Grid payloads even when the model label agrees."""
        self._require(scope)
        if self.grid_receipt != self._receipt(result) or contract["package_identity"] != self.grid_receipt[0]:
            raise ValueError("unmatched Grid publication")


def file_jobs(cache_directory=None):
    """Bind callable entry points only. Cache access and numeric work start after the gate."""
    # A closure is still callable when its numerical entry point is unavailable.
    # Check the actual producers and requested processors before the first lookup.
    required = {
        "free_space": (route_jobs.run_route, route_jobs.run_free_space_package),
        "trend": (trend.run_group_trend_alignment_package,),
        "euclidean_distance": (ports.run_distance_fields, distance.build_group_distance_parameter_snapshot,
                               distance_processing.run_group_field_processors,
                               distance_processing.build_group_mean_distance_processor),
        "geometry_relation": (geometry.build_group_geometry_relation_envelopes,),
        "form_scale": (form.run_group_form_scale_package,
                       group_form_scale_processing.build_group_form_scale_repetition_processor),
        "isovist": (prepare_checked_isovist, isovist.run_isovist_package),
        "path_distance": (route_jobs.run_checked_path, route_jobs.run_distance_fields,
                          route_jobs.build_group_distance_parameter_snapshot,
                          distance_processing.run_group_field_processors,
                          distance_processing.build_group_mean_path_distance_processor),
        "local_trend": (local.run_group_local_trend_package, local_inputs.build_group_local_trend_facts),
        "axis": (axis.run_group_axis_potential_package, repetition.build_group_axis_repetition_processor),
        "hierarchy": (axis.run_group_axis_potential_package, hierarchy.build_group_field_hierarchy_processor),
        "grid": (grid.run_group_grid_alignment_package, grid_processing.build_group_grid_alignment_processor),
        "scene_grid": (scene_grid.run_scene_grid_relation_package,),
    }
    cache = Path(cache_directory) if cache_directory is not None else None
    owner = None

    def free_space(snapshot, parents):
        """Open one current owner and generate the shared producer exactly once."""
        nonlocal owner
        owner = _Owner(snapshot)
        publication, bundle = route_jobs.run_route(snapshot.route, snapshot.scope, cache_directory=cache / "free-space")
        owner.free_space = publication
        return publication, bundle

    def run_trend(snapshot, parents):
        """Make one reference-scope Trend publication for Grid and Axis."""
        owner.trend = trend.run_group_trend_alignment_package(current_owner=owner, query=owner.query,
                                                               cache_directory=cache)
        return owner.trend

    def euclidean(snapshot, parents):
        """Keep the straight distance field independent of any route repair."""
        bundle = entry.current_distance_bundle(snapshot.scope)
        return ports.run_distance_fields(bundle, current_owner=owner, port="euclidean_distance",
            parameters=distance.build_group_distance_parameter_snapshot(bundle),
            store=cache_store.CacheStore(cache / "distance"), include_relative=True)

    def run_form(snapshot, parents):
        """Use the existing 37-group study's full-resolution v7 recipe."""
        recipe = group_form_scale.FormScaleRecipe(128, 36, 20261124, 1e-10, 1e-9, 10000, 1e-10, 1e-6)
        return form.run_group_form_scale_package(current_owner=owner, up=owner.plane.basis[2], recipe=recipe,
            parameter_sources={s.name: "IFC study recipe" for s in form.PARAMETER_SCHEMA.specs},
            query=field_core.FieldQuery(frame="world", plane=owner.plane.to_dict()),
            version="7", cache_path=cache / "form-v7.json",
            output_processor=group_form_scale_processing.build_group_form_scale_repetition_processor())

    def relations(snapshot, parents):
        """Address the exact admitted roster and the package's existing member audit."""
        return geometry.build_group_geometry_relation_envelopes(
            current_owner=owner, query=owner.query, input_fingerprint=snapshot.scope.metric_scene_fingerprint,
            source_fingerprint=owner.identity, recipe_fingerprint=field_core.fingerprint_evidence_dependency(
                {"geometry": geometry.ALGORITHM_VERSION, "plane": owner.plane.to_dict()}),
            algorithm_version="ifc-evidence-batch/1", schema_version="group-member-audit/1")

    def grid_options():
        """Share the exact selected axes and measured directions with both Grid consumers."""
        return dict(query=owner.query, grid=owner.snapshot.grid, axis_envelopes=owner.trend["envelopes"],
                    trend_cache_directory=cache)

    # The processors publish separate channels from the same pure Axis source.
    jobs = {
        "free_space": free_space, "trend": run_trend, "euclidean_distance": euclidean,
        "geometry_relation": relations,
        "form_scale": run_form,
        "isovist": lambda s, p: isovist.run_isovist_package(
            scene_id=owner.identity, current_owner=owner, cache_dir=cache / "isovist"),
        "path_distance": lambda s, p: route_jobs.run_checked_path(
            s.route, s.scope, *p["free_space"], current_owner=owner, cache_directory=cache / "distance"),
        "local_trend": lambda s, p: local.run_group_local_trend_package(scene_id=owner.identity,
            current_owner=owner, trend_cache_directory=cache, cache_path=cache / "local.json"),
        "axis": lambda s, p: axis.run_group_axis_potential_package(
            p["trend"]["envelopes"], current_owner=owner, cache_directory=cache,
            output_processor=repetition.build_group_axis_repetition_processor()),
        "hierarchy": lambda s, p: axis.run_group_axis_potential_package(
            owner.trend["envelopes"], current_owner=owner, scene_namespace=owner.identity, cache_directory=cache,
            output_processor=hierarchy.build_group_field_hierarchy_processor()),
        "grid": lambda s, p: grid.run_group_grid_alignment_package(
            current_owner=owner, cache_path=cache / "grid.json", **grid_options(),
            output_processor=grid_processing.build_group_grid_alignment_processor()),
        "scene_grid": lambda s, p: scene_grid.run_scene_grid_relation_package(
            p["grid"], current_owner=owner, scene_id=owner.identity, grid_options=grid_options(),
            cache_path=cache / "scene-grid.json"),
    }
    return {name: job for name, job in jobs.items() if name in required and all(map(callable, required[name]))}
