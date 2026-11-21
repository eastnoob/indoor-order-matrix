"""Publish source-bound observed-peer centroid position/layout discrepancy."""

from __future__ import annotations

from collections.abc import Mapping
from importlib import metadata
import math

from .field_core import (
    EvidenceOutputChannel, EvidenceOutputProcessor, EvidenceOutputScale,
    EvidencePackageChannelReference, FieldResultStatus, _json_value,
    fingerprint_evidence_dependency,
)
from .grid_position_atlas import (
    ALGORITHM_VERSION as ATLAS_VERSION, SCHEMA_VERSION as ATLAS_SCHEMA,
    RESIDUAL_POLICY, PositionAtlasUnavailable, build_position_atlas,
)
from .scene_grid_position_processing import CHANNEL, _bindings, _finite, _scene_input


PROCESSOR_VERSION = "scene-grid-observed-peer-processing/1"
SOLVER_VERSION = "grid-peer-bay-rooted-recurrence/1"
SCALE_ID = "grid-observed-peer-centroid-discrepancy/1"
_SOLVER_RECIPE = {
    "formula": "min_injection_max_anchor_mean_relative_L1",
    "peer_policy": "all_other_unambiguous_occupied_bays_with_at_least_source_count",
    "boundary_policy": "ambiguous_context_null", "deadline_seconds": 10.0,
    "maximum_candidate_roots": 10000,
}
_INPUT_ADMISSION_POLICY = {
    "version": "scene-grid-observed-peer-atlas-membership/1",
    "membership": "authenticated_atlas_covering_cell_ids",
    "coordinate_handoff": "clamp_to_covering_chart_intersection_only_within_atlas_affine_residual",
    "remaining_membership_conflict": "complete_context_unavailable",
}
MEASUREMENT_SCOPE = {
    "centroid_anchor": True, "full_body_relation": False,
    "reference": "observed peer bay centroid layouts",
    "larger_peer_reading": "observed subset compatibility, not complete equal-count recurrence",
    "continuity": "fixed context inventories only; axis crossings can change contexts and peers",
    "boundary_policy": "exact shared-axis anchors and their contexts are unavailable",
    "quality_design_intent_or_calibrated_D": False,
}
_SCALE = EvidenceOutputScale(
    meaning="Rooted observed-peer centroid position/layout discrepancy; larger means more discrepancy, not quality, intent or calibrated D",
    scale_id=SCALE_ID, units="dimensionless", value_range=(0, 1),
    normalization_method="s_i=e_i/2; mean admitted observed-peer rooted L1 discrepancy; no scene min/max or rank rescaling",
    endpoint_meanings=("Zero discrepancy against every admitted observed peer layout",
                       "Unit-square rooted L1 discrepancy bound; not a calibrated disorder endpoint"),
)
_UNRESOLVED_STATUSES = frozenset({"TIME_CAP", "CANDIDATE_ROOT_CAP", "NUMERICAL_UNRESOLVED"})
_DIAGNOSTIC_KEYS = ("assignment_calls", "candidate_roots", "runtime_seconds", "observation_count",
    "bay_count", "planned_candidate_roots", "message", "reason")


def _versions():
    """Bind installed metadata without importing the numerical comparison kernel."""
    return {"processor": PROCESSOR_VERSION, "atlas": ATLAS_VERSION, "atlas_schema": ATLAS_SCHEMA,
        "atlas_residual_policy": RESIDUAL_POLICY["version"], "solver": SOLVER_VERSION,
        "input_admission": _INPUT_ADMISSION_POLICY["version"],
        **{name: metadata.version(name) for name in ("numpy", "scipy")}}


