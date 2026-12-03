"""Check Gaussian processing lineage, saved authentication and cache boundaries."""

from dataclasses import replace
import json

import pytest

from ..features import grid_position_rooted_gaussian as gaussian
from ..features import scene_grid_gaussian_position_processing as gaussian_processing
from ..features import scene_grid_position_processing as processing
from ..features import scene_grid_relation_evidence_package as scene_package
from ..features.field_core import (
    EvidencePackage, FieldResultStatus, _json_value, deserialize_evidence_processed_output,
    serialize_evidence_package_output, serialize_evidence_processed_output,
)
from .test_scene_grid_peer_position_processing import _centered_inputs
from .test_scene_grid_position_processing import (
    _arguments, _change_relation, _package, _raw, position_arguments, position_inputs, synthetic_frame_inputs,
)


def _processor():
    """Select the new method through the established public processing factory."""
    return processing.build_scene_grid_position_processor(method="rooted-gaussian")


def _process(raw):
    """Exercise the authentic package processing boundary."""
    return _package(_processor()).process_output(raw, package_freshness="fresh")


def _forbidden(*args, **kwargs):
    """Expose producer, callback or storage work forbidden on an accepted warm hit."""
    raise AssertionError("warm validation must skip producers, processing callback and saves")


def _subbay_inputs(inputs):
    """Declare a complete five-by-two Grid and an original four-group eighth-bay column."""
    provenance = _json_value(inputs["grid"].provenance)
    declared, axes = {"UAxes": [], "VAxes": [], "WAxes": []}, []
    for family, coordinates in (("UAxes", (0, 5, 10)), ("VAxes", (0, 5, 10, 15, 20, 25))):
        template = next(axis for axis in inputs["axes"] if axis.list_identifier == family)
        for coordinate in coordinates:
            identity = ("u" if family == "UAxes" else "v") + str(coordinate)
            points = ((0, coordinate, 0), (25, coordinate, 0)) if family == "UAxes" else (
                (coordinate, 0, 0), (coordinate, 10, 0))
            facts = {**template.provenance, "curve_source_id": "curve:" + identity}
            axis = replace(template, id=identity, source_id="source:" + identity,
                branch_identifier=identity, curve_points=points, provenance=facts)
            axes.append(axis)
            declared[family].append({"axis_id": identity, "source_id": axis.source_id,
                "list_identifier": family, "extraction_status": "computed", **facts})
    provenance["declared_axes"] = declared
    inputs = {**inputs, "axes": tuple(axes), "axis_envelopes": (),
        "grid": replace(inputs["grid"], axis_refs=tuple(axis.id for axis in axes), provenance=provenance)}
    return _centered_inputs(inputs, tuple((f"group{row}", 11., 9.25 - row * .625) for row in range(4)))


def test_eighth_bay_column_publishes_low_values_with_distinct_third_witnesses(position_inputs):
    """The real package must publish the supported local rhythm on its fixed zero-to-one scale."""
    raw = _raw(_arguments(_subbay_inputs(position_inputs)))
    result = _process(raw)
    assert result.error_code is None, result.explanation
    values = [row.observation for row in result.outputs]
    assert all(value is not None and value < .15 for value in values)
    assert all(value < .02 for value in values[1:3])
    for row in result.outputs:
        comparison = row.provenance["gaussian_comparison"]
        chosen = next(pair for pair in comparison["pairs"] if
            comparison["chosen_peer_index"] in (pair["i"], pair["j"]))
        assert chosen["scale_bays"] == .125
        assert chosen["third_index"] not in (chosen["i"], chosen["j"])
    processing.validate_scene_grid_position_outputs(raw, result.outputs)


