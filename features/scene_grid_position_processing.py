"""Publish one contextual centroid-recurrence discrepancy per original group."""

from __future__ import annotations

from collections.abc import Mapping
from importlib import metadata
import math

from . import group_grid_alignment_evidence_package as grid_package
from . import scene_grid_relation as scene_kernel
from . import scene_grid_relation_evidence_package as scene_package
from .field_core import (
    EvidenceChannelReference, EvidenceOutputChannel, EvidenceOutputProcessor,
    EvidenceOutputScale, EvidencePackageChannelReference, EvidencePackageOutput,
    FieldResultStatus, _json_value, deserialize_evidence_package_output,
    fingerprint_evidence_dependency,
)
from .grid_position_atlas import (
    ALGORITHM_VERSION as ATLAS_VERSION, SCHEMA_VERSION as ATLAS_SCHEMA,
    RESIDUAL_POLICY, PositionAtlasUnavailable, _original_groups, build_position_atlas,
)


CHANNEL = "centroid_recurrence_discrepancy"
PROCESSOR_VERSION = "scene-grid-centroid-recurrence-processing/1"
SOLVER_VERSION = "grid-centroid-recurrence/1"
_SOLVER_RECIPE = {
    "model": "indexed-centroid-fractional-finite-bay-L1", "gamma": 1.0,
    "objective": "sum(l_i**2)+r**2/N", "raw_attribution": "l_i+r/N",
    "dictionary": "exact-cartesian-clamped-breakpoints", "objective_scale_exponent": 20,
    "gap_target": 1e-10, "primal_feasibility_tolerance": 1e-9,
    "dual_feasibility_tolerance": 1e-9, "simplex_tolerance": 1e-12,
    "deadline_seconds": 600.0, "maximum_lp_calls": 1000, "maximum_minor_steps": 1000,
    "consecutive_stall_limit": 10, "corrected_support_extra": 2, "transient_support_extra": 3,
    "backend": "highspy/1.16.0", "solver": "simplex", "simplex_strategy": 4,
    "parallel": "off", "threads": 1, "presolve": "on", "arithmetic_guard_epsilon_multiplier": 128.0,
}
_SCALE = EvidenceOutputScale(
    meaning="Attributed fitted finite centroid recurrence discrepancy; larger means more discrepancy, not quality, confidence or physical displacement",
    scale_id="grid-centroid-recurrence-discrepancy/1", units="dimensionless", value_range=(0, 1),
    normalization_method="s_i=e_i/(1+e_i); e_i=l_i+r/N; no scene min/max or rank rescaling",
    endpoint_meanings=("Zero attributed fitted finite centroid recurrence discrepancy",
                       "Asymptotic ceiling, not a calibrated disorder endpoint"),
)
_DIAGNOSTIC_KEYS = (
    "terminal_status", "objective", "g_upper", "primal_residual", "maximum_raw_error_estimate",
    "lp_calls", "runtime_seconds", "observation_count", "bay_count", "dictionary_size", "variable_count",
    "inequality_count", "active_support", "maximum_corrected_support", "maximum_support_with_new_vertex",
    "backend_version", "error_bound_qualification", "final_oracle", "message", "phase",
)
_UNRESOLVED_STATUSES = frozenset({
    "TIME_CAP", "LP_CALL_CAP", "BACKEND_FAILURE", "NUMERICAL_STALL", "NUMERICAL_UNRESOLVED", "RESOURCE_EXHAUSTED",
    "NONFINITE_MODEL", "NONFINITE_ORACLE", "INVALID_DUAL", "PRIMAL_FEASIBILITY_FAILURE", "INVALID_GAP", "MINOR_CAP",
})


def _finite(value):
    """Reject booleans and nonfinite data at the scalar publication boundary."""
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def _versions():
    """Bind installed package metadata without importing numerical solver libraries."""
    return {"processor": PROCESSOR_VERSION, "atlas": ATLAS_VERSION, "atlas_schema": ATLAS_SCHEMA,
            "atlas_residual_policy": RESIDUAL_POLICY["version"], "solver": SOLVER_VERSION,
            **{name: metadata.version(name) for name in ("numpy", "scipy", "highspy")}}


