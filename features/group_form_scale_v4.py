"""Version four family-first Form + Scale evidence on the original groups."""

from collections import Counter
from collections.abc import Mapping
from dataclasses import asdict
from functools import lru_cache
from hashlib import sha256
from itertools import combinations, combinations_with_replacement
import json
import math
from time import perf_counter

import numpy as np
from scipy.optimize import linear_sum_assignment

from . import group_form_scale as base
from .group_form_scale_scene_input import GEOMETRY_FAILURE

ALGORITHM = "analysis-surface-moments-member-transport/v1"
FAMILY_METHOD = "source-qualified-family-and-count/v1"
ASSIGNMENT_METHOD = "maximum-same-family-then-form-and-extents/v1"
FORM_DISTANCE_SCALE = "group-form-scale.surface-moments-distance-order4/v1"
FORM_SIMILARITY_SCALE = "group-form-scale.member-form-similarity-trial/v1"
COMPOSITION_SCALE = "group-form-scale.composition-similarity-trial/v1"
CALIBRATION = "provisional"
DEGREE = 4
NUMERIC_MODES = ("labels", "auto", "full")
FAMILY_FACT = "form_scale_family"
DIMS = ("H", "L", "W")


def family_fact(member, namespace):
    """Check that an admitted source family is bound to this occurrence and source."""
    fact = member.provenance.get(FAMILY_FACT) if member is not None else None
    if isinstance(fact, Mapping):
        fact = base._plain(fact)
        label = fact.get("family_id")
        if (fact.get("status") == "qualified" and
                namespace and fact.get("source_namespace") == namespace and
                fact.get("member_id") == member.member_id and
                isinstance(label, str) and label.strip() == label and label and
                fact.get("type_ref") == member.type_ref and
                isinstance(fact.get("method"), str) and fact["method"].strip() and
                isinstance(fact.get("source_refs"), list) and fact["source_refs"] and
                all(isinstance(ref, str) and ref.strip() for ref in fact["source_refs"])):
            return fact
        if fact.get("status") in ("missing", "conflict"):
            return {**fact, "family_id": None}
        return {**fact, "status": "conflict", "family_id": None,
                "reason": "family evidence is unqualified or belongs to different source facts"}
    return {"family_id": None, "status": "missing", "reason": "original occurrence has no qualified family fact"}


def group_family_signature(group, facts, namespace):
    """Count the original members and check any independently admitted group declaration."""
    known = Counter(facts[key]["family_id"] for key in group.member_refs if facts[key]["family_id"] is not None)
    unknown = [key for key in sorted(group.member_refs) if facts[key]["family_id"] is None]
    status = "complete" if group.member_refs and not unknown else "incomplete"
    result = {"status": status, "counts": dict(sorted(known.items())), "unknown_members": unknown,
              "source_namespace": namespace, "member_count": len(group.member_refs),
              "source_name": group.provenance.get("source_name")}
    declaration = group.provenance.get("form_scale_family_signature")
    if (isinstance(declaration, Mapping) and namespace and declaration.get("source_namespace") == namespace
            and isinstance(declaration.get("source_ref"), str) and declaration["source_ref"].strip()
            and isinstance(declaration.get("counts"), Mapping)):
        result["source_declaration"] = base._plain(declaration)
        if status == "complete" and dict(declaration["counts"]) != known:
            result.update(status="conflict", reason="admitted group declaration disagrees with original member counts")
    return result


def _pairs(values, ids):
    """Normalize explicit unordered pairs using the original target IDs only."""
    result = set()
    for pair in values:
        if (not isinstance(pair, (list, tuple)) or len(pair) != 2 or pair[0] == pair[1]
                or any(not isinstance(key, str) or key not in ids for key in pair)):
            raise ValueError("pairs must select two distinct scoped original group IDs")
        result.add(tuple(sorted(pair)))
    return tuple(sorted(result))


