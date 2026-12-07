"""Behavioral checks for the three-dimensional Body direction fallback."""

from math import cos, sin

import numpy as np
import pytest
from shapely.geometry import Polygon
from shapely.ops import triangulate

from adapters.ifc_local_trend_geometry import read_ifc_wall_fact


def _extruded(ring, height=5., holes=()):
    """Triangulate a closed polygonal wall with shared exact boundary vertices."""
    polygon = Polygon(ring, holes)
    points = [point for boundary in (ring, *holes) for point in boundary]
    vertices = [(*point, z) for z in (0., height) for point in points]
    lookup = {tuple(point): index for index, point in enumerate(points)}
    count, faces = len(points), []
    for triangle in triangulate(polygon):
        if polygon.covers(triangle):
            indices = tuple(lookup[tuple(point)] for point in list(triangle.exterior.coords)[:3])
            faces.extend((indices, tuple(index + count for index in indices)))
    offset = 0
    for boundary in (ring, *holes):
        for local in range(len(boundary)):
            index, nxt = offset + local, offset + (local + 1) % len(boundary)
            faces.extend(((index, nxt, nxt + count), (index, nxt + count, index + count)))
        offset += len(boundary)
    return vertices, faces


def _estimate(vertices, faces):
    """Exercise the public math helper without replacing its geometry decisions."""
    from adapters.ifc_wall_direction import estimate_surface_pca_axis
    return estimate_surface_pca_axis(vertices, faces, source_ref="actual-body")


def test_irregular_body_falls_back_after_strict_proof_and_labels_estimate():
    """A tapered wall receives a source-bound estimate rather than remaining axisless."""
    vertices, faces = _extruded(((0., 0.), (4., 0.), (4., .2), (0., .4)))
    fact = read_ifc_wall_fact({"wall_id": "wall", "mesh": {
        "vertices": vertices, "faces": faces, "source_ref": "actual-body"}})
    assert len(fact.carriers) == 1
    assert fact.carriers[0].kind == "estimated_surface_pca_wall_longitudinal_axis"
    assert fact.proof_identities == ("estimated_surface_pca_wall_longitudinal_axis",)
    assert fact.coverage["direction_estimation"]["status"] == "estimated"
    assert fact.coverage["direction_estimation"]["source_ref"] == "actual-body"
    assert fact.coverage["support_status"] == "not_available"
    assert abs(fact.carriers[0].tangent[0]) > .99


def test_short_tall_wall_uses_3d_thickness_normal_and_common_up():
    """The longitudinal direction stays horizontal when height exceeds length."""
    vertices, faces = _extruded(((0., 0.), (1., 0.), (1., .15), (.1, .15), (0., .1)), 6.)
    angle = .63
    rotation = np.array(((cos(angle), -sin(angle), 0.), (sin(angle), cos(angle), 0.), (0., 0., 1.)))
    vertices = np.asarray(vertices) @ rotation.T + (12345., -98765., 100.)
    axis, diagnostic = _estimate(vertices.tolist(), faces)
    assert axis is not None
    assert abs(np.dot(axis.tangent, (cos(angle), sin(angle)))) > .999
    assert diagnostic["eigenvalues_m2"][2] > diagnostic["eigenvalues_m2"][1]
    assert len(diagnostic["normal_3d"]) == 3
    assert diagnostic["surface_area_m2"] > 10.


def test_triangle_subdivision_winding_and_vertex_duplicates_do_not_bias_axis():
    """Continuous surface moments remain invariant under nonuniform tessellation."""
    vertices, faces = _extruded(((0., 0.), (4., 0.), (4., .2), (0., .4)))
    expected, diagnostic = _estimate(vertices, faces)
    refined, refined_faces = list(vertices), []
    for index, face in enumerate(faces):
        if index % 3:
            refined_faces.append(tuple(reversed(face)))
            continue
        center = len(refined)
        refined.append(tuple(np.asarray([vertices[item] for item in face]).mean(axis=0)))
        a, b, c = face
        refined_faces.extend(((a, b, center), (b, c, center), (c, a, center)))
    # Give each face its own vertex pool, as native surface tessellators may do.
    detached = [refined[index] for face in refined_faces for index in face]
    detached_faces = [tuple(range(index, index + 3)) for index in range(0, len(detached), 3)]
    result, observed = _estimate(detached, detached_faces)
    assert result is not None
    assert np.allclose(result.start, expected.start, atol=1e-12)
    assert np.allclose(result.end, expected.end, atol=1e-12)
    assert np.allclose(observed["eigenvalues_m2"], diagnostic["eigenvalues_m2"], atol=1e-12)
    assert observed["surface_area_m2"] == pytest.approx(diagnostic["surface_area_m2"])


def test_leaning_body_retains_three_dimensional_covariance():
    """A lean changes the 3D normal while common-up still determines the plan axis."""
    vertices, faces = _extruded(((0., 0.), (4., 0.), (4., .2), (0., .2)), 3.)
    angle = .2
    rotation = np.array(((1., 0., 0.), (0., cos(angle), -sin(angle)), (0., sin(angle), cos(angle))))
    axis, diagnostic = _estimate((np.asarray(vertices) @ rotation.T).tolist(), faces)
    assert axis is not None
    assert abs(axis.tangent[0]) == pytest.approx(1.)
    assert abs(diagnostic["normal_3d"][2]) == pytest.approx(sin(angle))
    assert abs(diagnostic["covariance_m2"][1][2]) > .1


