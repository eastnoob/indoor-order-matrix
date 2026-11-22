"""Compute fixed-Grid Gaussian comparison facts for original centroid roots."""

from __future__ import annotations

from collections.abc import Mapping
import math
from numbers import Real


ALGORITHM_VERSION = "grid-rooted-gaussian-recurrence/2"
NUMERICAL_RECIPE = {
    "kernel_sigma_bays": .25, "root_radius_bays": 1., "boundary_taper_bays": .25,
    "scales_bays": (1., .5, .25, .125),
    "support_policy": "complete-rectangle-two-span/1",
    "translation_policy": "nonzero-integer-2abs(tx)<=width-2abs(ty)<=height",
    "subdivision_translation_policy": "fixed-axial-one-step/1",
    "subdivision_continuation_policy": "joint-distinct-third-before-source-or-after-peer/1",
    "maximum_pair_terms": 20_000_000,
    "arithmetic_guard_epsilon_multiplier": 128,
}


class GaussianPositionUnavailable(ValueError):
    """Report an intact original scope without applicable numerical support."""


def _coordinates(value, label):
    """Validate numeric pairs before conversion can hide booleans or bad shapes."""
    if isinstance(value, (str, bytes, Mapping, set, frozenset)):
        raise ValueError(label + " must be finite numeric Nx2 coordinates")
    try:
        original_rows = list(value)
        if any(isinstance(row, (str, bytes, Mapping, set, frozenset)) for row in original_rows):
            raise ValueError("coordinate rows must be ordered numeric pairs")
        rows = [list(row) for row in original_rows]
    except (TypeError, ValueError) as error:
        raise ValueError(label + " must be finite numeric Nx2 coordinates") from error
    for row in rows:
        if len(row) != 2:
            raise ValueError(label + " must be finite numeric Nx2 coordinates")
        for number in row:
            try:
                valid = not isinstance(number, bool) and isinstance(number, Real) and math.isfinite(number)
            except OverflowError:
                valid = False
            if not valid:
                raise ValueError(label + " must be finite numeric Nx2 coordinates")
    return rows