def _scene_input(raw):
    """Authenticate the complete original manifest against retained source facts."""
    if (not isinstance(raw, EvidencePackageOutput) or raw.package_id != scene_package.PACKAGE_ID
            or raw.output_function != scene_package.OUTPUT_FUNCTION_ID
            or raw.output_function_version != scene_package.OUTPUT_FUNCTION_VERSION or len(raw.outputs) != 1):
        raise ValueError("the current scene Grid relation producer is required")
    record, = raw.outputs
    observation = record.observation
    if (record.channel != scene_kernel.CHANNEL or record.target["kind"] != "layout_scene"
            or record.target["id"] != record.target["identity"] or record.status is not FieldResultStatus.COMPUTED
            or not isinstance(observation, Mapping)
            or observation.get("algorithm_version") != scene_kernel.ALGORITHM_VERSION
            or observation.get("schema_version") != scene_kernel.SCHEMA_VERSION
            or record.provenance.get("algorithm_version") != scene_kernel.ALGORITHM_VERSION
            or record.provenance.get("schema_version") != scene_package.PACKAGE_SCHEMA):
        raise ValueError("one current top-level layout_scene/scene_grid_relation raw record is required")
    upstream = deserialize_evidence_package_output(_json_value(observation["upstream_grid_output"]))
    if (upstream.package_id != grid_package.PACKAGE_ID
            or upstream.output_function != grid_package.OUTPUT_FUNCTION_ID
            or upstream.output_function_version != grid_package.OUTPUT_FUNCTION_VERSION):
        raise ValueError("scene raw must retain the current original Grid producer")
    scene_sources = tuple(source for source in raw.source_envelopes
                          if scene_package.SOURCE_CHANNEL in source.channel_set)
    if len(scene_sources) != 1:
        raise ValueError("one original scene context source is required")
    scene_source, = scene_sources
    source_records = tuple(item for item in scene_source.value["channels"]
                           if item.channel == scene_package.SOURCE_CHANNEL)
    if (len(source_records) != 1 or scene_source.target != record.target
            or tuple(source for source in raw.source_envelopes if source is not scene_source) != upstream.source_envelopes
            or source_records[0].observation["upstream_output_identity"] != upstream.output_identity
            or source_records[0].observation["upstream_payload_fingerprint"] != observation["upstream_grid_output"]["payload_fingerprint"]):
        raise ValueError("scene context and retained original upstream sources conflict")
    references = tuple(EvidencePackageChannelReference(upstream.package_id, upstream.output_identity,
                       item.target["identity"], item.channel) for item in upstream.outputs)
    if (set(record.derived_from) != {EvidenceChannelReference.from_envelope(scene_source, scene_package.SOURCE_CHANNEL), *references}
            or len(raw.dependencies) != 1 or raw.dependencies[0].package_id != upstream.package_id
            or raw.dependencies[0].output_identity != upstream.output_identity
            or set(raw.dependencies[0].channels) != set(references)):
        raise ValueError("scene raw must retain its actual complete Grid dependency")
    inputs = grid_package._geometry_inputs(upstream.source_envelopes)
    common = inputs[0][1]["context"]
    expected_context = {**_json_value(common), "query": _json_value(inputs[0][0].query)}
    groups = {source.target["identity"]: facts for source, facts in inputs}
    if (len(groups) != len(inputs) or any(facts["context"] != common or source.query != scene_source.query
            or source.target != {"kind": "furniture_group", "id": source.target["identity"], "identity": source.target["identity"]}
            or facts["group"]["group_id"] != source.target["identity"] for source, facts in inputs)
            or _json_value(observation["grid_context"]) != expected_context
            or _json_value(record.provenance.get("analysis_plane")) != expected_context["analysis_plane"]
            or _json_value(record.provenance.get("query")) != expected_context["query"]):
        raise ValueError("scene source, plane, query, Grid or original group context conflicts")
    manifest = [{"group_id": identity, "member_ids": sorted(facts["group"]["source_refs"])}
                for identity, facts in sorted(groups.items())]
    expected_scope = {"source_identity": common["source_identity"], "analysis_plane": common["analysis_plane"],
        "query": _json_value(inputs[0][0].query), "grid_id": common["grid"]["id"], "group_members": manifest,
        "algorithm_version": scene_kernel.ALGORITHM_VERSION, "schema_version": scene_kernel.SCHEMA_VERSION}
    if _json_value(observation["source_scope"]) != _json_value(expected_scope):
        raise ValueError("the scene manifest must retain every original group and own member")
    try:
        _original_groups(observation)
    except PositionAtlasUnavailable:
        # An intact authoritative manifest remains publishable as all-target nulls.
        pass
    nodes = {node["group_id"]: node for node in observation["groups"]}
    for identity, node in nodes.items():
        original = groups[identity]["group"]
        if ((node.get("body") is not None and _json_value(node["body"]) != _json_value(original))
                or (node.get("body_fingerprint") is not None
                    and node["body_fingerprint"] != fingerprint_evidence_dependency(original))
                or (node.get("body_complete") is True and groups[identity]["body_complete"] is not True)):
            raise ValueError("scene Body facts contradict the original own-group source")
    if record.source_ids != tuple(sorted({identity for source in raw.source_envelopes for identity in source.source_ids})):
        raise ValueError("scene raw must retain the complete original source IDs")
    return record, groups, nodes


