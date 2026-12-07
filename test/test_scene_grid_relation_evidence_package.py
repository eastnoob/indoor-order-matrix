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
    result = grid_package.run_group_grid_alignment_package_from_retained_facts(**inputs)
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
    result = package.run_scene_grid_relation_package_from_retained_facts(**arguments)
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
    first = package.run_scene_grid_relation_package_from_retained_facts(**arguments, cache_path=path)
    saved = path.read_bytes()
    monkeypatch.setattr(package.kernel, "calculate_scene_grid_relation", _forbidden)
    monkeypatch.setattr(package, "save_raw_output", _forbidden)
    second = package.run_scene_grid_relation_package_from_retained_facts(**arguments, cache_path=path)
    assert not first["cache_hit"] and second["cache_hit"]
    assert first["raw_output"] == second["raw_output"] and path.read_bytes() == saved
    assert second["status"]["freshness"] == second["cache_status"]["freshness"] == "fresh"


@pytest.mark.parametrize("fault", ("stale", "contract", "source", "output", "plane", "grid_reference", "missing_current"))
def test_bad_upstream_rejected_before_cache(synthetic_frame_inputs, monkeypatch, tmp_path, fault):
    """A matching scene receipt never substitutes its historical context for current facts."""
    arguments = _arguments(synthetic_frame_inputs)
    package.run_scene_grid_relation_package_from_retained_facts(**arguments, cache_path=tmp_path / "raw.json")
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
        package.run_scene_grid_relation_package_from_retained_facts(**arguments, cache_path=tmp_path / "raw.json")


def test_domain_and_recipe_invalidate(synthetic_frame_inputs, monkeypatch, tmp_path):
    """An explicit domain declaration and relation recipe are real scene dependencies."""
    arguments = _arguments(synthetic_frame_inputs)
    first = package.run_scene_grid_relation_package_from_retained_facts(**arguments, cache_path=tmp_path / "raw.json")
    domain = package.run_scene_grid_relation_package_from_retained_facts(**arguments, domain_binding={
        "status": "authenticated", "domain_id": "room", "source_identity": {"sha256": "independent-room"},
        "provenance": {"basis": "caller_authenticated_independent_finite_domain"}},
                                                     cache_path=tmp_path / "raw.json")
    assert domain["cache_key"] != first["cache_key"] and not domain["cache_hit"]
    assert domain["raw_output"].output_identity != first["raw_output"].output_identity
    monkeypatch.setattr(package.kernel, "ALGORITHM_VERSION", "scene-grid-relation/test-next")
    changed = package.run_scene_grid_relation_package_from_retained_facts(**arguments, cache_path=tmp_path / "raw.json")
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
        result = package.run_scene_grid_relation_package_from_retained_facts(**arguments)
        relation = result["raw_output"].outputs[0].observation
        assert len(relation["groups"]) == 2 and len(relation["pairs"]) == 1
        assert relation["pairs"][0]["delta_xy"] == (3, 4)


@pytest.mark.parametrize("dependency", ("source", "grid", "axis", "plane", "query", "scope", "member", "body", "upstream_recipe"))
def test_current_dependency_changes_invalidate(synthetic_frame_inputs, tmp_path, dependency):
    """Changed actual producer inputs cannot reuse a previous scene relation receipt."""
    inputs = {**synthetic_frame_inputs, "axis_envelopes": ()}
    arguments = _arguments(inputs)
    path = tmp_path / "raw.json"
    baseline = package.run_scene_grid_relation_package_from_retained_facts(**arguments, cache_path=path)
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
    changed = package.run_scene_grid_relation_package_from_retained_facts(**_arguments(inputs), cache_path=path)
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
        package.run_scene_grid_relation_package_from_retained_facts(**arguments)


@pytest.mark.parametrize("domain", ({}, {"status": "unknown"}, {"status": "authenticated"},
    {"status": "authenticated", "domain_id": "room", "source_identity": {}, "provenance": {}},
    {"status": "absent", "domain_id": "room"}, "room"))
def test_invalid_domain_binding_rejects_before_cache(synthetic_frame_inputs, monkeypatch, tmp_path, domain):
    """A domain label alone cannot masquerade as authenticated independent evidence."""
    arguments = _arguments(synthetic_frame_inputs)
    monkeypatch.setattr(package, "load_raw_entry", _forbidden)
    with pytest.raises((ValueError, TypeError), match="domain_binding"):
        package.run_scene_grid_relation_package_from_retained_facts(**arguments, domain_binding=domain, cache_path=tmp_path / "raw.json")


