"""Exercise inherited Trend persistence without relying on process-local geometry."""

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from ..features import group_axis_output_ports as axis_ports
from ..features import group_trend_alignment_field as trend
from ..features.cache_store import CacheStore
from ..features.current_scope_entry import current_trend_sources, scoped_identity
from ..features.field_core import FieldQuery
from ..features.group_axis_potential_field import build_group_axis_parameter_snapshot
from ..features.group_local_trend_inputs import build_group_local_trend_facts
from ..features.group_local_trend_storage import LocalTrendObjectStore, LocalTrendReceiptStore
from .test_group_axis_current_owner import _owner
from .test_group_local_trend_evidence_package import _FixtureOwner, _api, _run


class _CachingOwner(_FixtureOwner):
    """Use the production Trend handoff with a small independently confirmed scene."""

    def prepare_local_trend_inputs(self, scope, *, trend_cache_directory=None):
        """Prepare full fixture member facts from the current cached Trend publication."""
        self.events.append("prepare")
        query = FieldQuery(frame="world", plane=scope.metric_scene.context.analysis_plane)
        sources = current_trend_sources(scope, query=query, compact_scope=True,
                                        cache_directory=trend_cache_directory)
        groups = build_group_local_trend_facts(scope, trend_envelopes=sources,
            trend_query=query, selected_analysis=self.selections)
        return self.api.LocalTrendCurrentInputs(scope, query, sources, groups, (),
            scoped_identity(scope, compact_scope=True), self.selections)


def _options(mode, root):
    """Select only the existing downstream persistence interface for each backend."""
    if mode == "axis":
        return {"store": CacheStore(root), "parameters": build_group_axis_parameter_snapshot(
            distance_modulation_enabled=False)}
    if mode == "file":
        return {"cache_path": root / "local.json"}
    return {"receipt_store": LocalTrendReceiptStore(LocalTrendObjectStore(root))}


def _invoke(mode, root, **kwargs):
    """Run a real downstream entry with its ordinary current owner."""
    if mode == "axis":
        return axis_ports.run_group_axis_output_ports(current_owner=_owner(),
            **_options(mode, root), **kwargs)["axis_potential"]
    return _run(_api(), _CachingOwner(_api()), **_options(mode, root), **kwargs)


def _fresh_process(mode, root, *, forbid_core=False, changed=False):
    """Start with no imported modules or in-memory Trend cache from the parent."""
    module = __name__
    code = f"""
import json
from pathlib import Path
from {module} import _invoke, _owner, _options, _api, _CachingOwner, _run
from {module} import axis_ports, trend

calls = []
original = trend._trend_description
def observed(*args, **kwargs):
    '''Reject core execution in warm processes and count actual cold calls.'''
    if {forbid_core!r}:
        raise AssertionError('Trend core executed in a fresh warm process')
    calls.append(True)
    return original(*args, **kwargs)
trend._trend_description = observed
if {changed!r}:
    owner = _owner(right_angle=90)
    result = axis_ports.run_group_axis_output_ports(current_owner=owner,
        **_options('axis', Path({str(root)!r})))['axis_potential']
else:
    result = _invoke({mode!r}, Path({str(root)!r}))
raw = result.publication.raw_view if {mode!r} == 'axis' else result['raw_output']
hit = result.cache_hit if {mode!r} == 'axis' else result['cache_hit']
print(json.dumps(dict(identity=raw.output_identity, hit=hit, calls=len(calls))))
"""
    environment = dict(os.environ)
    # pytest imports this repository as a package; preserve that same package root
    # in the new interpreter instead of accidentally importing the main workspace.
    parent = str(Path(__file__).resolve().parents[2])
    environment["PYTHONPATH"] = os.pathsep.join(filter(None, (parent, environment.get("PYTHONPATH"))))
    completed = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).resolve().parents[1],
        env=environment, capture_output=True, text=True, check=False, timeout=60)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    return json.loads(completed.stdout.splitlines()[-1])


