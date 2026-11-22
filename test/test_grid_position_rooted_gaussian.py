"""Check fixed-Grid Gaussian facts against semantics and a scalar pair-sum oracle."""

from itertools import combinations
import math

import numpy as np
import pytest

from ..features import grid_position_rooted_gaussian as gaussian


def _values(points, origins):
    """Apply the declared package formula only to inspect kernel semantic controls."""
    facts = gaussian.comparison_facts(points, origins)
    values = [1.] * len(points)
    for pair in facts["pairs"]:
        difference = min(_normalized(branch) for branch in
                         (pair, *pair.get("subdivision_comparisons", [])))
        for index in (pair["i"], pair["j"]):
            values[index] = min(values[index], difference)
    return np.asarray(values)


def _normalized(branch):
    """Apply the fixed processing ratio without fitting or rescaling scene values."""
    denominator = branch["source_norm2"] + branch["peer_norm2"]
    residual = branch["registration_residual2"] + branch.get("continuation_residual2", 0.)
    sigma = .25 * branch.get("scale_bays", 1.)
    rho = math.exp(-residual / (2 * sigma ** 2))
    return max(0., denominator - 2 * rho * branch["cross_overlap"]) / denominator


def test_eighth_bay_column_uses_third_supported_subdivision_recurrence():
    """A regular four-root column must not compare only against whole-bay spans."""
    points = [[2.2, 1.85 - row * .125] for row in range(4)]
    origins = [[x, y] for x in range(5) for y in range(2)]
    values = _values(points, origins)
    assert np.all(values < .15)
    assert values[1:3] == pytest.approx([.00857414, .00857414], abs=1e-8)
    facts = gaussian.comparison_facts(points, origins)
    for index in range(4):
        incident = [(pair, branch) for pair in facts["pairs"] if index in (pair["i"], pair["j"])
                    for branch in (pair, *pair["subdivision_comparisons"])]
        pair, chosen = min(incident, key=lambda item: _normalized(item[1]))
        assert chosen["scale_bays"] == .125
        assert chosen["third_index"] not in (pair["i"], pair["j"])


def _scalar_pair(points, i, j, width, height, h=1.):
    """Independently sum scalar Gaussian terms without NumPy matrix arithmetic."""
    def clearance(point):
        """Measure exact rectangular-domain support on the scalar oracle path."""
        return max(0., min(point[0], point[1], width - point[0], height - point[1]))

    def cloud(root, peer):
        """Retain signed original coordinates and each occurrence's shared weight."""
        relative = [[point[axis] - points[root][axis] for axis in range(2)] for point in points]
        weights = []
        for point, offset in zip(points, relative):
            translated = [offset[axis] + points[peer][axis] for axis in range(2)]
            weights.append(min(1., min(clearance(point), clearance(translated)) / (.25 * h))
                           * math.exp(-sum(value ** 2 for value in offset) / (2 * h ** 2)))
        return relative, weights

    def overlap(first, second):
        """Sum every ordered occurrence pair, including self and multiplicity."""
        return math.fsum(a * b * math.exp(-sum((x - y) ** 2 for x, y in zip(p, q)) / (2 * (.25 * h) ** 2))
            for p, a in zip(*first) for q, b in zip(*second))

    first, second = cloud(i, j), cloud(j, i)
    return (overlap(first, first), overlap(second, second), overlap(first, second),
            math.fsum(first[1]), math.fsum(second[1]))


def test_complete_pair_facts_match_independent_scalar_oracle():
    """Both self terms and the cross sum reproduce independent direct scalar sums."""
    points = [[.2, .4], [.8, .5], [1.2, .4], [1.2, .4], [1.6, 1.3]]
    origins = [[x, y] for x in range(2) for y in range(2)]
    facts = gaussian.comparison_facts(points, origins)
    assert [(pair["i"], pair["j"]) for pair in facts["pairs"]] == list(combinations(range(5), 2))
    for pair in facts["pairs"]:
        expected = _scalar_pair(points, pair["i"], pair["j"], 2, 2)
        actual = [pair[key] for key in ("source_norm2", "peer_norm2", "cross_overlap", "source_mass", "peer_mass")]
        assert actual == pytest.approx(expected, rel=2e-14, abs=2e-14)
        delta = np.asarray(points[pair["j"]]) - points[pair["i"]]
        assert pair["registration_residual2"] == min(sum((delta - t) ** 2) for t in facts["translations"])
    assert facts["planned_pair_terms"] == 10 * 25 * 4


