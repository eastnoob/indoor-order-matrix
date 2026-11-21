"""Compare indexed centroid layouts with actual observed peer-bay occurrences.

The finite minimum is continuous for fixed context inventories. Exact shared
boundaries are unavailable; continuity across changing contexts is not claimed.
Matching witnesses are diagnostics, while each scalar is the minimum value.
This pure kernel neither fits a scene template nor applies output conversion.
"""

from __future__ import annotations

import math
from numbers import Real
import time
from types import MappingProxyType

import numpy as np
from scipy.optimize import linear_sum_assignment


ALGORITHM_VERSION = "grid-peer-bay-rooted-recurrence/1"
NUMERICAL_RECIPE = MappingProxyType({
    "formula": "min_injection_max_anchor_mean_relative_L1",
    "peer_policy": "all_other_unambiguous_occupied_bays_with_at_least_source_count",
    "boundary_policy": "ambiguous_context_null",
    "deadline_seconds": 10.0,
    "maximum_candidate_roots": 10000,
})
_BOUND_TOLERANCE = 64. * np.finfo(float).eps


class PeerRecurrenceUnresolved(RuntimeError):
    """Carry a known numerical or resource failure without publishing a vector."""

    def __init__(self, status, message, diagnostics):
        """Retain measured work, elapsed time and an explicit terminal reason."""
        self.status = status
        self.diagnostics = {**diagnostics, "status": status, "message": message}
        super().__init__(f"{status}: {message}")


def _fail(status, message, start, diagnostics, reason):
    """Stop a known failure without catching unrelated programming exceptions."""
    raise PeerRecurrenceUnresolved(status, message, {
        **diagnostics, "runtime_seconds": time.perf_counter() - start, "reason": reason,
    })


def _check_time(start, diagnostics, reason):
    """Apply the deadline before and after each bounded numerical operation."""
    elapsed = time.perf_counter() - start
    if elapsed > NUMERICAL_RECIPE["deadline_seconds"]:
        _fail("TIME_CAP", "observed-peer comparison exceeded its deadline",
            start, diagnostics, reason)
    return elapsed


def _coordinates(value, label):
    """Reject malformed, boolean and nonfinite coordinates before binary64 coercion."""
    try:
        original = np.asarray(value, dtype=object)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{label} must be a nonempty finite Nx2 array") from error
    if original.ndim != 2 or original.shape[0] == 0 or original.shape[1] != 2:
        raise ValueError(f"{label} must be a nonempty finite Nx2 array")
    if any(isinstance(item, (bool, np.bool_)) or not isinstance(item, Real) for item in original.flat):
        raise ValueError(f"{label} coordinates must be real numbers, not booleans")
    try:
        result = np.asarray(original, dtype=np.float64)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(f"{label} coordinates must be finite binary64 numbers") from error
    if not np.all(np.isfinite(result)):
        raise ValueError(f"{label} coordinates must be finite")
    return result


def _contexts(coordinates, origins):
    """Keep every closed-cell occurrence and flag all contexts touching ambiguity."""
    contexts = []
    memberships = [[] for _ in coordinates]
    for bay, origin in enumerate(origins):
        # Subtraction tests the actual unit cell without expanding large endpoints.
        with np.errstate(over="ignore"):
            local = coordinates - origin
        indices = np.flatnonzero(np.all((local >= 0.) & (local <= 1.), axis=1)).tolist()
        contexts.append({"origin": [int(v) for v in origin], "group_indices": indices,
            "ambiguous": False})
        for index in indices:
            memberships[index].append(bay)
    if any(not member for member in memberships):
        raise ValueError("every canonical_xy point must lie in an actual closed unit bay")
    for member in memberships:
        if len(member) > 1:
            for bay in member:
                contexts[bay]["ambiguous"] = True
    return contexts, memberships


def _compare_root(source, peer, source_indices, peer_indices, root, peer_origin,
        start, diagnostics):
    """Minimize a rooted complete injection by one rectangular assignment per peer root."""
    remaining_source = [k for k in range(len(source)) if k != root]
    source_rays = source[remaining_source] - source[root]
    best = None
    for peer_root in range(len(peer)):
        _check_time(start, diagnostics, "before_candidate_root")
        diagnostics["candidate_roots"] += 1
        remaining_peer = [k for k in range(len(peer)) if k != peer_root]
        matched = [-1] * len(source)
        matched[root] = peer_indices[peer_root]
        anchor = float(np.abs(source[root] - peer[peer_root]).sum())
        relative = 0.
        if remaining_source:
            # A fixed root makes the max monotone in the remaining mean ray cost.
            peer_rays = peer[remaining_peer] - peer[peer_root]
            costs = np.abs(source_rays[:, None, :] - peer_rays[None, :, :]).sum(axis=2)
            diagnostics["assignment_calls"] += 1
            rows, columns = linear_sum_assignment(costs)
            _check_time(start, diagnostics, "after_assignment")
            relative = math.fsum(costs[rows, columns]) / len(remaining_source)
            for row, column in zip(rows, columns):
                matched[remaining_source[row]] = peer_indices[remaining_peer[column]]
        _check_time(start, diagnostics, "after_candidate_root")
        if not math.isfinite(anchor) or not math.isfinite(relative) or relative < 0.:
            _fail("NUMERICAL_UNRESOLVED", "rooted comparison cost is invalid",
                start, diagnostics, "invalid_rooted_cost")
        raw = max(anchor, relative)
        if best is None or raw < best["raw"]:
            best = {"peer_origin": list(peer_origin), "source_indices": list(source_indices),
                "peer_indices": list(peer_indices), "root_peer_index": peer_indices[peer_root],
                "matched_peer_indices": matched, "anchor_cost": anchor,
                "relative_cost": relative, "raw": raw,
                "unused_peer_indices": [index for index in peer_indices if index not in matched]}
    # The unit-square injection bound applies to the minimum, not each candidate root.
    if best["raw"] > 2. + _BOUND_TOLERANCE:
        _fail("NUMERICAL_UNRESOLVED", "minimum rooted comparison exceeds its unit-square bound",
            start, diagnostics, "raw_bound_exceeded")
    return best


