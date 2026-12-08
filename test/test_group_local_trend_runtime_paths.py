"""Regression tests for explicit actual-model runtime resource paths."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from argparse import Namespace
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pytest

from scripts.design.group_level import capture_group_local_trend_real_model as capture
from scripts.design.group_level import local_trend_intent_preflight as intent_preflight
from scripts.design.group_level import run_group_local_trend_real_model as runner
from scripts.design.group_level import group_local_trend_real_worker as worker
from scripts.design.group_level import run_group_trend_alignment_field_ifc as trend_renderer


def _runtime_files(tmp_path: Path) -> tuple[Path, Path, Path, Path]:
    """Create a small isolated code root, source file and locked Pixi pair."""
    code_root = tmp_path / "nested" / "order_analyzer"
    code_root.mkdir(parents=True)
    source = tmp_path / "main" / "outputs" / "full-rhino-ifc-2026-09-23" / "live.ifc"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"IFC fixture")
    manifest = tmp_path / "main" / "pixi.toml"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text("[workspace]\n", encoding="utf-8")
    manifest.with_name("pixi.lock").write_text("lock\n", encoding="utf-8")
    intent = tmp_path / "intent.json"
    _write_confirmed_intent(intent, source)
    return code_root, source, manifest, intent


def _write_confirmed_intent(path: Path, source: Path, *, outline=None, plane=None,
                            status="confirmed", selected_version="v1", result_version="v1",
                            current_version="v1", candidate_identity="candidate-hash",
                            binding_identity="candidate-hash", source_override=None,
                            candidates=None):
    """Write a compact, internally bound confirmed-domain manifest and result."""
    source_bytes = source.read_bytes()
    source_record = source_override or {
        "path": str(source.resolve()), "bytes": len(source_bytes),
        "sha256": hashlib.sha256(source_bytes).hexdigest(),
    }
    valid_outline = outline or {"type": "Polygon", "coordinates": [[[0, 0], [2, 0], [2, 1], [0, 1], [0, 0]]]}
    valid_plane = plane or {
        "name": "Test plane", "origin": [0, 0, 0],
        "basis": [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
        "identity": "test-plane", "revision": 1,
    }
    candidate = {"id": "S1", "version_id": result_version, "identity": candidate_identity,
                 "status": "confirmed", "outline": valid_outline}
    result_candidates = candidates if candidates is not None else [candidate]
    result = {
        "status": "active", "attempt": {"status": "accepted"},
        "selected_candidate_id": "S1",
        "current": {"status": "active", "candidate_version_id": current_version},
        "candidates": result_candidates,
        "provenance": {"frame_id": "frame-1", "request_id": "request-1", "source_revision": "source-rev-1"},
        "confirmation_binding": {"candidate_identity": candidate_identity, "frame_id": "frame-1",
                                  "request_id": "request-1", "source_revision": "source-rev-1"},
    }
    path.with_name("confirmed_domain_result.json").write_text(
        json.dumps(result, allow_nan=False), encoding="utf-8")
    manifest = {
        "schema": "confirmed-wall-domain/1", "status": status,
        "source": source_record, "analysis_plane": valid_plane,
        "selected_candidate_version_id": selected_version,
        "confirmation_binding": {"candidate_identity": binding_identity, "frame_id": "frame-1",
                                  "request_id": "request-1", "source_revision": "source-rev-1"},
        "confirmed_domain": {"provenance": {"request_id": "request-1", "source_revision": "source-rev-1"}},
    }
    path.write_text(json.dumps(manifest, allow_nan=False), encoding="utf-8")


def test_resolver_uses_explicit_resources_for_nested_workspace(tmp_path):
    """A nested candidate resolves the main IFC and Pixi manifest only when explicit."""
    code_root, source, manifest, _ = _runtime_files(tmp_path)
    assert runner.resolve_runtime_paths(code_root, source_ifc=source, pixi_manifest=manifest) == (
        source.resolve(), manifest.resolve())
    default_source, default_manifest = runner.resolve_runtime_paths(code_root)
    assert default_source == (code_root / runner.DEFAULT_SOURCE_RELATIVE).resolve()
    assert default_manifest == (code_root / runner.DEFAULT_MANIFEST_NAME).resolve()


def test_capture_preflight_rejects_wrong_source_before_model_load(tmp_path, monkeypatch):
    """Direct capture validation rejects a relocated IFC before Bonsai can load it."""
    _, source, manifest, _ = _runtime_files(tmp_path)
    missing_manifest = manifest.with_name("missing.toml")
    monkeypatch.setattr(intent_preflight, "PINNED_PIXI_MANIFEST", missing_manifest.resolve())
    with pytest.raises(ValueError, match="pinned IFC path"):
        capture.source_fingerprint(source)
    with pytest.raises(ValueError, match="same-directory pixi.lock"):
        capture._validate_manifest(missing_manifest)


def test_preflight_accepts_a_confirmed_manifest_bound_to_the_exact_source(tmp_path):
    """A valid manifest resolves only its selected, currently active result geometry."""
    _, source, _, intent = _runtime_files(tmp_path)
    expected = {"path": str(source.resolve()), "bytes": source.stat().st_size,
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest()}
    payload, outline, result_sha = intent_preflight.read_intended_domain(intent, expected_source=expected)
    assert payload["status"] == "confirmed"
    assert outline["type"] == "Polygon"
    assert len(result_sha) == 64


@pytest.mark.parametrize("case", [
    "invalid-json", "missing-result", "unconfirmed", "selected-version-missing",
    "duplicate-version", "current-version-mismatch", "source-path-mismatch",
    "source-hash-mismatch", "candidate-binding-mismatch", "invalid-outline",
    "invalid-plane", "invalid-authority",
])
def test_preflight_rejects_invalid_intent_contracts(tmp_path, case):
    """Malformed, stale, unbound, or geometrically invalid intent is rejected."""
    _, source, _, intent = _runtime_files(tmp_path)
    expected = {"path": str(source.resolve()), "bytes": source.stat().st_size,
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest()}
    if case == "invalid-json":
        intent.write_text("{not-json", encoding="utf-8")
    elif case == "missing-result":
        intent.with_name("confirmed_domain_result.json").unlink()
    elif case == "unconfirmed":
        _write_confirmed_intent(intent, source, status="draft")
    elif case == "selected-version-missing":
        _write_confirmed_intent(intent, source, selected_version="missing")
    elif case == "duplicate-version":
        _write_confirmed_intent(intent, source, candidates=[
            {"id": "S1", "version_id": "v1", "identity": "candidate-hash", "outline":
             {"type": "Polygon", "coordinates": [[[0, 0], [2, 0], [2, 1], [0, 1], [0, 0]]]}},
            {"id": "S2", "version_id": "v1", "identity": "candidate-hash", "outline":
             {"type": "Polygon", "coordinates": [[[0, 0], [3, 0], [3, 1], [0, 1], [0, 0]]]}}
        ])
    elif case == "current-version-mismatch":
        _write_confirmed_intent(intent, source, current_version="stale")
    elif case == "source-path-mismatch":
        _write_confirmed_intent(intent, source, source_override=dict(expected, path=str(source.parent / "other.ifc")))
    elif case == "source-hash-mismatch":
        _write_confirmed_intent(intent, source, source_override=dict(expected, sha256="0" * 64))
    elif case == "candidate-binding-mismatch":
        _write_confirmed_intent(intent, source, binding_identity="wrong-identity")
    elif case == "invalid-outline":
        _write_confirmed_intent(intent, source, outline={
            "type": "Polygon", "coordinates": [[[0, 0], [2, 2], [0, 2], [2, 0], [0, 0]]]
        })
    elif case == "invalid-plane":
        _write_confirmed_intent(intent, source, plane={
            "name": "Broken", "origin": [0, 0, 0],
            "basis": [[1, 0, 0], [1, 0, 0], [0, 0, 1]], "identity": "bad", "revision": 1,
        })
    with pytest.raises((ValueError, OSError, json.JSONDecodeError)):
        if case == "invalid-authority":
            intent_preflight.require_authority(" \t ")
        else:
            intent_preflight.read_intended_domain(intent, expected_source=expected)


@pytest.mark.parametrize("case", ["invalid-json", "source-hash-mismatch", "invalid-outline", "invalid-plane", "invalid-authority"])
def test_runner_rejects_bad_intent_before_output_or_subprocess(tmp_path, monkeypatch, case):
    """Intent failures happen before the output directory and native process exist."""
    code_root, source, manifest, intent = _runtime_files(tmp_path)
    expected = {"path": str(source.resolve()), "bytes": source.stat().st_size,
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest()}
    if case == "invalid-json":
        intent.write_text("nope", encoding="utf-8")
    elif case == "source-hash-mismatch":
        _write_confirmed_intent(intent, source, source_override=dict(expected, sha256="0" * 64))
    elif case == "invalid-outline":
        _write_confirmed_intent(intent, source, outline={
            "type": "Polygon", "coordinates": [[[0, 0], [2, 2], [0, 2], [2, 0], [0, 0]]]
        })
    elif case == "invalid-plane":
        _write_confirmed_intent(intent, source, plane={
            "name": "Broken", "origin": [0, 0, 0],
            "basis": [[1, 0, 0], [1, 0, 0], [0, 0, 1]], "identity": "bad", "revision": 1,
        })
    monkeypatch.setattr(runner, "ROOT", code_root)
    monkeypatch.setattr(runner, "_validate_source_pin", lambda _: expected)
    monkeypatch.setattr(intent_preflight, "PINNED_PIXI_MANIFEST", manifest.resolve())
    monkeypatch.setattr(shutil, "which", lambda _: "pixi")
    calls = []
    monkeypatch.setattr(runner.subprocess, "run", lambda *args, **kwargs: calls.append(args))
    output = tmp_path / "rejected-output"
    authority = " \t " if case == "invalid-authority" else "operator-provided reason"
    with pytest.raises((ValueError, OSError, json.JSONDecodeError)):
        runner.run(output, intended_domain=intent, authority=authority,
                   source_ifc=source, pixi_manifest=manifest)
    assert not output.exists()
    assert calls == []


def test_capture_rejects_bad_intent_before_blender_import_or_ifc_open(tmp_path, monkeypatch):
    """Direct native capture preflights intent before importing Blender or opening IFC."""
    _, source, manifest, intent = _runtime_files(tmp_path)
    intent.write_text("{broken", encoding="utf-8")
    expected = {"path": str(source.resolve()), "bytes": source.stat().st_size,
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest()}
    monkeypatch.setattr(capture, "_validate_manifest", lambda path: Path(path))
    monkeypatch.setattr(capture, "_source_bytes_pin", lambda path: expected)
    monkeypatch.setattr(capture, "_open_pinned_ifc", lambda *args: pytest.fail("IFC opened before intent preflight"))
    args = Namespace(output=tmp_path / "existing-output", intended_domain=intent,
                     authority="operator-provided reason", source_ifc=source, pixi_manifest=manifest)
    with pytest.raises((ValueError, json.JSONDecodeError)):
        capture.run(args)


def test_runner_rejects_wrong_source_without_creating_output(tmp_path):
    """A wrong explicit source fails before the output directory is created."""
    code_root, source, manifest, intent = _runtime_files(tmp_path)
    output = tmp_path / "new-output"
    monkey_source = tmp_path / "registered.ifc"
    monkey_source.write_bytes(source.read_bytes())
    monkeypatch_source = monkey_source.resolve()
    # The production pin remains exact; this only gives the pure preflight test
    # a small file while preserving the same path and digest checks.
    original_root = runner.ROOT
    try:
        runner.ROOT = code_root
        with pytest.raises(ValueError, match="pinned IFC path"):
            runner.run(output, intended_domain=intent, authority="owner",
                       source_ifc=monkeypatch_source, pixi_manifest=manifest)
    finally:
        runner.ROOT = original_root
    assert not output.exists()


def test_runner_passes_explicit_paths_and_code_root_to_native_command(tmp_path, monkeypatch):
    """The runner validates resources before launch and binds the worker to its code root."""
    code_root, source, manifest, intent = _runtime_files(tmp_path)
    output = tmp_path / "new-output"
    source = source.resolve()
    manifest = manifest.resolve()
    monkeypatch.setattr(runner, "PINNED_SOURCE", source)
    monkeypatch.setattr(runner, "PINNED_BYTES", source.stat().st_size)
    monkeypatch.setattr(runner, "PINNED_SHA256", hashlib.sha256(source.read_bytes()).hexdigest())
    binary = tmp_path / "blender.exe"
    binary.write_bytes(b"portable")
    monkeypatch.setattr(runner, "BINARY", binary)
    monkeypatch.setattr(intent_preflight, "PINNED_PIXI_MANIFEST", manifest.resolve())
    monkeypatch.setattr(shutil, "which", lambda _: "pixi")
    calls = []

    def fake_run(command, **kwargs):
        """Record the native command and publish the minimal acceptance receipt."""
        calls.append((command, kwargs))
        acceptance = output / "host_acceptance.json"
        acceptance.write_text(json.dumps({"status": "accepted"}), encoding="utf-8")
        return type("Result", (), {"returncode": 0})()

    monkeypatch.setattr(runner.subprocess, "run", fake_run)
    monkeypatch.setattr(runner, "ROOT", code_root)
    result = runner.run(output, intended_domain=intent, authority="owner",
                        source_ifc=source, pixi_manifest=manifest)
    assert result == {"status": "accepted"}
    command, kwargs = calls[0]
    assert str(source) in command and str(manifest) in command
    assert kwargs["cwd"] == code_root
    assert "--source-ifc" in command and "--pixi-manifest" in command

@pytest.mark.parametrize("validator", [runner._validate_manifest, capture._validate_manifest])
def test_manifest_validation_rejects_an_unrelated_locked_project(tmp_path, monkeypatch, validator):
    """A valid-looking foreign Pixi pair cannot change the authorized runtime."""
    _, _, main_manifest, _ = _runtime_files(tmp_path)
    foreign_manifest = tmp_path / "foreign" / "pixi.toml"
    foreign_manifest.parent.mkdir()
    foreign_manifest.write_text("[workspace]\n", encoding="utf-8")
    foreign_manifest.with_name("pixi.lock").write_text("lock\n", encoding="utf-8")
    monkeypatch.setattr(intent_preflight, "PINNED_PIXI_MANIFEST", main_manifest.resolve())
    with pytest.raises(ValueError, match="authorized project Pixi manifest"):
        validator(foreign_manifest)


def test_manifest_validation_accepts_the_explicit_main_project_manifest(tmp_path, monkeypatch):
    """Nested candidate code may use the explicitly selected main project's locked environment."""
    _, _, main_manifest, _ = _runtime_files(tmp_path)
    monkeypatch.setattr(intent_preflight, "PINNED_PIXI_MANIFEST", main_manifest.resolve())
    assert runner._validate_manifest(main_manifest) == main_manifest.resolve()
    assert capture._validate_manifest(main_manifest) == main_manifest.resolve()


