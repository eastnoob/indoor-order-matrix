"""Check observed-peer processing against authenticated original scene facts."""

from dataclasses import replace
import json
import math
from pathlib import Path
import subprocess
import sys

import pytest

from ..features import grid_position_peer_recurrence as solver
from ..features import scene_grid_peer_position_processing as peer_processing
from ..features import scene_grid_position_processing as processing
from ..features import scene_grid_relation_evidence_package as scene_package
from ..features.field_core import (
    EvidencePackage, EvidencePackageChannelReference, FieldResultStatus, _json_value,
    deserialize_evidence_processed_output, serialize_evidence_package_output,
    serialize_evidence_processed_output,
)
from ..features.group_distance import GroupProjection
from ..features.grid_position_atlas import _affine
from .test_scene_grid_position_processing import (
    _arguments, _change_relation, _package, _raw, position_arguments, position_inputs,
    synthetic_frame_inputs,
)


def _processor():
    """Select peer processing through the existing public factory."""
    return processing.build_scene_grid_position_processor(method="peer-bay")


def _process(raw):
    """Exercise the existing package's processed publication boundary."""
    return _package(_processor()).process_output(raw, package_freshness="fresh")


def _forbidden(*args, **kwargs):
    """Expose recomputation that is forbidden for admitted saved outputs."""
    raise AssertionError("saved validation must not invoke processing or numerical solving")


def _centered_inputs(inputs, centers):
    """Keep original source IDs while placing complete tiny Bodies in declared bays."""
    groups = tuple(GroupProjection(identity, ({"exterior": (
        (x - .125, y - .125), (x + .125, y - .125), (x + .125, y + .125), (x - .125, y + .125)),
        "holes": ()},), ("member:" + identity,)) for identity, x, y in centers)
    return {**inputs, "groups": groups, "group_completeness": {group.group_id: True for group in groups}}


def test_peer_method_has_separate_processing_identity_and_legacy_default():
    """An explicit peer request cannot silently select the historical recipe."""
    legacy = processing.build_scene_grid_position_processor()
    peer = processing.build_scene_grid_position_processor(method="peer-bay")
    assert legacy.function_id == "scene_grid_centroid_recurrence"
    assert peer.function_id == "scene_grid_observed_peer_recurrence"
    assert peer.version == "scene-grid-observed-peer-processing/1"
    assert peer.parameters["output_scale"]["scale_id"] == "grid-observed-peer-centroid-discrepancy/1"


@pytest.mark.parametrize("method", ("unknown", "", None, 1))
def test_unknown_method_cannot_silently_use_legacy(method):
    """Invalid method selections fail before configuring a misleading processor."""
    with pytest.raises(ValueError, match="method"):
        processing.build_scene_grid_position_processor(method=method)