def _bindings(record, groups, nodes):
    """Keep whole-context identity and each original group's own immutable lineage."""
    context = fingerprint_evidence_dependency(record.observation)
    return {identity: {"context_fingerprint": context,
            "member_ids": sorted(facts["group"]["source_refs"]),
            "member_fingerprint": fingerprint_evidence_dependency(sorted(facts["group"]["source_refs"])),
            "body_fingerprint": fingerprint_evidence_dependency(facts["group"]),
            "anchor_fingerprint": (fingerprint_evidence_dependency(nodes[identity]["centroid_anchor"])
                if identity in nodes and nodes[identity].get("centroid_anchor") is not None else None)}
            for identity, facts in groups.items()}


def _validate_diagnostics(diagnostics, count):
    """Require the accepted numerical gates without recomputing the fitted model."""
    if (not isinstance(diagnostics, Mapping) or diagnostics.get("terminal_status") != "TARGET_REACHED"
            or any(not _finite(diagnostics.get(key)) for key in
                   ("objective", "g_upper", "primal_residual", "maximum_raw_error_estimate", "runtime_seconds"))
            or not 0 <= diagnostics["g_upper"] <= _SOLVER_RECIPE["gap_target"]
            or not 0 <= diagnostics["primal_residual"] <= _SOLVER_RECIPE["primal_feasibility_tolerance"]
            or diagnostics["objective"] < 0 or diagnostics["maximum_raw_error_estimate"] < 0
            or diagnostics["maximum_raw_error_estimate"] != math.sqrt(2 * diagnostics["g_upper"])
            or not 0 <= diagnostics["runtime_seconds"] <= _SOLVER_RECIPE["deadline_seconds"]
            or type(diagnostics.get("lp_calls")) is not int
            or not 1 <= diagnostics["lp_calls"] <= _SOLVER_RECIPE["maximum_lp_calls"]
            or diagnostics.get("observation_count") != count
            or any(type(diagnostics.get(key)) is not int or not 1 <= diagnostics[key] <= limit for key, limit in
                   (("active_support", count + 2), ("maximum_corrected_support", count + 2),
                    ("maximum_support_with_new_vertex", count + 3)))):
        raise ValueError("centroid recurrence numerical acceptance gates are not established")


def _validate_contextual_null(record, status, explanation, diagnostics):
    """Reproduce null admission and retain the solver's actual bounded failure evidence."""
    try:
        # Only null publications repeat geometric admission; computed validation never refits or rebuilds.
        build_position_atlas(_json_value(record.observation))
    except PositionAtlasUnavailable as error:
        if (status is not FieldResultStatus.NOT_AVAILABLE or diagnostics is not None
                or explanation != str(error)):
            raise ValueError("geometry null must reproduce the actual complete-context unavailability") from error
        return
    if status is FieldResultStatus.NOT_AVAILABLE:
        raise ValueError("admitted complete geometry cannot publish an unavailable-context null")
    if (not isinstance(diagnostics, Mapping)
            or diagnostics.get("terminal_status") not in _UNRESOLVED_STATUSES
            or not isinstance(diagnostics.get("message"), str) or not diagnostics["message"].strip()
            or explanation != diagnostics["terminal_status"] + ": " + diagnostics["message"]
            or type(diagnostics.get("lp_calls")) is not int
            or not 0 <= diagnostics["lp_calls"] <= _SOLVER_RECIPE["maximum_lp_calls"]
            or not _finite(diagnostics.get("runtime_seconds")) or diagnostics["runtime_seconds"] < 0
            or (diagnostics["terminal_status"] == "TIME_CAP"
                and diagnostics["runtime_seconds"] < _SOLVER_RECIPE["deadline_seconds"])
            or (diagnostics["terminal_status"] == "LP_CALL_CAP"
                and diagnostics["lp_calls"] != _SOLVER_RECIPE["maximum_lp_calls"])):
        # Early failures need calls/runtime, but may have no objective, gap or feasibility result yet.
        raise ValueError("numerical null must retain the actual terminal reason, runtime and LP-call count")


