"""Check whole-scene centroid processing and its authentic original-group port."""

from dataclasses import replace
import json
import math

import pytest

from ..features import grid_position_recurrence as solver
from ..features import group_grid_alignment_evidence_package as grid_package
from ..features import scene_grid_position_processing as processing
from ..features import scene_grid_relation_evidence_package as scene_package
from ..features.field_core import (
    EvidencePackage, EvidencePackageChannelReference, FieldResultStatus, _json_value,
    deserialize_evidence_processed_output, serialize_evidence_package_output, serialize_evidence_processed_output,
)
from ..features.group_distance import GroupProjection
from .test_group_grid_alignment_package_contract import synthetic_frame_inputs


@pytest.fixture
def position_inputs(synthetic_frame_inputs):
    """Build two actual finite source bays and two original complete groups."""
    inputs = synthetic_frame_inputs
    grid = inputs["grid"]
    provenance = _json_value(grid.provenance)
    provenance["world_transform"] = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    first = next(axis for axis in inputs["axes"] if axis.id == "v0")
    facts = {**first.provenance, "curve_source_id": "curve:v5"}
    middle = replace(first, id="v5", source_id="source:v5", branch_identifier="v5",
                     curve_points=((5, 0, 0), (5, 10, 0)), provenance=facts)
    provenance["declared_axes"]["VAxes"].append({"axis_id": "v5", "source_id": "source:v5",
        "list_identifier": "VAxes", "extraction_status": "computed", **facts})
    second = GroupProjection("second", ({"exterior": ((7, 6), (8, 6), (8, 7), (7, 7)), "holes": ()},),
                             ("member:second",))
    return {**inputs, "grid": replace(grid, axis_refs=(*grid.axis_refs, "v5"), provenance=provenance),
        "axes": (*inputs["axes"], middle), "groups": (*inputs["groups"], second), "axis_envelopes": (),
        "group_completeness": {"group": True, "second": True}}


@pytest.fixture
def position_arguments(position_inputs):
    """Authenticate real upstream records separately from their source fixture facts."""
    return _arguments(position_inputs)


def _arguments(inputs):
    """Prepare an authenticated upstream result without importing lifecycle test fixtures."""
    grid = grid_package.run_group_grid_alignment_package_from_retained_facts(**inputs)
    return {"grid_result": grid, "scene_id": "mathematical-scene",
        "current_grid_sources": grid["raw_output"].source_envelopes,
        "current_grid_contract": grid["contract"], "package_planes": inputs["package_planes"]}


def _unused(sources):
    """Reject accidental producer execution while exercising the processing port."""
    raise AssertionError("processing must not invoke a raw producer")


def _package(processor=None):
    """Configure the existing template against the authentic scene producer IDs."""
    return EvidencePackage(scene_package.PACKAGE_ID, scene_package.OUTPUT_FUNCTION_ID,
        scene_package.OUTPUT_FUNCTION_VERSION, _unused,
        output_processor=processor or processing.build_scene_grid_position_processor())


def _raw(arguments):
    """Obtain the actual top-level publication before applying a transform."""
    return scene_package.run_scene_grid_relation_package_from_retained_facts(**arguments)["raw_output"]


def _change_relation(raw, change):
    """Alter one retained observation without silently changing the original sources."""
    record, = raw.outputs
    observation = _json_value(record.observation)
    change(observation)
    return replace(raw, outputs=(replace(record, observation=observation),))


def _known_result(count=2):
    """Return an explicit accepted profile for independent scalar-conversion checks."""
    l_values, r = [float(index) for index in range(count)], float(count)
    return {"status": "TARGET_REACHED", "algorithm_version": solver.ALGORITHM_VERSION,
        "numerical_recipe": dict(solver.NUMERICAL_RECIPE), "profile_l": l_values, "profile_r": r,
        "raw_vector": [value + 1 for value in l_values], "objective": sum(value * value for value in l_values) + count,
        "g_upper": 0.0, "primal_residual": 0.0, "maximum_raw_error_estimate": 0.0, "lp_calls": 1,
        "runtime_seconds": 0.0, "observation_count": count, "bay_count": 2, "dictionary_size": 4,
        "active_support": 1, "maximum_corrected_support": 1, "maximum_support_with_new_vertex": 1}


def _known_fit(*args):
    """Supply an explicit fixed accepted profile without depending on fit geometry."""
    return _known_result()


