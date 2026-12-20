"""Publish model-neutral isovist relations through the shared evidence-package contract."""

from __future__ import annotations

from dataclasses import dataclass, fields, is_dataclass, replace
import hashlib
import math
from time import perf_counter
from typing import Any, Mapping

import numpy as np

from .analysis_requests import GridSampling
from .cache_paths import resolve_sidecar_path
from .evidence_package_parameters import ParameterSchema, ParameterSpec, REQUIRED
from .field_core import (
    EvidenceChannelRecord,
    EvidenceChannelReference,
    EvidenceOutputChannel,
    EvidenceOutputScale,
    EvidencePackage,
    EvidencePackageChannelReference,
    EvidencePackageDependency,
    EvidencePackageInput,
    EvidencePackageOutput,
    FieldQuery,
    FieldResultEnvelope,
    FieldResultStatus,
    _json_value,
    build_field_result_cache_identity,
    fingerprint_evidence_dependency,
)
from .free_space_evidence_package import (
    OUTPUT_CHANNEL as FREE_SPACE_OUTPUT_CHANNEL, PACKAGE_ID as FREE_SPACE_PACKAGE,
    SOURCE_CHANNEL as FREE_SPACE_SOURCE_CHANNEL,
    _STATUS as FREE_SPACE_STATUSES,
)
from .package_analysis_context import resolve_package_analysis_context
from .isovist_field import calculate_isovist_field
from .isovist_inputs import IsovistCell, IsovistInputs, IsovistPiece
from .isovist_scene import IsovistScene, Part
from .scene_contract import AnalysisPlane
from .isovist_visibility import Visibility


PACKAGE_ID = "isovist"
OUTPUT_FUNCTION_ID = "direct_sight_coverage"
OUTPUT_FUNCTION_VERSION = "isovist-direct-sight-coverage/3"
SOURCE_CHANNEL = "sight_relations"
OUTPUT_CHANNEL = "direct_sight_coverage"
SCHEMA_VERSION = "isovist-evidence-package/3"
ALGORITHM_VERSION = "area-weighted-direct-sight-coverage/4"
DEFAULT_SAMPLES_PER_GROUP = 8

PARAMETER_SCHEMA = ParameterSchema(PACKAGE_ID, "isovist-parameters/1", (
    ParameterSpec("samples_per_group", int, DEFAULT_SAMPLES_PER_GROUP, minimum=1),
    ParameterSpec("observation_sampling_mode", str, "cell_center", choices=("cell_center", "free_component")),
    ParameterSpec("tolerance_m", float, 1e-7, unit="m", minimum=math.nextafter(0., 1.)),
    ParameterSpec("glass_exceptions", tuple, ()),
    ParameterSpec("sampling", dict, unit="request_context", exposed=False),
    ParameterSpec("eye_height_m", float, unit="m", exposed=False, minimum=math.nextafter(0., 1.)),
    ParameterSpec("floor_offset_m", float, unit="m", exposed=False, nullable=True),
))
# Omission and explicitly requesting the default are different audit events.
_OMITTED = object()
_DEFAULTS = {spec.name: spec.default for spec in PARAMETER_SCHEMA.specs if spec.default is not REQUIRED}

_SCALE = EvidenceOutputScale(
    meaning=("Area-weighted share of eligible free-space observer support with a confirmed direct sight relation to the target"),
    scale_id="area-weighted-direct-sight-coverage/1",
    units="dimensionless",
    normalization_method=(
        "confirmed visible observer area / eligible free-space observer area; unresolved relations retain lower and upper bounds"
    ),
    value_range=(0.0, 1.0),
    endpoint_meanings=(
        "no eligible free-space observer support confirms direct visibility",
        "all eligible free-space observer support confirms direct visibility",
    ),
)


def _plain(value: Any) -> Any:
    """Convert normalized facts into finite, deterministic JSON-compatible values."""
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, np.generic):
        return _plain(value.item())
    if isinstance(value, np.ndarray):
        return _plain(value.tolist())
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("isovist evidence cannot contain non-finite values")
        return value
    if is_dataclass(value):
        return {item.name: _plain(getattr(value, item.name)) for item in fields(value)}
    if isinstance(value, Mapping):
        if any(not isinstance(key, str) for key in value):
            raise TypeError("isovist evidence mappings require string keys")
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain(item) for item in value]
    if isinstance(value, (set, frozenset)):
        return sorted((_plain(item) for item in value), key=repr)
    raise TypeError(f"unsupported normalized isovist fact: {type(value).__name__}")


