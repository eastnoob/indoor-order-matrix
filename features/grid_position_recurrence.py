"""Solve fixed finite-bay centroid recurrence without source or geometry access."""

from __future__ import annotations

import math
from numbers import Real
import time
from types import MappingProxyType

import highspy
import numpy as np
from scipy import sparse


ALGORITHM_VERSION = "grid-centroid-recurrence/1"
NUMERICAL_RECIPE = MappingProxyType({
    "model": "indexed-centroid-fractional-finite-bay-L1",
    "gamma": 1.0,
    "objective": "sum(l_i**2)+r**2/N",
    "raw_attribution": "l_i+r/N",
    "dictionary": "exact-cartesian-clamped-breakpoints",
    "objective_scale_exponent": 20,
    "gap_target": 1e-10,
    "primal_feasibility_tolerance": 1e-9,
    "dual_feasibility_tolerance": 1e-9,
    "simplex_tolerance": 1e-12,
    "deadline_seconds": 600.0,
    "maximum_lp_calls": 1000,
    "maximum_minor_steps": 1000,
    "consecutive_stall_limit": 10,
    "corrected_support_extra": 2,
    "transient_support_extra": 3,
    "backend": "highspy/1.16.0",
    "solver": "simplex",
    "simplex_strategy": 4,
    "parallel": "off",
    "threads": 1,
    "presolve": "on",
    "arithmetic_guard_epsilon_multiplier": 128.0,
})
_EPS = np.finfo(float).eps
_SIMPLEX_TOL = NUMERICAL_RECIPE["simplex_tolerance"]
_FEAS_TOL = NUMERICAL_RECIPE["primal_feasibility_tolerance"]
_OPTIONS = MappingProxyType({
    "output_flag": False, "solver": "simplex", "simplex_strategy": 4,
    "parallel": "off", "threads": 1, "presolve": "on",
    "primal_feasibility_tolerance": _FEAS_TOL,
    "dual_feasibility_tolerance": NUMERICAL_RECIPE["dual_feasibility_tolerance"],
})


class CentroidRecurrenceUnresolved(RuntimeError):
    """Carry numerical/resource diagnostics without publishing an accepted vector."""

    def __init__(self, status, message, diagnostics=None):
        """Retain an explicit terminal status and its measured diagnostic values."""
        self.diagnostics = {**(diagnostics or {}), "status": status, "message": message}
        super().__init__(f"{status}: {message}")


def _fail(status, message, diagnostics=None):
    """Stop known numerical failures while leaving programming exceptions visible."""
    raise CentroidRecurrenceUnresolved(status, message, diagnostics)


def _check_time(start, phase):
    """Apply the same inclusive deadline to preparation, optimization and checks."""
    elapsed = time.perf_counter() - start
    if elapsed > NUMERICAL_RECIPE["deadline_seconds"]:
        _fail("TIME_CAP", phase, {"runtime_seconds": elapsed, "phase": phase})
    return elapsed


def _coordinates(value, label):
    """Validate indexed finite coordinate rows before coercion erases boolean types."""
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