def _null_rows(rows, *, numerical=False, diagnostics=None, explanation=None):
    """Create a complete semantic null candidate while retaining original lineage."""
    if numerical and diagnostics is None:
        diagnostics = {"terminal_status": "TIME_CAP", "message": "bounded control",
                       "runtime_seconds": 600.1, "lp_calls": 1}
    reason = explanation or (str(diagnostics.get("terminal_status")) + ": " + str(diagnostics.get("message"))
                             if numerical else "invented unavailable geometry")
    return tuple(replace(row, observation=None, explanation=reason,
        status=FieldResultStatus.NOT_EVALUATED if numerical else FieldResultStatus.NOT_AVAILABLE,
        provenance={**row.provenance, "l_i": None, "r_over_n": None, "e_i": None,
                    "numerical_diagnostics": diagnostics}) for row in rows)


def test_one_actual_scene_record_retargets_every_original_group(position_arguments, monkeypatch):
    """The public port retains full scope and applies only the fixed e/(1+e) map."""
    raw = _raw(position_arguments)
    before = serialize_evidence_package_output(raw)
    calls, atlases = [], []
    build_atlas = processing.build_position_atlas

    def atlas(observation):
        """Count admission so one complete processing request builds one atlas."""
        atlases.append(observation)
        return build_atlas(observation)

    def solve(points, origins):
        """Record the one complete fit rather than accepting per-group solves."""
        calls.append((points, origins))
        return _known_result()

    monkeypatch.setattr(solver, "solve_centroid_recurrence", solve)
    monkeypatch.setattr(processing, "build_position_atlas", atlas)
    result = _package().process_output(raw, package_freshness="fresh")
    assert result.error_code is None, result.explanation
    assert len(calls) == 1 and len(calls[0][0]) == len(calls[0][1]) == 2
    assert len(atlases) == 1
    assert [item.target["identity"] for item in result.outputs] == ["group", "second"]
    assert [item.observation for item in result.outputs] == [1 / 2, 2 / 3]
    reference = EvidencePackageChannelReference(raw.package_id, raw.output_identity,
                                                "mathematical-scene", "scene_grid_relation")
    for item in result.outputs:
        assert item.target == {"kind": "furniture_group", "id": item.target["identity"], "identity": item.target["identity"]}
        assert item.channel == "centroid_recurrence_discrepancy" and item.derived_from == (reference,)
        assert item.scale.scale_id == "grid-centroid-recurrence-discrepancy/1"
        assert item.scale.units == "dimensionless" and item.scale.value_range == (0, 1)
        assert item.source_ids == raw.outputs[0].source_ids
        assert item.provenance["e_i"] == item.provenance["l_i"] + item.provenance["r_over_n"]
        assert item.provenance["member_ids"] == (("member:a", "member:b") if item.target["id"] == "group" else ("member:second",))
    processing.validate_scene_grid_position_outputs(raw, result.outputs)
    saved = json.loads(json.dumps(serialize_evidence_processed_output(result), allow_nan=False))
    assert deserialize_evidence_processed_output(saved, raw_output=raw) == result
    assert serialize_evidence_package_output(raw) == before


@pytest.mark.parametrize("fault", ("geometry", "missing_runtime", "missing_calls", "negative_runtime", "boolean_runtime",
    "fractional_calls", "boolean_calls", "negative_calls", "too_many_calls", "premature_time_cap", "premature_lp_cap",
    "missing_message", "wrong_reason"))
def test_complete_null_forgery_cannot_hide_admitted_or_underdescribed_context(position_arguments, monkeypatch, fault):
    """Complete target bindings do not establish unavailable geometry or measured numerical failure."""
    raw = _raw(position_arguments)
    monkeypatch.setattr(solver, "solve_centroid_recurrence", _known_fit)
    rows = _package().process_output(raw, package_freshness="fresh").outputs
    diagnostics = {"terminal_status": "TIME_CAP", "message": "bounded control", "runtime_seconds": 600.1, "lp_calls": 1}
    if fault.startswith("missing_"):
        diagnostics.pop({"missing_runtime": "runtime_seconds", "missing_calls": "lp_calls", "missing_message": "message"}[fault])
    elif fault != "geometry" and fault != "wrong_reason":
        key, value = {"negative_runtime": ("runtime_seconds", -1), "boolean_runtime": ("runtime_seconds", True),
            "fractional_calls": ("lp_calls", 1.5), "boolean_calls": ("lp_calls", True),
            "negative_calls": ("lp_calls", -1), "too_many_calls": ("lp_calls", 1001),
            "premature_time_cap": ("runtime_seconds", 1), "premature_lp_cap": ("terminal_status", "LP_CALL_CAP")}[fault]
        diagnostics[key] = value
    explanation = "invented reason" if fault == "wrong_reason" else None
    candidate = _null_rows(rows, numerical=fault != "geometry", diagnostics=None if fault == "geometry" else diagnostics,
                           explanation=explanation)
    with pytest.raises(ValueError):
        processing.validate_scene_grid_position_outputs(raw, candidate)