def _validate_bundle(inputs: IsovistInputs, scene: IsovistScene, visibility: Visibility) -> None:
    """Reject malformed normalized bundles before they can produce ambiguous relations."""
    if not isinstance(inputs, IsovistInputs):
        raise TypeError("inputs must be IsovistInputs")
    if not isinstance(scene, IsovistScene):
        raise TypeError("scene must be IsovistScene")
    if not isinstance(visibility, Visibility):
        raise TypeError("visibility must be a Visibility query backend")
    if visibility.scene is not scene:
        raise ValueError("visibility must have been built from the supplied scene")
    if not isinstance(inputs.plane, AnalysisPlane) or not isinstance(inputs.sampling, GridSampling):
        raise TypeError("inputs must carry a typed analysis plane and grid sampling")
    if inputs.observation_sampling_mode not in {"cell_center", "free_component"}:
        raise ValueError("unsupported observation sampling mode")
    for name, value in (
        ("source_scope_identity", inputs.source_scope_identity),
        ("world_frame_identity", inputs.world_frame_identity),
    ):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"isovist inputs require an explicit {name}")
    if inputs.source_scope_identity != scene.source_scope_identity:
        raise ValueError("isovist inputs and scene have different source-scope identities")
    if inputs.world_frame_identity != scene.world_frame_identity:
        raise ValueError("isovist inputs and scene have different world-frame identities")
    if any(not isinstance(cell, IsovistCell) for cell in inputs.cells):
        raise TypeError("inputs.cells must contain IsovistCell values")
    if not inputs.cells:
        raise ValueError("isovist inputs must retain at least one in-domain cell")
    cell_ids = [cell.target_id for cell in inputs.cells]
    if any(not isinstance(target_id, str) or not target_id.strip() for target_id in cell_ids):
        raise ValueError("isovist cell identities must be nonempty strings")
    if len(cell_ids) != len(set(cell_ids)):
        raise ValueError("isovist input cell target identities must be unique")
    group_ids = tuple(inputs.group_ids)
    if any(not isinstance(target_id, str) or not target_id.strip() for target_id in group_ids):
        raise ValueError("isovist group identities must be nonempty strings")
    if len(group_ids) != len(set(group_ids)) or set(group_ids) != set(scene.groups):
        raise ValueError("isovist input groups must exactly match scene group identities")
    if any(not isinstance(part, Part) for part in scene.parts):
        raise TypeError("scene.parts must contain normalized Part values")
    if (
        isinstance(inputs.eye_height_m, bool)
        or not math.isfinite(float(inputs.eye_height_m))
        or inputs.eye_height_m <= 0
        or inputs.floor_offset_m is not None
        and (isinstance(inputs.floor_offset_m, bool) or not math.isfinite(float(inputs.floor_offset_m)))
    ):
        raise ValueError("observer height and floor offset must be finite plane-local metres")
    if inputs.scope_fingerprint is not None and (
        not isinstance(inputs.scope_fingerprint, str) or not inputs.scope_fingerprint.strip()
    ):
        raise ValueError("scope_fingerprint must be a nonempty string or None")
    if inputs.result_ref is not None:
        if not isinstance(inputs.result_ref, Mapping):
            raise TypeError("result_ref must be a mapping or None")
        _plain(inputs.result_ref)
    for group_id, members in scene.groups.items():
        if (not isinstance(group_id, str) or not group_id.strip()
                or not isinstance(members, (tuple, list))
                or any(not isinstance(member, str) or not member.strip() for member in members)
                or len(members) != len(set(members))):
            raise ValueError(f"scene group {group_id!r} has invalid or duplicate member identities")
    for ledger_name in ("missing", "excluded"):
        ledger = getattr(scene, ledger_name)
        if any(
            not isinstance(source_id, str) or not source_id.strip()
            or not isinstance(reason, str) or not reason.strip()
            for source_id, reason in ledger.items()
        ):
            raise ValueError(f"scene {ledger_name} ledger entries require source identities and reasons")
    cell_by_id = {cell.target_id: cell for cell in inputs.cells}
    piece_ids = []
    piece_area_by_cell: dict[str, list[float]] = {}
    pieces = tuple(inputs.pieces)
    if any(not isinstance(piece, IsovistPiece) for piece in pieces):
        raise TypeError("observer support must contain IsovistPiece values")
    for piece in pieces:
        if piece.target_id not in cell_by_id or cell_by_id[piece.target_id].value is not True:
            raise ValueError("observer pieces must belong to known free-space cells")
        if not isinstance(piece.piece_id, str) or not piece.piece_id.strip():
            raise ValueError("observer piece identities must be nonempty strings")
        if not math.isfinite(float(piece.area_m2)) or piece.area_m2 <= 0:
            raise ValueError("observer piece area must be positive and finite")
        if (piece.polygon.is_empty or not piece.polygon.is_valid
                or not math.isclose(piece.polygon.area, float(piece.area_m2), rel_tol=1e-12, abs_tol=1e-15)):
            raise ValueError("observer support must retain a valid positive-area polygon")
        if piece.xy is not None and (
            len(piece.xy) != 2 or not all(math.isfinite(float(value)) for value in piece.xy)
        ):
            raise ValueError("observer plane coordinates must be finite pairs or None")
        if piece.eye_xyz is not None and (
            len(piece.eye_xyz) != 3 or not all(math.isfinite(float(value)) for value in piece.eye_xyz)
        ):
            raise ValueError("observer world coordinates must be finite triples or None")
        if piece.eye_xyz is None and not piece.reason:
            raise ValueError("unlocated observer support requires a retained reason")
        if piece.reason is not None and (not isinstance(piece.reason, str) or not piece.reason.strip()):
            raise ValueError("observer location reason must be a nonempty string or None")
        piece_ids.append(piece.piece_id)
        piece_area_by_cell.setdefault(piece.target_id, []).append(float(piece.area_m2))
    if len(piece_ids) != len(set(piece_ids)):
        raise ValueError("observer piece identities must be unique")
    for cell in inputs.cells:
        if not isinstance(cell.raw_status, str) or not isinstance(cell.explanation, str):
            raise TypeError("free-space status and explanation must be strings")
        if any(not isinstance(source_id, str) for source_id in cell.source_ids):
            raise TypeError("free-space source identities must be strings")
        if not math.isfinite(float(cell.area_m2)) or cell.area_m2 <= 0:
            raise ValueError("in-domain cell area must be positive and finite")
        if cell.value is not None and type(cell.value) is not bool:
            raise ValueError("free-space eligibility must be true, false, or unknown")
        if cell.value is not None and cell.raw_status not in {"established", "conditional"}:
            raise ValueError("known free-space values require established or conditional status")
        if cell.value is None and cell.raw_status in {"established", "conditional"}:
            raise ValueError("established or conditional free-space status requires a Boolean value")
        if cell.raw_status == "conditional" and not cell.explanation.strip():
            raise ValueError("conditional free-space values require an explanation")
        if cell.value is True:
            piece_area = math.fsum(piece_area_by_cell.get(cell.target_id, ()))
            if not math.isclose(piece_area, float(cell.area_m2), rel_tol=1e-10, abs_tol=1e-12):
                raise ValueError("free-space observer pieces must cover their cell area exactly")
        elif piece_area_by_cell.get(cell.target_id):
            raise ValueError("occupied or unknown cells cannot contribute observer pieces")


