"""Keep ordinary IFC Body walls on the public evidence-package and cache path."""

from dataclasses import replace

import pytest
from shapely.geometry import Polygon, box, shape as shape_geometry

from ..adapters.ifc_local_trend_geometry import prepare_wall_support_roster
from ..features.field_core import FieldResultStatus
from .test_group_local_trend_evidence_package import _FixtureOwner, _api, _rows, _run
from .test_ifc_wall_surface_pca import _extruded


def _body_wall(inputs, shape):
    """Measure a native-axis-free wall against the fixture's actual confirmed domain."""
    scope = inputs.scope
    left, bottom, right, _ = shape_geometry(scope.scope_polygon).bounds
    start, end = left + (right - left) / 4, left + 3 * (right - left) / 4
    plane = scope.metric_scene.context.analysis_plane.to_dict()
    height, thickness = 4.5, .2
    if shape == "window":
        # A through-opening removes material at the cut while the header and sill
        # still provide full-height Body contact along the domain boundary.
        ring = ((start, 0.), (end, 0.), (end, height), (start, height))
        hole = ((start + 1., 1.), (end - 1., 1.),
                (end - 1., 3.), (start + 1., 3.))
        source, faces = _extruded(ring, thickness, holes=(hole,))
        vertices = [(x, bottom - depth, z) for x, z, depth in source]
        footprint = box(start, bottom - thickness, end, bottom)
    else:
        # A symmetric concavity changes the actual Body without changing its
        # longitudinal direction; neither convexity nor axis/material overlap
        # should be required for boundary support and related height.
        middle = (start + end) / 2
        ring = ((start, bottom), (end, bottom), (end, bottom - thickness),
                (middle + 1., bottom - thickness), (middle, bottom - .1),
                (middle - 1., bottom - thickness), (start, bottom - thickness))
        vertices, faces = _extruded(ring, height)
        footprint = Polygon(ring)
    record = {
        "wall_id": "north_wall", "analysis_plane": plane,
        "body_projection": {"source_ref": "fixture-wall-projection", "geometry": footprint},
        "physical_section": {"source_ref": "empty-fixture-cut", "geometry": Polygon()},
        "mesh": {"vertices": vertices, "faces": faces, "source_ref": "mesh_wall",
                 "body_projection_ref": "fixture-wall-projection", "units": "m",
                 "analysis_plane": plane},
        "coverage": {"scope_content_fingerprint": scope.content_fingerprint},
    }
    wall, = prepare_wall_support_roster((record,), domain=scope.scope_polygon,
                                       domain_ref=scope.analysis_domain.id)
    return wall


def _attach_body_wall(owner, shape, *, legacy_policy=None):
    """Use the actual wall adapter output as the current owner's package input."""
    def prepare(inputs):
        """Retain every produced wall field and only vary the recorded legacy policy."""
        wall = _body_wall(inputs, shape)
        if legacy_policy is not None:
            coverage = dict(wall.coverage)
            if legacy_policy == "unversioned":
                coverage.pop("wall_geometry_policy")
            else:
                coverage["wall_geometry_policy"] = legacy_policy
            wall = replace(wall, coverage=coverage)
        return replace(inputs, walls=(wall,))

    owner.adjust = prepare


@pytest.mark.parametrize("shape", ("window", "concave"))
def test_body_wall_reaches_public_package_positive_weights_and_warm_cache(shape, monkeypatch, tmp_path):
    """A real Body fallback must survive preparation, publication and cache reuse."""
    api = _api()
    owner = _FixtureOwner(api)
    _attach_body_wall(owner, shape)
    cache = tmp_path / "body-package.json"
    cold = _run(api, owner, cache_path=cache)
    wall, = cold["current_inputs"].walls
    assert wall.coverage["support_status"] == "computed"
    assert wall.coverage["scope_status"] == "admitted"
    assert wall.height_m == pytest.approx(4.5)
    assert wall.carriers[0].kind == "estimated_surface_pca_wall_longitudinal_axis"
    assert wall.coverage["wall_geometry_policy"] == "related_body_longitudinal_projection_surface_up/2"
    expected = shape_geometry(cold["scope"].scope_polygon).bounds
    assert wall.supported_length_m == pytest.approx((expected[2] - expected[0]) / 2)
    rows = _rows(cold["raw_output"])
    for identity in cold["scope"].admitted_group_ids:
        relation = rows["furniture_group", identity, api.group_wall_channel("north_wall", "diagnostics")].observation
        assert relation["budget"]["value"] > 0
        assert relation["contribution"]["denominator"]["value"] > 0
        for mode in ("A", "B"):
            assert rows["furniture_group", identity, "wall_" + mode].status is FieldResultStatus.COMPUTED
            assert rows["furniture_group", identity, "combined_" + mode].status is FieldResultStatus.COMPUTED

    def unexpected_kernel(*args, **kwargs):
        """Prove a warm request consumes its validated publication without recalculation."""
        pytest.fail("Warm wall publication unexpectedly recalculated the numerical kernel")

    monkeypatch.setattr(api, "calculate_local_trend_adaptation", unexpected_kernel)
    warm = _run(api, owner, cache_path=cache)
    assert warm["cache_hit"]
    assert warm["raw_output"] == cold["raw_output"]


@pytest.mark.parametrize("legacy_policy", ("unversioned", "related_body_longitudinal_projection_surface_up/1"))
def test_wall_geometry_policy_invalidates_public_package_cache_with_equal_geometry(tmp_path, legacy_policy):
    """The durable Body policy invalidates old receipts even when scalar facts agree."""
    api = _api()
    owner = _FixtureOwner(api)
    cache = tmp_path / "wall-policy.json"
    _attach_body_wall(owner, "window", legacy_policy=legacy_policy)
    legacy = _run(api, owner, cache_path=cache)
    _attach_body_wall(owner, "window")
    current = _run(api, owner, cache_path=cache)
    assert not current["cache_hit"]
    assert current["cache_key"] != legacy["cache_key"]
    assert current["current_inputs"].walls[0].height_m == legacy["current_inputs"].walls[0].height_m
    assert current["current_inputs"].walls[0].support_intervals == legacy["current_inputs"].walls[0].support_intervals
    assert _run(api, owner, cache_path=cache)["cache_hit"]