@pytest.mark.parametrize("numerical", (False, True))
def test_null_semantics_reproduce_actual_unavailable_reason(position_arguments, numerical):
    """Unavailable raw admits only its exact geometry reason, never a numerical-failure claim."""
    def unavailable(observation):
        """Make actual finite chart support unavailable without changing original scope."""
        observation["grid_reference"] = None

    raw = _change_relation(_raw(position_arguments), unavailable)
    rows = _package().process_output(raw, package_freshness="fresh").outputs
    assert len(rows) == 2 and rows[0].status is FieldResultStatus.NOT_AVAILABLE
    candidate = _null_rows(rows, numerical=numerical)
    with pytest.raises(ValueError):
        processing.validate_scene_grid_position_outputs(raw, candidate)


def test_computed_publication_validation_never_rebuilds_atlas_or_solves(position_arguments, monkeypatch):
    """Computed plotting and saved-hit validation remain independent of geometric or numerical reruns."""
    raw = _raw(position_arguments)
    monkeypatch.setattr(solver, "solve_centroid_recurrence", _known_fit)
    rows = _package().process_output(raw, package_freshness="fresh").outputs

    def forbidden(*args):
        """Expose an unnecessary recomputation after a computed publication exists."""
        raise AssertionError("computed validation cannot rebuild or solve")

    monkeypatch.setattr(processing, "build_position_atlas", forbidden)
    monkeypatch.setattr(solver, "solve_centroid_recurrence", forbidden)
    processing.validate_scene_grid_position_outputs(raw, rows)


@pytest.mark.parametrize("fault", ("missing_row", "target", "channel", "scale", "lineage", "members", "member_hash",
                                  "body", "anchor", "context", "source_ids", "component", "scalar", "diagnostics", "mixed_null"))
def test_same_validator_rejects_semantic_forgeries(position_arguments, monkeypatch, fault):
    """Valid generic checksums and lineage cannot admit a package-semantic forgery."""
    raw = _raw(position_arguments)
    monkeypatch.setattr(solver, "solve_centroid_recurrence", _known_fit)
    result = _package().process_output(raw, package_freshness="fresh")
    rows = list(result.outputs)
    first = rows[0]
    if fault == "missing_row":
        rows.pop()
    elif fault == "target":
        rows[0] = replace(first, target={**first.target, "kind": "layout_scene"})
    elif fault == "channel":
        rows[0] = replace(first, channel="other")
    elif fault == "scale":
        rows[0] = replace(first, scale=replace(first.scale, normalization_method="rank"))
    elif fault == "lineage":
        rows[0] = replace(first, derived_from=(replace(first.derived_from[0], target_identity="group"),))
    elif fault == "source_ids":
        rows[0] = replace(first, source_ids=("own-only",))
    elif fault == "scalar":
        rows[0] = replace(first, observation=.1)
    elif fault == "mixed_null":
        rows[0] = replace(first, observation=None, status=FieldResultStatus.NOT_AVAILABLE, explanation="missing")
    else:
        key = {"members": "member_ids", "member_hash": "member_fingerprint", "body": "body_fingerprint",
               "anchor": "anchor_fingerprint", "context": "context_fingerprint", "component": "e_i",
               "diagnostics": "numerical_diagnostics"}[fault]
        value = ("foreign",) if fault == "members" else -1 if fault == "component" else {}
        rows[0] = replace(first, provenance={**first.provenance, key: value})
    with pytest.raises((ValueError, TypeError)):
        processing.validate_scene_grid_position_outputs(raw, rows)


@pytest.mark.parametrize("fault", ("anchor", "body", "node", "chart"))
def test_one_unavailable_context_nulls_all_original_groups(position_arguments, monkeypatch, fault):
    """No valid-subset fit survives one unavailable original anchor, Body or chart."""
    raw = _raw(position_arguments)

    def change(observation):
        """Remove availability without changing the authentic original manifest."""
        if fault == "anchor":
            observation["groups"][0]["centroid_anchor"]["status"] = "not_available"
        elif fault == "body":
            observation["groups"][0]["body"] = None
        elif fault == "node":
            observation["groups"].pop()
        else:
            observation["grid_reference"] = None

    def forbidden(*args):
        """Require geometry admission to finish before the numerical handoff."""
        raise AssertionError("unavailable context must never reach the solver")

    monkeypatch.setattr(solver, "solve_centroid_recurrence", forbidden)
    result = _package().process_output(_change_relation(raw, change), package_freshness="fresh")
    assert result.error_code is None, result.explanation
    assert len(result.outputs) == 2
    assert all(item.status is FieldResultStatus.NOT_AVAILABLE and item.observation is None for item in result.outputs)
    assert len({item.explanation for item in result.outputs}) == 1
    assert all(item.provenance["e_i"] is None for item in result.outputs)