def _input_manifest(inputs: IsovistInputs) -> dict[str, Any]:
    """Retain the complete model-independent observer support and its locators."""
    cells = []
    for cell in inputs.cells:
        cells.append({
            "target_id": cell.target_id,
            "row": cell.row,
            "column": cell.column,
            "value": cell.value,
            "raw_status": cell.raw_status,
            "area_m2": float(cell.area_m2),
            "explanation": cell.explanation,
            "source_ids": list(cell.source_ids),
            "piece_ids": [piece.piece_id for piece in cell.pieces],
        })
    pieces = []
    for piece in inputs.pieces:
        polygon_bytes = getattr(piece.polygon, "wkb", None)
        if not isinstance(polygon_bytes, bytes):
            raise TypeError("observer support must retain a serializable polygon geometry")
        pieces.append({
            "piece_id": piece.piece_id,
            "target_id": piece.target_id,
            "area_m2": float(piece.area_m2),
            "polygon_sha256": hashlib.sha256(polygon_bytes).hexdigest(),
            "xy": _plain(piece.xy),
            "eye_xyz": _plain(piece.eye_xyz),
            "reason": piece.reason,
        })
    return {
        "scope_fingerprint": inputs.scope_fingerprint,
        "result_ref": _plain(inputs.result_ref),
        "source_scope_identity": inputs.source_scope_identity,
        "world_frame_identity": inputs.world_frame_identity,
        "plane": _plain(inputs.plane),
        "sampling": _plain(inputs.sampling),
        "observation_sampling_mode": inputs.observation_sampling_mode,
        "floor_offset_m": inputs.floor_offset_m,
        "eye_height_m": float(inputs.eye_height_m),
        "cells": cells,
        "pieces": pieces,
        "group_ids": list(inputs.group_ids),
        "known_area_m2": float(inputs.known_area_m2),
        "unknown_area_m2": float(inputs.unknown_area_m2),
        "conditions": list(inputs.conditions),
    }


def _scene_manifest(scene: IsovistScene) -> dict[str, Any]:
    """Fingerprint every admitted, missing, excluded, and target-membership fact."""
    parts = []
    for part in scene.parts:
        triangles = np.asarray(part.triangles, dtype="<f8", order="C")
        parts.append({
            "source_id": part.source_id,
            "part_id": part.part_id,
            "triangle_shape": list(triangles.shape),
            "triangle_sha256": hashlib.sha256(triangles.tobytes()).hexdigest(),
            "optics": part.optics,
            "material_ids": list(part.material_ids),
            "type_id": part.type_id,
            "representation": part.representation,
            "reason": part.reason,
            "provenance": _plain(part.provenance),
        })
    return {
        "parts": parts,
        "groups": {key: list(value) for key, value in scene.groups.items()},
        "source_scope_identity": scene.source_scope_identity,
        "world_frame_identity": scene.world_frame_identity,
        "coverage": None if scene.coverage is None else _plain(scene.coverage),
        "missing": _plain(scene.missing),
        "missing_bounds": _plain(scene.missing_bounds),
        "excluded": _plain(scene.excluded),
        "openings": _plain(scene.openings),
    }