def plan_requests(groups, members, *, source_namespace, numeric_mode, pairs=None, numeric_pairs=()):
    """Determine numeric work from source labels before touching geometry."""
    if numeric_mode not in NUMERIC_MODES:
        raise ValueError(f"numeric_mode must be one of {NUMERIC_MODES}")
    groups = {group.id: group for group in groups}
    selected = tuple(combinations(sorted(groups), 2)) if pairs is None else _pairs(pairs, groups)
    extra = _pairs(numeric_pairs, groups)
    if not set(extra).issubset(selected) or (extra and numeric_mode != "auto"):
        raise ValueError("numeric_pairs are explicit additions within the selected auto scope")
    facts = {key: family_fact(members.get(key), source_namespace)
             for key in sorted({key for group in groups.values() for key in group.member_refs})}
    signatures = {gid: group_family_signature(group, facts, source_namespace) for gid, group in groups.items()}
    comparisons = {}
    for a, b in selected:
        left, right = signatures[a], signatures[b]
        if left["status"] == right["status"] == "complete":
            conclusion = "same" if left["counts"] == right["counts"] else "different"
        else:
            conclusion = "unknown"
        comparisons[a, b] = dict(a=left, b=right, conclusion=conclusion,
                                 member_counts_equal=left["member_count"] == right["member_count"])
    requested = (set(selected) if numeric_mode == "full" else set(extra).union(
        pair for pair in selected if numeric_mode == "auto" and comparisons[pair]["conclusion"] != "same"))
    required_members = {key for pair in requested for gid in pair for key in groups[gid].member_refs}
    return facts, signatures, comparisons, requested, required_members


@lru_cache(maxsize=1)
def _quadrature():
    """Build the deterministic triangle integration rule and supported tensor terms."""
    nodes, weights = np.polynomial.legendre.leggauss(4)
    u, v = np.meshgrid((nodes + 1) / 2, (nodes + 1) / 2, indexing="ij")
    # The Duffy map contributes (1-u), so four Gauss nodes integrate terms through order four.
    points = np.stack(((1 - u) * (1 - v), u, (1 - u) * v), axis=-1).reshape(-1, 3)
    masses = (np.outer(weights, weights) * (1 - u) / 2).ravel()
    powers = [tuple(indices.count(axis) for axis in range(3))
              for degree in range(2, DEGREE + 1)
              for indices in combinations_with_replacement(range(3), degree)]
    spins = np.asarray([a - b for a, b, _ in powers])
    multipliers = [math.sqrt(math.factorial(sum(p)) / math.prod(math.factorial(x) for x in p)) for p in powers]
    return points, masses, powers, spins, np.asarray(multipliers)


def surface_signature(triangles, up):
    """Integrate centered tensor moments of the retained area, preserving surface multiplicity."""
    if not len(triangles):
        raise ValueError("complete selected geometry has no triangular surface")
    basis = np.asarray((*base._horizontal_basis(up), up))
    triangles = (triangles - triangles[0, 0]) @ basis.T
    cross = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    areas = np.linalg.norm(cross, axis=1)
    total = float(areas.sum())
    if not math.isfinite(total) or np.any(areas <= 0):
        raise ValueError("retained triangle areas are invalid")
    weights = areas / total
    triangles -= weights @ triangles.mean(axis=1)
    radius = float(np.max(np.linalg.norm(triangles, axis=2)))
    if not math.isfinite(radius) or radius <= 0:
        raise ValueError("selected surface radius is invalid")
    points, masses, powers, _, multipliers = _quadrature()
    locations = np.einsum("qk,nki->nqi", points, triangles).reshape(-1, 3) / radius
    weighted = (weights[:, None] * masses).ravel()
    horizontal = (locations[:, 0] + 1j * locations[:, 1]) / math.sqrt(2)
    xyz = np.column_stack((horizontal, horizontal.conj(), locations[:, 2]))
    terms = np.stack([xyz ** degree for degree in range(DEGREE + 1)])
    # The multiplicities restore the Frobenius norm of the full symmetric tensor.
    return np.asarray([np.dot(weighted, terms[a, :, 0] * terms[b, :, 1] * terms[c, :, 2])
                       for a, b, c in powers]) * multipliers


