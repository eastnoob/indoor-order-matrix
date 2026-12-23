"""Exercise the batch gate with a confirmed IFC room and real package wrappers."""

from dataclasses import replace
from unittest.mock import Mock

from ..adapters import ifc_evidence_jobs as jobs
from ..adapters.ifc_evidence_preflight import run_ifc_batch
from .test_ifc_evidence_jobs import _confirm, _write_room
from .test_isovist_scene import model


def test_axis_processing_failure_stops_remaining_jobs(tmp_path, model, monkeypatch):
    """A failed processing receipt must stop the batch even with valid raw Axis data."""
    source = tmp_path / "room.ifc"
    _write_room(model, source)
    processor = jobs.repetition.build_group_axis_repetition_processor()
    failure = Mock(side_effect=ValueError("axis repetition failed"))
    # The package catches processor exceptions and returns a typed error receipt.
    # Keep that path intact to exercise the batch's handling of returned errors.
    monkeypatch.setattr(jobs.repetition, "build_group_axis_repetition_processor",
                        lambda: replace(processor, function=failure))
    grid = Mock(wraps=jobs.grid.run_group_grid_alignment_package)
    monkeypatch.setattr(jobs.grid, "run_group_grid_alignment_package", grid)

    result = run_ifc_batch(source, intended_domain=_confirm(source),
                           cache_directory=tmp_path / "cache", spacing_m=1.0)

    failure.assert_called_once()
    assert result.status == "failed" and "axis" in result.error.lower()
    assert not result.outputs
    grid.assert_not_called()


def test_distance_processing_failure_stops_batch_before_form(tmp_path, model, monkeypatch):
    """A valid raw distance can still carry a failed processed port."""
    from ..features import group_distance_processing as processors

    source = tmp_path / "room.ifc"
    _write_room(model, source)
    processor = processors.build_group_mean_distance_processor()
    failure = Mock(side_effect=ValueError("group mean failed"))
    monkeypatch.setattr(processors, "build_group_mean_distance_processor",
                        lambda: replace(processor, function=failure))
    form = Mock(wraps=jobs.form.run_group_form_scale_package)
    monkeypatch.setattr(jobs.form, "run_group_form_scale_package", form)
    result = run_ifc_batch(source, intended_domain=_confirm(source),
                           cache_directory=tmp_path / "cache", spacing_m=1.0)

    assert failure.called
    assert result.status == "failed" and "euclidean_distance" in result.error
    assert not result.outputs
    form.assert_not_called()