def _visibility_recipe(visibility: Visibility, samples_per_group: int) -> dict[str, Any]:
    """Bind relation provenance to the actual numerical visibility configuration."""
    optics = []
    for index, part in enumerate(visibility.scene.parts):
        optics.append({
            "source_id": part.source_id,
            "part_id": part.part_id,
            "resolved_optics": visibility.optics[index],
        })
    return {
        "algorithm_version": ALGORITHM_VERSION,
        "schema_version": SCHEMA_VERSION,
        "backend": f"{type(visibility).__module__}.{type(visibility).__qualname__}",
        "visibility_tolerance_m": float(visibility.tol),
        "glass_exceptions": sorted(visibility.glass_exceptions),
        "resolved_optics": optics,
        "samples_per_group": samples_per_group,
    }


def _upstream_dependency(
    inputs: IsovistInputs,
    upstream: EvidencePackageOutput | None,
    freshness: str,
) -> tuple[EvidencePackageDependency | None, dict[str, Any]]:
    """Bind an optional free-space publication to exact cell targets and source locators."""
    if upstream is None:
        if freshness != "fresh":
            raise ValueError("upstream_freshness applies only when an upstream package output is supplied")
        return None, {"state": "not_declared"}
    if not isinstance(upstream, EvidencePackageOutput):
        raise TypeError("free_space_output must be an EvidencePackageOutput")
    if (upstream.package_id != FREE_SPACE_PACKAGE or len(upstream.source_envelopes) != 1
            or upstream.source_envelopes[0].channel_set != (FREE_SPACE_SOURCE_CHANNEL,)):
        raise ValueError("expected a single free-space source")
    source, = upstream.source_envelopes
    if source.query.plane is not None:
        if resolve_package_analysis_context((source,)).primary_plane != inputs.plane:
            raise ValueError("upstream free-space plane differs from the observer plane")
    elif source.provenance.get("result_ref") != inputs.result_ref:
        raise ValueError("missing upstream plane requires the verified request result reference")
    if freshness not in {"fresh", "stale", "unavailable"}:
        raise ValueError("upstream_freshness must be fresh, stale, or unavailable")
    if not isinstance(inputs.result_ref, Mapping):
        raise ValueError("an upstream free-space dependency requires the exact input result_ref")

    by_target: dict[str, list[EvidenceOutputChannel]] = {}
    for output in upstream.outputs:
        if output.channel == FREE_SPACE_OUTPUT_CHANNEL:
            by_target.setdefault(output.target["identity"], []).append(output)
    refs = []
    for cell in inputs.cells:
        candidates = by_target.get(cell.target_id, ())
        if len(candidates) != 1:
            raise ValueError("upstream free-space output must contain exactly one matching channel per input cell")
        output = candidates[0]
        observation = output.observation
        locator = observation.get("cell_locator") if isinstance(observation, Mapping) else None
        if (not isinstance(locator, Mapping)
                or locator.get("result_ref") != _plain(inputs.result_ref)
                or observation.get("raw_status") != cell.raw_status
                or observation.get("value") is not cell.value):
            raise ValueError("upstream free-space channel does not match the normalized input cell")
        refs.append(EvidencePackageChannelReference(
            upstream.package_id, upstream.output_identity,
            output.target["identity"], output.channel,
        ))
    dependency = EvidencePackageDependency(
        upstream.package_id, upstream.output_identity, tuple(refs), upstream, freshness,
    )
    return dependency, {
        "state": "bound",
        "package_id": upstream.package_id,
        "output_identity": upstream.output_identity,
        "package_freshness": freshness,
        "channels": [_json_value(reference) for reference in refs],
    }


def _scope_identity(inputs: IsovistInputs, input_manifest: Mapping[str, Any], scene_manifest: Mapping[str, Any]) -> str:
    """Derive a model-neutral scene-scope identity from its actual supplied facts."""
    return "isovist-scope:" + fingerprint_evidence_dependency({
        "scope_fingerprint": inputs.scope_fingerprint,
        "result_ref": _plain(inputs.result_ref),
        "plane_identity": inputs.plane.identity,
        "source_scope_identity": inputs.source_scope_identity,
        "world_frame_identity": inputs.world_frame_identity,
        "cell_targets": [cell.target_id for cell in inputs.cells],
        "group_targets": list(inputs.group_ids),
        "scene_source_ids": [part["source_id"] for part in scene_manifest["parts"]],
    })[:32]


