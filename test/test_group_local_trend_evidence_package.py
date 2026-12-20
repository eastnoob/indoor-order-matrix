"""Publication and reuse controls for the R55 local trend evidence package."""

from dataclasses import replace
from importlib import import_module
import json
from types import SimpleNamespace

import pytest

from ..features._analysis_domain_handoff import domain_handoff
from ..features.confirmed_analysis_scope import ConfirmedScopeError, prepare_confirmed_analysis_scope
from ..features.evidence_package_parameters import ParameterSchema, ParameterSpec
from ..features.evidence_package_storage import load_raw_bytes, save_raw_output, serialize_raw_output_bytes
from ..features.field_core import (
    EvidenceChannelReference, EvidenceOutputProcessor, EvidencePackageChannelReference, FieldQuery,
    FieldResultStatus, serialize_evidence_package_output, serialize_evidence_processed_output,
)
from ..features.group_local_trend_inputs import SelectedMemberAnalysis, build_group_local_trend_facts
from ..features.group_local_trend_storage import LocalTrendObjectStore, LocalTrendReceiptStore
from ..features.group_trend_alignment_field import _build_group_trend_alignment_intrinsic
from .test_group_local_trend_adaptation import _wall
from .test_trend_core_checkpoint_1a import _typed_scene
from ..features.group_local_trend_wall_geometry import AnalyticLineCarrier


def _api():
    """Use the package boundary and give an actionable failure before it exists."""
    return import_module("..features.group_local_trend_evidence_package", __package__)


class _FixtureOwner:
    """Exercise call ordering with neutral fixture inputs and live reducer calls."""

    def __init__(self, api, *, empty=False, partial=False):
        """Set up a synthetic domain and exact fixture Analysis selections."""
        self.api, self.events, self.adjust = api, [], lambda item: item
        scene = _typed_scene()
        geometries, selections = [], []
        selector = {"analysis-left-mesh": ("left_table", "analysis-left"),
                    "analysis-right-mesh": ("right_table", "analysis-right")}
        sources = tuple(replace(item, source_id=original) if item.id in (original, substitute) else item
                        for item in scene.source_objects
                        for original, substitute in (next((pair for pair in selector.values() if item.id in pair), (None, None)),))
        for mesh in scene.geometries:
            if mesh.id in selector:
                original, substitute = selector[mesh.id]
                mesh = replace(mesh, vertices=tuple((x, y, float(i > 1) * 2) for i, (x, y, _) in enumerate(mesh.vertices)))
                selections.append(SelectedMemberAnalysis(original, substitute, (mesh,), (), (), (mesh.id,),
                                                         not partial or original != "right_table", original))
            geometries.append(mesh)
        domain = replace(scene.analysis_domain, selection_method="explicit")
        self.scene = replace(scene, analysis_domain=domain, geometries=tuple(geometries), source_objects=sources,
                             authored_groups=() if empty else scene.authored_groups)
        self.selections = tuple(selections)
        frame = {"analysis_plane": scene.context.analysis_plane, "units": "m", "datum_m": 0., "cut_height_m": 1.5}
        arguments = dict(candidates=(), frame_request=frame, source_revision="current-source", frame_id="frame-1")
        preview = domain_handoff(self.scene, session_state=None, action=None, expected_session_revision=None,
                                 expected_source_revision=None, **arguments)
        action = {"kind": "confirm", "candidate_version_id": domain.id, "action_id": "fixture-confirm",
                  "actor": "fixture-user", "time": "2026-12-02T00:00:00Z", "reason": "selected fixture room",
                  "expected_candidate_identity": preview["candidates"][0]["identity"],
                  "expected_session_revision": 0, "expected_source_revision": "current-source",
                  "expected_plane_identity": "frame-1", "expected_request_identity": "frame-1"}
        active = domain_handoff(self.scene, session_state=preview["session_state"], action=action,
                                expected_session_revision=0, expected_source_revision="current-source", **arguments)
        self.scope_arguments = dict(domain_session=active, current_session_state=active["session_state"],
                                    current_source_revision="current-source", current_frame_id="frame-1", frame_request=frame)

    def revalidate_current_scope(self):
        """Run the independent synthetic revalidation before preparing any evidence."""
        self.events.append("revalidate")
        try:
            return prepare_confirmed_analysis_scope(self.scene, **self.scope_arguments)
        except ConfirmedScopeError as error:
            self.scope_arguments["current_session_state"] = error.session_state
            raise

    def prepare_local_trend_inputs(self, scope):
        """Prepare real producer envelopes and substrate facts for the fixture domain."""
        self.events.append("prepare")
        query = FieldQuery(frame="fixture", plane=scope.metric_scene.context.analysis_plane, revision="current")
        trends = _build_group_trend_alignment_intrinsic(scope.metric_scene, query=query,
            input_fingerprint="input", source_fingerprint="source", recipe_fingerprint="recipe",
            algorithm_version="fixture/1", schema_version="fixture/1")
        groups = build_group_local_trend_facts(scope, trend_envelopes=trends, trend_query=query,
                                              selected_analysis=self.selections)
        wall = _wall(AnalyticLineCarrier((30., 20.), (90., 20.), "fixture-wall-axis"), identity="north_wall")
        wall = replace(wall, source_refs=("mesh_wall", "fixture-wall-axis"), coverage={**wall.coverage,
            "scope_content_fingerprint": scope.content_fingerprint, "domain_ref": scope.analysis_domain.id})
        return self.adjust(self.api.LocalTrendCurrentInputs(scope=scope, trend_query=query, trend_envelopes=trends,
            groups=groups, walls=() if not groups else (wall,), source_identity={"id": self.scope_arguments["current_source_revision"]},
            selected_analysis=() if not groups else self.selections))