def solve_peer_bay_recurrence(canonical_xy, bay_origins):
    """Return original-order raw rooted recurrence against all eligible observed bays.

    Both inputs are nonempty finite real Nx2 arrays; origins are unique integers.
    Each point must belong to an actual closed origin+[0,1]^2 cell. A point in
    multiple cells makes all of those contexts unavailable as sources or peers.
    Every source occurrence injects into a distinct actual peer occurrence; only
    unambiguous occupied peers with at least the source count are admitted.
    The empty relative-ray mean for a singleton source is zero. No compatible
    observed peer produces an explicit null, and unused donor indices remain
    diagnostic evidence rather than inferred or learned reference slots.
    """
    start = time.perf_counter()
    diagnostics = {"candidate_roots": 0, "assignment_calls": 0}
    coordinates = _coordinates(canonical_xy, "canonical_xy")
    origins = _coordinates(bay_origins, "bay_origins")
    if not np.all(origins == np.floor(origins)):
        raise ValueError("bay_origins must contain integer coordinates")
    if len({tuple(origin) for origin in origins}) != len(origins):
        raise ValueError("bay_origins must be unique")
    contexts, memberships = _contexts(coordinates, origins)
    _check_time(start, diagnostics, "context_admission")
    peers = {}
    planned_roots = 0
    for bay, context in enumerate(contexts):
        count = len(context["group_indices"])
        if not count or context["ambiguous"]:
            continue
        peers[bay] = [other for other, candidate in enumerate(contexts) if other != bay
            and not candidate["ambiguous"] and len(candidate["group_indices"]) >= count]
        planned_roots += count * sum(len(contexts[other]["group_indices"]) for other in peers[bay])
    # Count all candidate roots before allocating any rooted cost matrix.
    if planned_roots > NUMERICAL_RECIPE["maximum_candidate_roots"]:
        _fail("CANDIDATE_ROOT_CAP", "observed-peer comparison exceeds its candidate-root budget",
            start, {**diagnostics, "planned_candidate_roots": planned_roots}, "candidate_root_preflight")
    _check_time(start, diagnostics, "candidate_root_preflight")
    groups = []
    raw_vector = []
    for index, member in enumerate(memberships):
        bay = member[0] if len(member) == 1 else None
        context = contexts[bay] if bay is not None else None
        group = {"index": index, "context_origin": list(context["origin"]) if context else None,
            "reason": "", "comparisons": [], "skipped_smaller_peer_origins": []}
        groups.append(group)
        if context is not None:
            source_indices = context["group_indices"]
            group["skipped_smaller_peer_origins"] = [list(candidate["origin"])
                for other, candidate in enumerate(contexts) if other != bay
                and 0 < len(candidate["group_indices"]) < len(source_indices)]
        if context is None or context["ambiguous"]:
            group["reason"] = "ambiguous_bay_context"
        elif not peers[bay]:
            # Distinguish absent observed capacity from capacity excluded by an exact boundary.
            ambiguous_peer = any(candidate["ambiguous"]
                and len(candidate["group_indices"]) >= len(source_indices) for candidate in contexts)
            group["reason"] = "ambiguous_bay_context" if ambiguous_peer else "no_compatible_observed_peer"
        else:
            source = coordinates[source_indices] - origins[bay]
            root = source_indices.index(index)
            for other in peers[bay]:
                peer_indices = contexts[other]["group_indices"]
                peer = coordinates[peer_indices] - origins[other]
                group["comparisons"].append(_compare_root(source, peer, source_indices,
                    peer_indices, root, contexts[other]["origin"], start, diagnostics))
        raw_vector.append(math.fsum(c["raw"] for c in group["comparisons"])
            / len(group["comparisons"]) if group["comparisons"] else None)
    elapsed = _check_time(start, diagnostics, "result_validation")
    return {"algorithm_version": ALGORITHM_VERSION, "numerical_recipe": dict(NUMERICAL_RECIPE),
        "status": "TARGET_REACHED", "raw_vector": raw_vector, "groups": groups,
        "contexts": contexts, **diagnostics, "runtime_seconds": elapsed,
        "observation_count": len(coordinates), "bay_count": len(origins)}
