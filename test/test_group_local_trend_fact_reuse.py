"""Invocation-local measurement reuse without weakening current-input authentication."""

from dataclasses import replace
from math import inf, nextafter

import pytest

from ..features import group_local_trend_inputs as fact_inputs
from .test_group_local_trend_evidence_package import _FixtureOwner, _api, _forbidden, _run


def _count_geometry(monkeypatch):
    """Count only the complete Body measurements made by the local fact producer."""
    original, calls = fact_inputs._group_geometry, []

    def counted(group):
        """Record the original group while preserving the real geometry calculation."""
        calls.append(group.group_id)
        return original(group)

    monkeypatch.setattr(fact_inputs, "_group_geometry", counted)
    return calls


@pytest.mark.parametrize("snapshot", ["none", "matching", "reordered"])
@pytest.mark.parametrize("warm", [False, True])
def test_current_owner_measures_each_group_once_per_cold_and_warm_invocation(snapshot, warm, monkeypatch, tmp_path):
    """Preparation shares this call's measurements while independent snapshots remeasure."""
    api, owner = _api(), _FixtureOwner(_api())
    saved = None if snapshot == "none" else _run(api, owner)["current_inputs"]
    if snapshot == "reordered":
        saved = replace(saved, groups=tuple(reversed(saved.groups)),
                        trend_envelopes=tuple(reversed(saved.trend_envelopes)),
                        selected_analysis=tuple(reversed(saved.selected_analysis)))
    path = tmp_path / "local.json"
    if warm:
        _run(api, owner, cache_path=path)
    calls = _count_geometry(monkeypatch)
    result = _run(api, owner, cache_path=path, prepared_inputs=saved)
    assert result["cache_hit"] is warm
    assert calls == ["group_left", "group_right"] * (1 if saved is None else 2)


def test_reordering_original_input_objects_preserves_single_measurement(monkeypatch):
    """Container ordering may change while the invocation retains the same frozen records."""
    api, owner = _api(), _FixtureOwner(_api())
    owner.adjust = lambda item: replace(item, groups=tuple(reversed(item.groups)),
        trend_envelopes=tuple(reversed(item.trend_envelopes)),
        selected_analysis=tuple(reversed(item.selected_analysis)))
    calls = _count_geometry(monkeypatch)
    _run(api, owner)
    assert calls == ["group_left", "group_right"]


@pytest.mark.parametrize("change", ["centroid", "height", "coverage", "missing_selection"])
def test_foreign_snapshot_still_requires_exact_current_measurements(change, monkeypatch):
    """Reused pure facts cannot authenticate modified or incomplete external evidence."""
    api, owner = _api(), _FixtureOwner(_api())
    saved = _run(api, owner)["current_inputs"]
    first, *others = saved.groups
    if change == "centroid":
        first = replace(first, union_centroid=(999., 999.))
    elif change == "height":
        first = replace(first, mean_own_height_m=999.)
    elif change == "coverage":
        first = replace(first, coverage={**first.coverage, "geometry_complete": False})
    else:
        saved = replace(saved, selected_analysis=())
    saved = replace(saved, groups=(first, *others))
    monkeypatch.setattr(api, "_source_envelopes", _forbidden)
    monkeypatch.setattr(api, "load_raw_entry", _forbidden)
    with pytest.raises(ValueError, match="current installed exact Analysis|independently current input"):
        _run(api, owner, prepared_inputs=saved)


@pytest.mark.parametrize("change", ["geometry", "geometry_low_bit", "original_owner", "scope_polygon",
    "query", "trend", "trend_audit", "missing_trend", "selection_mesh", "selection_refs",
    "selection_parts", "selection_complete", "selection_failure", "missing_selection"])