def _run(api, owner, **kwargs):
    """Run one explicitly addressed scene under the synthetic owner."""
    return api.run_group_local_trend_package(scene_id="fixture-scene", current_owner=owner, **kwargs)


def _rows(raw):
    """Index typed outputs by their layer, original address and channel."""
    return {(row.target["kind"], row.target["id"], row.channel): row for row in raw.outputs}


def _forbidden(*args, **kwargs):
    """Fail if a rejected or warm request reaches the guarded function."""
    pytest.fail("Unexpected calculation, source construction or cache operation")


@pytest.fixture(params=("legacy", "compact"))
def local_cache(request, tmp_path):
    """Exercise the same package contract against the two real receipt backends."""
    if request.param == "legacy":
        return {"cache_path": tmp_path / "cache.json"}
    return {"receipt_store": LocalTrendReceiptStore(LocalTrendObjectStore(tmp_path))}


def _processor(calls, *, factor=.5):
    """Scale only actual A readings and preserve each raw address and evidence limit."""
    def scale(raw, parameters):
        """Count each invocation independently of raw calculation and persistence."""
        calls.append(parameters["factor"])
        for row in raw.outputs:
            if row.channel.endswith("_A") and row.scale.value_range:
                reference = EvidencePackageChannelReference(
                    raw.package_id, raw.output_identity, row.target["identity"], row.channel)
                value = None if row.observation is None else row.observation * parameters["factor"]
                yield replace(row, observation=value, channel="scaled_" + row.channel, derived_from=(reference,))

    schema = ParameterSchema(_api().PACKAGE_ID, "fixture/1", (ParameterSpec("factor", float, .5),))
    return EvidenceOutputProcessor("fixture-scale", "1", scale, {"factor": factor}, parameter_schema=schema)


def test_processed_reuse_requires_current_raw_and_exact_recipe(local_cache, tmp_path, monkeypatch):
    """Changing the processor preserves raw and other recipes, even across strict replays."""
    api, calls = _api(), []
    owner = _FixtureOwner(api)
    processor = _processor(calls)
    cold = _run(api, owner, output_processor=processor, **local_cache)
    output = cold["processed_output"]
    assert not cold["cache_hit"] and not cold["processed_cache_hit"] and calls == [.5]
    assert output.error_code is None
    raw_bytes = (tmp_path / "cache.json").read_bytes()
    path = tmp_path / f"processed-{output.processing_identity}.json"
    saved = (local_cache["receipt_store"].store.read_pointer(path) if "receipt_store" in local_cache
             else json.loads(path.read_bytes()))
    assert saved == serialize_evidence_processed_output(output)

    monkeypatch.setattr(api.EvidencePackage, "evaluate", _forbidden)
    other = _run(api, owner, output_processor=_processor(calls, factor=.25), require_raw_cache_hit=True, **local_cache)
    assert other["cache_hit"] and not other["processed_cache_hit"] and calls == [.5, .25]
    assert other["processed_output"].processing_identity != output.processing_identity
    warm = _run(api, owner, output_processor=replace(processor, function=_forbidden),
                require_raw_cache_hit=True, **local_cache)
    assert owner.events == ["revalidate", "prepare"] * 3
    assert warm["cache_hit"] and warm["processed_cache_hit"]
    assert warm["processed_output"] == output and warm["raw_output"] == cold["raw_output"]
    assert warm["cache_status"]["processed_parameter_status"]["reuse"] == "exact"
    assert warm["cache_status"]["processed_reuse_origin"] == {
        "mode": "cache_hit", "origin_processing_identity": output.processing_identity,
        "origin_payload_fingerprint": saved["payload_fingerprint"]}
    assert (tmp_path / "cache.json").read_bytes() == raw_bytes

    owner.scope_arguments["current_source_revision"] = "stale-source"
    with pytest.raises(ConfirmedScopeError):
        _run(api, owner, output_processor=replace(processor, function=_forbidden), **local_cache)


def test_processed_cache_binds_raw_content_and_preserves_partial_status(local_cache):
    """An unchanged raw output identity cannot authorize changed source audit bytes."""
    api, calls = _api(), []
    owner = _FixtureOwner(api, partial=True)
    processor = _processor(calls)
    cold = _run(api, owner, output_processor=processor, **local_cache)
    warm = _run(api, owner, output_processor=replace(processor, function=_forbidden), **local_cache)
    assert warm["processed_cache_hit"] and warm["processed_output"] == cold["processed_output"]
    assert any(row.status is FieldResultStatus.PARTIAL for row in warm["processed_output"].outputs)
    pair = next(row for row in warm["processed_output"].outputs if row.channel == "scaled_pair_A")
    assert pair.observation is None and pair.status is FieldResultStatus.NOT_AVAILABLE

    def change_audit(inputs):
        """Change provenance while preserving the published source identity."""
        first, *others = inputs.trend_envelopes
        return replace(inputs, trend_envelopes=(replace(first, explanation="updated owner audit"), *others))

    owner.adjust = change_audit
    with pytest.raises(ValueError, match="current validated raw cache hit"):
        _run(api, owner, output_processor=replace(processor, function=_forbidden),
             require_raw_cache_hit=True, **local_cache)
    updated = _run(api, owner, output_processor=processor, **local_cache)
    assert not updated["cache_hit"] and not updated["processed_cache_hit"] and calls == [.5, .5]
    assert updated["raw_output"].output_identity == cold["raw_output"].output_identity
    assert updated["processed_output"].processing_identity != cold["processed_output"].processing_identity