@pytest.mark.parametrize("fault", ("duplicate_manifest", "members", "body", "anchor_audit", "foreign"))
def test_contradictory_original_scope_is_an_empty_processing_error(position_arguments, fault):
    """Contradictions remain errors rather than plausible all-null completion."""
    raw = _raw(position_arguments)

    def change(observation):
        """Contradict one retained source or original manifest binding."""
        if fault == "duplicate_manifest":
            observation["source_scope"]["group_members"].append(observation["source_scope"]["group_members"][0])
        elif fault == "members":
            observation["source_scope"]["group_members"][0]["member_ids"] = ["foreign"]
        elif fault == "body":
            observation["groups"][0]["body"]["source_refs"] = ["foreign"]
        elif fault == "anchor_audit":
            observation["groups"][0]["centroid_anchor"]["audit"]["centroid"] = [9, 9]
        else:
            observation["algorithm_version"] = "foreign/1"

    result = _package().process_output(_change_relation(raw, change), package_freshness="fresh")
    assert result.error_code == "OUTPUT_PROCESSING_FAILED" and result.outputs == ()


@pytest.mark.parametrize("status", sorted(processing._UNRESOLVED_STATUSES))
def test_expected_numerical_failure_preserves_all_null_targets_and_diagnostics(position_arguments, monkeypatch, status):
    """Resource failure keeps the original context and never exposes partial numbers."""
    def unresolved(*args):
        """Exercise a typed expected termination without waiting for the resource cap."""
        raise solver.CentroidRecurrenceUnresolved(status, "bounded control", {
            "lp_calls": 1000 if status == "LP_CALL_CAP" else 3,
            "runtime_seconds": 600.1 if status == "TIME_CAP" else 1.0})

    monkeypatch.setattr(solver, "solve_centroid_recurrence", unresolved)
    result = _package().process_output(_raw(position_arguments), package_freshness="fresh")
    assert result.error_code is None, result.explanation
    assert len(result.outputs) == 2
    assert all(item.status is FieldResultStatus.NOT_EVALUATED and item.observation is None for item in result.outputs)
    assert all(item.provenance["numerical_diagnostics"]["terminal_status"] == status for item in result.outputs)


def test_early_numerical_failure_keeps_zero_calls_without_final_objective(position_arguments, monkeypatch):
    """An admitted early backend failure needs actual calls/runtime, not nonexistent final numerical gates."""
    def unresolved(*args):
        """Represent a measured failure before the first actual LP invocation."""
        raise solver.CentroidRecurrenceUnresolved("BACKEND_FAILURE", "early backend control", {
            "lp_calls": 0, "runtime_seconds": .25, "g_upper": None, "primal_residual": None})

    monkeypatch.setattr(solver, "solve_centroid_recurrence", unresolved)
    result = _package().process_output(_raw(position_arguments), package_freshness="fresh")
    assert result.error_code is None and len(result.outputs) == 2
    assert all(item.status is FieldResultStatus.NOT_EVALUATED for item in result.outputs)
    assert result.outputs[0].provenance["numerical_diagnostics"]["lp_calls"] == 0


@pytest.mark.parametrize("fault", ("negative_raw", "nonfinite", "unaccepted", "unexpected"))
def test_invalid_or_unexpected_solver_results_are_empty_errors(position_arguments, monkeypatch, fault):
    """No clipping, fallback or exception relabeling turns a failed fit into scalars."""
    def invalid(*args):
        """Return malformed numerical evidence or an unexpected programming failure."""
        if fault == "unexpected":
            raise RuntimeError("programming control")
        result = _known_result()
        if fault == "negative_raw":
            result["raw_vector"][0] = -1e-15
        elif fault == "nonfinite":
            result["profile_l"][0] = math.inf
        else:
            result["status"] = "NUMERICAL_UNRESOLVED"
        return result

    monkeypatch.setattr(solver, "solve_centroid_recurrence", invalid)
    result = _package().process_output(_raw(position_arguments), package_freshness="fresh")
    assert result.error_code == "OUTPUT_PROCESSING_FAILED" and not result.outputs


