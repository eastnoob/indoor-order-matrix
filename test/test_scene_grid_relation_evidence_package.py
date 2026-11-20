"""Check authenticated upstream handoff and raw-only scene package persistence."""

from dataclasses import replace
import json

import pytest

from ..features import group_grid_alignment_evidence_package as grid_package
from ..features import scene_grid_relation_evidence_package as package
from ..features.field_core import (
    _json_value, build_field_result_cache_identity, deserialize_evidence_package_output,
    serialize_evidence_package_output,
)
from ..features.group_distance import GroupProjection
from .test_group_grid_alignment_package_contract import synthetic_frame_inputs


def _arguments(inputs):
    """Authenticate a current upstream result using an independently explicit handoff."""
    result = grid_package.run_group_grid_alignment_package(**inputs)
    return {"grid_result": result, "scene_id": "mathematical-scene",
            "current_grid_sources": result["raw_output"].source_envelopes,
            "current_grid_contract": result["contract"], "package_planes": inputs["package_planes"]}


def _forbidden(*args, **kwargs):
    """Fail if stale admission or exact reuse reaches prohibited work."""
    raise AssertionError("cache/kernel/save must not run")


def test_separate_scene_target_and_exact_source_round_trip(synthetic_frame_inputs):
    """Scene publication preserves upstream objects and serializes through the shared core."""
    arguments = _arguments(synthetic_frame_inputs)
    original = serialize_evidence_package_output(arguments["grid_result"]["raw_output"])
    result = package.run_scene_grid_relation_package(**arguments)
    raw = result["raw_output"]
    output, = raw.outputs
    assert output.target == {"kind": "layout_scene", "id": "mathematical-scene", "identity": "mathematical-scene"}
    assert output.channel == "scene_grid_relation" and result["processed_output"] is None
    assert _json_value(output.observation)["upstream_grid_output"] == original
    assert serialize_evidence_package_output(arguments["grid_result"]["raw_output"]) == original
    assert all(source in raw.source_envelopes for source in arguments["current_grid_sources"])
    assert len(raw.source_envelopes) == len(arguments["current_grid_sources"]) + 1
    assert all(ref.package_id == grid_package.PACKAGE_ID for ref in output.derived_from if hasattr(ref, "package_id"))
    saved = json.loads(json.dumps(serialize_evidence_package_output(raw), allow_nan=False))
    assert deserialize_evidence_package_output(saved) == raw


def test_identical_hit_skips_kernel_and_save(synthetic_frame_inputs, monkeypatch, tmp_path):
    """The current handoff authenticates first, then a valid exact receipt avoids all work."""
    arguments = _arguments(synthetic_frame_inputs)
    path = tmp_path / "raw.json"
    first = package.run_scene_grid_relation_package(**arguments, cache_path=path)
    saved = path.read_bytes()
    monkeypatch.setattr(package.kernel, "calculate_scene_grid_relation", _forbidden)
    monkeypatch.setattr(package, "save_raw_output", _forbidden)
    second = package.run_scene_grid_relation_package(**arguments, cache_path=path)
    assert not first["cache_hit"] and second["cache_hit"]
    assert first["raw_output"] == second["raw_output"] and path.read_bytes() == saved
    assert second["status"]["freshness"] == second["cache_status"]["freshness"] == "fresh"