def test_window_opening_keeps_closed_3d_body_and_global_longitudinal_direction():
    """A real through-hole need not make a thin wall's global direction unavailable."""
    vertices, faces = _extruded(((0., 0.), (5., 0.), (5., 3.), (0., 3.)), .2,
        holes=(((1., 1.), (2., 1.), (2., 2.), (1., 2.)),))
    vertices = [(x, thickness, z) for x, z, thickness in vertices]
    axis, diagnostic = _estimate(vertices, faces)
    assert axis is not None
    assert abs(axis.tangent[0]) == pytest.approx(1.)
    assert axis.length == pytest.approx(5.)
    assert diagnostic["surface_area_m2"] == pytest.approx(32.)


def test_horizontal_thin_solid_cannot_supply_a_wall_longitudinal_normal():
    """A thickness normal parallel to common up leaves the plan direction ambiguous."""
    axis, diagnostic = _estimate(*_extruded(((0., 0.), (4., 0.), (4., 3.), (0., 3.)), .1))
    assert axis is None
    assert diagnostic["reason"] == "body_normal_parallel_to_common_up"


@pytest.mark.parametrize("scale", (.001, 1., 1000.))
@pytest.mark.parametrize("width", (1., 1. + 1e-14))
def test_equal_or_numerically_tied_surface_variances_remain_ambiguous(scale, width):
    """A numerical eigenspace tie remains unavailable independently of source scale."""
    ring = ((0., 0.), (scale, 0.), (scale, scale * width), (0., scale * width))
    axis, diagnostic = _estimate(*_extruded(ring, 5. * scale))
    assert axis is None
    assert diagnostic["status"] == "not_available"
    assert diagnostic["reason"] == "ambiguous_body_thickness_normal"


def test_open_planar_surface_supplies_direction_without_a_solid_proof():
    """A zero-thickness vertical rectangle supplies its unique 3D surface normal."""
    vertices = ((0., 0., 0.), (4., 0., 0.), (4., 0., 3.), (0., 0., 3.))
    axis, diagnostic = _estimate(vertices, ((0, 1, 2), (0, 2, 3)))
    assert axis is not None
    assert axis.start == (0., 0.)
    assert axis.end == (4., 0.)
    assert diagnostic["eigenvalues_m2"] == pytest.approx((0., .75, 4. / 3.))
    assert diagnostic["surface_area_m2"] == pytest.approx(12.)
    assert diagnostic["status"] == "estimated"
    assert diagnostic["solid_proof"] is False


@pytest.mark.parametrize("unused", ((1e9, -2e9, 3e9), (float("nan"), 0., 0.)))
def test_unreferenced_vertices_do_not_change_surface_moments_or_carrier(unused):
    """Unused pool coordinates cannot alter a face-bound estimate or its finite extent."""
    vertices, faces = _extruded(((0., 0.), (4., 0.), (4., .2), (0., .4)))
    expected, original = _estimate(vertices, faces)
    axis, diagnostic = _estimate([*vertices, unused], faces)
    assert axis is not None
    assert axis.start == pytest.approx(expected.start)
    assert axis.end == pytest.approx(expected.end)
    assert diagnostic["eigenvalues_m2"] == pytest.approx(original["eigenvalues_m2"])
    assert diagnostic["surface_area_m2"] == pytest.approx(original["surface_area_m2"])
    assert diagnostic["ignored_vertex_count"] == 1


@pytest.mark.parametrize(("ring", "tangent"), (
    (((0., 0.), (4., 0.), (4., 2.), (0., 2.)), (1., 0.)),
    (((0., 0.), (4., 0.), (4., .2), (.2, .2), (.2, 4.), (0., 4.)), (2. ** -.5, -(2. ** -.5))),
))
def test_unique_surface_normal_needs_no_thinness_or_straightness_proof(ring, tangent):
    """A unique statistical direction remains an estimate even for a thick or bent Body."""
    axis, diagnostic = _estimate(*_extruded(ring))
    assert axis is not None
    assert abs(np.dot(axis.tangent, tangent)) == pytest.approx(1.)
    assert diagnostic["thickness_variance_ratio"] > .1
    assert diagnostic["status"] == "estimated"
    assert diagnostic["solid_proof"] is False


@pytest.mark.parametrize("fault", ("float_index", "bool_index", "out_of_range", "nonfinite", "degenerate", "duplicate", "empty_faces"))
def test_fallback_does_not_rescue_malformed_referenced_triangle_geometry(fault):
    """Direction estimation still rejects invalid referenced geometry without repairing it."""
    vertices, faces = _extruded(((0., 0.), (4., 0.), (4., .2), (0., .4)))
    if fault == "float_index":
        faces[0] = (0., 1, 2)
    elif fault == "bool_index":
        faces[0] = (False, 1, 2)
    elif fault == "out_of_range":
        faces[0] = (len(vertices), 1, 2)
    elif fault == "nonfinite":
        vertices[0] = (float("nan"), 0., 0.)
    elif fault == "degenerate":
        faces.append((0, 0, 0))
    elif fault == "duplicate":
        faces.append(faces[0])
    else:
        faces = []
    axis, diagnostic = _estimate(vertices, faces)
    assert axis is None
    assert diagnostic["status"] == "not_available"


def test_strict_rectangle_keeps_existing_proof_and_endpoints():
    """The new statistical branch does not replace a successfully proved prism."""
    vertices, faces = _extruded(((0., 0.), (4., 0.), (4., .5), (0., .5)))
    fact = read_ifc_wall_fact({"wall_id": "wall", "mesh": {
        "vertices": vertices, "faces": faces, "source_ref": "actual-body"}})
    assert fact.carriers[0].kind == "derived_prismatic_wall_longitudinal_axis"
    assert fact.carriers[0].start == (0., .25)
    assert fact.carriers[0].end == (4., .25)
