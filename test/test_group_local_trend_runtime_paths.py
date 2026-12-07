"""Regression tests for explicit actual-model runtime resource paths."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from ..scripts.design.group_level import capture_group_local_trend_real_model as capture
from ..scripts.design.group_level import run_group_local_trend_real_model as runner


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
    intent.write_text("{}\n", encoding="utf-8")
    return code_root, source, manifest, intent


def test_resolver_uses_explicit_resources_for_nested_workspace(tmp_path):
    """A nested candidate resolves the main IFC and Pixi manifest only when explicit."""
    code_root, source, manifest, _ = _runtime_files(tmp_path)
    assert runner.resolve_runtime_paths(code_root, source_ifc=source, pixi_manifest=manifest) == (
        source.resolve(), manifest.resolve())
    default_source, default_manifest = runner.resolve_runtime_paths(code_root)
    assert default_source == (code_root / runner.DEFAULT_SOURCE_RELATIVE).resolve()
    assert default_manifest == (code_root / runner.DEFAULT_MANIFEST_NAME).resolve()


def test_capture_preflight_rejects_wrong_source_before_model_load(tmp_path):
    """Direct capture validation rejects a relocated IFC before Bonsai can load it."""
    _, source, manifest, _ = _runtime_files(tmp_path)
    with pytest.raises(ValueError, match="pinned IFC path"):
        capture.source_fingerprint(source)
    with pytest.raises(ValueError, match="same-directory pixi.lock"):
        capture._validate_manifest(manifest.with_name("missing.toml"))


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
    monkeypatch.setattr(runner.shutil, "which", lambda _: "pixi")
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
