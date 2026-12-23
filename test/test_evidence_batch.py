"""Prove the batch gate precedes every cache lookup and package startup."""
from types import SimpleNamespace
import pytest

from ..features.evidence_preflight import CheckItem, PACKAGES, REQUIRED, build_report
from ..features.evidence_batch import run_evidence_batch


def _inputs(level="green"):
    """Create an observed model, distinct from the list displayed by the UI."""
    rows = [CheckItem(key, "green", "verified", jobs) for key, jobs in REQUIRED.items()]
    rows.append(CheckItem("grid_axes", level, "last finding", ("scene_grid",)))
    return SimpleNamespace(report=build_report(rows, source_sha256="a", scope_ref="scope"),
                           is_current=lambda: True, selection="Body")


@pytest.mark.parametrize("failure", ("red", "incomplete", "unregistered", "missing", "stale"))
def test_no_early_producer_or_cache_read(failure):
    """Even a fault in the last registered consumer must block the first lookup."""
    reads = []
    inputs = _inputs("red" if failure == "red" else "green")
    jobs = {name: lambda snapshot, parents: reads.append(snapshot) for name in PACKAGES}
    if failure == "missing":
        del jobs["scene_grid"]
    elif failure == "unregistered":
        jobs["future"] = jobs["grid"]
    elif failure == "stale":
        inputs.is_current = lambda: False
    elif failure == "incomplete":
        inputs.report = build_report([])
    result = run_evidence_batch(lambda: inputs, jobs)
    assert result.status == "blocked" and not result.report.can_run
    assert not reads and not result.outputs


@pytest.mark.parametrize("level", ("green", "yellow"))
def test_exact_dependencies_and_original_pass_through(level):
    """Forward this batch's real upstream objects and the prepared member choice."""
    receipts = {}

    def job(name):
        """Create a producer that remembers its own returned object."""
        def execute(snapshot, parents):
            """Require the same checked inputs at every handoff."""
            assert snapshot.selection == "Body"
            if name == "scene_grid":
                assert parents["grid"] is receipts["grid"]
            if name in ("isovist", "path_distance"):
                assert parents["free_space"] is receipts["free_space"]
            receipts[name] = object()
            return receipts[name]
        return execute

    result = run_evidence_batch(lambda: _inputs(level), {name: job(name) for name in PACKAGES})
    assert result.status == "completed" and set(result.outputs) == set(PACKAGES)


@pytest.mark.parametrize("failure", ("changed", "error", "missing_output"))
def test_stop_mid_batch_without_publishing_partial_results(failure):
    """Reject outputs when the source changes or the first producer fails."""
    inputs = _inputs()
    calls = []

    def producer(snapshot, parents):
        """Simulate a model replacement or upstream failure."""
        calls.append(snapshot)
        if failure == "error":
            raise ValueError("bad support")
        if failure == "changed":
            snapshot.is_current = lambda: False
            return object()
        return None

    result = run_evidence_batch(lambda: inputs, dict.fromkeys(PACKAGES, producer))
    assert result.status == "failed" and not result.outputs and result.error
    assert len(calls) == 1
