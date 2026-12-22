"""Exercise registered Grid and Scene Grid reuse with legitimately resealed receipts."""

from dataclasses import replace

import pytest

from ..features import group_grid_alignment_evidence_package as grid
from ..features import scene_grid_relation_evidence_package as scene
from ..features.evidence_package_storage import save_raw_output
from ..features.field_core import FieldQuery, _json_value
from .test_group_current_scope_gate import _grid_owner
from .test_group_grid_alignment_package_contract import synthetic_frame_inputs


@pytest.fixture
def requests(synthetic_frame_inputs, tmp_path):
    """Share a confirmed fixture owner across the upstream and downstream requests."""
    owner = _grid_owner(synthetic_frame_inputs)
    query = FieldQuery(frame="world", plane=owner.scene.context.analysis_plane)
    return (dict(current_owner=owner, query=query, cache_path=tmp_path / "grid.json"),
            dict(current_owner=owner, scene_id="fixture", grid_options={"query": query},
                 cache_path=tmp_path / "scene.json"))


def _reseal(result, path, channel, field, keys, *, missing=False):
    """Change just one published claim without disturbing the contract or cache envelope."""
    raw = result["raw_output"]
    outputs = list(raw.outputs)
    index = next(i for i, row in enumerate(outputs) if row.channel == channel)
    row = outputs[index]
    value = target = _json_value(getattr(row, field))
    for key in keys[:-1]:
        target = target[key]
    if missing:
        del target[keys[-1]]
    else:
        target[keys[-1]]["metric_scene_fingerprint"] = "a" * 64
    outputs[index] = replace(row, **{field: value})
    save_raw_output(path, cache_key=result["cache_key"], contract=result["contract"],
                    raw_output=replace(raw, outputs=tuple(outputs)))


def _forbidden(*args, **kwargs):
    """Neither strict refusal nor valid warm replay may run the guarded operation."""
    pytest.fail("strict cache replay reached a forbidden operation")


@pytest.mark.parametrize("fault", ["source_ids", "derived_from", "trend_ref", "axis_ref", "no_trend"])
def test_grid_keeps_each_row_bound_to_its_own_group(requests, monkeypatch, fault):
    """Reject references to another admitted group's real geometry or direction."""
    from .test_confirmed_analysis_scope import _mesh

    options, scene_options = requests
    owner = options["current_owner"]
    owner.scene = replace(owner.scene, geometries=tuple(
        _mesh("touch-mesh", 2., 3., 3., 4.) if mesh.id == "touch-mesh" else mesh for mesh in owner.scene.geometries))
    if fault == "no_trend":
        options["axis_envelopes"] = scene_options["grid_options"]["axis_envelopes"] = ()
    result = grid.run_group_grid_alignment_package(**options)
    raw = result["raw_output"]
    channel = "direction_deviation" if fault in {"trend_ref", "axis_ref"} else "bay_overlap"
    first, second = (row for row in raw.outputs if row.channel == channel)
    if fault == "no_trend":
        monkeypatch.setattr(grid.kernel, "calculate_group_grid_alignment", _forbidden)
        warm = grid.run_group_grid_alignment_package(**options, require_raw_cache_hit=True)
        assert warm["cache_hit"] and warm["raw_output"] == raw
        assert scene.run_scene_grid_relation_package(warm, **scene_options)["model_currentness"] == "current"
        return
    if fault == "trend_ref":
        changed = replace(first, derived_from=tuple(
            ref for row, expected in ((first, grid.SOURCE_CHANNEL), (second, "overall_group_axis"))
            for ref in row.derived_from if ref.channel == expected))
    elif fault == "axis_ref":
        observation = _json_value(first.observation)
        observation["axis"]["source_reference"] = second.observation["axis"]["source_reference"]
        changed = replace(first, observation=observation)
    else:
        changed = replace(first, **{fault: getattr(second, fault)})
    assert changed != first
    saved = replace(raw, outputs=tuple(changed if row is first else row for row in raw.outputs))
    save_raw_output(options["cache_path"], cache_key=result["cache_key"], contract=result["contract"], raw_output=saved)
    monkeypatch.setattr(grid.kernel, "calculate_group_grid_alignment", _forbidden)
    with pytest.raises(ValueError, match="Grid replay requires a current raw cache hit"):
        grid.run_group_grid_alignment_package(**options, require_raw_cache_hit=True)
    # An external receipt registered by an older producer still needs the same
    # group-level check before the scene can inherit its lineage.
    foreign = {**result, "raw_output": saved}
    owner.record_current_grid_publication(owner.revalidate_current_scope(), foreign)
    with pytest.raises(ValueError, match="upstream Grid output"):
        scene.run_scene_grid_relation_package(foreign, **scene_options)