@pytest.mark.parametrize("fault", ("stale", "contract", "source", "output", "plane", "grid_reference", "missing_current"))
def test_bad_upstream_rejected_before_cache(synthetic_frame_inputs, monkeypatch, tmp_path, fault):
    """A matching scene receipt never substitutes its historical context for current facts."""
    arguments = _arguments(synthetic_frame_inputs)
    package.run_scene_grid_relation_package(**arguments, cache_path=tmp_path / "raw.json")
    result = dict(arguments["grid_result"])
    if fault == "stale":
        result["status"] = {**result["status"], "freshness": "stale", "recompute_required": True}
    elif fault == "contract":
        arguments["current_grid_contract"] = {**arguments["current_grid_contract"], "package_id": "other"}
    elif fault == "source":
        source = arguments["current_grid_sources"][0]
        arguments["current_grid_sources"] = (replace(source, source_ids=("other",)), *arguments["current_grid_sources"][1:])
    elif fault == "output":
        raw = result["raw_output"]
        result["raw_output"] = replace(raw, output_function_version="old/0")
    elif fault == "plane":
        arguments["package_planes"] = (replace(arguments["package_planes"][0], revision=2),)
    elif fault == "grid_reference":
        raw = result["raw_output"]
        outputs = tuple(replace(output, observation={**output.observation,
            "reference": {**output.observation["reference"], "grid_id": "other-grid"}})
            if output.channel == "grid_reference" else output for output in raw.outputs)
        result["raw_output"] = replace(raw, outputs=outputs)
    else:
        arguments["current_grid_sources"] = ()
    arguments["grid_result"] = result
    monkeypatch.setattr(package, "load_raw_entry", _forbidden)
    monkeypatch.setattr(package.kernel, "calculate_scene_grid_relation", _forbidden)
    with pytest.raises((ValueError, TypeError)):
        package.run_scene_grid_relation_package(**arguments, cache_path=tmp_path / "raw.json")


def test_domain_and_recipe_invalidate(synthetic_frame_inputs, monkeypatch, tmp_path):
    """An explicit domain declaration and relation recipe are real scene dependencies."""
    arguments = _arguments(synthetic_frame_inputs)
    first = package.run_scene_grid_relation_package(**arguments, cache_path=tmp_path / "raw.json")
    domain = package.run_scene_grid_relation_package(**arguments, domain_binding={
        "status": "authenticated", "domain_id": "room", "source_identity": {"sha256": "independent-room"},
        "provenance": {"basis": "caller_authenticated_independent_finite_domain"}},
                                                     cache_path=tmp_path / "raw.json")
    assert domain["cache_key"] != first["cache_key"] and not domain["cache_hit"]
    assert domain["raw_output"].output_identity != first["raw_output"].output_identity
    monkeypatch.setattr(package.kernel, "ALGORITHM_VERSION", "scene-grid-relation/test-next")
    changed = package.run_scene_grid_relation_package(**arguments, cache_path=tmp_path / "raw.json")
    assert changed["cache_key"] != first["cache_key"] and not changed["cache_hit"]
    assert changed["raw_output"].output_identity != first["raw_output"].output_identity


def _two_group_inputs(inputs):
    """Produce two actual Grid groups with independently retained PCA sources."""
    first_group, = inputs["groups"]
    group = GroupProjection("second", ({"exterior": ((4, 5), (5, 5), (5, 6), (4, 6)), "holes": ()},), ("member:second",))
    source, = inputs["axis_envelopes"]
    target = {"kind": "furniture_group", "id": group.group_id, "identity": group.group_id}
    observation = {**source.value["channels"][0].observation,
                   "member_bindings": ({"original_source_id": "member:second", "status": "accepted"},)}
    identity = build_field_result_cache_identity(
        target=target, query=source.query, channel_declarations=({"channel": "overall_group_axis"},),
        input_fingerprint="same-original-source", source_fingerprint="same-original-source",
        recipe_fingerprint="already-computed-PCA", algorithm_version="fixture/1", schema_version="fixture/1")
    second = replace(source, target=target, cache_identity=identity,
                     value={"channels": (replace(source.value["channels"][0], observation=observation),)},
                     source_ids=("second", "member:second"))
    return {**inputs, "groups": (first_group, group), "axis_envelopes": (second, source),
            "group_completeness": {"group": True, "second": True}}


def test_original_pca_order_need_not_match_saved_source_order(synthetic_frame_inputs):
    """The actual producer's order-sensitive contract survives canonical source serialization."""
    inputs = _two_group_inputs(synthetic_frame_inputs)
    first_arguments = _arguments(inputs)
    second_arguments = _arguments({**inputs, "axis_envelopes": inputs["axis_envelopes"][::-1]})
    assert first_arguments["grid_result"]["contract"]["package_identity"] != second_arguments["grid_result"]["contract"]["package_identity"]
    for arguments in (first_arguments, second_arguments):
        result = package.run_scene_grid_relation_package(**arguments)
        relation = result["raw_output"].outputs[0].observation
        assert len(relation["groups"]) == 2 and len(relation["pairs"]) == 1
        assert relation["pairs"][0]["delta_xy"] == (3, 4)


