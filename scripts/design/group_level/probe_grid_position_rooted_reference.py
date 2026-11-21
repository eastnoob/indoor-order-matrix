"""Falsify bounded rooted-reference readings; this is not a production estimator."""

from __future__ import annotations

import time

STARTED = time.perf_counter()

import argparse
from collections import Counter
from fractions import Fraction as F
import hashlib
from itertools import combinations, permutations
import json
import math
from pathlib import Path
import platform
import sys
import traceback


MODES = ("uniform", "anchor_block")
BASE = tuple(F(x, 5) for x in (1, 4, 6, 9, 11, 14))
RECIPE_ID = "rooted-reference-rational-falsification-20261121-v1"
LIMITS = {"input_cases": 64, "N": 6, "R": 9, "K": 3,
          "assignment_calls": 10000, "whole_run_seconds": 120,
          "abs_tol": 1e-10, "rel_tol": 0}
COUNTS = {"assignment_calls": 0, "fixed_injections": 0,
          "family_root_injections": 0, "family_vertices": 0, "checks": 0}


class BudgetExceeded(RuntimeError):
    """Stop without relabelling an exhausted experiment as a numerical pass."""


def guard() -> None:
    """Enforce the frozen whole-run and assignment budgets at bounded intervals."""
    if time.perf_counter() - STARTED > LIMITS["whole_run_seconds"]:
        raise BudgetExceeded("WHOLE_RUN_TIME_CAP")
    if COUNTS["assignment_calls"] > LIMITS["assignment_calls"]:
        raise BudgetExceeded("ASSIGNMENT_CALL_CAP")


def check(condition: bool, label: str) -> None:
    """Count a named exact or numerical self-check and retain its failing label."""
    COUNTS["checks"] += 1
    if not condition:
        raise AssertionError(label)


def points(xs: tuple[F, ...] | list[F]) -> tuple[tuple[F, F], ...]:
    """Put rational controls on their declared common horizontal line."""
    return tuple((x, F(1, 2)) for x in xs)


def packed(values) -> dict:
    """Retain exact rational and ordinary floating readings together."""
    return {"rational": [str(x) for x in values],
            "float": [float(x) for x in values]}


def coordinates(values) -> list:
    """Serialize full two-dimensional rational input coordinates."""
    return [[str(x), str(y)] for x, y in values]


def scaled(z, q) -> tuple:
    """Convert rational coordinates to one exact integer lattice, without rounding."""
    denominator = math.lcm(*(v.denominator for p in (*z, *q) for v in p))
    return denominator, [tuple(int(v * denominator) for v in p) for p in z], [
        tuple(int(v * denominator) for v in p) for p in q]


def direct_objective(z, q, injection, root: int, mode: str) -> F:
    """Evaluate the complete original star directly for a supplied witness."""
    errors = [tuple(a - b for a, b in zip(z[k], q[j]))
              for k, j in enumerate(injection)]
    anchor = sum(abs(x) for x in errors[root])
    peers = sum(sum(abs(a - b) for a, b in zip(error, errors[root]))
                for k, error in enumerate(errors) if k != root)
    return (anchor + peers) / len(z) if mode == "uniform" else anchor + peers / len(z)


def fixed_exact(z, q) -> dict:
    """Enumerate all complete injections independently of the SciPy decomposition."""
    n = len(z)
    denominator, zi, qi = scaled(z, q)
    best = {mode: [None] * n for mode in MODES}
    for serial, injection in enumerate(permutations(range(len(q)), n)):
        if serial % 256 == 0:
            guard()
        errors = [(zi[k][0] - qi[j][0], zi[k][1] - qi[j][1])
                  for k, j in enumerate(injection)]
        for root, (ax, ay) in enumerate(errors):
            anchor = abs(ax) + abs(ay)
            peers = sum(abs(x - ax) + abs(y - ay) for x, y in errors)
            for mode, numerator in (("uniform", anchor + peers),
                                    ("anchor_block", n * anchor + peers)):
                if best[mode][root] is None or numerator < best[mode][root]:
                    best[mode][root] = numerator
        COUNTS["fixed_injections"] += 1
    return {mode: tuple(F(value, n * denominator) for value in vector)
            for mode, vector in best.items()}