def _atlas_context(atlas):
    """Preserve physical cell coverage through the binary64 chart handoff."""
    original = [row["canonical_xy"] for row in atlas["groups"]]
    points, origins = [list(point) for point in original], atlas["origins"]
    by_origin = {tuple(origin): bay for bay, origin in enumerate(origins)}
    by_cell = {chart["cell_id"]: by_origin[tuple(chart["origin"])] for chart in atlas["charts"]}
    physical_memberships = [sorted(by_cell[cell] for cell in row["covering_cell_ids"])
        for row in atlas["groups"]]
    for index, member in enumerate(physical_memberships):
        if not member:
            raise PositionAtlasUnavailable("peer_anchor_has_no_authenticated_covering_cell:" + atlas["groups"][index]["group_id"])
        for axis in range(2):
            lower = max(origins[bay][axis] for bay in member)
            upper = min(origins[bay][axis] + 1 for bay in member)
            value = min(max(points[index][axis], lower), upper)
            # Actual physical coverage, not an epsilon neighborhood, establishes a shared-axis constraint.
            if lower > upper or abs(value - points[index][axis]) > RESIDUAL_POLICY["affine_absolute"]:
                raise PositionAtlasUnavailable("peer_anchor_chart_intersection_is_unavailable:" + atlas["groups"][index]["group_id"])
            points[index][axis] = value
    memberships = [[] for _ in points]
    contexts = []
    for bay, origin in enumerate(origins):
        indices = [index for index, point in enumerate(points)
            if all(0 <= point[axis] - origin[axis] <= 1 for axis in range(2))]
        contexts.append({"origin": list(origin), "group_indices": indices, "ambiguous": False})
        for index in indices:
            memberships[index].append(bay)
    if memberships != physical_memberships:
        raise PositionAtlasUnavailable("peer_canonical_membership_conflicts_with_authenticated_physical_coverage")
    for member in memberships:
        if len(member) > 1:
            for bay in member:
                contexts[bay]["ambiguous"] = True
    binding = {"atlas_fingerprint": fingerprint_evidence_dependency(atlas),
        "group_ids": [row["group_id"] for row in atlas["groups"]],
        "canonical_xy": original, "solver_canonical_xy": points, "origins": origins,
        "input_admission_policy": _INPUT_ADMISSION_POLICY}
    return contexts, memberships, binding


def _row_context(index, contexts, memberships):
    """Declare the exact directed peer set and reason before considering numbers."""
    member = memberships[index]
    bay = member[0] if len(member) == 1 else None
    source = contexts[bay] if bay is not None else None
    skipped = ([] if source is None else [candidate["origin"] for other, candidate in enumerate(contexts)
        if other != bay and 0 < len(candidate["group_indices"]) < len(source["group_indices"])])
    peers = ([] if source is None or source["ambiguous"] else [candidate for other, candidate in enumerate(contexts)
        if other != bay and not candidate["ambiguous"]
        and len(candidate["group_indices"]) >= len(source["group_indices"])])
    reason = ""
    if source is None or source["ambiguous"]:
        reason = "ambiguous_bay_context"
    elif not peers:
        reason = ("ambiguous_bay_context" if any(candidate["ambiguous"]
            and len(candidate["group_indices"]) >= len(source["group_indices"]) for candidate in contexts)
            else "no_compatible_observed_peer")
    return source, peers, skipped, reason


def _expected_work(contexts):
    """Count the complete candidate inventory independently of solver diagnostics."""
    calls = roots = 0
    for source in contexts:
        count = len(source["group_indices"])
        if not count or source["ambiguous"]:
            continue
        candidates = count * sum(len(peer["group_indices"]) for peer in contexts
            if peer is not source and not peer["ambiguous"] and len(peer["group_indices"]) >= count)
        roots += candidates
        if count > 1:
            calls += candidates
    return calls, roots