def surface_distance(left, right):
    """Minimize the order-four tensor distance over a single continuous horizontal rotation."""
    spins = _quadrature()[3]
    indices = np.arange(-DEGREE, DEGREE + 1)
    products = left.conj() * right
    derivative = 1j * indices * np.asarray([products[spins == spin].sum() for spin in indices])
    magnitude = float(np.max(np.abs(derivative)))
    significant = np.flatnonzero(np.abs(derivative) > 1e-15 * magnitude)
    angles = np.array([0.])
    if len(significant) > 1:
        # A horizontal turn contributes one complex phase to each tensor component.
        # Evaluate roots of the derivative and their feasible projected turn angles.
        polynomial = derivative[significant[0]:significant[-1] + 1]
        roots = np.roots(polynomial[::-1])
        angles = np.r_[angles, np.angle(roots[np.isfinite(roots) & (np.abs(roots) > 0)])]
    distances = np.linalg.norm(left - np.exp(1j * angles[:, None] * spins) * right, axis=1)
    value = float(distances.min() / (2 * math.sqrt(DEGREE - 1)))
    if not math.isfinite(value) or not 0 <= value <= 1 + 1e-12:
        raise ValueError("computed surface distance exceeds its numerical support")
    return min(value, 1.)


def _same_count(left, right):
    """The maximum count of known-family edges in a complete rectangular matching."""
    return sum((Counter(x for x in left if x is not None) &
                Counter(x for x in right if x is not None)).values())


def composition_assignment(values, left, right):
    """First maximize verified same-family matches, then maximize numerical edge sum."""
    same = np.asarray([[a is not None and a == b for b in right] for a in left], dtype=bool)
    rows, cols = linear_sum_assignment(values + (min(len(left), len(right)) + 1) * same, maximize=True)
    count = int(np.count_nonzero(same[rows, cols]))
    if count != _same_count(left, right):
        raise ValueError("assignment failed the maximum verified same-family count")
    return rows, cols, count


def _eligible(left, right, i, j, maximum):
    """Test whether an edge can participate in a maximum same-family matching."""
    return (int(left[i] is not None and left[i] == right[j]) +
            _same_count(left[:i] + left[i+1:], right[:j] + right[j+1:]) == maximum)


def _size_weight(row):
    """Read the symmetric geometric mean of three measured positive extent ratios."""
    ratios = [row[f"r{dim}"]["value"] for dim in DIMS]
    if any(value is None for value in ratios):
        return None
    return math.exp(-sum(abs(math.log(value)) for value in ratios) / len(DIMS))


def _empty_dimensions(refs, status, reason):
    """Preserve individually typed dimension slots without fabricating measurements."""
    return {dim: base._quantity(None, base.HEIGHT_SCALE if dim == "H" else base.EXTENT_SCALE,
                                refs, status=status, reason=reason) for dim in DIMS}


def _digest(array, dtype):
    """Hash a binary64 or integer array with its shape and deterministic byte order."""
    data = np.asarray(array, dtype=dtype, order="C")
    return sha256(repr(data.shape).encode() + data.tobytes()).hexdigest()


class MetricMemo:
    """Request-local numerical facts keyed by verified inputs, independent of original identity."""

    def __init__(self, *, reuse=True, runtime=None, prior=None):
        """Start request diagnostics with optional exact facts from another local request."""
        self.reuse = reuse
        self.runtime = {} if runtime is None else runtime
        self.surfaces, self.dimensions, self.distances = (
            (prior.surfaces, prior.dimensions, prior.distances) if prior is not None else ({}, {}, {}))

    def get(self, cache, key, metric, compute):
        """Return one input-bound fact and measure cold work separately from reuse."""
        if self.reuse and key in cache:
            counter = metric + "_reuses"
            self.runtime[counter] = self.runtime.get(counter, 0) + 1
            return cache[key]
        start = perf_counter()
        value = compute()
        self.runtime[metric] = self.runtime.get(metric, 0) + 1
        timing = metric + "_seconds"
        self.runtime[timing] = self.runtime.get(timing, 0.) + perf_counter() - start
        if self.reuse:
            cache[key] = value
        return value