def _position_processor():
    """Create the explicit opt-in recipe without changing old raw-only callers."""
    from ..features.scene_grid_position_processing import build_scene_grid_position_processor
    return build_scene_grid_position_processor()


def _processed_path(path, result):
    """Locate the existing shared processed receipt naming convention."""
    return path.parent / ("processed-" + result["processed_output"].processing_identity + ".json")


def test_default_raw_callers_stay_lazy_in_a_fresh_process(synthetic_frame_inputs, tmp_path):
    """Default import and real raw-only invocation must never import SciPy/highspy."""
    import subprocess
    import sys
    from pathlib import Path
    arguments = _arguments(synthetic_frame_inputs)
    input_path = tmp_path / "upstream.json"
    input_path.write_text(json.dumps({"raw": serialize_evidence_package_output(arguments["grid_result"]["raw_output"]),
        "contract": arguments["current_grid_contract"]}), encoding="utf-8")
    code = """
import builtins, importlib, json, pathlib, sys
original_import = builtins.__import__
def guarded(name, *args, **kwargs):
    \"\"\"Reject optional numerical imports on the default raw-only path.\"\"\"
    if name.split('.')[0] in {'scipy', 'highspy'}:
        raise AssertionError('raw-only numerical import: ' + name)
    return original_import(name, *args, **kwargs)
builtins.__import__ = guarded
sys.path.insert(0, sys.argv[3])
scene = importlib.import_module(sys.argv[2])
core = importlib.import_module(sys.argv[2].rsplit('.', 1)[0] + '.field_core')
data = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8'))
raw = core.deserialize_evidence_package_output(data['raw'])
grid = {'raw_output': raw, 'contract': data['contract'], 'status': {'freshness': 'fresh', 'recompute_required': False},
        'package_freshness': 'fresh'}
result = scene.run_scene_grid_relation_package_from_retained_facts(grid, scene_id='lazy-control', current_grid_sources=raw.source_envelopes,
    current_grid_contract=data['contract'])
assert result['processed_output'] is None and result['processed_cache_hit'] is False
processing = importlib.import_module(sys.argv[2].rsplit('.', 1)[0] + '.scene_grid_position_processing')
processor = processing.build_scene_grid_position_processor()
assert processor.parameters['recipe_versions']['highspy']
assert not any(name.split('.')[0] in {'scipy', 'highspy'} for name in sys.modules)
"""
    completed = subprocess.run([sys.executable, "-B", "-c", code, str(input_path), package.__name__, str(Path(__file__).resolve().parents[2])],
                               capture_output=True, text=True, check=False)
    assert completed.returncode == 0, completed.stdout + completed.stderr


def test_default_raw_lifecycle_never_enters_processed_work(synthetic_frame_inputs, tmp_path, monkeypatch):
    """Existing default callers keep their raw API and bypass processed storage."""
    from ..features.field_core import EvidencePackage
    arguments = _arguments(synthetic_frame_inputs)
    path = tmp_path / "raw.json"
    monkeypatch.setattr(EvidencePackage, "process_output", _forbidden)
    monkeypatch.setattr(package, "load_processed_entry", _forbidden)
    monkeypatch.setattr(package, "save_processed_output", _forbidden)
    first = package.run_scene_grid_relation_package_from_retained_facts(**arguments, cache_path=path)
    saved = path.read_bytes()
    second = package.run_scene_grid_relation_package_from_retained_facts(**arguments, cache_path=path)
    assert first["processed_output"] is second["processed_output"] is None
    assert first["processed_cache_hit"] is second["processed_cache_hit"] is False
    assert second["cache_hit"] and path.read_bytes() == saved


def test_processed_hit_skips_callback_solver_and_all_saves(position_arguments, tmp_path, monkeypatch):
    """A complete saved publication is admitted without rerunning either port."""
    from ..features import grid_position_recurrence as solver
    from ..features.field_core import EvidencePackage
    path, processor = tmp_path / "raw.json", _position_processor()
    first = package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=path, output_processor=processor)
    assert first["processed_output"].error_code is None, first["processed_output"].explanation
    saved = {item: item.read_bytes() for item in (path, _processed_path(path, first))}
    monkeypatch.setattr(package.kernel, "calculate_scene_grid_relation", _forbidden)
    monkeypatch.setattr(EvidencePackage, "evaluate", _forbidden)
    monkeypatch.setattr(EvidencePackage, "process_output", _forbidden)
    monkeypatch.setattr(solver, "solve_centroid_recurrence", _forbidden)
    monkeypatch.setattr(package, "save_raw_output", _forbidden)
    monkeypatch.setattr(package, "save_processed_output", _forbidden)
    second = package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=path,
        output_processor=replace(processor, function=_forbidden), require_raw_cache_hit=True)
    assert first["cache_hit"] is first["processed_cache_hit"] is False
    assert second["cache_hit"] is second["processed_cache_hit"] is True
    assert second["processed_output"] == first["processed_output"]
    assert {item: item.read_bytes() for item in saved} == saved


