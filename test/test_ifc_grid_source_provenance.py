"""Check grid provenance against the user-designated, unchanged real IFC source."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from ..adapters import ifc_bonsai
from ..features.scene_contract import AuthoredGrid, AuthoredGridAxis


@pytest.fixture(scope="module")
def grid_source():
    """Read only original axes from the designated IFC, without furniture tessellation."""
    root = Path(__file__).resolve().parents[1]
    source = root / "outputs/full-rhino-ifc-2026-09-23/live-rhino-10500-furniture-groups.ifc"
    readback = root / "outputs/design/ifc_grid_readback/run_20261118T123350531727Z/readback.json"
    if not source.is_file() or not readback.is_file():
        pytest.skip("The designated real IFC and its retained readback are required.")
    expected = json.loads(readback.read_text(encoding="utf-8"))
    with source.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == expected["source"]["sha256"]
    module = ifc_bonsai._load_ifcopenshell()
    model = module.open(str(source))
    _, scale, _, _ = ifc_bonsai._native_length_unit(model)
    yield model, scale, module, expected
    with source.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == expected["source"]["sha256"]


def test_designated_grid_inventory_preserves_exact_source_and_roundtrip(grid_source):
    """All real declarations remain traceable without changing prior world-SI coordinates."""
    model, scale, module, expected = grid_source
    grids, axes, uncertainties = ifc_bonsai._native_grid_records(model, scale, module)
    assert not uncertainties
    assert len(grids) == 1 and len(axes) == 9
    grid = grids[0]
    declared = grid.provenance["declared_axes"]
    assert {family: len(rows) for family, rows in declared.items()} == {
        "UAxes": 3, "VAxes": 6, "WAxes": 0,
    }
    assert grid.provenance["placement_reliable"] is True
    assert len(grid.provenance["world_transform"]) == 4
    assert grid.axis_refs == tuple(expected["grids"][0]["axis_refs"])
    expected_axes = {axis["id"]: axis for axis in expected["axes"]}
    declarations = {row["axis_id"]: row for rows in declared.values() for row in rows}
    for axis in axes:
        original = expected_axes[axis.id]
        declaration = declarations[axis.id]
        assert declaration["extraction_status"] == "computed"
        assert declaration["source_id"] == axis.source_id == original["source_id"]
        assert declaration["list_identifier"] == axis.list_identifier == original["list"]
        assert declaration["curve_type"] == axis.provenance["curve_type"] == "IfcPolyline"
        assert declaration["curve_source_id"] == axis.provenance["curve_source_id"]
        assert axis.provenance["curve_extraction_method"] == "direct_ifc_polyline"
        assert axis.provenance["curve_coordinate_scale_to_m"] == scale == 0.001
        assert len(axis.curve_points) == 2
        for point, original_point in zip(axis.curve_points, original["world_points_m"], strict=True):
            assert point == pytest.approx(original_point, abs=1e-12)
        assert AuthoredGridAxis.from_dict(json.loads(json.dumps(axis.to_dict()))) == axis
    assert AuthoredGrid.from_dict(json.loads(json.dumps(grid.to_dict()))) == grid


def test_failed_real_axis_stays_in_declared_inventory(grid_source, monkeypatch):
    """A read failure keeps the original axis declaration while preserving valid references."""
    model, scale, module, _ = grid_source
    original_curve_points = ifc_bonsai._native_curve_points
    failed_axis = model.by_type("IfcGrid")[0].UAxes[0]
    failed_curve_id = failed_axis.AxisCurve.id()

    def fail_one_curve(curve, length_scale, ifc_module):
        """Inject an extraction failure for one actual curve without mutating the IFC."""
        if curve.id() == failed_curve_id:
            return (), {"failure_type": "injected_real_axis_read_failure"}
        return original_curve_points(curve, length_scale, ifc_module)

    monkeypatch.setattr(ifc_bonsai, "_native_curve_points", fail_one_curve)
    grids, axes, uncertainties = ifc_bonsai._native_grid_records(model, scale, module)
    grid = grids[0]
    assert len(axes) == len(grid.axis_refs) == 8
    assert sum(len(rows) for rows in grid.provenance["declared_axes"].values()) == 9
    failed = next(
        row for row in grid.provenance["declared_axes"]["UAxes"]
        if row["source_id"] == f"ifc-step:{failed_axis.id()}"
    )
    assert failed["extraction_status"] == "not_available"
    assert failed["axis_id"] not in grid.axis_refs
    assert failed["failure_details"]["failure_type"] == "injected_real_axis_read_failure"
    assert len(uncertainties) == 1
    assert uncertainties[0].code == "unsupported_grid_axis_curve"
    assert failed["source_id"] in uncertainties[0].source_refs