def test_damaged_processed_receipt_only_rebuilds_processing(local_cache, tmp_path, monkeypatch):
    """A valid receipt for another recipe or a corrupt file cannot satisfy this lookup."""
    api, calls = _api(), []
    owner = _FixtureOwner(api)
    processor = _processor(calls)
    cold = _run(api, owner, output_processor=processor, **local_cache)
    output = cold["processed_output"]
    path = tmp_path / f"processed-{output.processing_identity}.json"
    raw_bytes = (tmp_path / "cache.json").read_bytes()
    monkeypatch.setattr(api.EvidencePackage, "evaluate", _forbidden)
    other = _run(api, owner, output_processor=replace(processor, version="2"), **local_cache)
    wrong = tmp_path / f"processed-{other['processed_output'].processing_identity}.json"
    assert calls == [.5, .5]
    for damaged in (wrong.read_bytes(), b"corrupt"):
        path.write_bytes(damaged)
        calls.clear()
        rebuilt = _run(api, owner, output_processor=processor, require_raw_cache_hit=True, **local_cache)
        assert rebuilt["cache_hit"] and not rebuilt["processed_cache_hit"] and calls == [.5]
        assert rebuilt["processed_output"] == output and (tmp_path / "cache.json").read_bytes() == raw_bytes
        warm = _run(api, owner, output_processor=replace(processor, function=_forbidden), **local_cache)
        assert warm["processed_cache_hit"] and warm["processed_output"] == output


def test_corrupt_immutable_processed_blob_refuses_replacement(tmp_path, monkeypatch):
    """A damaged physical object never becomes a hit or gets overwritten on retry."""
    api, calls = _api(), []
    owner = _FixtureOwner(api)
    store = LocalTrendReceiptStore(LocalTrendObjectStore(tmp_path))
    processor = _processor(calls)
    cold = _run(api, owner, output_processor=processor, receipt_store=store)
    output = cold["processed_output"]
    pointer = tmp_path / f"processed-{output.processing_identity}.json"
    original_pointer = pointer.read_bytes()
    descriptor = json.loads(original_pointer)["document"]
    blob = tmp_path / "objects" / (descriptor["stored_sha256"] + ".zlib")
    blob.write_bytes(b"corrupt")
    monkeypatch.setattr(api.EvidencePackage, "evaluate", _forbidden)
    with pytest.raises(ValueError, match="local trend storage file type or size differs"):
        _run(api, owner, output_processor=processor, receipt_store=store, require_raw_cache_hit=True)
    assert calls == [.5, .5] and blob.read_bytes() == b"corrupt"
    assert pointer.read_bytes() == original_pointer
    assert _run(api, owner, receipt_store=store, require_raw_cache_hit=True)["raw_output"] == cold["raw_output"]


def test_default_and_failed_processing_leave_only_raw(local_cache, tmp_path, monkeypatch):
    """A closed port does no processing and a failed recipe is retryable on the next run."""
    api, calls = _api(), []
    owner = _FixtureOwner(api)
    with monkeypatch.context() as guard:
        guard.setattr(api.EvidencePackage, "process_output", _forbidden)
        guard.setattr(api, "processed_cache_key", _forbidden)
        cold = _run(api, owner, **local_cache)
    assert cold["processed_output"] is None and not cold["processed_cache_hit"]
    files = set(tmp_path.rglob("*"))
    assert not list(tmp_path.glob("processed-*"))

    def fail(raw, parameters):
        """Fail the first request with this recipe identity."""
        raise ValueError("processor offline")

    processor = _processor(calls)
    failed = _run(api, owner, output_processor=replace(processor, function=fail), **local_cache)
    assert failed["processed_output"].error_code == "OUTPUT_PROCESSING_FAILED"
    assert failed["processed_output"].outputs == () and not failed["processed_cache_hit"]
    assert failed["raw_output"] == cold["raw_output"] and set(tmp_path.rglob("*")) == files
    retry = _run(api, owner, output_processor=processor, **local_cache)
    assert retry["cache_hit"] and not retry["processed_cache_hit"] and calls == [.5]
    assert retry["processed_output"].error_code is None


def test_processing_without_a_processed_store_is_per_request(tmp_path, monkeypatch):
    """Both no-cache calls and legacy raw-only stores keep the original in-memory API."""
    api, calls = _api(), []
    owner = _FixtureOwner(api)
    store = LocalTrendReceiptStore(LocalTrendObjectStore(tmp_path))
    raw_only = SimpleNamespace(load_raw_entry=store.load_raw_entry, save_raw_output=store.save_raw_output)
    monkeypatch.setattr(api, "processed_cache_key", _forbidden)
    for port, hit in ((None, False), (None, False), (raw_only, False), (raw_only, True)):
        result = _run(api, owner, output_processor=_processor(calls), receipt_store=port)
        assert result["cache_hit"] is hit and not result["processed_cache_hit"]
        assert result["processed_output"].error_code is None
    assert calls == [.5] * 4 and not list(tmp_path.glob("processed-*"))


