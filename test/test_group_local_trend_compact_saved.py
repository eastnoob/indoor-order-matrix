"""Verify compact provenance against complete saved scope and worker lifetimes."""

from copy import deepcopy
from contextlib import contextmanager
from dataclasses import replace
import json
from types import SimpleNamespace
import weakref

import pytest

from ..features import current_scope_entry as entry
from ..features import field_core as core
from ..features import geometry_views
from ..features import group_local_trend_evidence_package as package
from ..features.group_local_trend_inputs import build_group_local_trend_facts
from ..scripts.design.group_level import group_local_trend_real_worker as worker
from ..scripts.design.group_level import group_local_trend_saved as saved
from .test_analysis_requests import _plane
from .test_group_local_trend_ifc_delivery import _control_owner, _save_control


def _compact_owner(*, compact_scope=True):
    """Exercise the existing bounded owner with either marked scope protocol."""
    owner = _control_owner()
    adjust = owner.adjust

    def compact(inputs):
        """Rebind axis lineage to compact envelopes without changing observations."""
        trends = entry.mark_envelopes(inputs.trend_envelopes, "current", inputs.scope, compact_scope=compact_scope)
        groups = build_group_local_trend_facts(inputs.scope, trend_envelopes=trends,
            trend_query=inputs.trend_query, selected_analysis=inputs.selected_analysis)
        return adjust(replace(inputs, trend_envelopes=trends, groups=groups,
            source_identity={"id": "bounded-current", "current_scope": entry.scope_binding(inputs.scope, compact=compact_scope)}))

    owner.adjust = compact
    return owner


def _saved_parts(opened):
    """Detach decoded complete scope and compact declarations for inner-join probes."""
    raw = core.serialize_evidence_package_output(opened.raw)
    _, _, _, scope, _, _, trends = saved._source_facts(raw)
    inputs = saved.strict_json((opened.directory / "input_receipt.json").read_bytes())
    return deepcopy(scope), deepcopy(trends), deepcopy(inputs["source_context"])


def test_compact_saved_cold_warm_and_legacy_roundtrip(tmp_path):
    """Preserve the old reader while joining compact sources to full saved geometry."""
    cache = tmp_path / "cache.json"
    cold, cold_pin = _save_control(tmp_path / "cold", owner=_compact_owner(), cache_path=cache)
    warm, warm_pin = _save_control(tmp_path / "warm", owner=_compact_owner(), cache_path=cache,
                                   require_raw_cache_hit=True)
    opened = saved.load_saved_local_trend(tmp_path / "cold", manifest_sha256=cold_pin)
    replay = saved.load_saved_local_trend(tmp_path / "warm", manifest_sha256=warm_pin)
    assert cold["cache_hit"] is False and warm["cache_hit"] is True
    assert core.serialize_evidence_package_output(opened.raw) == core.serialize_evidence_package_output(replay.raw)
    scope, trends, source = _saved_parts(opened)
    saved._validate_compact_scope_bindings(scope, trends, source)
    assert source["current_scope"]["metric_scene_fingerprint"] == core.fingerprint_evidence_dependency(scope["metric_scene"])
    assert scope["metric_scene"]["geometries"] and scope["original_scene"]["geometries"]
    assert all("metric_scene" not in row["value"]["provenance"]["confirmed_scope"] for row in trends.values())
    _, old_pin = _save_control(tmp_path / "legacy")
    old = saved.load_saved_local_trend(tmp_path / "legacy", manifest_sha256=old_pin)
    assert old.manifest["origin"] == saved.CONTROL
    _, marked_pin = _save_control(tmp_path / "legacy-marked", owner=_compact_owner(compact_scope=False))
    marked = saved.load_saved_local_trend(tmp_path / "legacy-marked", manifest_sha256=marked_pin)
    _, legacy_trends, legacy_source = _saved_parts(marked)
    assert legacy_source["current_scope"]["schema"] == "current-complete-original-scope/1"
    assert all(row["value"]["provenance"]["confirmed_scope"]["metric_scene"]
               for row in legacy_trends.values())


