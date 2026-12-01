"""Probe encoding and yaw sensitivity on saved real furniture substitutes."""

from __future__ import annotations

import argparse
from dataclasses import replace
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import linear_sum_assignment, minimize_scalar
from scipy.spatial.distance import cdist

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from features.group_form_scale import (  # noqa: E402
    FormScaleRecipe, _point_form, _prepare_member, _yaw_matrix, calculate_group_form_scale,
)
from features.group_form_scale_evidence_package import _geometry_from_payload  # noqa: E402
from features.scene_contract import AuthoredGroup  # noqa: E402


def saved_groups(path):
    """Recover the original members, groups and recipe from a saved source receipt."""
    source = path.read_bytes()
    cache = json.loads(source)
    groups, members, context = [], {}, None
    for envelope in cache["raw_output"]["source_envelopes"]:
        observation = envelope["value"]["channels"][0]["observation"]
        groups.append(AuthoredGroup.from_dict(observation["group"]))
        current = observation["context"]
        if context is not None and current != context:
            raise ValueError("saved source envelopes disagree on the analysis context")
        context = current
        for payload in observation["members"]:
            members[payload["member_id"]] = payload
    return groups, members, context, hashlib.sha256(source).hexdigest()


def canonical_faces(mesh):
    """Canonicalize only the physical corners and order of existing triangles."""
    # Coordinate keys survive vertex renumbering and triangle winding changes.
    vertices = mesh.vertices
    faces = [tuple(sorted(face, key=vertices.__getitem__)) for face in mesh.triangle_indices]
    faces.sort(key=lambda face: tuple(vertices[index] for index in face))
    return replace(mesh, triangle_indices=tuple(faces))


def renumber(mesh):
    """Reverse vertex numbering and remap triangle references without changing faces."""
    last = len(mesh.vertices) - 1
    return replace(mesh, vertices=mesh.vertices[::-1], triangle_indices=tuple(
        tuple(last - index for index in face) for face in mesh.triangle_indices
    ))


def subdivide(mesh):
    """Split each physical triangle into four coplanar triangles with equal total area."""
    vertices, faces = list(mesh.vertices), []
    for a, b, c in mesh.triangle_indices:
        midpoints = [tuple((x + y) / 2 for x, y in zip(vertices[u], vertices[v]))
                     for u, v in ((a, b), (b, c), (c, a))]
        ab, bc, ca = range(len(vertices), len(vertices) + 3)
        vertices.extend(midpoints)
        faces.extend(((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)))
    return replace(mesh, vertices=tuple(vertices), triangle_indices=tuple(faces))


def alter(member, transform):
    """Apply an encoding change to each selected Analysis mesh in one member."""
    return replace(member, meshes=tuple(transform(mesh) for mesh in member.meshes))


def fixed_yaw_cost(left, right, up, yaw):
    """Evaluate the existing point assignment objective at an explicit yaw."""
    costs = cdist(left, right @ _yaw_matrix(up, yaw).T)
    rows, columns = linear_sum_assignment(costs)
    return float(costs[rows, columns].mean())


def refined_yaw(left, right, form, up, recipe):
    """Probe a local angle refinement around the best existing grid result."""
    a, b = [np.asarray(item["sampling"]["normalized_points"]) for item in (left, right)]
    yaw = form["diagnostics"]["best_yaw_rad"]
    step = 2 * math.pi / recipe.yaw_steps
    result = minimize_scalar(lambda angle: fixed_yaw_cost(a, b, up, angle),
                             method="bounded", bounds=(yaw - step, yaw + step),
                             options={"xatol": 1e-12})
    if not result.success:
        raise ValueError("local yaw refinement did not converge")
    return min(form["value"], float(result.fun))


def member_form(a, b, up, recipe):
    """Return checked member form and its two prepared geometry records."""
    pa, pb = [_prepare_member(member.member_id, member, up, recipe) for member in (a, b)]
    form = _point_form(pa, pb, up, recipe)
    if form["status"] != "computed":
        raise ValueError(form["reason"])
    return form, pa, pb


