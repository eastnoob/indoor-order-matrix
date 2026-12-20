"""Verify the /2 publication and preview through the accepted owner and readers."""

from contextlib import nullcontext
from hashlib import sha256
import json
from pathlib import Path
import re
from types import SimpleNamespace

import pytest

from ..features import field_core as core
from ..features import group_local_trend_evidence_package as package
from ..scripts.design.group_level import group_local_trend_real_worker as worker
from ..scripts.design.group_level import group_local_trend_saved as saved
from ..scripts.design.group_level import render_group_local_trend_preview as preview
from ..scripts.design.group_level import run_group_local_trend_ifc as runner
from .test_group_local_trend_compact_saved import _compact_owner
from .test_group_local_trend_ifc_delivery import CONTROL_SOURCE, SCENE, _save_control
from .test_group_local_trend_storage import _pool, _store


def _publish(directory, result, *, storage_root):
    """Publish a normal current response with the explicit compact option."""
    return saved.save_local_trend(directory, result, scene_id=SCENE, source=CONTROL_SOURCE,
                                  origin=saved.CONTROL, storage_root=storage_root)


def test_saved_v2_roundtrip_matches_legacy_geometry_and_view(tmp_path):
    """Only the four authoritative documents persist; /1 and /2 render the same plans."""
    result, v1_pin = _save_control(tmp_path / "legacy", owner=_compact_owner())
    compact_dir = tmp_path / "compact"
    pin = _publish(compact_dir, result, storage_root=compact_dir)
    legacy = saved.load_saved_local_trend(tmp_path / "legacy", manifest_sha256=v1_pin)
    compact = saved.load_saved_local_trend(compact_dir, manifest_sha256=pin)
    assert compact.manifest["schema"] == "local-trend-saved/2"
    # The enrolled source uses repository LF bytes. A Windows checkout may
    # use CRLF, and each rendered artifact must still attest those exact bytes.
    renderer_bytes = Path(preview.__file__).read_bytes()
    assert compact.manifest["view"] == {"version": preview.VIEW_VERSION,
        "implementation": saved.artifact_identity(renderer_bytes.replace(b"\r\n", b"\n"))}
    assert compact.manifest["storage_root"] == "self"
    assert set(compact.manifest["artifacts"]) == {"raw_receipt.json", "contract.json", "status.json", "input_receipt.json"}
    assert {item.name for item in compact_dir.iterdir()} == {"manifest.json", "objects"}
    for name in ("table", "audit", "plan", "status", "contract"):
        assert saved.json_bytes(getattr(compact, name)) == saved.json_bytes(getattr(legacy, name))
    assert core.serialize_evidence_package_output(compact.raw) == core.serialize_evidence_package_output(legacy.raw)
    for directory, source, digest in (("view1", legacy.directory, v1_pin), ("view2", compact.directory, pin)):
        rendered = preview.render_preview(source, tmp_path / directory, manifest_sha256=digest)
        assert rendered["renderer"] == {"version": preview.VIEW_VERSION,
            "implementation": saved.artifact_identity(renderer_bytes)}
        assert rendered["saved_view"] == (legacy if directory == "view1" else compact).manifest["view"]
    for mode in "AB":
        assert (tmp_path / "view1" / f"mode_{mode}.svg").read_bytes() == (
            tmp_path / "view2" / f"mode_{mode}.svg").read_bytes()
    html = (tmp_path / "view2" / "index.html").read_text(encoding="utf-8")
    for target in re.findall(r'href="(\.\./compact/[^"]+)"', html):
        assert (tmp_path / "view2" / target).is_file()


def test_rehashed_saved_v2_raw_cannot_bypass_scope_join(tmp_path):
    """An authenticated physical document still must match the complete semantic contract."""
    owner = _compact_owner()
    result = package.run_group_local_trend_package(scene_id=SCENE, current_owner=owner)
    directory = tmp_path / "phase"
    _publish(directory, result, storage_root=tmp_path)
    store = _store(tmp_path)
    path = directory / "manifest.json"
    manifest = json.loads(path.read_bytes())
    receipt = store.read_document(manifest["artifacts"]["raw_receipt.json"])
    raw = receipt["raw_output"]
    scope_source = next(item for item in raw["source_envelopes"] if package.SCOPE_CHANNEL in item["channel_set"])
    scope = next(item["observation"] for item in scope_source["value"]["channels"] if item["channel"] == package.SCOPE_CHANNEL)
    scope["metric_scene"]["geometries"][0]["vertices"][0][0] += .25
    raw["payload_fingerprint"] = core.fingerprint_evidence_dependency(
        {key: value for key, value in raw.items() if key != "payload_fingerprint"})
    receipt["receipt_fingerprint"] = core.fingerprint_evidence_dependency(
        {key: value for key, value in receipt.items() if key != "receipt_fingerprint"})
    manifest["payload_fingerprint"] = raw["payload_fingerprint"]
    manifest["receipt_fingerprint"] = receipt["receipt_fingerprint"]
    manifest["artifacts"]["raw_receipt.json"] = store.write_document(receipt)
    changed = saved.json_bytes(manifest)
    path.write_bytes(changed)
    with pytest.raises(ValueError, match="saved compact scope binding differs"):
        saved.load_saved_local_trend(directory, manifest_sha256=sha256(changed).hexdigest())
    manifest["storage_root"] = "../phase"
    changed = saved.json_bytes(manifest)
    path.write_bytes(changed)
    with pytest.raises(ValueError):
        saved.load_saved_local_trend(directory, manifest_sha256=sha256(changed).hexdigest())