def fixed_scipy(z, q, assignment) -> dict:
    """Fix each root occurrence and assign all peers to remaining capacity-one slots."""
    n = len(z)
    best = {mode: [math.inf] * n for mode in MODES}
    for root in range(n):
        peers = [k for k in range(n) if k != root]
        for slot in range(len(q)):
            guard()
            others = [j for j in range(len(q)) if j != slot]
            anchor = float(sum(abs(a - b) for a, b in zip(z[root], q[slot])))
            peer_cost = 0.0
            if peers:
                # Fixing the root makes each remaining ray additive under one injection.
                costs = [[float(sum(abs((z[k][d] - z[root][d]) -
                                        (q[j][d] - q[slot][d])) for d in (0, 1)))
                          for j in others] for k in peers]
                COUNTS["assignment_calls"] += 1
                guard()
                rows, columns = assignment(costs)
                peer_cost = sum(costs[int(a)][int(b)] for a, b in zip(rows, columns))
            best["uniform"][root] = min(best["uniform"][root], (anchor + peer_cost) / n)
            best["anchor_block"][root] = min(best["anchor_block"][root], anchor + peer_cost / n)
    return best


def family_exact(z) -> tuple[dict, dict]:
    """Minimize the frozen two-phase family exactly at every feasible kink vertex."""
    n = len(z)
    denominator = math.lcm(*(v.denominator for p in z for v in p))
    xs = [int(p[0] * denominator) for p in z]
    slots = tuple((bay, phase) for bay in range(3) for phase in range(2))
    best = {mode: [None] * n for mode in MODES}
    witnesses = {mode: [None] * n for mode in MODES}
    for serial, injection in enumerate(permutations(range(6), n)):
        if serial % 32 == 0:
            guard()
        for root in range(n):
            COUNTS["family_root_injections"] += 1
            bay, phase = slots[injection[root]]
            anchor_kink = xs[root] - bay * denominator
            same_constant = 0
            other_kinks = []
            for k, occurrence in enumerate(injection):
                if k == root:
                    continue
                other_bay, other_phase = slots[occurrence]
                ray = xs[k] - xs[root] - (other_bay - bay) * denominator
                if other_phase == phase:
                    same_constant += abs(ray)
                else:
                    other_kinks.append(ray)
            # Lines are theta=c, Delta=c, theta+Delta=0 or 1. Their exact
            # intersections cover each affine cell's vertices, without phase sampling.
            verticals = {0, denominator, anchor_kink}
            horizontals = set(other_kinks)
            vertices = {(theta, delta) for theta in verticals for delta in horizontals}
            vertices.update((theta, edge - theta) for theta in verticals
                            for edge in (0, denominator))
            vertices.update((edge - delta, delta) for delta in horizontals
                            for edge in (0, denominator))
            for theta, delta in sorted(vertices):
                if not (0 <= theta <= denominator and 0 <= theta + delta <= denominator):
                    continue
                COUNTS["family_vertices"] += 1
                anchor = abs(anchor_kink - theta)
                peers = same_constant + sum(abs(kink - delta) for kink in other_kinks)
                for mode, numerator in (("uniform", anchor + peers),
                                        ("anchor_block", n * anchor + peers)):
                    if best[mode][root] is None or numerator < best[mode][root]:
                        best[mode][root] = numerator
                        phases = [None, None]
                        phases[phase] = F(theta, denominator)
                        phases[1 - phase] = F(theta + delta, denominator)
                        witnesses[mode][root] = {"phases": phases,
                                                 "injection": injection}
    exact = {mode: tuple(F(v, n * denominator) for v in vector)
             for mode, vector in best.items()}
    serialized = {mode: [] for mode in MODES}
    for mode in MODES:
        for root, witness in enumerate(witnesses[mode]):
            phases = witness["phases"]
            q = points(tuple(F(bay) + phases[phase] for bay, phase in slots))
            injection = witness["injection"]
            check(len(set(injection)) == n and all(0 <= t <= 1 for t in phases),
                  f"family witness feasibility {mode}/{root}")
            check(direct_objective(z, q, injection, root, mode) == exact[mode][root],
                  f"family direct complete-witness objective {mode}/{root}")
            serialized[mode].append({"root_index": root, "phases": packed(phases),
                                     "injection": list(injection), "complete_Q": coordinates(q),
                                     "direct_objective": str(exact[mode][root])})
    return exact, serialized