def test_raw_roster_preserves_original_addresses_ab_and_direct_sources():
    """Publish all raw readings with bounded scales and separate source diagnostics."""
    api = _api()
    result = _run(api, _FixtureOwner(api))
    raw = result["raw_output"]
    rows = _rows(raw)
    pair, left, right, scene = '["group_left","group_right"]', "group_left", "group_right", "fixture-scene"
    expected = {("furniture_group_pair", pair, key) for key in ("pair_A", "pair_B", "pair_diagnostics")}
    expected |= {("furniture_group", identity, key) for identity in (left, right) for key in api.NODE_CHANNELS}
    expected |= {("furniture_group", identity, api.group_wall_channel("north_wall", key))
                 for identity in (left, right) for key in ("A", "B", "diagnostics")}
    expected |= {("layout_scene", scene, key) for key in api.SCENE_CHANNELS}
    assert rows.keys() == expected
    pair_a = rows["furniture_group_pair", pair, "pair_A"]
    assert pair_a.observation == 1. and pair_a.scale.value_range == (0., 1.)
    assert len(pair_a.scale.endpoint_meanings) == 2
    assert {ref.channel for ref in pair_a.derived_from} == {"overall_group_axis"}
    assert {ref.target_identity for ref in pair_a.derived_from} == {left, right}
    assert all(isinstance(ref, EvidenceChannelReference) for row in rows.values() for ref in row.derived_from)
    assert raw.dependencies == ()
    audit = rows["layout_scene", scene, "scope_diagnostics"].observation
    assert tuple(audit["dimensions"]["expected"]) == ("form", "style", "trend")
    assert tuple(audit["dimensions"]["actual"]) == ("trend",)
    assert rows["furniture_group_pair", pair, "pair_diagnostics"].observation["distance"]["units"] == "m"
    assert result["processed_output"] is None
    assert api.build_group_local_trend_evidence_package().process_output(raw).error_code == "OUTPUT_FUNCTION_NOT_CONFIGURED"
    assert {entry["name"] for entry in result["contract"]["dependencies"]} == {
        "scene", "model", "source", "plane", "query", "recipe", "channels"}


def test_warm_still_revalidates_and_skips_evaluate_kernel_and_store(monkeypatch, tmp_path):
    """A warm hit retains the exact receipt and avoids every numerical write path."""
    api = _api()
    owner = _FixtureOwner(api)
    path = tmp_path / "local.json"
    checked = []
    original_validate = api.validate_local_trend_publication

    def track_validation(raw, **options):
        """Track the exact checked objects to verify reuse of the authenticated receipt."""
        original_validate(raw, **options)
        checked.append(raw)

    monkeypatch.setattr(api, "validate_local_trend_publication", track_validation)
    cold = _run(api, owner, cache_path=path)
    saved = path.read_bytes()
    assert not cold["cache_hit"]
    assert saved == serialize_raw_output_bytes(cache_key=cold["cache_key"], contract=cold["contract"], raw_output=cold["raw_output"])
    roundtrip = load_raw_bytes(saved, cache_key=cold["cache_key"], contract=cold["contract"],
                               package=api.build_group_local_trend_evidence_package())
    assert roundtrip.raw_output == cold["raw_output"]
    monkeypatch.setattr(api, "calculate_local_trend_adaptation", _forbidden)
    monkeypatch.setattr(api.EvidencePackage, "evaluate", _forbidden)
    monkeypatch.setattr(api, "save_raw_output", _forbidden)
    warm = _run(api, owner, cache_path=path)
    assert len(checked) == 2
    assert checked[0] is cold["raw_output"] and checked[1] is warm["raw_output"]
    assert owner.events == ["revalidate", "prepare", "revalidate", "prepare"]
    assert warm["cache_hit"] and path.read_bytes() == saved
    assert serialize_evidence_package_output(warm["raw_output"]) == serialize_evidence_package_output(cold["raw_output"])


def test_owner_rejection_precedes_sources_cache_and_kernel(monkeypatch, tmp_path):
    """Current domain refusal preserves owner reducer state even with a previous cache."""
    api = _api()
    owner = _FixtureOwner(api)
    path = tmp_path / "local.json"
    _run(api, owner, cache_path=path)
    owner.scope_arguments["current_source_revision"] = "different-current-source"
    monkeypatch.setattr(owner, "prepare_local_trend_inputs", _forbidden)
    monkeypatch.setattr(api, "load_raw_entry", _forbidden)
    monkeypatch.setattr(api, "calculate_local_trend_adaptation", _forbidden)
    with pytest.raises(ConfirmedScopeError) as rejected:
        _run(api, owner, cache_path=path)
    assert rejected.value.session_state is owner.scope_arguments["current_session_state"]
    assert rejected.value.session_state["invalidated"]


def test_empty_audit_and_fresh_partial_have_independent_meanings():
    """An empty domain publishes no fake groups and missing direction stays absent."""
    api = _api()
    partial = _run(api, _FixtureOwner(api, partial=True))
    assert partial["package_freshness"] == "fresh"
    pair = next(row for row in partial["raw_output"].outputs if row.channel == "pair_A")
    assert pair.observation is None
    assert pair.status is FieldResultStatus.NOT_AVAILABLE
    empty = _run(api, _FixtureOwner(api, empty=True))
    raw = empty["raw_output"]
    assert len(raw.source_envelopes) == 1
    assert {row.target["kind"] for row in raw.outputs} == {"layout_scene"}
    assert all(row.observation is None and row.status is FieldResultStatus.NOT_AVAILABLE
               for row in raw.outputs if row.scale.value_range == (0., 1.))
    assert raw.source_envelopes[0].source_ids == ("mesh_slab", "source-floor-slab")