def _model(z, origins):
    """Construct the complete exact dictionary and unchanged sparse reduced model."""
    n, m = len(z), len(origins)
    # All signed breakpoints preserve the entire profile set; near atoms stay distinct.
    axes = [np.unique(np.concatenate(([0.0, 1.0], np.clip(
        z[:, dimension, None] - origins[None, :, dimension], 0.0, 1.0).ravel())))
        for dimension in range(2)]
    dictionary = np.array([(x, y) for x in axes[0] for y in axes[1]])
    k = len(dictionary)
    slots = (origins[:, None, :] + dictionary[None, :, :]).reshape(m * k, 2)
    costs = np.abs(z[:, None, :] - slots[None, :, :]).sum(axis=2)
    if not np.all(np.isfinite(costs)):
        _fail("NONFINITE_MODEL", "Finite coordinates produced nonfinite transport costs")
    nx = n * m * k
    variable_count = nx + k
    x_index = np.arange(nx).reshape(n, m * k)
    row_indices = np.concatenate([np.repeat(np.arange(n), m * k),
        np.tile(n + np.arange(m * k), n), np.repeat(n + np.arange(m * k), 1),
        np.repeat(n + m * k, k)])
    column_indices = np.concatenate([x_index.ravel(), x_index.ravel(),
        nx + np.tile(np.arange(k), m), nx + np.arange(k)])
    values = np.concatenate([np.ones(2 * nx), -np.ones(m * k), np.full(k, float(m))])
    a = sparse.coo_matrix((values, (row_indices, column_indices)),
        shape=(n + m * k + 1, variable_count)).tocsr()
    b = np.concatenate([np.ones(n), np.zeros(m * k), [2.0 * n]])
    profile_rows = np.concatenate([np.repeat(np.arange(n), m * k), np.full(nx, n), np.full(k, n)])
    profile_columns = np.concatenate([x_index.ravel(), x_index.ravel(), nx + np.arange(k)])
    profile_values = np.concatenate([(costs - 1.0).ravel(), -np.ones(nx), np.full(k, float(m))])
    p = sparse.coo_matrix((profile_values, (profile_rows, profile_columns)),
        shape=(n + 1, variable_count)).tocsr()
    # One motif column feeds every closed bay copy, including coincident boundary slots.
    return {"n": n, "m": m, "k": k, "nx": nx, "a": a, "b": b, "p": p,
        "constant": np.concatenate([np.ones(n), [0.0]]),
        "scale": np.concatenate([np.ones(n), [1.0 / math.sqrt(n)]]),
        "dictionary": dictionary, "costs": costs, "variable_count": variable_count}


def _residual(model, theta):
    """Measure every original inequality and nonnegative-variable violation."""
    return max(0.0, float(np.max(model["a"] @ theta - model["b"])), float(-np.min(theta)))