def _source_envelope(
    *,
    inputs: IsovistInputs,
    input_manifest: dict[str, Any],
    scene_manifest: dict[str, Any],
    recipe: dict[str, Any],
    field_result: Mapping[str, Any],
    upstream_summary: Mapping[str, Any],
) -> FieldResultEnvelope:
    """Store relation-level results once as the auditable source for every target output."""
    scope = _scope_identity(inputs, input_manifest, scene_manifest)
    target = {"kind": "isovist_scene_scope", "id": scope, "identity": scope}
    query = FieldQuery(
        domain_id=inputs.scope_fingerprint or scope,
        frame=inputs.world_frame_identity,
        plane=inputs.plane,
        height_band={"floor_offset_m": inputs.floor_offset_m, "eye_height_m": float(inputs.eye_height_m)},
    )
    input_fingerprint = fingerprint_evidence_dependency({
        "inputs": input_manifest,
        "upstream": upstream_summary,
        "recipe": recipe,
    })
    source_fingerprint = fingerprint_evidence_dependency(scene_manifest)
    recipe_fingerprint = fingerprint_evidence_dependency(recipe)
    identity = build_field_result_cache_identity(
        target=target,
        query=query,
        channel_declarations=({"channel": SOURCE_CHANNEL, "polarity": "descriptive"},),
        input_fingerprint=input_fingerprint,
        source_fingerprint=source_fingerprint,
        recipe_fingerprint=recipe_fingerprint,
        algorithm_version=ALGORITHM_VERSION,
        schema_version=SCHEMA_VERSION,
    )
    source_ids = tuple(dict.fromkeys(
        [source_id for cell in inputs.cells for source_id in cell.source_ids]
        + [part["source_id"] for part in scene_manifest["parts"]]
        + list(scene_manifest["missing"].keys())
        + list(scene_manifest["excluded"].keys())
    ))
    unknown_relation_count = sum(
        1 for item in field_result["relations"]["records"] if item["status"] == "unknown"
    )
    has_unknown_eligibility = inputs.unknown_area_m2 > 0
    has_missing_geometry = bool(scene_manifest["missing"])
    no_observer_points = not inputs.pieces
    partial = bool(
        unknown_relation_count or has_unknown_eligibility or inputs.conditions
        or has_missing_geometry or no_observer_points
        or upstream_summary.get("package_freshness") in {"stale", "unavailable"}
    )
    raw_status = FieldResultStatus.PARTIAL if partial else FieldResultStatus.COMPUTED
    explanation = (
        "The relation set retains unresolved evidence, conditional or missing geometry, "
        "unavailable observer support, or a non-fresh upstream input. Inspect per-target bounds and reasons."
        if partial else ""
    )
    record = EvidenceChannelRecord(
        channel=SOURCE_CHANNEL,
        required=True,
        polarity="descriptive",
        observation={
            "input": input_manifest,
            "scene": scene_manifest,
            "recipe": recipe,
            "upstream_dependency": upstream_summary,
            "field": {"cells": field_result["cells"], "groups": field_result["groups"]},
            "relations": field_result["relations"],
        },
        support={
            "observer_piece_count": len(inputs.pieces),
            "known_area_m2": float(inputs.known_area_m2),
            "unknown_area_m2": float(inputs.unknown_area_m2),
            "cell_count": len(inputs.cells),
            "group_count": len(inputs.group_ids),
        },
        status=raw_status,
        source_ids=source_ids,
        provenance={"inherits_top_level": True},
        explanation=explanation,
    )
    return FieldResultEnvelope(
        target=target,
        query=query,
        raw_status=raw_status,
        channel_set=(SOURCE_CHANNEL,),
        value={"channels": (record,)},
        source_ids=source_ids,
        provenance={
            "algorithm_version": ALGORITHM_VERSION,
            "schema_version": SCHEMA_VERSION,
            "producer": __name__,
            "source_freshness": "supplied_input",
            "input_fingerprint": input_fingerprint,
            "source_fingerprint": source_fingerprint,
            "recipe_fingerprint": recipe_fingerprint,
            "upstream_dependency": upstream_summary,
        },
        cache_identity=identity,
        explanation=explanation,
    )


def _result_status(value: Mapping[str, Any], conditions: tuple[str, ...]) -> tuple[FieldResultStatus, str]:
    """Map area coverage evidence to a shared status without converting unknown to zero."""
    if value.get("reason") == "no_eye_points" or value.get("A") == 0:
        return FieldResultStatus.NOT_AVAILABLE, "No eligible free-space observer points support this reading."
    if value.get("A") is None:
        reason = "The observer-area denominator is unresolved or empty."
        if value.get("reason"):
            reason += f" Reason: {value['reason']}."
        return FieldResultStatus.PARTIAL, reason
    if value.get("U", 0) > 0 or conditions or value.get("value") is None:
        details = []
        if value.get("U", 0) > 0:
            details.append("some observer relations are unknown")
        if conditions:
            details.append("free-space support is conditional")
        if value.get("value") is None and not details:
            details.append("the scalar is unresolved")
        return FieldResultStatus.PARTIAL, "Coverage remains bounded because " + " and ".join(details) + "."
    return FieldResultStatus.COMPUTED, ""


