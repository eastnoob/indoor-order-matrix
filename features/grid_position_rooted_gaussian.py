"""Compute fixed-Grid Gaussian comparison facts for original centroid roots."""

from __future__ import annotations

from collections.abc import Mapping
import math
from numbers import Real


ALGORITHM_VERSION = "grid-rooted-gaussian-recurrence/1"
NUMERICAL_RECIPE = {
    "kernel_sigma_bays": .25, "root_radius_bays": 1., "boundary_taper_bays": .25,
    "support_policy": "complete-rectangle-two-span/1",
    "translation_policy": "nonzero-integer-2abs(tx)<=width-2abs(ty)<=height",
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
    """Retain every root pair, both self terms and its nearest fixed Grid span.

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
    planned = len(points) * (len(points) - 1) // 2 * len(points) ** 2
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
    sigma = NUMERICAL_RECIPE["kernel_sigma_bays"]
    radius = NUMERICAL_RECIPE["root_radius_bays"]
    taper = NUMERICAL_RECIPE["boundary_taper_bays"]

    def clearance(values):
        """Use the actual rectangle's continuous clearance, including internal axes."""
        return np.maximum(np.minimum(values - lower, upper - values).min(axis=1), 0.)

    within = np.exp(-cdist(points, points, "sqeuclidean") / (2 * sigma ** 2))
    original_clearance = clearance(points)
    pairs = []
    for i in range(len(points)):
        for j in range(i + 1, len(points)):
            p, q = points - points[i], points - points[j]
            # Both clouds share the same relative-coordinate mask; finite edges
            # cannot manufacture a difference between exact repeated multisets.
            a = np.clip(np.minimum(original_clearance, clearance(p + points[j])) / taper, 0, 1)
            b = np.clip(np.minimum(clearance(q + points[i]), original_clearance) / taper, 0, 1)
            a *= np.exp(-(p * p).sum(axis=1) / (2 * radius ** 2))
            b *= np.exp(-(q * q).sum(axis=1) / (2 * radius ** 2))
            cross = np.exp(-cdist(p, q, "sqeuclidean") / (2 * sigma ** 2))
            residuals = ((spans - (points[j] - points[i])) ** 2).sum(axis=1)
            best = int(np.argmin(residuals))
            pair = {"i": i, "j": j, "source_norm2": float(a @ within @ a),
                "peer_norm2": float(b @ within @ b), "cross_overlap": float(a @ cross @ b),
                "registration_residual2": float(residuals[best]), "translation": translations[best],
                "source_mass": float(a.sum()), "peer_mass": float(b.sum())}
            if any(not math.isfinite(value) or value < 0 for key, value in pair.items()
                   if key not in {"i", "j", "translation"}):
                raise GaussianPositionUnavailable("nonfinite_gaussian_comparison_facts")
            pairs.append(pair)
    return {"algorithm_version": ALGORITHM_VERSION, "numerical_recipe": dict(NUMERICAL_RECIPE),
        "pairs": pairs, "translations": translations,
        "dimensions": {"width": width, "height": height, "minimum_origin": lower.astype(int).tolist()},
        "planned_pair_terms": planned}


__all__ = ["ALGORITHM_VERSION", "NUMERICAL_RECIPE", "GaussianPositionUnavailable", "comparison_facts"]
