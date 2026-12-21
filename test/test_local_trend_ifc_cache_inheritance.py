"""Keep IFC entry cache inheritance compatible with immutable compact deliveries."""

from contextlib import nullcontext
from pathlib import Path
import subprocess
import sys

import pytest

from ..features import group_local_trend_evidence_package as package
from ..features.downstream_trend_cache import INHERIT_TREND_CACHE
from ..scripts.design.group_level import group_local_trend_saved as saved
from ..scripts.design.group_level import run_group_local_trend_ifc as runner
from .test_downstream_trend_persistence import _CachingOwner


@pytest.mark.parametrize("layout", ("legacy", "parent", "self", "explicit", "self_explicit", "disabled", "uncached"))
def test_ifc_entry_preserves_cache_selection_and_compact_delivery(layout, tmp_path, monkeypatch):
    """Run real package/storage with a controlled owner and simulated IFC boundary."""
    output = tmp_path / "delivery"
    options = {"cache_path": tmp_path / "cache.json"} if layout == "legacy" else {
        "compact_storage_root": output if layout in {"self", "self_explicit"} else tmp_path}
    if layout in {"explicit", "self_explicit"}:
        options["trend_cache_directory"] = tmp_path / "directions"
    elif layout == "disabled":
        options["trend_cache_directory"] = None
    elif layout == "uncached":
        options.update(use_raw_cache=False, trend_cache_directory=tmp_path / "directions")
    source = {"id": "controlled-cache-entry-fixture", "sha256": None}
    owner = _CachingOwner(package)
    provider = runner.CurrentBonsaiIfcProvider(runner.BonsaiScopeSession(), nullcontext,
                                             lambda native: None)
    monkeypatch.setattr(runner, "_open_pinned_ifc", lambda path: (object(), source))
    monkeypatch.setattr(runner, "_current_owner", lambda provider, native, identity: owner)
    calls = []

    def evaluate(**kwargs):
        """Capture the handoff while preserving the actual cache and fact validation."""
        calls.append(kwargs["trend_cache_directory"])
        return package.run_group_local_trend_package(**kwargs)

    def save_control(directory, result, *, scene_id, source, origin, storage_root):
        """Use the real saved writer under an explicit controlled-fixture origin."""
        assert origin == saved.SOURCE_IFC
        return saved.save_local_trend(directory, result, scene_id=scene_id,
            source=source, origin=saved.CONTROL, storage_root=storage_root)

    monkeypatch.setattr(runner, "run_group_local_trend_package", evaluate)
    monkeypatch.setattr(runner, "save_local_trend", save_control)
    result = runner.run_current_ifc(scene_id="controlled-cache-entry", output=output,
                                    provider=provider, **options)
    expected = (INHERIT_TREND_CACHE if layout in {"legacy", "parent"} else
                tmp_path / "directions" if layout in {"explicit", "self_explicit"} else None)
    assert calls == [expected]
    reopened = saved.load_saved_local_trend(output, manifest_sha256=result["manifest_sha256"])
    assert reopened.raw == result["raw_output"]
    cache_root = tmp_path / "directions" if layout in {"explicit", "self_explicit"} else tmp_path
    assert bool(list((cache_root / "group-trend-alignment").glob("raw-*.json"))) is (
        layout in {"legacy", "parent", "explicit", "self_explicit"})
    if layout in {"self", "self_explicit"}:
        assert {path.name for path in output.iterdir()} == {"cache.json", "objects", "manifest.json"}
    if layout == "uncached":
        assert not (tmp_path / "cache.json").exists() and not (tmp_path / "directions").exists()


def test_top_level_ifc_entry_import_uses_the_same_inheritance_sentinel():
    """Exercise the worker's top-level import branch in an isolated interpreter."""
    code = """
from inspect import signature
from scripts.design.group_level.run_group_local_trend_ifc import run_current_ifc
from features.downstream_trend_cache import INHERIT_TREND_CACHE
assert signature(run_current_ifc).parameters['trend_cache_directory'].default is INHERIT_TREND_CACHE
"""
    completed = subprocess.run([sys.executable, "-c", code],
        cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True,
        check=False, timeout=60)
    assert completed.returncode == 0, completed.stdout + completed.stderr