def _dependency_failure(context: EvidencePackageInput, raw: Mapping[str, Any]) -> tuple[str, str] | None:
    """Check the current Free Space publication against the retained observer domain."""
    summary = raw["upstream_dependency"]
    resolved = context.resolved_dependencies
    if summary.get("state") == "not_declared" and not resolved:
        return None
    # Every target shares the same denominator. A single changed or unverifiable
    # input invalidates the whole set, including cells that used to be occupied.
    if any(item.package_freshness == "stale" for item in resolved):
        return "stale", "current publication marked stale"
    if any(item.channel is None for item in resolved):
        return "unavailable", "current publication cannot be verified"
    if summary.get("state") != "bound" or not resolved:
        return "unavailable", "missing Free Space binding"
    if summary.get("package_freshness") != "fresh":
        state = "stale" if summary.get("package_freshness") == "stale" else "unavailable"
        return state, "retained publication was not fresh"

    cells = {cell["target_id"]: cell for cell in raw["input"]["cells"]}
    references = {ref["target_identity"]: ref for ref in summary["channels"]}
    if len(resolved) < len(cells) or references.keys() != cells.keys():
        return "unavailable", "incomplete Free Space cell set"
    for item in resolved:
        ref = item.ref
        if (ref.package_id != FREE_SPACE_PACKAGE or ref.output_identity != summary["output_identity"]
                or ref.channel != FREE_SPACE_OUTPUT_CHANNEL or ref.port != "raw"
                or references.get(ref.target_identity) != _json_value(ref)):
            return "stale", "Free Space publication or cell address differs"
        # Computation identities omit readings. Check the actual current Boolean,
        # raw state and source locator even when the reference is unchanged.
        cell = cells[ref.target_identity]
        observation = item.channel.observation
        locator = observation.get("cell_locator") if isinstance(observation, Mapping) else None
        if (not isinstance(locator, Mapping) or "result_ref" not in locator
                or "raw_status" not in observation or "value" not in observation):
            return "unavailable", f"missing Free Space evidence for {ref.target_identity}"
        # Neutral sources can use the target identity alone. A lattice address,
        # when supplied, uses the full grid even if the domain clips out cells.
        address = {"row": cell["row"], "column": cell["column"],
                   "cell_index": cell["row"] * raw["input"]["sampling"]["n_cols"] + cell["column"]}
        if address.keys() & locator.keys():
            if not address.keys() <= locator.keys():
                return "unavailable", f"incomplete grid address for {ref.target_identity}"
            if any(type(locator[key]) is not int or locator[key] != value for key, value in address.items()):
                return "stale", f"grid address differs for {ref.target_identity}"
        if (locator["result_ref"] != raw["input"]["result_ref"]
                or observation["raw_status"] != cell["raw_status"]
                or observation["value"] is not cell["value"]
                or item.effective_status != FREE_SPACE_STATUSES.get(cell["raw_status"])):
            return "stale", f"Free Space cell differs for {ref.target_identity}"
    return None


