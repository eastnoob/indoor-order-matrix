"""Probe Grid-registered rooted Gaussian point-multiset comparisons.

This research script has no production callers. It reads retained atlas anchors,
never regenerates geometry, and writes an exclusive-create numerical receipt.
The fixed bandwidths are experimental model choices, not architectural rules.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import shapely
from scipy.spatial.distance import cdist
from shapely.geometry import box


ROOT = Path(__file__).resolve().parents[3]
ATLAS_SOURCE = ROOT / "outputs/design/scene_grid_relation_ifc/run_20261121_observed_peer_v2/processed-9ead675be83c5514a0c8ffd30e66ab8b3e6a5e3e18f53e6cdc1cae47e2f3ba84.json"
RECIPE = {"kernel_sigma_bays": .25, "root_radius_bays": 1., "boundary_taper_bays": .25}


def require(condition, message):
    """Keep evidence checks active even when Python optimization is enabled."""
    if not condition:
        raise ValueError(message)


def clearance(points, domain):
    """Measure continuous interior support of the actual finite cell union."""
    geometries = shapely.points(points)
    return np.where(shapely.contains(domain, geometries),
                    shapely.distance(geometries, domain.boundary), 0.)


def comparison_facts(points, origins, *, sigma=.25, radius=1., taper=.25):
    """Return Gaussian self/cross overlaps and Grid registration for all roots.

    All distinct original root pairs are retained. A common relative-coordinate
    observation window uses the minimum clearance to both translated actual
    domains. No home bay, hard neighbor selection or free registration is used.
    """
    points, origins = np.asarray(points, float), np.asarray(origins, float)
    require(points.ndim == 2 and points.shape[1] == 2 and len(points) > 1
            and np.isfinite(points).all(), "finite Nx2 points with N>1 required")
    require(origins.ndim == 2 and origins.shape[1] == 2 and len(origins) > 1
            and np.isfinite(origins).all() and np.equal(origins, np.floor(origins)).all()
            and len({tuple(p) for p in origins}) == len(origins), "unique integer cell origins required")
    require(all(np.isfinite(v) and v > 0 for v in (sigma, radius, taper)), "positive fixed scales required")
    domain = shapely.union_all([box(x, y, x + 1, y + 1) for x, y in origins])
    require(np.all(clearance(points, domain) > 0), "roots must be strictly inside the actual outer domain")
    translations = np.asarray(sorted({tuple(b - a) for a in origins for b in origins
                                      if not np.array_equal(a, b)}))
    within = np.exp(-cdist(points, points, "sqeuclidean") / (2 * sigma * sigma))
    pairs = []
    for i in range(len(points)):
        for j in range(i + 1, len(points)):
            p, q = points - points[i], points - points[j]
            # Both clouds use the same mask in relative coordinates, so finite
            # clipping cannot manufacture a difference for an exact repeat.
            a = np.clip(np.minimum(clearance(p + points[i], domain),
                                   clearance(p + points[j], domain)) / taper, 0, 1)
            b = np.clip(np.minimum(clearance(q + points[i], domain),
                                   clearance(q + points[j], domain)) / taper, 0, 1)
            a *= np.exp(-(p * p).sum(axis=1) / (2 * radius * radius))
            b *= np.exp(-(q * q).sum(axis=1) / (2 * radius * radius))
            cross = np.exp(-cdist(p, q, "sqeuclidean") / (2 * sigma * sigma))
            aa, bb, ab = float(a @ within @ a), float(b @ within @ b), float(a @ cross @ b)
            residuals = ((translations - (points[j] - points[i])) ** 2).sum(axis=1)
            best = int(np.argmin(residuals))
            pairs.append({"i": i, "j": j, "source_norm2": aa, "peer_norm2": bb,
                          "cross_overlap": ab, "registration_residual2": float(residuals[best]),
                          "translation": translations[best].astype(int).tolist(),
                          "source_mass": float(a.sum()), "peer_mass": float(b.sum())})
    return pairs


def publish_probe(points, origins, **parameters):
    """Apply the experimental fixed relative-overlap output to retained facts."""
    pairs = comparison_facts(points, origins, **parameters)
    sigma = parameters.get("sigma", .25)
    values = np.full(len(points), np.inf)
    for pair in pairs:
        total = pair["source_norm2"] + pair["peer_norm2"]
        registration = np.exp(-pair["registration_residual2"] / (2 * sigma * sigma))
        # Retain both self terms: cross overlap alone would reward collapse.
        difference = total - 2 * registration * pair["cross_overlap"]
        require(total > 0 and -1e-12 * total <= difference <= (1 + 1e-12) * total,
                "Gaussian overlap violated its finite arithmetic bound")
        pair["difference"] = max(0., difference)
        pair["normalized_difference"] = float(np.clip(difference / total, 0., 1.))
        for index in (pair["i"], pair["j"]):
            values[index] = min(values[index], pair["normalized_difference"])
    require(np.isfinite(values).all(), "every original root requires an actual other-root comparison")
    return {"values": values.tolist(), "pairs": pairs}


def run_probe():
    """Execute frozen semantic controls and a saved-anchor-only real37 probe."""
    start = time.perf_counter()
    origins = [[b, 0] for b in range(3)]
    base = [[b + phase, .5] for b in range(3) for phase in (.2, .8)]
    duplicate = [*base[:2], [1.2, .5], [1.2, .5], *base[4:]]
    cases = {
        "complete_repeat": (base, origins),
        "coherent_phase": ([[x + .05, y] for x, y in base], origins),
        "middle_duplicate": (duplicate, origins),
        "all_collapsed_repeat": ([[b + .2, .5] for b in range(3) for _ in range(2)], origins),
        "one_missing": (base[:3] + base[4:], origins),
        "two_bay_internal_axis": ([[.2, .5], [1., .5], [1.2, .5]], [[0, 0], [1, 0]]),
        "ABAB": ([[x, .5] for x in (.25, 1.75, 2.25, 3.75)], [[b, 0] for b in range(4)]),
        "AABB": ([[x, .5] for x in (.25, 1.25, 2.75, 3.75)], [[b, 0] for b in range(4)]),
    }
    results = {name: publish_probe(points, cells) for name, (points, cells) in cases.items()}
    checks = 0
    for name in ("complete_repeat", "coherent_phase", "all_collapsed_repeat", "ABAB"):
        require(max(results[name]["values"]) < 1e-12, name + " lost exact recurrence")
        checks += 1
    values = results["middle_duplicate"]["values"]
    require(values[2] > .1 and values[2] == values[3]
            and max(values[k] for k in (0, 1, 4, 5)) < 1e-12, "duplicate multiplicity or root symmetry lost")
    require(min(results["AABB"]["values"]) > .1, "cross-bay sequence was discarded")
    checks += 2
    crossing = {}
    for epsilon in (-1e-9, 0., 1e-9):
        crossing[str(epsilon)] = publish_probe([[.2, .5], [1.2, .5], [2.2, .5],
                                                [2.8, .5], [1 + epsilon, .5]], origins)["values"]
    jump = max(abs(a - b) for a, b in zip(crossing["-1e-09"], crossing["1e-09"]))
    require(jump < 1e-7, "historical ordinary-axis jump remains")
    checks += 1
    departures = []
    for delta in (0., .025, .05, .1):
        moved = np.asarray(base).copy()
        moved[2, 0] += delta
        departures.append(publish_probe(moved, origins)["values"][2])
    require(all(b > a for a, b in zip(departures, departures[1:])), "declared short departure branch reverses")
    checks += 1
    # The same continuous clearance construction works on finite cell unions
    # with holes; no changing polygon intersection topology is selected.
    holed = [[x, y] for x in range(3) for y in range(3) if (x, y) != (1, 1)]
    hole_points = [[.4, .4], [1.4, .4], [2.4, .4], [.4, 2.4], [1.4, 2.4], [2.4, 2.4]]
    results["holed_domain"] = publish_probe(hole_points, holed)
    require(all(np.isfinite(results["holed_domain"]["values"])), "holed domain comparison failed")
    checks += 1
    blob = ATLAS_SOURCE.read_bytes()
    atlas = json.loads(blob)["outputs"][0]["provenance"]["atlas_binding"]
    actual = publish_probe(atlas["canonical_xy"], atlas["origins"])
    permutation = np.random.default_rng(20261122).permutation(len(atlas["group_ids"]))
    reordered = publish_probe(np.asarray(atlas["canonical_xy"])[permutation], atlas["origins"])
    restored = np.empty(len(permutation))
    restored[permutation] = reordered["values"]
    require(np.allclose(restored, actual["values"], atol=2e-12, rtol=0), "original-ID reordering changed values")
    checks += 1
    sensitivity = []
    for sigma in (.125, .25, .5):
        for radius in (.5, 1.):
            vector = publish_probe(atlas["canonical_xy"], atlas["origins"], sigma=sigma, radius=radius)["values"]
            sensitivity.append({"sigma": sigma, "radius": radius, "minimum": min(vector), "maximum": max(vector)})
    return {"scope": "research-only; no production, fresh IFC or architectural acceptance",
            "recipe": RECIPE, "checks": checks, "cases": results, "axis_crossing": crossing,
            "axis_maximum_vector_change": jump, "short_departure_values": departures,
            "actual37": {"source_path": str(ATLAS_SOURCE), "source_sha256": hashlib.sha256(blob).hexdigest(),
                         "group_ids": atlas["group_ids"], "minimum": min(actual["values"]),
                         "maximum": max(actual["values"]), **actual}, "parameter_sensitivity": sensitivity,
            "runtime_seconds": time.perf_counter() - start}


def main():
    """Write a new probe receipt without replacing any previous evidence."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run_probe()
    result["probe_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False)
    print(json.dumps({"receipt": str(args.output), "checks": result["checks"],
                      "axis_change": result["axis_maximum_vector_change"],
                      "actual37_range": [result["actual37"]["minimum"], result["actual37"]["maximum"]],
                      "scope": result["scope"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