@pytest.mark.parametrize("channel,field,keys,missing", [
    ("bay_overlap", "provenance", ("body_provenance", "current_scope"), False),
    ("direction_deviation", "provenance", ("body_provenance", "current_scope"), True),
    ("grid_reference", "observation", ("reference", "selection_provenance", "current_scope"), False),
])
def test_current_grid_refuses_resealed_claims_before_owner_registration(
        requests, monkeypatch, channel, field, keys, missing):
    """Rejection cannot register a foreign receipt with the owner for Scene Grid reuse."""
    options, scene_options = requests
    original = grid.run_group_grid_alignment_package(**options)
    _reseal(original, options["cache_path"], channel, field, keys, missing=missing)
    with monkeypatch.context() as guard:
        guard.setattr(grid.kernel, "calculate_group_grid_alignment", _forbidden)
        guard.setattr(options["current_owner"], "record_current_grid_publication", _forbidden)
        with pytest.raises(ValueError, match="raw cache hit"):
            grid.run_group_grid_alignment_package(**options, require_raw_cache_hit=True)
    repaired = grid.run_group_grid_alignment_package(**options)
    assert not repaired["cache_hit"] and repaired["raw_output"] == original["raw_output"]
    assert scene.run_scene_grid_relation_package(repaired, **scene_options)["model_currentness"] == "current"


@pytest.mark.parametrize("keys", [
    ("domain_binding", "provenance"),
    ("domain_binding", "source_identity", "current_scope"),
    ("source_scope", "source_identity", "current_scope"),
    ("grid_context", "body_provenance", "current_scope"),
    ("grid_reference", "selection_provenance", "current_scope"),
    ("upstream_grid_output", "outputs", 0, "provenance", "body_provenance", "current_scope"),
    ("groups", 0, "grid_channels", "bay_overlap", "provenance", "body_provenance", "current_scope"),
    ("groups", 0, "grid_channels", "grid_reference", "observation", "reference",
     "selection_provenance", "current_scope"),
])
def test_current_scene_checks_independent_scope_and_all_copies(requests, monkeypatch, keys):
    """A fresh upstream and a valid file digest cannot authorize divergent copies."""
    options, scene_options = requests
    upstream = grid.run_group_grid_alignment_package(**options)
    original = scene.run_scene_grid_relation_package(upstream, **scene_options)
    _reseal(original, scene_options["cache_path"], scene.kernel.CHANNEL, "observation", keys)
    monkeypatch.setattr(grid.kernel, "calculate_group_grid_alignment", _forbidden)
    with monkeypatch.context() as guard:
        guard.setattr(scene.kernel, "calculate_scene_grid_relation", _forbidden)
        with pytest.raises(ValueError, match="raw cache hit"):
            scene.run_scene_grid_relation_package(upstream, **scene_options, require_raw_cache_hit=True)
    repaired = scene.run_scene_grid_relation_package(upstream, **scene_options)
    assert not repaired["cache_hit"] and repaired["raw_output"] == original["raw_output"]
    monkeypatch.setattr(scene.kernel, "calculate_scene_grid_relation", _forbidden)
    assert scene.run_scene_grid_relation_package(upstream, **scene_options, require_raw_cache_hit=True)["cache_hit"]


def test_historical_scene_with_registered_grid_keeps_absent_domain(requests, monkeypatch):
    """Retained replay of a registered publication requires no fresh domain authority."""
    options, scene_options = requests
    upstream = grid.run_group_grid_alignment_package(**options)
    replay = dict(grid_result=upstream, scene_id="historical", cache_path=scene_options["cache_path"],
                  current_grid_sources=upstream["raw_output"].source_envelopes,
                  current_grid_contract=upstream["contract"])
    first = scene.run_scene_grid_relation_package_from_retained_facts(**replay)
    assert first["raw_output"].outputs[0].observation["domain_binding"]["status"] == "absent"
    monkeypatch.setattr(scene.kernel, "calculate_scene_grid_relation", _forbidden)
    warm = scene.run_scene_grid_relation_package_from_retained_facts(**replay, require_raw_cache_hit=True)
    assert warm["cache_hit"] and warm["model_currentness"] == "historical"