def test_unhashed_cache_tampering_is_a_miss(monkeypatch, tmp_path):
    """A changed saved score cannot pass ordinary receipt or payload integrity."""
    api = _api()
    owner = _FixtureOwner(api)
    path = tmp_path / "local.json"
    cold = _run(api, owner, cache_path=path)
    saved = json.loads(path.read_text(encoding="utf-8"))
    payload = saved["raw_output"]
    next(row for row in payload["outputs"] if row["channel"] == "pair_A")["observation"] = .75
    path.write_text(json.dumps(saved), encoding="utf-8")
    result = _run(api, owner, cache_path=path)
    assert not result["cache_hit"]
    assert result["raw_output"] == cold["raw_output"]


@pytest.mark.parametrize("change", ["source", "proof", "support", "failure", "coverage", "trend_audit", "trend_status"])
def test_complete_current_payload_changes_invalidate_opaque_same_identities(change, tmp_path):
    """Every consumed source payload participates even when its old identity survives."""
    api = _api()
    owner = _FixtureOwner(api)
    path = tmp_path / "local.json"
    old = _run(api, owner, cache_path=path)
    seen = []

    def adjust(inputs):
        """Change actual owner-prepared current content under stable source addresses."""
        if change == "source":
            return replace(inputs, source_identity={**inputs.source_identity, "loaded_bytes": "new-current-hash"})
        if change.startswith("trend"):
            source = inputs.trend_envelopes[0]
            channels = tuple(replace(row, observation={**row.observation, "additional_current_audit": 2})
                             if row.channel == "layout_axis" else row for row in source.value["channels"])
            if change == "trend_status":
                channels = tuple(replace(row, status=FieldResultStatus.PARTIAL, explanation="current layout incomplete")
                                 if row.channel == "layout_axis" else row for row in channels)
            changed = replace(source, value={"channels": channels})
            assert changed.cache_identity == source.cache_identity
            seen.append((source, changed))
            return replace(inputs, trend_envelopes=(changed, *inputs.trend_envelopes[1:]))
        wall = inputs.walls[0]
        if change == "proof":
            wall = replace(wall, proof_identities=(*wall.proof_identities, "new-current-proof"))
        elif change == "support":
            wall = replace(wall, support_intervals=(replace(wall.support_intervals[0], end=30.),),
                           coverage={**wall.coverage, "total_supported_length_m": 30.})
        elif change == "failure":
            wall = replace(wall, failures=({"reason": "new-current-unresolved-mapping"},))
        else:
            wall = replace(wall, coverage={**wall.coverage, "new_current_coverage_evidence": 3})
        return replace(inputs, walls=(wall,))

    owner.adjust = adjust
    current = _run(api, owner, cache_path=path)
    assert not current["cache_hit"]
    assert old["contract"]["package_identity"] != current["contract"]["package_identity"]
    if seen:
        assert seen[0][0].target == seen[0][1].target
    assert current["status"]["freshness"] == "fresh"


@pytest.mark.parametrize("change", ["domain", "axis", "members", "wall_domain", "plane", "stale_axis"])
def test_mismatched_prepared_contents_refuse_before_source_builder_and_cache(change, monkeypatch):
    """Bad current input handoff cannot reach sources, storage or numerical work."""
    api = _api()
    owner = _FixtureOwner(api)

    def adjust(inputs):
        """Inject one detached scope or fact binding without updating its authority."""
        if change == "domain":
            return replace(inputs, scope=replace(inputs.scope, scope_polygon={"type": "Polygon", "coordinates": ()}))
        if change == "plane":
            return replace(inputs, trend_query=replace(inputs.trend_query, frame="different-current-query"))
        if change == "wall_domain":
            wall = inputs.walls[0]
            return replace(inputs, walls=(replace(wall, coverage={**wall.coverage, "domain_ref": "other-domain"}),))
        if change == "stale_axis":
            source = inputs.trend_envelopes[0]
            return replace(inputs, trend_envelopes=(replace(source, raw_status=FieldResultStatus.NOT_AVAILABLE,
                explanation="stale upstream axis must not contribute"), *inputs.trend_envelopes[1:]))
        fact = inputs.groups[0]
        changed = replace(fact, overall_group_axis={**fact.overall_group_axis, "angle": 73.}) if change == "axis" else replace(fact, member_ids=("foreign",))
        return replace(inputs, groups=(changed, *inputs.groups[1:]))

    owner.adjust = adjust
    monkeypatch.setattr(api, "_source_envelopes", _forbidden)
    monkeypatch.setattr(api, "load_raw_entry", _forbidden)
    monkeypatch.setattr(api, "calculate_local_trend_adaptation", _forbidden)
    with pytest.raises(ValueError):
        _run(api, owner, cache_path="must-not-be-opened.json")


def test_old_prepared_snapshot_is_compared_to_independent_current_payload(monkeypatch):
    """A saved valid snapshot cannot make changed current facts fresh."""
    api = _api()
    owner = _FixtureOwner(api)
    saved = owner.prepare_local_trend_inputs(owner.revalidate_current_scope())
    owner.adjust = lambda inputs: replace(inputs, source_identity={"id": "changed-loaded-source"})
    monkeypatch.setattr(api, "_source_envelopes", _forbidden)
    monkeypatch.setattr(api, "load_raw_entry", _forbidden)
    with pytest.raises(ValueError, match="independently current input"):
        _run(api, owner, prepared_inputs=saved)


