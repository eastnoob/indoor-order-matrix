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


@pytest.mark.parametrize("ring", (
    ((0., 0.), (1., 0.), (1., 1.), (0., 1.)),
    ((0., 0.), (4., 0.), (4., .2), (.2, .2), (.2, 4.), (0., 4.)),
))
def test_square_or_balanced_bent_body_does_not_claim_a_unique_direction(ring):
    """Ambiguous solid shapes retain an explicit geometric applicability refusal."""
    axis, diagnostic = _estimate(*_extruded(ring))
    assert axis is None
    assert diagnostic["status"] == "not_available"
    assert diagnostic["reason"] == "ambiguous_body_thickness_normal"


@pytest.mark.parametrize("fault", ("float_index", "bool_index", "nonfinite", "degenerate", "duplicate", "open", "unused"))
def test_fallback_does_not_rescue_malformed_or_incomplete_triangle_mesh(fault):
    """A statistical estimate cannot bypass the supplied Body mesh contract."""
    vertices, faces = _extruded(((0., 0.), (4., 0.), (4., .2), (0., .4)))
    if fault == "float_index":
        faces[0] = (0., 1, 2)
    elif fault == "bool_index":
        faces[0] = (False, 1, 2)
    elif fault == "nonfinite":
        vertices[0] = (float("nan"), 0., 0.)
    elif fault == "degenerate":
        faces.append((0, 0, 0))
    elif fault == "duplicate":
        faces.append(faces[0])
    elif fault == "open":
        faces.pop()
    else:
        vertices.append((100., 100., 100.))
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
