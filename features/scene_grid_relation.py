"""Retain whole-group Grid facts beside canonical centroid displacement edges."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

from .field_core import (
    EvidencePackageChannelReference, EvidencePackageOutput, FieldQuery, _json_value,
    fingerprint_evidence_dependency, serialize_evidence_package_output,
)
from .group_distance import GroupDistanceInput, GroupProjection, _euclidean_pairs_with_geometry

ALGORITHM_VERSION = "scene-grid-relation/1"
SCHEMA_VERSION = "scene-grid-relation/v1"
CHANNEL = "scene_grid_relation"
MEASUREMENT_SCOPE = {"centroid_anchor": True, "full_body_relation": False}


def _source_scope(groups, grid_context):
    """Describe the registered source manifest independently of centroid computation."""
    return {"source_identity": grid_context["source_identity"],
            "analysis_plane": grid_context["analysis_plane"], "query": grid_context["query"],
            "grid_id": grid_context["grid"]["id"],
            "group_members": [{"group_id": group.group_id, "member_ids": sorted(group.source_refs)}
                              for group in sorted(groups, key=lambda item: item.group_id)],
            "algorithm_version": ALGORITHM_VERSION, "schema_version": SCHEMA_VERSION}


def _published_domain(domain_binding):
    """Keep an absent domain explicit for structural-only retained publications."""
    return ({"status": "absent", "purpose": "structural_descriptive"}
            if domain_binding is None else domain_binding)


def _distance_bundle(groups, grid_context):
    """Register the same endpoints for measurement and address-only replay."""
    # Reuse Grid's authenticated source; no occupancy or route facts participate
    # in centroid registration. Unscoped historical sources keep their old IDs.
    source = grid_context["source_identity"]
    return GroupDistanceInput(
        source_identity=source, analysis_plane=grid_context["analysis_plane"],
        domain=None, grid=None, groups=groups, physical_occupancy=None,
        unresolved_source_ids=(), unresolved_supports=None, query=FieldQuery(**_json_value(grid_context["query"])),
        query_context=None, origin_offset=tuple(grid_context.get("origin_offset", (0, 0))),
        dependency_fingerprints={}, publication_scope=source.get("current_scope") if isinstance(source, Mapping) else None,
    )


def _group_lineage(group, references):
    """Bind a node and each of its incident edges to the same original Body and Grid."""
    return {"body_fingerprint": fingerprint_evidence_dependency(group), "source_refs": group.source_refs,
            "grid_channel_refs": references}


def calculate_scene_grid_relation(groups, grid_output, *, grid_context, group_completeness,
                                  domain_binding=None) -> dict:
    """Describe an authenticated Grid handoff without re-estimating its observations.

    Authentication/currentness belongs to the caller or package adapter. Empty
    scope accepts ``grid_output=None`` with the same explicit Grid/source/plane/
    query context; this never manufactures upstream source envelopes.
    """
    groups = tuple(groups)
    if (not isinstance(grid_context, Mapping)
            or any(key not in grid_context for key in ("grid", "axes", "source_identity", "analysis_plane", "query"))):
        raise ValueError("an explicit authenticated Grid/source/plane/query context is required")
    if any(not isinstance(group, GroupProjection) or not isinstance(group.group_id, str)
           or not group.group_id.strip() for group in groups):
        raise ValueError("groups require nonempty GroupProjection identities")
    groups = tuple(sorted(groups, key=lambda group: group.group_id))
    identities = {group.group_id for group in groups}
    if len(identities) != len(groups):
        raise ValueError("group identities cannot be duplicated")
    if (set(group_completeness) != identities
            or any(type(value) is not bool for value in group_completeness.values())):
        raise ValueError("every group's Body completeness must be explicit")
    if groups and not isinstance(grid_output, EvidencePackageOutput):
        raise TypeError("nonempty scope requires the authenticated upstream Grid output")
    if grid_output is not None and not isinstance(grid_output, EvidencePackageOutput):
        raise TypeError("grid_output must be an EvidencePackageOutput or None")
    if domain_binding is not None and not isinstance(domain_binding, Mapping):
        raise TypeError("domain_binding must be an explicit mapping or None")
    channels = {identity: {} for identity in identities}
    references = {identity: [] for identity in identities}
    if grid_output is not None:
        output_identity = grid_output.output_identity
        for output in grid_output.outputs:
            identity = output.target["id"]
            if identity not in identities:
                raise ValueError("upstream Grid output exceeds the declared group scope")
            channels[identity][output.channel] = _json_value(output)
            references[identity].append(EvidencePackageChannelReference(
                grid_output.package_id, output_identity, output.target["identity"], output.channel))
    # Available fragments cannot establish a complete Body-union centroid.
    complete = {group.group_id: group_completeness[group.group_id] and group.status != "partial" for group in groups}
    distance_groups = tuple(group if complete[group.group_id] else replace(
        group, status="not_available", explanation=group.explanation or "complete_group_body_is_not_available")
        for group in groups)
    bundle = _distance_bundle(distance_groups, grid_context)
    # Each node and all its incident edges must report the very same endpoint
    # audit. Keep the original Body for provenance, even on unavailable edges.
    observations, geometries = _euclidean_pairs_with_geometry(bundle)
    nodes, lineage = {}, {}
    for group in groups:
        identity = group.group_id
        geometry = geometries[identity]
        audit = geometry.get("audit")
        anchor = {"status": geometry["status"], "reason": geometry.get("explanation", ""),
                  "centroid_xy": None if audit is None else audit["centroid"], "audit": audit}
        lineage[identity] = _group_lineage(group, references[identity])
        nodes[identity] = {"group_id": identity, "body": _json_value(group),
                           "body_fingerprint": lineage[identity]["body_fingerprint"], "body_complete": complete[identity],
                           "centroid_anchor": anchor, "grid_channels": channels[identity],
                           "grid_channel_refs": references[identity]}
    pairs = []
    for pair in observations:
        first, second = (nodes[identity]["centroid_anchor"] for identity in pair.group_ids)
        endpoints = (first["centroid_xy"], second["centroid_xy"])
        computed = pair.reading["status"] == "computed"
        pairs.append({"pair_id": pair.pair_id, "group_ids": pair.group_ids,
                      "status": pair.reading["status"],
                      "reason": ";".join(anchor["reason"] for anchor in (first, second) if anchor["reason"]),
                      "centroid_endpoints_xy": endpoints,
                      "delta_xy": tuple(endpoints[1][axis] - endpoints[0][axis] for axis in (0, 1)) if computed else None,
                      "distance_m": pair.reading["value"], "units": "m",
                      "measurement_scope": MEASUREMENT_SCOPE, "geometry_audit": pair.geometry_audit,
                      "euclidean_reading": pair.reading,
                      "lineage": {identity: lineage[identity] for identity in pair.group_ids}})
    reference = next((output.observation["reference"] for output in grid_output.outputs
                      if output.channel == "grid_reference"), None) if grid_output is not None else None
    return _json_value({"algorithm_version": ALGORITHM_VERSION, "schema_version": SCHEMA_VERSION,
        "estimand_scope": "structural_descriptive", "measurement_scope": MEASUREMENT_SCOPE,
        "source_scope": _source_scope(groups, grid_context),
        "grid_context": grid_context, "grid_reference": reference,
        "domain_binding": _published_domain(domain_binding),
        "groups": list(nodes.values()), "pairs": pairs,
        "upstream_grid_output": None if grid_output is None else serialize_evidence_package_output(grid_output)})


__all__ = ["ALGORITHM_VERSION", "SCHEMA_VERSION", "CHANNEL", "calculate_scene_grid_relation"]