class _PersistentLP:
    """Retain one public HiGHS model and basis with exact objective-unit conversion."""

    def __init__(self, model, start):
        """Submit unchanged sparse constraints with zero costs and no initialization run."""
        self.model, self.start = model, start
        self.lp_calls = 0
        self.last_call = None
        self.h = highspy.Highs()
        for name, value in _OPTIONS.items():
            self._require_ok(self.h.setOptionValue(name, value), f"setOptionValue:{name}")
            status, actual = self.h.getOptionValue(name)
            self._require_ok(status, f"getOptionValue:{name}")
            if actual != value:
                _fail("BACKEND_FAILURE", f"HiGHS option mismatch: {name}")
        a, b = model["a"], model["b"]
        submitted = a.tocsc()
        matrix = highspy.HighsSparseMatrix()
        matrix.format_ = highspy.MatrixFormat.kColwise
        matrix.num_col_, matrix.num_row_ = a.shape[1], a.shape[0]
        matrix.start_, matrix.index_, matrix.value_ = submitted.indptr, submitted.indices, submitted.data
        lp = highspy.HighsLp()
        lp.num_col_, lp.num_row_ = a.shape[1], a.shape[0]
        lp.sense_, lp.offset_ = highspy.ObjSense.kMinimize, 0.0
        lp.col_cost_ = np.zeros(a.shape[1])
        lp.col_lower_, lp.col_upper_ = np.zeros(a.shape[1]), np.full(a.shape[1], highspy.kHighsInf)
        lp.row_lower_, lp.row_upper_ = np.full(a.shape[0], -highspy.kHighsInf), b
        lp.a_matrix_ = matrix
        self._require_ok(self.h.passModel(lp), "passModel")
        self.columns = np.arange(a.shape[1], dtype=np.int32)
        # Readback prevents a sparse-format or bounds handoff from changing the feasible set.
        actual = self.h.getLp()
        stored = actual.a_matrix_
        stored_a = sparse.csc_matrix((stored.value_, stored.index_, stored.start_), shape=a.shape)
        if (stored.format_ != highspy.MatrixFormat.kColwise or (stored_a != a).nnz
                or actual.sense_ != highspy.ObjSense.kMinimize or actual.offset_ != 0.0
                or not np.array_equal(actual.row_upper_, b)
                or not np.all(np.isneginf(actual.row_lower_))
                or not np.all(np.asarray(actual.col_lower_) == 0.0)
                or not np.all(np.isposinf(actual.col_upper_))
                or not np.all(np.asarray(actual.col_cost_) == 0.0)):
            _fail("BACKEND_FAILURE", "Original sparse matrix/bounds/sense handoff mismatch")
        _check_time(start, "after_backend_preparation")

    @staticmethod
    def _require_ok(status, phase):
        """Reject public API warnings instead of silently changing numerical policy."""
        if status != highspy.HighsStatus.kOk:
            _fail("BACKEND_FAILURE", f"Public highspy API rejected {phase}: {status}")

    def __call__(self, d):
        """Scale only original costs and restore actual objective/row-dual units once."""
        _check_time(self.start, "before_lp")
        if self.lp_calls >= NUMERICAL_RECIPE["maximum_lp_calls"]:
            _fail("LP_CALL_CAP", "Maximum actual backend runs reached")
        if d.shape != (self.model["variable_count"],) or d.dtype != np.float64 or not np.all(np.isfinite(d)):
            _fail("NONFINITE_ORACLE", "LP objective must be finite original-unit binary64")
        with np.errstate(over="raise", under="raise", invalid="raise"):
            scaled = np.ldexp(d, NUMERICAL_RECIPE["objective_scale_exponent"])
            restored = np.ldexp(scaled, -NUMERICAL_RECIPE["objective_scale_exponent"])
        if (not np.all(np.isfinite(scaled)) or np.count_nonzero(scaled) != np.count_nonzero(d)
                or not np.array_equal(restored.view(np.uint64), d.view(np.uint64))):
            _fail("NONFINITE_ORACLE", "Objective scale does not round-trip exactly")
        basis_before = bool(self.h.getBasis().valid)
        self._require_ok(self.h.changeColsCost(len(d), self.columns, scaled), "changeColsCost")
        self.lp_calls += 1
        self._require_ok(self.h.run(), "run")
        _check_time(self.start, "after_lp_run")
        model_status = self.h.getModelStatus()
        if model_status != highspy.HighsModelStatus.kOptimal:
            _fail("BACKEND_FAILURE", f"LP oracle nonoptimal: {model_status}")
        solution, basis, info = self.h.getSolution(), self.h.getBasis(), self.h.getInfo()
        x, actual_dual = np.asarray(solution.col_value), np.asarray(solution.row_dual)
        if (not all((solution.value_valid, solution.dual_valid, basis.valid, info.valid))
                or x.shape != d.shape or actual_dual.shape != self.model["b"].shape
                or not np.all(np.isfinite(x)) or not np.all(np.isfinite(actual_dual))
                or not math.isfinite(info.objective_function_value)
                or _residual(self.model, x) > _FEAS_TOL or np.max(actual_dual) > _FEAS_TOL):
            _fail("BACKEND_FAILURE", "Public HiGHS solution failed original feasibility/validity checks")
        # Returned dual underflow is diagnostic; full original-unit repair decides usability.
        with np.errstate(over="raise", under="ignore", invalid="raise"):
            row_dual = np.ldexp(actual_dual, -NUMERICAL_RECIPE["objective_scale_exponent"])
            objective = float(np.ldexp(info.objective_function_value, -NUMERICAL_RECIPE["objective_scale_exponent"]))
        if not np.all(np.isfinite(row_dual)) or not math.isfinite(objective):
            _fail("NONFINITE_ORACLE", "Inverse-scaled actual objective/row dual is nonfinite")
        original_objective = float(d @ x)
        if not math.isfinite(original_objective):
            _fail("NONFINITE_ORACLE", "Original-cost actual primal objective is nonfinite")
        self.last_call = {"basis_valid_before_cost_update": basis_before,
            "basis_valid": bool(basis.valid), "model_status": str(model_status),
            "simplex_iterations": int(info.simplex_iteration_count),
            "actual_scaled_objective": float(info.objective_function_value),
            "original_unit_objective": objective, "original_cost_dot_primal": original_objective,
            "actual_scaled_maximum_row_dual": float(np.max(actual_dual)),
            "original_unit_maximum_row_dual": float(np.max(row_dual)),
            "inverse_dual_underflow_count": int(np.count_nonzero((actual_dual != 0.0) & (row_dual == 0.0))),
            "inverse_dual_nonexact_roundtrip_count": int(np.count_nonzero(
                np.ldexp(row_dual, NUMERICAL_RECIPE["objective_scale_exponent"]).view(np.uint64)
                != actual_dual.view(np.uint64)))}
        _check_time(self.start, "after_objective_unit_restoration")
        return x, objective, row_dual