def _verified_local_frame(member, up):
    """Admit source-local vertices only if they reproduce the retained world geometry."""
    local_parts, transform = [], None
    for mesh in member.meshes:
        provenance = mesh.local_to_world_provenance
        if (mesh.units != "m" or "form_scale_local_vertices_m" not in provenance
                or "world_transform_with_metre_translation" not in provenance):
            return None
        try:
            local = np.asarray(provenance["form_scale_local_vertices_m"], dtype=float)
            matrix = np.asarray(provenance["world_transform_with_metre_translation"], dtype=float)
        except (TypeError, ValueError):
            return None
        if (local.shape != (len(mesh.vertices), 3) or matrix.shape != (4, 4)
                or not np.isfinite(local).all() or not np.isfinite(matrix).all()
                or not np.array_equal(matrix[3], (0., 0., 0., 1.))
                or (transform is not None and not np.array_equal(matrix, transform))):
            return None
        rotation = matrix[:3, :3]
        if not np.array_equal(local @ rotation.T + matrix[:3, 3], np.asarray(mesh.vertices)):
            return None
        local_parts.append(local)
        transform = matrix
    rotation = transform[:3, :3]
    # Bound the placement's floating representation error before using rigid invariance.
    epsilon = 8 * np.finfo(float).eps
    if (not np.allclose(rotation.T @ rotation, np.eye(3), rtol=0., atol=epsilon)
            or abs(float(np.linalg.det(rotation)) - 1.) > epsilon):
        return None
    local_up = rotation.T @ up
    return np.concatenate(local_parts), local_up / np.linalg.norm(local_up)


def _metric_geometry(member, vertices, indices, up, source_fingerprint, recipe):
    """Build separate exact shape and extent keys from the actual inputs consumed."""
    local = _verified_local_frame(member, up)
    if local is not None:
        vertices, up = local
    centered = vertices - vertices[0]
    triangles = centered[indices]
    # Shape identity preserves source-face multiplicity. For dimensions the complete
    # vertex inventory includes points on removed zero-area faces.
    units = tuple(mesh.units for mesh in member.meshes)
    frame = "verified_source_local" if local is not None else "qualified_world"
    shared = (source_fingerprint, frame, tuple(up), units, base.OVERLAP_POLICY)
    shape = (shared, ALGORITHM, all(mesh.triangle_indices for mesh in member.meshes),
             _digest(triangles, "<f8"))
    dims = (shared, base.DIMENSION_METHOD, recipe.dimension_tolerance_m,
            recipe.rectangle_area_relative_tolerance, _digest(centered, "<f8"))
    return shape, dims, vertices, triangles, up, frame


