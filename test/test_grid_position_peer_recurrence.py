"""Check rooted observed-peer comparisons independently of production fitting."""

from itertools import permutations

import numpy as np
import pytest


def _solver():
    """Import the new entry point lazily so a missing implementation fails a test."""
    from ..features import grid_position_peer_recurrence

    return grid_position_peer_recurrence


def _exhaustive_root_values(source, peer):
    """Enumerate complete injections without assignment or production helpers."""
    values = [float("inf")] * len(source)
    for injection in permutations(range(len(peer)), len(source)):
        for root in range(len(source)):
            anchor = sum(abs(source[root][d] - peer[injection[root]][d]) for d in range(2))
            rays = [sum(abs((source[k][d] - source[root][d])
                - (peer[injection[k]][d] - peer[injection[root]][d])) for d in range(2))
                for k in range(len(source)) if k != root]
            relative = sum(rays) / len(rays) if rays else 0.
            values[root] = min(values[root], max(anchor, relative))
    return values


def _assert_witnesses(result, coordinates):
    """Recompute every diagnostic injection while preserving occurrence identities."""
    coordinates = np.asarray(coordinates)
    contexts = {tuple(c["origin"]): c["group_indices"] for c in result["contexts"]}
    for group in result["groups"]:
        comparisons = group["comparisons"]
        if not comparisons:
            assert result["raw_vector"][group["index"]] is None
            assert group["reason"]
            continue
        assert group["reason"] == ""
        assert result["raw_vector"][group["index"]] == pytest.approx(
            np.mean([comparison["raw"] for comparison in comparisons]), abs=2e-15)
        for comparison in comparisons:
            source = comparison["source_indices"]
            peers = comparison["peer_indices"]
            matched = comparison["matched_peer_indices"]
            assert source == contexts[tuple(group["context_origin"])]
            assert peers == contexts[tuple(comparison["peer_origin"])]
            assert len(matched) == len(source) == len(set(matched))
            assert set(matched) <= set(peers)
            assert comparison["unused_peer_indices"] == [j for j in peers if j not in matched]
            root = source.index(group["index"])
            assert comparison["root_peer_index"] == matched[root]
            x = coordinates[source] - group["context_origin"]
            y = coordinates[matched] - comparison["peer_origin"]
            anchor = float(np.abs(x[root] - y[root]).sum())
            relative = float(np.mean([np.abs((x[k] - x[root]) - (y[k] - y[root])).sum()
                for k in range(len(source)) if k != root])) if len(source) > 1 else 0.
            assert comparison["anchor_cost"] == pytest.approx(anchor, abs=2e-15)
            assert comparison["relative_cost"] == pytest.approx(relative, abs=2e-15)
            assert comparison["raw"] == pytest.approx(max(anchor, relative), abs=2e-15)


def test_local_duplicate_has_point_three_healthy_and_point_six_duplicate():
    """Catch nearest-point reuse or scene-cost allocation hiding a duplicated bay."""
    from ..features.grid_position_peer_recurrence import solve_peer_bay_recurrence

    result = solve_peer_bay_recurrence(
        [[.2, .5], [.8, .5], [1.2, .5], [1.2, .5], [2.2, .5], [2.8, .5]],
        [[0, 0], [1, 0], [2, 0]],
    )
    assert result["raw_vector"] == pytest.approx([.3, .3, .6, .6, .3, .3])
    assert result["candidate_roots"] == result["assignment_calls"] == 24
    assert result["groups"][2]["index"] != result["groups"][3]["index"]
    assert result["contexts"][1]["group_indices"] == [2, 3]


@pytest.mark.parametrize("n,m", [(n, m) for n in range(1, 5) for m in range(n, 6)])
def test_rectangular_assignments_equal_all_tiny_complete_injections(n, m):
    """Catch dropped roots, reused occurrences, or wrong rectangular mean costs."""
    rng = np.random.default_rng(19021 + 10*n + m)
    source = rng.uniform(.05, .95, (n, 2))
    peer = rng.uniform(.05, .95, (m, 2))
    coordinates = np.concatenate((source, peer + [2, 0]))
    result = _solver().solve_peer_bay_recurrence(coordinates, [[0, 0], [2, 0]])
    assert result["raw_vector"][:n] == pytest.approx(_exhaustive_root_values(source, peer), abs=2e-15)
    if n == m:
        assert result["raw_vector"][n:] == pytest.approx(_exhaustive_root_values(peer, source), abs=2e-15)
    else:
        assert result["raw_vector"][n:] == [None] * m
        assert all(group["reason"] == "no_compatible_observed_peer" for group in result["groups"][n:])
    assert all(raw is None or 0. <= raw <= 2. + 2e-15 for raw in result["raw_vector"])
    _assert_witnesses(result, coordinates)