def _validate_diagnostics(diagnostics, count, bays, contexts):
    """Trust terminal solver evidence while checking measured work and resource gates."""
    if (not isinstance(diagnostics, Mapping)
            or diagnostics.get("terminal_status") not in {"TARGET_REACHED", *_UNRESOLVED_STATUSES}
            or any(type(diagnostics.get(key)) is not int or diagnostics[key] < 0
                for key in ("assignment_calls", "candidate_roots"))
            or diagnostics["assignment_calls"] > diagnostics["candidate_roots"]
            or diagnostics["candidate_roots"] > _SOLVER_RECIPE["maximum_candidate_roots"]
            or not _finite(diagnostics.get("runtime_seconds")) or diagnostics["runtime_seconds"] < 0
            or type(diagnostics.get("observation_count")) is not int or diagnostics["observation_count"] != count
            or type(diagnostics.get("bay_count")) is not int or diagnostics["bay_count"] != bays):
        raise ValueError("observed-peer numerical diagnostics are incomplete or invalid")
    status = diagnostics["terminal_status"]
    calls, roots = _expected_work(contexts)
    if diagnostics["assignment_calls"] > calls or diagnostics["candidate_roots"] > roots:
        raise ValueError("observed-peer measured work exceeds the actual candidate inventory")
    if status == "TARGET_REACHED":
        if (diagnostics["runtime_seconds"] > _SOLVER_RECIPE["deadline_seconds"]
                or diagnostics["assignment_calls"] != calls or diagnostics["candidate_roots"] != roots):
            raise ValueError("observed-peer successful diagnostics conflict with the complete candidate inventory")
    elif (not isinstance(diagnostics.get("message"), str) or not diagnostics["message"].strip()
            or (status == "TIME_CAP" and diagnostics["runtime_seconds"] < _SOLVER_RECIPE["deadline_seconds"])
            or (status == "CANDIDATE_ROOT_CAP" and (type(diagnostics.get("planned_candidate_roots")) is not int
                or diagnostics["planned_candidate_roots"] != roots
                or roots <= _SOLVER_RECIPE["maximum_candidate_roots"]))):
        raise ValueError("observed-peer null must retain the actual terminal reason and bounded work")


def _close(actual, expected):
    """Allow only binary64 arithmetic residuals in saved rooted cost witnesses."""
    return _finite(actual) and math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-12)


def _same(actual, expected):
    """Compare structured references without treating boolean indices as integers."""
    return fingerprint_evidence_dependency(actual) == fingerprint_evidence_dependency(expected)


def _validate_comparison(comparison, index, source, peer, points):
    """Authenticate a complete injective witness and recompute its reported costs."""
    source_indices, peer_indices = source["group_indices"], peer["group_indices"]
    matched = comparison.get("matched_peer_indices") if isinstance(comparison, Mapping) else None
    if (not isinstance(comparison, Mapping) or not _same(comparison.get("peer_origin"), peer["origin"])
            or not _same(comparison.get("source_indices"), source_indices)
            or not _same(comparison.get("peer_indices"), peer_indices)
            or not isinstance(matched, (list, tuple)) or len(matched) != len(source_indices)
            or any(type(value) is not int or value not in peer_indices for value in matched)
            or len(set(matched)) != len(matched)
            or comparison.get("root_peer_index") != matched[source_indices.index(index)]
            or type(comparison.get("root_peer_index")) is not int
            or not _same(comparison.get("unused_peer_indices"), [value for value in peer_indices if value not in matched])):
        raise ValueError("observed-peer witness must inject every actual source into distinct actual peer occurrences")
    root = matched[source_indices.index(index)]
    anchor = math.fsum(abs((points[index][axis] - source["origin"][axis])
        - (points[root][axis] - peer["origin"][axis])) for axis in range(2))
    relative = (math.fsum(math.fsum(abs((points[k][axis] - points[index][axis])
        - (points[donor][axis] - points[root][axis])) for axis in range(2))
        for k, donor in zip(source_indices, matched) if k != index) / (len(source_indices) - 1)
        if len(source_indices) > 1 else 0.0)
    if (not _close(comparison.get("anchor_cost"), anchor)
            or not _close(comparison.get("relative_cost"), relative)
            or not _close(comparison.get("raw"), max(anchor, relative))
            or not 0 <= comparison["raw"] <= 2):
        raise ValueError("observed-peer rooted witness arithmetic is invalid")