def case_results(member, up, recipe):
    """Compare alternate encodings of one real furniture instance."""
    angle = math.pi / recipe.yaw_steps
    yawn = _yaw_matrix(up, angle)
    transforms = {
        "reverse_faces": lambda mesh: replace(mesh, triangle_indices=mesh.triangle_indices[::-1]),
        "cycle_corners": lambda mesh: replace(mesh, triangle_indices=tuple(
            (b, c, a) for a, b, c in mesh.triangle_indices)),
        "renumber_vertices": renumber,
        "subdivide_faces": subdivide,
        "rotate_between_yaw_steps": lambda mesh: replace(mesh, vertices=tuple(
            map(tuple, np.asarray(mesh.vertices) @ yawn.T))),
    }
    canonical = alter(member, canonical_faces)
    results = {}
    for name, transform in transforms.items():
        changed = alter(member, transform)
        form, pa, pb = member_form(member, changed, up, recipe)
        # Store both controls separately: sorting faces and refining yaw address different errors.
        canonical_form = member_form(canonical, alter(changed, canonical_faces), up, recipe)[0]
        results[name] = {"baseline_cF": form["value"], "canonical_faces_cF": canonical_form["value"]}
        if name == "rotate_between_yaw_steps":
            results[name]["local_yaw_refinement_cF"] = refined_yaw(pa, pb, form, up, recipe)
        if name == "subdivide_faces":
            expanded = replace(recipe, sample_count=4 * recipe.sample_count)
            results[name]["four_times_samples_cF"] = member_form(member, changed, up, expanded)[0]["value"]
            areas = [item["sampling"]["surface_area"] for item in (pa, pb)]
            results[name]["surface_area_delta_m2"] = areas[1] - areas[0]
    return results


def group_form(groups, members, up, recipe):
    """Compute both candidate scores through the real two-group kernel output."""
    result = calculate_group_form_scale(groups, members, up=up, recipe=recipe)
    pair = next(iter(result["pairs"].values()))
    a, b = (result["groups"][pair[key]]["members"] for key in ("group_a", "group_b"))
    index_a, index_b = ({member["member_id"]: i for i, member in enumerate(group)} for group in (a, b))
    member_scores = np.empty((len(a), len(b)))
    for row in pair["relations"]:
        # Use the agreed shape/size/count recipe with zero model weight for this control.
        ratios = [row[key]["value"] for key in ("rH", "rL", "rW")]
        size_similarity = math.prod(min(r, 1 / r) for r in ratios) ** (1 / 3)
        shape_similarity = 1 - row["cF"]["value"] / math.sqrt(2)
        member_scores[index_a[row["member_a"]], index_b[row["member_b"]]] = shape_similarity * size_similarity
    rows, columns = linear_sum_assignment(member_scores, maximize=True)
    return {"shape_similarity": 1 - pair["form"]["value"] / math.sqrt(2),
            "composition_similarity_model_weight_zero": float(member_scores[rows, columns].sum() / max(len(a), len(b)))}


def surface_moments(member):
    """Integrate area, centroid and covariance exactly over the supplied triangles."""
    triangles = np.concatenate([np.asarray(mesh.vertices)[np.asarray(mesh.triangle_indices)]
                                for mesh in member.meshes])
    # Translate the integration origin before subtracting centroid products.
    offset = triangles[0, 0].copy()
    triangles -= offset
    sides = triangles[:, 1:] - triangles[:, :1]
    area = np.linalg.norm(np.cross(sides[:, 0], sides[:, 1]), axis=1) / 2
    first = triangles.sum(axis=1)
    # The triangle barycentric second moments are 1/6 on and 1/12 off the diagonal.
    norms = first[:, :, None] * first[:, None, :] + np.einsum("nki,nkj->nij", triangles, triangles)
    centroid = (area @ first) / (3 * area.sum())
    second = np.einsum("n,nij->ij", area, norms) / (12 * area.sum())
    return float(area.sum()), centroid + offset, second - np.outer(centroid, centroid)


