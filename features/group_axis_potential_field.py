"""Axis-only potential aggregation for furniture-group trend envelopes."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from contextlib import nullcontext
from dataclasses import dataclass
import json
from pathlib import Path
from math import atan2, cos, degrees, hypot, isfinite, radians, sin
from typing import Any

from .group_field_hierarchy import (
    OUTPUT_FUNCTION_VERSION as HIERARCHY_OUTPUT_FUNCTION_VERSION,
    _require_common_axis_plane,
    build_axis_field_hierarchy,
)

from .field_core import (
    EvidenceChannelReference,
    EvidenceOutputChannel,
    EvidenceOutputProcessor,
    EvidenceOutputScale,
    EvidencePackage,
    EvidencePackageChannelReference,
    EvidencePackageDependency,
    EvidencePackageInput,
    FieldResultEnvelope,
    FieldResultStatus,
    _json_value,
    build_evidence_package_contract,
    evaluate_evidence_package_freshness,
    fingerprint_evidence_dependency,
)
from .package_analysis_context import resolve_package_analysis_context
from .evidence_package_parameters import ParameterSchema, ParameterSnapshot, ParameterSpec
from .evidence_package_storage import (
    adopt_legacy_store_payload,
    legacy_candidate_contract,
    legacy_processed_cache_key,
    load_processed_entry,
    load_processed_bytes,
    load_raw_entry,
    load_raw_bytes,
    load_bound_store_entry,
    reconstruct_legacy_processed_snapshot,
    save_processed_output,
    save_raw_output,
    serialize_processed_output_bytes,
    serialize_raw_output_bytes,
    processed_cache_key,
)
from .cache_paths import CacheAddress, SourceBinding, resolve_sidecar_path
from .cache_store import CacheStore


PACKAGE_ID = "group-axis-potential"
OUTPUT_FUNCTION_ID = "aggregate_group_axis_potential"
OUTPUT_FUNCTION_VERSION = "axis-with-relations-v2"
HIERARCHY_OUTPUT_FUNCTION_ID = "aggregate_group_axis_potential_with_hierarchy"
AGGREGATE_TARGET = {
    "kind": "furniture_group_axis_potential_summary",
    "id": "all_supplied_authored_groups_diagnostic",
    "identity": "furniture_group_axis_potential_summary:all_supplied_authored_groups_diagnostic",
}
RELATION_CHANNELS = (
    "axis_angle_gap",
    "direction_similarity",
    "clarity_similarity",
    "clarity_support",
)
FIELD_CELL_KIND = "furniture_group_axis_field_cell"
FIELD_VIEW_KIND = "furniture_group_axis_field"
FIELD_RECIPE_ID = "source-axis-g-to-k-v1"
FIELD_OUTPUT_SCHEMA = "group-axis-potential-field-output/v1"

GROUP_AXIS_PARAMETER_SCHEMA = ParameterSchema(
    PACKAGE_ID,
    "group-axis-potential/parameters/1",
    (ParameterSpec("distance_modulation_enabled", bool, False),),
)


def build_group_axis_parameter_snapshot(
    *, distance_modulation_enabled: bool, parameter_sources: Mapping[str, str] | None = None,
) -> ParameterSnapshot:
    """Resolve this package's own optional distance-modulation switch."""
    return GROUP_AXIS_PARAMETER_SCHEMA.resolve(
        {"distance_modulation_enabled": distance_modulation_enabled},
        sources=parameter_sources,
    )


@dataclass(frozen=True, slots=True)
class DistanceModulationInput:
    """Declare one explicit processed-distance dependency for the axis diagnostic."""

    dependency: EvidencePackageDependency
    current_processing_identity: str
    compatibility: Mapping[str, Any]
    dependency_graph: Mapping[str, Iterable[str]]

    def __post_init__(self) -> None:
        """Reject incomplete processed bindings before opt-in evaluation."""
        if not isinstance(self.dependency, EvidencePackageDependency):
            raise TypeError("dependency must be an EvidencePackageDependency")
        if self.dependency.package_freshness not in {"fresh", "stale", "unavailable"}:
            raise ValueError("distance dependency freshness must be fresh, stale, or unavailable")
        if any(reference.port != "processed" for reference in self.dependency.channels):
            raise ValueError("distance modulation requires processed channel references")
        if self.dependency.source_output is None or self.dependency.source_processed_output is None:
            raise ValueError("distance modulation requires typed raw and processed outputs")
        if not isinstance(self.current_processing_identity, str) or not self.current_processing_identity.strip():
            raise ValueError("current_processing_identity must be non-empty")
        if not isinstance(self.compatibility, Mapping) or not self.compatibility:
            raise ValueError("compatibility must contain explicit registration facts")
        if not isinstance(self.dependency_graph, Mapping):
            raise TypeError("dependency_graph must be a mapping")


def project_distance_geometry_registration(compatibility: Mapping[str, Any]) -> dict[str, Any]:
    """Select authenticated geometry facts while excluding route-only query/free-space state.

    Named plane coordinates match the independent Euclidean producer's registration
    projection. Human-readable plane names and path sampling never affect centroids.
    """
    if not isinstance(compatibility, Mapping):
        raise TypeError("compatibility must be a geometry registration mapping")
    names = (
        "schema", "axis_source_sha256", "original_source_sha256", "group_ids",
        "axis_member_refs", "distance_member_refs", "axis_plane", "distance_plane",
        "in_plane_origin_delta_m", "coordinate_mapping", "registration_tolerance_m",
        "mutual_body_coverage_count", "geometry_estimands_distinct", "source_registration",
        "distance_geometry_registration",
    )
    facts = {name: _json_value(compatibility[name]) for name in names if name in compatibility}
    plane = facts.get("distance_plane")
    if plane is not None:
        if not isinstance(plane, Mapping):
            raise ValueError("distance_plane must be a mapping or None")
        facts["distance_plane"] = {name: plane[name] for name in (
            "identity", "frame", "frame_id", "basis", "normal", "origin", "revision", "units") if name in plane}
    return facts


def _trend_member_refs(source: FieldResultEnvelope) -> tuple[str, ...]:
    """Bind accepted originals to the published axis, including retained Trend v1."""
    record = _overall_record(source)
    observation = record.observation if record and isinstance(record.observation, Mapping) else {}
    # Old receipts mirror member_bindings. Current Trend mirrors the audit
    # field. A conflicting copy cannot authorize a different set of originals.
    copies = [container[key] for container in (observation, source.provenance)
              for key in ("member_bindings_audit", "member_bindings") if key in container]
    if not copies or any(copy != copies[0] for copy in copies[1:]):
        raise ValueError("missing or conflicting axis member refs")
    bindings = copies[0]
    if not isinstance(bindings, (tuple, list)) or not bindings:
        raise ValueError("axis member refs require the complete Trend binding audit")
    members = []
    for item in bindings:
        member = item.get("original_source_id") if isinstance(item, Mapping) else None
        if (not isinstance(member, str) or not member.strip() or item.get("status") != "accepted"
                or item.get("source_object_id", member) != member):
            raise ValueError("axis member refs require accepted original identities")
        members.append(member)
    if len(set(members)) != len(members):
        raise ValueError("axis member refs cannot contain duplicate originals")
    return tuple(sorted(members))