def _output_records(context: EvidencePackageInput):
    """Publish each cell and group only after checking this evaluation's dependencies."""
    source_envelopes = context.source_envelopes
    if len(source_envelopes) != 1 or source_envelopes[0].channel_set != (SOURCE_CHANNEL,):
        raise ValueError("isovist package requires exactly one sight-relations source envelope")
    envelope = source_envelopes[0]
    record = envelope.value["channels"][0]
    raw = record.observation
    field = raw["field"]
    input_cells = raw["input"]["cells"]
    conditions = tuple(raw["input"]["conditions"])
    lineage = (EvidenceChannelReference.from_envelope(envelope, SOURCE_CHANNEL),)
    source_ids = envelope.source_ids
    failure = _dependency_failure(context, raw)
    if failure:
        freshness, reason = failure
        explanation = f"The free-space dependency is {freshness} ({reason}). Retained relations are audit-only."
        targets = [("free_space_cell", item["target_id"], item["source_ids"]) for item in input_cells]
        targets.extend(("furniture_group", group_id, source_ids) for group_id in raw["input"]["group_ids"])
        for kind, target_id, sources in targets:
            yield EvidenceOutputChannel(
                target=_output_target(kind, target_id), channel=OUTPUT_CHANNEL, observation=None,
                status=FieldResultStatus.NOT_AVAILABLE, scale=_SCALE, derived_from=lineage,
                source_ids=sources,
                provenance={"algorithm_version": ALGORITHM_VERSION, "schema_version": SCHEMA_VERSION,
                            "relation_target": target_id, "upstream_freshness": freshness}, explanation=explanation)
        return

    by_id = {item["target_id"]: item for item in input_cells}
    for target_id, cell in by_id.items():
        target = _output_target("free_space_cell", target_id)
        if cell["value"] is False:
            status = FieldResultStatus.NOT_EVALUATED
            observation = {
                "value": None,
                "eligibility": {"value": False, "raw_status": cell["raw_status"]},
                "reason": "occupied_location_excluded_from_isovist_observer_domain",
                "area_m2": cell["area_m2"],
            }
            explanation = "The occupied location has zero observer eligibility in the supplied free-space field."
        elif cell["raw_status"] == "outside":
            status = FieldResultStatus.NOT_EVALUATED
            observation = {
                "value": None,
                "eligibility": {"value": False, "raw_status": cell["raw_status"]},
                "reason": "cell_center_outside_confirmed_observation_domain",
                "area_m2": cell["area_m2"],
            }
            explanation = "The cell intersects the domain, but its representative center lies outside it."
        elif cell["value"] is None:
            status = FieldResultStatus.AMBIGUOUS
            observation = {
                "value": None,
                "eligibility": {"value": None, "raw_status": cell["raw_status"]},
                "reason": cell["explanation"] or "free_space_eligibility_unknown",
                "area_m2": cell["area_m2"],
            }
            explanation = "Free-space eligibility is unresolved; the location is retained without assigning zero."
        else:
            observation = field["cells"].get(target_id)
            if observation is None:
                status = FieldResultStatus.NOT_AVAILABLE
                observation = {
                    "value": None,
                    "eligibility": {"value": True, "raw_status": cell["raw_status"]},
                    "reason": "no_target_relation_for_free_space_cell",
                    "area_m2": cell["area_m2"],
                }
                explanation = "The free-space cell has no retained target relation."
            else:
                status, explanation = _result_status(observation, conditions)
                observation = {
                    **observation,
                    "eligibility": {"value": True, "raw_status": cell["raw_status"]},
                    "evidence_locator": {
                        "source_target_identity": envelope.target["identity"],
                        "source_channel": SOURCE_CHANNEL,
                        "field_kind": "cell",
                        "field_target_identity": target_id,
                    },
                }
        yield EvidenceOutputChannel(
            target=target,
            channel=OUTPUT_CHANNEL,
            observation=observation,
            status=status,
            scale=_SCALE,
            derived_from=lineage,
            source_ids=tuple(cell["source_ids"]) or source_ids,
            provenance={
                "algorithm_version": ALGORITHM_VERSION,
                "schema_version": SCHEMA_VERSION,
                "field_measure": "area_weighted_direct_sight_coverage",
                "observer_domain": "known_free_space_only",
                "relation_target_identity": target_id,
                "source_scope_identity": envelope.target["identity"],
            },
            explanation=explanation,
        )

    for group_id in raw["input"]["group_ids"]:
        target = _output_target("furniture_group", group_id)
        observation = field["groups"][group_id]
        status, explanation = _result_status(observation, conditions)
        yield EvidenceOutputChannel(
            target=target,
            channel=OUTPUT_CHANNEL,
            observation={
                **observation,
                "evidence_locator": {
                    "source_target_identity": envelope.target["identity"],
                    "source_channel": SOURCE_CHANNEL,
                    "field_kind": "group",
                    "field_target_identity": group_id,
                },
            },
            status=status,
            scale=_SCALE,
            derived_from=lineage,
            source_ids=source_ids,
            provenance={
                "algorithm_version": ALGORITHM_VERSION,
                "schema_version": SCHEMA_VERSION,
                "field_measure": "area_weighted_direct_sight_coverage",
                "observer_domain": "known_free_space_only",
                "relation_target_identity": group_id,
                "source_scope_identity": envelope.target["identity"],
            },
            explanation=explanation,
        )


def _output_target(kind: str, target_id: str) -> dict[str, str]:
    """Namespace output identities so equal cell and group IDs remain distinct targets."""
    return {"kind": kind, "id": target_id, "identity": f"isovist:{kind}:{target_id}"}


def build_isovist_evidence_package() -> EvidencePackage:
    """Create the shared raw publisher for normalized isovist relation envelopes."""
    return EvidencePackage(
        PACKAGE_ID,
        OUTPUT_FUNCTION_ID,
        OUTPUT_FUNCTION_VERSION,
        output_function=None,
        context_output_function=_output_records,
        supports_multiple_planes=False,
    )


def evaluate_isovist_evidence_package(
    inputs: IsovistInputs,
    scene: IsovistScene,
    visibility: Visibility,
    *,
    samples_per_group: int = 8,
    free_space_output: EvidencePackageOutput | None = None,
    upstream_freshness: str = "fresh",
) -> EvidencePackageOutput:
    """Calculate and publish one model-neutral isovist field from typed normalized inputs."""
    _validate_bundle(inputs, scene, visibility)
    if free_space_output is not None and upstream_freshness not in {"fresh", "stale", "unavailable"}:
        raise ValueError("upstream_freshness must be fresh, stale, or unavailable")
    dependency, upstream_summary = _upstream_dependency(inputs, free_space_output, upstream_freshness)
    input_manifest = _input_manifest(inputs)
    scene_manifest = _scene_manifest(scene)
    recipe = _visibility_recipe(visibility, samples_per_group)
    field_result = calculate_isovist_field(inputs, visibility, samples_per_group=samples_per_group)
    source = _source_envelope(
        inputs=inputs,
        input_manifest=input_manifest,
        scene_manifest=scene_manifest,
        recipe=recipe,
        field_result=field_result,
        upstream_summary=upstream_summary,
    )
    dependencies = () if dependency is None else (dependency,)
    return build_isovist_evidence_package().evaluate(
        (source,), dependencies=dependencies, package_planes=(inputs.plane,),
    )


