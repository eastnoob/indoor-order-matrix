"""Explore exact surface moments and yaw alignment against saved real furniture."""

from __future__ import annotations

import argparse
from dataclasses import replace
import hashlib
from itertools import combinations_with_replacement
import json
import math
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import linear_sum_assignment

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from features.group_form_scale import (  # noqa: E402
    FormScaleRecipe, _balanced_transport, _horizontal_basis, _yaw_matrix,
)
from features.group_form_scale_evidence_package import _geometry_from_payload  # noqa: E402
from scripts.design.group_level.probe_group_form_scale_shape_stability import (  # noqa: E402
    alter, renumber, saved_groups, subdivide, surface_moments,
)

DEGREES = (2, 4, 6)
TAU = 2 * math.pi


def quadrature(order=4):
    """Build a unit-mass triangle rule through total polynomial degree six."""
    nodes, weights = np.polynomial.legendre.leggauss(order)
    u, v = np.meshgrid((nodes + 1) / 2, (nodes + 1) / 2, indexing="ij")
    # The Duffy map supplies a (1-u) Jacobian. Four Gauss nodes integrate its
    # degree-seven terms, so equivalent subdivision gives the same integrals.
    barycentric = np.stack(((1 - u) * (1 - v), u, (1 - u) * v), axis=-1).reshape(-1, 3)
    triangle_weights = (np.outer(weights, weights) * (1 - u) / 2).ravel()
    return barycentric, triangle_weights


def moment_terms():
    """Index all entries of the symmetric tensors in a complex circular basis."""
    exponents, degrees, spins, multiplicities = [], [], [], []
    for degree in range(2, max(DEGREES) + 1):
        for indexes in combinations_with_replacement(range(3), degree):
            powers = tuple(indexes.count(axis) for axis in range(3))
            exponents.append(powers)
            degrees.append(degree)
            spins.append(powers[0] - powers[1])
            # Restore the full tensor Frobenius norm from its unique entries.
            multiplicities.append(math.sqrt(math.factorial(degree) / math.prod(
                math.factorial(power) for power in powers)))
    return np.asarray(exponents), np.asarray(degrees), np.asarray(spins), np.asarray(multiplicities)


def surface_signature(member, basis, rule, terms):
    """Integrate centered, dimensionless surface tensors without drawing random points."""
    if not member.complete or any(mesh.units != "m" or not mesh.triangle_indices for mesh in member.meshes):
        raise ValueError(f"unqualified saved Analysis surface for {member.member_id}")
    triangles = np.concatenate([np.asarray(mesh.vertices)[np.asarray(mesh.triangle_indices)]
                                for mesh in member.meshes])
    offset = triangles[0, 0].copy()
    triangles = (triangles - offset) @ basis.T
    sides = triangles[:, 1:] - triangles[:, :1]
    areas = np.linalg.norm(np.cross(sides[:, 0], sides[:, 1]), axis=1) / 2
    if not np.isfinite(areas).all() or np.any(areas <= 0):
        raise ValueError(f"invalid Analysis surface for {member.member_id}")
    area_weights = areas / areas.sum()
    center = area_weights @ triangles.mean(axis=1)
    triangles -= center
    # On a triangle the maximum distance to the centroid occurs at a vertex.
    # The radius therefore bounds every tensor and survives exact subdivision.
    radius = float(np.max(np.linalg.norm(triangles, axis=2)))
    if not math.isfinite(radius) or radius <= 0:
        raise ValueError(f"invalid surface radius for {member.member_id}")
    barycentric, triangle_weights = rule
    points = np.einsum("qk,nki->nqi", barycentric, triangles).reshape(-1, 3) / radius
    masses = (area_weights[:, None] * triangle_weights).ravel()
    horizontal = (points[:, 0] + 1j * points[:, 1]) / math.sqrt(2)
    coordinates = np.column_stack((horizontal, horizontal.conj(), points[:, 2]))
    powers = np.stack([coordinates ** degree for degree in range(max(DEGREES) + 1)])
    exponents, _, _, multiplicities = terms
    # In the circular basis yaw changes each component by one complex phase.
    moments = [np.dot(masses, powers[a, :, 0] * powers[b, :, 1] * powers[c, :, 2])
               for a, b, c in exponents]
    return np.asarray(moments) * multiplicities