def fixtures() -> list[dict]:
    """Declare all shared-mode fixtures before executing any solver."""
    cases = []

    def add(label, xs, qs=BASE, ids=None, kind="fixed", expected=None, labels=()):
        """Append one rational input vector with stable original group identities."""
        cases.append({"id": label, "z": points(xs), "q": points(qs), "kind": kind,
                      "group_ids": ids or [f"g{k}" for k in range(len(xs))],
                      "expected": expected, "labels": list(labels)})

    zeros = {mode: (F(0),) * 6 for mode in MODES}
    add("A01_exact_and_A03_d0", BASE, expected=zeros)
    for n in (2, 4, 6):
        add(f"common_shift_N{n}", tuple(x + F(1, 20) for x in BASE[:n]), BASE[:n],
            expected={"uniform": (F(1, 20 * n),) * n,
                      "anchor_block": (F(1, 20),) * n}, labels=("REGISTRATION_DILUTION",))
    for d in (F(1, 40), F(1, 20), F(1, 10)):
        xs = list(BASE)
        xs[2] += d
        expected = {mode: [d / 6] * 6 for mode in MODES}
        expected["uniform"][2] = d
        expected["anchor_block"][2] = 11 * d / 6
        add(f"A03_short_{d}", xs, expected=expected)
    for d in (F(3, 10), F(7, 20), F(2, 5), F(1, 2), F(3, 5), F(18, 55)):
        xs = list(BASE)
        xs[1] -= d
        expected = {mode: [d / 6] * 6 for mode in MODES}
        expected["uniform"][1] = min(d, F(7, 10) - d)
        expected["anchor_block"][1] = min(11 * d / 6, F(6, 5) - 11 * d / 6)
        add(f"long_path_{d}", xs, expected=expected,
            labels=("LONG_PATH_REVERSAL", "ALL_EQUAL" if d == F(3, 5) else "UNLABELED_BRANCH"))
    for center in (F(7, 20), F(18, 55), F(-1, 5)):
        for epsilon in (F(1, 100), F(1, 1000), F(1, 10000)):
            for side in (-1, 1):
                xs = list(BASE)
                xs[1] -= center + side * epsilon
                add(f"continuity_{center}_{epsilon}_{side}", xs)
    xs = list(BASE)
    xs[1] = F(1)
    add("internal_axis_center", xs)
    add("A07_missing_fixed_inventory", BASE[:1] + BASE[2:], ids=["g0", "g2", "g3", "g4", "g5"],
        expected={mode: (F(0),) * 5 for mode in MODES}, labels=("ONE_UNUSED_SLOT_DIAGNOSTIC",))
    order = (5, 2, 1, 0, 4, 3)
    duplicate = list(BASE)
    duplicate[1] = F(1, 5)
    short = list(BASE)
    short[2] += F(1, 10)
    expected = {mode: [F(1, 60)] * 6 for mode in MODES}
    expected["uniform"][2] = F(1, 10)
    expected["anchor_block"][2] = F(11, 60)
    add("permuted_nonuniform_short_move", tuple(short[k] for k in order), tuple(reversed(BASE)),
        ids=[f"g{k}" for k in order],
        expected={mode: tuple(expected[mode][k] for k in order) for mode in MODES})
    exchange = (1, 0, 2, 3, 4, 5)
    add("coincident_ID_exchange", tuple(duplicate[k] for k in exchange),
        ids=[f"g{k}" for k in exchange], expected={mode: (F(1, 10),) * 6 for mode in MODES})
    add("N1_nonzero", (F(1, 4),), (F(1, 5),),
        expected={mode: (F(1, 20),) for mode in MODES})
    add("R_less_than_N_rejection", BASE[:2], BASE[:1], kind="reject")
    local = (F(1, 5), F(4, 5), F(6, 5), F(6, 5), F(11, 5), F(14, 5))
    q9 = tuple(F(bay) + phase for bay in range(3) for phase in (F(1, 5), F(1, 5), F(4, 5)))
    add("oversized_reference_negative_control", local, q9, expected=zeros,
        labels=("INAPPROPRIATE_REFERENCE_EXPANSION",))
    family_cases = (("base", BASE), ("common_shift", tuple(x + F(1, 20) for x in BASE)),
                    ("common_collapse", tuple(F(bay) + F(1, 5) for bay in range(3) for _ in range(2))),
                    ("local_duplicate", local), ("missing", BASE[:1] + BASE[2:]))
    for name, values in family_cases:
        expected = None if name == "local_duplicate" else {mode: (F(0),) * len(values) for mode in MODES}
        add(f"family_{name}", values, kind="family", expected=expected,
            ids=["g0", "g2", "g3", "g4", "g5"] if name == "missing" else None,
            labels=("CONTEXTUAL_ALL_ROWS_POSITIVE",) if name == "local_duplicate" else ())
    return cases


