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
        denominator = pair["source_norm2"] + pair["peer_norm2"]
        rho = math.exp(-pair["registration_residual2"] / (2 * .25 ** 2))
        difference = max(0., denominator - 2 * rho * pair["cross_overlap"]) / denominator
        for index in (pair["i"], pair["j"]):
            values[index] = min(values[index], difference)
    return np.asarray(values)


def _scalar_pair(points, i, j, width, height):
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
            weights.append(min(1., min(clearance(point), clearance(translated)) / .25)
                           * math.exp(-sum(value ** 2 for value in offset) / 2))
        return relative, weights

    def overlap(first, second):
        """Sum every ordered occurrence pair, including self and multiplicity."""
        return math.fsum(a * b * math.exp(-sum((x - y) ** 2 for x, y in zip(p, q)) / (2 * .25 ** 2))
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
    assert facts["planned_pair_terms"] == 10 * 25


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