def _prepare(member_id, member, fact, requested, up, recipe, source_fingerprint, memo, *,
             shape_tasks=None, measure=True):
    """Materialize the needed metric facts while retaining original source references."""
    refs = list(member.source_refs) if member is not None else [member_id]
    desc = dict(member_id=member_id, source_refs=refs, type_ref=member.type_ref if member else None,
                variant_ref=member.variant_ref if member else None, family=fact,
                mesh_ids=[mesh.id for mesh in member.meshes] if member else [],
                complete=bool(member and member.complete),
                provenance=base._plain(member.provenance) if member else {}, rectangle=None)
    if not requested:
        status, reason = "not_evaluated", "member is outside the numeric request"
    elif member is None:
        status, reason = "not_available", "original member has no Analysis substitute"
    elif isinstance(failure := member.provenance.get(GEOMETRY_FAILURE), str) and failure:
        status, reason = "invalid", failure
    else:
        start = perf_counter()
        vertices, indices, known, status, reason = base._selected_geometry(member)
        memo.runtime["geometry_preparations"] = memo.runtime.get("geometry_preparations", 0) + 1
        memo.runtime["geometry_preparation_seconds"] = memo.runtime.get("geometry_preparation_seconds", 0.) + perf_counter() - start
        if not status and not known:
            status, reason = "not_available", "selected Analysis units are not qualified in metres"
    if status:
        return {**desc, **_empty_dimensions(refs, status, reason)}, (None, None, status, reason)
    shape_key, dim_key, vertices, triangles, measurement_up, frame = _metric_geometry(
        member, vertices, indices, up, source_fingerprint, recipe)

    def dimensions():
        """Measure the same physical ranges in the proven or common measurement frame."""
        return base._measure_dimensions(vertices, measurement_up, recipe, ())

    def integrate():
        """Record an invalid surface separately so certified dimensions survive."""
        if not all(mesh.triangle_indices for mesh in member.meshes):
            return None, "invalid", "a complete Analysis part does not have retained triangles"
        try:
            return surface_signature(triangles, measurement_up), "computed", None
        except (ValueError, FloatingPointError, OverflowError) as error:
            return None, "invalid", str(error)

    if measure:
        measured = memo.get(memo.dimensions, dim_key, "dimension_measurements", dimensions)
        rectangle = measured["rectangle"]
        desc.update({dim: {**measured[dim], "source_refs": refs} for dim in DIMS},
                    rectangle={**rectangle, "measurement_frame": frame} if rectangle is not None else None)
    else:
        desc.update(_empty_dimensions(refs, "not_evaluated", "no extent measurement was requested"))

    def prepare_surface():
        """Materialize the same authenticated shape computation only on demand."""
        signature, state, explanation = memo.get(memo.surfaces, shape_key, "surface_integrations", integrate)
        return shape_key, signature, state, explanation

    if shape_tasks is not None:
        shape_tasks[member_id] = prepare_surface
        return desc, (shape_key, None, "not_evaluated", "no surface integration was requested")
    return desc, prepare_surface()


def _failure(quantities, fallback):
    """Preserve invalid numerical facts and distinguish missing from pending requests."""
    bad = [q for q in quantities if q["status"] != "computed"]
    if any(q["status"] == "invalid" for q in bad):
        return "invalid", next(q["reason"] for q in bad if q["status"] == "invalid")
    if bad and all(q["status"] == "not_evaluated" for q in bad):
        return "not_evaluated", fallback
    return "not_available", fallback


def _member_distance(a, b, prepared, memo, requested):
    """Return a symmetric distance while binding it to these original member references."""
    refs = list(dict.fromkeys(a["source_refs"] + b["source_refs"]))
    if not requested:
        return base._quantity(None, FORM_DISTANCE_SCALE, refs, status="not_evaluated",
                              reason="group pair is outside the numeric request")
    key_a, shape_a, state_a, reason_a = prepared[a["member_id"]]
    key_b, shape_b, state_b, reason_b = prepared[b["member_id"]]
    if shape_a is None or shape_b is None:
        status, reason = _failure(
            [{"status": state_a, "reason": reason_a}, {"status": state_b, "reason": reason_b}],
            "complete selected Analysis surfaces are required for both original members")
        return base._quantity(None, FORM_DISTANCE_SCALE, refs, status=status, reason=reason)
    first, second = (shape_a, shape_b) if key_a <= key_b else (shape_b, shape_a)
    key = tuple(sorted((key_a, key_b)))
    try:
        value = memo.get(memo.distances, key, "form_comparisons", lambda: surface_distance(first, second))
    except (ValueError, FloatingPointError, np.linalg.LinAlgError) as error:
        return base._quantity(None, FORM_DISTANCE_SCALE, refs, status="invalid", reason=str(error))
    return base._quantity(value, FORM_DISTANCE_SCALE, refs)