def test_recipe_and_backend_policy_changes_invalidate_before_reuse(monkeypatch, tmp_path):
    """A changed numerical policy cannot retain an older raw cache identity."""
    api = _api()
    owner = _FixtureOwner(api)
    path = tmp_path / "local.json"
    before = _run(api, owner, cache_path=path)
    recipe = api.local_trend_adaptation_recipe
    monkeypatch.setattr(api, "local_trend_adaptation_recipe", lambda: {
        **recipe(), "backend_audit": "different-versioned-numerical-backend"})
    after = _run(api, owner, cache_path=path)
    assert not after["cache_hit"] and before["cache_key"] != after["cache_key"]


@pytest.mark.parametrize("change", ["missing_row", "scalar_receipt", "pair_lineage", "diagnostic_drift", "source_payload"])
def test_same_lightweight_validator_rejects_semantic_cache_damage(change, monkeypatch):
    """A typed cache object still needs the package-owned publication invariants."""
    api = _api()
    owner = _FixtureOwner(api)
    result = _run(api, owner)
    raw = result["raw_output"]
    pair = next(row for row in raw.outputs if row.channel == "pair_A")
    rows = list(raw.outputs)
    if change == "missing_row":
        rows.remove(pair)
    elif change == "scalar_receipt":
        rows[rows.index(pair)] = replace(pair, observation=.123)
    elif change == "pair_lineage":
        rows[rows.index(pair)] = replace(pair, derived_from=pair.derived_from[:1])
    elif change == "diagnostic_drift":
        node = next(row for row in rows if row.channel == "node_diagnostics")
        rows[rows.index(node)] = replace(node, observation={**node.observation, "extra_fake_coverage": 3})
    sources = raw.source_envelopes
    if change == "source_payload":
        source = sources[0]
        sources = (replace(source, explanation="changed same-identity source bytes"), *sources[1:])
    damaged = replace(raw, outputs=tuple(rows), source_envelopes=sources)
    monkeypatch.setattr(api, "calculate_local_trend_adaptation", _forbidden)
    with pytest.raises(ValueError):
        api.validate_local_trend_publication(damaged, scene_id="fixture-scene",
            inputs=result["current_inputs"], sources=raw.source_envelopes)


def test_complete_saved_rows_support_long_table_readback_without_calculation(monkeypatch):
    """A renderer/exporter can locate both modes and every source from saved raw."""
    api = _api()
    result = _run(api, _FixtureOwner(api))
    raw = result["raw_output"]
    monkeypatch.setattr(api, "calculate_local_trend_adaptation", _forbidden)
    table = [(row.target["kind"], row.target["id"], row.channel, row.status.value,
              row.observation, row.provenance.get("numerical_receipt")) for row in raw.outputs]
    assert len(table) == len(raw.outputs) == 38
    diagnostics = [row for row in raw.outputs if row.channel.endswith("diagnostics")]
    assert all(row.observation is not None for row in diagnostics)
    node = next(row for row in raw.outputs if row.channel == "node_diagnostics").observation
    assert all(name in node for name in ("group", "wall", "combined", "core"))
    assert all("coverage" in node[name] and "denominator" in node[name] and "numerators" in node[name]
               for name in ("group", "wall", "combined", "core"))


def test_permuted_rosters_have_identical_current_contract_and_output():
    """Input ordering alone is not an analysis change."""
    api = _api()
    owner = _FixtureOwner(api)
    before = _run(api, owner)
    owner.adjust = lambda item: replace(item, groups=tuple(reversed(item.groups)),
        trend_envelopes=tuple(reversed(item.trend_envelopes)), selected_analysis=tuple(reversed(item.selected_analysis)))
    after = _run(api, owner)
    assert before["contract"] == after["contract"]
    assert before["raw_output"] == after["raw_output"]
    compared = _run(api, owner, prepared_inputs=before["current_inputs"])
    assert compared["contract"] == before["contract"]


def test_no_real_domain_audit_returns_unavailable_without_a_fake_source(monkeypatch):
    """The absent-source boundary never asks core to publish an invented success."""
    api = _api()
    owner = _FixtureOwner(api, empty=True)
    scope = owner.revalidate_current_scope()
    scope = replace(scope, analysis_domain=replace(scope.analysis_domain, source_id=None, geometry_refs=()),
                    domain_geometries=())
    monkeypatch.setattr(owner, "revalidate_current_scope", lambda: scope)
    monkeypatch.setattr(api, "_source_envelopes", _forbidden)
    monkeypatch.setattr(api, "load_raw_entry", _forbidden)
    result = _run(api, owner, cache_path="must-not-be-opened.json")
    assert result["raw_output"] is None
    assert result["package_freshness"] == "unavailable"
    assert result["status"]["reasons"][0]["reason"] == "no_real_current_domain_audit_source"