def validate_scene_grid_peer_position_outputs(raw_output, outputs) -> None:
    """Validate fresh and saved peer publications without rerunning numerical solving."""
    record, groups, nodes = _scene_input(raw_output)
    outputs = tuple(outputs)
    if (any(not isinstance(row, EvidenceOutputChannel) for row in outputs)
            or len(outputs) != len(groups) or {row.target["identity"] for row in outputs} != set(groups)
            or len({row.target["identity"] for row in outputs}) != len(outputs)):
        raise ValueError("processed output must retain exactly every original group")
    bindings, versions = _bindings(record, groups, nodes), _versions()
    reference = EvidencePackageChannelReference(raw_output.package_id, raw_output.output_identity,
        record.target["identity"], record.channel)
    try:
        # Lightweight admission authenticates saved peer memberships; no numerical optimum is refitted.
        atlas = build_position_atlas(_json_value(record.observation))
        contexts, memberships, atlas_binding = _atlas_context(atlas)
    except PositionAtlasUnavailable as error:
        atlas, unavailable_reason = None, str(error)
        contexts, memberships, atlas_binding = None, None, None
    first_diagnostics = outputs[0].provenance.get("numerical_diagnostics")
    terminal = first_diagnostics.get("terminal_status") if isinstance(first_diagnostics, Mapping) else None
    if atlas is not None:
        _validate_diagnostics(first_diagnostics, len(groups), len(atlas["origins"]), contexts)
    for row in outputs:
        identity, provenance = row.target["identity"], row.provenance
        if (row.target != {"kind": "furniture_group", "id": identity, "identity": identity}
                or row.channel != CHANNEL or row.scale != _SCALE or row.derived_from != (reference,)
                or row.source_ids != record.source_ids
                or any(_json_value(provenance.get(key)) != _json_value(value) for key, value in bindings[identity].items())
                or _json_value(provenance.get("recipe_versions")) != versions
                or provenance.get("ruler") != "ordinal-bay-fraction L1" or provenance.get("descriptive_only") is not True
                or _json_value(provenance.get("measurement_scope")) != MEASUREMENT_SCOPE
                or not _same(provenance.get("atlas_binding"), atlas_binding)
                or not _same(provenance.get("reference_contexts"), contexts)
                or provenance.get("numerical_diagnostics") != first_diagnostics):
            raise ValueError("observed-peer scale, complete context or own-group source/Body/anchor binding is invalid")
        if atlas is None:
            if (row.status is not FieldResultStatus.NOT_AVAILABLE or row.explanation != unavailable_reason
                    or row.observation is not None or provenance.get("e_i") is not None
                    or provenance.get("peer_comparison") is not None or first_diagnostics is not None):
                raise ValueError("geometry null must reproduce the actual complete-context unavailability")
            continue
        if terminal in _UNRESOLVED_STATUSES:
            if (row.status is not FieldResultStatus.NOT_EVALUATED or row.observation is not None
                    or provenance.get("e_i") is not None or provenance.get("peer_comparison") is not None
                    or row.explanation != terminal + ": " + first_diagnostics["message"]):
                raise ValueError("numerical null must retain its actual complete terminal evidence")
            continue
        index = atlas_binding["group_ids"].index(identity)
        source, peers, skipped, reason = _row_context(index, contexts, memberships)
        group = provenance.get("peer_comparison")
        comparisons = group.get("comparisons") if isinstance(group, Mapping) else None
        if (not isinstance(group, Mapping) or type(group.get("index")) is not int or group["index"] != index
                or not _same(group.get("context_origin"), None if source is None else source["origin"])
                or group.get("reason") != reason
                or not _same(group.get("skipped_smaller_peer_origins"), skipped)
                or not isinstance(comparisons, (list, tuple)) or len(comparisons) != len(peers)):
            raise ValueError("observed-peer row must retain its actual source context and complete admitted peer set")
        if reason:
            if (row.status is not FieldResultStatus.NOT_EVALUATED or row.observation is not None
                    or provenance.get("e_i") is not None or row.explanation != reason):
                raise ValueError("unavailable observed comparison must remain an exact reasoned null")
            continue
        for comparison, peer in zip(comparisons, peers):
            _validate_comparison(comparison, index, source, peer, atlas_binding["solver_canonical_xy"])
        raw = math.fsum(comparison["raw"] for comparison in comparisons) / len(comparisons)
        e_i = provenance.get("e_i")
        if (row.status is not FieldResultStatus.COMPUTED or row.explanation or not _finite(e_i) or not 0 <= e_i <= 2
                or not _close(e_i, raw) or not _finite(row.observation) or row.observation != e_i / 2
                or not 0 <= row.observation <= 1):
            raise ValueError("observed-peer raw average or fixed half conversion is invalid")


