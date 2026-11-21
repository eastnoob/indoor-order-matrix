"""Check the pure recurrence solver against semantic controls and independent algebra."""

import ast
import inspect
import math
from types import SimpleNamespace

import numpy as np
import pytest
from scipy import sparse
from scipy.optimize import Bounds, LinearConstraint, minimize

from ..features import grid_position_recurrence as solver


_BASE = np.array([(2., 5.), (8., 5.), (12., 5.), (18., 5.), (22., 5.), (28., 5.)])
_ORIGINS = [[0., 0.], [1., 0.], [2., 0.]]


def _cases():
    """Define the original eighteen controls independently of research source imports."""
    yield "baseline", _BASE / 10., list("ABCDEF")
    for shift in (.5, 1.5):
        yield f"coherent_x_plus_{shift}", (_BASE + [shift, 0.]) / 10., list("ABCDEF")
    yield "repeated_collapse", np.array([(5. + 10. * (i // 2), 5.) for i in range(6)]) / 10., list("ABCDEF")
    duplicate = _BASE.copy()
    duplicate[1] = duplicate[0]
    yield "single_duplicate", duplicate / 10., list("ABCDEF")
    for epsilon in (-.1, -.01, -.001, 0., .001, .01, .1):
        crossing = _BASE.copy()
        crossing[1] = [10. + epsilon, 5.]
        yield f"crossing_{epsilon:+g}", crossing / 10., list("ABCDEF")
    collapsed = _BASE.copy()
    collapsed[0] = collapsed[1] = [5., 5.]
    yield "first_bay_collapse", collapsed / 10., list("ABCDEF")
    yield "delete_F", _BASE[:-1] / 10., list("ABCDE")
    yield "pooled_count_alias", np.array([(x, 5.) for x in (2., 2., 12., 18., 28., 28.)]) / 10., list("ABCDEF")
    yield "single_duplicate_reversed", duplicate[::-1] / 10., list("FEDCBA")
    rotation, translation = np.array([[0., -1.], [1., 0.]]), np.array([17., -9.])
    # Independent source/Grid rigid transformation must recover the same canonical ruler.
    world = duplicate @ rotation.T + translation
    yield "single_duplicate_rigid", (world - translation) @ rotation / 10., list("ABCDEF")
    # Body size/direction do not enter this centroid-only computation.
    yield "single_duplicate_body_variant", duplicate / 10., list("ABCDEF")


@pytest.fixture(scope="module")
def tiny_results():
    """Actually run all eighteen controls through the new production entry point."""
    records = {}
    for name, points, identities in _cases():
        result = solver.solve_centroid_recurrence(points, _ORIGINS)
        records[name] = {**result, "ids": identities, "points": points}
    assert len(records) == 18
    return records


def _tolerance(result):
    """Combine the declared conditional profile error with measured feasibility allowance."""
    return result["maximum_raw_error_estimate"] + 32e-9


def test_all_eighteen_controls_reach_fresh_original_unit_gates(tiny_results):
    """Require every original row, fixed recipe, feasibility, bound and support gate."""
    for result in tiny_results.values():
        n = len(result["ids"])
        raw = np.array(result["raw_vector"])
        assert result["status"] == "TARGET_REACHED"
        assert result["algorithm_version"] == solver.ALGORITHM_VERSION
        assert result["numerical_recipe"] == dict(solver.NUMERICAL_RECIPE)
        assert len(raw) == len(result["profile_l"]) == n
        assert np.all(np.isfinite(raw)) and np.min(raw) >= 0.
        assert 0. <= result["g_upper"] <= 1e-10
        assert result["primal_residual"] <= 1e-9
        assert result["maximum_raw_error_estimate"] == math.sqrt(2. * result["g_upper"])
        assert np.allclose(raw, np.array(result["profile_l"]) + result["profile_r"] / n, rtol=0., atol=1e-14)
        assert abs(sum(raw) - sum(result["profile_l"]) - result["profile_r"]) <= 1e-9
        assert result["objective"] == pytest.approx(sum(v*v for v in result["profile_l"])
            + result["profile_r"]**2/n, rel=0., abs=1e-14)
        assert result["maximum_corrected_support"] <= n + 2
        assert result["maximum_support_with_new_vertex"] <= n + 3
        assert 1 <= result["lp_calls"] <= 1000
        assert 0. <= result["runtime_seconds"] <= 600.
        assert result["bay_count"] == 3
        assert "not interval arithmetic" in result["error_bound_qualification"]


def test_recurrence_semantics_and_duplicate_inventory(tiny_results):
    """Separate phase/collapse invariance from positive nonrecurrent finite inventories."""
    for name in ("baseline", "coherent_x_plus_0.5", "coherent_x_plus_1.5", "repeated_collapse"):
        result = tiny_results[name]
        assert max(abs(v) for v in result["raw_vector"]) <= _tolerance(result)
    for name in ("single_duplicate", "first_bay_collapse", "delete_F", "pooled_count_alias"):
        result = tiny_results[name]
        assert sum(result["raw_vector"]) > len(result["ids"]) * _tolerance(result)
    for result in tiny_results.values():
        for i, point in enumerate(result["points"]):
            for j in range(i):
                if np.array_equal(point, result["points"][j]):
                    assert abs(result["raw_vector"][i] - result["raw_vector"][j]) <= 2. * _tolerance(result)


def test_restored_indices_rigid_and_body_equivalence(tiny_results):
    """Restore identity order before comparing duplicate/permutation controls."""
    reference = tiny_results["single_duplicate"]
    expected = dict(zip(reference["ids"], reference["raw_vector"], strict=True))
    for name in ("single_duplicate_reversed", "single_duplicate_rigid", "single_duplicate_body_variant"):
        result = tiny_results[name]
        observed = dict(zip(result["ids"], result["raw_vector"], strict=True))
        tolerance = _tolerance(result) + _tolerance(reference)
        assert set(observed) == set(expected)
        assert max(abs(observed[key] - expected[key]) for key in expected) <= tolerance


def test_internal_crossing_has_no_home_bay_jump(tiny_results):
    """Check both shrinking sides and the exact boundary on the same canonical ruler."""
    center = tiny_results["crossing_+0"]
    for epsilon in (-.1, -.01, -.001, .001, .01, .1):
        result = tiny_results[f"crossing_{epsilon:+g}"]
        difference = np.max(np.abs(np.array(result["raw_vector"]) - center["raw_vector"]))
        assert difference <= 4. * abs(epsilon) / 10. + _tolerance(result) + _tolerance(center)


def test_exact_dictionary_retains_near_atoms_and_boundary_copy_multiplicity():
    """Enumerate breakpoints and closed slots directly, without reusing builder algebra."""
    near = np.nextafter(.25, 1.)
    points = np.array([[-.5, .5], [.25, .5], [near, .5], [1., .5], [1.5, .5]])
    origins = np.array([[0., 0.], [1., 0.]])
    model = solver._model(points, origins)
    expected_x = sorted({0., 1., .25, near, .5})
    expected = np.array([(x, y) for x in expected_x for y in (0., .5, 1.)])
    assert np.array_equal(model["dictionary"], expected)
    assert len(expected_x) == 5
    slots = [tuple(origin + atom) for origin in origins for atom in model["dictionary"]]
    assert slots.count((1., .5)) == 2
    assert model["n"] == len(points)
    assert model["a"].shape == (len(points) + 2*len(expected) + 1,
        len(points)*2*len(expected) + len(expected))


def test_independent_small_flow_profile_and_corrected_dual():
    """Reconstruct original constraints, affine costs and a fresh bound by explicit loops."""
    points, origins = np.array([[.25, .5]]), np.array([[0., 0.], [3., 0.]])
    model = solver._model(points, origins)
    dictionary, n, m, k = model["dictionary"], 1, 2, model["k"]
    nx = n*m*k
    a, b, p = np.zeros((n+m*k+1, nx+k)), np.r_[np.ones(n), np.zeros(m*k), 2*n], np.zeros((n+1, nx+k))
    for i in range(n):
        for bay in range(m):
            for atom in range(k):
                column = i*m*k + bay*k + atom
                cost = sum(abs(points[i, axis] - origins[bay, axis] - dictionary[atom, axis]) for axis in range(2))
                a[i, column], a[n+bay*k+atom, column] = 1., 1.
                p[i, column], p[n, column] = cost-1., -1.
    for atom in range(k):
        for bay in range(m):
            a[n+bay*k+atom, nx+atom] = -1.
        a[-1, nx+atom], p[n, nx+atom] = m, m
    assert np.array_equal(model["a"].toarray(), a)
    assert np.array_equal(model["b"], b)
    assert np.array_equal(model["p"].toarray(), p)
    theta = np.zeros(nx+k)
    atom = next(index for index, q in enumerate(dictionary) if np.array_equal(q, points[0]))
    theta[atom] = theta[nx+atom] = .5
    profile = np.r_[np.ones(n), 0.] + p @ theta
    assert np.array_equal(profile, [.5, .5])
    assert np.max(a @ theta - b) <= 0.
    assert solver._residual(model, theta) == 0.
    result = solver.solve_centroid_recurrence(points, origins)
    assert result["profile_l"] == pytest.approx([.5], abs=_tolerance(result))
    assert result["profile_r"] == pytest.approx(.5, abs=_tolerance(result))
    assert result["raw_vector"] == pytest.approx([1.], abs=_tolerance(result))
    # Dense independent constrained minimization checks the same strictly convex profile.
    constant = np.array([1., 0.])

    def objective(flow):
        """Evaluate original l/r squared costs directly on the independently built matrix."""
        costs = constant + p @ flow
        return float(costs @ costs)

    dense = minimize(objective, theta, method="SLSQP", bounds=Bounds(0., np.inf),
        constraints=LinearConstraint(a, -np.inf, b), options={"ftol": 1e-12, "maxiter": 100})
    assert dense.success
    assert abs(objective(dense.x) - result["objective"]) <= 1e-8
    backend = solver._PersistentLP(model, solver.time.perf_counter())
    gradient = 2.*profile
    d = p.T @ gradient
    vertex, _, returned_dual = backend(d)
    dual = np.minimum(returned_dual, 0.)
    delta = max(0., max(a.T @ dual - d))
    mass_bound = n + 2*n/m
    constant_term, linear, current = float(gradient @ constant), float(dual @ b), float(gradient @ profile)
    guard = 128.*np.finfo(float).eps*(1.+abs(constant_term)+abs(linear)+abs(current)+max(abs(d))*mass_bound)
    lower = constant_term + linear - delta*mass_bound - guard
    bound = solver._dual_bound(model, gradient, d, profile, dual)
    assert bound["lower_bound"] == pytest.approx(lower, abs=1e-14)
    assert bound["g_upper"] == pytest.approx(current-lower, abs=1e-14)
    assert lower <= gradient @ (constant + p @ vertex) + guard
    _, _, oracle = solver._oracle(model, profile, backend)
    for candidate in oracle["dual_bounds"].values():
        assert candidate["lower_bound"] <= gradient @ (constant + p @ vertex) + candidate["arithmetic_guard"]
    assert oracle["g_upper"] == min(row["g_upper"] for row in oracle["dual_bounds"].values())


def test_actual_public_scaled_nonzero_dual_and_basis_reuse():
    """Exercise two actual public LP calls with known primal, objective and row dual."""
    model = {"a": sparse.csr_matrix([[1., 1.]]), "b": np.array([1.]), "variable_count": 2}
    backend = solver._PersistentLP(model, solver.time.perf_counter())
    for costs, expected in (([-2., -1.], [1., 0.]), ([-1., -2.], [0., 1.])):
        x, objective, dual = backend(np.array(costs))
        assert np.array_equal(x, expected)
        assert objective == -2. and np.array_equal(dual, [-2.])
        assert backend.last_call["actual_scaled_objective"] == -2.*2**20
        assert backend.last_call["actual_scaled_maximum_row_dual"] == -2.*2**20
        assert backend.last_call["original_unit_objective"] == -2.
        assert backend.last_call["original_unit_maximum_row_dual"] == -2.
        lower = dual[0] - max(0., max(dual[0] - np.array(costs)))
        assert lower == np.array(costs) @ x
    assert backend.lp_calls == 2
    assert backend.last_call["basis_valid_before_cost_update"]


@pytest.mark.parametrize("bad", [[], [0., 1.], [[0.]], [[0., 1., 2.]], [[[0., 1.]]],
    [[0., 1.], [2.]], [[True, 0.]], [[np.bool_(False), 0.]], [["0", 1.]],
    [[1j, 0.]], [[np.nan, 0.]], [[np.inf, 0.]], [[None, 0.]]])
@pytest.mark.parametrize("argument", ["canonical_xy", "bay_origins"])
def test_input_validation_rejects_ambiguous_nonfinite_or_boolean_rows(bad, argument):
    """Reject malformed observations and origins at the pure numerical trust boundary."""
    inputs = {"canonical_xy": [[.5, .5]], "bay_origins": [[0., 0.]]}
    inputs[argument] = bad
    with pytest.raises(ValueError):
        solver.solve_centroid_recurrence(**inputs)


def test_duplicate_origins_reject_but_duplicate_observations_survive():
    """Keep original observations indexed while rejecting duplicate actual bay entries."""
    with pytest.raises(ValueError, match="unique"):
        solver.solve_centroid_recurrence([[.5, .5]], [[0., 0.], [0., 0.]])
    result = solver.solve_centroid_recurrence([[.5, .5], [.5, .5]], [[0., 0.]])
    assert len(result["raw_vector"]) == result["observation_count"] == 2
    assert max(result["raw_vector"]) <= _tolerance(result)


def test_immutable_fixed_recipe_and_no_scratch_geometry_or_writer_imports():
    """Keep one immutable algorithm and a pure numerical dependency boundary."""
    with pytest.raises(TypeError):
        solver.NUMERICAL_RECIPE["gap_target"] = 1.
    source = inspect.getsource(solver)
    tree = ast.parse(source)
    imported = {node.names[0].name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)}
    imported |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert imported <= {"__future__", "math", "numbers", "time", "types", "highspy", "numpy", "scipy"}
    assert ".superpowers" not in source and "importlib" not in source
    assert "history" not in source
    assert all(ast.get_docstring(node) for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)))


def test_deadline_covers_input_preparation_without_wait(monkeypatch):
    """Reject a synthetic pre-model overrun with zero actual calls and no raw vector."""
    ticks = iter([0., 601., 602.])
    monkeypatch.setattr(solver.time, "perf_counter", lambda: next(ticks))
    with pytest.raises(solver.CentroidRecurrenceUnresolved) as caught:
        solver.solve_centroid_recurrence([[.5, .5]], [[0., 0.]])
    diagnostics = caught.value.diagnostics
    assert diagnostics["status"] == "TIME_CAP" and diagnostics["lp_calls"] == 0
    assert diagnostics["runtime_seconds"] >= 600.
    assert "raw_vector" not in diagnostics


def test_late_final_check_revokes_success(monkeypatch):
    """Make the final acceptance deadline fail after a real tiny certified solve."""
    check = solver._check_time

    def late(start, phase):
        """Inject lateness only at final acceptance without changing the numerical solve."""
        if phase == "after_final_acceptance_checks":
            solver._fail("TIME_CAP", phase, {"runtime_seconds": 601.})
        return check(start, phase)

    monkeypatch.setattr(solver, "_check_time", late)
    with pytest.raises(solver.CentroidRecurrenceUnresolved) as caught:
        solver.solve_centroid_recurrence([[.5, .5]], [[0., 0.]])
    assert caught.value.diagnostics["status"] == "TIME_CAP"
    assert caught.value.diagnostics["lp_calls"] > 0
    assert "raw_vector" not in caught.value.diagnostics


def test_actual_call_cap_prevents_an_extra_backend_run():
    """Exercise the inclusive fixed call cap directly without a thousand solves."""
    model = {"a": sparse.csr_matrix([[1.]]), "b": np.array([1.]), "variable_count": 1}
    backend = solver._PersistentLP(model, solver.time.perf_counter())
    backend.lp_calls = 1000
    with pytest.raises(solver.CentroidRecurrenceUnresolved) as caught:
        backend(np.array([-1.]))
    assert caught.value.diagnostics["status"] == "LP_CALL_CAP"
    assert backend.lp_calls == 1000


def test_failed_actual_calls_are_counted_and_programming_errors_propagate(monkeypatch):
    """Distinguish expected backend unresolved states from unexpected implementation errors."""
    original = solver._PersistentLP

    class FailedBackend(original):
        """Expose a failed actual run before an oracle history row could exist."""

        def __call__(self, d):
            """Count the attempted run and emit its numerical failure."""
            self.lp_calls += 1
            solver._fail("BACKEND_FAILURE", "injected actual run failure")

    monkeypatch.setattr(solver, "_PersistentLP", FailedBackend)
    with pytest.raises(solver.CentroidRecurrenceUnresolved) as caught:
        solver.solve_centroid_recurrence([[.5, .5]], [[0., 0.]])
    assert caught.value.diagnostics["lp_calls"] == 1
    assert "raw_vector" not in caught.value.diagnostics

    class BrokenBackend(original):
        """Represent an unrelated programming error that must remain visible."""

        def __call__(self, d):
            """Raise an unexpected error instead of a numerical terminal state."""
            raise TypeError("injected programming defect")

    monkeypatch.setattr(solver, "_PersistentLP", BrokenBackend)
    with pytest.raises(TypeError, match="programming defect"):
        solver.solve_centroid_recurrence([[.5, .5]], [[0., 0.]])


def test_memory_failure_keeps_resource_diagnostics(monkeypatch):
    """Report exhausted model resources without disguising them as accepted numbers."""

    def exhausted(points, origins):
        """Inject a preparation allocation failure without requesting excessive memory."""
        raise MemoryError("injected allocation failure")

    monkeypatch.setattr(solver, "_model", exhausted)
    with pytest.raises(solver.CentroidRecurrenceUnresolved) as caught:
        solver.solve_centroid_recurrence([[.5, .5]], [[0., 0.]])
    assert caught.value.diagnostics["status"] == "RESOURCE_EXHAUSTED"
    assert caught.value.diagnostics["lp_calls"] == 0
    assert "raw_vector" not in caught.value.diagnostics


@pytest.mark.parametrize("point,origin", [([np.finfo(float).max, 0.], [-np.finfo(float).max, 0.]),
    ([1e305, 0.], [0., 0.])])
def test_finite_input_nonfinite_arithmetic_never_publishes_output(point, origin):
    """Reject overflowed model or objective arithmetic while preserving the input values."""
    with np.errstate(over="ignore", invalid="ignore"):
        with pytest.raises(solver.CentroidRecurrenceUnresolved) as caught:
            solver.solve_centroid_recurrence([point], [origin])
    assert caught.value.diagnostics["status"] in {"NONFINITE_MODEL", "NUMERICAL_UNRESOLVED"}
    assert caught.value.diagnostics["lp_calls"] == 0
    assert "raw_vector" not in caught.value.diagnostics


@pytest.mark.parametrize("gap", [float("nan"), float("inf"), -1e-12])
def test_invalid_fresh_gaps_never_publish_output(monkeypatch, gap):
    """Reject a nonfinite or negative oracle certificate without rounding it."""

    def invalid(model, profile, backend):
        """Supply a deliberately invalid fresh diagnostic for the acceptance gate."""
        return sparse.csc_matrix((model["variable_count"], 1)), profile, {
            "g_upper": gap, "oracle_primal_residual": 0.}

    monkeypatch.setattr(solver, "_oracle", invalid)
    with pytest.raises(solver.CentroidRecurrenceUnresolved) as caught:
        solver.solve_centroid_recurrence([[.5, .5]], [[0., 0.]])
    assert caught.value.diagnostics["status"] == "INVALID_GAP"
    assert "raw_vector" not in caught.value.diagnostics


def test_tiny_negative_raw_is_unresolved_without_clipping(monkeypatch):
    """Require strict raw nonnegativity while preserving measured profile tolerance."""
    model = solver._model(np.array([[.5, .5]]), np.array([[0., 0.]]))
    model["constant"] = np.array([-1e-12, 0.])
    backend = SimpleNamespace(lp_calls=0)

    def certified(model, profile, backend):
        """Isolate the final raw-value gate from an otherwise valid tiny gap."""
        return sparse.csc_matrix((model["variable_count"], 1)), profile, {
            "g_upper": 0., "oracle_primal_residual": 0.}

    monkeypatch.setattr(solver, "_oracle", certified)
    with pytest.raises(solver.CentroidRecurrenceUnresolved, match="Final profile/raw/sum/support"):
        solver._solve_model(model, backend, solver.time.perf_counter(), {})


def test_simplex_repair_is_the_only_permitted_clipping():
    """Bound coefficient repair and preserve arbitrarily small positive support."""
    repaired = solver._repair_simplex(np.array([1.+1e-13, -1e-13]))
    assert np.array_equal(repaired, [1., 0.])
    with pytest.raises(solver.CentroidRecurrenceUnresolved):
        solver._repair_simplex(np.array([1.+1e-8, -1e-8]))
    flows, profiles, weights = solver._remove_zeros([1, 2, 3], [1, 2, 3], np.array([1., 1e-200, 0.]))
    assert flows == profiles == [1, 2] and weights[1] == 1e-200