@dataclass(frozen=True, slots=True)
class CurrentIsovistRun:
    """Expose one current publication and its exact plotting inputs without retaining the ray index."""

    scene_id: str
    scope: Any
    inputs: IsovistInputs
    scene: IsovistScene
    raw_output: EvidencePackageOutput
    contract: Mapping
    cache_hit: bool
    cache_status: Mapping
    status: Mapping
    free_space_cache_hit: bool | None = None
    scope_seconds: float | None = None
    free_space_seconds: float | None = None
    scene_seconds: float | None = None
    visibility_seconds: float | None = None


def run_isovist_package(*, scene_id, current_owner, samples_per_group=_OMITTED,
                        observation_sampling_mode=_OMITTED,
                        tolerance_m=_OMITTED, glass_exceptions=_OMITTED, cache_dir=None, model_path=None,
                        use_cache=True):
    """Revalidate the owner even on a cache hit, then publish both target kinds together."""
    from .current_scope_entry import revalidate_entry_owner

    if not isinstance(scene_id, str) or not scene_id.strip():
        raise ValueError("scene_id must be a nonempty display label")
    if type(use_cache) is not bool:
        raise TypeError("use_cache must be boolean")
    options = dict(samples_per_group=samples_per_group, observation_sampling_mode=observation_sampling_mode,
                   tolerance_m=tolerance_m, glass_exceptions=glass_exceptions)
    sources = {key: "default" if value is _OMITTED else "request" for key, value in options.items()}
    settings = {**_DEFAULTS, **{key: value for key, value in options.items() if value is not _OMITTED}}
    observation_sampling_mode = settings["observation_sampling_mode"]
    if observation_sampling_mode not in {"cell_center", "free_component"}:
        raise ValueError("observation_sampling_mode must be cell_center or free_component")
    start = perf_counter()
    scope = revalidate_entry_owner(current_owner)
    prepared_at = perf_counter()
    prepare = getattr(current_owner, "prepare_isovist_inputs", None)
    if not callable(prepare):
        raise TypeError("current owner must implement prepare_isovist_inputs(scope)")
    # Keep timing and reuse decisions local to this invocation. Only current
    # source facts and the verified publication may contribute to the contract.
    runtime = {}
    inputs, scene, upstream = prepare(scope, observation_sampling_mode=observation_sampling_mode,
        cache_dir=cache_dir, model_path=model_path, use_cache=use_cache, runtime=runtime)
    visibility_at = perf_counter()
    if use_cache and cache_dir is None and model_path is not None:
        cache_dir = resolve_sidecar_path(model_path)
    result = _publish_prepared_isovist(scene_id, scope, inputs, scene, upstream,
        settings=settings, sources=sources, cache_dir=cache_dir if use_cache else None)
    # The visibility stage includes publishing or reconstructing the evidence.
    # Preparation outside Free Space covers IFC checks and scene extraction.
    return replace(result, free_space_cache_hit=runtime.get("free_space_cache_hit"),
                   scope_seconds=prepared_at - start, free_space_seconds=runtime.get("free_space_seconds"),
                   scene_seconds=visibility_at - prepared_at - runtime.get("free_space_seconds", 0.),
                   visibility_seconds=perf_counter() - visibility_at)


def _publish_prepared_isovist(scene_id, scope, inputs, scene, upstream, *, settings, sources, cache_dir):
    """Compute a prepared snapshot without acquiring or renewing its owner's confirmation."""
    from .isovist_cache import _run_cached_isovist

    # Only the authenticated scope and original group membership establish
    # identity. A user-facing scene label cannot certify a cached scope.
    groups = {group.id: tuple(group.member_refs) for group in scope.metric_scene.authored_groups}
    if (inputs.scope_fingerprint != scope.content_fingerprint
            or inputs.plane != scope.metric_scene.context.analysis_plane
            or inputs.observation_sampling_mode != settings["observation_sampling_mode"]
            or tuple(inputs.group_ids) != tuple(scope.admitted_group_ids)
            or scene.groups != groups):
        raise ValueError("isovist facts differ from the current confirmed scope")
    visibility = Visibility(scene, glass_exceptions=settings["glass_exceptions"], tolerance_m=settings["tolerance_m"])
    result = _run_cached_isovist(inputs, scene, visibility, free_space=upstream,
                                 samples_per_group=settings["samples_per_group"], sources=sources,
                                 cache_dir=cache_dir)
    return CurrentIsovistRun(scene_id, scope, inputs, scene, result.raw_output,
                              result.contract, result.cache_hit, result.cache_status, result.status)


__all__ = [
    "CurrentIsovistRun",
    "DEFAULT_SAMPLES_PER_GROUP",
    "run_isovist_package",
    "ALGORITHM_VERSION",
    "OUTPUT_CHANNEL",
    "OUTPUT_FUNCTION_ID",
    "OUTPUT_FUNCTION_VERSION",
    "PACKAGE_ID",
    "PARAMETER_SCHEMA",
    "SCHEMA_VERSION",
    "SOURCE_CHANNEL",
    "build_isovist_evidence_package",
    "evaluate_isovist_evidence_package",
]