def moment_control(member):
    """Provide an independent same-surface check and a deliberately coarse shape signature."""
    subdivided = alter(member, subdivide)
    area, center, covariance = surface_moments(member)
    new_area, new_center, new_covariance = surface_moments(subdivided)
    return {
        "subdivision_area_delta_m2": abs(area - new_area),
        "subdivision_centroid_max_delta_m": float(np.max(np.abs(center - new_center))),
        "subdivision_covariance_max_delta_m2": float(np.max(np.abs(covariance - new_covariance))),
        "normalized_covariance_eigenvalues": (np.linalg.eigvalsh(covariance) / np.trace(covariance)).tolist(),
    }


def main():
    """Write a JSON receipt for the smoke replay and three representative real models."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", type=Path, required=True)
    parser.add_argument("--scene", type=Path, required=True)
    parser.add_argument("--selection", type=Path, required=True, help="Saved static source values with verified nominal type names")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    groups, smoke_payloads, context, smoke_sha = saved_groups(args.smoke)
    recipe = FormScaleRecipe(**context["recipe"])
    up = np.asarray(context["up"], dtype=float)
    smoke = {key: _geometry_from_payload(payload) for key, payload in smoke_payloads.items()}
    chosen = max(smoke, key=lambda key: sum(len(m.triangle_indices) for m in smoke[key].meshes))
    tied = sorted(key for key, value in smoke.items()
                  if sum(len(m.triangle_indices) for m in value.meshes)
                  == sum(len(m.triangle_indices) for m in smoke[chosen].meshes))
    def reorder(member):
        """Reverse face records within each existing proxy part."""
        return alter(member, lambda mesh: replace(mesh, triangle_indices=mesh.triangle_indices[::-1]))

    smoke_summary = {
        "group_ids": [group.id for group in groups],
        "baseline": group_form(groups, smoke, up, recipe),
        "reverse_faces": {key: group_form(groups, {**smoke, key: reorder(smoke[key])}, up, recipe) for key in tied},
    }

    _, scene_payloads, scene_context, scene_sha = saved_groups(args.scene)
    if scene_context["recipe"] != context["recipe"] or scene_context["up"] != context["up"]:
        raise ValueError("smoke and full scene differ in shape recipe or vertical direction")
    selection_bytes = args.selection.read_bytes()
    rows = json.loads(selection_bytes.decode("utf-8-sig"))["nominal_type_key"]
    models = {}
    for item in rows:
        ids = sorted(item["member_ids"])
        selected = [chosen] + [key for key in ids if key != chosen] if chosen in ids else ids
        models[item["name"]] = [_geometry_from_payload(scene_payloads[key]) for key in selected[:2]]
        if len(models[item["name"]]) != 2 or any(member.type_ref != item["type_ref"] for member in models[item["name"]]):
            raise ValueError("saved nominal model selection does not match the source envelopes")
    cases = {name: {"member_id": pair[0].member_id, "controls": case_results(pair[0], up, recipe),
                    "surface_moment_control": moment_control(pair[0])}
             for name, pair in models.items()}
    names = sorted(models)
    contrasts = []
    for i, name_a in enumerate(names):
        for name_b in names[i:]:
            a = models[name_a][0]
            b = models[name_b][int(name_a == name_b)]
            raw = member_form(a, b, up, recipe)[0]["value"]
            stable = member_form(alter(a, canonical_faces), alter(b, canonical_faces), up, recipe)[0]["value"]
            contrasts.append({"types": [name_a, name_b], "members": [a.member_id, b.member_id],
                              "baseline_cF": raw, "canonical_faces_cF": stable})
    result = {"smoke_source_sha256": smoke_sha, "scene_source_sha256": scene_sha,
              "selection_sha256": hashlib.sha256(selection_bytes).hexdigest(),
              "recipe": context["recipe"], "smoke_group_shape_score": smoke_summary,
              "same_member_cases": cases, "real_pair_contrasts": contrasts}
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()