def test_cache_receipt_and_three_phases_share_content_but_two_compute(tmp_path, monkeypatch):
    """A validated warm hit alone can skip scoring, and equal receipts cost no extra blob."""
    from ..features import group_local_trend_storage as storage

    calls = []
    owner = _compact_owner()
    original = package.EvidencePackage.evaluate

    def evaluate(self, *args, **kwargs):
        """Count actual kernel execution through the real package."""
        calls.append(1)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(package.EvidencePackage, "evaluate", evaluate)
    store = storage.LocalTrendObjectStore(tmp_path)
    cache = storage.LocalTrendReceiptStore(store)
    manifests, pins, observed = [], [], []
    for name, warm, port in (("cold", False, cache), ("warm", True, cache), ("independent_no_cache", False, None)):
        result = package.run_group_local_trend_package(scene_id=SCENE, current_owner=owner,
                                                        receipt_store=port, require_raw_cache_hit=warm)
        pin = _publish(tmp_path / name, result, storage_root=tmp_path)
        bundle = saved.load_saved_local_trend(tmp_path / name, manifest_sha256=pin)
        manifests.append(bundle.manifest)
        observed.append(bundle.status["cache_hit"])
        pins.append(pin)
        if name == "warm":
            after_warm = _pool(tmp_path)
    assert observed == [False, True, False]
    assert calls == [1, 1] and owner.events == ["revalidate", "prepare"] * 3
    assert pins[0] == pins[2] and pins[0] != pins[1]
    assert _pool(tmp_path) == after_warm
    raw = [manifest["artifacts"]["raw_receipt.json"] for manifest in manifests]
    pointer = json.loads((tmp_path / "cache.json").read_bytes())
    assert raw[0] == raw[1] == raw[2] == pointer["document"]


def test_stale_owner_refuses_before_touching_compact_receipt():
    """Currentness refusal must happen before even looking up the compact cache."""
    class Refusal:
        """Model a stale currentness guard and an observable unopened cache."""

        def revalidate_current_scope(self):
            """Stop admission at the same owner port as live execution."""
            raise ValueError("stale current scope")

        def load_raw_entry(self, **kwargs):
            """Fail the test if package order exposes the receipt first."""
            pytest.fail("receipt consulted before currentness")

    refusal = Refusal()
    with pytest.raises(ValueError, match="stale current scope"):
        package.run_group_local_trend_package(scene_id=SCENE, current_owner=refusal, receipt_store=refusal)


def test_preview_defaults_to_addresses_and_debug_export_is_explicit(tmp_path):
    """Keep live links and exact row IDs while requiring opt-in for full row JSON."""
    bundle = tmp_path / "legacy"
    _, pin = _save_control(bundle)
    lean = preview.render_preview(bundle, tmp_path / "lean", manifest_sha256=pin)
    lean_html = (tmp_path / "lean" / "index.html").read_text(encoding="utf-8")
    assert "<pre " not in lean_html
    assert "Address <code>" in lean_html and ">Diagnostics</a>" in lean_html
    debug = preview.render_preview(bundle, tmp_path / "debug", manifest_sha256=pin, include_debug_payloads=True)
    debug_html = (tmp_path / "debug" / "index.html").read_text(encoding="utf-8")
    assert "<pre " in debug_html and "&quot;observation&quot;" in debug_html
    assert len(lean_html) < len(debug_html)
    assert lean["options"] == {"include_debug_payloads": False}
    assert debug["options"] == {"include_debug_payloads": True}
    assert lean["renderer"]["implementation"]["sha256"] == sha256(Path(preview.__file__).read_bytes()).hexdigest()