def _assignment(a, b, relations, refs, requested, runtime):
    """Build the maximum-family assignment and retain both selected and missing evidence."""
    left, right = tuple(x["family"]["family_id"] for x in a), tuple(x["family"]["family_id"] for x in b)
    assignment = {"method": ASSIGNMENT_METHOD, "maximum_same_family_count": _same_count(left, right),
                  "same_family_count": None, "matches": None,
                  "unmatched_count_a": max(0, len(a) - len(b)),
                  "unmatched_count_b": max(0, len(b) - len(a))}
    status, reason, score = "computed", None, None
    if not requested:
        status, reason = "not_evaluated", "group pair is outside the numeric request"
    elif not a or not b:
        status, reason = "invalid", "composition requires two nonempty original groups"
    else:
        weights, missing = np.zeros((len(a), len(b))), []
        for (i, j), row in zip(np.ndindex(weights.shape), relations):
            eligible = _eligible(left, right, i, j, assignment["maximum_same_family_count"])
            row["composition_eligible"] = eligible
            if not eligible:
                continue
            size = _size_weight(row)
            if size is None or row["cF"]["value"] is None:
                missing.extend((row["cF"], *(row[f"r{dim}"] for dim in DIMS)))
            else:
                weights[i, j] = (1 - row["cF"]["value"]) * size
        if missing:
            status, reason = _failure(missing, "a potentially optimal composition edge lacks shape or positive extents")
        else:
            start = perf_counter()
            try:
                rows, cols, count = composition_assignment(weights, left, right)
                score = min(1., float(weights[rows, cols].sum()) / max(len(a), len(b)))
                assignment.update(same_family_count=count,
                                  matches=[{"member_a": a[i]["member_id"], "member_b": b[j]["member_id"],
                                            "same_family": left[i] is not None and left[i] == right[j],
                                            "edge_similarity": float(weights[i, j])} for i, j in zip(rows, cols)],
                                  unmatched_a=[x["member_id"] for i, x in enumerate(a) if i not in set(rows)],
                                  unmatched_b=[x["member_id"] for j, x in enumerate(b) if j not in set(cols)])
            except ValueError as error:
                status, reason = "invalid", str(error)
            runtime["composition_assignments"] = runtime.get("composition_assignments", 0) + 1
            runtime["composition_assignment_seconds"] = runtime.get("composition_assignment_seconds", 0.) + perf_counter() - start
    return base._quantity(score, COMPOSITION_SCALE, refs, status=status, reason=reason), assignment


def _pair(group_a, group_b, family, requested, prepared, memo, recipe):
    """Compare both original groups and keep the complete canonical member explanation."""
    a, b = group_a["members"], group_b["members"]
    group_ids = dict(group_a=group_a["group_id"], group_b=group_b["group_id"])
    refs = list(dict.fromkeys(group_a["source_refs"] + group_b["source_refs"]))
    relations = []
    for left in a:
        for right in b:
            cf = _member_distance(left, right, prepared, memo, requested)
            fa, fb = left["family"]["family_id"], right["family"]["family_id"]
            row = dict(**group_ids, member_a=left["member_id"], member_b=right["member_id"],
                       source_refs_a=left["source_refs"], source_refs_b=right["source_refs"], cF=cf,
                       family_relation="unknown" if fa is None or fb is None else "same" if fa == fb else "different")
            for dim in DIMS:
                if requested:
                    row[f"{dim}_A"], row[f"{dim}_B"] = left[dim], right[dim]
                    row[f"r{dim}"] = base._ratio(left[dim], right[dim])
                else:
                    reason = "group pair is outside the numeric request"
                    row[f"{dim}_A"] = _empty_dimensions(left["source_refs"], "not_evaluated", reason)[dim]
                    row[f"{dim}_B"] = _empty_dimensions(right["source_refs"], "not_evaluated", reason)[dim]
                    row[f"r{dim}"] = base._quantity(None, base.RATIO_SCALE, cf["source_refs"],
                                                    status="not_evaluated", reason=reason)
            relations.append(row)
    costs = [row["cF"] for row in relations]
    form = {"value": None, "transport_plan": None, "diagnostics": {}}
    if not requested:
        form.update(status="not_evaluated", reason="group pair is outside the numeric request")
    elif not a or not b:
        form.update(status="invalid", reason="shape transport requires two nonempty original groups")
    elif any(cost["value"] is None for cost in costs):
        status, reason = _failure(costs, "shape transport requires a surface comparison for all original members")
        form.update(status=status, reason=reason)
    else:
        # Family priority only constrains composition. Shape transport uses all cross-family edges too.
        start = perf_counter()
        form = base._balanced_transport(np.asarray([q["value"] for q in costs]).reshape(len(a), len(b)), recipe)
        memo.runtime["form_transports"] = memo.runtime.get("form_transports", 0) + 1
        memo.runtime["form_transport_seconds"] = memo.runtime.get("form_transport_seconds", 0.) + perf_counter() - start
        if form["status"] == "partial":
            form["status"] = "invalid"
        if form["value"] is not None:
            form["value"] = min(1., form["value"])
    form.update(scale_id=FORM_DISTANCE_SCALE, source_refs=refs, route="full_equal_member_transport",
                mass_a=[1 / len(a)] * len(a) if a else [], mass_b=[1 / len(b)] * len(b) if b else [],
                coverage={"requested_member_pairs": len(a) * len(b),
                          "computed_member_pairs": sum(q["value"] is not None for q in costs)},
                member_ids_a=[x["member_id"] for x in a], member_ids_b=[x["member_id"] for x in b])
    similarity = base._quantity(None if form["value"] is None else 1. - form["value"],
                                FORM_SIMILARITY_SCALE, refs, status=form["status"], reason=form["reason"])
    comp_similarity, assignment = _assignment(a, b, relations, refs, requested, memo.runtime)
    composition = {**base._composition(a, b), "family_composition": family, "assignment": assignment}
    return dict(**group_ids, composition=composition, form=form, form_similarity=similarity,
                composition_similarity=comp_similarity, relations=relations)