@pytest.mark.parametrize("change", ("scene_vertex", "plane", "digest", "binding", "admission", "extra", "missing", "mixed", "unknown"))
def test_compact_saved_join_refuses_modified_scope_or_declarations(tmp_path, change):
    """Reject rehashed or incomplete compact claims against retained full facts."""
    _, pin = _save_control(tmp_path / "compact", owner=_compact_owner())
    opened = saved.load_saved_local_trend(tmp_path / "compact", manifest_sha256=pin)
    scope, trends, source = _saved_parts(opened)
    declaration = next(iter(trends.values()))["value"]["provenance"]["confirmed_scope"]
    if change == "scene_vertex":
        scope["metric_scene"]["geometries"][0]["vertices"][0][0] += .25
    elif change == "plane":
        scope["metric_scene"]["context"]["analysis_plane"]["origin"][0] += 1
    elif change == "digest":
        declaration["metric_scene_fingerprint"] = "f" * 64
    elif change == "binding":
        declaration["binding"]["session_revision"] += 1
    elif change == "admission":
        declaration["admissions"][0]["member_ids"].append("foreign-original")
    elif change == "extra":
        declaration["unregistered"] = True
    elif change == "missing":
        source.pop("current_scope")
    elif change == "mixed":
        declaration["schema"] = "current-complete-original-scope/1"
    else:
        declaration["schema"] = "current-complete-original-scope/unknown"
    with pytest.raises(ValueError, match="saved .*scope"):
        saved._validate_compact_scope_bindings(scope, trends, source)


@pytest.mark.parametrize("change", ("digest", "full_mesh"))
def test_repinned_compact_bundle_cannot_replace_the_complete_scope_join(tmp_path, change):
    """Reach the inner loader check even after all outer content hashes are replaced."""
    directory = tmp_path / "compact"
    _, pin = _save_control(directory, owner=_compact_owner())
    receipt = saved.strict_json((directory / "raw_receipt.json").read_bytes())
    raw = receipt["raw_output"]
    if change == "digest":
        trend = next(item for item in raw["source_envelopes"] if "confirmed_scope" in item["provenance"])
        trend["provenance"]["confirmed_scope"]["metric_scene_fingerprint"] = "e" * 64
    else:
        scope_source = next(item for item in raw["source_envelopes"] if package.SCOPE_CHANNEL in item["channel_set"])
        scope = next(item["observation"] for item in scope_source["value"]["channels"] if item["channel"] == package.SCOPE_CHANNEL)
        scope["metric_scene"]["geometries"][0]["vertices"][0][0] += .25
    raw["payload_fingerprint"] = core.fingerprint_evidence_dependency(
        {key: value for key, value in raw.items() if key != "payload_fingerprint"})
    receipt["receipt_fingerprint"] = core.fingerprint_evidence_dependency(
        {key: value for key, value in receipt.items() if key != "receipt_fingerprint"})
    artifact = saved.json_bytes(receipt)
    (directory / "raw_receipt.json").write_bytes(artifact)
    manifest = saved.strict_json((directory / "manifest.json").read_bytes())
    manifest["payload_fingerprint"] = raw["payload_fingerprint"]
    manifest["receipt_fingerprint"] = receipt["receipt_fingerprint"]
    manifest["artifacts"]["raw_receipt.json"] = saved.artifact_identity(artifact)
    encoded = saved.json_bytes(manifest)
    (directory / "manifest.json").write_bytes(encoded)
    assert saved.artifact_identity(encoded)["sha256"] != pin
    with pytest.raises(ValueError, match="saved compact scope binding differs"):
        saved.load_saved_local_trend(directory, manifest_sha256=saved.artifact_identity(encoded)["sha256"])