def yaw_distance(left, right, spins, degree, *, verify=False):
    """Minimize tensor distance over one continuous proper horizontal rotation."""
    products = left.conj() * right
    harmonics = np.asarray([products[spins == spin].sum() for spin in range(-degree, degree + 1)])
    indices = np.arange(-degree, degree + 1)
    # The objective is a degree-d trigonometric polynomial. Its stationary
    # angles are among the roots of its Laurent derivative on the unit circle.
    derivative = 1j * indices * harmonics
    largest = float(np.max(np.abs(derivative)))
    positive = np.flatnonzero(np.abs(derivative) > 1e-15 * largest)
    angles = np.array([0.])
    if largest and len(positive) > 1:
        polynomial = derivative[positive[0]:positive[-1] + 1]
        roots = np.roots(polynomial[::-1])
        # Project all finite nonzero roots. Extra angles are feasible and
        # protect against a stationary root drifting slightly off the circle.
        angles = np.r_[angles, np.angle(roots[np.isfinite(roots) & (np.abs(roots) > 0)])]
    per_angle = np.linalg.norm(left - np.exp(1j * angles[:, None] * spins) * right, axis=1)
    distance = float(per_angle.min() / (2 * math.sqrt(degree - 1)))
    if verify:
        grid = np.arange(720) * TAU / 720
        grid_best = float(np.linalg.norm(left - np.exp(1j * grid[:, None] * spins) * right,
                                        axis=1).min() / (2 * math.sqrt(degree - 1)))
        return distance, max(0., distance - grid_best)
    return distance


def measure(a, b, terms, *, verify=False):
    """Compare the same two surface signatures at three nested detail levels."""
    _, degrees, spins, _ = terms
    costs, grid_checks = {}, {}
    for degree in DEGREES:
        mask = degrees <= degree
        value = yaw_distance(a[mask], b[mask], spins[mask], degree, verify=verify)
        if verify:
            costs[str(degree)], grid_checks[str(degree)] = value
        else:
            costs[str(degree)] = value
    return costs, grid_checks


def covariance_oracle(member, signature, terms):
    """Cross-check second-order quadrature against closed-form triangle covariance."""
    _, center, covariance = surface_moments(member)
    vertices = np.concatenate([np.asarray(mesh.vertices) for mesh in member.meshes])
    radius_squared = float(np.max(np.sum((vertices - center) ** 2, axis=1)))
    degree_two = terms[1] == 2
    # Frobenius norm is preserved by the complex basis and tensor multiplicities.
    return abs(float(np.linalg.norm(signature[degree_two])) - float(np.linalg.norm(covariance)) / radius_squared)


def change_encoding(member, theta, up):
    """Return paired controls with identical real geometry under each operation."""
    def reorder(mesh):
        """Reverse triangle records and cycle triangle corners."""
        reversed_faces = tuple((b, c, a) for a, b, c in mesh.triangle_indices[::-1])
        return renumber(replace(mesh, triangle_indices=reversed_faces))

    angle_matrix = _yaw_matrix(up, math.radians(theta))

    def rotate(mesh):
        """Change only the horizontal placement of the same furniture geometry."""
        vertices = tuple(map(tuple, np.asarray(mesh.vertices) @ angle_matrix.T))
        return replace(mesh, vertices=vertices)

    # A saved single-mesh substitute can be represented in two mesh records
    # without altering any surface or its multiplicity.
    first, *remaining = member.meshes
    midpoint = len(first.triangle_indices) // 2
    parts = (
        replace(first, id=f"{first.id}:audit-a", triangle_indices=first.triangle_indices[:midpoint]),
        replace(first, id=f"{first.id}:audit-b", triangle_indices=first.triangle_indices[midpoint:]),
        *remaining,
    ) if midpoint else member.meshes

    return {
        "encoding": alter(member, reorder),
        "subdivision": alter(member, subdivide),
        f"yaw_{theta:g}": alter(member, rotate),
        f"subdivision_yaw_{theta:g}": alter(alter(member, subdivide), rotate),
        "repartition_and_reorder_parts": replace(member, meshes=parts[::-1]),
    }


def pair_costs(pair, signatures, terms, memo):
    """Read real members and replace only the form component in the probe."""
    edges = {}
    for row in pair["relations"]["rows"]:
        a, b = row["member_a"], row["member_b"]
        key = tuple(sorted((a, b)))
        if key not in memo:
            memo[key] = measure(signatures[key[0]], signatures[key[1]], terms)[0]
        ratios = [row[name] for name in ("rH", "rL", "rW")]
        if any(quantity["status"] != "computed" or quantity["value"] <= 0 for quantity in ratios):
            raise ValueError(f"unqualified saved dimension ratio for {a}/{b}")
        size = math.prod(min(q["value"], 1 / q["value"]) for q in ratios) ** (1 / 3)
        edges[a, b] = (size, memo[key], row["cF"]["value"] / math.sqrt(2))
    return edges