def _validate_distance_modulation(
    source_envelopes: tuple[FieldResultEnvelope, ...], modulation: DistanceModulationInput,
) -> tuple[EvidencePackageChannelReference, ...]:
    """Bind every declared processed pair to the current axis group and recipe facts."""
    from .group_distance_registration import LEGACY_SCHEMA, uses_shared_registration, validate_registration

    groups = tuple(sorted(str(source.target["id"]) for source in source_envelopes))
    group_set = set(groups)
    raw = modulation.dependency.source_output
    shared = uses_shared_registration(raw)
    semantic = shared or all(item.channel == "euclidean_distance"
                             and item.provenance.get("schema_version") == LEGACY_SCHEMA
                             and "geometry_registration" in item.provenance for item in raw.outputs)
    facts = (project_distance_geometry_registration(modulation.compatibility)
             if semantic else modulation.compatibility)
    if (len(group_set) != len(groups) or tuple(sorted(facts.get("group_ids", ()))) != groups
            or any(source.target["id"] != source.target["identity"] for source in source_envelopes)):
        raise ValueError("distance compatibility group scope differs from axis source scope")
    if facts.get("axis_source_sha256") != facts.get("original_source_sha256"):
        raise ValueError("distance compatibility must bind the original axis source")
    if tuple(facts.get("in_plane_origin_delta_m", ())) != (0.0, 0.0):
        raise ValueError("distance compatibility requires zero in-plane origin shift")
    processed = modulation.dependency.source_processed_output
    expected = tuple(sorted(modulation.dependency.channels, key=lambda item: item.target_identity))
    raw_by_target = {(item.target["identity"], item.channel): item for item in raw.outputs}
    processed_by_target = {(item.target["identity"], item.channel): item for item in processed.outputs}
    raw_sources = {item.target["identity"]: item for item in raw.source_envelopes}
    if (modulation.dependency.package_freshness == "fresh"
            and processed.processing_identity != modulation.current_processing_identity):
        raise ValueError("current processing identity does not match the supplied processed output")
    axis_refs = facts.get("axis_member_refs")
    distance_refs = facts.get("distance_member_refs")
    if not isinstance(axis_refs, Mapping) or not isinstance(distance_refs, Mapping):
        raise ValueError("distance compatibility must bind actual axis and distance member refs")
    if set(axis_refs) != group_set or set(distance_refs) != group_set:
        raise ValueError("member refs must cover exactly the current group scope")
    if shared:
        # Direct package calls can bypass the semantic-port binder. Authenticate
        # the shared roster and plane once, before checking processed references.
        registration = validate_registration(raw)
        if (_json_value(registration) != facts.get("distance_geometry_registration")
                or _json_value(registration["analysis_plane"]) != facts.get("distance_plane")
                or tuple(registration["origin_offset"]) != (0.0, 0.0)):
            raise ValueError("distance geometry registration differs from compatibility binding")
        if ({group: sorted(refs) for group, refs in registration["members"].items()}
                != {group: sorted(refs) for group, refs in distance_refs.items()}):
            raise ValueError("distance member refs differ from compatibility binding")
    for source in source_envelopes:
        group_id = source.target["id"]
        if source.cache_identity["input_fingerprint"] != facts["axis_source_sha256"]:
            raise ValueError("axis source identity differs from compatibility binding")
        axis_plane = _json_value(source.query.plane)
        if axis_plane != facts.get("axis_plane"):
            raise ValueError("axis query plane differs from compatibility binding")
        members = _trend_member_refs(source)
        if members != tuple(sorted(axis_refs[group_id])) or members != tuple(sorted(distance_refs[group_id])):
            raise ValueError("axis member refs differ from compatibility binding")
    if len(expected) != len(groups) * (len(groups) - 1) // 2:
        raise ValueError("distance modulation requires one processed reference per unordered group pair")
    seen_pairs: set[tuple[str, str]] = set()
    for reference in expected:
        if (modulation.dependency.package_freshness == "fresh"
                and reference.processing_identity != modulation.current_processing_identity):
            raise ValueError("processed reference recipe identity is not current")
        raw_channel = raw_by_target.get((reference.target_identity, "euclidean_distance"))
        processed_channel = processed_by_target.get((reference.target_identity, reference.channel))
        if raw_channel is None or processed_channel is None:
            raise ValueError("distance modulation reference address is not published")
        group_ids = tuple(raw_channel.observation.get("group_ids", ())) if isinstance(raw_channel.observation, Mapping) else ()
        if len(group_ids) != 2 or group_ids[0] == group_ids[1] or any(group_id not in group_set for group_id in group_ids):
            raise ValueError("distance modulation reference lacks two valid group identities")
        if semantic and not shared:
            registration = raw_channel.provenance["geometry_registration"]
            if _json_value(registration) != facts.get("distance_geometry_registration"):
                raise ValueError("distance geometry registration differs from compatibility binding")
            projected = project_distance_geometry_registration({
                "distance_plane": raw_channel.provenance.get("analysis_plane")})
            if projected["distance_plane"] != facts.get("distance_plane"):
                raise ValueError("distance projection plane differs from compatibility binding")
        elif not semantic:
            if raw_channel.provenance.get("analysis_plane") != facts.get("distance_plane"):
                raise ValueError("distance projection plane differs from compatibility binding")
            if raw_channel.provenance.get("query_context") != facts.get("distance_query"):
                raise ValueError("distance query differs from compatibility binding")
        source = raw_sources.get(reference.target_identity)
        if source is None:
            raise ValueError("distance source envelope is missing for the referenced pair")
        source_record = next((record for record in source.value["channels"] if record.channel == "group_distance"), None)
        if source_record is None:
            source_record = next((record for record in source.value["channels"]
                                  if isinstance(record.observation, Mapping)
                                  and "geometry_audit" in record.observation), None)
        if semantic and not shared and (source.provenance.get("geometry_registration") != registration
                                        or source_record is None
                                        or source_record.provenance.get("geometry_registration") != registration):
            raise ValueError("distance source registration differs from its selected channel")
        audit_map = source_record.observation.get("geometry_audit", {}) if source_record else {}
        for group_id in group_ids:
            audit = audit_map.get(group_id, {})
            members = tuple(sorted(audit.get("source_refs", ()))) if isinstance(audit, Mapping) else ()
            if not members or members != tuple(sorted(distance_refs.get(group_id, ()))):
                raise ValueError("distance member refs differ from compatibility binding")
        seen_pairs.add(tuple(sorted(group_ids)))
        if (modulation.dependency.package_freshness == "fresh"
                and (processed_channel.status.value != "computed"
                     or not isinstance(processed_channel.observation, (int, float)))):
            raise ValueError("distance modulation processed observations must be computed scalars")
    if len(seen_pairs) != len(groups) * (len(groups) - 1) // 2:
        raise ValueError("distance modulation must cover every unordered group pair")
    return expected


def _overall_record(envelope: FieldResultEnvelope) -> Any | None:
    """Return the admitted overall-group-axis channel record, if present."""
    if envelope.value is None:
        return None
    return next(
        (record for record in envelope.value["channels"] if record.channel == "overall_group_axis"),
        None,
    )


def _axis_observation(envelope: FieldResultEnvelope) -> tuple[dict[str, Any] | None, str | None]:
    """Extract one valid axis observation or an explicit exclusion reason."""
    record = _overall_record(envelope)
    if record is None:
        return None, "missing_overall_group_axis"
    descriptor = record.observation.get("descriptor") if isinstance(record.observation, Mapping) else None
    if not isinstance(descriptor, Mapping):
        return None, "missing_axis_descriptor"
    direction_status = str(descriptor.get("direction_status", "undefined"))
    angle = descriptor.get("angle")
    clarity = descriptor.get("strength")
    if record.status is not FieldResultStatus.COMPUTED:
        return None, f"channel_status_{record.status.value}"
    if direction_status in {"undefined", "degenerate"} or angle is None:
        return None, "undefined_axis" if direction_status == "undefined" else "degenerate_axis"
    if direction_status == "invalid":
        return None, "invalid_axis"
    # An orthogonal frame cannot select one of its equivalent directions for
    # the 180-degree resultant or for a source-axis anchor.
    if descriptor.get("period_degrees") == 90:
        return None, "orthogonal_frame_only"
    if isinstance(angle, bool) or not isinstance(angle, (int, float)) or not isfinite(float(angle)):
        return None, "invalid_axis_angle"
    # PCA anisotropy is a bounded clarity measure; reject out-of-range input rather than clamping it.
    if isinstance(clarity, bool) or not isinstance(clarity, (int, float)) or not isfinite(float(clarity)) or not 0.0 <= float(clarity) <= 1.0:
        return None, "invalid_clarity"
    return {
        "group_id": envelope.target["id"],
        "angle": float(angle) % 180.0,
        "clarity": float(clarity),
        "direction_status": direction_status,
        "source_ids": tuple(record.source_ids),
        "result_identity": envelope.cache_identity["identity"],
    }, None


def _lineage(envelopes: tuple[FieldResultEnvelope, ...]) -> tuple[EvidenceChannelReference, ...]:
    """Reference every source envelope's overall axis channel for traceability."""
    return tuple(
        EvidenceChannelReference.from_envelope(envelope, "overall_group_axis")
        for envelope in envelopes
        if "overall_group_axis" in envelope.channel_set
    )


def _axis_reference(envelope: FieldResultEnvelope) -> EvidenceChannelReference:
    """Return the source reference used by every axis-field derivation."""
    return EvidenceChannelReference.from_envelope(envelope, "overall_group_axis")


def _field_id(anchor: FieldResultEnvelope) -> str:
    """Build a stable source-axis field identity without timestamps or revisions."""
    query_fingerprint = anchor.cache_identity["query_fingerprint"]
    return f"{PACKAGE_ID}:{FIELD_RECIPE_ID}:{query_fingerprint}:{anchor.target['identity']}"


def _cell_target(field_id: str, group_id: str) -> dict[str, str]:
    """Return the stable target identity for one group-to-field support cell."""
    identity = f"{field_id}:group:{group_id}"
    return {"kind": FIELD_CELL_KIND, "id": identity, "identity": identity}


def _field_target(field_id: str) -> dict[str, str]:
    """Return the stable target identity for one anchored field view."""
    return {"kind": FIELD_VIEW_KIND, "id": field_id, "identity": field_id}