def test_worker_releases_previous_publication_before_next_run(tmp_path, monkeypatch):
    """Keep only scalar parity receipts between the three guarded invocations."""
    source = {"path": "bounded.ifc", "sha256": "a" * 64, "bytes": 1}
    plane = _plane()
    outline = {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]}
    payload = {"source": source, "capture": {}, "analysis_plane": plane.to_dict(),
               "selected_body": {}, "body_policy": "bounded", "transaction_id": "bounded"}
    (tmp_path / "live_capture.json").write_text(json.dumps(payload))
    intended = tmp_path / "intended.json"
    intended.write_text("{}")
    candidate = {"version_id": "current", "outline": outline}
    prepared = {"candidates": [candidate]}
    confirmed = {"current": {"status": "active"}, "attempt": {"status": "accepted"}}
    evaluations = iter((prepared, confirmed))
    monkeypatch.setattr(worker, "host_guard", lambda *args: None)
    monkeypatch.setattr(worker, "CanonicalCaptureInput", lambda **kwargs: SimpleNamespace(records=()))
    monkeypatch.setattr(worker, "load_bonsai_capture", lambda *args, **kwargs: SimpleNamespace(scene="bounded"))
    monkeypatch.setattr(worker, "evaluate_domain_request", lambda *args, **kwargs: SimpleNamespace(to_dict=lambda: next(evaluations)))
    monkeypatch.setattr(worker, "BonsaiScopeSession", lambda state: SimpleNamespace(state=state))
    monkeypatch.setattr(worker, "BonsaiScopeObservation", lambda *args: "observation")
    monkeypatch.setattr(worker, "CurrentBonsaiIfcProvider", lambda *args: "guarded-provider")
    monkeypatch.setattr(worker, "read_intended", lambda path: ({"source": source}, outline, None))
    monkeypatch.setattr(worker, "validate_intended_plane", lambda *args: {"origin_and_basis_equal": True})
    monkeypatch.setattr(worker, "fresh_confirmation", lambda *args: {"kind": "confirm"})
    traces = []
    monkeypatch.setattr(worker.faulthandler, "dump_traceback_later", lambda *args, **kwargs: traces.append("start"))
    monkeypatch.setattr(worker.faulthandler, "cancel_dump_traceback_later", lambda: traces.append("stop"))
    previous = []
    contexts, context_events, active = [], [], []

    @contextmanager
    def projection_context():
        """Require each complete invocation to own a fresh bounded reuse context."""
        assert not active
        current = SimpleNamespace(stats=lambda: {"hits": 2, "misses": 1})
        contexts.append(current)
        active.append(current)
        context_events.append("enter")
        try:
            yield current
        finally:
            active.clear()
            context_events.append("exit")

    monkeypatch.setattr(worker, "_projection_reuse_context", projection_context, raising=False)

    class Publication(dict):
        """Allow weak references to detect full-result retention across runs."""

    def run_current(**kwargs):
        """Require the prior publication graph to be gone before the next run."""
        assert not previous or previous[-1]() is None
        assert len(active) == 1 and active[0] is contexts[-1]
        directory = kwargs["output"]
        assert kwargs["compact_storage_root"] == tmp_path
        assert kwargs["use_raw_cache"] is (directory.name != "independent_no_cache")
        directory.mkdir()
        (directory / "manifest.json").write_text(json.dumps({"payload_fingerprint": "payload"}))
        result = Publication(raw_output=SimpleNamespace(output_identity="output"), manifest_sha256="manifest",
            cache_hit=kwargs["require_raw_cache_hit"], scope=SimpleNamespace(content_fingerprint="scope", admitted_group_ids=("group",)))
        previous.append(weakref.ref(result))
        return result

    monkeypatch.setattr(worker, "run_current_ifc", run_current)
    worker.run(SimpleNamespace(output=tmp_path, intended_domain=intended, authority="bounded"), secret="secret")
    receipt = json.loads((tmp_path / "run_receipt.json").read_text())
    assert [row["cache_hit"] for row in receipt["runs"]] == [False, True, False]
    assert all(reference() is None for reference in previous)
    assert traces == ["start", "stop"] * 3
    assert context_events == ["enter", "exit"] * 3
    assert len({id(context) for context in contexts}) == 3


def test_projection_reuse_preserves_current_and_exact_analysis_checks(tmp_path, monkeypatch):
    """Reduce pure geometry work while every invocation repeats current checks."""
    owner = _compact_owner()
    calls, authentications, exact_checks = [], [], []
    original_projection = geometry_views._plan_projection_uncached
    original_authenticate = package._authenticate
    original_facts = package.build_group_local_trend_facts

    def project(*args, **kwargs):
        """Observe actual uncached geometry work without replacing the algorithm."""
        calls.append(1)
        return original_projection(*args, **kwargs)

    def authenticate(*args, **kwargs):
        """Keep the complete current-input authentication observable."""
        authentications.append(1)
        return original_authenticate(*args, **kwargs)

    def exact_facts(*args, **kwargs):
        """Observe the independent installed-Analysis rebuild on every request."""
        exact_checks.append(1)
        return original_facts(*args, **kwargs)

    monkeypatch.setattr(geometry_views, "_plan_projection_uncached", project)
    monkeypatch.setattr(package, "_authenticate", authenticate)
    monkeypatch.setattr(package, "build_group_local_trend_facts", exact_facts)
    baseline = package.run_group_local_trend_package(scene_id="reuse-fixture", current_owner=owner)
    baseline_work = len(calls)
    expected = core.serialize_evidence_package_output(baseline["raw_output"])
    cache = tmp_path / "reuse.json"
    for phase, warm in (("cold", False), ("warm", True), ("independent", False)):
        before = len(calls)
        with geometry_views._projection_reuse_context() as reuse:
            assert reuse.stats()["hits"] == reuse.stats()["stores"] == 0
            result = package.run_group_local_trend_package(scene_id="reuse-fixture", current_owner=owner,
                cache_path=None if phase == "independent" else cache, require_raw_cache_hit=warm)
            assert reuse.stats()["hits"] > 0
        assert len(calls) - before < baseline_work
        assert result["cache_hit"] is warm
        assert core.serialize_evidence_package_output(result["raw_output"]) == expected
    assert owner.events == ["revalidate", "prepare"] * 4
    assert len(authentications) == len(exact_checks) == 4