def test_subdivision_facts_match_independent_scalar_kernel_and_joint_support_oracles():
    """Fine self/cross sums and the joint witness are independently reconstructible."""
    points = [[.2, .4], [.7, .45], [1.2, .4], [1.2, .4], [1.6, 1.3]]
    facts = gaussian.comparison_facts(points, [[x, y] for x in range(2) for y in range(2)])
    for pair in facts["pairs"]:
        i, j = pair["i"], pair["j"]
        assert pair["scale_bays"] == 1 and pair["continuation_residual2"] == 0
        assert pair["third_index"] is None and pair["continuation_side"] is None
        for branch in pair["subdivision_comparisons"]:
            h = branch["scale_bays"]
            expected = _scalar_pair(points, i, j, 2, 2, h)
            assert [branch[key] for key in ("source_norm2", "peer_norm2", "cross_overlap", "source_mass", "peer_mass")] == pytest.approx(expected, abs=2e-14, rel=2e-14)
            candidates = []
            for t in ((h, 0), (-h, 0), (0, h), (0, -h)):
                residual = math.fsum((points[j][axis] - points[i][axis] - t[axis]) ** 2 for axis in range(2))
                for k in range(len(points)):
                    if k in (i, j):
                        continue
                    for side, expected_point in (("before_source", [points[i][axis] - t[axis] for axis in range(2)]),
                                                 ("after_peer", [points[j][axis] + t[axis] for axis in range(2)])):
                        continuation = math.fsum((points[k][axis] - expected_point[axis]) ** 2 for axis in range(2))
                        candidates.append(((residual + continuation) / h ** 2, t, k, side, residual, continuation))
            minimum = min(candidate[0] for candidate in candidates)
            actual = (branch["registration_residual2"] + branch["continuation_residual2"]) / h ** 2
            assert actual == pytest.approx(minimum, abs=1e-14)
            matching = next(candidate for candidate in candidates if candidate[1:4] ==
                (tuple(branch["translation"]), branch["third_index"], branch["continuation_side"]))
            assert branch["registration_residual2"] == pytest.approx(matching[4], abs=1e-14)
            assert branch["continuation_residual2"] == pytest.approx(matching[5], abs=1e-14)


def test_subdivision_rhythm_requires_continuation_and_survives_fixed_phase():
    """A transverse departure loses recurrence while a coherent off-axis phase retains it."""
    origins = [[x, y] for x in range(5) for y in range(2)]
    regular = np.asarray([[2.2, 1.85 - row * .125] for row in range(4)])
    assert np.max(_values(regular + [.07, -.3], origins)) < .15
    moved = regular.copy()
    moved[2, 0] += .08
    assert np.min(_values(moved, origins)) > .89
    isolated = regular[:2]
    assert np.min(_values(isolated, origins)) > .998
    assert all(not pair["subdivision_comparisons"] for pair in gaussian.comparison_facts(isolated, origins)["pairs"])
    assert np.min(_values([[2.2, 1.], [2.2, 1.], [2.2, 1.]], origins)) > .999