def _field_provenance() -> dict[str, Any]:
    """Declare the source-axis support formula and its non-probabilistic meaning."""
    return {
        "method": "source_axis_g_to_k_support",
        "formula": "axis_field_support=group_clarity*cos^2(min_undirected_axis_delta)",
        "axis_convention": "undirected_mod_180",
        "support_semantics": "non_probability_reference_conditioned_support",
        "algorithm_version": OUTPUT_FUNCTION_VERSION,
        "schema_version": FIELD_OUTPUT_SCHEMA,
    }


def _soft_view_result(cells: Iterable[Mapping[str, Any]]) -> tuple[dict[str, Any], FieldResultStatus, str]:
    """Describe one support-weighted undirected view without reweighting clarity."""
    cells = tuple(cells)
    valid_cells = tuple(item for item in cells if item.get("status") == FieldResultStatus.COMPUTED.value)
    total_support = sum(float(item["axis_field_support"]) for item in valid_cells)
    positive_cells = tuple(item for item in valid_cells if float(item["axis_field_support"]) > 0.0)
    rx = sum(float(item["axis_field_support"]) * cos(radians(2.0 * float(item["group_axis_angle"]))) for item in valid_cells)
    ry = sum(float(item["axis_field_support"]) * sin(radians(2.0 * float(item["group_axis_angle"]))) for item in valid_cells)
    norm = hypot(rx, ry)
    coherence = norm / total_support if total_support > 0.0 else None
    direction = None if total_support == 0.0 or (coherence is not None and coherence <= 1e-12) else degrees(0.5 * atan2(ry, rx)) % 180.0
    if direction is not None and abs(direction - 180.0) <= 1e-12:
        direction = 0.0
    if direction is None and total_support == 0.0:
        status, explanation = FieldResultStatus.NOT_AVAILABLE, "No positive support is available for a view direction."
    elif direction is None:
        status, explanation = FieldResultStatus.AMBIGUOUS, "Weighted undirected directions cancel within numeric tolerance."
    else:
        status, explanation = FieldResultStatus.COMPUTED, ""
    self_cell = next((item for item in valid_cells if item.get("self_reference")), None)
    self_weight = float(self_cell["axis_field_support"]) if self_cell is not None else None
    # A zero-clarity anchor can leave a different group as the sole contributor.
    anchor_only = direction is not None and len(positive_cells) == 1 and positive_cells[0] is self_cell
    observation = {
        "direction": direction,
        "direction_status": "anchor_only" if anchor_only else status.value,
        "direction_coherence": coherence,
        "total_support": total_support,
        "valid_count": len(valid_cells),
        "expected_count": len(cells),
        "coverage": len(valid_cells) / len(cells) if cells else 0.0,
        "positive_weight_count": len(positive_cells),
        "self_included": self_cell is not None,
        "self_weight": self_weight,
        "self_weight_fraction": self_weight / total_support if self_weight is not None and total_support > 0.0 else None,
    }
    return observation, status, explanation


def _source_axis_field_outputs(
    source_envelopes: tuple[FieldResultEnvelope, ...],
) -> tuple[EvidenceOutputChannel, ...]:
    """Emit complete source-axis fields, profiles, and read-only view directions."""
    endpoint_by_group = {
        envelope.target["identity"]: _axis_observation(envelope)
        for envelope in source_envelopes
    }
    valid_anchors = tuple(
        envelope
        for envelope in source_envelopes
        if endpoint_by_group[envelope.target["identity"]][0] is not None
    )
    outputs: list[EvidenceOutputChannel] = []
    provenance = _field_provenance()
    if not valid_anchors:
        excluded = tuple(
            {
                "group_id": envelope.target["identity"],
                "reason": endpoint_by_group[envelope.target["identity"]][1] or "axis_unavailable",
            }
            for envelope in source_envelopes
        )
        outputs.append(
            EvidenceOutputChannel(
                target=AGGREGATE_TARGET,
                channel="source_axis_scope_diagnostics",
                observation={
                    "scope_group_count": len(source_envelopes),
                    "valid_anchor_count": 0,
                    "excluded": excluded,
                    "status": FieldResultStatus.NOT_AVAILABLE.value,
                },
                status=FieldResultStatus.NOT_AVAILABLE,
                scale=EvidenceOutputScale(
                    meaning="Availability diagnostic for source-axis reference views over the supplied scope",
                    units="count",
                ),
                derived_from=tuple(_axis_reference(envelope) for envelope in source_envelopes),
                source_ids=tuple(sorted({source_id for envelope in source_envelopes for source_id in envelope.source_ids})),
                provenance=provenance,
                explanation="No usable overall_group_axis anchor is available in the non-empty source scope.",
            )
        )
    for anchor in valid_anchors:
        anchor_observation, _ = endpoint_by_group[anchor.target["identity"]]
        assert anchor_observation is not None
        anchor_group_id = anchor.target["identity"]
        field_id = _field_id(anchor)
        field_target = _field_target(field_id)
        anchor_reference = _axis_reference(anchor)
        cell_values: list[dict[str, Any]] = []
        for target in source_envelopes:
            target_group_id = target.target["identity"]
            target_observation, target_reason = endpoint_by_group[target_group_id]
            lineage = (anchor_reference,) if target is anchor else (anchor_reference, _axis_reference(target))
            source_ids = tuple(sorted(set(anchor.source_ids) | set(target.source_ids)))
            if target_observation is None:
                status = FieldResultStatus.NOT_AVAILABLE
                reason = target_reason or "target_axis_unavailable"
                cell = {
                    "field_id": field_id,
                    "anchor_group_id": anchor_group_id,
                    "target_group_id": target_group_id,
                    "anchor_axis_angle": anchor_observation["angle"],
                    "anchor_clarity": anchor_observation["clarity"],
                    "group_axis_angle": None,
                    "group_clarity": None,
                    "delta": None,
                    "direction_alignment": None,
                    "axis_field_support": None,
                    "self_reference": target is anchor,
                    "excluded_from_nonself_profile": target is anchor,
                    "status": status.value,
                    "reason": reason,
                }
            else:
                delta = axis_angle_gap(float(target_observation["angle"]), float(anchor_observation["angle"]))
                alignment = _direction_alignment(delta)
                support = float(target_observation["clarity"]) * alignment
                status = FieldResultStatus.COMPUTED
                cell = {
                    "field_id": field_id,
                    "anchor_group_id": anchor_group_id,
                    "target_group_id": target_group_id,
                    "anchor_axis_angle": anchor_observation["angle"],
                    "anchor_clarity": anchor_observation["clarity"],
                    "group_axis_angle": target_observation["angle"],
                    "group_clarity": target_observation["clarity"],
                    "delta": delta,
                    "direction_alignment": alignment,
                    "axis_field_support": support,
                    "self_reference": target is anchor,
                    "excluded_from_nonself_profile": target is anchor,
                    "status": status.value,
                    "reason": None,
                }
            cell_values.append(cell)
            outputs.append(
                EvidenceOutputChannel(
                    target=_cell_target(field_id, target_group_id),
                    channel="axis_field_support",
                    observation=cell,
                    status=status,
                    scale=EvidenceOutputScale(
                        meaning="Reference-conditioned support of one furniture group for one anchored axis field",
                        units="unitless",
                        normalization_method="group_clarity*cos^2(undirected_axis_delta)",
                        value_range=(0.0, 1.0),
                        endpoint_meanings=("no directional support", "full directional support"),
                    ),
                    derived_from=lineage,
                    source_ids=source_ids,
                    provenance=provenance,
                    explanation="Target overall_group_axis is unavailable or invalid." if status is not FieldResultStatus.COMPUTED else "",
                )
            )

        non_self = [item for item in cell_values if not item["self_reference"]]
        valid_non_self = [item for item in non_self if item["status"] == FieldResultStatus.COMPUTED]
        expected = len(non_self)
        valid_count = len(valid_non_self)
        profile_status = (
            FieldResultStatus.NOT_AVAILABLE
            if expected == 0 or valid_count == 0
            else FieldResultStatus.COMPUTED
            if valid_count == expected
            else FieldResultStatus.PARTIAL
        )
        profile = {
            "field_id": field_id,
            "anchor_group_id": anchor_group_id,
            "anchor_axis_angle": anchor_observation["angle"],
            "anchor_clarity": anchor_observation["clarity"],
            "value": sum(item["axis_field_support"] for item in valid_non_self) / valid_count if valid_count else None,
            "valid_count": valid_count,
            "expected_count": expected,
            "coverage": valid_count / expected if expected else None,
            "self_excluded": True,
            "status": profile_status.value,
        }
        outputs.append(
            EvidenceOutputChannel(
                target=field_target,
                channel="non_self_profile",
                observation=profile,
                status=profile_status,
                scale=EvidenceOutputScale(
                    meaning="Arithmetic mean of known non-self group support values",
                    units="unitless",
                    normalization_method="sum(valid_non_self_support)/N_valid_non_self",
                    value_range=(0.0, 1.0),
                    endpoint_meanings=("no support", "full support"),
                ),
                derived_from=tuple(_axis_reference(item) for item in source_envelopes),
                source_ids=tuple(sorted({source_id for item in source_envelopes for source_id in item.source_ids})),
                provenance=provenance,
                explanation="No non-self support value is available." if profile_status is not FieldResultStatus.COMPUTED else "",
            )
        )

        direction_values, direction_status, explanation = _soft_view_result(cell_values)
        direction_observation = {
            "field_id": field_id,
            "anchor_group_id": anchor_group_id,
            **direction_values,
        }
        outputs.append(
            EvidenceOutputChannel(
                target=field_target,
                channel="soft_view_direction",
                observation=direction_observation,
                status=direction_status,
                scale=EvidenceOutputScale(
                    meaning="Read-only support-weighted undirected direction description for one anchored field view",
                    units="degrees_mod_180",
                    normalization_method="arg(sum(support*exp(i*2*theta)))/2; coherence=|Q|/sum(support)",
                ),
                derived_from=tuple(_axis_reference(item) for item in source_envelopes),
                source_ids=tuple(sorted({source_id for item in source_envelopes for source_id in item.source_ids})),
                provenance=provenance,
                explanation=explanation,
            )
        )
    return tuple(outputs)


