"""Immutable original-group facts for the local trend adaptation kernel."""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from math import cos, fsum, isfinite, radians, sin
from types import MappingProxyType
from typing import Any, Mapping

from shapely.geometry import Polygon
from shapely.ops import unary_union

from .analysis_substitute_discovery import resolve_function_substitute
from .confirmed_analysis_scope import ConfirmedAnalysisScope
from .field_core import FieldResultEnvelope, FieldResultStatus, _json_value, fingerprint_evidence_dependency
from .group_distance import GroupProjection, _group_geometry
from .scene_contract import NeutralSceneV2


def _freeze(value: Any) -> Any:
    """Recursively freeze JSON-like evidence so facts cannot be mutated."""
    if isinstance(value, Mapping):
        return MappingProxyType({str(key): _freeze(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    return value


@dataclass(frozen=True)
class GroupLocalTrendFact:
    """Complete original-group geometry and descriptive axis facts."""

    group_id: str
    member_ids: tuple[str, ...]
    status: str
    overall_group_axis: Mapping[str, Any]
    union_centroid: tuple[float, float] | None
    axis_center: tuple[float, float] | None
    mean_own_height_m: float | None
    maximum_own_height_m: float | None
    occupied_length_m: float | None
    envelope_length_m: float | None
    axis_projection_coverage: float | None
    coverage: Mapping[str, Any] = field(default_factory=dict)
    failures: tuple[Mapping[str, Any], ...] = ()
    source_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        """Validate finite values and freeze nested evidence."""
        if not self.group_id:
            raise ValueError("group_id must be non-empty")
        object.__setattr__(self, "member_ids", tuple(str(item) for item in self.member_ids))
        for name in ("union_centroid", "axis_center"):
            point = getattr(self, name)
            if point is not None:
                coordinates = tuple(float(coordinate) for coordinate in point)
                if len(coordinates) != 2 or not all(map(isfinite, coordinates)):
                    raise ValueError(f"{name} must be a finite two-dimensional point")
                object.__setattr__(self, name, coordinates)
        object.__setattr__(self, "overall_group_axis", _freeze(dict(self.overall_group_axis)))
        object.__setattr__(self, "coverage", _freeze(dict(self.coverage)))
        object.__setattr__(self, "failures", tuple(_freeze(dict(item)) for item in self.failures))
        object.__setattr__(self, "source_ids", tuple(sorted({str(item) for item in self.source_ids})))
        for name in (
            "mean_own_height_m",
            "maximum_own_height_m",
            "occupied_length_m",
            "envelope_length_m",
            "axis_projection_coverage",
        ):
            value = getattr(self, name)
            if value is not None and not isfinite(float(value)):
                raise ValueError(f"{name} must be finite or None")

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable group fact."""
        return {
            "group_id": self.group_id,
            "member_ids": self.member_ids,
            "status": self.status,
            "overall_group_axis": _json_value(self.overall_group_axis),
            "union_centroid": self.union_centroid,
            "axis_center": self.axis_center,
            "mean_own_height_m": self.mean_own_height_m,
            "maximum_own_height_m": self.maximum_own_height_m,
            "occupied_length_m": self.occupied_length_m,
            "envelope_length_m": self.envelope_length_m,
            "axis_projection_coverage": self.axis_projection_coverage,
            "coverage": _json_value(self.coverage),
            "failures": _json_value(self.failures),
            "source_ids": self.source_ids,
        }


def _components(scene: Any) -> Mapping[str, tuple[Mapping[str, Any], ...]]:
    """Read projected components through the existing neutral scene view."""
    from .neutral_scene_views import analysis_scene_view

    view = analysis_scene_view(scene)
    return view["_analysis_view"]["projected_geometry_components"]


@dataclass(frozen=True)
class SelectedMemberAnalysis:
    """Metric parts and complete source selection for one original member."""

    member_id: str
    substitute_id: str | None
    meshes: tuple
    parts: tuple
    failures: tuple
    selected_refs: tuple[str, ...]
    complete: bool
    source_id: str
    representation: str = "Analysis"

    def __post_init__(self):
        """Freeze all analytical selection evidence at the adapter handoff."""
        if not isinstance(self.source_id, str) or not self.source_id.strip():
            raise ValueError("selected Analysis requires an original source product identity")
        if type(self.complete) is not bool:
            raise TypeError("selected Analysis complete must be a boolean")
        if self.representation not in ("Analysis", "Body") or (
                self.representation == "Body") != (self.substitute_id is None):
            raise ValueError("Body and independent Analysis selections require distinct identities")
        for name in ("meshes", "selected_refs", "parts", "failures"):
            object.__setattr__(self, name, _freeze(tuple(getattr(self, name))))


def prepared_member_selections(scope):
    """Use each admitted member's exact prepared representation for Local Trend."""
    if not isinstance(scope, ConfirmedAnalysisScope):
        raise TypeError("prepared geometry requires a ConfirmedAnalysisScope")
    scene = scope.metric_scene
    members = {member for group in scene.authored_groups if group.id in scope.admitted_group_ids
               and group.group_role == "furniture_group" for member in group.member_refs}
    originals = {item.id: item for item in scope.original_scene.source_objects}
    sources = {item.id: item for item in scene.source_objects}
    geometries = {item.id: item for item in scene.geometries}
    selections = []
    for member in sorted(members):
        binding = resolve_function_substitute(scene, member, "trend")
        if binding["status"] != "accepted" or not binding.get("geometry_choice"):
            raise ValueError(f"missing or stale prepared trend selection for {member}")
        source = originals.get(member)
        if source is None or not source.source_id or source.source_id != sources[member].source_id:
            raise ValueError(f"prepared trend original owner mismatch for {member}")
        target = sources[binding["selected_source"]]
        meshes = tuple(geometries[ref] for ref in binding["selected_geometry"])
        refs = target.provenance.get("exact_selected_representation_refs") or tuple(
            dict.fromkeys(mesh.source_representation_id or mesh.id for mesh in meshes))
        selections.append(SelectedMemberAnalysis(
            member, binding["selected_substitute_id"], meshes, (), (), refs, True,
            source.source_id, binding["geometry_choice"]["representation"]))
    return tuple(selections)


_GROUP_FACT_REUSE: ContextVar[list[tuple[tuple, tuple[GroupLocalTrendFact, ...]]] | None] = ContextVar(
    "local_trend_group_fact_reuse", default=None)


@contextmanager
def _reuse_group_local_trend_facts():
    """Share only this invocation's pure measurements, never caller-supplied facts."""
    # Every package invocation, including a nested one, owns a fresh lifetime.
    # Reset on refusal as well as success so later current-owner gates remeasure.
    token = _GROUP_FACT_REUSE.set([])
    try:
        yield
    finally:
        _GROUP_FACT_REUSE.reset(token)


def _member_height(selection, up, *, source_sha256=None):
    """Measure one original instance once along the common up using all referenced source vertices."""
    if not selection.meshes or any(mesh.units != "m" for mesh in selection.meshes):
        return None
    if any("referenced_extent_m" in part for part in selection.parts):
        # The source reader measures every part along this exact up before
        # display tessellation drops zero-area faces. Combine the outer bounds,
        # not the individual spans, so gaps between parts remain in the height.
        levels = []
        for part in selection.parts:
            if (part.get("source_id") != selection.source_id
                    or part.get("representation_identifier") != selection.representation
                    or (part.get("selected_representation_ref"),) != selection.selected_refs
                    or (source_sha256 is not None and part.get("source_sha256") != source_sha256)
                    or part.get("up") != tuple(up) or not part.get("mesh_fingerprint")):
                return None
            extent = part.get("referenced_extent_m", ())
            if len(extent) != 2 or not all(map(isfinite, extent)) or extent[0] > extent[1]:
                return None
            levels.extend(extent)
        return max(levels) - min(levels)
    values = [fsum(value * direction for value, direction in zip(mesh.vertices[index], up))
              for mesh in selection.meshes for index in (
                  {i for face in mesh.triangle_indices for i in face}
                  if selection.representation == "Body" else range(len(mesh.vertices)))]
    # Exact Analysis meshes have already excluded unreferenced pool vertices and retained
    # coordinates referenced by degenerate faces, which still belong in the physical extent.
    return max(values) - min(values) if values and all(map(isfinite, values)) else None


def _axis_evidence(group, envelope, scene, expected_query, bindings, failures):
    """Read the current official channel only when its complete original members still match."""
    if (not isinstance(envelope, FieldResultEnvelope) or expected_query is None or envelope.query != expected_query
            or envelope.query.plane != scene.context.analysis_plane or envelope.target.get("kind") != "furniture_group"
            or envelope.target["id"] != group.id or envelope.target["identity"] != group.id):
        failures.append({"reason": "missing_or_noncurrent_trend_envelope"})
        return {}, {}
    channels = tuple(channel for channel in (envelope.value or {}).get("channels", ())
                     if channel.channel == "overall_group_axis" and channel.polarity == "descriptive")
    if len(channels) != 1:
        failures.append({"reason": "missing_overall_group_axis"})
        return {}, {}
    channel = channels[0]
    observation = channel.observation or {}
    audit = tuple(observation.get("member_bindings_audit", ()))
    lineage = {"result_identity": envelope.cache_identity["identity"], "channel": channel.channel,
               "content_fingerprint": fingerprint_evidence_dependency(channel),
               "source_ids": channel.source_ids, "member_bindings": audit}
    expected = tuple(bindings[member_id] for member_id in sorted(bindings))
    received = tuple(sorted(audit, key=lambda item: str(item.get("source_object_id"))))
    if len(expected) != len(group.member_refs) or _json_value(expected) != _json_value(received):
        failures.append({"reason": "trend_original_member_bindings_mismatch"})
        return {}, lineage
    axis = dict(observation.get("descriptor", {}))
    if (envelope.raw_status != FieldResultStatus.COMPUTED or channel.status != FieldResultStatus.COMPUTED
            or axis.get("direction_status") != "computed" or not isinstance(axis.get("angle"), (int, float))
            or not isfinite(axis["angle"])):
        failures.append({"reason": "overall_group_axis_unavailable", "descriptor": axis,
                         "envelope_status": envelope.raw_status.value, "channel_status": channel.status.value})
        return {}, lineage
    if axis.get("period_degrees", 180) != 180:
        # R55 measures occupied length along one axis and shares the same
        # A/B coverage. A square frame cannot choose that axis for either step.
        failures.append({"reason": "single_group_axis_required", "descriptor": axis})
        return {}, lineage
    return axis, lineage


def _axis_projection(polygons: list[Any], axis: Mapping[str, Any]) -> tuple[float | None, float | None, float | None]:
    """Measure occupied intervals and envelope along a proven group axis."""
    if not polygons or axis.get("direction_status") != "computed":
        return None, None, None
    angle = axis.get("angle")
    if angle is None:
        return None, None, None
    unit = (cos(radians(float(angle))), sin(radians(float(angle))))
    intervals = []
    for polygon in polygons:
        values = [x * unit[0] + y * unit[1] for x, y in polygon.exterior.coords]
        if values:
            intervals.append((min(values), max(values)))
    if not intervals:
        return None, None, None
    intervals.sort()
    merged = [list(intervals[0])]
    for start, end in intervals[1:]:
        if start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    envelope = merged[-1][1] - merged[0][0]
    occupied = sum(end - start for start, end in merged)
    return occupied, envelope, occupied / envelope if envelope > 0.0 else None


def build_group_local_trend_facts(
    scope: ConfirmedAnalysisScope,
    *,
    trend_envelopes: tuple[FieldResultEnvelope, ...] = (),
    trend_query=None,
    selected_analysis: tuple[SelectedMemberAnalysis, ...] = (),
) -> tuple[GroupLocalTrendFact, ...]:
    """Measure complete admitted groups using current trend envelopes and exact member Analysis selection."""
    if not isinstance(scope, ConfirmedAnalysisScope):
        raise TypeError("local trend facts require a ConfirmedAnalysisScope")
    scene = scope.metric_scene
    if not isinstance(scene, NeutralSceneV2) or scene.context.analysis_length_unit != "m":
        raise ValueError("local trend facts require metric neutral scene coordinates")
    descriptions = {}
    for item in trend_envelopes:
        if not isinstance(item, FieldResultEnvelope):
            raise TypeError("trend_envelopes must contain FieldResultEnvelope records")
        if item.target["id"] in descriptions:
            raise ValueError("duplicate current trend envelope for an original group")
        descriptions[item.target["id"]] = item
    exact = {selection.member_id: selection for selection in selected_analysis}
    if len(exact) != len(selected_analysis):
        raise ValueError("duplicate exact Analysis selection for an original member")
    reuse = _GROUP_FACT_REUSE.get()
    key = None
    if reuse is not None:
        # Reuse only the original frozen input objects held by this invocation.
        # A detached snapshot is independently measured even if Python considers
        # its values equal (for example True and 1 in an evidence audit).
        # The marker separates rosters while their ordering remains irrelevant.
        key = (scope, trend_query, *(descriptions[identity] for identity in sorted(descriptions)),
               None, *(exact[identity] for identity in sorted(exact)))
        for previous, facts in reuse:
            if len(key) == len(previous) and all(item is prior for item, prior in zip(key, previous)):
                return facts
    components_by_geometry = _components(scene)
    meshes_by_geometry = {mesh.id: mesh for mesh in scene.geometries}
    source_by_id = {source.id: source for source in scene.source_objects}
    original_by_id = {source.id: source for source in scope.original_scene.source_objects}
    up = scene.context.analysis_plane.basis[2]
    result = []
    for group in sorted(scene.authored_groups, key=lambda item: item.id):
        if group.id not in scope.admitted_group_ids or group.group_role != "furniture_group":
            continue
        members = tuple(group.member_refs)
        failures, components, heights, bindings, analysis_audits = [], [], {}, {}, {}
        body_complete = bool(members)
        source_ids = {group.id}
        for member_id in members:
            source = source_by_id.get(member_id)
            if source is None:
                failures.append({"member_id": member_id, "reason": "missing_original_member"})
                body_complete = False
                continue
            source_ids.add(source.id)
            if not source.geometry_refs:
                failures.append({"member_id": member_id, "reason": "missing_original_geometry"})
                body_complete = False
            for geometry_ref in source.geometry_refs:
                geometry = meshes_by_geometry.get(geometry_ref)
                projected = components_by_geometry.get(geometry_ref, ())
                if geometry is None or geometry.units != "m" or not projected:
                    failures.append({"member_id": member_id, "geometry_ref": geometry_ref,
                                     "reason": "missing_or_nonmetric_original_geometry"})
                    body_complete = False
                else:
                    components.extend(projected)
                    source_ids.add(geometry_ref)
            binding = resolve_function_substitute(scene, member_id, "trend")
            if binding["status"] != "accepted":
                failures.append({"member_id": member_id, "reason": "trend_member_binding_unavailable", "binding": binding})
                continue
            bindings[member_id] = binding
            target_id = binding["selected_source"]
            target = source_by_id[target_id]
            source_ids.add(target_id)
            uncovered = [reference for reference in target.geometry_refs
                         if reference not in meshes_by_geometry or not components_by_geometry.get(reference)]
            if uncovered:
                failures.extend({"member_id": member_id, "geometry_ref": reference, "reason": "incomplete_bound_trend_geometry"}
                                for reference in uncovered)
                bindings.pop(member_id)
            selection = exact.get(member_id)
            choice = binding.get("geometry_choice")
            if (selection is None or selection.substitute_id != binding["selected_substitute_id"]
                    or selection.representation != (choice["representation"] if choice else "Analysis")):
                bindings.pop(member_id, None)
                failures.append({"member_id": member_id, "reason": "missing_exact_bound_member_analysis"})
                continue
            original = original_by_id.get(member_id)
            if original is None or original.source_id != selection.source_id or source.source_id != selection.source_id:
                bindings.pop(member_id, None)
                failures.append({"member_id": member_id, "reason": "exact_analysis_original_owner_mismatch",
                                 "selected_source_id": selection.source_id,
                                 "original_source_id": original.source_id if original is not None else None})
                continue
            selected_meshes = {mesh.id: mesh for mesh in selection.meshes}
            selected_matches = (set(selected_meshes) == set(target.geometry_refs)
                                and all(meshes_by_geometry.get(reference) == mesh for reference, mesh in selected_meshes.items()))
            if choice:
                # A matching object label alone cannot authorize a representation
                # from another owner or a stale list of selected source items.
                expected_refs = target.provenance.get("exact_selected_representation_refs") or tuple(
                    dict.fromkeys(meshes_by_geometry[ref].source_representation_id or ref
                                  for ref in target.geometry_refs))
                selected_matches = (selected_matches and len(selection.meshes) == len(target.geometry_refs)
                                    and selection.selected_refs == expected_refs)
            if not selection.complete or not selected_matches:
                bindings.pop(member_id, None)
                failures.append({"member_id": member_id, "reason": "incomplete_or_mismatched_exact_trend_meshes"})
            source_ids.add(selection.source_id)
            source_ids.update(selection.selected_refs)
            source_ids.update(item["source_part_ref"] for item in selection.parts if item.get("source_part_ref"))
            failures.extend({**dict(item), "member_id": member_id} for item in selection.failures)
            height = _member_height(selection, up, source_sha256=scene.context.world_coordinate_system.get("source_sha256"))
            analysis_audits[member_id] = {"selected_source_id": selection.source_id,
                                         **({"representation": selection.representation,
                                             "geometry_choice": choice} if choice else {}),
                                         "selected_representation_refs": selection.selected_refs,
                                         "parts": selection.parts, "complete": selection.complete,
                                         "matches_bound_trend_meshes": selected_matches,
                                         "observed_own_height_m": height}
            # Measurements from rejected content stay in that member's source audit.
            if height is None:
                failures.append({"member_id": member_id, "reason": "missing_member_own_height"})
            elif selected_matches:
                heights[member_id] = (height, selection.complete)
        # Reuse the distance package's complete Body union and centroid convention.
        geometry = _group_geometry(GroupProjection(group.id, tuple(components) if body_complete else None,
                                                   members, "computed" if body_complete else "not_available"))
        union = geometry.get("shape")
        if body_complete and union is None:
            failures.append({"reason": "invalid_original_body_union", "detail": geometry.get("explanation")})
        centroid = geometry.get("audit", {}).get("centroid")
        axis, axis_lineage = _axis_evidence(group, descriptions.get(group.id), scene, trend_query, bindings, failures)
        polygons = () if union is None else tuple(union.geoms) if union.geom_type == "MultiPolygon" else (union,)
        occupied, envelope_length, coverage = _axis_projection(polygons, axis)
        complete_heights = bool(members) and len(heights) == len(members) and all(complete for _, complete in heights.values())
        observed = [value for value, _ in heights.values()]
        mean = fsum(observed) / len(observed) if observed else None
        result.append(GroupLocalTrendFact(
            group_id=group.id, member_ids=members,
            status="computed" if not failures and union is not None and axis else "partial" if union is not None or axis else "not_available",
            overall_group_axis=axis, union_centroid=centroid, axis_center=axis.get("center"),
            mean_own_height_m=mean if complete_heights else None,
            maximum_own_height_m=max(observed) if complete_heights else None,
            occupied_length_m=occupied, envelope_length_m=envelope_length, axis_projection_coverage=coverage,
            coverage={"declared_members": len(members), "usable_member_heights": len(heights),
                      "geometry_complete": body_complete and union is not None,
                      "partial_mean_own_height_m": mean, "partial_maximum_own_height_m": max(observed) if observed else None,
                      "mean_is_complete": complete_heights, "member_analysis": analysis_audits,
                      "up": up, "analysis_plane": scene.context.analysis_plane.to_dict(),
                      "centroid_source_ref": geometry.get("audit", {}).get("centroid_source_ref"),
                      "axis_lineage": axis_lineage, "scope_content_fingerprint": scope.content_fingerprint},
            failures=tuple(failures), source_ids=tuple(source_ids)))
    facts = tuple(result)
    if reuse is not None:
        reuse.append((key, facts))
    return facts


__all__ = ["GroupLocalTrendFact", "SelectedMemberAnalysis", "build_group_local_trend_facts",
           "prepared_member_selections"]