def test_compact_native_capture_decodes_but_still_requires_capability(tmp_path, monkeypatch):
    """Reading a valid compact pointer grants no live authority."""
    payload = {"transaction_id": "fixture-native", "capture": {}}
    path = tmp_path / "live_capture.json"
    _store(tmp_path).write_pointer(path, payload)
    monkeypatch.setenv("LOCAL_TREND_HOST_CAPTURE_SHA256", sha256(path.read_bytes()).hexdigest())
    assert worker._read_host_capture(tmp_path) == payload
    monkeypatch.delenv("LOCAL_TREND_HOST_TOKEN_SHA256", raising=False)
    with pytest.raises(ValueError, match="capability is missing"):
        worker.run(SimpleNamespace(output=tmp_path), secret="invalid")
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="independent pin"):
        worker._read_host_capture(tmp_path)


@pytest.mark.parametrize("shared", (True, False))
def test_current_runner_passes_both_compact_ports_without_caching_independent_phase(tmp_path, monkeypatch, shared):
    """One runner option chooses shared phase storage without skipping independent publication."""
    monkeypatch.setattr(runner, "_open_pinned_ifc", lambda source: (object(), CONTROL_SOURCE))
    owner = _compact_owner()
    monkeypatch.setattr(runner, "_current_owner", lambda provider, native, identity: owner)
    session = runner.BonsaiScopeSession()
    provider = runner.CurrentBonsaiIfcProvider(session, nullcontext, lambda _: None)
    phases = (("cold", True, False), ("warm", True, True), ("independent_no_cache", False, False))
    for name, cached, warm in phases if shared else phases[:1]:
        # The controlled current-source stub uses the same package path but has
        # no native IFC pin, so retain the controlled publication origin.
        monkeypatch.setattr(runner, "save_local_trend", lambda directory, result, **kwargs: _publish(
            directory, result, storage_root=kwargs["storage_root"]))
        destination = tmp_path / name
        response = runner.run_current_ifc(scene_id=SCENE, output=tmp_path / name, provider=provider,
            compact_storage_root=tmp_path if shared else destination, use_raw_cache=cached, require_raw_cache_hit=warm)
        assert response["cache_hit"] is warm
        assert saved.load_saved_local_trend(destination, manifest_sha256=response["manifest_sha256"]).status[
            "cache_hit"] is warm


@pytest.mark.parametrize("compact", (False, True))
def test_saved_manifest_rejects_oversized_bytes_before_opening(tmp_path, monkeypatch, compact):
    """The safety ceiling applies before trusting either version's pinned metadata."""
    result = package.run_group_local_trend_package(scene_id=SCENE, current_owner=_compact_owner())
    directory = tmp_path / "phase"
    pin = _publish(directory, result, storage_root=tmp_path if compact else None)
    assert saved.load_saved_local_trend(directory, manifest_sha256=pin).status["cache_hit"] is False
    path = directory / "manifest.json"
    oversized = path.read_bytes().ljust(64 * 1024 + 1, b" ")
    path.write_bytes(oversized)
    original = Path.open

    def guarded_open(candidate, *args, **kwargs):
        """Prove no read stream opens for an oversized pinned marker."""
        assert candidate != path
        return original(candidate, *args, **kwargs)

    monkeypatch.setattr(type(path), "open", guarded_open)
    with pytest.raises(ValueError, match="size"):
        saved.load_saved_local_trend(directory, manifest_sha256=sha256(oversized).hexdigest())


def test_saved_manifest_rejects_link_before_opening_even_with_valid_pin(tmp_path, monkeypatch):
    """An external manifest must never be read through a completion-marker symlink."""
    result = package.run_group_local_trend_package(scene_id=SCENE, current_owner=_compact_owner())
    directory = tmp_path / "phase"
    pin = _publish(directory, result, storage_root=tmp_path)
    path = directory / "manifest.json"
    target = tmp_path / "external.json"
    path.rename(target)
    try:
        path.symlink_to(target)
    except OSError as error:
        pytest.skip(f"symlinks unavailable in this process: {error}")
    original = Path.open

    def guarded_open(candidate, *args, **kwargs):
        """Prove path refusal precedes opening the escaped marker."""
        assert candidate != path
        return original(candidate, *args, **kwargs)

    monkeypatch.setattr(type(path), "open", guarded_open)
    with pytest.raises(ValueError, match="link"):
        saved.load_saved_local_trend(directory, manifest_sha256=pin)


def test_manifest_publication_does_not_install_an_oversized_marker(tmp_path):
    """Even a direct compact marker writer follows the same on-disk bound as the reader."""
    store = _store(tmp_path)
    path = tmp_path / "manifest.json"
    with pytest.raises(ValueError, match="size"):
        store.publish_manifest(path, b" " * (64 * 1024 + 1))
    assert not path.exists()