def _summaries(raw, parameters):
    """Compare the complete scene once and retain every original group through nulls."""
    record, groups, nodes = _scene_input(raw)
    bindings = _bindings(record, groups, nodes)
    status, reason, result, atlas = FieldResultStatus.COMPUTED, "", None, None
    try:
        atlas = build_position_atlas(_json_value(record.observation))
        contexts, _, atlas_binding = _atlas_context(atlas)
    except PositionAtlasUnavailable as error:
        status, reason, atlas = FieldResultStatus.NOT_AVAILABLE, str(error), None
        contexts, atlas_binding = None, None
    else:
        # Numerical dependencies load only after explicit processing and geometric admission.
        from . import grid_position_peer_recurrence as solver
        if solver.ALGORITHM_VERSION != SOLVER_VERSION or dict(solver.NUMERICAL_RECIPE) != parameters["solver_recipe"]:
            raise ValueError("observed-peer numerical recipe conflicts with the configured processing identity")
        try:
            result = solver.solve_peer_bay_recurrence(atlas_binding["solver_canonical_xy"], atlas["origins"])
        except solver.PeerRecurrenceUnresolved as error:
            status, reason = FieldResultStatus.NOT_EVALUATED, str(error)
            result = {**error.diagnostics, "observation_count": len(groups), "bay_count": len(atlas["origins"])}
        else:
            if (result.get("status") != "TARGET_REACHED" or result.get("algorithm_version") != SOLVER_VERSION
                    or result.get("numerical_recipe") != parameters["solver_recipe"]
                    or len(result.get("raw_vector", ())) != len(groups) or len(result.get("groups", ())) != len(groups)):
                raise ValueError("observed-peer solver returned an invalid complete numerical contract")
    diagnostics = (None if result is None else {"terminal_status": result["status"],
        **{key: result[key] for key in _DIAGNOSTIC_KEYS if key in result}})
    if status is FieldResultStatus.COMPUTED and _json_value(result.get("contexts")) != contexts:
        raise ValueError("observed-peer solver context inventory conflicts with actual atlas membership")
    reference = EvidencePackageChannelReference(raw.package_id, raw.output_identity, record.target["identity"], record.channel)
    outputs = []
    for index, identity in enumerate(sorted(groups)):
        e_i, comparison, row_status, explanation = None, None, status, reason
        if status is FieldResultStatus.COMPUTED:
            e_i, comparison = result["raw_vector"][index], result["groups"][index]
            if comparison["reason"]:
                row_status, explanation = FieldResultStatus.NOT_EVALUATED, comparison["reason"]
        outputs.append(EvidenceOutputChannel(
            target={"kind": "furniture_group", "id": identity, "identity": identity}, channel=CHANNEL,
            observation=None if e_i is None else e_i / 2, status=row_status, scale=_SCALE,
            derived_from=(reference,), source_ids=record.source_ids, explanation=explanation,
            provenance={**bindings[identity], "e_i": e_i, "peer_comparison": comparison,
                "numerical_diagnostics": diagnostics, "recipe_versions": parameters["recipe_versions"],
                "ruler": "ordinal-bay-fraction L1", "descriptive_only": True, "measurement_scope": MEASUREMENT_SCOPE,
                "reference_contexts": contexts, "atlas_binding": atlas_binding},
        ))
    validate_scene_grid_peer_position_outputs(raw, outputs)
    return tuple(outputs)


def build_scene_grid_peer_position_processor() -> EvidenceOutputProcessor:
    """Configure the fixed observed-peer method without importing numerical solvers."""
    return EvidenceOutputProcessor(function_id="scene_grid_observed_peer_recurrence", version=PROCESSOR_VERSION,
        function=_summaries, parameters={"recipe_versions": _versions(), "solver_recipe": _SOLVER_RECIPE,
            "atlas_residual_policy": RESIDUAL_POLICY, "input_admission_policy": _INPUT_ADMISSION_POLICY,
            "output_scale": _json_value(_SCALE)})


__all__ = ["build_scene_grid_peer_position_processor", "validate_scene_grid_peer_position_outputs"]