def test_measurement_reuse_binds_full_contents_under_unchanged_ids(change, monkeypatch):
    """Opaque IDs cannot hide geometry, query, source-audit or exact-selection changes."""
    api, owner = _api(), _FixtureOwner(_api())
    current = _run(api, owner)["current_inputs"]
    scope, query, trends, selections = (current.scope, current.trend_query,
                                       current.trend_envelopes, current.selected_analysis)
    if change in {"geometry", "geometry_low_bit"}:
        mesh = next(item for item in scope.metric_scene.geometries if item.id == "mesh_left")
        x, y, z = mesh.vertices[0]
        moved = nextafter(x, inf) if change == "geometry_low_bit" else x + .25
        mesh = replace(mesh, vertices=((moved, y, z), *mesh.vertices[1:]))
        scene = replace(scope.metric_scene, geometries=tuple(mesh if item.id == mesh.id else item
                                                            for item in scope.metric_scene.geometries))
        scope = replace(scope, metric_scene=scene)
    elif change == "original_owner":
        scene = replace(scope.original_scene, source_objects=tuple(
            replace(item, source_id="foreign-product") if item.id == selections[0].member_id else item
            for item in scope.original_scene.source_objects))
        scope = replace(scope, original_scene=scene)
    elif change == "scope_polygon":
        scope = replace(scope, scope_polygon={"type": "Polygon", "coordinates": ()})
    elif change == "query":
        query = replace(query, revision="changed-query")
    elif change in {"trend", "trend_audit", "missing_trend"}:
        source, *others = trends
        if change == "missing_trend":
            trends = tuple(others)
        elif change == "trend_audit":
            trends = (replace(source, explanation="changed source audit"), *others)
        else:
            channels = tuple(replace(row, observation={**row.observation,
                "descriptor": {**row.observation["descriptor"], "angle": 45.}})
                if row.channel == "overall_group_axis" else row for row in source.value["channels"])
            trends = (replace(source, value={"channels": channels}), *others)
            assert trends[0].cache_identity == source.cache_identity
    else:
        first, *others = selections
        if change == "missing_selection":
            selections = tuple(others)
        else:
            if change == "selection_mesh":
                mesh, = first.meshes
                first = replace(first, meshes=(replace(mesh, vertices=tuple((x, y, z + 1.)
                                                                          for x, y, z in mesh.vertices)),))
            elif change == "selection_refs":
                first = replace(first, selected_refs=("changed-representation",))
            elif change == "selection_parts":
                first = replace(first, parts=({"source_part_ref": "changed-part"},))
            elif change == "selection_complete":
                first = replace(first, complete=False)
            else:
                first = replace(first, failures=({"reason": "changed-selection-failure"},))
            selections = (first, *others)
    assert scope.content_fingerprint == current.scope.content_fingerprint

    def measure(scope=current.scope, query=current.trend_query, trends=current.trend_envelopes,
                selections=current.selected_analysis):
        """Use the complete pure-fact input path for either version of the same IDs."""
        return fact_inputs.build_group_local_trend_facts(scope, trend_query=query,
            trend_envelopes=trends, selected_analysis=selections)

    expected = measure(scope, query, trends, selections)
    calls = _count_geometry(monkeypatch)
    with fact_inputs._reuse_group_local_trend_facts():
        baseline = measure()
        assert measure() == baseline and len(calls) == 2
        changed = measure(scope, query, trends, selections)
        assert changed == expected and len(calls) == 4
        assert measure(scope, query, trends, selections) == expected and len(calls) == 4


@pytest.mark.parametrize("refuse", [False, True])
def test_measurement_reuse_ends_on_package_return_and_refusal(refuse, monkeypatch):
    """Standalone measurements after either package outcome cannot inherit its memo."""
    api, owner = _api(), _FixtureOwner(_api())
    saved = _run(api, owner)["current_inputs"]
    calls = _count_geometry(monkeypatch)
    if refuse:
        owner.adjust = lambda inputs: replace(inputs, groups=(
            replace(inputs.groups[0], mean_own_height_m=999.), *inputs.groups[1:]))
        with pytest.raises(ValueError, match="current installed exact Analysis"):
            _run(api, owner)
    else:
        _run(api, owner)
    assert calls == ["group_left", "group_right"]
    calls.clear()
    facts = fact_inputs.build_group_local_trend_facts(saved.scope, trend_query=saved.trend_query,
        trend_envelopes=saved.trend_envelopes, selected_analysis=saved.selected_analysis)
    assert facts == saved.groups and calls == ["group_left", "group_right"]