def test_excluded_and_unresolved_walls_remain_complete_audit_rows():
    """The original wall roster survives exclusion and an unresolved proof."""
    api = _api()
    owner = _FixtureOwner(api)

    def adjust(inputs):
        """Retain an excluded original and one independently unresolved wall entry."""
        wall = inputs.walls[0]
        excluded = replace(wall, coverage={**wall.coverage, "scope_status": "excluded"})
        unresolved = replace(wall, wall_id="unresolved-wall", status="not_available", carriers=(), support_intervals=(),
            coverage={**wall.coverage, "scope_status": "unresolved", "support_status": "not_available",
                      "total_supported_length_m": None}, failures=({"reason": "missing-original-support-proof"},))
        return replace(inputs, walls=(excluded, unresolved))

    owner.adjust = adjust
    result = _run(api, owner)
    rows = _rows(result["raw_output"])
    for group in ("group_left", "group_right"):
        for wall in ("north_wall", "unresolved-wall"):
            for key in ("A", "B", "diagnostics"):
                assert ("furniture_group", group, api.group_wall_channel(wall, key)) in rows
    audit = rows["layout_scene", "fixture-scene", "scope_diagnostics"].observation
    assert len(audit["original_wall_roster"]) == 2
    excluded_a = rows["furniture_group", "group_left", api.group_wall_channel("north_wall", "A")]
    assert excluded_a.status is FieldResultStatus.NOT_AVAILABLE
    assert result["package_freshness"] == "fresh"


def test_changed_axis_under_same_envelope_identity_rebuilds_scores_and_receipt(tmp_path):
    """A legitimate owner-produced axis edit cannot reuse old pair or node values."""
    api = _api()
    owner = _FixtureOwner(api)
    path = tmp_path / "axis.json"
    old = _run(api, owner, cache_path=path)

    def adjust(inputs):
        """Publish a changed current source channel and rebuild its dependent facts."""
        source = inputs.trend_envelopes[0]
        channels = tuple(replace(row, observation={**row.observation,
            "descriptor": {**row.observation["descriptor"], "angle": 45.}})
            if row.channel == "overall_group_axis" else row for row in source.value["channels"])
        changed = replace(source, value={"channels": channels})
        assert changed.cache_identity == source.cache_identity
        sources = (changed, *inputs.trend_envelopes[1:])
        facts = build_group_local_trend_facts(inputs.scope, trend_envelopes=sources,
            trend_query=inputs.trend_query, selected_analysis=inputs.selected_analysis)
        return replace(inputs, trend_envelopes=sources, groups=facts)

    owner.adjust = adjust
    current = _run(api, owner, cache_path=path)
    assert current["cache_key"] != old["cache_key"] and not current["cache_hit"]
    rows = _rows(current["raw_output"])
    pair_id = '["group_left","group_right"]'
    assert rows["furniture_group_pair", pair_id, "pair_A"].observation == pytest.approx(.5)
    assert rows["furniture_group_pair", pair_id, "pair_B"].observation == pytest.approx(0.)


def test_partial_current_input_roundtrips_and_warm_does_not_relabel_missing_axis(monkeypatch, tmp_path):
    """Freshness is reusable current evidence even when a scalar remains absent."""
    api = _api()
    owner = _FixtureOwner(api, partial=True)
    path = tmp_path / "partial.json"
    cold = _run(api, owner, cache_path=path)
    monkeypatch.setattr(api, "calculate_local_trend_adaptation", _forbidden)
    monkeypatch.setattr(api, "save_raw_output", _forbidden)
    warm = _run(api, owner, cache_path=path)
    assert warm["cache_hit"] and warm["raw_output"] == cold["raw_output"]
    assert any(row.status is FieldResultStatus.PARTIAL for row in warm["raw_output"].outputs)
    pair = next(row for row in warm["raw_output"].outputs if row.channel == "pair_A")
    assert pair.observation is None and pair.status is FieldResultStatus.NOT_AVAILABLE


def test_current_square_frame_preserves_geometry_without_inventing_a_local_axis(tmp_path):
    """An oriented square has no single direction for the shared R55 A/B inputs."""
    api = _api()
    owner = _FixtureOwner(api)
    path = tmp_path / "square.json"
    baseline = _run(api, owner, cache_path=path)
    # Match both the scene and the owner's exact Analysis selection, preserving heights.
    mesh, = owner.selections[0].meshes
    mesh = replace(mesh, vertices=((20., 40., 0.), (40., 40., 0.), (40., 60., 2.), (20., 60., 2.)))
    owner.scene = replace(owner.scene, geometries=tuple(mesh if item.id == mesh.id else item
                                                        for item in owner.scene.geometries))
    owner.selections = (replace(owner.selections[0], meshes=(mesh,)), *owner.selections[1:])
    cold = _run(api, owner, cache_path=path)
    assert cold["cache_key"] != baseline["cache_key"] and not cold["cache_hit"]
    rows = _rows(cold["raw_output"])
    pair = '["group_left","group_right"]'
    for mode in ("A", "B"):
        record = rows["furniture_group_pair", pair, "pair_" + mode]
        assert record.status is FieldResultStatus.NOT_AVAILABLE and record.observation is None
        assert rows["furniture_group", "group_left", "wall_" + mode].observation is None
    assert rows["furniture_group_pair", pair, "pair_diagnostics"].observation["distance"]["value"] == 60.
    audit = rows["layout_scene", "fixture-scene", "scope_diagnostics"].observation["group_facts"][0]
    assert audit["geometry_complete"] and audit["mean_height_complete"] and not audit["direction_available"]
    exclusion = next(item for item in audit["failures"] if item["reason"] == "single_group_axis_required")
    assert exclusion["descriptor"]["period_degrees"] == 90
    warm = _run(api, owner, cache_path=path)
    assert warm["cache_hit"] and warm["raw_output"] == cold["raw_output"]