def lifecycle_and_norm_checks() -> dict:
    """Retain exact inventory/incidence witnesses and nonlocalizing alternate norms."""
    frozen = tuple(F(bay) + phase for bay in range(2) for phase in (F(1, 5), F(1, 2), F(4, 5)))
    remaining = (F(1, 5), F(1, 2), F(4, 5), F(6, 5))
    check(not (Counter(remaining) - Counter(frozen)), "frozen six-slot reference embeds remaining four")
    # Interior points have unique bays; two shared roles cannot cover three first-bay phases.
    first_bay = Counter(x for x in remaining if 0 < x < 1)
    check(len(first_bay) == 3 and math.ceil(4 / 2) == 2,
          "rebuilding N0 changes inventory and loses a feasible exact embedding")
    roles = {"A": F(1, 5), "B": F(1, 5), "C": F(4, 5)}
    incidence = (("A", "C"), ("A", "B"), ("B", "C"))
    counts = Counter(role for pair in incidence for role in pair)
    learned = tuple(F(bay) + roles[role] for bay, pair in enumerate(incidence) for role in pair)
    local = (F(1, 5), F(4, 5), F(6, 5), F(6, 5), F(11, 5), F(14, 5))
    check(learned == local and set(counts.values()) == {2}, "unconstrained incidence embeds local duplicate")
    duplicate = list(BASE)
    duplicate[1] = F(1, 5)
    denominator = 5
    zi, qi = [int(x * denominator) for x in duplicate], [int(x * denominator) for x in BASE]
    names = ("max_anchor_peer_mean", "max_all_rays", "anchor_squared_plus_peer_mean_squared")
    best = {name: [None] * 6 for name in names}
    for injection in permutations(range(6)):
        guard()
        errors = [zi[k] - qi[j] for k, j in enumerate(injection)]
        for root, a in enumerate(errors):
            rays = [abs(b - a) for k, b in enumerate(errors) if k != root]
            values = (max(F(abs(a), denominator), F(sum(rays), 6 * denominator)),
                      F(max(abs(a), *rays), denominator),
                      F(a * a, denominator ** 2) + F(sum(x * x for x in rays), 6 * denominator ** 2))
            for name, value in zip(names, values):
                if best[name][root] is None or value < best[name][root]:
                    best[name][root] = value
    for name, expected in zip(names, (F(1, 10), F(3, 5), F(3, 50))):
        check(best[name] == [expected] * 6, f"alternate norm all-equal witness {name}")
    return {"inventory_freeze": {"status": "EXACT_WITNESS_PASS", "frozen_N0": 6,
                "frozen_Q": packed(frozen), "remaining": packed(remaining),
                "reestimated_N0": 4, "reestimated_slots_per_bay": 2,
                "first_bay_distinct_interior_positions": len(first_bay),
                "failure_label": "INVENTORY_REESTIMATION_CHANGES_PROBLEM"},
            "unconstrained_incidence": {"roles": {k: str(v) for k, v in roles.items()},
                "bay_roles": incidence, "role_counts": dict(counts), "complete_Q": packed(learned),
                "R": 6, "N": 6, "failure_label": "INAPPROPRIATE_INCIDENCE_FREEDOM"},
            "alternate_norms": {name: packed(values) for name, values in best.items()}}


