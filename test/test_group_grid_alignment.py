"""Exercise Frame relations only on the unchanged designated IFC and retained facts."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from shapely.geometry import shape

from ..adapters import ifc_bonsai
from ..features import group_grid_alignment, group_self_description
from ..features.field_core import FieldQuery, deserialize_field_result_envelope
from ..features.group_distance import GridDescriptor, GroupDistanceInput, GroupProjection, group_distance_input_fingerprints
from ..features.group_grid_alignment import calculate_group_grid_alignment, read_axis_position
from ..features.scene_contract import AnalysisPlane
from .test_ifc_grid_source_provenance import grid_source


@pytest.fixture(scope="module")
def retained_frame_inputs(grid_source):
    """Authenticate existing complete Body facts and same-source original PCA envelopes."""
    root = Path(__file__).resolve().parents[1]
    bundle_path = root.parent / ("order_analyzer_free_space_distance_bridge/outputs/design/"
                               "group_distance_ifc/run_v4_eight_neighbor/input_bundle.json")
    axis_path = root / "outputs/design/group_axis_field_hierarchy_ifc/replay_v2/envelopes.json"
    if not bundle_path.exists() or not axis_path.exists():
        pytest.skip("Authenticated retained designated-IFC Body/PCA inputs are required")
    for path, expected in ((bundle_path, "28e5304317ef52519d4c6d8c37ff17495032ec331f63e8333d7f15df72a1f93d"),
                           (axis_path, "de0434b947e562b0ed9f486fe134da118e5d25b81199582dc9374903336534c0")):
        with path.open("rb") as stream:
            assert hashlib.file_digest(stream, "sha256").hexdigest() == expected
    data = json.loads(bundle_path.read_text(encoding="utf-8"))
    bundle = GroupDistanceInput(**{**data, "grid": GridDescriptor(**data["grid"]),
        "query": FieldQuery(**data["query"]), "groups": tuple(GroupProjection(**row) for row in data["groups"])})
    assert dict(bundle.dependency_fingerprints) == group_distance_input_fingerprints(bundle)
    sources = tuple(deserialize_field_result_envelope(row)
                    for row in json.loads(axis_path.read_text(encoding="utf-8"))["envelopes"])
    plane = AnalysisPlane.from_dict({key: bundle.analysis_plane[key]
                                    for key in ("name", "identity", "revision", "origin", "basis")})
    model, scale, module, _ = grid_source
    grids, axes, uncertainties = ifc_bonsai._native_grid_records(model, scale, module)
    assert not uncertainties and len(grids) == 1
    assert {group.group_id for group in bundle.groups} == {source.target["id"] for source in sources}
    assert all(source.cache_identity["source_fingerprint"] ==
               "1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077" for source in sources)
    assert all(group.status == "available" for group in bundle.groups)
    return grids[0], axes, bundle, sources, plane


def _calculate(inputs, **changes):
    """Pass explicit complete-Body facts while preserving the retained analysis view."""
    grid, axes, bundle, sources, plane = inputs
    arguments = {"analysis_plane": plane, "origin_offset": bundle.origin_offset,
                 "group_completeness": {group.group_id: True for group in bundle.groups}}
    arguments.update(changes)
    return calculate_group_grid_alignment(grid, axes, bundle.groups, sources, **arguments)


def test_real_finite_cells_original_groups_and_area_accounting(retained_frame_inputs, monkeypatch):
    """Ten actual cells retain real boundaries, holes and complete original-group denominators."""
    def forbidden_pca(*args, **kwargs):
        """Fail if the Frame implementation tries to create another PCA."""
        raise AssertionError("Frame must reuse its original group axis")
    monkeypatch.setattr(group_self_description, "_covariance_axis", forbidden_pca)
    result = _calculate(retained_frame_inputs)
    assert result["reference"]["status"] == "computed"
    assert result["reference"]["source_relative_complete"]
    assert len(result["reference"]["axes"]) == 9
    assert len(result["reference"]["cells"]) == 10
    assert all(cell["status"] == "computed" and cell["area_m2"] == pytest.approx(30)
               for cell in result["reference"]["cells"])
    assert len(result["groups"]) == 37
    full_direction_count = 0
    for group_id, group in result["groups"].items():
        assert group["group_id"] == group_id
        assert len(group["channels"]) == 6
        body = shape(group["geometry"])
        area = group["channels"]["bay_overlap"]
        assert area["group_area_m2"] == pytest.approx(body.area)
        assert sum(entry["area_m2"] for entry in area["entries"]) + shape(area["unestablished_geometry"]).area == pytest.approx(body.area)
        assert sum(entry["group_share"] for entry in area["entries"]) == pytest.approx(area["coverage"])
        for channel in ("bay_overlap", "axis_position_u", "axis_position_v", "direction_coverage"):
            assert 0 <= group["channels"][channel]["coverage"] <= 1
        if group_id in {"ifc-group:1e5Vxu5lPKG9o2H5LeIr7N", "ifc-group:29vajDGprJ$h3$jUGpDYdd"}:
            # These actual footprints lie wholly inside admitted original cells.
            for channel in ("bay_overlap", "axis_position_u", "axis_position_v", "direction_coverage"):
                assert group["channels"][channel]["status"] == "computed"
                assert group["channels"][channel]["coverage"] == 1
                assert shape(group["channels"][channel]["unestablished_geometry"]).area == 0
            assert group["channels"]["direction_deviation"]["whole_group_mean_degrees"] is not None
        deviation = group["channels"]["direction_deviation"]
        if deviation["whole_group_mean_degrees"] is not None:
            full_direction_count += 1
            angle = deviation["axis"]["main_angle_degrees"] % 90
            expected = min(angle, 90 - angle)
            assert deviation["whole_group_mean_degrees"] == pytest.approx([expected, expected])
            if deviation["approximate"]:
                assert deviation["completed_rounds"] > 0
                assert deviation["evaluation_count"] <= result["integration_max_triangles"]
            else:
                assert deviation["termination_reason"] == "constant_field_direct_area_weight"
        for channel in ("axis_position_u", "axis_position_v"):
            for entry in group["channels"][channel]["entries"]:
                point = shape(entry["domain"]).representative_point()
                reading = read_axis_position(entry, tuple(point.coords[0]))
                assert reading["status"] == "computed"
                distances = [point.distance(shape(axis["geometry"])) for axis in entry["axes"]]
                assert [item["distance_m"] for item in reading["distances"]] == pytest.approx(distances)
                assert reading["ratio"] == pytest.approx(distances[0] / sum(distances))
    assert full_direction_count > 0
    json.dumps(result, allow_nan=False)


def test_small_budget_preserves_independent_real_readings(retained_frame_inputs):
    """An unfinished direction round leaves real geometry coverage and direct means intact."""
    baseline = _calculate(retained_frame_inputs)
    result = _calculate(retained_frame_inputs, integration_max_triangles=1)
    exhausted_count = direct_count = 0
    for group_id, group in result["groups"].items():
        prior = baseline["groups"][group_id]["channels"]
        channels = group["channels"]
        for channel in ("bay_overlap", "axis_position_u", "axis_position_v", "direction_coverage"):
            assert channels[channel] == prior[channel]
        deviation = channels["direction_deviation"]
        if prior["direction_deviation"]["approximate"]:
            # The retained Body domains need more than one triangle for a complete round.
            exhausted_count += 1
            assert deviation["status"] == "not_available"
            assert deviation["reason"] == "budget_cannot_complete_the_initial_whole_domain_round"
            assert deviation["completed_rounds"] == deviation["evaluation_count"] == 0
            assert deviation["covered_mean_degrees"] is None
            assert deviation["whole_group_mean_degrees"] is None
        else:
            direct_count += 1
            assert deviation["status"] == "computed"
            assert deviation["approximate"] is False
            assert deviation["covered_mean_degrees"] == prior["direction_deviation"]["covered_mean_degrees"]
            assert deviation["whole_group_mean_degrees"] == prior["direction_deviation"]["whole_group_mean_degrees"]
    assert exhausted_count > 0 and direct_count > 0


def test_missing_direction_preserves_real_area_and_position(retained_frame_inputs):
    """Missing PCA does not erase independent actual footprint/grid relationships."""
    grid, axes, bundle, _, plane = retained_frame_inputs
    result = calculate_group_grid_alignment(grid, axes, bundle.groups, (), analysis_plane=plane,
        group_completeness={group.group_id: True for group in bundle.groups})
    baseline = _calculate(retained_frame_inputs)
    for group_id, group in result["groups"].items():
        for channel in ("bay_overlap", "axis_position_u", "axis_position_v"):
            assert group["channels"][channel] == baseline["groups"][group_id]["channels"][channel]
        assert group["channels"]["direction_deviation"]["status"] == "not_available"
        assert group["channels"]["direction_coverage"]["coverage"] is None


def test_local_cell_admission_failure_keeps_area_distribution_partial(retained_frame_inputs, monkeypatch):
    """An unknown real cell retains known overlap without claiming complete bay shares."""
    baseline = _calculate(retained_frame_inputs)
    failed_cell_id = next(entry["cell_id"] for group in baseline["groups"].values()
                          for entry in group["channels"]["bay_overlap"]["entries"] if entry["area_m2"] > 0)
    original = group_grid_alignment._grid_reference

    def fail_actual_cell_admission(*args, **kwargs):
        """Inject only admission failure for one unchanged finite IFC cell."""
        reference, axes, cells = original(*args, **kwargs)
        for cell, _ in cells:
            if cell["cell_id"] == failed_cell_id:
                cell["status"] = "not_available"
                cell["reasons"] = ["injected_local_cell_admission_failure"]
        return reference, axes, cells

    monkeypatch.setattr(group_grid_alignment, "_grid_reference", fail_actual_cell_admission)
    result = _calculate(retained_frame_inputs)
    assert result["reference"]["source_relative_complete"]
    affected_count = 0
    for group_id, group in result["groups"].items():
        area = group["channels"]["bay_overlap"]
        prior = baseline["groups"][group_id]["channels"]["bay_overlap"]
        prior_entries = [entry for entry in prior["entries"] if entry["cell_id"] == failed_cell_id]
        positive_area = sum(entry["area_m2"] for entry in prior_entries)
        if positive_area == 0:
            assert area["status"] == prior["status"]
            assert area["maximum_bay_share"] == prior["maximum_bay_share"]
            continue
        affected_count += 1
        assert area["status"] == "partial"
        assert "local_cell_admission_is_incomplete" in area["reason"]
        assert area["group_area_m2"] == prior["group_area_m2"]
        assert area["known_geometry_area_m2"] == prior["known_geometry_area_m2"]
        assert area["coverage"] == pytest.approx(prior["coverage"] - positive_area / prior["group_area_m2"])
        assert area["coverage_complete"] is False
        assert area["maximum_bay_share"] is None
        candidate = next(entry for entry in area["candidate_intersections"] if entry["cell_id"] == failed_cell_id)
        assert candidate["area_m2"] == positive_area
        assert candidate["group_share"] == positive_area / prior["group_area_m2"]
        assert candidate["reasons"] == ["injected_local_cell_admission_failure"]
    assert affected_count > 0


def test_read_failure_and_unknown_body_do_not_fabricate_complete_readings(retained_frame_inputs, grid_source, monkeypatch):
    """A failed actual source axis and undeclared Body completeness retain honest unknowns."""
    _, _, bundle, sources, plane = retained_frame_inputs
    model, scale, module, _ = grid_source
    original = ifc_bonsai._native_curve_points
    failed_id = model.by_type("IfcGrid")[0].UAxes[0].AxisCurve.id()
    def fail_actual_curve(curve, length_scale, ifc_module):
        """Inject only a read failure, without creating or changing scene geometry."""
        return ((), {"failure_type": "injected_frame_read_failure"}) if curve.id() == failed_id else original(curve, length_scale, ifc_module)
    monkeypatch.setattr(ifc_bonsai, "_native_curve_points", fail_actual_curve)
    grids, axes, _ = ifc_bonsai._native_grid_records(model, scale, module)
    result = calculate_group_grid_alignment(grids[0], axes, bundle.groups, sources, analysis_plane=plane,
        group_completeness={group.group_id: True for group in bundle.groups})
    assert result["reference"]["source_relative_complete"] is False
    assert result["reference"]["cells"]
    assert all(cell["status"] == "not_available" for cell in result["reference"]["cells"])
    for group in result["groups"].values():
        area = group["channels"]["bay_overlap"]
        assert area["group_area_m2"] > 0 and area["coverage"] is None
        assert area["known_geometry_area_m2"] > 0
        assert group["channels"]["direction_deviation"]["whole_group_mean_degrees"] is None
        assert group["channels"]["direction_coverage"]["coverage"] is None
    unknown_body = _calculate(retained_frame_inputs, group_completeness={})
    assert all(group["channels"]["bay_overlap"]["group_area_m2"] is None
               and group["channels"]["bay_overlap"]["coverage"] is None
               and group["channels"]["direction_deviation"]["whole_group_mean_degrees"] is None
               for group in unknown_body["groups"].values())