def test_opt_in_and_recipe_change_only_process_the_existing_raw(position_arguments, tmp_path, monkeypatch):
    """Processing configuration never changes raw identities or receipt bytes."""
    path, processor = tmp_path / "raw.json", _position_processor()
    raw_only = package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=path)
    raw_bytes = path.read_bytes()
    monkeypatch.setattr(package.kernel, "calculate_scene_grid_relation", _forbidden)
    monkeypatch.setattr(package, "save_raw_output", _forbidden)
    first = package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=path,
                                                   output_processor=processor, require_raw_cache_hit=True)
    second = package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=path,
        output_processor=replace(processor, version="processing-recipe-control/2"), require_raw_cache_hit=True)
    assert first["cache_hit"] and second["cache_hit"]
    assert not first["processed_cache_hit"] and not second["processed_cache_hit"]
    assert first["raw_output"] == second["raw_output"] == raw_only["raw_output"]
    assert first["contract"] == second["contract"] == raw_only["contract"]
    assert first["processed_output"].processing_identity != second["processed_output"].processing_identity
    assert len(list(tmp_path.glob("processed-*.json"))) == 2 and path.read_bytes() == raw_bytes
    restored = package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=path,
        output_processor=replace(processor, function=_forbidden), require_raw_cache_hit=True)
    assert restored["processed_cache_hit"] and restored["processed_output"] == first["processed_output"]


@pytest.mark.parametrize("fault", ("corrupt", "missing_row", "own_member", "body", "anchor", "context", "formula",
                                  "geometry_null", "numerical_null"))
def test_invalid_processed_candidate_reprocesses_only(position_arguments, tmp_path, monkeypatch, fault):
    """Even digest-consistent semantic damage is a processed-only cache miss."""
    path, processor = tmp_path / "raw.json", _position_processor()
    first = package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=path, output_processor=processor)
    processed_path = _processed_path(path, first)
    raw_bytes = path.read_bytes()
    if fault == "corrupt":
        processed_path.write_bytes(b"{truncated")
    else:
        processed = first["processed_output"]
        row, *rest = processed.outputs
        if fault == "missing_row":
            damaged = replace(processed, outputs=(row,))
        elif fault in {"geometry_null", "numerical_null"}:
            damaged = replace(processed, outputs=_null_rows(processed.outputs,
                numerical=fault == "numerical_null", diagnostics=None if fault == "geometry_null" else {
                    "terminal_status": "TIME_CAP", "message": "bounded control"}))
        else:
            key = {"own_member": "member_ids", "body": "body_fingerprint", "anchor": "anchor_fingerprint",
                   "context": "context_fingerprint", "formula": "e_i"}[fault]
            value = ("foreign",) if fault == "own_member" else 77 if fault == "formula" else "foreign"
            damaged = replace(processed, outputs=(replace(row, provenance={**row.provenance, key: value}), *rest))
        package.save_processed_output(processed_path, damaged)
    calls = []

    def reprocess(raw, parameters):
        """Count actual complete callback retries while retaining production logic."""
        calls.append(raw.output_identity)
        return processor.function(raw, parameters)

    monkeypatch.setattr(package.kernel, "calculate_scene_grid_relation", _forbidden)
    monkeypatch.setattr(package, "save_raw_output", _forbidden)
    repaired = package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=path,
        output_processor=replace(processor, function=reprocess), require_raw_cache_hit=True)
    assert repaired["cache_hit"] is True and repaired["processed_cache_hit"] is False
    assert repaired["processed_output"] == first["processed_output"] or (
        [row.observation for row in repaired["processed_output"].outputs] ==
        [row.observation for row in first["processed_output"].outputs])
    assert calls == [first["raw_output"].output_identity] and path.read_bytes() == raw_bytes
    assert len(repaired["processed_output"].outputs) == 2
    monkeypatch.setattr(package, "save_processed_output", _forbidden)
    restored = package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=path,
        output_processor=replace(processor, function=_forbidden), require_raw_cache_hit=True)
    assert restored["processed_cache_hit"] is True