@pytest.mark.parametrize("motif", [
    [[.37, .61], [.73, .24]], [[.37, .61], [.37, .61]], [[.37, .61]],
])
def test_repeated_arbitrary_phases_and_collapses_are_zero(motif):
    """Catch an axis preference or rejection of recurrent coincident occurrences."""
    coordinates = np.concatenate([np.asarray(motif) + [origin, 0] for origin in (0, 2, 4)])
    result = _solver().solve_peer_bay_recurrence(coordinates, [[0, 0], [2, 0], [4, 0]])
    assert result["raw_vector"] == pytest.approx([0.] * len(coordinates), abs=1e-15)
    _assert_witnesses(result, coordinates)


def test_all_admitted_peers_contribute_and_larger_peers_keep_unused_occurrences():
    """Catch nearest-peer selection or silently invented capacity for a smaller bay."""
    coordinates = [[.2, .3], [2.4, .3], [4.8, .3], [4.6, .3]]
    result = _solver().solve_peer_bay_recurrence(coordinates, [[0, 0], [2, 0], [4, 0], [7, 0]])
    assert result["raw_vector"] == pytest.approx([.3, .2, None, None])
    assert [c["peer_origin"] for c in result["groups"][0]["comparisons"]] == [[2, 0], [4, 0]]
    assert result["groups"][0]["comparisons"][1]["unused_peer_indices"] == [2]
    assert result["groups"][2]["skipped_smaller_peer_origins"] == [[0, 0], [2, 0]]
    assert result["contexts"][-1] == {"origin": [7, 0], "group_indices": [], "ambiguous": False}
    assert result["observation_count"] == 4 and result["bay_count"] == 4
    _assert_witnesses(result, coordinates)


def test_deleting_a_repeated_occurrence_keeps_remaining_locations_zero():
    """Catch symmetric count penalties replacing directed observed subset compatibility."""
    result = _solver().solve_peer_bay_recurrence(
        [[.2, .5], [.8, .5], [2.2, .5], [2.8, .5], [4.2, .5]],
        [[0, 0], [2, 0], [4, 0]],
    )
    assert result["raw_vector"] == pytest.approx([0.] * 5, abs=1e-15)
    assert len(result["groups"][-1]["comparisons"]) == 2
    assert result["groups"][0]["skipped_smaller_peer_origins"] == [[4, 0]]


def test_single_occupied_context_is_reasoned_null_not_zero():
    """Catch a self-comparison or empty-peer average manufactured as a score."""
    result = _solver().solve_peer_bay_recurrence([[.2, .3], [.8, .6]], [[0, 0], [2, 0]])
    assert result["raw_vector"] == [None, None]
    assert all(group["reason"] == "no_compatible_observed_peer" for group in result["groups"])
    assert result["candidate_roots"] == result["assignment_calls"] == 0


def test_group_and_bay_permutations_preserve_scalar_values_with_ties():
    """Catch scores derived from arbitrary matching row allocations or input ordering."""
    coordinates = np.array([[.2, .5], [.2, .5], [2.2, .5], [2.8, .5], [4.2, .5], [4.8, .5]])
    origins = np.array([[0, 0], [2, 0], [4, 0]])
    baseline = _solver().solve_peer_bay_recurrence(coordinates, origins)
    for permutation in ([5, 2, 0, 4, 1, 3], [1, 0, 3, 2, 5, 4]):
        reordered = _solver().solve_peer_bay_recurrence(coordinates[permutation], origins[::-1])
        assert np.asarray(reordered["raw_vector"])[np.argsort(permutation)] == pytest.approx(baseline["raw_vector"], abs=2e-15)
        _assert_witnesses(reordered, coordinates[permutation])