def group_result(a, b, edges, recipe):
    """Preserve equal member masses for shape and one match per member for composition."""
    sizes = np.array([[edges[x, y][0] for y in b] for x in a])
    results = {}
    for degree in DEGREES:
        method = str(degree)
        distances = np.array([[edges[x, y][1][method] for y in b] for x in a])
        transport = _balanced_transport(distances, recipe)
        if transport["status"] != "computed":
            raise ValueError(transport["reason"])
        scores = (1 - distances) * sizes
        rows, cols = linear_sum_assignment(scores, maximize=True)
        results[method] = {
            "shape_distance": transport["value"],
            "composition_similarity_model_weight_zero": float(scores[rows, cols].sum() / max(len(a), len(b))),
        }
    baseline = np.array([[edges[x, y][2] for y in b] for x in a])
    scores = (1 - baseline) * sizes
    rows, cols = linear_sum_assignment(scores, maximize=True)
    results["baseline_composition_similarity_model_weight_zero"] = float(scores[rows, cols].sum() / max(len(a), len(b)))
    return results


def group_control(pair, members, signatures, source_members, basis, rule, terms, up, recipe):
    """Recheck both scores after equivalent geometry edits on an original group pair."""
    a, b = (source_members[pair[key]] for key in ("group_a", "group_b"))
    baseline = group_result(a, b, pair_costs(pair, signatures, terms, {}), recipe)
    controls = {}
    for key in sorted(set(a) | set(b)):
        changes = change_encoding(members[key], 27, up)
        for case in ("encoding", "subdivision_yaw_27"):
            changed = surface_signature(changes[case], basis, rule, terms)
            edges = pair_costs(pair, {**signatures, key: changed}, terms, {})
            updated = group_result(a, b, edges, recipe)
            controls[f"{key}|{case}"] = {
                method: {score: abs(value - baseline[method][score]) for score, value in scores.items()}
                for method, scores in updated.items() if method != "baseline_composition_similarity_model_weight_zero"
            }
    return {"baseline": baseline, "absolute_deltas": controls}


def ranges(values):
    """Record observed extrema and median without defining a similarity threshold."""
    sample = np.asarray(values, dtype=float)
    return {"n": len(sample), "min": float(sample.min()), "median": float(np.median(sample)),
            "max": float(sample.max())}