def _dual_bound(model, gradient, d, profile, multipliers):
    """Scan a complete original-unit dual and subtract mass correction plus guard."""
    if not np.all(np.isfinite(multipliers)) or np.any(multipliers > 0.0):
        _fail("INVALID_DUAL", "Invalid dual signs or nonfinite values")
    slack = model["a"].astype(np.longdouble).T @ multipliers.astype(np.longdouble) - d.astype(np.longdouble)
    delta = max(np.longdouble(0.0), np.max(slack))
    mass_bound = model["n"] + 2.0 * model["n"] / model["m"]
    constant = np.dot(gradient.astype(np.longdouble), model["constant"].astype(np.longdouble))
    dual_linear = np.dot(multipliers.astype(np.longdouble), model["b"].astype(np.longdouble))
    current = np.dot(gradient.astype(np.longdouble), profile.astype(np.longdouble))
    correction = delta * mass_bound
    guard = np.longdouble(128.0 * _EPS) * (
        1.0 + abs(constant) + abs(dual_linear) + abs(current) + float(np.max(np.abs(d))) * mass_bound)
    lower = constant + dual_linear - correction - guard
    return {"dual_residual": float(delta), "dual_correction": float(correction),
        "arithmetic_guard": float(guard), "lower_bound": float(lower), "g_upper": float(current - lower)}


def _oracle(model, profile, backend):
    """Recover independent generic and structured corrected bounds after one actual LP."""
    gradient = 2.0 * profile * model["scale"] ** 2
    d = np.asarray(model["p"].T @ gradient)
    x, objective, row_dual = backend(d)
    generic = np.minimum(row_dual, 0.0)
    a = -generic[:model["n"]]
    dx, dw = d[:model["nx"]].reshape(model["n"], model["m"], model["k"]), d[model["nx"]:]
    # Slot prices cover every transport inequality; the cap price covers every motif column.
    t = np.maximum(0.0, np.max(-a[:, None, None] - dx, axis=0))
    cap_price = max(0.0, float(np.max((np.sum(t, axis=0) - dw) / model["m"])))
    structured = np.concatenate([-a, -t.ravel(), [-cap_price]])
    bounds = {"generic": _dual_bound(model, gradient, d, profile, generic),
        "structured": _dual_bound(model, gradient, d, profile, structured)}
    vertex_profile = model["constant"] + model["p"] @ x
    primal_value = float(np.dot(gradient, vertex_profile))
    if not np.all(np.isfinite(vertex_profile)) or not math.isfinite(primal_value):
        _fail("NONFINITE_ORACLE", "Oracle profile is nonfinite")
    for name, bound in bounds.items():
        if not all(math.isfinite(value) for value in bound.values()):
            _fail("INVALID_DUAL", f"Nonfinite {name} bound")
        if bound["lower_bound"] > primal_value + bound["arithmetic_guard"]:
            _fail("INVALID_DUAL", f"{name} lower bound exceeds measured oracle primal")
    selected = max(bounds, key=lambda name: bounds[name]["lower_bound"])
    _check_time(backend.start, "after_original_unit_dual_scans")
    return sparse.csc_matrix(x[:, None]), vertex_profile, {
        "dual_bounds": bounds, "selected_dual": selected, "g_upper": bounds[selected]["g_upper"],
        "oracle_primal_residual": _residual(model, x), "oracle_linear_objective": objective}


