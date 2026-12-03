"""Versioned compact local-trend scope lineage without per-group mesh copies."""

from dataclasses import replace
import json

import pytest

from ..features.current_scope_entry import current_trend_sources, mark_envelopes, scope_binding, scoped_identity
from ..features.confirmed_analysis_scope import _scene_content
from ..features.field_core import (build_field_result_cache_identity, fingerprint_evidence_dependency,
                                   _json_value)
from ..features.group_local_trend_inputs import build_group_local_trend_facts
from .test_group_local_trend_evidence_package import _FixtureOwner, _api, _run


def _scope_and_sources():
    """Build bounded real descriptor envelopes under the existing reducer fixture."""
    owner = _FixtureOwner(_api())
    scope = owner.revalidate_current_scope()
    inputs = owner.prepare_local_trend_inputs(scope)
    return scope, inputs.trend_envelopes


def _encoded(value):
    """Use the production canonical ordering when comparing complete serialized content."""
    return json.dumps(_json_value(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _legacy_mark(envelopes, scope):
    """Reproduce the accepted /1 contract as an independent compatibility expectation."""
    binding = {"schema": "current-complete-original-scope/1", "fingerprint": scope.content_fingerprint,
               "binding": _json_value(scope.binding), "admissions": _json_value(scope.group_admissions),
               "metric_scene": scope.metric_scene.to_dict()}
    result = []
    for envelope in envelopes:
        identity = envelope.cache_identity
        identity = build_field_result_cache_identity(target=envelope.target, query=envelope.query,
            channel_declarations=tuple({"channel": channel} for channel in envelope.channel_set),
            input_fingerprint=fingerprint_evidence_dependency({"original": identity["input_fingerprint"], "scope": binding}),
            source_fingerprint=identity["source_fingerprint"], recipe_fingerprint=identity["recipe_fingerprint"],
            algorithm_version=identity["algorithm_version"], schema_version=identity["schema_version"])
        result.append(replace(envelope, cache_identity=identity, provenance={**envelope.provenance,
            "model_currentness": "current", "confirmed_scope": binding}))
    return tuple(result)


def _compact_inputs(inputs):
    """Use the same opt-in source route as the actual current Bonsai owner."""
    trends = current_trend_sources(inputs.scope, query=inputs.trend_query, compact_scope=True)
    groups = build_group_local_trend_facts(inputs.scope, trend_envelopes=trends,
        trend_query=inputs.trend_query, selected_analysis=inputs.selected_analysis)
    return replace(inputs, trend_envelopes=trends, groups=groups,
                   source_identity=scoped_identity(inputs.scope, compact_scope=True))


def test_default_binding_and_marking_keep_accepted_full_v1_bytes():
    """Existing trend/axis/distance callers retain their exact source contract."""
    scope, sources = _scope_and_sources()
    assert _encoded(mark_envelopes(sources, "current", scope)) == _encoded(_legacy_mark(sources, scope))
    assert scope_binding(scope)["metric_scene"] == scope.metric_scene.to_dict()
    assert scoped_identity(scope)["current_scope"]["schema"] == "current-complete-original-scope/1"


def test_compact_binding_hashes_complete_scene_and_detaches_caller_containers():
    """A compact reference still binds all mesh, context and admission content."""
    scope, _ = _scope_and_sources()
    binding = scope_binding(scope, compact=True)
    assert set(binding) == {"schema", "fingerprint", "binding", "admissions", "metric_scene_fingerprint"}
    assert binding["schema"] == "current-complete-original-scope/2"
    assert binding["metric_scene_fingerprint"] == fingerprint_evidence_dependency(_scene_content(scope.metric_scene))
    binding["binding"]["test_mutation"] = True
    assert "test_mutation" not in scope.binding
    mesh = scope.metric_scene.geometries[0]
    # Unreferenced vertices are still full model content, so this change must
    # invalidate provenance even when it does not alter a measured footprint.
    changed_mesh = replace(mesh, vertices=(*mesh.vertices, (987.654, 123.456, 7.89)))
    changed = replace(scope, metric_scene=replace(scope.metric_scene,
        geometries=(changed_mesh, *scope.metric_scene.geometries[1:])))
    assert scope_binding(changed, compact=True)["metric_scene_fingerprint"] != binding["metric_scene_fingerprint"]
    plane = replace(scope.metric_scene.context.analysis_plane, origin=(1., 0., 0.))
    moved = replace(scope, metric_scene=replace(scope.metric_scene,
        context=replace(scope.metric_scene.context, analysis_plane=plane)))
    assert scope_binding(moved, compact=True)["metric_scene_fingerprint"] != binding["metric_scene_fingerprint"]


def test_compact_provenance_avoids_mesh_times_group_serialized_growth():
    """Adding dense complete source geometry grows one scope source, not every group."""
    scope, sources = _scope_and_sources()
    mesh = scope.metric_scene.geometries[0]
    dense = replace(mesh, vertices=(*mesh.vertices, *((float(i), float(i % 29), 1.25) for i in range(2000))))
    scope = replace(scope, metric_scene=replace(scope.metric_scene,
        geometries=(dense, *scope.metric_scene.geometries[1:])))
    repeated = (sources[0],) * 37
    legacy = mark_envelopes(repeated, "current", scope)
    compact = mark_envelopes(repeated, "current", scope, compact_scope=True)
    assert len(_encoded(compact)) < len(_encoded(legacy)) / 4
    assert all("metric_scene" not in row.provenance["confirmed_scope"] for row in compact)
    assert {row.provenance["confirmed_scope"]["metric_scene_fingerprint"] for row in compact} == {
        fingerprint_evidence_dependency(_scene_content(scope.metric_scene))}
    assert compact[0].cache_identity != legacy[0].cache_identity
    with pytest.raises(TypeError):
        compact[0].provenance["confirmed_scope"]["binding"]["mutate"] = True


def test_compact_and_full_fixture_keep_all_published_readings_and_full_scope_source():
    """Provenance compaction changes identity while leaving every A/B calculation intact."""
    api = _api()
    full = _run(api, _FixtureOwner(api))
    owner = _FixtureOwner(api)
    owner.adjust = _compact_inputs
    compact = _run(api, owner)
    def readings(result):
        """Compare values, states and numerical receipts independently of source IDs."""
        return {(row.target["kind"], row.target["id"], row.channel):
            (row.observation, row.status, row.scale, row.provenance["numerical_receipt"])
            for row in result["raw_output"].outputs}
    assert readings(compact) == readings(full)
    assert compact["contract"]["package_identity"] != full["contract"]["package_identity"]
    scope_records = [record for source in compact["raw_output"].source_envelopes
                     for record in (source.value or {}).get("channels", ())
                     if record.channel == "local_trend_scope_facts"]
    assert len(scope_records) == 1
    scope_source = scope_records[0].observation
    assert _json_value(scope_source["metric_scene"]) == _scene_content(compact["scope"].metric_scene)
    assert _json_value(scope_source["original_scene"]) == _scene_content(compact["scope"].original_scene)


@pytest.mark.parametrize("location", ["trend", "source"])
@pytest.mark.parametrize("field", ["metric_scene_fingerprint", "binding", "admissions", "fingerprint"])
def test_compact_current_binding_mutation_refused_before_source_or_cache(location, field, monkeypatch):
    """A compact hash/authorization claim cannot authenticate its own altered facts."""
    api = _api()
    owner = _FixtureOwner(api)
    def corrupt(inputs):
        """Alter only the claimed compact linkage after legitimate current preparation."""
        inputs = _compact_inputs(inputs)
        binding = scope_binding(inputs.scope, compact=True)
        binding[field] = "foreign-content"
        if location == "source":
            return replace(inputs, source_identity={**inputs.source_identity, "current_scope": binding})
        source = inputs.trend_envelopes[0]
        source = replace(source, provenance={**source.provenance, "confirmed_scope": binding})
        return replace(inputs, trend_envelopes=(source, *inputs.trend_envelopes[1:]))
    def forbidden(*args, **kwargs):
        """Detect a cache/source call occurring before the compact current join."""
        pytest.fail("compact current binding was not checked first")
    owner.adjust = corrupt
    monkeypatch.setattr(api, "_source_envelopes", forbidden)
    monkeypatch.setattr(api, "load_raw_entry", forbidden)
    with pytest.raises(ValueError, match="compact scope binding"):
        _run(api, owner)


def test_bonsai_local_trend_owner_opts_in_while_other_owner_paths_remain_legacy(monkeypatch):
    """The production adapter explicitly chooses compact local-trend provenance."""
    from ..adapters import bonsai_confirmed_scope_owner as adapter
    from ..adapters import ifc_local_trend_geometry
    from .test_bonsai_confirmed_scope_owner import _owner
    owner, _, _ = _owner()
    scope = owner.revalidate_current_scope()
    monkeypatch.setattr(ifc_local_trend_geometry, "prepare_confirmed_wall_support_roster", lambda *a, **k: ())
    inputs = owner.prepare_local_trend_inputs(scope)
    assert inputs.source_identity["current_scope"]["schema"] == "current-complete-original-scope/2"
    assert all(source.provenance["confirmed_scope"]["schema"] == "current-complete-original-scope/2"
               for source in inputs.trend_envelopes)
    assert scoped_identity(scope)["current_scope"]["schema"] == "current-complete-original-scope/1"

@pytest.mark.parametrize("replacement", [None, "legacy", "unknown"])
def test_compact_publication_rejects_mixed_or_missing_scope_protocol(replacement, monkeypatch):
    """Every provenance claim in an opted-in publication must join the same /2 scope."""
    api = _api()
    owner = _FixtureOwner(api)
    def corrupt(inputs):
        """Keep other /2 sources so one missing or downgraded claim cannot hide."""
        inputs = _compact_inputs(inputs)
        source = inputs.trend_envelopes[0]
        provenance = dict(source.provenance)
        if replacement is None:
            provenance.pop("confirmed_scope")
        elif replacement == "legacy":
            provenance["confirmed_scope"] = scope_binding(inputs.scope)
        else:
            provenance["confirmed_scope"] = {"schema": "current-complete-original-scope/999"}
        source = replace(source, provenance=provenance)
        return replace(inputs, trend_envelopes=(source, *inputs.trend_envelopes[1:]))
    def forbidden(*args, **kwargs):
        """Ensure mixed binding refusal precedes source construction."""
        pytest.fail("mixed compact lineage reached source construction")
    owner.adjust = corrupt
    monkeypatch.setattr(api, "_source_envelopes", forbidden)
    with pytest.raises(ValueError, match="compact scope binding"):
        _run(api, owner)
