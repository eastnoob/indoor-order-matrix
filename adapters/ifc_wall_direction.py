"""Source-bound three-dimensional surface PCA estimates for straight wall direction."""

from math import isfinite
from numbers import Real

import numpy as np

if __package__ == "adapters":
    from features.group_local_trend_wall_geometry import AnalyticLineCarrier
else:
    from ..features.group_local_trend_wall_geometry import AnalyticLineCarrier


METHOD = "triangle_surface_area_weighted_3d_pca/2"
ESTIMATED_KIND = "estimated_surface_pca_wall_longitudinal_axis"


def _direction_triangles(vertices, faces):
    """Validate the referenced triangle surface without requiring a closed solid."""
    if (len(vertices) < 3 or not len(faces)
            or any(len(face) != 3 or any(type(i) is not int or i < 0 or i >= len(vertices)
                                        for i in face) for face in faces)):
        return "invalid_triangle_mesh"
    referenced = {i for face in faces for i in face}
    if any(len(vertices[i]) != 3 or any(not isinstance(x, Real) or isinstance(x, bool)
                                      or not isfinite(x) for x in vertices[i]) for i in referenced):
        return "invalid_triangle_mesh"
    # Native tessellation may duplicate vertices at face seams. Only exactly
    # identical coordinates share a face identity; no source point moves.
    identities = {}
    indices = {i: identities.setdefault(tuple(vertices[i]), len(identities)) for i in sorted(referenced)}
    triangles = set()
    for face in faces:
        triangle = tuple(indices[i] for i in face)
        key = tuple(sorted(triangle))
        if len(set(triangle)) != 3 or key in triangles:
            return "duplicate_or_degenerate_triangle"
        triangles.add(key)
    return None


def estimate_surface_pca_axis(vertices, faces, *, source_ref):
    """Estimate a finite plan axis from full 3D surface moments and known common up.

    Inputs must already be expressed in the common metric analysis frame. The
    smallest covariance eigenvector is a best-fit thickness normal, not an IFC
    Axis or a proof of straightness, closure or physical wall support. Only a
    numerically unique surface normal and a nonzero common-up cross product are
    required; physical support, height and scoring remain separate callers.
    """
    diagnostic = {"method": METHOD, "status": "not_available", "source_ref": source_ref,
                  "qualification_policy": "finite_referenced_surface_unique_normal_common_up/1",
                  "solid_proof": False,
                  "interpretation": "global_body_direction_estimate_not_authored_axis_or_straightness_proof"}
    reason = _direction_triangles(vertices, faces)
    if reason or not isinstance(source_ref, str) or not source_ref:
        return None, {**diagnostic, "reason": reason or "missing_body_source_ref"}
    # A Body vertex pool may contain unrelated or unused coordinates. Both the
    # surface moments and the finite carrier belong only to referenced geometry.
    referenced = sorted({i for face in faces for i in face})
    remap = {index: offset for offset, index in enumerate(referenced)}
    points = np.asarray([vertices[index] for index in referenced], dtype=float)
    triangle_indices = np.asarray([[remap[index] for index in face] for face in faces], dtype=int)
    diagnostic.update(referenced_vertex_count=len(referenced), ignored_vertex_count=len(vertices) - len(referenced))
    # Normalize before areas/moments to avoid scale overflow and cancellation
    # from large world offsets; the returned diagnostics are converted to SI.
    origin = points.min(axis=0)
    scale = float(np.max(points.max(axis=0) - origin))
    if not isfinite(scale) or scale <= 0:
        return None, {**diagnostic, "reason": "degenerate_body_extent"}
    normalized = (points - origin) / scale
    triangles = normalized[triangle_indices]
    areas = np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0],
                                    triangles[:, 2] - triangles[:, 0]), axis=1) / 2
    if not np.all(np.isfinite(areas)) or np.any(areas <= 0):
        return None, {**diagnostic, "reason": "degenerate_triangle_area"}
    weights = areas / areas.sum()
    centers = triangles.mean(axis=1)
    centroid = np.einsum("n,ni->i", weights, centers)
    centered = triangles - centroid
    sums = centered.sum(axis=1)
    # Integrate each uniform triangle analytically: E[b_i^2]=1/6 and
    # E[b_i b_j]=1/12. Sampling vertices would bias uneven tessellations.
    covariance = (np.einsum("n,nki,nkj->ij", weights, centered, centered)
                  + np.einsum("n,ni,nj->ij", weights, sums, sums)) / 12
    values, vectors = np.linalg.eigh(covariance)
    tolerance = 128 * np.finfo(float).eps * float(values[-1])
    if not np.all(np.isfinite(values)) or values[-1] <= 0 or values[0] < -tolerance:
        return None, {**diagnostic, "reason": "invalid_surface_covariance"}
    # Surface covariance is positive semidefinite. Roundoff near zero is not
    # missing thickness: a planar wall can have a perfectly unique normal.
    values = np.maximum(values, 0.)
    ratio = float(values[0] / values[1]) if values[1] > 0 else None
    gap = float(values[1] - values[0])
    diagnostic.update(covariance_m2=(covariance * scale ** 2).tolist(),
        eigenvalues_m2=(values * scale ** 2).tolist(), thickness_variance_ratio=ratio,
        eigenvalue_tolerance_m2=tolerance * scale ** 2, normal_eigengap_m2=gap * scale ** 2,
        surface_centroid_m=(origin + scale * centroid).tolist(),
        surface_area_m2=float(areas.sum() * scale ** 2), triangle_count=len(faces))
    if gap <= tolerance:
        return None, {**diagnostic, "reason": "ambiguous_body_thickness_normal"}
    normal = vectors[:, 0]
    normal *= 1 if normal[np.argmax(np.abs(normal))] > 0 else -1
    # Common up is z in the supplied frame. Crossing a full 3D thickness
    # normal avoids selecting wall height as the longest principal component.
    tangent = np.cross((0., 0., 1.), normal)
    magnitude = float(np.linalg.norm(tangent))
    if magnitude <= np.sqrt(128 * np.finfo(float).eps):
        return None, {**diagnostic, "normal_3d": normal.tolist(), "reason": "body_normal_parallel_to_common_up"}
    tangent /= magnitude
    tangent *= 1 if tangent[np.argmax(np.abs(tangent))] > 0 else -1
    transverse = np.cross((0., 0., 1.), tangent)
    stations, offsets = normalized @ tangent, normalized @ transverse
    start, end = float(stations.min()), float(stations.max())
    half_width_center = float((offsets.min() + offsets.max()) / 2)
    endpoints = [origin + scale * (station * tangent + half_width_center * transverse)
                 for station in (start, end)]
    xy = sorted(tuple(float(value) for value in point[:2]) for point in endpoints)
    if xy[0] == xy[1]:
        return None, {**diagnostic, "reason": "degenerate_longitudinal_extent"}
    carrier = AnalyticLineCarrier(*xy, source_ref, kind=ESTIMATED_KIND)
    diagnostic.update(status="estimated", normal_3d=normal.tolist(),
        tangent_3d=tangent.tolist(), thickness_rms_m=float(np.sqrt(values[0]) * scale),
        longitudinal_extent_m=carrier.length,
        transverse_extent_m=float(np.ptp(offsets) * scale),
        extent_policy="finite_source_vertex_stations_transverse_midrange")
    return carrier, diagnostic
