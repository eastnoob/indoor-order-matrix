"""Verify actual-model Body proof refusal and representation conversion bounds."""

from copy import deepcopy

import numpy as np
import pytest

from ..scripts.design.group_level.group_local_trend_body_proof import indexed_body_mesh, mesh_digest, prove_body_geometry
from ..scripts.design.group_level.group_local_trend_saved import body_mesh_digest


def _case():
    """Make a nonidentity source placement and actual binary32 evaluated transport."""
    points = np.asarray([[.123456789, 0., 0.], [1., 0., 0.], [0., 1., .345678901]])
    faces = np.asarray([[0, 1, 2], [2, 1, 0]])
    matrix = np.asarray([[1., 0., 0., 24.123456789], [0., 1., 0., -8.25],
                         [0., 0., 1., .3456789], [0., 0., 0., 1.]])
    local32 = points.astype(np.float32).astype(float)
    native32 = matrix.astype(np.float32)
    world = (local32.astype(np.float32) @ native32[:3, :3].T + native32[:3, 3]).astype(float)
    mesh = {"vertices": world.tolist(), "triangles": faces.tolist(), "units": "m",
            "transform_applied": True, "world_transform": matrix.tolist(), "blender_world_to_m": 1.}
    return points, faces, matrix, local32, mesh


def test_body_proof_preserves_triangle_multiplicity_and_allows_ordering():
    """Face and vertex ordering cannot change original geometric multiplicity."""
    points, faces, matrix, local, mesh = _case()
    mesh["vertices"] = list(reversed(mesh["vertices"]))
    mesh["triangles"] = [[2 - index for index in face] for face in reversed(mesh["triangles"])]
    result = prove_body_geometry(points, faces, matrix, mesh, live_local_m=local, live_triangles=faces)
    assert result["native_triangles"] == result["live_triangles"] == 2
    assert result["maximum_world_coordinate_error_m"] <= result["binary32_error_bound_m"]


def test_body_proof_rejects_welded_away_or_changed_source_faces():
    """A complete original cannot be replaced by a partial kernel or edited mesh."""
    points, faces, matrix, local, mesh = _case()
    partial = deepcopy(mesh)
    partial["triangles"] = partial["triangles"][:1]
    with pytest.raises(ValueError, match="multiplicity"):
        prove_body_geometry(points, faces, matrix, partial)
    changed = local.copy()
    changed[0, 0] += 1e-6
    with pytest.raises(ValueError, match="every native"):
        prove_body_geometry(points, faces, matrix, mesh, live_local_m=changed, live_triangles=faces)


def test_body_proof_rejects_world_translation_and_units():
    """A valid local mesh cannot hide an incorrect coordinate handoff."""
    points, faces, matrix, local, mesh = _case()
    wrong = deepcopy(mesh)
    wrong["vertices"] = [[x + .01, y, z] for x, y, z in wrong["vertices"]]
    with pytest.raises(ValueError, match="world geometry"):
        prove_body_geometry(points, faces, matrix, wrong)
    mesh["units"] = "mm"
    with pytest.raises(ValueError, match="world metres"):
        prove_body_geometry(points, faces, matrix, mesh)


def test_native_host_mesh_digest_matches_strict_saved_reader():
    """Lightweight native host bytes must bind exactly the existing strict reader."""
    _, _, _, _, mesh = _case()
    expected = body_mesh_digest(vertices=mesh["vertices"], triangles=mesh["triangles"], units="m",
        world_transform=mesh["world_transform"], blender_world_to_m=1., transform_applied=True)
    assert mesh_digest(mesh) == expected


def test_intended_domain_requires_same_metre_plane_but_fresh_camera_identity():
    """Identical polygon coordinates cannot authorize a translated or rotated frame."""
    from ..features.scene_contract import AnalysisPlane
    from ..scripts.design.group_level.group_local_trend_real_worker import validate_intended_plane

    basis = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    recorded = AnalysisPlane(name="Analysis plane", origin=(0, 0, 4.6), basis=basis, identity="old-camera", revision=1)
    current = AnalysisPlane(name="Analysis plane", origin=(0, 0, 4.6), basis=basis, identity="fresh-camera", revision=1)
    result = validate_intended_plane({"analysis_plane": recorded.to_dict()}, current)
    assert result["origin_and_basis_equal"] is True
    assert result["identity_reused"] is False
    shifted = AnalysisPlane(name="Analysis plane", origin=(1, 0, 4.6), basis=basis, identity="fresh-camera", revision=1)
    with pytest.raises(ValueError, match="plane geometry differ"):
        validate_intended_plane({"analysis_plane": recorded.to_dict()}, shifted)
    rotated = AnalysisPlane(name="Analysis plane", origin=(0, 0, 4.6),
        basis=((0, 1, 0), (-1, 0, 0), (0, 0, 1)), identity="fresh-camera", revision=1)
    with pytest.raises(ValueError, match="plane geometry differ"):
        validate_intended_plane({"analysis_plane": recorded.to_dict()}, rotated)


def test_exact_alias_indexing_preserves_degenerate_faces_without_repeated_indices():
    """All degenerate source instances survive with unchanged coordinates and area."""
    points = np.asarray([[0, 0, 0], [0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 0]])
    faces = np.asarray([[0, 1, 2], [0, 3, 2], [4, 3, 2], [0, 1, 4], [0, 1, 2]])
    vertices, indexed, audit = indexed_body_mesh(points, faces)
    assert all(len(set(face)) == 3 for face in indexed)
    assert np.array_equal(vertices[indexed], points[faces])
    assert audit["face_instances_removed"] == 0
    assert audit["degenerate_faces_with_distinct_corner_aliases"] == 3
    assert indexed[1].tolist() == indexed[2].tolist()
    area = np.linalg.norm(np.cross(vertices[indexed[:, 1]] - vertices[indexed[:, 0]],
        vertices[indexed[:, 2]] - vertices[indexed[:, 0]]), axis=1)
    assert (area == 0).tolist() == [True, False, False, True, True]