def test_subdivision_values_keep_axis_permutation_and_internal_crossing_continuity():
    """Fine branch selection cannot introduce identity-order or ordinary-axis jumps."""
    origins = np.asarray([[x, y] for x in range(5) for y in range(2)])
    points = np.asarray([[2.2, 1.25 - row * .125] for row in range(4)])
    expected = _values(points, origins)
    permutation = [2, 0, 3, 1]
    restored = np.empty(4)
    restored[permutation] = _values(points[permutation], origins[::-1])
    assert restored == pytest.approx(expected, abs=2e-12)
    assert _values(points[:, ::-1], origins[:, ::-1]) == pytest.approx(expected, abs=2e-12)
    values = []
    for delta in (-1e-9, 0., 1e-9):
        moved = points.copy()
        moved[2, 1] += delta
        values.append(_values(moved, origins))
    assert np.max(np.abs(values[0] - values[2])) < 1e-7


@pytest.mark.parametrize("seed", (0, 1, 2))
def test_unstructured_random37_does_not_receive_near_zero_subdivision_values(seed):
    """Third support rejects the easy accidental-neighbor zeros in fixed negative controls."""
    points = np.random.default_rng(seed).uniform([.2, .2], [4.8, 1.8], size=(37, 2))
    values = _values(points, [[x, y] for x in range(5) for y in range(2)])
    assert np.min(values) > .1 and np.median(values) > .25
    assert np.max(values) <= 1


def test_multiscale_resource_admission_counts_all_scales_before_kernel_work(monkeypatch):
    """A scene admitted by the old single-scale estimate must respect the new total work cap."""
    monkeypatch.setitem(gaussian.NUMERICAL_RECIPE, "maximum_pair_terms", 500)
    with pytest.raises(gaussian.GaussianPositionUnavailable, match="resource_limit"):
        gaussian.comparison_facts([[.2 + index * .2, .5] for index in range(5)], [[0, 0], [1, 0]])


def test_complete_repeat_coherent_phase_and_coincident_multiplicity():
    """Exact repeats survive phase changes; one context's duplicate remains visible."""
    origins = [[x, 0] for x in range(3)]
    base = [[x + phase, .5] for x in range(3) for phase in (.2, .8)]
    assert _values(base, origins) == pytest.approx([0.] * 6, abs=1e-12)
    assert _values([[x + .05, y] for x, y in base], origins) == pytest.approx([0.] * 6, abs=1e-12)
    collapsed = [[x + .2, .5] for x in range(3) for _ in range(2)]
    assert _values(collapsed, origins) == pytest.approx([0.] * 6, abs=1e-12)
    duplicate = [*base[:2], [1.2, .5], [1.2, .5], *base[4:]]
    values = _values(duplicate, origins)
    assert values[2] == values[3] and values[2] > .1
    assert np.all(values >= 0) and np.all(values <= 1)


def test_complete_span_support_rejects_three_bay_fragment_and_retains_abab():
    """A two-bay period needs two complete periods in the fixed Grid inventory."""
    origins3, origins4 = [[[x, 0] for x in range(count)] for count in (3, 4)]
    three = gaussian.comparison_facts([[x, .5] for x in (.1, 1.1, 2.1, 1.6)], origins3)
    assert three["translations"] == [[-1, 0], [1, 0]]
    assert min(_values([[x, .5] for x in (.1, 1.1, 2.1, 1.6)], origins3)) > .1
    abab, aabb = [[[x, .5] for x in coordinates] for coordinates in
                  ((.25, 1.75, 2.25, 3.75), (.25, 1.25, 2.75, 3.75))]
    assert [2, 0] in gaussian.comparison_facts(abab, origins4)["translations"]
    assert _values(abab, origins4) == pytest.approx([0.] * 4, abs=1e-12)
    assert min(_values(aabb, origins4)) > .1
    assert _values([[.3, .4], [1.3, 1.4]], [[x, y] for x in range(2) for y in range(2)]) == pytest.approx([0., 0.], abs=1e-12)


@pytest.mark.parametrize("center", (1., 1.5))
def test_whole_vector_is_continuous_at_internal_axes_and_translation_ties(center):
    """Stationary roots retain the same limits when another root crosses an axis or tie."""
    origins = [[x, 0] for x in range(3)]
    vectors = [_values([[.2, .5], [1.2, .5], [2.2, .5], [2.8, .5], [center + delta, .5]], origins)
               for delta in (-1e-9, 0., 1e-9)]
    assert np.isfinite(vectors).all()
    assert np.max(np.abs(vectors[0] - vectors[2])) < 1e-7