@pytest.mark.parametrize("fault", ("third", "side", "scale", "continuation", "translation", "inventory", "chosen_scale"))
def test_saved_subdivision_witness_and_scale_facts_are_source_authenticated(position_inputs, fault):
    """Saved fine-scale facts cannot forge support while preserving a published scalar."""
    raw = _raw(_arguments(_subbay_inputs(position_inputs)))
    rows = list(_process(raw).outputs)
    provenance = _json_value(rows[0].provenance)
    comparison = provenance["gaussian_comparison"]
    pair = comparison["pairs"][0]
    branch = pair["scale_comparisons"][-1]
    if fault == "third":
        branch["third_index"] = pair["i"]
    elif fault == "side":
        branch["continuation_side"] = "after_peer" if branch["continuation_side"] == "before_source" else "before_source"
    elif fault == "scale":
        branch["scale_bays"] = .1
    elif fault == "continuation":
        branch["continuation_residual2"] += .001
    elif fault == "translation":
        branch["translation"][0] += .125
    elif fault == "inventory":
        pair["scale_comparisons"].pop()
    else:
        comparison["chosen_scale_bays"] = 1.
    rows[0] = replace(rows[0], provenance=provenance)
    with pytest.raises(ValueError):
        processing.validate_scene_grid_position_outputs(raw, rows)


def test_fine_scale_underflow_is_explicit_and_preserves_usable_whole_comparison():
    """A fine squared norm that underflows must not create zero discrepancy or null the whole branch."""
    facts = gaussian.comparison_facts([[1e-200, .5], [10., .5], [20., .5]], [[x, 0] for x in range(40)])
    pair = facts["pairs"][0]
    whole = {key: value for key, value in pair.items() if key != "subdivision_comparisons"}
    normalized = gaussian_processing._normalize_comparison(whole)
    assert normalized["status"] == "computed" and normalized["denominator"] > 0
    fine = pair["subdivision_comparisons"][-1]
    assert fine["source_norm2"] == fine["peer_norm2"] == 0
    unavailable = gaussian_processing._normalize_comparison(fine)
    assert unavailable["status"] == "not_available" and unavailable["normalized_difference"] is None
    assert unavailable["reason"] == "gaussian_binary64_denominator_is_unresolved"


def test_factory_has_separate_recipe_and_preserves_legacy_default():
    """The explicit Gaussian method owns a distinct cache and publication identity."""
    processor = _processor()
    assert processor.function_id == "scene_grid_rooted_gaussian_recurrence"
    assert processor.version == "scene-grid-rooted-gaussian-processing/2"
    assert processor.parameters["output_scale"]["scale_id"] == gaussian_processing.SCALE_ID
    assert processing.build_scene_grid_position_processor().function_id == "scene_grid_centroid_recurrence"
    assert processor.parameters["numerical_recipe"] == gaussian.NUMERICAL_RECIPE


def test_published_rows_retain_all_original_sources_and_roundtrip(position_arguments):
    """The fixed ratio/minimum retargets original groups without changing raw sources."""
    raw = _raw(position_arguments)
    before = serialize_evidence_package_output(raw)
    result = _process(raw)
    assert result.error_code is None, result.explanation
    assert [row.target["identity"] for row in result.outputs] == ["group", "second"]
    for index, row in enumerate(result.outputs):
        provenance = row.provenance
        assert row.status is FieldResultStatus.COMPUTED and 0 <= row.observation <= 1
        assert row.channel == processing.CHANNEL and row.scale.value_range == (0, 1)
        assert row.source_ids == raw.outputs[0].source_ids
        assert provenance["gaussian_comparison"]["index"] == index
        assert provenance["gaussian_comparison"]["chosen_peer_index"] == 1 - index
        pair, = provenance["gaussian_comparison"]["pairs"]
        assert row.observation == pair["normalized_difference"] == pair["raw_difference"] / pair["denominator"]
        assert provenance["atlas_binding"]["group_ids"] == ("group", "second")
        assert provenance["member_ids"] == (("member:a", "member:b") if index == 0 else ("member:second",))
        assert {"l_i", "r_over_n", "e_i", "peer_comparison"}.isdisjoint(provenance)
    processing.validate_scene_grid_position_outputs(raw, result.outputs)
    saved = json.loads(json.dumps(serialize_evidence_processed_output(result), allow_nan=False))
    restored = deserialize_evidence_processed_output(saved, raw_output=raw)
    processing.validate_scene_grid_position_outputs(raw, restored.outputs)
    assert restored == result and serialize_evidence_package_output(raw) == before