def validate_scene_grid_position_outputs(raw_output, outputs) -> None:
    """Apply identical complete-manifest semantics to fresh and saved publications."""
    outputs = tuple(outputs)
    if any(isinstance(item, EvidenceOutputChannel)
            and item.scale.scale_id == "grid-rooted-gaussian-recurrence-discrepancy/1" for item in outputs):
        from .scene_grid_gaussian_position_processing import validate_scene_grid_gaussian_position_outputs
        return validate_scene_grid_gaussian_position_outputs(raw_output, outputs)
    if any(isinstance(item, EvidenceOutputChannel)
            and item.scale.scale_id == "grid-observed-peer-centroid-discrepancy/1" for item in outputs):
        from .scene_grid_peer_position_processing import validate_scene_grid_peer_position_outputs
        return validate_scene_grid_peer_position_outputs(raw_output, outputs)
    record, groups, nodes = _scene_input(raw_output)
    if (any(not isinstance(item, EvidenceOutputChannel) for item in outputs)
            or len(outputs) != len(groups) or {item.target["identity"] for item in outputs} != set(groups)
            or len({item.target["identity"] for item in outputs}) != len(outputs)):
        raise ValueError("processed output must retain exactly every original group")
    bindings = _bindings(record, groups, nodes)
    reference = EvidencePackageChannelReference(raw_output.package_id, raw_output.output_identity,
                                               record.target["identity"], record.channel)
    versions = _versions()
    states = {item.status for item in outputs}
    if len(states) != 1 or not states <= {FieldResultStatus.COMPUTED, FieldResultStatus.NOT_AVAILABLE, FieldResultStatus.NOT_EVALUATED}:
        raise ValueError("the complete context must be computed together or explicitly null together")
    first = outputs[0].provenance
    for item in outputs:
        identity, provenance = item.target["identity"], item.provenance
        if (item.target != {"kind": "furniture_group", "id": identity, "identity": identity}
                or item.channel != CHANNEL or item.scale != _SCALE or item.derived_from != (reference,)
                or item.source_ids != record.source_ids
                or any(_json_value(provenance.get(key)) != _json_value(value) for key, value in bindings[identity].items())
                or _json_value(provenance.get("recipe_versions")) != versions
                or provenance.get("ruler") != "ordinal-bay-fraction L1" or provenance.get("descriptive_only") is not True
                or _json_value(provenance.get("measurement_scope")) != scene_kernel.MEASUREMENT_SCOPE
                or provenance.get("numerical_diagnostics") != first.get("numerical_diagnostics")
                or provenance.get("r_over_n") != first.get("r_over_n")):
            raise ValueError("processed scale, whole-context or own-group source/Body/anchor lineage is invalid")
        if item.status is FieldResultStatus.COMPUTED:
            l_i, r_over_n, e_i = (provenance.get(key) for key in ("l_i", "r_over_n", "e_i"))
            if (any(not _finite(value) for value in (l_i, r_over_n, e_i, item.observation))
                    or l_i < -_SOLVER_RECIPE["primal_feasibility_tolerance"] or r_over_n < 0 or e_i < 0
                    or not math.isclose(e_i, l_i + r_over_n, rel_tol=0, abs_tol=1e-12)
                    or item.observation != e_i / (1 + e_i) or not 0 <= item.observation <= 1
                    or nodes.get(identity, {}).get("body_complete") is not True
                    or nodes.get(identity, {}).get("centroid_anchor", {}).get("status") != "computed"):
                raise ValueError("processed numeric provenance or fixed scalar conversion is invalid")
            _validate_diagnostics(provenance.get("numerical_diagnostics"), len(groups))
        elif (item.observation is not None or any(provenance.get(key) is not None for key in ("l_i", "r_over_n", "e_i"))
              or not item.explanation.strip() or item.explanation != outputs[0].explanation):
            raise ValueError("contextual nulls require complete original scope and one explicit reason")
    if states == {FieldResultStatus.COMPUTED}:
        r = first["r_over_n"] * len(groups)
        objective = math.fsum(item.provenance["l_i"] ** 2 for item in outputs) + r * r / len(groups)
        if (not math.isclose(objective, first["numerical_diagnostics"]["objective"], rel_tol=1e-12, abs_tol=1e-12)
                or not math.isclose(math.fsum(item.provenance["e_i"] for item in outputs),
                    math.fsum(item.provenance["l_i"] for item in outputs) + r, rel_tol=0,
                    abs_tol=_SOLVER_RECIPE["primal_feasibility_tolerance"])):
            raise ValueError("processed profile objective or complete raw sum identity conflicts")
    else:
        _validate_contextual_null(record, outputs[0].status, outputs[0].explanation,
                                  first.get("numerical_diagnostics"))