def _relation_endpoint(envelope: FieldResultEnvelope) -> dict[str, Any]:
    """Extract endpoint values and provenance for pairwise relation output."""
    record = _overall_record(envelope)
    descriptor = record.observation.get("descriptor", {}) if record and isinstance(record.observation, Mapping) else {}
    return {
        "group_id": envelope.target["id"],
        "angle": descriptor.get("angle"),
        "clarity": descriptor.get("strength"),
        "axis_status": record.status.value if record else "not_available",
        "direction_status": descriptor.get("direction_status"),
        **({"period_degrees": descriptor["period_degrees"]} if "period_degrees" in descriptor else {}),
        "source_ids": tuple(record.source_ids) if record else tuple(envelope.source_ids),
        "source_cache_identity": dict(envelope.cache_identity),
        "source_channel": "overall_group_axis",
    }


def _relation_scale(channel: str) -> EvidenceOutputScale:
    """Declare the reviewed scale for one pairwise relation channel."""
    if channel == "axis_angle_gap":
        return EvidenceOutputScale(
            meaning="Minimum undirected angle gap between endpoint group axes",
            units="degrees_mod_180",
            normalization_method="min(abs(theta_a-theta_b) mod 180, 180-gap)",
            value_range=(0.0, 90.0),
            endpoint_meanings=("parallel", "perpendicular"),
        )
    meanings = {
        "direction_similarity": "Cosine-squared similarity of the undirected endpoint axes",
        "clarity_similarity": "Similarity of endpoint axis clarity values",
        "clarity_support": "Minimum clarity shared by the two endpoint axes",
    }
    return EvidenceOutputScale(
        meaning=meanings[channel],
        units="unitless",
        normalization_method={
            "direction_similarity": "cos^2(axis_angle_gap)",
            "clarity_similarity": "1-abs(clarity_a-clarity_b)",
            "clarity_support": "min(clarity_a,clarity_b)",
        }[channel],
        value_range=(0.0, 1.0),
        endpoint_meanings=("none", "complete"),
    )


def _relation_outputs(source_envelopes: tuple[FieldResultEnvelope, ...]) -> tuple[EvidenceOutputChannel, ...]:
    """Create additive pair outputs while keeping the global resultant separate."""
    endpoint_map = {
        envelope.target["id"]: _relation_endpoint(envelope)
        for envelope in source_envelopes
    }
    records = build_axis_relation_records(endpoint_map)
    by_id = {envelope.target["id"]: envelope for envelope in source_envelopes}
    outputs: list[EvidenceOutputChannel] = []
    provenance = {
        "method": "independent_undirected_group_axis_relation_channels",
        "formulae": {
            "axis_angle_gap": "minimum undirected gap modulo 180 degrees",
            "direction_similarity": "cos^2(axis_angle_gap)",
            "clarity_similarity": "1-abs(clarity_a-clarity_b)",
            "clarity_support": "min(clarity_a,clarity_b)",
        },
        "relation_address_only": True,
        "combined_relation_emitted": False,
        "global_resultant_vote": False,
        "algorithm_version": OUTPUT_FUNCTION_VERSION,
        "schema_version": "group-axis-relation-output/v1",
    }
    for record in records:
        group_a, group_b = record["group_a"], record["group_b"]
        envelope_a, envelope_b = by_id[group_a], by_id[group_b]
        target = {
            "kind": "furniture_group_pair",
            "id": record["pair_id"],
            "identity": record["pair_id"],
        }
        lineage = (
            EvidenceChannelReference.from_envelope(envelope_a, "overall_group_axis"),
            EvidenceChannelReference.from_envelope(envelope_b, "overall_group_axis"),
        )
        source_ids = tuple(sorted(set(record["endpoint_a"]["source_ids"]) | set(record["endpoint_b"]["source_ids"])))
        for channel in RELATION_CHANNELS:
            reading = record["channels"][channel]
            status = FieldResultStatus(reading["status"])
            outputs.append(
                EvidenceOutputChannel(
                    target=target,
                    channel=channel,
                    observation={
                        "pair_id": record["pair_id"],
                        "group_a": group_a,
                        "group_b": group_b,
                        "value": reading["value"],
                        "status": reading["status"],
                        "reason": reading["reason"],
                        "endpoint_a": record["endpoint_a"],
                        "endpoint_b": record["endpoint_b"],
                    },
                    status=status,
                    scale=_relation_scale(channel),
                    derived_from=lineage,
                    source_ids=source_ids,
                    provenance=provenance,
                    explanation=(
                        "One or both endpoint values are unavailable or invalid."
                        if status is not FieldResultStatus.COMPUTED
                        else ""
                    ),
                )
            )
    return tuple(outputs)


def _scale(meaning: str, *, units: str | None = None, normalization: str | None = None, bounded: bool = False) -> EvidenceOutputScale:
    """Declare the interpretation of one derived axis-potential channel."""
    if bounded:
        return EvidenceOutputScale(
            meaning=meaning,
            units=units,
            normalization_method=normalization,
            value_range=(0.0, 1.0),
            endpoint_meanings=("none", "complete"),
        )
    return EvidenceOutputScale(meaning=meaning, units=units, normalization_method=normalization)


def axis_angle_gap(angle_a: float, angle_b: float) -> float:
    """Return the minimum angular gap for undirected axes modulo 180 degrees."""
    difference = abs(float(angle_a) - float(angle_b)) % 180.0
    return min(difference, 180.0 - difference)


def _direction_alignment(delta_degrees: float) -> float:
    """Keep near-orthogonal support while excluding the cosine residual at exactly 90 degrees."""
    return 0.0 if delta_degrees == 90.0 else cos(radians(delta_degrees)) ** 2


def _valid_relation_number(value: Any, low: float, high: float) -> bool:
    """Return whether a relation endpoint contains a finite value in range."""
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and isfinite(float(value))
        and low <= float(value) <= high
    )