def _repair_simplex(weights):
    """Repair only the frozen roundoff allowance without deleting positive weights."""
    weights = weights.copy()
    if (not np.all(np.isfinite(weights)) or np.min(weights) < -_SIMPLEX_TOL
            or abs(float(np.sum(weights)) - 1.0) > _SIMPLEX_TOL):
        _fail("NUMERICAL_UNRESOLVED", "Simplex violation exceeds roundoff repair allowance")
    weights[weights < 0.0] = 0.0
    weights /= np.sum(weights)
    return weights


def _mixed_state(model, flows, weights, previous_profile):
    """Reconstruct each corrected feasible flow and check objective monotonicity."""
    weights = _repair_simplex(weights)
    theta = np.asarray(sparse.hstack(flows, format="csc") @ weights).ravel()
    profile = model["constant"] + model["p"] @ theta
    objective = float(np.dot(profile * model["scale"], profile * model["scale"]))
    previous = float(np.dot(previous_profile * model["scale"], previous_profile * model["scale"]))
    allowance = 128.0 * _EPS * max(1.0, abs(previous), abs(objective))
    if not np.all(np.isfinite(theta)) or not np.all(np.isfinite(profile)) or not math.isfinite(objective):
        _fail("NUMERICAL_UNRESOLVED", "Nonfinite corrected mixture")
    if (abs(float(np.sum(weights)) - 1.0) > _SIMPLEX_TOL or np.min(weights) < 0.0
            or _residual(model, theta) > _FEAS_TOL or objective > previous + allowance):
        _fail("NUMERICAL_UNRESOLVED", "Corrected flow/simplex/objective gate failed")
    return weights, theta, profile


def _remove_zeros(flows, profiles, weights):
    """Remove exact zero coefficients while retaining every small positive vertex."""
    keep = np.flatnonzero(weights != 0.0)
    return [flows[i] for i in keep], [profiles[i] for i in keep], weights[keep]


def _boundary_weights(weights, direction):
    """Move to the first algebraic simplex boundary with bounded roundoff repair."""
    decreasing = np.flatnonzero(direction < 0.0)
    if not len(decreasing):
        _fail("NUMERICAL_UNRESOLVED", "No decreasing simplex-boundary coefficient")
    ratios = -weights[decreasing] / direction[decreasing]
    boundary = int(decreasing[int(np.argmin(ratios))])
    step = float(np.min(ratios))
    updated = weights + step * direction
    if abs(float(updated[boundary])) > _SIMPLEX_TOL:
        _fail("NUMERICAL_UNRESOLVED", "Boundary roundoff exceeds allowance")
    # The chosen ratio makes this coefficient zero algebraically, not merely small.
    updated[boundary] = 0.0
    return updated, step


def _compress(model, flows, profiles, weights, theta, profile):
    """Remove affine dependence only after checking represented-profile preservation."""
    while len(weights) > model["n"] + 2:
        scaled = np.array(profiles).T * model["scale"][:, None]
        augmented = np.vstack([scaled, np.ones(len(weights))])
        _, _, vh = np.linalg.svd(augmented, full_matrices=True)
        before = profile.copy()
        proposed, _ = _boundary_weights(weights, vh[-1])
        weights, theta, profile = _mixed_state(model, flows, proposed, profile)
        drift = float(np.linalg.norm((profile - before) * model["scale"]))
        allowance = _SIMPLEX_TOL * max(1.0, float(np.linalg.norm(before * model["scale"])))
        if drift > allowance:
            _fail("NUMERICAL_UNRESOLVED", "Affine compression changed the profile")
        flows, profiles, weights = _remove_zeros(flows, profiles, weights)
    return flows, profiles, weights, theta, profile