def test_axis_exchange_origin_order_and_original_root_permutation_preserve_values():
    """The fixed ordinal ruler has no identity-order or arbitrary axis preference."""
    origins = np.asarray([[x, y] for x in range(4) for y in range(2)])
    points = np.asarray([[.2, .3], [1.2, .3], [2.7, .8], [3.2, 1.4], [1.6, 1.1]])
    expected = _values(points, origins)
    permutation = [3, 1, 4, 0, 2]
    restored = np.empty(5)
    restored[permutation] = _values(points[permutation], origins[::-1])
    assert restored == pytest.approx(expected, abs=2e-12)
    assert _values(points[:, ::-1], origins[:, ::-1]) == pytest.approx(expected, abs=2e-12)


def test_declared_short_departure_branch_leaves_exact_repeat_without_reversal():
    """The frozen small displacement control has increasing nearest recurrence discrepancy."""
    origins = [[x, 0] for x in range(3)]
    base = np.asarray([[x + phase, .5] for x in range(3) for phase in (.2, .8)])
    values = []
    for delta in (0., .025, .05, .1):
        points = base.copy()
        points[2, 0] += delta
        values.append(_values(points, origins)[2])
    assert values[0] < 1e-12 and all(first < second for first, second in zip(values, values[1:]))


@pytest.mark.parametrize("points,origins", (
    ([[True, .5], [1.2, .5]], [[0, 0], [1, 0]]),
    ([[np.bool_(True), .5], [1.2, .5]], [[0, 0], [1, 0]]),
    ([[float("nan"), .5], [1.2, .5]], [[0, 0], [1, 0]]),
    ([[.2, float("inf")], [1.2, .5]], [[0, 0], [1, 0]]),
    ([.2, .5], [[0, 0], [1, 0]]),
    ([[.2], [1.2]], [[0, 0], [1, 0]]),
    ([{0: .2, 1: .5}, [1.2, .5]], [[0, 0], [1, 0]]),
    ({(.2, .5), (1.2, .5)}, [[0, 0], [1, 0]]),
    ([[.2, .5], [1.2, .5]], [[False, 0], [1, 0]]),
    ([[.2, .5], [1.2, .5]], [[0, 0], [0, 0]]),
    ([[.2, .5], [1.2, .5]], [[0, 0], [1.5, 0]]),
    ([[.2, .5], [1.2, .5]], []),
))
def test_malformed_inputs_fail_before_numeric_coercion(points, origins):
    """Boolean, nonfinite, wrong-shape and duplicate/noninteger facts are invalid."""
    with pytest.raises(ValueError) as error:
        gaussian.comparison_facts(points, origins)
    assert not isinstance(error.value, gaussian.GaussianPositionUnavailable)


@pytest.mark.parametrize("points,origins,reason", (
    ([], [[0, 0], [1, 0]], "at_least_two"),
    ([[.2, .5]], [[0, 0], [1, 0]], "at_least_two"),
    ([[.2, .5], [.7, .5]], [[0, 0]], "no_supported"),
    ([[.2, .5], [2.2, .5]], [[0, 0], [2, 0]], "complete_rectangular"),
    ([[0, .5], [1.2, .5]], [[0, 0], [1, 0]], "strictly_inside"),
    ([[-.1, .5], [1.2, .5]], [[0, 0], [1, 0]], "strictly_inside"),
    ([[.2, .5]] * 100, [[0, 0], [1, 0]], "resource_limit"),
))
def test_intact_unsupported_contexts_keep_specific_unavailable_reasons(points, origins, reason):
    """No actual comparison or admitted support is represented by a computed zero."""
    with pytest.raises(gaussian.GaussianPositionUnavailable, match=reason):
        gaussian.comparison_facts(points, origins)