def build_axis_relation_records(
    observations: Mapping[str, Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Build every unordered pair's independent axis and clarity readings."""
    group_ids = sorted(observations)
    records: list[dict[str, Any]] = []
    for index, group_a in enumerate(group_ids):
        source_a = observations[group_a]
        for group_b in group_ids[index + 1 :]:
            source_b = observations[group_b]
            angle_endpoints_valid = all(
                item.get("axis_status") == "computed"
                and item.get("direction_status") == "computed"
                and item.get("period_degrees") != 90
                and _valid_relation_number(item.get("angle"), 0.0, 180.0)
                for item in (source_a, source_b)
            )
            if angle_endpoints_valid:
                gap = axis_angle_gap(float(source_a["angle"]), float(source_b["angle"]))
                angle_status, angle_reason = "computed", None
            else:
                gap = None
                angle_status, angle_reason = "not_available", "one_or_both_endpoint_axes_not_computed"

            clarity_endpoints_valid = all(
                _valid_relation_number(item.get("clarity"), 0.0, 1.0)
                for item in (source_a, source_b)
            )
            if clarity_endpoints_valid:
                clarity_status, clarity_reason = "computed", None
                clarity_similarity = 1.0 - abs(float(source_a["clarity"]) - float(source_b["clarity"]))
                clarity_support = min(float(source_a["clarity"]), float(source_b["clarity"]))
            else:
                clarity_status, clarity_reason = "not_available", "one_or_both_endpoint_values_unavailable_or_invalid"
                clarity_similarity = clarity_support = None

            pair_id = json.dumps([group_a, group_b], ensure_ascii=False, separators=(",", ":"))
            records.append(
                {
                    "pair_id": pair_id,
                    "group_a": group_a,
                    "group_b": group_b,
                    "endpoint_a": dict(source_a),
                    "endpoint_b": dict(source_b),
                    "channels": {
                        "axis_angle_gap": {
                            "status": angle_status,
                            "value": gap,
                            "unit": "degrees",
                            "range": [0.0, 90.0],
                            "reason": angle_reason,
                        },
                        "direction_similarity": {
                            "status": angle_status,
                            "value": _direction_alignment(gap) if gap is not None else None,
                            "range": [0.0, 1.0],
                            "reason": angle_reason,
                        },
                        "clarity_similarity": {
                            "status": clarity_status,
                            "value": clarity_similarity,
                            "range": [0.0, 1.0],
                            "reason": clarity_reason,
                        },
                        "clarity_support": {
                            "status": clarity_status,
                            "value": clarity_support,
                            "range": [0.0, 1.0],
                            "reason": clarity_reason,
                        },
                    },
                }
            )
    return records


def aggregate_axis_observations(observations: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Apply the clarity-weighted undirected-axis operator to scalar observations.

    This mathematical boundary intentionally carries no IFC, geometry, or source
    identity; package integration adds those facts from real evidence envelopes.
    """
    valid: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    for item in observations:
        if not isinstance(item, Mapping):
            raise TypeError("axis observations must be mappings")
        group_id = str(item.get("group_id", ""))
        angle = item.get("angle")
        clarity = item.get("clarity")
        status = str(item.get("status", "computed"))
        direction_status = str(item.get("direction_status", "computed"))
        reason = None
        if status != "computed":
            reason = f"channel_status_{status}"
        elif direction_status in {"undefined", "degenerate"} or angle is None:
            reason = "undefined_axis" if direction_status == "undefined" else "degenerate_axis"
        elif direction_status == "invalid":
            reason = "invalid_axis"
        elif item.get("period_degrees") == 90:
            reason = "orthogonal_frame_only"
        elif isinstance(angle, bool) or not isinstance(angle, (int, float)) or not isfinite(float(angle)):
            reason = "invalid_axis_angle"
        elif isinstance(clarity, bool) or not isinstance(clarity, (int, float)) or not isfinite(float(clarity)) or not 0.0 <= float(clarity) <= 1.0:
            reason = "invalid_clarity"
        if reason is not None:
            excluded.append({"group_id": group_id, "reason": reason, "status": status, "direction_status": direction_status, "angle": angle, "clarity": clarity})
            continue
        valid.append({"group_id": group_id, "angle": float(angle) % 180.0, "clarity": float(clarity), "direction_status": direction_status})
    count = len(valid)
    total = count + len(excluded)
    epsilon = 1e-12
    sum_clarity = sum(item["clarity"] for item in valid)
    positive_count = sum(1 for item in valid if item["clarity"] > 0.0)
    rx = sum(item["clarity"] * cos(radians(2.0 * item["angle"])) for item in valid)
    ry = sum(item["clarity"] * sin(radians(2.0 * item["angle"])) for item in valid)
    resultant = hypot(rx, ry)
    relative_resultant = resultant / sum_clarity if sum_clarity > 0.0 else 0.0
    angle = None if count == 0 or sum_clarity == 0.0 or (relative_resultant <= epsilon) else degrees(0.5 * atan2(ry, rx)) % 180.0
    if angle is not None and abs(angle - 180.0) <= epsilon:
        angle = 0.0
    coherence = resultant / sum_clarity if positive_count >= 2 else None
    support = resultant / count if count else None
    return {
        "angle": angle,
        "aggregate_status": "not_available" if count == 0 else "not_evaluated" if sum_clarity == 0.0 else "computed" if angle is not None else "ambiguous",
        "direction_coherence": coherence,
        "direction_coherence_status": "computed" if coherence is not None else "not_available" if count == 0 else "not_evaluated",
        "clarity_weighted_directional_support": support,
        "support_status": "computed" if count else "not_available",
        "valid": tuple(valid),
        "excluded": tuple(excluded),
        "valid_axis_count": count,
        "total_group_count": total,
        "sum_clarity": sum_clarity,
        "resultant_norm": resultant,
        "positive_clarity_count": positive_count,
        "consensus_status": "no-valid-axis" if count == 0 else "singleton/insufficient-consensus" if count == 1 else "multi-axis",
    }


def aggregate_group_axis_potential_outputs(
    source_envelopes: tuple[FieldResultEnvelope, ...],
) -> tuple[EvidenceOutputChannel, ...]:
    """Aggregate valid overall-group axes with clarity-weighted undirected vectors."""
    if not source_envelopes:
        raise ValueError("source_envelopes must not be empty")
    _require_common_axis_plane(source_envelopes)
    observations: list[dict[str, Any]] = []
    excluded_details: dict[str, dict[str, Any]] = {}
    for envelope in source_envelopes:
        observation, reason = _axis_observation(envelope)
        if observation is None:
            record = _overall_record(envelope)
            descriptor = record.observation.get("descriptor", {}) if record and isinstance(record.observation, Mapping) else {}
            excluded_details[str(envelope.target["id"])] = {
                "group_id": envelope.target["id"],
                "reason": reason,
                "status": record.status.value if record else "not_available",
                "direction_status": descriptor.get("direction_status"),
                **({"period_degrees": descriptor["period_degrees"]} if "period_degrees" in descriptor else {}),
                "angle": descriptor.get("angle"),
                "clarity": descriptor.get("strength"),
                "source_ids": tuple(record.source_ids) if record else (),
            }
        else:
            observations.append(observation)
    aggregate = aggregate_axis_observations(observations + list(excluded_details.values()))
    valid = aggregate["valid"]
    excluded = tuple(excluded_details.get(str(item["group_id"]), item) for item in aggregate["excluded"])
    total = aggregate["total_group_count"]
    count = aggregate["valid_axis_count"]
    sum_clarity = aggregate["sum_clarity"]
    resultant = aggregate["resultant_norm"]
    aggregate_angle = aggregate["angle"]
    aggregate_status = FieldResultStatus(aggregate["aggregate_status"])
    coherence_value = aggregate["direction_coherence"]
    coherence_status = FieldResultStatus(aggregate["direction_coherence_status"])
    support_value = aggregate["clarity_weighted_directional_support"]
    support_status = FieldResultStatus(aggregate["support_status"])
    consensus = aggregate["consensus_status"]
    per_group = tuple({**item, "source_ids": next((observation["source_ids"] for observation in observations if observation["group_id"] == item["group_id"]), ())} for item in valid)
    lineage = _lineage(source_envelopes)
    source_ids = tuple(sorted({source_id for envelope in source_envelopes for source_id in envelope.source_ids}))
    common = {
        "scope_status": "diagnostic_only",
        "scope": "all currently supplied authored furniture groups; no membership or candidate is inferred",
        "valid_axis_count": count,
        "total_group_count": total,
        "sum_clarity": sum_clarity,
        "resultant_norm": resultant,
        "per_group": per_group,
        "excluded": tuple(excluded),
        "consensus_status": consensus,
    }
    provenance = {
        "method": "clarity_weighted_undirected_axis_resultant",
        "formula": "R=sum(c_i*(cos(2*theta_i),sin(2*theta_i)))",
        "axis_source": "overall_group_axis",
        "excluded_inputs_do_not_contribute": True,
        "area_weighting": False,
        "algorithm_version": OUTPUT_FUNCTION_VERSION,
        "schema_version": "group-axis-potential-output/v1",
    }
    outputs = [
        EvidenceOutputChannel(
            target=AGGREGATE_TARGET,
            channel="aggregate_direction",
            observation={**common, "angle": aggregate_angle, "axis_convention": "undirected_mod_180"},
            status=aggregate_status,
            scale=_scale("Clarity-weighted aggregate undirected axis direction", units="degrees_mod_180"),
            derived_from=lineage,
            source_ids=source_ids,
            provenance=provenance,
            explanation="No valid axis is available." if count == 0 else "Valid axes have zero total clarity, so direction support was not evaluated." if aggregate["sum_clarity"] == 0.0 else "Resultant cancels to an ambiguous direction." if aggregate_angle is None else "",
        ),
        EvidenceOutputChannel(
            target=AGGREGATE_TARGET,
            channel="direction_coherence",
            observation={**common, "value": coherence_value},
            status=coherence_status,
            scale=_scale("Clarity-weighted undirected direction coherence", units="unitless", normalization="|R|/sum(c_i)", bounded=True),
            derived_from=lineage,
            source_ids=source_ids,
            provenance=provenance,
            explanation="No valid axis is available." if count == 0 else "Fewer than two positive-clarity axes are available for between-group coherence.",
        ),
        EvidenceOutputChannel(
            target=AGGREGATE_TARGET,
            channel="resultant_strength",
            observation={**common, "value": support_value, "alias": "clarity_weighted_directional_support", "interpretation": "directional evidence per valid computed axis; not physical force or temporal stability"},
            status=support_status,
            scale=_scale("Clarity-weighted directional support per valid axis", units="clarity_units", normalization="|R|/N_valid"),
            derived_from=lineage,
            source_ids=source_ids,
            provenance=provenance,
            explanation="No valid axis is available." if count == 0 else "",
        ),
        EvidenceOutputChannel(
            target=AGGREGATE_TARGET,
            channel="coverage",
            observation={
                "valid_axis_count": count,
                "total_group_count": total,
                "coverage": count / total,
                "excluded_axis_count": len(excluded),
                "excluded_group_ids": tuple(item["group_id"] for item in excluded),
            },
            status=FieldResultStatus.COMPUTED,
            scale=_scale("Fraction of source furniture groups with a valid overall axis", units="fraction", normalization="N_valid/N_total", bounded=True),
            derived_from=lineage,
            source_ids=source_ids,
            provenance=provenance,
        ),
        EvidenceOutputChannel(
            target=AGGREGATE_TARGET,
            channel="excluded_axis_diagnostics",
            observation={"excluded": tuple(excluded), "excluded_axis_count": len(excluded)},
            status=FieldResultStatus.COMPUTED,
            scale=_scale("Excluded-axis status and reason inventory"),
            derived_from=lineage,
            source_ids=source_ids,
            provenance=provenance,
        ),
    ]
    source_axis_outputs = _source_axis_field_outputs(source_envelopes)
    return tuple(outputs) + _relation_outputs(source_envelopes) + source_axis_outputs


def _distance_modulated_outputs(
    context: EvidencePackageInput,
    modulation: DistanceModulationInput,
    legacy_outputs: tuple[EvidenceOutputChannel, ...],
) -> tuple[EvidenceOutputChannel, ...]:
    """Append distance-conditioned support while preserving every legacy output."""
    references = _validate_distance_modulation(context.source_envelopes, modulation)
    raw = modulation.dependency.source_output
    processed = modulation.dependency.source_processed_output
    raw_by_target = {(item.target["identity"], item.channel): item for item in raw.outputs}
    processed_by_target = {(item.target["identity"], item.channel): item for item in processed.outputs}
    resolved_by_ref = {item.ref: item for item in context.resolved_dependencies}
    pair_values: dict[tuple[str, str], tuple[EvidencePackageChannelReference, float, EvidenceOutputChannel]] = {}
    for reference in references:
        raw_channel = raw_by_target[(reference.target_identity, "euclidean_distance")]
        processed_channel = processed_by_target[(reference.target_identity, reference.channel)]
        group_ids = tuple(raw_channel.observation["group_ids"])
        pair_values[tuple(sorted(group_ids))] = (reference, float(processed_channel.observation), processed_channel)
    output: list[EvidenceOutputChannel] = []
    for axis in legacy_outputs:
        no_anchors = axis.channel == "source_axis_scope_diagnostics"
        if not no_anchors and (axis.channel != "axis_field_support" or axis.target["kind"] != FIELD_CELL_KIND):
            continue
        observation = axis.observation if isinstance(axis.observation, Mapping) else {}
        anchor = str(observation.get("anchor_group_id", ""))
        target = str(observation.get("target_group_id", ""))
        self_reference = bool(observation.get("self_reference"))
        derived = tuple(axis.derived_from)
        if self_reference or no_anchors:
            # Neither a self-cell nor a scope without anchors has a distance
            # pair to weight. Keep the pure source's address and explanation.
            output.append(EvidenceOutputChannel(
                target=axis.target, channel="distance_modulated_axis_support", observation=None,
                status=FieldResultStatus.NOT_AVAILABLE,
                scale=EvidenceOutputScale(
                    meaning="Distance-conditioned source-axis support diagnostic", units="unitless",
                    normalization_method="M_d=S*processed_Euclidean_proximity", value_range=(0.0, 1.0),
                    endpoint_meanings=("no combined support", "full combined support"),
                ), derived_from=derived, source_ids=axis.source_ids,
                provenance={**axis.provenance, "method": "distance_modulated_axis_support",
                            "algorithm_version": "distance-modulated-axis-support/1"},
                explanation=axis.explanation if no_anchors else "distance_self_not_applicable",
            ))
            continue
        pair = pair_values.get(tuple(sorted((anchor, target))))
        if pair is None:
            raise ValueError("distance modulation has no exact processed reference for a nonself axis cell")
        reference, proximity, processed_channel = pair
        support = observation.get("axis_field_support")
        resolved = resolved_by_ref[reference]
        if resolved.channel is None:
            status = resolved.effective_status
            value = None
            explanation = resolved.explanation
        elif axis.status is not FieldResultStatus.COMPUTED or not isinstance(support, (int, float)):
            status = axis.status
            value = None
            explanation = observation.get("reason") or "axis support is unavailable"
        else:
            status = processed_channel.status
            value = float(support) * proximity if status is FieldResultStatus.COMPUTED else None
            explanation = "" if value is not None else "distance proximity is unavailable"
        output.append(EvidenceOutputChannel(
            target=axis.target, channel="distance_modulated_axis_support", observation=value,
            status=status,
            scale=EvidenceOutputScale(
                meaning="Distance-conditioned source-axis support diagnostic", units="unitless",
                normalization_method="M_d(g,k)=S(g,k)*p(g,anchor(k))", value_range=(0.0, 1.0),
                endpoint_meanings=("no combined support", "full combined support"),
            ), derived_from=derived + (reference,),
            source_ids=tuple(sorted(set(axis.source_ids) | set(processed_channel.source_ids))),
            provenance={**axis.provenance, "method": "distance_modulated_axis_support",
                        "algorithm_version": "distance-modulated-axis-support/1",
                        "distance_processed_channel": reference.channel,
                        "distance_processing_identity": reference.processing_identity},
            explanation=explanation,
        ))
    # Every admitted anchor retains the full target roster. With no anchors
    # the semantic port publishes a single scope diagnostic, never a zero.
    anchor_count = sum(_axis_observation(source)[0] is not None for source in context.source_envelopes)
    if len(output) != (anchor_count * len(context.source_envelopes) or 1):
        raise ValueError("distance modulation must retain one output slot for every axis cell")
    return tuple(output)


def build_group_axis_potential_package(
    *, scene_namespace: str | None = None, output_processor: EvidenceOutputProcessor | None = None,
    distance_modulation: DistanceModulationInput | None = None,
) -> EvidencePackage:
    """Return legacy or hierarchy publication with optional separate runtime processing."""
    if scene_namespace is not None and (not isinstance(scene_namespace, str) or not scene_namespace.strip()):
        raise ValueError("scene_namespace must be non-empty when hierarchy mode is requested")
    if distance_modulation is not None and scene_namespace is not None:
        raise ValueError("distance modulation is supported only for the base potential publication")
    if scene_namespace is None and distance_modulation is None:
        return EvidencePackage(
            package_id=PACKAGE_ID,
            output_function_id=OUTPUT_FUNCTION_ID,
            output_function_version=OUTPUT_FUNCTION_VERSION,
            output_function=aggregate_group_axis_potential_outputs,
            output_processor=output_processor,
        )

    if scene_namespace is None:
        def output_function(source_envelopes: tuple[FieldResultEnvelope, ...]) -> tuple[EvidenceOutputChannel, ...]:
            """Compute the legacy axis publication for the context callback."""
            return aggregate_group_axis_potential_outputs(source_envelopes)

        def context_output_function(context: EvidencePackageInput) -> tuple[EvidenceOutputChannel, ...]:
            """Append the explicit processed-distance diagnostic to legacy outputs."""
            legacy = aggregate_group_axis_potential_outputs(context.source_envelopes)
            return legacy + _distance_modulated_outputs(context, distance_modulation, legacy)

        return EvidencePackage(
            package_id=PACKAGE_ID,
            output_function_id=OUTPUT_FUNCTION_ID + "+distance-modulation",
            output_function_version=OUTPUT_FUNCTION_VERSION + "+distance-modulation-1",
            output_function=output_function,
            context_output_function=context_output_function,
            output_processor=output_processor,
        )

    def output_function(source_envelopes: tuple[FieldResultEnvelope, ...]) -> tuple[EvidenceOutputChannel, ...]:
        """Compute legacy outputs once, then append namespace-bound hierarchy records."""
        legacy = aggregate_group_axis_potential_outputs(source_envelopes)
        source_axis = tuple(
            output for output in legacy
            if output.channel in {"axis_field_support", "non_self_profile", "soft_view_direction", "source_axis_scope_diagnostics"}
        )
        return legacy + build_axis_field_hierarchy(
            source_envelopes,
            source_axis,
            scene_namespace=scene_namespace,
        )

    return EvidencePackage(
        package_id=PACKAGE_ID,
        output_function_id=HIERARCHY_OUTPUT_FUNCTION_ID,
        output_function_version=HIERARCHY_OUTPUT_FUNCTION_VERSION,
        output_function=output_function,
        output_processor=output_processor,
    )


def build_group_axis_potential_package_contract(
    source_envelopes, *, scene_namespace=None, output_targets=None,
    distance_modulation: DistanceModulationInput | None = None,
    parameter_snapshot: ParameterSnapshot | None = None,
    parameter_sources: Mapping[str, str] | None = None,
):
    """Bind actual typed sources and the selected producer without running its algorithm."""
    sources = tuple(source_envelopes)
    producer = build_group_axis_potential_package(
        scene_namespace=scene_namespace, distance_modulation=distance_modulation,
    )
    if not sources or any(not isinstance(source, FieldResultEnvelope) for source in sources):
        raise TypeError("source_envelopes must contain FieldResultEnvelope values")
    _require_common_axis_plane(sources)
    if parameter_snapshot is None:
        parameter_snapshot = build_group_axis_parameter_snapshot(
            distance_modulation_enabled=distance_modulation is not None,
            parameter_sources=parameter_sources,
        )
    elif parameter_snapshot.effective_parameters.get("distance_modulation_enabled") != (distance_modulation is not None):
        raise ValueError("parameter snapshot does not match distance modulation binding")
    # Preserve producer order: audit lists and exact aggregate bytes retain that order.
    contents = [{name: _json_value(getattr(source, name)) for name in (
        "target", "query", "channel_set", "cache_identity", "raw_status", "value", "support", "source_ids")}
        | {"algorithm_provenance": {key: _json_value(value) for key, value in source.provenance.items()
                                   if key in {"algorithm_version", "schema_version"}}} for source in sources]
    schema = "group-axis-field-hierarchy-output/v1" if scene_namespace is not None else FIELD_OUTPUT_SCHEMA
    dependencies = {
        "scene": fingerprint_evidence_dependency({"scene_namespace": scene_namespace}),
        "model": fingerprint_evidence_dependency([source.target for source in sources]),
        "source": fingerprint_evidence_dependency(contents),
        "plane": fingerprint_evidence_dependency([source.query.plane for source in sources]),
        "query": fingerprint_evidence_dependency([source.query for source in sources]),
        "recipe": fingerprint_evidence_dependency({"function": producer.output_function_id,
            "version": producer.output_function_version, "scene_namespace": scene_namespace,
            "field_recipe": FIELD_RECIPE_ID, "field_schema": FIELD_OUTPUT_SCHEMA}),
        "channels": fingerprint_evidence_dependency([source.channel_set for source in sources]),
    }
    if distance_modulation is not None:
        _validate_distance_modulation(sources, distance_modulation)
        dependencies["distance_modulation"] = fingerprint_evidence_dependency({
            "dependency": distance_modulation.dependency,
            "current_processing_identity": distance_modulation.current_processing_identity,
            "compatibility": distance_modulation.compatibility,
            "dependency_graph": distance_modulation.dependency_graph,
            "raw_output": distance_modulation.dependency.source_output,
            "processed_output": distance_modulation.dependency.source_processed_output,
        })
    return build_evidence_package_contract(package_id=PACKAGE_ID, package_schema=schema,
        producer="features.group_axis_potential_field", target_ids=(
            (source.target["identity"] for source in sources) if output_targets is None else output_targets),
        dependencies=dependencies, algorithm_version=producer.output_function_version, schema_version=schema,
        parameter_snapshot=parameter_snapshot)


def _potential_cache_root(cache_directory, model_path, temporary_cache_root):
    """Resolve explicit, model-side, or temporary storage without changing identities."""
    if cache_directory is not None:
        return Path(cache_directory)
    if model_path is not None:
        return resolve_sidecar_path(Path(model_path))
    if temporary_cache_root is not None:
        return Path(temporary_cache_root)
    return None


def _potential_store_lock(store, address):
    """Use the shared identity lock when the optional model-side store is active."""
    if store is None:
        return nullcontext()
    lock = getattr(store, "identity_lock", None)
    return nullcontext() if lock is None else lock(address)


def _potential_dependency_fingerprint(contract, name):
    """Read one normalized dependency fingerprint from the package contract."""
    for dependency in contract["dependencies"]:
        if dependency["name"] == name:
            return dependency["fingerprint"]
    raise KeyError(f"missing package dependency: {name}")


def _potential_bind_source(store, contract, *, model_path, cache_root):
    """Record the verified source namespace while allowing its display locator to move."""
    if store is None:
        return
    source_fingerprint = _potential_dependency_fingerprint(contract, "source")
    locator = str(Path(model_path).resolve()) if model_path is not None else str(Path(cache_root).resolve())
    store.put_source_binding(SourceBinding(
        source_fingerprint=source_fingerprint,
        canonical_source_identity=f"evidence-source:{source_fingerprint}",
        content_fingerprint=source_fingerprint,
        external_dependencies={},
        current_locator=locator,
    ))


def _potential_raw_validator(package, contract, legacy_adopter=None):
    """Validate Store payloads through the unchanged package receipt codec."""
    def validate(payload, context):
        """Reject bytes that do not pass current package and parameter admission."""
        if load_raw_bytes(payload, cache_key=context.address.identity, contract=contract,
                          package=package, legacy_adopter=legacy_adopter) is None:
            raise ValueError("stored potential receipt is not a current package hit")
    return validate


def _potential_processed_validator(raw, processor):
    """Validate processed Store payloads against the current raw and processor identity."""
    def validate(payload, _context):
        """Reject stale, malformed, or processor-mismatched bytes."""
        if load_processed_bytes(payload, raw_output=raw, processor=processor,
                                legacy_processed_adopter=reconstruct_legacy_processed_snapshot) is None:
            raise ValueError("stored processed potential receipt is not a current hit")
    return validate


def _run_group_axis_potential_intrinsic(source_envelopes, *, scene_namespace=None,
                                     cache_directory=None, model_path: Path | None = None,
                                     temporary_cache_root: Path | None = None,
                                     output_processor=None,
                                     distance_modulation: DistanceModulationInput | None = None,
                                     parameter_sources: Mapping[str, str] | None = None,
                                     analysis_context=None, package_planes=None,
                                     allow_multiple_planes=False):
    """Own potential calculation reuse and its separately configured processed publication."""
    sources = tuple(source_envelopes)
    # Validate the required package context before cache reads can bypass the producer.
    analysis_context = resolve_package_analysis_context(sources, analysis_context=analysis_context,
                                                       package_planes=package_planes,
                                                       allow_multiple_planes=allow_multiple_planes)
    package = build_group_axis_potential_package(
        scene_namespace=scene_namespace, output_processor=output_processor,
        distance_modulation=distance_modulation,
    )
    dependencies = () if distance_modulation is None else (distance_modulation.dependency,)
    graph = None if distance_modulation is None else distance_modulation.dependency_graph
    contract = build_group_axis_potential_package_contract(
        sources, scene_namespace=scene_namespace, distance_modulation=distance_modulation,
        parameter_sources=parameter_sources,
    )
    cache_key = contract["package_identity"]
    cache_root = _potential_cache_root(cache_directory, model_path, temporary_cache_root)
    # Locator context opts into Store semantics even when the caller overrides its root.
    store_enabled = model_path is not None or temporary_cache_root is not None
    store = None if cache_root is None or not store_enabled else CacheStore(cache_root)
    _potential_bind_source(store, contract, model_path=model_path, cache_root=cache_root)
    path = None if cache_root is None else cache_root / (cache_key + ".json")
    legacy_path = None
    if path is not None:
        legacy_key = legacy_candidate_contract(contract)["package_identity"]
        if legacy_key != cache_key:
            legacy_path = path.parent / (legacy_key + ".json")

    def adopt_legacy(receipt, wanted):
        """Rebuild one typed potential contract from the current validated source set."""
        try:
            snapshot = build_group_axis_parameter_snapshot(
                distance_modulation_enabled=distance_modulation is not None,
                parameter_sources=parameter_sources,
            )
            old = receipt["contract"]
            return build_evidence_package_contract(
                package_id=old["package_id"], package_schema=old["package_schema"],
                producer=old["producer"], target_ids=old["target_ids"],
                dependencies=old["dependencies"], algorithm_version=old["algorithm_version"],
                schema_version=old["schema_version"], artifacts=old.get("artifacts", {}),
                parameter_snapshot=snapshot,
            )
        except (KeyError, TypeError, ValueError):
            return None

    raw_address = None if store is None else CacheAddress(
        _potential_dependency_fingerprint(contract, "source"), PACKAGE_ID,
        "combined", "raw", cache_key,
    )
    with _potential_store_lock(store, raw_address) if raw_address is not None else nullcontext():
        lookup = None
        store_reuse_origin = None
        loaded_path = None
        raw_storage_address = raw_address
        if path is not None:
            # Prefer a valid old flat receipt when present for compatibility callers.
            lookup = load_raw_entry(path, cache_key=cache_key, contract=contract, package=package)
            if lookup is not None:
                loaded_path = path
            if lookup is None and legacy_path is not None:
                lookup = load_raw_entry(
                    legacy_path, cache_key=legacy_path.stem, contract=contract,
                    package=package, legacy_adopter=adopt_legacy,
                )
                if lookup is not None:
                    loaded_path = legacy_path
            if lookup is None and store is not None:
                entry = load_bound_store_entry(
                    store, raw_address, validator=_potential_raw_validator(package, contract, adopt_legacy),
                    profile="evidence-package-raw/v1",
                )
                if entry is not None:
                    store_reuse_origin = entry.reuse_origin
                    raw_storage_address = entry.address
                    lookup = load_raw_bytes(
                        entry.payload_paths[0].read_bytes(), cache_key=entry.address.identity,
                        contract=contract, package=package, legacy_adopter=adopt_legacy,
                    )
        raw = None if lookup is None else lookup.raw_output
        # Core canonicalizes retained sources; compare content without changing producer order.
        if raw is not None and _json_value(raw.source_envelopes) != _json_value(
                tuple(sorted(sources, key=lambda source: source.cache_identity["identity"]))):
            lookup = None
            raw = None
        if lookup is not None and store is not None and loaded_path is not None:
            entry = adopt_legacy_store_payload(
                store, raw_address, original_identity=loaded_path.stem,
                payload=loaded_path.read_bytes(), contract=lookup.cached_contract,
                payload_format="evidence-package-cache/v1",
                validator=_potential_raw_validator(package, contract, adopt_legacy),
                profile="evidence-package-raw/v1",
            )
            raw_storage_address = entry.address
            store_reuse_origin = entry.reuse_origin
        hit = lookup is not None
        if raw is None:
            raw = package.evaluate(sources, dependencies=dependencies, dependency_graph=graph,
                                   analysis_context=analysis_context,
                                   allow_multiple_planes=allow_multiple_planes)
            if path is not None:
                payload = serialize_raw_output_bytes(
                    cache_key=cache_key, contract=contract, raw_output=raw,
                )
                if store is not None:
                    store.put(raw_address, contract=contract, payload=payload,
                              payload_format="evidence-package-cache/v1",
                              validator=_potential_raw_validator(package, contract))
                if not store_enabled:
                    save_raw_output(path, cache_key=cache_key, contract=contract, raw_output=raw)
    # Receipt identity describes calculation inputs; publication freshness names
    # actual output targets, including hierarchy addresses available only afterward.
    contract = build_group_axis_potential_package_contract(
        sources, scene_namespace=scene_namespace,
        output_targets={item.target["identity"] for item in raw.outputs},
        distance_modulation=distance_modulation, parameter_sources=parameter_sources,
    )
    status_current_contract = contract
    if lookup is not None:
        # The saved calculation contract predates publication-only output
        # target expansion.  Keep the exact saved contract on the cached side,
        # and compare it with current parameters over its historical scope.
        saved = lookup.cached_contract
        current_snapshot = (
            None if contract.get("parameter_snapshot") is None else
            ParameterSnapshot.from_json(contract["parameter_snapshot"])
        )
        status_current_contract = build_evidence_package_contract(
            package_id=contract["package_id"], package_schema=contract["package_schema"],
            producer=contract["producer"], target_ids=saved["target_ids"],
            dependencies=contract["dependencies"], algorithm_version=contract["algorithm_version"],
            schema_version=contract["schema_version"], artifacts=contract.get("artifacts", {}),
            parameter_snapshot=current_snapshot,
        )
    cache_status = evaluate_evidence_package_freshness(
        cached_contract=None if lookup is None else lookup.cached_contract,
        current_contract=status_current_contract,
    )
    if lookup is not None:
        cache_status["parameter_status"] = dict(lookup.parameter_status)
        cache_status["reuse_origin"] = dict(lookup.reuse_origin)
    cache_reuse = "exact_hit" if hit else "computed"
    if store_reuse_origin == "migrated":
        cache_reuse = "migrated_reuse"
    if store_reuse_origin != "migrated" and (store_reuse_origin == "legacy_adopted"
            or lookup is not None and lookup.reuse_origin.get("mode") == "adopted_legacy"):
        cache_reuse = "legacy_adopted"
    processed_path = (None if path is None or output_processor is None else
                      path.parent / ("processed-" + processed_cache_key(raw, output_processor) + ".json"))
    processed_legacy_path = None
    processed_identity = None
    processed_address = None
    if processed_path is not None and output_processor is not None:
        processed_identity = processed_cache_key(raw, output_processor)
        old_key = legacy_processed_cache_key(raw, output_processor)
        if old_key != processed_identity:
            processed_legacy_path = processed_path.parent / ("processed-" + old_key + ".json")
        if store is not None:
            processed_address = CacheAddress(
                _potential_dependency_fingerprint(contract, "source"), PACKAGE_ID,
                "combined", "processed",
                processed_identity,
            )
    processed_lookup = None if processed_path is None else load_processed_entry(
        processed_path, raw_output=raw, processor=output_processor,
        legacy_path=processed_legacy_path,
        legacy_processed_adopter=reconstruct_legacy_processed_snapshot,
    )
    if processed_lookup is not None and processed_address is not None:
        saved_path = processed_path if processed_path.exists() else processed_legacy_path
        payload = saved_path.read_bytes()
        adopt_legacy_store_payload(
            store, processed_address, original_identity=json.loads(payload)["processing_identity"],
            payload=payload, contract={"processing_identity": processed_identity},
            payload_format="evidence-package-processed/v1",
            validator=_potential_processed_validator(raw, output_processor),
            profile="evidence-package-processed/v1", upstream_refs=(raw_storage_address,),
        )
    if processed_lookup is None and processed_address is not None:
        entry = load_bound_store_entry(
            store, processed_address,
            validator=_potential_processed_validator(raw, output_processor),
            profile="evidence-package-processed/v1",
        )
        if entry is not None:
            processed_lookup = load_processed_bytes(
                entry.payload_paths[0].read_bytes(), raw_output=raw,
                processor=output_processor,
                legacy_processed_adopter=reconstruct_legacy_processed_snapshot,
            )
    processed = None if processed_lookup is None else processed_lookup.processed_output
    if processed_lookup is None:
        processed = package.process_output(raw, package_freshness="fresh",
                                           analysis_context=analysis_context,
                                           allow_multiple_planes=allow_multiple_planes)
        if processed_path is not None:
            payload = serialize_processed_output_bytes(processed)
            if payload is not None and store is not None:
                store.put(
                    processed_address,
                    contract={"raw_output_identity": raw.output_identity,
                              "processing_identity": processed_identity,
                              "processor_id": output_processor.function_id,
                              "processor_version": output_processor.version},
                    payload=payload, payload_format="evidence-package-processed/v1",
                    validator=_potential_processed_validator(raw, output_processor),
                    upstream_refs=(raw_storage_address,),
                )
            if not store_enabled:
                save_processed_output(processed_path, processed)
    if processed_lookup is not None:
        cache_status["processed_parameter_status"] = (
            None if processed_lookup.parameter_status is None else dict(processed_lookup.parameter_status))
        cache_status["processed_reuse_origin"] = dict(processed_lookup.reuse_origin)
    result = {"raw_output": raw, "processed_output": processed, "contract": contract,
              "status": evaluate_evidence_package_freshness(cached_contract=contract, current_contract=contract),
              "cache_key": cache_key, "cache_hit": hit, "cache_status": cache_status}
    if store_enabled:
        result.update(cache_reuse=cache_reuse, cache_location=str(Path(cache_root).resolve()))
    return result


def run_group_axis_potential_package_from_retained_facts(source_envelopes, **options):
    """Replay explicit retained inputs with non-current outer provenance."""
    from .current_scope_entry import label_result
    return label_result(_run_group_axis_potential_intrinsic(source_envelopes, **options), "historical")


def run_group_axis_potential_package(source_envelopes=None, *, current_owner, **options):
    """Resolve current directions before publishing axis support and hierarchy."""
    from .current_scope_entry import current_trend_sources, label_result, revalidate_entry_owner, normalize_envelopes
    scope = revalidate_entry_owner(current_owner)
    modulation = options.get("distance_modulation")
    if modulation is not None:
        # Combined retained modulation has no independently current selected-port
        # owner handoff. Require the current output-port entry for this mode.
        raise ValueError("current modulation requires authenticated current Euclidean output ports")
    # A shared directory can serve both packages. Explicit None keeps Trend in memory.
    trend_cache_directory = options.pop("trend_cache_directory", options.get("cache_directory"))
    sources = normalize_envelopes(current_trend_sources(
        scope, source_envelopes, cache_directory=trend_cache_directory))
    return label_result(_run_group_axis_potential_intrinsic(sources, **options), "current", scope)


__all__ = [
    "aggregate_axis_observations",
    "aggregate_group_axis_potential_outputs",
    "axis_angle_gap",
    "build_axis_relation_records",
    "build_group_axis_potential_package",
    "build_group_axis_potential_package_contract",
    "GROUP_AXIS_PARAMETER_SCHEMA",
    "build_group_axis_parameter_snapshot",
    "DistanceModulationInput",
    "run_group_axis_potential_package",
    "run_group_axis_potential_package_from_retained_facts",
]