@pytest.mark.parametrize("dependency", ("source", "grid", "axis", "plane", "query", "scope", "member", "body", "upstream_recipe"))
def test_current_dependency_changes_invalidate(synthetic_frame_inputs, tmp_path, dependency):
    """Changed actual producer inputs cannot reuse a previous scene relation receipt."""
    inputs = {**synthetic_frame_inputs, "axis_envelopes": ()}
    arguments = _arguments(inputs)
    path = tmp_path / "raw.json"
    baseline = package.run_scene_grid_relation_package(**arguments, cache_path=path)
    group, = inputs["groups"]
    if dependency == "source":
        inputs["source_identity"] = {"original_ifc": {"sha256": "other-original"}}
    elif dependency == "grid":
        inputs["grid"] = replace(inputs["grid"], id="other-grid")
    elif dependency == "axis":
        axis, *rest = inputs["axes"]
        inputs["axes"] = (replace(axis, curve_points=((0, .1, 0), (10, .1, 0))), *rest)
    elif dependency == "plane":
        plane = replace(inputs["package_planes"][0], revision=2)
        inputs.update(package_planes=(plane,), query=replace(inputs["query"], plane=plane.to_dict()))
    elif dependency == "query":
        inputs["query"] = replace(inputs["query"], revision="2")
    elif dependency == "scope":
        inputs = {**_two_group_inputs(synthetic_frame_inputs), "axis_envelopes": ()}
    elif dependency == "member":
        inputs["groups"] = (replace(group, source_refs=("member:changed",)),)
    elif dependency == "body":
        inputs["groups"] = (replace(group, components=({"exterior": ((2, 2), (3, 2), (3, 3), (2, 3)), "holes": ()},)),)
    else:
        inputs["integration_max_triangles"] = 4
    changed = package.run_scene_grid_relation_package(**_arguments(inputs), cache_path=path)
    assert not changed["cache_hit"] and changed["cache_key"] != baseline["cache_key"]
    assert changed["raw_output"].output_identity != baseline["raw_output"].output_identity


@pytest.mark.parametrize("binding", ("source_identity", "grid", "analysis_plane", "group", "member", "query"))
def test_changed_current_facts_with_old_identities_reject_before_cache(synthetic_frame_inputs, monkeypatch, binding):
    """Retained source IDs alone cannot authenticate mutated nested Body/reference facts."""
    arguments = _arguments({**synthetic_frame_inputs, "axis_envelopes": ()})
    source, = arguments["current_grid_sources"]
    record, = source.value["channels"]
    observation = _json_value(record.observation)
    if binding == "group":
        observation["group"]["group_id"] = "other"
    elif binding == "member":
        observation["group"]["source_refs"] = ["other"]
    elif binding == "query":
        source = replace(source, query=replace(source.query, revision="2"))
    else:
        observation["context"][binding] = {**observation["context"][binding], "tampered": True}
        if binding == "grid":
            observation["context"][binding]["id"] = "other"
        if binding == "analysis_plane":
            observation["context"][binding]["revision"] = 2
    if binding != "query":
        source = replace(source, value={"channels": (replace(record, observation=observation),)})
    raw = replace(arguments["grid_result"]["raw_output"], source_envelopes=(source,))
    arguments.update(current_grid_sources=(source,), grid_result={**arguments["grid_result"], "raw_output": raw})
    monkeypatch.setattr(package, "load_raw_entry", _forbidden)
    with pytest.raises((ValueError, TypeError)):
        package.run_scene_grid_relation_package(**arguments)


@pytest.mark.parametrize("domain", ({}, {"status": "unknown"}, {"status": "authenticated"},
    {"status": "authenticated", "domain_id": "room", "source_identity": {}, "provenance": {}},
    {"status": "absent", "domain_id": "room"}, "room"))
def test_invalid_domain_binding_rejects_before_cache(synthetic_frame_inputs, monkeypatch, tmp_path, domain):
    """A domain label alone cannot masquerade as authenticated independent evidence."""
    arguments = _arguments(synthetic_frame_inputs)
    monkeypatch.setattr(package, "load_raw_entry", _forbidden)
    with pytest.raises((ValueError, TypeError), match="domain_binding"):
        package.run_scene_grid_relation_package(**arguments, domain_binding=domain, cache_path=tmp_path / "raw.json")