@pytest.mark.parametrize("fault", ("manifest", "geometry_null", "numerical_null"))
def test_invalid_fresh_manifest_becomes_empty_uncached_error(position_arguments, tmp_path, monkeypatch, fault):
    """The same validator rejects fresh incomplete or fabricated-null results before save/publication."""
    processor, path = _position_processor(), tmp_path / "raw.json"

    def incomplete(raw, parameters):
        """Forge generically valid rows that violate complete scope or actual null semantics."""
        rows = processor.function(raw, parameters)
        if fault == "manifest":
            return rows[:1]
        return _null_rows(rows, numerical=fault == "numerical_null",
            diagnostics=None if fault == "geometry_null" else {"terminal_status": "TIME_CAP", "message": "bounded control"})

    monkeypatch.setattr(package, "save_processed_output", _forbidden)
    result = package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=path,
                                                    output_processor=replace(processor, function=incomplete))
    assert result["processed_output"].error_code == "OUTPUT_PROCESSING_FAILED"
    assert result["processed_output"].outputs == () and result["raw_output"].outputs
    assert not list(tmp_path.glob("processed-*.json"))


@pytest.mark.parametrize("cached", (False, True))
def test_processing_obeys_current_publication_freshness(position_arguments, tmp_path, monkeypatch, cached):
    """An old hit cannot replace the current freshness decision for either processing path."""
    path, processor = tmp_path / "raw.json", _position_processor()
    if cached:
        first = package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=path, output_processor=processor)
        saved = _processed_path(path, first).read_bytes()
    evaluate = package.evaluate_evidence_package_freshness

    def current_stale(*, cached_contract, current_contract):
        """Change only the current publication decision, keeping raw lookup independent."""
        status = evaluate(cached_contract=cached_contract, current_contract=current_contract)
        scene_publication = (cached_contract is current_contract
                             and current_contract["package_id"] == package.PACKAGE_ID)
        return {**status, "freshness": "stale", "recompute_required": True} if scene_publication else status

    monkeypatch.setattr(package, "evaluate_evidence_package_freshness", current_stale)
    monkeypatch.setattr(package, "load_processed_entry", _forbidden)
    monkeypatch.setattr(package, "save_processed_output", _forbidden)
    result = package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=path,
                                                   output_processor=replace(processor, function=_forbidden))
    assert result["package_freshness"] == "stale" and result["processed_cache_hit"] is False
    assert result["processed_output"].error_code == "OUTPUT_SOURCE_NOT_FRESH" and not result["processed_output"].outputs
    if cached:
        assert _processed_path(path, first).read_bytes() == saved


@pytest.mark.parametrize("fault", ("missing", "no_path", "corrupt", "stale", "mismatched_sources"))
def test_strict_scene_raw_miss_rejects_before_any_work(position_arguments, tmp_path, monkeypatch, fault):
    """Strict replay cannot enter raw evaluation, save or either processing path."""
    from ..features.field_core import EvidencePackage
    path, processor = tmp_path / "raw.json", _position_processor()
    if fault not in {"missing", "no_path"}:
        first = package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=path)
        if fault == "corrupt":
            path.write_bytes(b"{truncated")
        elif fault == "stale":
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["contract"]["package_identity"] = "stale"
            path.write_text(json.dumps(payload), encoding="utf-8")
        else:
            sources = tuple(replace(source, provenance={**source.provenance, "saved_only": True})
                            for source in first["raw_output"].source_envelopes)
            package.save_raw_output(path, cache_key=first["cache_key"], contract=first["contract"],
                                    raw_output=replace(first["raw_output"], source_envelopes=sources))
    saved = path.read_bytes() if path.exists() else None
    for name in ("save_raw_output", "load_processed_entry", "save_processed_output"):
        monkeypatch.setattr(package, name, _forbidden)
    monkeypatch.setattr(package.kernel, "calculate_scene_grid_relation", _forbidden)
    monkeypatch.setattr(EvidencePackage, "evaluate", _forbidden)
    monkeypatch.setattr(EvidencePackage, "process_output", _forbidden)
    with pytest.raises(ValueError, match="raw cache hit"):
        package.run_scene_grid_relation_package_from_retained_facts(**position_arguments, cache_path=None if fault == "no_path" else path,
            output_processor=replace(processor, function=_forbidden), require_raw_cache_hit=True)
    assert (path.read_bytes() if path.exists() else None) == saved


# Fixtures remain local to the allowed processor test module rather than changing shared inputs.
from .test_scene_grid_position_processing import _null_rows, position_arguments, position_inputs