def test_internal_axis_root_is_computed_without_home_bay_assignment(position_inputs):
    """An exact ordinary shared axis remains eligible in the continuous method."""
    inputs = _centered_inputs(position_inputs, (("group", 1, 5), ("middle", 5, 5), ("second", 6, 5)))
    rows = _process(_raw(_arguments(inputs))).outputs
    assert len(rows) == 3 and all(row.status is FieldResultStatus.COMPUTED for row in rows)
    assert all(0 <= row.observation <= 1 for row in rows)


@pytest.mark.parametrize("fault", ("anchor", "body", "node", "chart", "outer_boundary", "single_root"))
def test_unavailable_complete_context_retains_every_original_group(position_inputs, fault):
    """Missing geometry and outer-boundary admission never silently fit a subset."""
    if fault in {"outer_boundary", "single_root"}:
        centers = (("group", 0, 5), ("second", 6, 5)) if fault == "outer_boundary" else (("group", 1, 5),)
        raw = _raw(_arguments(_centered_inputs(position_inputs, centers)))
    else:
        raw = _raw(_arguments(position_inputs))

        def change(observation):
            """Remove applicability while preserving the authoritative source manifest."""
            if fault == "anchor":
                observation["groups"][0]["centroid_anchor"]["status"] = "not_available"
            elif fault == "body":
                observation["groups"][0]["body"] = None
            elif fault == "node":
                observation["groups"].pop()
            else:
                observation["grid_reference"] = None

        raw = _change_relation(raw, change)
    result = _process(raw)
    assert result.error_code is None, result.explanation
    assert len(result.outputs) == len(raw.outputs[0].observation["source_scope"]["group_members"])
    assert all(row.status is FieldResultStatus.NOT_AVAILABLE and row.observation is None and row.explanation
               and row.provenance["gaussian_comparison"] is None for row in result.outputs)
    processing.validate_scene_grid_position_outputs(raw, result.outputs)


@pytest.mark.parametrize("fault", ("missing_target", "duplicate_target", "scalar", "scale", "lineage", "source_ids",
    "members", "body", "anchor", "atlas", "versions", "diagnostics", "pair_inventory", "span_inventory",
    "boolean_index", "boolean_residual", "coherent_pair_facts", "invented_null"))