def test_nested_grid_reuses_multiple_groups_on_one_revalidation(synthetic_frame_inputs, tmp_path, monkeypatch):
    """Warm internal replay keeps the complete group manifest and every group channel."""
    from .test_group_local_trend_evidence_package import _FixtureOwner, _api

    owner = _FixtureOwner(_api())
    owner.scene = replace(owner.scene, authored_grids=(synthetic_frame_inputs["grid"],),
                          authored_grid_axes=synthetic_frame_inputs["axes"])
    options = dict(current_owner=owner, scene_id="two-groups", cache_path=tmp_path / "scene.json")
    grid_options = dict(cache_path=tmp_path / "grid.json")
    original = scene.run_scene_grid_relation_package(**options, grid_options=grid_options)
    assert len(original["raw_output"].outputs[0].observation["groups"]) == 2
    monkeypatch.setattr(grid.kernel, "calculate_group_grid_alignment", _forbidden)
    monkeypatch.setattr(scene.kernel, "calculate_scene_grid_relation", _forbidden)
    warm = scene.run_scene_grid_relation_package(**options, require_raw_cache_hit=True,
        grid_options={**grid_options, "require_raw_cache_hit": True})
    assert warm["cache_hit"] and warm["raw_output"] == original["raw_output"]
    assert owner.events == ["revalidate", "revalidate"]


@pytest.mark.parametrize("fault", [
    None, "address", "endpoints", "pair_lineage", "missing_pair", "node_body", "typed_plane", "endpoint_member",
])
def test_current_scene_pair_registration_is_complete_and_typed(synthetic_frame_inputs, tmp_path, monkeypatch, fault):
    """Strict replay authenticates all registered pairs without measuring a single centroid."""
    from ..features import group_distance_output_ports as distance
    from ..features.current_scope_entry import current_distance_bundle
    from .test_group_axis_current_owner import _owner

    owner = _owner(third=True)
    owner.scene = replace(owner.scene, authored_grids=(synthetic_frame_inputs["grid"],),
                          authored_grid_axes=synthetic_frame_inputs["axes"])
    options = dict(current_owner=owner, scene_id="registered", cache_path=tmp_path / "scene.json",
                   grid_options={"cache_path": tmp_path / "grid.json"})
    original = scene.run_scene_grid_relation_package(**options)
    raw = original["raw_output"]
    row, = raw.outputs
    addresses = distance._pair_scope(current_distance_bundle(owner.revalidate_current_scope()))
    assert len(addresses) == 3
    assert {pair["group_ids"]: pair["pair_id"] for pair in row.observation["pairs"]} == addresses

    observation = _json_value(row.observation)
    pair = observation["pairs"][0]
    if fault == "address":
        pair["pair_id"] = "foreign"
    elif fault == "endpoints":
        pair["group_ids"].reverse()
    elif fault == "pair_lineage":
        pair["lineage"] = {}
    elif fault == "missing_pair":
        observation["pairs"].pop()
    elif fault == "node_body":
        observation["groups"][0]["body"]["source_refs"][0] = "foreign"
    elif fault == "typed_plane":
        observation["grid_context"]["analysis_plane"]["origin"][0] = False
    elif fault == "endpoint_member":
        pair["geometry_audit"][pair["group_ids"][0]]["source_refs"][0] = "foreign"
    save_raw_output(options["cache_path"], cache_key=original["cache_key"], contract=original["contract"],
                    raw_output=replace(raw, outputs=(replace(row, observation=observation),)))
    monkeypatch.setattr(grid.kernel, "calculate_group_grid_alignment", _forbidden)
    monkeypatch.setattr(scene.kernel, "_euclidean_pairs_with_geometry", _forbidden)
    if fault is None:
        replay = scene.run_scene_grid_relation_package(**options, require_raw_cache_hit=True)
        assert replay["cache_hit"] and replay["raw_output"] == raw
        return
    with pytest.raises(ValueError, match="scene Grid replay requires a current raw cache hit"):
        scene.run_scene_grid_relation_package(**options, require_raw_cache_hit=True)