def run(receipt: dict, assignment) -> None:
    """Execute all frozen fixtures and cross-check complete-vector predictions."""
    cases = fixtures()
    if len(cases) > LIMITS["input_cases"]:
        raise BudgetExceeded("INPUT_CASE_CAP")
    check(len(cases) <= LIMITS["input_cases"], "input case budget")
    receipt["input_case_count"] = len(cases)
    fixture_payload = [{"id": c["id"], "z": coordinates(c["z"]), "q": coordinates(c["q"]),
                        "ids": c["group_ids"], "kind": c["kind"]} for c in cases]
    receipt["fixture_sha256"] = hashlib.sha256(json.dumps(fixture_payload, sort_keys=True).encode()).hexdigest()
    vectors = {}
    for case in cases:
        guard()
        began = time.perf_counter()
        calls_before = COUNTS["assignment_calls"]
        z, q, name = case["z"], case["q"], case["id"]
        n, r = len(z), len(q)
        if n > LIMITS["N"] or r > LIMITS["R"]:
            raise BudgetExceeded(f"SIZE_CAP {name}")
        check(1 <= n <= LIMITS["N"] and r <= LIMITS["R"], f"size cap {name}")
        check(len(set(case["group_ids"])) == n, f"unique group identities {name}")
        record = {"fixture_id": name, "recipe_id": RECIPE_ID, "group_ids": case["group_ids"],
                  "observed": coordinates(z), "reference": coordinates(q) if case["kind"] != "family" else None,
                  "kind": case["kind"], "N": n, "R": 6 if case["kind"] == "family" else r,
                  "K": 1, "semantic_labels": case["labels"], "status": "RUNNING"}
        receipt["cases"].append(record)
        if case["kind"] == "reject":
            check(r < n, "R<N rejected before solving")
            record.update(status="EXPLICIT_REJECTION_PASS", reason="INSUFFICIENT_REFERENCE_CAPACITY", values=None)
        else:
            if case["kind"] == "family":
                record["family"] = {"family_id": "frozen-N0-6-bays-012-two-shared-phases-v1",
                    "N0": 6, "bays": [0, 1, 2], "slots_per_bay": 2,
                    "phase_domain": "[0,1]^2", "y": "1/2",
                    "method": "exact complete injections and feasible kink-line vertices"}
                exact, record["witnesses"] = family_exact(z)
                if name == "family_local_duplicate":
                    check(all(v > 0 for mode in MODES for v in exact[mode]), "local family duplicate strictly positive all rows")
                    for mode in MODES:
                        check(exact[mode][2] == exact[mode][3], f"family coincident symmetry {mode}")
            else:
                check(r >= n, f"fixed reference capacity {name}")
                exact = fixed_exact(z, q)
                numeric = fixed_scipy(z, q, assignment)
                record["scipy_values"] = numeric
                error = max(abs(numeric[m][i] - float(exact[m][i])) for m in MODES for i in range(n))
                record["maximum_absolute_error"] = error
                for mode in MODES:
                    for i, value in enumerate(exact[mode]):
                        check(math.isclose(numeric[mode][i], float(value), rel_tol=0,
                                           abs_tol=LIMITS["abs_tol"]), f"SciPy/exact {name}/{mode}/{i}")
            if case["expected"] is not None:
                record["analytic_expected"] = {m: packed(case["expected"][m]) for m in MODES}
                for mode in MODES:
                    check(tuple(exact[mode]) == tuple(case["expected"][mode]), f"analytic exact {name}/{mode}")
            record.update(status="COMPUTATION_PASS", values={m: packed(exact[m]) for m in MODES},
                          unused_reference_count=record["R"] - n)
            vectors[name] = (case["group_ids"], exact)
        record["assignment_calls"] = COUNTS["assignment_calls"] - calls_before
        record["elapsed_seconds"] = time.perf_counter() - began
    continuity = []
    for center in (F(7, 20), F(18, 55), F(-1, 5)):
        for epsilon in (F(1, 100), F(1, 1000), F(1, 10000)):
            left = vectors[f"continuity_{center}_{epsilon}_-1"][1]
            right = vectors[f"continuity_{center}_{epsilon}_1"][1]
            for mode in MODES:
                delta = 2 * epsilon
                bounds = [delta / 6] * 6
                bounds[1] = delta if mode == "uniform" else F(11, 6) * delta
                differences = tuple(abs(a - b) for a, b in zip(left[mode], right[mode]))
                check(all(a <= b for a, b in zip(differences, bounds)), f"all-row exact continuity {center}/{epsilon}/{mode}")
                continuity.append({"center_d": str(center), "epsilon": str(epsilon), "mode": mode,
                                   "absolute_vector_change": packed(differences), "exact_bound": packed(bounds),
                                   "status": "EXACT_BOUND_PASS"})
    receipt["continuity_checks"] = continuity
    for name, original in (("permuted_nonuniform_short_move", "A03_short_1/10"),
                           ("coincident_ID_exchange", "long_path_3/5")):
        ids, values = vectors[name]
        for mode in MODES:
            restored = dict(zip(ids, values[mode]))
            check(tuple(restored[f"g{k}"] for k in range(6)) == vectors[original][1][mode],
                  f"restored ID permutation invariance {name}/{mode}")
    for mode in MODES:
        moving = [vectors[f"long_path_{d}"][1][mode][1] for d in (F(7, 20), F(2, 5), F(1, 2), F(3, 5))]
        check(all(a > b for a, b in zip(moving, moving[1:])), f"retained long-path reversal {mode}")
    receipt["additional_exact_witnesses"] = lifecycle_and_norm_checks()
    guard()