def _correct(model, flows, profiles, weights, theta, profile, start):
    """Apply the accepted Wolfe affine correction in small scaled-profile space."""
    for _ in range(NUMERICAL_RECIPE["maximum_minor_steps"]):
        scaled = np.array(profiles).T * model["scale"][:, None]
        differences = scaled[:, 1:] - scaled[:, :1]
        beta, _, _, _ = np.linalg.lstsq(differences, -scaled[:, 0], rcond=None)
        affine = np.concatenate([[1.0 - np.sum(beta)], beta])
        done = bool(np.min(affine) >= -_SIMPLEX_TOL)
        if done:
            proposed = affine
        else:
            proposed, step = _boundary_weights(weights, affine - weights)
            if step < 0.0 or step > 1.0:
                _fail("NUMERICAL_UNRESOLVED", "Wolfe ratio is outside the feasible segment")
        weights, theta, profile = _mixed_state(model, flows, proposed, profile)
        flows, profiles, weights = _remove_zeros(flows, profiles, weights)
        flows, profiles, weights, theta, profile = _compress(model, flows, profiles, weights, theta, profile)
        _check_time(start, "after_affine_correction")
        if done:
            return flows, profiles, weights, theta, profile, False
    return flows, profiles, weights, theta, profile, True


def _solve_model(model, backend, start, progress):
    """Certify each corrected mixture with a fresh global original-unit LP bound."""
    flows = [sparse.csc_matrix((model["variable_count"], 1))]
    profiles = [model["constant"].copy()]
    weights = np.array([1.0])
    theta = np.zeros(model["variable_count"])
    profile = model["constant"].copy()
    stalled, minor_cap, maximum_support, maximum_transient = 0, False, 1, 1
    while True:
        vertex, vertex_profile, diagnostics = _oracle(model, profile, backend)
        primal = _residual(model, theta)
        gap = diagnostics["g_upper"]
        progress.update({"primal_residual": primal, "g_upper": gap,
            "active_support": len(weights), "maximum_corrected_support": maximum_support,
            "maximum_support_with_new_vertex": maximum_transient})
        if primal > _FEAS_TOL or diagnostics["oracle_primal_residual"] > _FEAS_TOL:
            _fail("PRIMAL_FEASIBILITY_FAILURE", "Original flow feasibility gate failed")
        if not math.isfinite(gap) or gap < 0.0:
            _fail("INVALID_GAP", "Fresh corrected gap must be finite and nonnegative")
        if gap <= NUMERICAL_RECIPE["gap_target"]:
            break
        if minor_cap or stalled >= NUMERICAL_RECIPE["consecutive_stall_limit"]:
            _fail("MINOR_CAP" if minor_cap else "NUMERICAL_STALL", "Wolfe correction remains unresolved")
        if backend.lp_calls >= NUMERICAL_RECIPE["maximum_lp_calls"]:
            _fail("LP_CALL_CAP", "Maximum actual backend runs reached")
        previous = float(np.dot(profile * model["scale"], profile * model["scale"]))
        flows.append(vertex)
        profiles.append(vertex_profile)
        weights = np.append(weights, 0.0)
        maximum_transient = max(maximum_transient, len(weights))
        flows, profiles, weights, theta, profile, minor_cap = _correct(
            model, flows, profiles, weights, theta, profile, start)
        maximum_support = max(maximum_support, len(weights))
        new = float(np.dot(profile * model["scale"], profile * model["scale"]))
        allowance = 128.0 * _EPS * max(1.0, abs(previous), abs(new))
        stalled = stalled + 1 if previous - new <= allowance else 0
        # A fresh next oracle certifies this corrected flow; no earlier gap is reused.
    raw = profile[:-1] + profile[-1] / model["n"]
    objective = float(np.dot(profile * model["scale"], profile * model["scale"]))
    if (not np.all(np.isfinite(profile)) or not np.all(np.isfinite(raw))
            or not math.isfinite(objective) or np.min(profile) < -_FEAS_TOL or np.min(raw) < 0.0
            or abs(float(np.sum(raw)) - float(np.sum(profile))) > _FEAS_TOL
            or maximum_support > model["n"] + 2 or maximum_transient > model["n"] + 3):
        _fail("NUMERICAL_UNRESOLVED", "Final profile/raw/sum/support gate failed")
    result = {"status": "TARGET_REACHED", "algorithm_version": ALGORITHM_VERSION,
        "numerical_recipe": dict(NUMERICAL_RECIPE), "profile_l": profile[:-1].tolist(),
        "profile_r": float(profile[-1]), "raw_vector": raw.tolist(), "objective": objective,
        "g_upper": gap, "primal_residual": primal,
        "maximum_raw_error_estimate": math.sqrt(2.0 * gap), "lp_calls": backend.lp_calls,
        "observation_count": model["n"], "bay_count": model["m"], "dictionary_size": model["k"],
        "variable_count": model["variable_count"], "inequality_count": len(model["b"]),
        "active_support": len(weights), "maximum_corrected_support": maximum_support,
        "maximum_support_with_new_vertex": maximum_transient,
        "final_oracle": diagnostics, "backend_version": backend.h.version(),
        "error_bound_qualification": "sqrt(2*g_upper), conditional on measured floating primal feasibility; not interval arithmetic"}
    result["runtime_seconds"] = _check_time(start, "after_final_acceptance_checks")
    return result