def test_local_perturbations_are_bounded_for_fixed_context_inventories():
    """Catch finite-context discontinuity while making no axis-crossing claim."""
    coordinates = np.array([[.2, .4], [.7, .6], [2.3, .4], [2.8, .7], [4.3, .2], [4.7, .5]])
    origins = [[0, 0], [2, 0], [4, 0]]
    baseline = np.array(_solver().solve_peer_bay_recurrence(coordinates, origins)["raw_vector"])
    for epsilon in (-1e-3, -1e-5, 1e-5, 1e-3):
        moved = coordinates.copy()
        moved[1, 0] += epsilon
        result = _solver().solve_peer_bay_recurrence(moved, origins)
        assert max(np.abs(np.array(result["raw_vector"]) - baseline)) <= 2*abs(epsilon) + 2e-15


def test_shared_axis_preserves_ambiguous_inventory_and_excludes_touched_contexts():
    """Catch floor-based assignment or scoring a bay containing an ambiguous anchor."""
    coordinates = [[.2, .5], [1., .5], [1.2, .5], [2.2, .5], [4.2, .5]]
    result = _solver().solve_peer_bay_recurrence(coordinates, [[0, 0], [1, 0], [2, 0], [4, 0]])
    assert result["raw_vector"] == pytest.approx([None, None, None, 0., 0.], abs=1e-15)
    assert [g["reason"] for g in result["groups"][:3]] == ["ambiguous_bay_context"] * 3
    assert result["groups"][1]["context_origin"] is None
    assert result["contexts"][:2] == [
        {"origin": [0, 0], "group_indices": [0, 1], "ambiguous": True},
        {"origin": [1, 0], "group_indices": [1, 2], "ambiguous": True},
    ]
    assert result["groups"][3]["comparisons"][0]["peer_origin"] == [4, 0]
    _assert_witnesses(result, coordinates)


def test_no_peers_due_to_ambiguous_context_reports_that_cause():
    """Catch unavailable donor evidence disguised as merely absent observations."""
    result = _solver().solve_peer_bay_recurrence(
        [[.2, .5], [1., .5], [1.2, .5], [2.2, .5]], [[0, 0], [1, 0], [2, 0]])
    assert result["raw_vector"] == [None] * 4
    assert all(g["reason"] == "ambiguous_bay_context" for g in result["groups"])


def test_closed_outer_edges_are_valid_without_multiple_actual_covering_cells():
    """Catch treating every exact coordinate axis as ambiguous without actual overlap."""
    result = _solver().solve_peer_bay_recurrence([[0., 1.], [2., 1.]], [[0, 0], [2, 0]])
    assert result["raw_vector"] == [0., 0.]
    assert not any(c["ambiguous"] for c in result["contexts"])


@pytest.mark.parametrize("points,origins", [
    ([], [[0, 0]]), ([[.2, .3]], []), ([[.2]], [[0, 0]]),
    ([[.2, .3, .4]], [[0, 0]]), ([[.2, .3], [.4]], [[0, 0]]),
    ([[True, .3]], [[0, 0]]), ([[.2, .3]], [[False, 0]]),
    ([["0.2", .3]], [[0, 0]]), ([[None, .3]], [[0, 0]]),
    ([[float("nan"), .3]], [[0, 0]]), ([[.2, float("inf")]], [[0, 0]]),
    ([[.2, .3]], [[float("inf"), 0]]), ([[.2, .3]], [[.1, 0]]),
    ([[.2, .3]], [[0, 0], [0, 0]]), ([[1.2, .3]], [[0, 0]]),
    ([[.2, -.0001]], [[0, 0]]), ([[1j, .3]], [[0, 0]]),
])
def test_invalid_or_uncovered_coordinates_are_rejected(points, origins):
    """Catch coercion erasing boolean types, nonfinite data, or invalid finite scope."""
    with pytest.raises(ValueError):
        _solver().solve_peer_bay_recurrence(points, origins)


def test_recipe_copy_and_input_arrays_remain_independent():
    """Catch caller mutation altering the frozen recipe or solver rewriting source data."""
    solver = _solver()
    coordinates = np.array([[.2, .4], [2.3, .7]])
    origins = np.array([[0, 0], [2, 0]])
    result = solver.solve_peer_bay_recurrence(coordinates, origins)
    assert result["status"] == "TARGET_REACHED"
    assert result["algorithm_version"] == "grid-peer-bay-rooted-recurrence/1"
    assert result["numerical_recipe"] == {
        "formula": "min_injection_max_anchor_mean_relative_L1",
        "peer_policy": "all_other_unambiguous_occupied_bays_with_at_least_source_count",
        "boundary_policy": "ambiguous_context_null", "deadline_seconds": 10.0,
        "maximum_candidate_roots": 10000,
    }
    with pytest.raises(TypeError):
        solver.NUMERICAL_RECIPE["deadline_seconds"] = 20.
    result["numerical_recipe"]["deadline_seconds"] = 20.
    assert solver.NUMERICAL_RECIPE["deadline_seconds"] == 10.
    assert np.array_equal(coordinates, [[.2, .4], [2.3, .7]])
    assert np.array_equal(origins, [[0, 0], [2, 0]])
    assert result["runtime_seconds"] >= 0.