def main() -> int:
    """Write one exclusive receipt even when a check or declared budget fails."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    receipt = {"recipe_id": RECIPE_ID, "status": "RUNNING", "computation_status": "RUNNING",
               "semantic_status": "SEMANTIC_NOT_ACCEPTED", "limits": LIMITS, "cases": [],
               "semantic_failure_labels": ["REGISTRATION_DILUTION", "LONG_PATH_REVERSAL", "ALL_EQUAL",
                   "INAPPROPRIATE_REFERENCE_EXPANSION", "INVENTORY_REESTIMATION_CHANGES_PROBLEM",
                   "INAPPROPRIATE_INCIDENCE_FREEDOM", "ACTUAL37_COMPLETE_REFERENCE_UNSUPPORTED"],
               "scope": "fixed rational controls; frozen three-bay 1D family only",
               "environment": {"python": platform.python_version(), "executable": sys.executable,
                               "platform": platform.platform()},
               "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    # Exclusive creation preserves every prior success/failure receipt instead of replacing evidence.
    with args.output.open("x", encoding="utf-8") as stream:
        exit_code = 1
        try:
            check(not sys.flags.optimize, "assertions must be enabled")
            import numpy
            import scipy
            from scipy.optimize import linear_sum_assignment
            receipt["environment"].update(numpy=numpy.__version__, scipy=scipy.__version__)
            run(receipt, linear_sum_assignment)
            receipt.update(status="COMPUTATION_PASS", computation_status="COMPUTATION_PASS")
            exit_code = 0
        except BudgetExceeded as exc:
            receipt.update(status="UNRESOLVED", computation_status="UNRESOLVED", failure_label=str(exc))
        except Exception as exc:
            receipt.update(status="COMPUTATION_FAILED", computation_status="COMPUTATION_FAILED",
                           failure_label=str(exc), traceback=traceback.format_exc())
        receipt["counts"] = dict(COUNTS)
        receipt["elapsed_seconds"] = time.perf_counter() - STARTED
        payload = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
        if time.perf_counter() - STARTED > LIMITS["whole_run_seconds"]:
            receipt.update(status="UNRESOLVED", computation_status="UNRESOLVED", failure_label="WHOLE_RUN_TIME_CAP")
            exit_code = 1
            payload = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
        stream.write(payload)
    print(json.dumps({"status": receipt["status"], "semantic_status": receipt["semantic_status"],
                      "input_cases": receipt.get("input_case_count"), "counts": COUNTS,
                      "elapsed_seconds": time.perf_counter() - STARTED, "output": str(args.output)}))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