def comparison_facts(points, origins):
    """Retain whole-bay and third-supported axial subdivision comparison facts.

    Applicability is limited to complete rectangular cell inventories. The
    fixed translation inventory never selects a root's home bay, so ordinary
    internal-axis crossings and translation ties keep continuous comparisons.
    """
    points, origins = _coordinates(points, "points"), _coordinates(origins, "origins")
    if (not origins or any(number != math.floor(number) for row in origins for number in row)
            or len({tuple(row) for row in origins}) != len(origins)):
        raise ValueError("origins must be unique integer cell coordinates")
    if len(points) < 2:
        raise GaussianPositionUnavailable("at_least_two_original_roots_are_required")
    scales = NUMERICAL_RECIPE["scales_bays"] if len(points) >= 3 else (1.,)
    planned = len(points) * (len(points) - 1) // 2 * len(points) ** 2 * len(scales)
    if planned > NUMERICAL_RECIPE["maximum_pair_terms"]:
        raise GaussianPositionUnavailable("gaussian_pair_term_resource_limit_exceeded")
    lower = [min(int(row[axis]) for row in origins) for axis in range(2)]
    upper = [max(int(row[axis]) for row in origins) + 1 for axis in range(2)]
    width, height = [last - first for first, last in zip(lower, upper)]
    if width * height != len(origins):
        raise GaussianPositionUnavailable("complete_rectangular_grid_cell_inventory_is_required")
    if any(float(number + 1) == float(number) or int(float(number)) != number
           for row in origins for number in row):
        raise GaussianPositionUnavailable("unit_grid_coordinates_are_not_representable_in_binary64")
    translations = [[x, y] for x in range(-(width // 2), width // 2 + 1)
                    for y in range(-(height // 2), height // 2 + 1) if x or y]
    if not translations:
        raise GaussianPositionUnavailable("no_supported_nonzero_grid_span")
    if any(not all(first < value < last for first, value, last in zip(lower, row, upper)) for row in points):
        raise GaussianPositionUnavailable("original_roots_must_be_strictly_inside_outer_grid_boundary")

    # Numerical libraries load only after strict input and bounded-work admission.
    import numpy as np
    from scipy.spatial.distance import cdist

    points, spans = np.asarray(points, dtype=float), np.asarray(translations, dtype=float)
    lower, upper = np.asarray(lower, dtype=float), np.asarray(upper, dtype=float)

    def clearance(values):
        """Use the actual rectangle's continuous clearance, including internal axes."""
        return np.maximum(np.minimum(values - lower, upper - values).min(axis=1), 0.)

    distances = cdist(points, points, "sqeuclidean")
    within = {h: np.exp(-distances / (2 * (NUMERICAL_RECIPE["kernel_sigma_bays"] * h) ** 2))
              for h in scales}
    original_clearance = clearance(points)
    pairs = []
    for i in range(len(points)):
        for j in range(i + 1, len(points)):
            p, q = points - points[i], points - points[j]
            # Both clouds share the same relative-coordinate mask; finite edges
            # cannot manufacture a difference between exact repeated multisets.
            source_clearance = np.minimum(original_clearance, clearance(p + points[j]))
            peer_clearance = np.minimum(clearance(q + points[i]), original_clearance)
            cross_distances = cdist(p, q, "sqeuclidean")
            branches = []
            for h in scales:
                sigma = NUMERICAL_RECIPE["kernel_sigma_bays"] * h
                radius = NUMERICAL_RECIPE["root_radius_bays"] * h
                taper = NUMERICAL_RECIPE["boundary_taper_bays"] * h
                a = np.clip(source_clearance / taper, 0, 1) * np.exp(-(p * p).sum(axis=1) / (2 * radius ** 2))
                b = np.clip(peer_clearance / taper, 0, 1) * np.exp(-(q * q).sum(axis=1) / (2 * radius ** 2))
                cross = np.exp(-cross_distances / (2 * sigma ** 2))
                candidates = spans if h == 1 else np.asarray(((h, 0), (-h, 0), (0, h), (0, -h)))
                residuals = ((candidates - (points[j] - points[i])) ** 2).sum(axis=1)
                continuation, third, side = 0., None, None
                if h == 1:
                    best = int(np.argmin(residuals))
                else:
                    # A third original occurrence must continue the same fixed step;
                    # joint minimization avoids discontinuous nearest-pair admission.
                    thirds = [index for index in range(len(points)) if index not in (i, j)]
                    expected = np.stack((points[i] - candidates, points[j] + candidates), axis=1)
                    continuation_terms = ((points[thirds][None, :, None, :] - expected[:, None, :, :]) ** 2).sum(axis=3)
                    energies = (residuals[:, None, None] + continuation_terms) / h ** 2
                    best, witness, continuation_side = np.unravel_index(int(np.argmin(energies)), energies.shape)
                    continuation = float(continuation_terms[best, witness, continuation_side])
                    third, side = thirds[witness], ("before_source", "after_peer")[continuation_side]
                branch = {"scale_bays": h, "source_norm2": float(a @ within[h] @ a),
                    "peer_norm2": float(b @ within[h] @ b), "cross_overlap": float(a @ cross @ b),
                    "registration_residual2": float(residuals[best]),
                    "translation": translations[int(best)] if h == 1 else candidates[best].tolist(),
                    "continuation_residual2": continuation, "third_index": third, "continuation_side": side,
                    "source_mass": float(a.sum()), "peer_mass": float(b.sum())}
                numeric = ("scale_bays", "source_norm2", "peer_norm2", "cross_overlap",
                           "registration_residual2", "continuation_residual2", "source_mass", "peer_mass")
                if any(not math.isfinite(branch[key]) or branch[key] < 0 for key in numeric):
                    raise GaussianPositionUnavailable("nonfinite_gaussian_comparison_facts")
                branches.append(branch)
            pair = {"i": i, "j": j, **branches[0], "subdivision_comparisons": branches[1:]}
            pairs.append(pair)
    return {"algorithm_version": ALGORITHM_VERSION, "numerical_recipe": dict(NUMERICAL_RECIPE),
        "pairs": pairs, "translations": translations,
        "dimensions": {"width": width, "height": height, "minimum_origin": lower.astype(int).tolist()},
        "scales_bays": list(scales), "planned_pair_terms": planned}


__all__ = ["ALGORITHM_VERSION", "NUMERICAL_RECIPE", "GaussianPositionUnavailable", "comparison_facts"]