def test_actual_solver_duplicate_centroids_and_context_dependence(position_arguments, position_inputs):
    """The production solver retains original duplicate indices and complete context."""
    raw = _raw(position_arguments)
    result = _package().process_output(raw, package_freshness="fresh")
    assert result.error_code is None, result.explanation
    assert all(item.status is FieldResultStatus.COMPUTED for item in result.outputs)
    assert any(item.observation > 0 for item in result.outputs)
    first_group, second_group = position_inputs["groups"]
    duplicate_group = replace(second_group, components=first_group.components)
    duplicate_raw = _raw(_arguments({**position_inputs, "groups": (first_group, duplicate_group)}))
    duplicate = _package().process_output(duplicate_raw, package_freshness="fresh")
    assert duplicate.error_code is None and len(duplicate.outputs) == 2
    assert duplicate.outputs[0].provenance["e_i"] == pytest.approx(duplicate.outputs[1].provenance["e_i"])
    assert duplicate.outputs[0].provenance["member_ids"] != duplicate.outputs[1].provenance["member_ids"]
    repeated_group = replace(second_group, components=({"exterior": ((6, 1), (7, 1), (7, 2), (6, 2)), "holes": ()},))
    repeated_raw = _raw(_arguments({**position_inputs, "groups": (first_group, repeated_group)}))
    repeated = _package().process_output(repeated_raw, package_freshness="fresh")
    assert repeated.error_code is None and max(row.provenance["e_i"] for row in repeated.outputs) < 1e-10
    assert result.outputs[0].provenance["e_i"] > repeated.outputs[0].provenance["e_i"]


def test_shape_and_direction_changes_with_fixed_anchors_preserve_centroid_fit(
        position_inputs, synthetic_frame_inputs, monkeypatch):
    """Body shape/PCA evidence changes identity without entering the centroid solver."""
    source, = synthetic_frame_inputs["axis_envelopes"]
    inputs = {**position_inputs, "axis_envelopes": (source,)}
    original = _raw(_arguments(inputs))
    group, second = inputs["groups"]
    group = replace(group, components=({"exterior": ((.5, 1.25), (2.5, 1.25), (2.5, 1.75), (.5, 1.75)), "holes": ()},))
    channel, = source.value["channels"]
    source = replace(source, value={"channels": (replace(channel, observation={**channel.observation,
        "descriptor": {**channel.observation["descriptor"], "angle": 90}}),)})
    changed = _raw(_arguments({**inputs, "groups": (group, second), "axis_envelopes": (source,)}))
    calls = []
    solve = solver.solve_centroid_recurrence

    def recorded(points, origins):
        """Retain the actual solver handoff to detect hidden shape/direction inputs."""
        calls.append((points, origins))
        return solve(points, origins)

    monkeypatch.setattr(solver, "solve_centroid_recurrence", recorded)
    first = _package().process_output(original, package_freshness="fresh")
    second = _package().process_output(changed, package_freshness="fresh")
    assert first.error_code is second.error_code is None
    assert calls[0] == calls[1]
    assert [row.observation for row in first.outputs] == [row.observation for row in second.outputs]
    assert first.processing_identity != second.processing_identity
    assert original.output_identity != changed.output_identity


def test_measured_tiny_negative_profile_l_is_retained_without_clipping(position_arguments, monkeypatch):
    """Accepted measured profile tolerance never changes the strictly nonnegative raw gate."""
    result = _known_result()
    result["profile_l"][0] = -1e-15
    result["raw_vector"][0] = 1 - 1e-15
    def measured(*args):
        """Retain the accepted tiny negative measurement rather than clipping it."""
        return result

    monkeypatch.setattr(solver, "solve_centroid_recurrence", measured)
    processed = _package().process_output(_raw(position_arguments), package_freshness="fresh")
    assert processed.error_code is None, processed.explanation
    assert processed.outputs[0].provenance["l_i"] == -1e-15


def test_factory_binds_actual_versions_and_immutable_fixed_recipes():
    """Opt-in identity records installed numerical packages and all fixed recipes."""
    from importlib import metadata
    processor = processing.build_scene_grid_position_processor()
    versions = processor.parameters["recipe_versions"]
    assert {name: versions[name] for name in ("numpy", "scipy", "highspy")} == {
        name: metadata.version(name) for name in ("numpy", "scipy", "highspy")}
    assert dict(processor.parameters["solver_recipe"]) == dict(solver.NUMERICAL_RECIPE)
    with pytest.raises(TypeError):
        processor.parameters["solver_recipe"]["gap_target"] = 10