def run(source, selection):
    """Replay all saved group pairs and retain both controls and label-stratified evidence."""
    groups, payloads, context, scene_sha = saved_groups(source)
    data = selection.read_bytes()
    saved = json.loads(data.decode("utf-8-sig"))
    saved_groups_by_id = {group["id"]: group for group in saved["groups"]}
    members = {key: _geometry_from_payload(value) for key, value in payloads.items()}
    if {group.id for group in groups} != set(saved_groups_by_id):
        raise ValueError("saved group IDs differ between sources")
    source_members = {group.id: tuple(group.member_refs) for group in groups}
    for key, group in saved_groups_by_id.items():
        if set(source_members[key]) != {m["id"] for m in group["members"]}:
            raise ValueError(f"saved membership differs for {key}")
        for member in group["members"]:
            if members[member["id"]].type_ref != member["type_ref"]:
                raise ValueError(f"saved nominal type differs for {member['id']}")
    up = np.asarray(context["up"])
    basis = np.asarray((*_horizontal_basis(up), up))
    rule, terms = quadrature(), moment_terms()
    signatures = {key: surface_signature(member, basis, rule, terms) for key, member in members.items()}
    labels = {row["type_ref"]: row["name"] for row in saved["nominal_type_key"]}
    # Hold the sample rule fixed across the three families: first two stable IDs per type.
    exemplar_ids = {row["name"]: sorted(row["member_ids"])[:2] for row in saved["nominal_type_key"]}
    covariance_residuals = {key: covariance_oracle(members[key], signatures[key], terms)
                            for ids in exemplar_ids.values() for key in ids}
    higher_order_rule = quadrature(6)
    quadrature_residuals = {
        key: float(np.max(np.abs(signatures[key] - surface_signature(members[key], basis, higher_order_rule, terms))))
        for ids in exemplar_ids.values() for key in ids
    }
    controls = {}
    for model, ids in exemplar_ids.items():
        for key in ids:
            for angle in (5, 27, 111):
                for case, changed in change_encoding(members[key], angle, up).items():
                    tag = f"{key}|{case}"
                    if tag in controls:
                        continue
                    signature = surface_signature(changed, basis, rule, terms)
                    costs, checks = measure(signatures[key], signature, terms, verify=True)
                    controls[tag] = {"model": model, "case": case, "distance": costs, "grid_excess": checks,
                                     "source_parts": len(members[key].meshes), "changed_parts": len(changed.meshes)}
    # Rotate only one side of distinct real pairs. This checks nonzero optima,
    # where self-rotation alone cannot reveal missed angular modes.
    contrast_controls = []
    for a, b in combinations_with_replacement(sorted(exemplar_ids), 2):
        key_a, key_b = exemplar_ids[a][0], exemplar_ids[b][int(a == b)]
        base, checks = measure(signatures[key_a], signatures[key_b], terms, verify=True)
        rotated = change_encoding(members[key_b], 27, up)["yaw_27"]
        rotated_cost, rotated_checks = measure(signatures[key_a], surface_signature(rotated, basis, rule, terms),
                                               terms, verify=True)
        contrast_controls.append({"types": [a, b], "members": [key_a, key_b], "distance": base,
                                  "yaw_27_distance": rotated_cost, "grid_excess": checks,
                                  "yaw_27_grid_excess": rotated_checks})
    recipe = FormScaleRecipe(**context["recipe"])
    smoke_pair = next(pair for pair in saved["pairs"] if {
        saved_groups_by_id[pair[key]]["label"] for key in ("group_a", "group_b")
    } == {"G01", "G02"})
    smoke = group_control(smoke_pair, members, signatures, source_members, basis, rule, terms, up, recipe)
    memo, output = {}, []
    for pair in saved["pairs"]:
        group_ids = (pair["group_a"], pair["group_b"])
        a, b = (source_members[key] for key in group_ids)
        edges = pair_costs(pair, signatures, terms, memo)
        if set(edges) != {(x, y) for x in a for y in b}:
            raise ValueError(f"saved pairs lack the complete Cartesian rows for {group_ids}")
        output.append({"groups": [saved_groups_by_id[key]["label"] for key in group_ids],
                       "group_ids": group_ids, "baseline_shape_distance": pair["form"]["observation"] / math.sqrt(2),
                       "results": group_result(a, b, edges, recipe)})
    distributions = {}
    for (a, b), distances in memo.items():
        family_pair = " / ".join(sorted(labels[members[key].type_ref] for key in (a, b)))
        distributions.setdefault(family_pair, []).append(distances)
    group_distributions = {}
    for row in output:
        ga, gb = (saved_groups_by_id[key] for key in row["group_ids"])
        nominal = " / ".join(sorted(g["display"]["nominal_composition_id"] for g in (ga, gb)))
        group_distributions.setdefault(nominal, []).append(row)
    return {
        "source_cache_sha256": scene_sha,
        "selection_sha256": hashlib.sha256(data).hexdigest(),
        "scope": {"groups": len(groups), "members": len(members), "group_pairs": len(output),
                  "member_rows": sum(len(pair["relations"]["rows"]) for pair in saved["pairs"]),
                  "unique_member_pairs": len(memo)},
        "degrees": DEGREES, "same_surface_controls": list(controls.values()), "real_pair_controls": contrast_controls,
        "second_moment_covariance_absolute_residuals": covariance_residuals,
        "four_by_four_vs_six_by_six_rule_max_absolute_residuals": quadrature_residuals,
        "G01_G02_same_surface_group_control": smoke,
        "member_distance_by_nominal_types": {
            name: {str(d): ranges([row[str(d)] for row in rows]) for d in DEGREES}
            for name, rows in sorted(distributions.items())
        },
        "group_by_nominal_compositions": {
            name: {str(d): {
                key: ranges([row["results"][str(d)][key] for row in rows])
                for key in ("shape_distance", "composition_similarity_model_weight_zero")
            } for d in DEGREES} for name, rows in sorted(group_distributions.items())
        },
        "group_pairs": output,
    }


def main():
    """Write a reproducible local research receipt for the selected saved sources."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path, required=True)
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.scene, args.selection)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()