def solve_centroid_recurrence(canonical_xy, bay_origins) -> dict:
    """Return one certified contextual raw value per original indexed centroid.

    Inputs are nonempty finite Nx2 observation coordinates and unique Mx2 actual
    bay origins in the atlas's ordinal-bay ruler. Duplicate observations remain
    distinct. Invalid inputs raise ValueError; known numerical/resource failures
    raise CentroidRecurrenceUnresolved with diagnostics, never a usable vector.
    """
    start = time.perf_counter()
    progress = {"lp_calls": 0, "g_upper": None, "primal_residual": None}
    backend = None
    try:
        z, origins = _coordinates(canonical_xy, "canonical_xy"), _coordinates(bay_origins, "bay_origins")
        if len({tuple(point) for point in origins}) != len(origins):
            raise ValueError("bay_origins must be unique")
        _check_time(start, "after_input_validation")
        model = _model(z, origins)
        progress.update({"observation_count": model["n"], "bay_count": model["m"],
            "dictionary_size": model["k"], "variable_count": model["variable_count"]})
        _check_time(start, "after_model_preparation")
        backend = _PersistentLP(model, start)
        return _solve_model(model, backend, start, progress)
    except (FloatingPointError, np.linalg.LinAlgError, MemoryError) as error:
        status = "RESOURCE_EXHAUSTED" if isinstance(error, MemoryError) else "NUMERICAL_UNRESOLVED"
        raise CentroidRecurrenceUnresolved(status, str(error), {
            **progress, "lp_calls": backend.lp_calls if backend is not None else 0,
            "runtime_seconds": time.perf_counter() - start,
            "algorithm_version": ALGORITHM_VERSION, "numerical_recipe": dict(NUMERICAL_RECIPE)}) from error
    except CentroidRecurrenceUnresolved as error:
        error.diagnostics = {**progress, **error.diagnostics,
            "lp_calls": backend.lp_calls if backend is not None else 0,
            "runtime_seconds": time.perf_counter() - start,
            "algorithm_version": ALGORITHM_VERSION, "numerical_recipe": dict(NUMERICAL_RECIPE)}
        raise


__all__ = ["ALGORITHM_VERSION", "NUMERICAL_RECIPE", "CentroidRecurrenceUnresolved", "solve_centroid_recurrence"]