def test_owner_returning_an_external_bundle_still_gets_independent_measurement(monkeypatch):
    """Only facts measured inside the invocation can avoid another pure calculation."""
    api, owner = _api(), _FixtureOwner(_api())
    saved = _run(api, owner)["current_inputs"]
    owner.prepare_local_trend_inputs = lambda scope: replace(saved, scope=scope)
    calls = _count_geometry(monkeypatch)
    _run(api, owner)
    assert calls == ["group_left", "group_right"]
    saved = replace(saved, groups=(replace(saved.groups[0], union_centroid=(999., 999.)), *saved.groups[1:]))
    calls.clear()
    with pytest.raises(ValueError, match="current installed exact Analysis"):
        _run(api, owner)
    assert calls == ["group_left", "group_right"]


@pytest.mark.parametrize("complete", [0, 1, None, [], [True], "true", {}])
def test_selected_analysis_requires_an_actual_boolean_complete_flag(complete):
    """Truthy, numerically equal or mutable values cannot stand in for evidence completeness."""
    owner = _FixtureOwner(_api())
    with pytest.raises(TypeError, match="complete must be a boolean"):
        replace(owner.selections[0], complete=complete)


@pytest.mark.parametrize("detached", ["scope", "query", "trend", "selection"])
def test_equal_detached_records_are_measured_independently(detached, monkeypatch):
    """A separately created snapshot cannot reuse another object's prior measurement."""
    current = _run(_api(), _FixtureOwner(_api()))["current_inputs"]
    scope, query, trends, selections = (current.scope, current.trend_query,
                                       current.trend_envelopes, current.selected_analysis)
    if detached == "scope":
        scope = replace(scope)
    elif detached == "query":
        query = replace(query)
    elif detached == "trend":
        trends = (replace(trends[0]), *trends[1:])
    else:
        selections = (replace(selections[0]), *selections[1:])
    calls = _count_geometry(monkeypatch)
    with fact_inputs._reuse_group_local_trend_facts():
        fact_inputs.build_group_local_trend_facts(current.scope, trend_query=current.trend_query,
            trend_envelopes=current.trend_envelopes, selected_analysis=current.selected_analysis)
        changed = fact_inputs.build_group_local_trend_facts(scope, trend_query=query,
            trend_envelopes=trends, selected_analysis=selections)
        assert changed == current.groups and len(calls) == 4
        assert fact_inputs.build_group_local_trend_facts(scope, trend_query=query,
            trend_envelopes=trends, selected_analysis=selections) == changed and len(calls) == 4


def test_python_equal_trend_audit_values_do_not_share_a_measurement(monkeypatch):
    """Boolean and integer audit values have distinct evidence identities despite Python equality."""
    current = _run(_api(), _FixtureOwner(_api()))["current_inputs"]
    source, *others = current.trend_envelopes

    def sources(flag):
        """Retain the actual channel while changing a type-sensitive source-audit fact."""
        channels = tuple(replace(row, observation={**row.observation, "type_sensitive_audit": flag})
            if row.channel == "overall_group_axis" else row for row in source.value["channels"])
        return (replace(source, value={"channels": channels}), *others)

    boolean, integer = sources(True), sources(1)
    assert boolean == integer
    expected = fact_inputs.build_group_local_trend_facts(current.scope, trend_query=current.trend_query,
        trend_envelopes=integer, selected_analysis=current.selected_analysis)
    calls = _count_geometry(monkeypatch)
    with fact_inputs._reuse_group_local_trend_facts():
        first = fact_inputs.build_group_local_trend_facts(current.scope, trend_query=current.trend_query,
            trend_envelopes=boolean, selected_analysis=current.selected_analysis)
        second = fact_inputs.build_group_local_trend_facts(current.scope, trend_query=current.trend_query,
            trend_envelopes=integer, selected_analysis=current.selected_analysis)
    assert first != expected
    assert second == expected and len(calls) == 4