def _summaries(raw, parameters):
    """Fit one complete scene and retain every original group through failure paths."""
    record, groups, nodes = _scene_input(raw)
    bindings = _bindings(record, groups, nodes)
    status, reason, result = FieldResultStatus.COMPUTED, "", None
    try:
        # The retained JSON atlas consumes detached lists, while publication freezes them as tuples.
        atlas = build_position_atlas(_json_value(record.observation))
    except PositionAtlasUnavailable as error:
        status, reason = FieldResultStatus.NOT_AVAILABLE, str(error)
    else:
        # Solver dependencies are imported only for an explicit, admitted processing request.
        from . import grid_position_recurrence as solver
        if solver.ALGORITHM_VERSION != SOLVER_VERSION or dict(solver.NUMERICAL_RECIPE) != parameters["solver_recipe"]:
            raise ValueError("the accepted solver recipe differs from the configured processing identity")
        try:
            result = solver.solve_centroid_recurrence([group["canonical_xy"] for group in atlas["groups"]], atlas["origins"])
        except solver.CentroidRecurrenceUnresolved as error:
            status, reason, result = FieldResultStatus.NOT_EVALUATED, str(error), error.diagnostics
    diagnostics = None if result is None else {"terminal_status": result["status"],
        **{key: result[key] for key in _DIAGNOSTIC_KEYS if key in result}}
    if status is FieldResultStatus.COMPUTED:
        _validate_diagnostics(diagnostics, len(groups))
        l_values, e_values, r = result["profile_l"], result["raw_vector"], result["profile_r"]
        if (len(l_values) != len(groups) or len(e_values) != len(groups) or not _finite(r) or r < 0
                or any(not _finite(value) for value in (*l_values, *e_values)) or any(value < 0 for value in e_values)
                or result.get("algorithm_version") != SOLVER_VERSION
                or result.get("numerical_recipe") != parameters["solver_recipe"]):
            raise ValueError("solver output does not retain the accepted complete numerical contract")
    outputs = []
    reference = EvidencePackageChannelReference(raw.package_id, raw.output_identity, record.target["identity"], record.channel)
    for index, identity in enumerate(sorted(groups)):
        l_i, r_over_n, e_i = ((float(l_values[index]), float(r / len(groups)), float(e_values[index]))
                              if status is FieldResultStatus.COMPUTED else (None, None, None))
        outputs.append(EvidenceOutputChannel(
            target={"kind": "furniture_group", "id": identity, "identity": identity}, channel=CHANNEL,
            observation=None if e_i is None else e_i / (1 + e_i), status=status, scale=_SCALE,
            derived_from=(reference,), source_ids=record.source_ids, explanation=reason,
            provenance={**bindings[identity], "l_i": l_i, "r_over_n": r_over_n, "e_i": e_i,
                "numerical_diagnostics": diagnostics, "recipe_versions": parameters["recipe_versions"],
                "ruler": "ordinal-bay-fraction L1", "descriptive_only": True,
                "measurement_scope": scene_kernel.MEASUREMENT_SCOPE},
        ))
    validate_scene_grid_position_outputs(raw, outputs)
    return tuple(outputs)


def build_scene_grid_position_processor(*, method="legacy") -> EvidenceOutputProcessor:
    """Configure the fixed descriptive discrepancy without loading numerical solvers."""
    if method == "peer-bay":
        from .scene_grid_peer_position_processing import build_scene_grid_peer_position_processor
        return build_scene_grid_peer_position_processor()
    if method == "rooted-gaussian":
        from .scene_grid_gaussian_position_processing import build_scene_grid_gaussian_position_processor
        return build_scene_grid_gaussian_position_processor()
    if method != "legacy":
        raise ValueError("method must be 'legacy', 'peer-bay' or 'rooted-gaussian'")
    return EvidenceOutputProcessor(
        function_id="scene_grid_centroid_recurrence", version=PROCESSOR_VERSION, function=_summaries,
        parameters={"recipe_versions": _versions(), "solver_recipe": _SOLVER_RECIPE,
                    "atlas_residual_policy": RESIDUAL_POLICY, "output_scale": _json_value(_SCALE)},
    )


__all__ = ["build_scene_grid_position_processor", "validate_scene_grid_position_outputs"]