def test_peer_factory_does_not_import_numerical_solver():
    """Recipe inspection stays available without loading SciPy or a solver module."""
    code = """
import builtins, importlib, sys
original = builtins.__import__
def guarded(name, *args, **kwargs):
    \"\"\"Fail an eager optional numerical import.\"\"\"
    if name.split('.')[0] in {'scipy', 'highspy'} or 'grid_position_peer_recurrence' in name:
        raise AssertionError('eager numerical import: ' + name)
    return original(name, *args, **kwargs)
builtins.__import__ = guarded
sys.path.insert(0, sys.argv[2])
module = importlib.import_module(sys.argv[1])
processor = module.build_scene_grid_position_processor(method='peer-bay')
assert processor.function_id == 'scene_grid_observed_peer_recurrence'
assert not any(name.split('.')[0] in {'scipy', 'highspy'} for name in sys.modules)
"""
    result = subprocess.run([sys.executable, "-B", "-c", code, processing.__name__,
        str(Path(__file__).resolve().parents[2])], capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stdout + result.stderr


def test_authentic_scene_keeps_original_lineage_and_fixed_half_conversion(position_arguments, monkeypatch):
    """Two observed singleton bays differ by .2+.5 on the declared local L1 ruler."""
    raw = _raw(position_arguments)
    before = serialize_evidence_package_output(raw)
    calls, solve = [], solver.solve_peer_bay_recurrence

    def recorded(points, origins):
        """Record the full authenticated handoff while retaining real mathematics."""
        calls.append((points, origins))
        return solve(points, origins)

    monkeypatch.setattr(solver, "solve_peer_bay_recurrence", recorded)
    result = _process(raw)
    assert result.error_code is None, result.explanation
    assert len(calls) == 1 and len(calls[0][0]) == len(calls[0][1]) == 2
    assert [row.target["id"] for row in result.outputs] == ["group", "second"]
    assert [row.observation for row in result.outputs] == pytest.approx([.35, .35])
    reference = EvidencePackageChannelReference(raw.package_id, raw.output_identity,
        "mathematical-scene", "scene_grid_relation")
    for index, row in enumerate(result.outputs):
        assert row.status is FieldResultStatus.COMPUTED and row.derived_from == (reference,)
        assert row.scale.units == "dimensionless" and row.scale.value_range == (0, 1)
        assert row.provenance["e_i"] == pytest.approx(.7)
        assert row.observation == row.provenance["e_i"] / 2
        assert row.provenance["peer_comparison"]["index"] == index
        assert len(row.provenance["peer_comparison"]["comparisons"]) == 1
        assert row.provenance["member_ids"] == (("member:a", "member:b") if index == 0 else ("member:second",))
        assert row.source_ids == raw.outputs[0].source_ids
        assert row.provenance["reference_contexts"]
        assert row.provenance["atlas_binding"]
    saved = json.loads(json.dumps(serialize_evidence_processed_output(result), allow_nan=False))
    assert deserialize_evidence_processed_output(saved, raw_output=raw) == result
    monkeypatch.setattr(solver, "solve_peer_bay_recurrence", _forbidden)
    processing.validate_scene_grid_position_outputs(raw, iter(result.outputs))
    assert serialize_evidence_package_output(raw) == before


def test_larger_peer_is_subset_compatibility_and_missing_peer_is_null(position_inputs):
    """Largest unique bays remain null while smaller sources retain observed witnesses."""
    inputs = _centered_inputs(position_inputs, (("group", 1, 1), ("third", 2, 2), ("second", 7, 6)))
    raw = _raw(_arguments(inputs))
    result = _process(raw)
    assert result.error_code is None, result.explanation
    rows = {row.target["id"]: row for row in result.outputs}
    assert rows["second"].status is FieldResultStatus.COMPUTED
    comparison, = rows["second"].provenance["peer_comparison"]["comparisons"]
    assert len(comparison["source_indices"]) == len(comparison["matched_peer_indices"]) == 1
    assert len(comparison["peer_indices"]) == 2 and len(comparison["unused_peer_indices"]) == 1
    for identity in ("group", "third"):
        row = rows[identity]
        assert row.status is FieldResultStatus.NOT_EVALUATED and row.observation is None
        assert row.provenance["e_i"] is None and row.explanation == "no_compatible_observed_peer"
    processing.validate_scene_grid_position_outputs(raw, result.outputs)


def test_axis_ambiguity_preserves_all_original_groups_with_exact_reason(position_inputs):
    """An exact shared-axis occurrence excludes every context it touches."""
    inputs = _centered_inputs(position_inputs, (("group", 5, 2), ("second", 7, 6)))
    result = _process(_raw(_arguments(inputs)))
    assert result.error_code is None, result.explanation
    assert len(result.outputs) == 2
    assert all(row.status is FieldResultStatus.NOT_EVALUATED and row.observation is None
        and row.explanation == "ambiguous_bay_context" for row in result.outputs)
    assert all(context["ambiguous"] for context in result.outputs[0].provenance["reference_contexts"])


def test_actual_shared_axis_membership_survives_affine_roundoff():
    """Physical two-cell coverage owns ambiguity even when the affine x rounds above one."""
    x, y, width, height = 15.072278531910086, -27.244939150617217, .7980708630818638, 9.97658559251797
    point = (x + width, y + height * .375)
    charts = [{"cell_id": name, "origin": [bay, 0],
        "corners_xy": [(x + bay * width, y), (x + (bay + 1) * width, y),
            (x + (bay + 1) * width, y + height), (x + bay * width, y + height)],
        "corners_canonical": [(bay, 0), (bay + 1, 0), (bay + 1, 1), (bay, 1)]}
        for bay, name in enumerate(("left", "right"))]
    canonical = _affine(point, charts[0]).tolist()
    assert canonical[0] > 1
    atlas = {"origins": [[0, 0], [1, 0]], "charts": charts, "groups": [
        {"group_id": "boundary", "canonical_xy": canonical, "covering_cell_ids": ["left", "right"]},
        {"group_id": "right", "canonical_xy": [1.5, .5], "covering_cell_ids": ["right"]}]}
    contexts, memberships, binding = peer_processing._atlas_context(atlas)
    assert memberships == [[0, 1], [1]]
    assert all(context["ambiguous"] for context in contexts)
    assert binding["canonical_xy"][0] == canonical
    assert binding["solver_canonical_xy"][0] == [1, canonical[1]]


@pytest.mark.parametrize("canonical,covering,expected", (([-1e-16, .5], ["left"], [0, .5]),
    ([1 + 1e-15, .5], ["right"], [1 + 1e-15, .5]),
    ([1 + 1e-16, .5], ["right"], None), ([-1e-8, .5], ["left"], None)))
def test_chart_intersection_handoff_is_bounded_and_conservative(canonical, covering, expected):
    """Only authenticated chart-boundary residuals may change solver coordinates."""
    atlas = {"origins": [[0, 0], [1, 0]], "charts": [
        {"cell_id": "left", "origin": [0, 0]}, {"cell_id": "right", "origin": [1, 0]}],
        "groups": [{"group_id": "anchor", "canonical_xy": canonical, "covering_cell_ids": covering}]}
    if expected is None:
        with pytest.raises(peer_processing.PositionAtlasUnavailable):
            peer_processing._atlas_context(atlas)
    else:
        _, memberships, binding = peer_processing._atlas_context(atlas)
        assert memberships == ([[0]] if covering == ["left"] else [[1]])
        assert binding["solver_canonical_xy"] == [expected]


def test_authenticated_shared_axis_roundoff_nulls_every_touched_context(position_inputs, monkeypatch):
    """Real source geometry keeps shared-axis ambiguity through upstream, atlas and saved validation."""
    x, y, width, height = 7.3500067279341454, -26.338341654600836, .6499932720658546, 9.97658559251797
    boundary = 8.0
    coordinates = {
        "u0": ((x, y, 0), (boundary + width, y, 0)),
        "u10": ((x, y + height, 0), (boundary + width, y + height, 0)),
        "v0": ((x, y, 0), (x, y + height, 0)),
        "v5": ((boundary, y, 0), (boundary, y + height, 0)),
        "v10": ((boundary + width, y, 0), (boundary + width, y + height, 0)),
    }
    inputs = _centered_inputs({**position_inputs,
        "axes": tuple(replace(axis, curve_points=coordinates[axis.id]) for axis in position_inputs["axes"])},
        (("axis", boundary, y + height * .375), ("left", x + width * .25, y + height * .6),
            ("right", boundary + width * .75, y + height * .6)))
    raw = _raw(_arguments(inputs))
    atlas = peer_processing.build_position_atlas(_json_value(raw.outputs[0].observation))
    axis = next(group for group in atlas["groups"] if group["group_id"] == "axis")
    assert axis["centroid_xy"][0] == boundary and axis["canonical_xy"][0] > 1
    assert len(axis["covering_cell_ids"]) == 2
    result = _process(raw)
    assert result.error_code is None, result.explanation
    assert all(row.status is FieldResultStatus.NOT_EVALUATED and row.observation is None
        and row.explanation == "ambiguous_bay_context" for row in result.outputs)
    assert all(context["ambiguous"] for context in result.outputs[0].provenance["reference_contexts"])
    binding = result.outputs[0].provenance["atlas_binding"]
    assert binding["canonical_xy"][0][0] > 1 and binding["solver_canonical_xy"][0][0] == 1
    assert _processor().parameters["input_admission_policy"]["version"] == binding["input_admission_policy"]["version"]
    monkeypatch.setattr(solver, "solve_peer_bay_recurrence", _forbidden)
    processing.validate_scene_grid_position_outputs(raw, result.outputs)


@pytest.mark.parametrize("canonical,reason", (([-1e-8, .5], "peer_anchor_chart_intersection_is_unavailable:group"),
    ([1, .5], "peer_canonical_membership_conflicts_with_authenticated_physical_coverage")))
def test_unsupported_chart_handoff_is_complete_geometry_null(position_arguments, monkeypatch, canonical, reason):
    """Unresolved physical/canonical admission conflicts cannot leak into solver or processing errors."""
    build = peer_processing.build_position_atlas

    def unsupported(observation):
        """Isolate the adapter's conservative admission gate after a complete atlas build."""
        atlas = build(observation)
        atlas["groups"][0]["canonical_xy"] = canonical
        return atlas

    monkeypatch.setattr(peer_processing, "build_position_atlas", unsupported)
    monkeypatch.setattr(solver, "solve_peer_bay_recurrence", _forbidden)
    raw = _raw(position_arguments)
    result = _process(raw)
    assert result.error_code is None, result.explanation
    assert all(row.status is FieldResultStatus.NOT_AVAILABLE and row.observation is None
        and row.explanation == reason for row in result.outputs)
    processing.validate_scene_grid_position_outputs(raw, result.outputs)


@pytest.mark.parametrize("fault", ("chart", "body", "anchor"))
def test_geometry_null_is_exact_and_never_calls_solver(position_arguments, monkeypatch, fault):
    """Unavailable complete geometry yields all-target nulls before the numerical handoff."""
    def unavailable(observation):
        """Remove availability while retaining the authentic original manifest."""
        if fault == "chart":
            observation["grid_reference"] = None
        elif fault == "body":
            observation["groups"][0]["body"] = None
        else:
            observation["groups"][0]["centroid_anchor"]["status"] = "not_available"

    monkeypatch.setattr(solver, "solve_peer_bay_recurrence", _forbidden)
    raw = _change_relation(_raw(position_arguments), unavailable)
    result = _process(raw)
    assert result.error_code is None, result.explanation
    assert all(row.status is FieldResultStatus.NOT_AVAILABLE and row.observation is None for row in result.outputs)
    assert len({row.explanation for row in result.outputs}) == 1
    assert all(row.provenance["numerical_diagnostics"] is None for row in result.outputs)
    processing.validate_scene_grid_position_outputs(raw, result.outputs)
    forged = tuple(replace(row, explanation="invented missing context") for row in result.outputs)
    with pytest.raises(ValueError):
        processing.validate_scene_grid_position_outputs(raw, forged)


@pytest.mark.parametrize("status", ("TIME_CAP", "NUMERICAL_UNRESOLVED"))
def test_typed_resource_failure_keeps_terminal_diagnostics(position_arguments, monkeypatch, status):
    """Expected bounded failures retain original targets and their actual failure facts."""
    def unresolved(*args):
        """Exercise a typed terminal failure without wasting the real resource budget."""
        raise solver.PeerRecurrenceUnresolved(status, "bounded control", {
            "assignment_calls": 0, "candidate_roots": 0, "planned_candidate_roots": 10001,
            "runtime_seconds": 10.1 if status == "TIME_CAP" else .1})

    monkeypatch.setattr(solver, "solve_peer_bay_recurrence", unresolved)
    result = _process(_raw(position_arguments))
    assert result.error_code is None, result.explanation
    assert all(row.status is FieldResultStatus.NOT_EVALUATED and row.observation is None for row in result.outputs)
    assert all(row.explanation == status + ": bounded control" for row in result.outputs)
    diagnostics = result.outputs[0].provenance["numerical_diagnostics"]
    assert diagnostics["terminal_status"] == status and diagnostics["assignment_calls"] == 0


@pytest.mark.parametrize("fault", ("unexpected", "negative", "nonfinite", "outside_bound", "status", "versions"))
def test_programming_or_malformed_solver_failure_cannot_publish(position_arguments, monkeypatch, fault):
    """Unexpected failures remain processing errors rather than plausible null or clipped scores."""
    solve = solver.solve_peer_bay_recurrence

    def invalid(*args):
        """Corrupt complete returned evidence or raise an unrelated programming error."""
        if fault == "unexpected":
            raise RuntimeError("programming control")
        result = solve(*args)
        if fault in {"negative", "nonfinite", "outside_bound"}:
            result["raw_vector"][0] = {"negative": -1e-15, "nonfinite": math.inf, "outside_bound": 2.01}[fault]
        elif fault == "status":
            result["status"] = "NUMERICAL_UNRESOLVED"
        else:
            result["algorithm_version"] = "foreign/1"
        return result

    monkeypatch.setattr(solver, "solve_peer_bay_recurrence", invalid)
    result = _process(_raw(position_arguments))
    assert result.error_code == "OUTPUT_PROCESSING_FAILED" and not result.outputs


@pytest.mark.parametrize("fault", ("missing_target", "scalar", "scale", "mixed_scale", "reference", "source_ids",
    "members", "body", "anchor", "atlas", "contexts", "versions", "diagnostics", "source_membership",
    "peer_membership", "missing_peer", "injection", "unused", "root", "anchor_cost", "relative_cost", "raw",
    "boolean_source_index", "boolean_context_index", "diagnostics_sequence"))
def test_saved_validator_rejects_semantic_forgery_without_solving(position_inputs, monkeypatch, fault):
    """Digest-consistent saved rows still need actual memberships and rooted witness arithmetic."""
    inputs = _centered_inputs(position_inputs, (("group", 1, 1), ("b", 2, 2),
        ("second", 6, 6), ("c", 7, 7), ("d", 8, 8)))
    raw = _raw(_arguments(inputs))
    result = _process(raw)
    assert result.error_code is None, result.explanation
    rows = list(result.outputs)
    index = next(index for index, row in enumerate(rows) if row.status is FieldResultStatus.COMPUTED)
    first, provenance = rows[index], _json_value(rows[index].provenance)
    if fault == "missing_target":
        rows.pop()
    elif fault == "scalar":
        rows[index] = replace(first, observation=.99)
    elif fault in {"scale", "mixed_scale"}:
        scale = replace(first.scale, normalization_method="rank") if fault == "scale" else processing._SCALE
        rows[index] = replace(first, scale=scale)
    elif fault == "reference":
        rows[index] = replace(first, derived_from=(replace(first.derived_from[0], target_identity="foreign"),))
    elif fault == "source_ids":
        rows[index] = replace(first, source_ids=("foreign",))
    elif fault == "boolean_context_index":
        provenance["reference_contexts"][0]["group_indices"][0] = False
        rows[index] = replace(first, provenance=provenance)
    elif fault == "diagnostics_sequence":
        rows[index] = replace(first, provenance={**provenance, "numerical_diagnostics": []})
    elif fault in {"members", "body", "anchor", "atlas", "contexts", "versions", "diagnostics"}:
        key = {"members": "member_ids", "body": "body_fingerprint", "anchor": "anchor_fingerprint",
            "atlas": "atlas_binding", "contexts": "reference_contexts", "versions": "recipe_versions",
            "diagnostics": "numerical_diagnostics"}[fault]
        provenance[key] = ["foreign"] if fault == "members" else {}
        rows[index] = replace(first, provenance=provenance)
    else:
        comparison = provenance["peer_comparison"]["comparisons"][0]
        if fault == "missing_peer":
            provenance["peer_comparison"]["comparisons"] = []
        elif fault == "source_membership":
            comparison["source_indices"] = comparison["source_indices"][:-1]
        elif fault == "boolean_source_index":
            comparison["source_indices"][0] = False
        elif fault == "peer_membership":
            comparison["peer_indices"] = comparison["peer_indices"][:-1]
        elif fault == "injection":
            comparison["matched_peer_indices"] = [comparison["matched_peer_indices"][0]] * 2
        elif fault == "unused":
            comparison["unused_peer_indices"] = []
        elif fault == "root":
            comparison["root_peer_index"] = -1
        else:
            comparison[{"raw": "raw", "anchor_cost": "anchor_cost", "relative_cost": "relative_cost"}[fault]] += .125
        rows[index] = replace(first, provenance=provenance)
    monkeypatch.setattr(solver, "solve_peer_bay_recurrence", _forbidden)
    with pytest.raises((ValueError, TypeError)):
        processing.validate_scene_grid_position_outputs(raw, rows)


def test_candidate_cap_null_cannot_invent_unobserved_work(position_arguments, monkeypatch):
    """A two-candidate inventory cannot authenticate a ten-thousand-candidate failure."""
    def impossible_cap(*args):
        """Supply a typed but geometrically contradictory candidate-cap receipt."""
        raise solver.PeerRecurrenceUnresolved("CANDIDATE_ROOT_CAP", "invented cap", {
            "assignment_calls": 0, "candidate_roots": 0, "planned_candidate_roots": 10001,
            "runtime_seconds": .1})

    monkeypatch.setattr(solver, "solve_peer_bay_recurrence", impossible_cap)
    result = _process(_raw(position_arguments))
    assert result.error_code == "OUTPUT_PROCESSING_FAILED" and result.outputs == ()


def test_mixed_context_null_cannot_be_forged_as_computed_zero(position_inputs):
    """Missing peers cannot be represented by numeric zero or a different null explanation."""
    inputs = _centered_inputs(position_inputs, (("group", 1, 1), ("third", 2, 2), ("second", 7, 6)))
    raw = _raw(_arguments(inputs))
    result = _process(raw)
    rows = list(result.outputs)
    first = rows[0]
    for forged in (replace(first, explanation="ambiguous_bay_context"),
            replace(first, status=FieldResultStatus.COMPUTED, observation=0, explanation="",
                provenance={**first.provenance, "e_i": 0})):
        with pytest.raises(ValueError):
            processing.validate_scene_grid_position_outputs(raw, (forged, *rows[1:]))


def test_saved_peer_hit_skips_solver_processing_and_all_saves(position_arguments, tmp_path, monkeypatch):
    """Warm cache admission may rebuild the atlas but cannot solve or rewrite the receipt."""
    path, processor = tmp_path / "raw.json", _processor()
    first = scene_package.run_scene_grid_relation_package_from_retained_facts(**position_arguments,
        cache_path=path, output_processor=processor)
    assert first["processed_output"].error_code is None, first["processed_output"].explanation
    saved = {file: file.read_bytes() for file in tmp_path.iterdir()}
    monkeypatch.setattr(EvidencePackage, "process_output", _forbidden)
    monkeypatch.setattr(solver, "solve_peer_bay_recurrence", _forbidden)
    monkeypatch.setattr(scene_package, "save_raw_output", _forbidden)
    monkeypatch.setattr(scene_package, "save_processed_output", _forbidden)
    second = scene_package.run_scene_grid_relation_package_from_retained_facts(**position_arguments,
        cache_path=path, output_processor=replace(processor, function=_forbidden), require_raw_cache_hit=True)
    assert second["cache_hit"] is second["processed_cache_hit"] is True
    assert second["processed_output"] == first["processed_output"]
    assert {file: file.read_bytes() for file in saved} == saved


def test_new_peer_recipe_invalidates_only_processed_cache(position_arguments, tmp_path, monkeypatch):
    """Distinct processing recipes share the same authenticated unchanged raw receipt."""
    path = tmp_path / "raw.json"
    original = scene_package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=path)
    saved = path.read_bytes()
    monkeypatch.setattr(scene_package, "save_raw_output", _forbidden)
    first = scene_package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=path,
        output_processor=_processor(), require_raw_cache_hit=True)
    changed = scene_package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=path,
        output_processor=replace(_processor(), version="peer-recipe-control/2"), require_raw_cache_hit=True)
    assert first["processed_output"].error_code is changed["processed_output"].error_code is None
    assert first["cache_hit"] and changed["cache_hit"]
    assert first["processed_cache_hit"] is changed["processed_cache_hit"] is False
    assert original["raw_output"] == first["raw_output"] == changed["raw_output"]
    assert first["processed_output"].processing_identity != changed["processed_output"].processing_identity
    assert path.read_bytes() == saved and len(list(tmp_path.glob("processed-*.json"))) == 2
