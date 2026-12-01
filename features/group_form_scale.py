"""Reproducible Analysis substitute form comparison and independent proxy extents.

Meshes supplied here are already in one common coordinate frame. Placements are
never reapplied. Shape samples the selected source triangle surfaces, retaining
positive overlapping and internal faces. H/L/W use all referenced substitute
vertices supplied by the source reader, including vertices retained from removed
exact-zero source faces. The reader excludes unused coordinate-pool points.
Neither quantity describes a solid union or the original detailed object; these
descriptions do not classify architectural quality.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
import hashlib
import itertools
import json
import math
from types import MappingProxyType
from typing import Mapping

import numpy as np
import scipy
from scipy.optimize import linear_sum_assignment, linprog
from scipy.optimize._highspy import _core as _highs_core
from scipy.sparse import lil_matrix
from scipy.spatial.distance import cdist

from features.scene_contract import AuthoredGroup, MeshGeometry3D


FORM_SCALE = "group-form-scale.member-form-emd/v2"
HEIGHT_SCALE = "group-form-scale.analysis-substitute-height/v2"
EXTENT_SCALE = "group-form-scale.analysis-substitute-horizontal-extents/v2"
RATIO_SCALE = "group-form-scale.directed-dimension-ratio/v1"
SPREAD_SCALE = "group-form-scale.analysis-source-sample-rms-spread/v2"
SAMPLER = "analysis-source-triangle-area-uniform/v2"
ALGORITHM = "analysis-source-surface-member-emd/v2"
COMPOSITION_METHOD = "nominal-type-effective-variant-multiset/v3"
DIMENSION_METHOD = "analysis-substitute-up-min-area-extents/v2"
OVERLAP_POLICY = "source-surfaces-retain-overlap/v1"
# SciPy bundles a different HiGHS than standalone highspy in the locked environment.
# Record the solver actually invoked by linprog rather than that unrelated package.
_HIGHS_VERSION = ".".join(str(getattr(_highs_core, f"HIGHS_VERSION_{part}"))
                          for part in ("MAJOR", "MINOR", "PATCH"))
_SI_FACTORS = {
    "am": 1e-18, "fm": 1e-15, "pm": 1e-12, "nm": 1e-9,
    "um": 1e-6, "mm": 1e-3, "cm": 1e-2, "dm": 1e-1, "m": 1.,
    "dam": 1e1, "hm": 1e2, "km": 1e3, "Mm": 1e6, "Gm": 1e9,
    "Tm": 1e12, "Pm": 1e15, "Em": 1e18, "in": .0254, "ft": .3048,
}


@dataclass(frozen=True)
class FormScaleRecipe:
    """Required reproducible controls; tolerances are numerical, not form thresholds.

    SciPy HiGHS supports feasibility tolerances >=1e-10. Smaller requested
    transport tolerances are rejected instead of silently using backend defaults.
    Point assignment has fixed finite termination; its tolerance validates output.
    """

    sample_count: int
    yaw_steps: int
    sampling_seed: int
    point_validation_tolerance: float
    transport_tolerance: float
    transport_max_iterations: int
    rectangle_area_relative_tolerance: float
    dimension_tolerance_m: float

    def __post_init__(self) -> None:
        """Reject incomplete, nonfinite and unsupported backend execution controls."""
        for name, minimum in (("sample_count", 2), ("yaw_steps", 1),
                              ("sampling_seed", 0), ("transport_max_iterations", 1)):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
                raise ValueError(f"{name} must be an integer >= {minimum}")
        for name in ("point_validation_tolerance", "transport_tolerance",
                     "rectangle_area_relative_tolerance", "dimension_tolerance_m"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (float, int)):
                raise ValueError(f"{name} must be finite and nonnegative")
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and nonnegative")
        if self.transport_tolerance < 1e-10:
            raise ValueError("transport_tolerance must be >= 1e-10 for HiGHS")


def _plain(value):
    """Copy immutable source metadata into finite JSON-compatible containers."""
    if isinstance(value, Mapping):
        if any(not isinstance(key, str) for key in value):
            raise ValueError("metadata keys must be strings")
        return {key: _plain(nested) for key, nested in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain(nested) for nested in value]
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float) and math.isfinite(value):
        return value
    raise ValueError("metadata must contain only finite JSON values")


def _freeze(value):
    """Freeze validated metadata so source identities cannot mutate behind a result."""
    if isinstance(value, dict):
        return MappingProxyType({key: _freeze(nested) for key, nested in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(nested) for nested in value)
    return value


@dataclass(frozen=True)
class MemberGeometry:
    """One original member's selected Analysis substitute in a common frame.

    ``complete`` is the source handoff's explicit completeness assertion. This
    kernel checks numerical geometry; it cannot infer that omitted parts exist.
    The caller qualifies Analysis/MassPatch source selection and supplies the
    complete source-face-referenced vertex inventory after excluding unused pool
    points. Vertices retained from removed exact-zero faces still support extents.
    This pure kernel
    does not inspect source qualification or reconstruct an exterior solid shell.
    Nominal metadata never authorizes a shortcut of geometric computation.
    """

    member_id: str
    meshes: tuple[MeshGeometry3D, ...]
    type_ref: str | None
    variant_ref: str | None
    source_refs: tuple[str, ...]
    complete: bool
    provenance: Mapping

    def __post_init__(self) -> None:
        """Keep immutable original-member identity, geometry and source qualifications."""
        if not isinstance(self.member_id, str) or not self.member_id.strip():
            raise ValueError("member_id must be a nonempty string")
        for name in ("type_ref", "variant_ref"):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f"{name} must be a nonempty string or None")
        if not isinstance(self.meshes, (tuple, list)) or any(
                not isinstance(mesh, MeshGeometry3D) for mesh in self.meshes):
            raise ValueError("meshes must contain MeshGeometry3D records")
        if not isinstance(self.source_refs, (tuple, list)) or any(
                not isinstance(ref, str) or not ref.strip() for ref in self.source_refs):
            raise ValueError("source_refs must contain nonempty string references")
        if not isinstance(self.complete, bool):
            raise ValueError("complete must be an explicit boolean")
        if not isinstance(self.provenance, Mapping):
            raise ValueError("provenance must be a mapping")
        object.__setattr__(self, "meshes", tuple(self.meshes))
        object.__setattr__(self, "source_refs", tuple(self.source_refs))
        object.__setattr__(self, "provenance", _freeze(_plain(self.provenance)))


def _quantity(value, scale_id, refs, *, status="computed", reason=None):
    """Create a finite independently addressed quantity without hiding invalid values."""
    if value is not None:
        value = float(value)
        if not math.isfinite(value):
            value, status, reason = None, "invalid", "nonfinite numerical result"
    if status != "computed" and not reason:
        raise ValueError("non-computed quantities require a reason")
    return dict(value=value, status=status, reason=reason, scale_id=scale_id,
                source_refs=list(refs))


def _unavailable_measurements(refs, status, reason):
    """Preserve independent measurement slots when complete selected geometry is unavailable."""
    return {key: _quantity(None, scale, refs, status=status, reason=reason)
            for key, scale in (("H", HEIGHT_SCALE), ("L", EXTENT_SCALE),
                               ("W", EXTENT_SCALE), ("s", SPREAD_SCALE))}


def _selected_geometry(geometry):
    """Combine selected proxy parts with unit conversion and no extra placement."""
    if not geometry.complete:
        return None, None, None, "not_available", "selected geometry is incomplete"
    if not geometry.meshes:
        return None, None, None, "not_available", "selected geometry meshes are missing"
    known = all(mesh.units in _SI_FACTORS for mesh in geometry.meshes)
    if not known and len({mesh.units for mesh in geometry.meshes}) != 1:
        return None, None, None, "not_available", "selected geometry parts lack comparable units"
    vertices, triangles, offset = [], [], 0
    for mesh in geometry.meshes:
        if not mesh.vertices:
            return None, None, None, "invalid", "a required selected geometry part has no vertices"
        factor = _SI_FACTORS[mesh.units] if known else 1.
        # The reader owns source-face reference accounting. Its full vertex
        # inventory includes extrema from exact-zero faces removed for sampling.
        part = np.asarray(mesh.vertices, dtype=float) * factor
        vertices.extend(part.tolist())
        triangles.extend(tuple(index + offset for index in face)
                         for face in mesh.triangle_indices)
        offset += len(part)
    points = np.asarray(vertices, dtype=float)
    if not np.isfinite(points).all():
        return None, None, None, "invalid", "unit conversion overflowed selected geometry coordinates"
    return points.reshape(-1, 3), np.asarray(triangles, dtype=int).reshape(-1, 3), known, None, None


def _sample_geometry(vertices, triangles, recipe, *, units, complete_parts):
    """Sample retained source surfaces by area, including positive internal overlaps."""
    if not complete_parts:
        return dict(status="invalid", reason="a required selected geometry part has no triangulated surface")
    if not len(triangles):
        return dict(status="invalid", reason="selected geometry has no triangulated surface")
    with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
        try:
            faces = vertices[triangles]
            areas = .5 * np.linalg.norm(np.cross(faces[:, 1] - faces[:, 0],
                                                faces[:, 2] - faces[:, 0]), axis=1)
            if not np.isfinite(areas).all() or np.any(areas <= 0):
                return dict(status="invalid", reason="selected geometry contains a nonpositive-area triangle")
            total_area = float(areas.sum())
            if not math.isfinite(total_area) or total_area <= 0:
                return dict(status="invalid", reason="selected geometry surface area is not finite and positive")
            # A fixed RNG and barycentric recipe remove tessellation vertex-density bias.
            rng = np.random.default_rng(recipe.sampling_seed)
            selected = rng.choice(len(faces), recipe.sample_count, p=areas / total_area)
            uv = rng.random((recipe.sample_count, 2))
            root = np.sqrt(uv[:, 0])
            weights = np.column_stack((1 - root, root * (1 - uv[:, 1]), root * uv[:, 1]))
            points = np.einsum("ki,kij->kj", weights, faces[selected])
            center = points.mean(axis=0)
            centered = points - center
            spread = float(np.sqrt(np.mean(np.sum(centered * centered, axis=1))))
            if not math.isfinite(spread) or spread <= 0:
                return dict(status="invalid", reason="sample RMS spread is not finite and positive")
            normalized = centered / spread
            residual = max(float(np.linalg.norm(normalized.mean(axis=0))),
                           abs(float(np.mean(np.sum(normalized * normalized, axis=1))) - 1.))
            if not np.isfinite(normalized).all():
                return dict(status="invalid", reason="normalization produced nonfinite coordinates")
        except FloatingPointError:
            return dict(status="invalid", reason="surface sampling or normalization overflowed")
    fingerprint = hashlib.sha256(json.dumps(
        dict(points=points.tolist(), sampler=SAMPLER, overlap_policy=OVERLAP_POLICY,
             numpy_version=np.__version__,
             sample_count=recipe.sample_count, sampling_seed=recipe.sampling_seed),
        separators=(",", ":"), allow_nan=False).encode()).hexdigest()
    return dict(status="computed", reason=None, points=points.tolist(),
                normalized_points=normalized.tolist(), centroid=center.tolist(), rms=spread,
                coordinate_units=units, sample_count=recipe.sample_count,
                surface_area=total_area, normalization_residual=residual,
                normalization_valid=residual <= recipe.point_validation_tolerance,
                fingerprint=fingerprint, sampler=SAMPLER, overlap_policy=OVERLAP_POLICY,
                surface_measure="selected Analysis source surfaces including retained overlaps and internal faces",
                numpy_version=np.__version__,
                seed=recipe.sampling_seed)


def sample_member_surface(geometry: MemberGeometry, *, recipe: FormScaleRecipe) -> dict:
    """Expose finite selected proxy surface samples for inspection and replay.

    No up is needed for intrinsic centering/RMS normalization. Coordinates are
    metres when explicit unit conversion is known, otherwise the single declared
    mesh unit; ``normalization_valid`` uses the required validation tolerance.
    Positive overlap/internal faces remain in the source-surface area measure;
    no Boolean union, exterior-shell reconstruction or source selection occurs.
    """
    vertices, triangles, known, status, reason = _selected_geometry(geometry)
    if status:
        return dict(status=status, reason=reason)
    return _sample_geometry(vertices, triangles, recipe,
                            units="m" if known else geometry.meshes[0].units,
                            complete_parts=all(mesh.triangle_indices for mesh in geometry.meshes))


def _horizontal_basis(up):
    """Choose a numerical basis whose orientation cannot select physical long axes."""
    reference = np.eye(3)[int(np.argmin(np.abs(up)))]
    first = np.cross(up, reference)
    first /= np.linalg.norm(first)
    return first, np.cross(up, first)


def _convex_hull(points):
    """Compute a monotone 2D hull, retaining exact degenerate line/point cases."""
    ordered = sorted(set(map(tuple, points.tolist())))
    if len(ordered) <= 1:
        return np.asarray(ordered, dtype=float).reshape(-1, 2)

    def cross(origin, a, b):
        """Return the signed edge cross product for hull turn elimination."""
        return ((a[0] - origin[0]) * (b[1] - origin[1])
                - (a[1] - origin[1]) * (b[0] - origin[0]))

    lower, upper = [], []
    for point in ordered:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], point) <= 0:
            lower.pop()
        lower.append(point)
    for point in reversed(ordered):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], point) <= 0:
            upper.pop()
        upper.append(point)
    return np.asarray(lower[:-1] + upper[:-1], dtype=float)


def _rectangle(points, recipe):
    """Enumerate all hull-edge boxes and preserve paired co-optimal side candidates."""
    # Translation removal reduces cancellation without changing any selected geometry extent.
    hull = _convex_hull(points - points[0])
    if len(hull) == 1:
        return dict(candidates=[dict(L=0., W=0., area=0., axis=[1., 0.])],
                    axis_uniqueness="not_unique", minimum_area=0.,
                    area_relative_tolerance=recipe.rectangle_area_relative_tolerance,
                    dimension_tolerance_m=recipe.dimension_tolerance_m)
    candidates = []
    for index in range(len(hull)):
        edge = hull[(index + 1) % len(hull)] - hull[index]
        length = float(np.linalg.norm(edge))
        if length == 0:
            continue
        axis = edge / length
        other = np.array([-axis[1], axis[0]])
        a = float(np.ptp(hull @ axis))
        b = float(np.ptp(hull @ other))
        if len(hull) == 2:
            a, b = length, 0.
        long, short = max(a, b), min(a, b)
        physical_long_axis = axis if a >= b else other
        # Axis is an undirected physical line; opposite hull edges share it.
        if physical_long_axis[0] < 0 or (physical_long_axis[0] == 0 and physical_long_axis[1] < 0):
            physical_long_axis = -physical_long_axis
        candidates.append(dict(L=long, W=short, area=long * short,
                               axis=physical_long_axis.tolist()))
    minimum = min(candidate["area"] for candidate in candidates)
    tolerance = recipe.rectangle_area_relative_tolerance * minimum
    kept = [candidate for candidate in candidates if candidate["area"] - minimum <= tolerance]
    # Keep all joint side pairs; never compose marginal endpoints into a new box.
    axes = {tuple(np.round(candidate["axis"], 14)) for candidate in kept}
    square_axes = any(abs(candidate["L"] - candidate["W"]) <= recipe.dimension_tolerance_m
                      and candidate["L"] > 0 for candidate in kept)
    return dict(candidates=kept,
                axis_uniqueness="not_unique" if len(axes) > 1 or square_axes else "unique",
                minimum_area=minimum,
                area_relative_tolerance=recipe.rectangle_area_relative_tolerance,
                dimension_tolerance_m=recipe.dimension_tolerance_m)


def _measure_dimensions(vertices, up, recipe, refs):
    """Measure substitute H/L/W from the caller's full source-referenced inventory.

    Sampling triangles may omit exact-zero source faces. Their retained vertices
    still support extrema; source reference accounting belongs to the reader.
    """
    if not len(vertices):
        quantities = _unavailable_measurements(refs, "invalid", "selected geometry has no referenced vertices")
        quantities.pop("s")
        return dict(**quantities, rectangle=None)
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            centered = vertices - vertices[0]
            height = float(np.ptp(centered @ up))
            first, second = _horizontal_basis(up)
            rectangle = _rectangle(np.column_stack((centered @ first, centered @ second)), recipe)
            result = dict(H=_quantity(height, HEIGHT_SCALE, refs), rectangle=rectangle)
            for key in ("L", "W"):
                values = [candidate[key] for candidate in rectangle["candidates"]]
                if max(values) - min(values) <= recipe.dimension_tolerance_m:
                    result[key] = _quantity(values[0], EXTENT_SCALE, refs)
                else:
                    result[key] = _quantity(None, EXTENT_SCALE, refs, status="ambiguous",
                                            reason="co-optimal rectangles have different side extents")
            return result
    except (FloatingPointError, OverflowError):
        quantities = _unavailable_measurements(refs, "invalid", "selected geometry extent computation overflowed")
        quantities.pop("s")
        return dict(**quantities, rectangle=None)


def _prepare_member(member_id, geometry, up, recipe):
    """Prepare one original member, preserving independent form and dimension states."""
    if geometry is None:
        reason = "original member has no supplied selected geometry record"
        return dict(member_id=member_id, type_ref=None, variant_ref=None, source_refs=[member_id],
                    route="missing_geometry", complete=False, provenance={}, rectangle=None,
                    sampling=dict(status="not_available", reason=reason),
                    **_unavailable_measurements((member_id,), "not_available", reason))
    refs = geometry.source_refs
    desc = dict(member_id=member_id, type_ref=geometry.type_ref, variant_ref=geometry.variant_ref,
                source_refs=list(refs), complete=geometry.complete, provenance=_plain(geometry.provenance),
                route="computed_geometry", mesh_ids=[mesh.id for mesh in geometry.meshes])
    vertices, triangles, known, status, reason = _selected_geometry(geometry)
    if status:
        desc.update(_unavailable_measurements(refs, status, reason))
        desc.update(rectangle=None, sampling=dict(status=status, reason=reason))
        return desc
    if known:
        desc.update(_measure_dimensions(vertices, up, recipe, refs))
    else:
        desc.update(_unavailable_measurements(refs, "not_available", "SI unit conversion is unknown"))
        desc["rectangle"] = None
    sampled = _sample_geometry(vertices, triangles, recipe,
                               units="m" if known else geometry.meshes[0].units,
                               complete_parts=all(mesh.triangle_indices for mesh in geometry.meshes))
    desc["sampling"] = sampled
    if sampled["status"] == "computed" and known:
        desc["s"] = _quantity(sampled["rms"], SPREAD_SCALE, refs)
    elif sampled["status"] != "computed":
        desc["s"] = _quantity(None, SPREAD_SCALE, refs, status=sampled["status"],
                              reason=sampled["reason"])
    return desc


def _yaw_matrix(up, angle):
    """Return a proper Rodrigues rotation around explicit building up."""
    cross = np.array([[0., -up[2], up[1]], [up[2], 0., -up[0]], [-up[1], up[0], 0.]])
    return (math.cos(angle) * np.eye(3) + math.sin(angle) * cross
            + (1 - math.cos(angle)) * np.outer(up, up))


def _point_form(a, b, up, recipe):
    """Minimize mean Euclidean assignment over the declared finite proper-yaw grid."""
    refs = list(dict.fromkeys(a["source_refs"] + b["source_refs"]))
    samples_a, samples_b = a["sampling"], b["sampling"]
    for sampled in (samples_a, samples_b):
        if sampled["status"] != "computed":
            return _quantity(None, FORM_SCALE, refs, status=sampled["status"], reason=sampled["reason"])
        if not sampled["normalization_valid"]:
            return _quantity(None, FORM_SCALE, refs, status="invalid",
                             reason="normalization residual exceeds point_validation_tolerance")
    x, y = np.asarray(samples_a["normalized_points"]), np.asarray(samples_b["normalized_points"])
    best, best_index, best_permutation = math.inf, None, None
    maximum_validation_excess = 0.
    for index in range(recipe.yaw_steps):
        rotated = y @ _yaw_matrix(up, 2 * math.pi * index / recipe.yaw_steps).T
        cost = cdist(x, rotated, metric="euclidean")
        rows, cols = linear_sum_assignment(cost)
        if (len(rows) != recipe.sample_count or len(cols) != recipe.sample_count
                or sorted(rows.tolist()) != list(range(recipe.sample_count))
                or sorted(cols.tolist()) != list(range(recipe.sample_count))):
            return _quantity(None, FORM_SCALE, refs, status="invalid",
                             reason="point backend returned an invalid complete assignment")
        value = float(cost[rows, cols].mean())
        # Each diagonal is a feasible assignment; their cyclic family also bounds
        # the optimum by independent coupling. Validate rather than clip output.
        feasible_bound = min(float(np.trace(cost) / recipe.sample_count), float(cost.mean()))
        excess = max(0., value - feasible_bound)
        maximum_validation_excess = max(maximum_validation_excess, excess)
        if not math.isfinite(value) or value < 0 or excess > recipe.point_validation_tolerance:
            return _quantity(None, FORM_SCALE, refs, status="invalid",
                             reason="point objective fails finite/feasible-bound validation")
        if value < best:
            best, best_index, best_permutation = value, index, cols.tolist()
    if best > math.sqrt(2):
        return _quantity(None, FORM_SCALE, refs, status="invalid",
                         reason="point objective exceeds the theoretical sqrt(2) range")
    result = _quantity(best, FORM_SCALE, refs)
    result.update(route="computed_geometry", diagnostics=dict(
        representation="selected Analysis substitute source surfaces",
        overlap_policy=OVERLAP_POLICY,
        backend="scipy.optimize.linear_sum_assignment", scipy_version=scipy.__version__,
        objective="mean_euclidean", termination="fixed finite complete assignment at all yaw steps",
        validation_tolerance=recipe.point_validation_tolerance,
        maximum_feasible_bound_excess=maximum_validation_excess,
        yaw_steps=recipe.yaw_steps, best_yaw_index=best_index,
        best_yaw_rad=2 * math.pi * best_index / recipe.yaw_steps,
        point_assignment=best_permutation,
        yaw_discretization_bound=2 * math.sin(math.pi / (2 * recipe.yaw_steps)),
        bound_scope="fixed normalized point sets; excludes sampling, tessellation and solver error",
        solver_error_bound="not separately certified"))
    return result


def _balanced_transport(costs, recipe):
    """Solve full equal-member balanced transport with actual HiGHS controls/checks."""
    n, m = costs.shape
    mass_a, mass_b = np.full(n, 1. / n), np.full(m, 1. / m)
    constraints = lil_matrix((n + m, n * m), dtype=float)
    for i in range(n):
        constraints[i, i*m:(i+1)*m] = 1.
    for j in range(m):
        constraints[n+j, j::m] = 1.
    constraints = constraints.tocsr()
    rhs = np.r_[mass_a, mass_b]
    options = dict(maxiter=recipe.transport_max_iterations,
                   primal_feasibility_tolerance=recipe.transport_tolerance,
                   dual_feasibility_tolerance=recipe.transport_tolerance,
                   ipm_optimality_tolerance=recipe.transport_tolerance)
    solved = linprog(costs.ravel(), A_eq=constraints, b_eq=rhs,
                     bounds=(0., None), method="highs", options=options)
    diagnostics = dict(backend="scipy.optimize.linprog", method="highs",
                       scipy_version=scipy.__version__, highs_version=_HIGHS_VERSION, options=options,
                       validation_tolerance=recipe.transport_tolerance,
                       solver_status=int(solved.status), message=str(solved.message),
                       iterations=int(solved.nit) if solved.nit is not None else None,
                       uniqueness="not_assessed", solver_error_bound="not separately certified")
    if not solved.success or solved.status != 0:
        return dict(value=None, status="partial", reason="transport did not terminate optimally",
                    diagnostics=diagnostics, transport_plan=None)
    plan = np.asarray(solved.x).reshape(n, m)
    if not np.isfinite(plan).all() or np.any(plan < 0):
        return dict(value=None, status="invalid", reason="transport plan is nonfinite or negative",
                    diagnostics=diagnostics, transport_plan=None)
    value = float(np.sum(plan * costs))
    residual = max(float(np.max(np.abs(plan.sum(axis=1) - mass_a))),
                   float(np.max(np.abs(plan.sum(axis=0) - mass_b))))
    objective_residual = abs(value - float(solved.fun))
    dual = np.asarray(solved.eqlin.marginals)
    dual_slack = costs.ravel() - constraints.T @ dual
    dual_violation = max(0., -float(np.min(dual_slack)))
    duality_gap = abs(value - float(rhs @ dual))
    diagnostics.update(max_marginal_residual=residual, objective_residual=objective_residual,
                       max_dual_violation=dual_violation, duality_gap=duality_gap,
                       total_mass=float(plan.sum()))
    valid = all(math.isfinite(v) and v <= recipe.transport_tolerance
                for v in (residual, objective_residual, dual_violation, duality_gap))
    if not valid or not math.isfinite(value) or not 0 <= value <= math.sqrt(2):
        return dict(value=None, status="invalid", reason="transport fails declared numerical validation",
                    diagnostics=diagnostics, transport_plan=None)
    return dict(value=value, status="computed", reason=None,
                diagnostics=diagnostics, transport_plan=plan.tolist())


def _ratio(a, b):
    """Return directed B/A only for qualified finite positive metric extents."""
    refs = list(dict.fromkeys(a["source_refs"] + b["source_refs"]))
    bad = [q for q in (a, b) if q["status"] != "computed"]
    if bad:
        status = bad[0]["status"] if len({q["status"] for q in bad}) == 1 else "partial"
        return _quantity(None, RATIO_SCALE, refs, status=status,
                         reason="; ".join(dict.fromkeys(q["reason"] for q in bad)))
    if a["value"] <= 0 or b["value"] <= 0:
        return _quantity(None, RATIO_SCALE, refs, status="not_available",
                         reason="directed ratio requires both dimensions strictly positive")
    value = b["value"] / a["value"]
    if not math.isfinite(value) or value <= 0:
        return _quantity(None, RATIO_SCALE, refs, status="invalid",
                         reason="directed ratio overflowed or underflowed")
    return _quantity(value, RATIO_SCALE, refs)


def _composition(members_a, members_b):
    """Describe reliable nominal multisets without using nominal facts as geometry."""
    def counts(members):
        """Retain complete counts including explicit unknown nominal entries."""
        counter = Counter((member["type_ref"], member["variant_ref"]) for member in members)
        return [dict(type_ref=t, variant_ref=v, count=count)
                for (t, v), count in sorted(counter.items(), key=lambda item: (item[0][0] or "", item[0][1] or ""))]

    a, b = counts(members_a), counts(members_b)
    qualified = all(member["type_ref"] is not None and member["variant_ref"] is not None
                    for member in members_a + members_b)
    # A known original-count mismatch alone disproves identical composition,
    # even when some nominal entries remain unknown; those unknowns stay listed.
    if len(members_a) != len(members_b):
        conclusion, reason = "different", "original member counts differ"
    elif (all(member["type_ref"] is not None for member in members_a + members_b)
          and Counter(member["type_ref"] for member in members_a)
          != Counter(member["type_ref"] for member in members_b)):
        # Unequal complete type multiplicities already disprove equality;
        # missing effective variants cannot restore an identical composition.
        conclusion, reason = "different", "nominal type multiplicities differ"
    elif qualified:
        conclusion = "same" if a == b else "different"
        reason = "complete type and effective-variant multiset"
    else:
        conclusion = "unknown"
        reason = "one or more reliable type/effective-variant references are missing"
    return dict(conclusion=conclusion, count_a=len(members_a), count_b=len(members_b),
                type_counts_a=a, type_counts_b=b, route="nominal_multiset_only",
                reason=reason,
                geometric_shortcut=False)


def _pair_record(group_a, group_b, up, recipe, form_cache):
    """Keep every member Cartesian row while aggregating full original member mass."""
    a, b = group_a["members"], group_b["members"]
    refs = list(dict.fromkeys(group_a["source_refs"] + group_b["source_refs"]))
    relations, costs = [], np.zeros((len(a), len(b)))
    for i, ma in enumerate(a):
        for j, mb in enumerate(b):
            key = tuple(sorted((ma["member_id"], mb["member_id"])))
            if key not in form_cache:
                # Cache only this request's exact prepared member facts, never labels.
                ca, cb = (ma, mb) if ma["member_id"] <= mb["member_id"] else (mb, ma)
                form_cache[key] = _point_form(ca, cb, up, recipe)
            form = _plain(form_cache[key])
            if form["status"] == "computed" and ma["member_id"] > mb["member_id"]:
                # The scalar is shared; its explanatory point correspondence and
                # yaw reverse with the row's endpoints instead of being re-solved.
                diag = form["diagnostics"]
                diag["point_assignment"] = np.argsort(diag["point_assignment"]).tolist()
                diag["best_yaw_index"] = (-diag["best_yaw_index"]) % recipe.yaw_steps
                diag["best_yaw_rad"] = 2 * math.pi * diag["best_yaw_index"] / recipe.yaw_steps
            if form["value"] is not None:
                costs[i, j] = form["value"]
            row = dict(group_a=group_a["group_id"], group_b=group_b["group_id"],
                       member_a=ma["member_id"], member_b=mb["member_id"], cF=form,
                       source_refs_a=ma["source_refs"], source_refs_b=mb["source_refs"])
            for dim in ("H", "L", "W"):
                row[f"{dim}_A"], row[f"{dim}_B"] = ma[dim], mb[dim]
                row[f"r{dim}"] = _ratio(ma[dim], mb[dim])
            relations.append(row)
    if not a or not b:
        form = dict(value=None, status="invalid", reason="DF requires two nonempty original groups",
                    diagnostics={}, transport_plan=None)
    elif any(row["cF"]["status"] != "computed" for row in relations):
        available = sum(row["cF"]["status"] == "computed" for row in relations)
        bad = [row["cF"] for row in relations if row["cF"]["status"] != "computed"]
        status = "partial" if available or len({q["status"] for q in bad}) > 1 else bad[0]["status"]
        form = dict(value=None, status=status, reason="complete DF requires every original member form",
                    diagnostics={}, transport_plan=None)
    else:
        form = _balanced_transport(costs, recipe)
    form.update(scale_id=FORM_SCALE, source_refs=refs, route="full_equal_member_transport",
                mass_a=[1 / len(a)] * len(a) if a else [], mass_b=[1 / len(b)] * len(b) if b else [],
                coverage=dict(requested_member_pairs=len(a)*len(b),
                              computed_member_pairs=sum(row["cF"]["status"] == "computed" for row in relations)),
                member_ids_a=[member["member_id"] for member in a],
                member_ids_b=[member["member_id"] for member in b])
    form["diagnostics"].update(yaw_discretization_bound=2 * math.sin(math.pi / (2 * recipe.yaw_steps)),
                                representation="selected Analysis substitute source surfaces",
                                overlap_policy=OVERLAP_POLICY,
                                yaw_bound_scope="fixed normalized point sets; excludes sampling, tessellation and solver error")
    return dict(group_a=group_a["group_id"], group_b=group_b["group_id"],
                composition=_composition(a, b), form=form, relations=relations)


def calculate_group_form_scale(groups, members, *, up, recipe, pairs=None) -> dict:
    """Describe original groups and canonical group pairs using explicit recipes.

    All members are retained, including missing selected geometry placeholders. ``pairs=None``
    requests the complete unordered scope; an explicit list selects only those
    distinct original pairs. No distance, spatial neighborhood or quality score is
    inferred. Source qualification and recipe provenance are caller responsibilities.
    """
    if not isinstance(recipe, FormScaleRecipe):
        raise TypeError("recipe must be a validated FormScaleRecipe")
    up = np.asarray(up, dtype=float)
    if up.shape != (3,) or not np.isfinite(up).all() or abs(float(np.linalg.norm(up)) - 1.) > 1e-12:
        raise ValueError("up must be an explicit finite unit 3-vector")
    # Remove accepted floating unit-length roundoff before Rodrigues rotation.
    input_up = up.tolist()
    up = up / np.linalg.norm(up)
    groups = tuple(groups)
    if any(not isinstance(group, AuthoredGroup) for group in groups):
        raise TypeError("groups must contain AuthoredGroup records")
    if len({group.id for group in groups}) != len(groups):
        raise ValueError("original group IDs must be unique")
    if not isinstance(members, Mapping):
        raise TypeError("members must map original member IDs to MemberGeometry")
    if any(not isinstance(geometry, MemberGeometry) or key != geometry.member_id for key, geometry in members.items()):
        raise ValueError("member mapping keys must match MemberGeometry.member_id")
    descriptions, prepared = {}, {}
    for group in sorted(groups, key=lambda record: record.id):
        if len(set(group.member_refs)) != len(group.member_refs):
            raise ValueError(f"group {group.id} repeats an original member ID")
        ids = sorted(group.member_refs)
        for member_id in ids:
            if member_id not in prepared:
                prepared[member_id] = _prepare_member(member_id, members.get(member_id), up, recipe)
        rows = [prepared[member_id] for member_id in ids]
        descriptions[group.id] = dict(group_id=group.id, member_ids=ids, member_count=len(ids),
                                      source_refs=[group.source_id] if group.source_id else [],
                                      provenance=_plain(group.provenance), members=rows,
                                      type_counts=_composition(rows, rows)["type_counts_a"])
    if pairs is None:
        requested = list(itertools.combinations(sorted(descriptions), 2))
    else:
        requested = []
        for pair in pairs:
            if not isinstance(pair, (list, tuple)) or len(pair) != 2 or any(
                    not isinstance(value, str) or value not in descriptions for value in pair):
                raise ValueError("requested pair must contain two scoped original group IDs")
            if pair[0] == pair[1]:
                raise ValueError("requested group pairs must be distinct")
            canonical = tuple(sorted(pair))
            if canonical not in requested:
                requested.append(canonical)
    output_pairs, form_cache = {}, {}
    for a, b in sorted(requested):
        pair_id = json.dumps([a, b], ensure_ascii=False, separators=(",", ":"))
        output_pairs[pair_id] = _pair_record(descriptions[a], descriptions[b], up, recipe, form_cache)
    result = dict(groups=descriptions, pairs=output_pairs, recipe=asdict(recipe),
                  diagnostics=dict(algorithm=ALGORITHM, dimension_method=DIMENSION_METHOD,
                                   representation="selected Analysis substitute source surfaces",
                                   dimension_meaning="selected Analysis substitute extents",
                                   overlap_policy=OVERLAP_POLICY,
                                   sampler=SAMPLER, numpy_version=np.__version__,
                                   scipy_version=scipy.__version__, highs_version=_HIGHS_VERSION,
                                   up=up.tolist(), input_up=input_up,
                                   pair_selection="all_unordered" if pairs is None else "explicit",
                                   requested_pairs=[list(pair) for pair in requested]))
    # The final handoff is JSON, never private NumPy or nonfinite solver state.
    json.dumps(result, allow_nan=False)
    return result