@pytest.mark.parametrize("mode", ("axis", "file", "compact"))
def test_omitted_trend_directory_reuses_disk_after_restart(mode, tmp_path):
    """Each supported persistence port skips the Trend core after a real restart."""
    cold = _fresh_process(mode, tmp_path)
    assert not cold["hit"] and cold["calls"] > 0
    assert list((tmp_path / "group-trend-alignment").glob("raw-*.json"))
    warm = _fresh_process(mode, tmp_path, forbid_core=True)
    assert warm == {"identity": cold["identity"], "hit": True, "calls": 0}


def test_inherited_axis_trend_cache_invalidates_changed_geometry(tmp_path):
    """A reopened store cannot reuse Trend or Axis facts for a different shape."""
    cold = _fresh_process("axis", tmp_path)
    changed = _fresh_process("axis", tmp_path, changed=True)
    assert not changed["hit"] and changed["calls"] > 0
    assert changed["identity"] != cold["identity"]


@pytest.mark.parametrize("mode", ("axis", "file", "compact"))
def test_explicit_trend_path_wins_and_none_disables_inheritance(mode, tmp_path, monkeypatch):
    """Only the caller-selected directory receives Trend receipts when overridden."""
    explicit, inherited, disabled = (tmp_path / name for name in ("explicit", "raw", "disabled"))
    _invoke(mode, inherited, trend_cache_directory=explicit)
    assert list((explicit / "group-trend-alignment").glob("raw-*.json"))
    assert not (inherited / "group-trend-alignment").exists()
    monkeypatch.setattr(trend, "_last_description", None)
    _invoke(mode, disabled, trend_cache_directory=None)
    assert not (disabled / "group-trend-alignment").exists()


@pytest.mark.parametrize("mode", ("axis", "file", "compact"))
def test_explicit_none_skips_existing_trend_receipt(mode, tmp_path, monkeypatch):
    """Closing the Trend cache forces current geometry even when a valid file exists."""
    _invoke(mode, tmp_path)
    receipts = {path: path.read_bytes() for path in
                (tmp_path / "group-trend-alignment").glob("raw-*.json")}
    assert receipts
    original, calls = trend._trend_description, []

    def observed(*args, **kwargs):
        """Count core execution after dropping the process-local description."""
        calls.append(True)
        return original(*args, **kwargs)

    monkeypatch.setattr(trend, "_last_description", None)
    monkeypatch.setattr(trend, "_trend_description", observed)
    _invoke(mode, tmp_path, trend_cache_directory=None)
    assert calls and all(path.read_bytes() == payload for path, payload in receipts.items())


def test_no_local_persistence_does_not_write_trend(tmp_path, monkeypatch):
    """An ordinary nonpersistent API call never chooses the working directory."""
    monkeypatch.chdir(tmp_path)
    _run(_api(), _CachingOwner(_api()))
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("mode", ("file", "compact"))
def test_inherited_path_preserves_one_argument_owner(mode, tmp_path):
    """Third-party owners without the optional keyword keep their existing port."""
    owner = _FixtureOwner(_api())
    cold = _run(_api(), owner, **_options(mode, tmp_path))
    warm = _run(_api(), owner, **_options(mode, tmp_path))
    assert not cold["cache_hit"] and warm["cache_hit"]
    assert owner.events == ["revalidate", "prepare"] * 2


def test_owner_typeerror_is_not_retried_or_hidden(tmp_path):
    """A failure inside a keyword-capable owner propagates after exactly one call."""
    owner = _CachingOwner(_api())
    calls = []

    def broken(scope, *, trend_cache_directory=None):
        """Expose a genuine preparation defect after accepting the keyword."""
        calls.append(trend_cache_directory)
        raise TypeError("fixture owner preparation failed")

    owner.prepare_local_trend_inputs = broken
    with pytest.raises(TypeError, match="fixture owner preparation failed"):
        _run(_api(), owner, cache_path=tmp_path / "local.json")
    assert calls == [tmp_path]