def calculate_group_form_scale_v4(groups, members, *, up, recipe, source_namespace, numeric_mode,
                                   pairs=None, numeric_pairs=(), runtime=None, reuse=True, prior_memo=None,
                                   source_fingerprint=None):
    """Compute the versioned trial evidence with an explicit, deterministic numeric scope."""
    if not isinstance(recipe, base.FormScaleRecipe):
        raise TypeError("recipe must be a validated FormScaleRecipe")
    up = np.asarray(up, dtype=float)
    if up.shape != (3,) or not np.isfinite(up).all() or abs(float(np.linalg.norm(up)) - 1) > 1e-12:
        raise ValueError("up must be a finite unit 3-vector")
    up = up / np.linalg.norm(up)
    groups = tuple(groups)
    facts, signatures, comparisons, requested, needed = plan_requests(
        groups, members, source_namespace=source_namespace, numeric_mode=numeric_mode,
        pairs=pairs, numeric_pairs=numeric_pairs)
    # Only a revisioned source identity can carry numerical facts across requests.
    memo = MetricMemo(reuse=reuse, runtime=runtime, prior=prior_memo if source_fingerprint else None)
    prepared, descriptions, outputs = {}, {}, {}
    # Prepare only members used by requested numeric pairs. Label facts are independent.
    member_rows = {}
    for key, fact in facts.items():
        member_rows[key], prepared[key] = _prepare(key, members.get(key), fact, key in needed, up, recipe,
                                                   source_fingerprint, memo)
    for group in sorted(groups, key=lambda item: item.id):
        ids = sorted(group.member_refs)
        rows = [member_rows[key] for key in ids]
        descriptions[group.id] = dict(group_id=group.id, member_ids=ids, member_count=len(ids), members=rows,
                                      source_refs=[group.source_id] if group.source_id else [],
                                      provenance=base._plain(group.provenance),
                                      type_counts=base._composition(rows, rows)["type_counts_a"],
                                      family_signature=signatures[group.id])
    for (a, b), proof in comparisons.items():
        identity = json.dumps([a, b], ensure_ascii=False, separators=(",", ":"))
        outputs[identity] = _pair(descriptions[a], descriptions[b], proof, (a, b) in requested,
                                  prepared, memo, recipe)
    return {"groups": descriptions, "pairs": outputs, "recipe": asdict(recipe),
            "diagnostics": {"algorithm": ALGORITHM, "dimension_method": base.DIMENSION_METHOD,
                            "family_method": FAMILY_METHOD, "assignment_method": ASSIGNMENT_METHOD,
                            "numeric_mode": numeric_mode, "requested_numeric_pair_count": len(requested),
                            "calibration": CALIBRATION, "surface_moment_order": DEGREE}}