def test_saved_validator_rejects_coherent_and_boolean_semantic_forgeries(position_arguments, fault):
    """A digest-consistent saved result still needs exact source-bound comparison facts."""
    raw = _raw(position_arguments)
    rows = list(_process(raw).outputs)
    first, provenance = rows[0], _json_value(rows[0].provenance)
    if fault == "missing_target":
        rows.pop()
    elif fault == "duplicate_target":
        rows[1] = rows[0]
    elif fault == "scalar":
        rows[0] = replace(first, observation=.123)
    elif fault == "scale":
        rows[0] = replace(first, scale=replace(first.scale, normalization_method="rank"))
    elif fault == "lineage":
        rows[0] = replace(first, derived_from=(replace(first.derived_from[0], target_identity="foreign"),))
    elif fault == "source_ids":
        rows[0] = replace(first, source_ids=("foreign",))
    elif fault == "invented_null":
        rows[0] = replace(first, observation=None, status=FieldResultStatus.NOT_AVAILABLE, explanation="invented")
    else:
        if fault in {"members", "body", "anchor", "atlas", "versions", "diagnostics"}:
            key = {"members": "member_ids", "body": "body_fingerprint", "anchor": "anchor_fingerprint",
                   "atlas": "atlas_binding", "versions": "recipe_versions", "diagnostics": "numerical_diagnostics"}[fault]
            provenance[key] = ["foreign"] if fault == "members" else {}
        elif fault == "pair_inventory":
            provenance["gaussian_comparison"]["pairs"] = []
        elif fault == "span_inventory":
            provenance["numerical_diagnostics"]["translations"].pop()
        else:
            pair = provenance["gaussian_comparison"]["pairs"][0]
            if fault == "boolean_index":
                pair["i"] = False
            elif fault == "boolean_residual":
                pair["registration_residual2"] = bool(pair["registration_residual2"])
            else:
                # Preserve every normalized value while coherently forging all
                # unnormalized facts; source-bound recomputation must still fail.
                for key in ("source_norm2", "peer_norm2", "cross_overlap", "raw_difference", "denominator"):
                    pair[key] *= 2
                provenance["gaussian_comparison"]["raw_difference"] *= 2
                provenance["gaussian_comparison"]["denominator"] *= 2
        rows[0] = replace(first, provenance=provenance)
    with pytest.raises(ValueError):
        processing.validate_scene_grid_position_outputs(raw, rows)


@pytest.mark.parametrize("subdivision", (False, True))
def test_saved_hit_recomputes_facts_but_skips_callback_producers_and_all_saves(position_arguments,
        position_inputs, tmp_path, monkeypatch, subdivision):
    """Warm validation authenticates comparisons without executing the processing port."""
    if subdivision:
        position_arguments = _arguments(_subbay_inputs(position_inputs))
    path, processor = tmp_path / "raw.json", _processor()
    first = scene_package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=path, output_processor=processor)
    assert first["processed_output"].error_code is None, first["processed_output"].explanation
    saved = {file: file.read_bytes() for file in tmp_path.iterdir()}
    calls, comparison_facts = [], gaussian.comparison_facts

    def counted(*args):
        """Record the disclosed direct Gaussian work on a saved validation path."""
        calls.append(True)
        return comparison_facts(*args)

    monkeypatch.setattr(gaussian, "comparison_facts", counted)
    monkeypatch.setattr(EvidencePackage, "process_output", _forbidden)
    monkeypatch.setattr(scene_package.kernel, "calculate_scene_grid_relation", _forbidden)
    monkeypatch.setattr(scene_package, "save_raw_output", _forbidden)
    monkeypatch.setattr(scene_package, "save_processed_output", _forbidden)
    second = scene_package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=path,
        output_processor=replace(processor, function=_forbidden), require_raw_cache_hit=True)
    assert second["cache_hit"] is second["processed_cache_hit"] is True and calls
    assert second["processed_output"] == first["processed_output"]
    assert {file: file.read_bytes() for file in saved} == saved


@pytest.mark.parametrize("change", ("version", "recipe"))
def test_changed_processing_recipe_invalidates_only_processed_cache(position_arguments, tmp_path, monkeypatch, change):
    """Distinct Gaussian recipes reuse the authenticated byte-identical scene raw."""
    path, processor = tmp_path / "raw.json", _processor()
    first = scene_package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=path, output_processor=processor)
    saved = path.read_bytes()
    monkeypatch.setattr(scene_package, "save_raw_output", _forbidden)
    if change == "recipe":
        monkeypatch.setitem(gaussian.NUMERICAL_RECIPE, "arithmetic_guard_epsilon_multiplier", 256)
        changed = _processor()
    else:
        changed = replace(processor, version="gaussian-version-control/2")
    second = scene_package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=path,
        output_processor=changed, require_raw_cache_hit=True)
    assert second["cache_hit"] and not second["processed_cache_hit"]
    assert first["processed_output"].processing_identity != second["processed_output"].processing_identity
    assert path.read_bytes() == saved and len(list(tmp_path.glob("processed-*.json"))) == 2