def test_candidate_cap_is_preflighted_before_any_assignment(monkeypatch):
    """Catch allocating rooted cost matrices for work already exceeding the fixed budget."""
    solver = _solver()

    def forbidden_assignment(costs):
        """Fail if the preflight admits any known-over-budget comparison."""
        pytest.fail("assignment must not start after an over-budget preflight")

    monkeypatch.setattr(solver, "linear_sum_assignment", forbidden_assignment)
    with pytest.raises(solver.PeerRecurrenceUnresolved, match="^CANDIDATE_ROOT_CAP:") as caught:
        solver.solve_peer_bay_recurrence([[.2, .3]] * 71 + [[2.2, .3]] * 71, [[0, 0], [2, 0]])
    diagnostics = caught.value.diagnostics
    assert diagnostics["candidate_roots"] == diagnostics["assignment_calls"] == 0
    assert diagnostics["runtime_seconds"] >= 0. and diagnostics["reason"]


def test_deadline_checked_after_each_real_assignment(monkeypatch):
    """Catch accepting values from an assignment that finishes beyond the deadline."""
    solver = _solver()
    now = [0.]
    actual_assignment = solver.linear_sum_assignment

    def clock():
        """Expose a deterministic boundary without sleeping or changing real computation."""
        return now[0]

    def delayed_assignment(costs):
        """Run the real assignment and advance the clock past the allowed deadline."""
        result = actual_assignment(costs)
        now[0] = 11.
        return result

    monkeypatch.setattr(solver.time, "perf_counter", clock)
    monkeypatch.setattr(solver, "linear_sum_assignment", delayed_assignment)
    with pytest.raises(solver.PeerRecurrenceUnresolved, match="^TIME_CAP:") as caught:
        solver.solve_peer_bay_recurrence([[.2, .3], [.8, .3], [2.2, .3], [2.8, .3]], [[0, 0], [2, 0]])
    assert caught.value.diagnostics["candidate_roots"] == 1
    assert caught.value.diagnostics["assignment_calls"] == 1
    assert caught.value.diagnostics["runtime_seconds"] == 11.
    assert caught.value.diagnostics["reason"]


@pytest.mark.parametrize("bad_cost", [float("nan"), 3.])
def test_nonfinite_or_out_of_bound_numerics_fail_without_clipping(monkeypatch, bad_cost):
    """Catch publishing corrupt or out-of-bound backend arithmetic as an accepted raw vector."""
    solver = _solver()

    def corrupt_assignment(costs):
        """Simulate nonfinite or wrong finite costs at the external numerical boundary."""
        costs[:] = bad_cost
        return np.arange(len(costs)), np.arange(len(costs))

    monkeypatch.setattr(solver, "linear_sum_assignment", corrupt_assignment)
    with pytest.raises(solver.PeerRecurrenceUnresolved, match="^NUMERICAL_UNRESOLVED:") as caught:
        solver.solve_peer_bay_recurrence([[.2, .3], [.8, .3], [2.2, .3], [2.8, .3]], [[0, 0], [2, 0]])
    assert caught.value.diagnostics["candidate_roots"] > 0
    assert caught.value.diagnostics["assignment_calls"] > 0
    assert caught.value.diagnostics["reason"]


def test_programming_errors_are_not_relabelled_as_numerical_failures(monkeypatch):
    """Catch broad exception handling concealing defects in the numerical handoff."""
    solver = _solver()

    def broken_assignment(costs):
        """Raise an unexpected programming error from the numerical dependency."""
        raise RuntimeError("unexpected backend defect")

    monkeypatch.setattr(solver, "linear_sum_assignment", broken_assignment)
    with pytest.raises(RuntimeError, match="^unexpected backend defect$"):
        solver.solve_peer_bay_recurrence([[.2, .3], [.8, .3], [2.2, .3], [2.8, .3]], [[0, 0], [2, 0]])