def test_body_estimate_method_and_diagnostics_invalidate_old_wall_cache(tmp_path):
    """Even equal line endpoints cannot reuse a cache with different direction evidence."""
    api = _api()
    owner = _FixtureOwner(api)
    path = tmp_path / "direction-method.json"
    before = _run(api, owner, cache_path=path)

    def estimated(inputs):
        """Bind the fallback's method and source diagnostics to the existing wall."""
        wall, = inputs.walls
        kind = "estimated_surface_pca_wall_longitudinal_axis"
        carrier = replace(wall.carriers[0], kind=kind)
        changed = replace(wall, carriers=(carrier,), proof_identities=(kind,),
            coverage={**wall.coverage, "direction_estimation": {
                "method": "triangle_surface_area_weighted_3d_pca/1", "status": "estimated",
                "source_ref": carrier.source_ref, "eigenvalues_m2": (.001, 1., 2.)}})
        return replace(inputs, walls=(changed,))

    owner.adjust = estimated
    after = _run(api, owner, cache_path=path)
    assert not after["cache_hit"]
    assert after["cache_key"] != before["cache_key"]
    assert after["contract"]["package_identity"] != before["contract"]["package_identity"]


@pytest.mark.parametrize("change", ["foreign_scope", "complete", "status", "admitted", "admission",
    "group_fact", "wall_fact", "missing", "extra", "dimensions", "wall_roster"])
def test_scope_audit_must_match_independent_current_scope_facts(change):
    """Foreign identities or altered scope/fact audit cannot attest current inputs."""
    api = _api()
    owner = _FixtureOwner(api)
    result = _run(api, owner)
    raw = result["raw_output"]
    rows = list(raw.outputs)
    scope_row = next(row for row in rows if row.channel == "scope_diagnostics")
    # Change only the published audit, keeping current scope, sources and scores intact.
    observation = next(row["observation"] for row in serialize_evidence_package_output(raw)["outputs"]
                       if row["channel"] == "scope_diagnostics")
    if change == "foreign_scope":
        observation.update(domain_id="foreign-domain", content_fingerprint="foreign-scope")
    elif change == "complete":
        observation["complete"] = not observation["complete"]
    elif change == "status":
        observation["status"] = "foreign-status"
    elif change == "admitted":
        observation["admitted_group_ids"] = ["foreign-group"]
    elif change == "admission":
        observation["group_admissions"][0]["member_ids"] = ["foreign-member"]
    elif change == "group_fact":
        observation["group_facts"][0]["direction_available"] = False
    elif change == "wall_fact":
        observation["walls"][0]["failures"] = [{"reason": "foreign-wall-failure"}]
    elif change == "missing":
        del observation["group_admissions"]
    elif change == "extra":
        observation["foreign_audit"] = True
    elif change == "dimensions":
        observation["dimensions"]["actual"] = ["form"]
    else:
        observation["original_wall_roster"][0]["wall_id"] = "foreign-wall"
    rows[rows.index(scope_row)] = replace(scope_row, observation=observation)
    damaged = replace(raw, outputs=tuple(rows))
    with pytest.raises(ValueError, match="scope audit"):
        api.validate_local_trend_publication(damaged, scene_id="fixture-scene",
            inputs=result["current_inputs"], sources=raw.source_envelopes)


def test_foreign_scope_cache_is_rejected_and_rebuilt(monkeypatch, tmp_path):
    """A saved foreign scope audit is a miss and cold rebuild restores current facts."""
    api = _api()
    owner = _FixtureOwner(api)
    path = tmp_path / "foreign-scope.json"
    cold = _run(api, owner, cache_path=path)
    rows = list(cold["raw_output"].outputs)
    scope_row = next(row for row in rows if row.channel == "scope_diagnostics")
    rows[rows.index(scope_row)] = replace(scope_row, observation={
        **scope_row.observation, "domain_id": "foreign-domain", "content_fingerprint": "foreign-scope"})
    damaged = replace(cold["raw_output"], outputs=tuple(rows))
    save_raw_output(path, cache_key=cold["cache_key"], contract=cold["contract"], raw_output=damaged)
    saved = path.read_bytes()
    with monkeypatch.context() as guarded:
        guarded.setattr(api, "calculate_local_trend_adaptation", _forbidden)
        guarded.setattr(api.EvidencePackage, "evaluate", _forbidden)
        guarded.setattr(api, "save_raw_output", _forbidden)
        with pytest.raises(ValueError, match="current validated raw cache hit"):
            _run(api, owner, cache_path=path, require_raw_cache_hit=True)
    assert path.read_bytes() == saved
    calls = []
    original = api.calculate_local_trend_adaptation

    def counted(*args, **kwargs):
        """Count a cold rebuild while retaining the real numerical implementation."""
        calls.append(True)
        return original(*args, **kwargs)

    monkeypatch.setattr(api, "calculate_local_trend_adaptation", counted)
    rebuilt = _run(api, owner, cache_path=path)
    assert rebuilt["cache_hit"] is False
    assert calls == [True]
    audit = next(row for row in rebuilt["raw_output"].outputs if row.channel == "scope_diagnostics")
    assert audit.observation["domain_id"] == cold["current_inputs"].scope.analysis_domain.id
    assert audit.observation["content_fingerprint"] == cold["current_inputs"].scope.content_fingerprint
    assert rebuilt["raw_output"] == cold["raw_output"]
    monkeypatch.setattr(api, "calculate_local_trend_adaptation", _forbidden)
    monkeypatch.setattr(api.EvidencePackage, "evaluate", _forbidden)
    monkeypatch.setattr(api, "save_raw_output", _forbidden)
    warm = _run(api, owner, cache_path=path, require_raw_cache_hit=True)
    assert warm["cache_hit"] and warm["raw_output"] == cold["raw_output"]