def test_direct_capture_script_bootstraps_its_code_root_before_local_imports():
    """Blender's direct --python execution can import helpers from a nested code root."""
    script = Path(capture.__file__).resolve()
    code_root = script.parents[3]
    bootstrap = """
import importlib.util
import sys
from pathlib import Path
script = Path(sys.argv[1]).resolve()
root = Path(sys.argv[2]).resolve()
sys.path[:] = [entry for entry in sys.path if Path(entry or '.').resolve() != root]
sys.path.insert(0, str(script.parent))
spec = importlib.util.spec_from_file_location('direct_capture_probe', script)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
assert module.ROOT == root
assert str(root) in sys.path
"""
    completed = subprocess.run(
        [sys.executable, "-c", bootstrap, str(script), str(code_root)],
        cwd=code_root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr


@pytest.mark.parametrize("reverse", [False, True])
def test_preflight_accepts_a_disconnected_island_inside_another_components_hole(reverse):
    """A hole contains no polygon material and may enclose a disconnected component."""
    donut = [[[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]],
             [[2, 2], [8, 2], [8, 8], [2, 8], [2, 2]]]
    island = [[[3, 3], [4, 3], [4, 4], [3, 4], [3, 3]]]
    outline = {"type": "MultiPolygon", "coordinates": [island, donut] if reverse else [donut, island]}
    assert intent_preflight.validate_outline(outline) == outline


def test_native_code_provenance_binds_loaded_modules_and_rejects_foreign_imports(monkeypatch):
    """A native receipt identifies actual code and refuses a mixed source/candidate process."""
    root = Path(runner.__file__).resolve().parents[3]
    receipt = intent_preflight.runtime_code_provenance(root)
    relative = Path(worker.__file__).resolve().relative_to(root).as_posix()
    assert receipt["code_root"] == str(root)
    assert receipt["files"][relative]["sha256"] == hashlib.sha256(Path(worker.__file__).read_bytes()).hexdigest()
    module = receipt["modules"][worker.__name__]
    assert module["file"] == str(Path(worker.__file__).resolve())
    assert module["sha256"] == receipt["files"][relative]["sha256"]
    monkeypatch.setitem(sys.modules, "features.foreign_probe", SimpleNamespace(__file__="D:/foreign/features/probe.py"))
    with pytest.raises(ValueError, match="outside selected code root"):
        intent_preflight.runtime_code_provenance(root)


def test_worker_receipt_binds_executed_code_and_refuses_midrun_source_changes(tmp_path, monkeypatch):
    """New native receipts retain source identities only while their executing code stays frozen."""
    root = Path(worker.__file__).resolve().parents[3]
    before = intent_preflight.runtime_code_provenance(root)
    worker.write_run_receipt(tmp_path, {"source": {"sha256": "source-pin"}}, before)
    receipt_path = tmp_path / "run_receipt.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert receipt["source"]["sha256"] == "source-pin"
    assert receipt["code_provenance"]["code_root"] == str(root)
    assert receipt["code_provenance"]["files"] == before["files"]
    original = Path.read_bytes
    changed_path = Path(worker.__file__).resolve()

    def changed(path):
        """Simulate a source edit after native execution began without touching real files."""
        data = original(path)
        return data + b"\n# changed while computing\n" if path.resolve() == changed_path else data

    monkeypatch.setattr(Path, "read_bytes", changed)
    rejected = tmp_path / "rejected"
    rejected.mkdir()
    with pytest.raises(ValueError, match="runtime code changed"):
        worker.write_run_receipt(rejected, {"source": {}}, before)
    assert not (rejected / "run_receipt.json").exists()


def test_trend_svg_labels_the_direction_in_degrees():
    """Rendered angle labels retain the degree unit instead of an encoding artifact."""
    rendered = trend_renderer._svg(
        {"target_id": "group:1", "member_geometry": []},
        {"angle": 45.0, "center": [0.0, 0.0]}, "overall", {}, {})
    assert "angle=45.0000\u00b0" in rendered
    assert "\u63b3" not in rendered

