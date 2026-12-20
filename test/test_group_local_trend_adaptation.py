"""Analytic behavior of the neutral R55 two-channel kernel."""

from dataclasses import replace
import json
import math

import pytest

from ..features.confirmed_analysis_scope import ConfirmedAnalysisScope, GroupScopeAdmission
from ..features.group_local_trend_inputs import GroupLocalTrendFact
from ..features.group_local_trend_wall_geometry import AnalyticCircleCarrier, AnalyticLineCarrier, OriginalWallFact, SupportInterval
from ..features.scene_contract import AnalysisDomain


def _run(groups=(), walls=(), *, complete=True, euclidean_pairs=None):
    """Exercise the public kernel at its accepted neutral scope handoff."""
    from ..features.group_local_trend_adaptation import calculate_local_trend_adaptation

    ids = tuple(group.group_id for group in groups)
    admissions = tuple(GroupScopeAdmission(item.group_id, item.member_ids, "admitted", None) for item in groups)
    scope = ConfirmedAnalysisScope(None, None, AnalysisDomain("room", (), None, "explicit"), (), {}, ids,
                                   admissions, {"admitted_group_ids": ids}, {}, "fixture", complete,
                                   "computed" if complete else "partial")
    return calculate_local_trend_adaptation(scope, groups, walls, euclidean_pairs=euclidean_pairs).to_dict()


def _group(identity, point, angle=0., *, height=2., length=2., coverage=1.):
    """Create one complete original with an intentionally different axis center."""
    return GroupLocalTrendFact(identity, (identity + "-member",), "computed",
                               {"angle": angle, "direction_status": "undefined" if angle is None else "computed"},
                               point, (100., 100.), height, height, length, length, coverage,
                               {"scope_content_fingerprint": "fixture", "geometry_complete": point is not None,
                                "mean_is_complete": height is not None, "centroid_source_ref": "ref:" + identity})


def _wall(carrier, *, support=None, status="computed", height=2., identity="wall", scope_status="admitted"):
    """Make a bound Task 2 wall record with complete or observed-only station support."""
    support = (SupportInterval(carrier.source_ref, 0., carrier.length),) if support is None else support
    record = OriginalWallFact(identity, "computed" if height is not None else "partial", (carrier,), support, height,
                              ("analytic_source",), {"scope_status": scope_status, "support_status": status,
                              "metric_endpoint_policy": "finite_analytic_endpoints_v1",
                              "scope_content_fingerprint": "fixture", "domain_ref": "room"})
    return replace(record, coverage={**record.coverage, "total_supported_length_m":
                   record.supported_length_m if status == "computed" else None})


def _value(reading, expected, *, tolerance=2e-6):
    """Check independent values against both the reading and the outward interval."""
    assert reading["status"] == "computed", reading
    assert reading["value"] == pytest.approx(expected, abs=tolerance)
    low, high = reading["bounds"]
    assert low - 8 * math.ulp(expected) <= expected <= high + 8 * math.ulp(expected)


@pytest.mark.parametrize(("angle", "a", "b"), [(0., 1., 1.), (45., .5, 0.), (90., 0., 1.)])
def test_axes_are_independent_unordered_channels(angle, a, b):
    """A/B endpoints use unsigned axes, one shared denominator and one unordered row."""
    groups = (_group("a", (0., 0.)), _group("b", (2., 0.), angle, height=32.))
    result = _run(groups)
    assert result == _run(tuple(reversed(groups)))
    pair, = result["pairs"]
    assert pair["group_ids"] == ("a", "b")
    _value(pair["distance"], 2.)
    _value(pair["alignment"]["A"], a)
    _value(pair["alignment"]["B"], b)
    _value(result["nodes"][0]["combined"]["A"], a)
    _value(result["nodes"][0]["combined"]["B"], b)
    assert pair["endpoints"]["a"]["influence"]["value"] / pair["endpoints"]["b"]["influence"]["value"] == pytest.approx(2.)
    json.dumps(result, allow_nan=False)


def test_empty_zero_missing_and_lower_median_cases():
    """Empty, exact zero and absent geometry remain distinguishable across scale and nodes."""
    assert _run()["distance_scale"]["status"] == "not_available"
    result = _run((_group("a", (0., 0.)), _group("b", (0., 0.), None)))
    assert result["distance_scale"]["all_distances_zero"]
    assert result["distance_scale"]["zero_mass"] == 1
    assert result["pairs"][0]["alignment"]["A"]["value"] is None
    assert result["nodes"][0]["combined"]["A"]["value"] is None
    result = _run((_group("a", (0., 0.)), _group("b", (1., 0.)), _group("c", None)))
    assert result["distance_scale"]["status"] == "partial"
    assert result["distance_scale"]["value"] == 1
    assert result["nodes"][0]["combined"]["A"]["status"] == "partial"


def test_direct_frame_cannot_supply_local_alignment_or_projected_length():
    """Direct kernel callers cannot select one representative of a square as a major axis."""
    frame = replace(_group("a", (0., 0.)), overall_group_axis={
        "angle": 0., "period_degrees": 90, "direction_status": "computed"})
    result = _run((frame, _group("b", (2., 0.))))
    pair, = result["pairs"]
    _value(pair["distance"], 2.)
    for mode in ("A", "B"):
        assert pair["alignment"][mode]["value"] is None
        assert "single_group_axis_required" in pair["alignment"][mode]["reasons"]
    assert pair["endpoints"]["b"]["budget"]["value"] is None


def test_ray_length_measure_and_overlap_invariance():
    """A wall ray has nearest zero and continuous positive distance mass with a known integral."""
    carrier = AnalyticLineCarrier((0., 0.), (4., 0.), "line")
    target = _group("g", (0., 0.))
    plain = _run((target,), (_wall(carrier),))
    _value(plain["distance_scale"], 2.)
    assert plain["distance_scale"]["zero_mass"] == 0
    row, = plain["group_walls"]
    _value(row["distance_range"]["nearest"], 0.)
    expected = (4 / 3) * (2. ** .25) * (6. ** .75 - 2. ** .75) / 4.
    _value(row["normalized_distance_integral"], expected)
    _value(plain["nodes"][0]["wall"]["A"], 1.)
    intervals = tuple(SupportInterval("line", start, finish) for start, finish in ((4., 1.), (0., 2.), (0., 1.)))
    overlapping = _run((target,), (_wall(carrier, support=intervals),))
    assert overlapping["distance_scale"] == plain["distance_scale"]
    assert overlapping["nodes"] == plain["nodes"]


@pytest.mark.parametrize("point,expected_scale", [((0., 0.), 2.), ((3., 0.), math.sqrt(13.))])
def test_complete_circle_center_and_offset(point, expected_scale):
    """The mathematical circle has an atom at its center and an analytic offset median."""
    target = _group("g", point)
    circle = AnalyticCircleCarrier((0., 0.), 2., 17., 17., "circle", periodic=True, sense=-1)
    result = _run((target,), (_wall(circle),))
    _value(result["distance_scale"], expected_scale)
    _value(result["nodes"][0]["core"]["A"], .5)
    _value(result["nodes"][0]["core"]["B"], .5)
    assert result["nodes"][0]["wall"]["A"]["status"] == "computed"
    assert result["nodes"][0]["wall"]["B"]["status"] == "computed"
    if point == (0., 0.):
        row, = result["group_walls"]
        _value(row["normalized_distance_integral"], 2. ** -.25)
        _value(result["nodes"][0]["wall"]["A"], .5)
        _value(result["nodes"][0]["wall"]["B"], .5)


def test_group_and_wall_coverage_independent_of_missing_required_height():
    """Missing own height only removes that group's source influence, and partial length adds no wall vote."""
    carrier = AnalyticLineCarrier((0., 2.), (4., 2.), "line")
    groups = (_group("a", (0., 0.), height=None), _group("b", (4., 0.)))
    result = _run(groups, (_wall(carrier, status="partial", height=None),))
    assert result["distance_scale"]["observed_source_pairs"] == 1
    assert result["distance_scale"]["expected_source_pairs"] == 3
    a, b = result["nodes"]
    assert a["group"]["A"]["value"] == pytest.approx(1.)
    assert b["group"]["A"]["value"] is None
    _value(a["group"]["core"]["A"], 1.)
    assert result["scene"]["combined"]["A"]["status"] == "partial"
    assert all(row["distance_range"]["nearest"]["value"] is not None for row in result["group_walls"])
    assert all(row["contribution"]["denominator"]["value"] is None for row in result["group_walls"])


def test_negative_geometry_is_invalid_but_preserves_distance_and_direction():
    """Reject malformed factors without hiding independently valid raw observations."""
    result = _run((_group("a", (0., 0.)), _group("b", (4., 0.), height=-1.)))
    pair, = result["pairs"]
    _value(pair["distance"], 4.)
    _value(pair["alignment"]["A"], 1.)
    assert pair["endpoints"]["a"]["budget"]["status"] == "invalid"



def test_unweighted_wall_core_is_independent_of_target_centroid_and_wall_height():
    """A qualified target axis can compare a wall tangent even without distance or budget."""
    wall = _wall(AnalyticLineCarrier((0., 2.), (4., 2.), "line"), height=None)
    result = _run((_group("g", None),), (wall,))
    node, = result["nodes"]
    _value(node["core"]["A"], 1.)
    _value(node["wall"]["core"]["B"], 1.)
    assert node["wall"]["A"]["value"] is None
    assert result["distance_scale"]["status"] == "not_available"


@pytest.mark.parametrize("angle,a,b", ((0., 1., 1.), (45., .5, 0.), (90., 0., 1.)))
@pytest.mark.parametrize("support", ((), (SupportInterval("line", 1., 2.),)))
def test_original_wall_direction_survives_missing_physical_support_and_height(angle, a, b, support):
    """A constant wall direction remains one usable reference without a size budget."""
    wall = _wall(AnalyticLineCarrier((0., 2.), (4., 2.), "line"),
                 support=support, status="partial", height=None)
    result = _run((_group("g", None, angle),), (wall,))
    row, = result["group_walls"]
    node, = result["nodes"]
    _value(row["core"]["source_mass"], 1.)
    _value(row["core"]["numerators"]["A"], a)
    _value(row["core"]["numerators"]["B"], b)
    _value(node["wall"]["core"]["A"], a)
    _value(node["wall"]["core"]["B"], b)
    assert row["core"]["basis"] == "original_wall_constant_tangent"
    assert row["budget"]["value"] is None
    assert row["contribution"]["denominator"]["value"] is None
    assert result["distance_scale"]["status"] == "not_available"


def test_parallel_wall_carriers_supply_one_direction_without_inventing_length():
    """Splitting or offsetting parallel carriers cannot add original-wall direction votes."""
    wall = _wall(AnalyticLineCarrier((0., 0.), (4., 0.), "line"),
                 support=(), status="partial", height=None)
    wall = replace(wall, carriers=(*wall.carriers,
                   AnalyticLineCarrier((8., .2), (5., .2), "reverse-offset")))
    result = _run((_group("g", None, 90.),), (wall,))
    row, = result["group_walls"]
    _value(row["core"]["source_mass"], 1.)
    _value(result["nodes"][0]["wall"]["core"]["A"], 0.)
    assert row["original_length_m"]["value"] is None
    assert row["occupancy"]["value"] is None


def test_unresolved_wall_scope_cannot_supply_a_direction_vote():
    """Direction availability does not authorize an unresolved wall to enter the domain."""
    wall = _wall(AnalyticLineCarrier((0., 0.), (4., 0.), "line"),
                 support=(), status="partial", height=None, scope_status="unresolved")
    row, = _run((_group("g", None),), (wall,))["group_walls"]
    assert row["core"]["source_mass"]["value"] is None


def test_bent_wall_without_support_cannot_take_only_its_first_direction():
    """Distinct native directions need their measure rather than an arbitrary first branch."""
    wall = _wall(AnalyticLineCarrier((0., 0.), (4., 0.), "line"),
                 support=(), status="partial", height=None)
    wall = replace(wall, carriers=(*wall.carriers,
                   AnalyticLineCarrier((4., 0.), (4., 2.), "vertical")))
    row, = _run((_group("g", None),), (wall,))["group_walls"]
    assert row["core"]["source_mass"]["value"] is None


def test_zero_complete_reference_does_not_reduce_coverage():
    """A known zero source budget has exact zero effect without becoming an unknown reference."""
    groups = (_group("a", (0., 0.)), _group("b", (1., 0.), 90., height=0.), _group("c", (-1., 0.)))
    node = _run(groups)["nodes"][0]
    _value(node["combined"]["A"], 1.)
    assert node["combined"]["coverage"]["zero_mass_source_ids"] == ("b",)
    _value(node["core"]["A"], .5)


@pytest.mark.parametrize("case", ("known_zero", "observed_zero_with_missing_source", "no_source"))
def test_zero_node_mass_is_distinct_from_unobserved_mass(case):
    """Retain zero A/B numerators and denominator even when neither score exists."""
    target = _group("a", (0., 0.))
    zero = _group("b", (1., 0.), height=0.)
    missing = _group("c", (2., 0.), height=None)
    groups, status, expected_count, observed_count = {
        "known_zero": ((target, zero), "computed", 1, 1),
        "observed_zero_with_missing_source": ((target, zero, missing), "partial", 2, 1),
        "no_source": ((target,), "not_available", 0, 0),
    }[case]
    node = _run(groups)["nodes"][0]
    for channel in (node["group"], node["combined"]):
        assert all(channel[mode]["status"] == "not_available" and channel[mode]["value"] is None
                   for mode in ("A", "B"))
        assert channel["coverage"]["expected_sources"] == expected_count
        assert channel["coverage"]["observed_sources"] == observed_count
        for reading in (channel["denominator"], *channel["numerators"].values()):
            assert reading["status"] == status
            assert reading["value"] == (0. if observed_count else None)
            assert reading["bounds"] == ((0., 0.) if observed_count else None)
            if observed_count:
                assert "no_positive_common_denominator" not in reading["reasons"]
                assert ("incomplete_reference_coverage" in reading["reasons"]) == (status == "partial")


def test_known_zero_wall_mass_remains_visible_without_a_score():
    """A wall with complete geometry and zero height has exact zero weighted mass."""
    wall = _wall(AnalyticLineCarrier((0., 0.), (1., 0.), "line"), height=0.)
    result = _run((_group("g", (0., 0.)),), (wall,))
    _value(result["group_walls"][0]["contribution"]["denominator"], 0.)
    node, = result["nodes"]
    for channel in (node["wall"], node["combined"]):
        _value(channel["denominator"], 0.)
        assert channel["coverage"]["zero_mass_sources"] == ({"source_id": "wall", "kind": "wall"},)
        for mode in ("A", "B"):
            _value(channel["numerators"][mode], 0.)
            assert channel[mode]["status"] == "not_available"


def test_known_missing_target_height_does_not_reduce_its_group_score_coverage():
    """The common geometry scales use usable positive sources without filling missing heights."""
    groups = (_group("a", (0., 0.), height=None), _group("b", (1., 0.)))
    a, b = _run(groups)["nodes"]
    _value(a["group"]["A"], 1.)
    assert b["group"]["A"]["value"] is None


def test_one_wall_budget_keeps_original_share_if_a_tangent_cannot_be_certified():
    """A reliable constant-radius arc distance can survive a phase precision limit."""
    line = AnalyticLineCarrier((0., 0.), (1., 0.), "line")
    arc = AnalyticCircleCarrier((0., 0.), 1., 1e60, 1e60, "arc", angular_span=1.)
    wall = _wall(line)
    runs = (*wall.support_intervals, SupportInterval("arc", 0., 1.))
    wall = replace(wall, carriers=(line, arc), support_intervals=runs,
                   coverage={**wall.coverage, "total_supported_length_m": 2.})
    result = _run((_group("g", (0., 0.)),), (wall,))
    row, = result["group_walls"]
    line_integral = 4 / 3 * (2. ** .75 - 1.)
    assert result["distance_scale"]["observed_source_pairs"] == 1
    _value(row["normalized_distance_integral"], (line_integral + 2. ** -.25) / 2)
    assert row["weighted_length_fraction"]["value"] == pytest.approx(.5)
    assert row["contribution"]["denominator"]["value"] == pytest.approx(line_integral / 2.)
    assert row["contribution"]["numerators"]["A"]["value"] == pytest.approx(line_integral / 2.)
    assert result["nodes"][0]["wall"]["B"]["status"] == "partial"
    assert result["nodes"][0]["core"]["denominator"]["value"] == pytest.approx(.5)


def test_bound_upstream_euclidean_atom_preserves_raw_identity_and_rejects_altered_payload():
    """A same-ID altered distance or missing upstream row cannot silently switch sources."""
    from ..features.group_distance import EuclideanPairObservation

    groups = (_group("a", (0., 0.)), _group("b", (3., 4.), 90.))
    pair = EuclideanPairObservation("upstream-actual-pair", ("b", "a"),
             {"status": "computed", "units": "m", "value": 5., "centroid_source_refs": ("ref:b", "ref:a")},
             {"a": {"centroid": (0., 0.), "centroid_source_ref": "ref:a"},
              "b": {"centroid": (3., 4.), "centroid_source_ref": "ref:b"}})
    raw = _run(groups, euclidean_pairs=(pair,))["pairs"][0]
    _value(raw["distance"], 5.)
    assert raw["distance"]["upstream_pair_id"] == pair.pair_id
    tampered = replace(pair, reading={**pair.reading, "value": 4.})
    changed = _run(groups, euclidean_pairs=(tampered,))["pairs"][0]
    assert changed["distance"]["status"] == "invalid"
    _value(changed["alignment"]["A"], 0.)
    assert _run(groups, euclidean_pairs=())["pairs"][0]["distance"]["status"] == "not_available"
    with pytest.raises(ValueError, match="duplicate"):
        _run(groups, euclidean_pairs=(pair, replace(pair, pair_id="second-claim")))


def test_offset_arc_rotation_reversal_and_whole_turn_seam_invariance():
    """A monotone chord law has a midpoint median in arc length, independent of sense and seam."""
    target = _group("g", (3., 0.), 20.)
    forward = AnalyticCircleCarrier((0., 0.), 2., 0., 1.5, "circle")
    reverse = AnalyticCircleCarrier((0., 0.), 2., 1.5, 3., "circle", sense=-1)
    a = _run((target,), (_wall(forward),))
    b = _run((target,), (_wall(reverse),))
    scale = math.sqrt(13. - 12. * math.cos(.75))
    _value(a["distance_scale"], scale)
    _value(b["distance_scale"], scale)
    rotated = AnalyticCircleCarrier((5., -4.), 4., math.pi / 2, math.pi / 2 + 1.5, "circle", angular_span=1.5)
    scaled = _run((_group("g", (5., 2.), 110., height=4., length=4.),), (_wall(rotated, height=4.),))
    _value(scaled["distance_scale"], 2. * scale)
    for mode in ("A", "B"):
        observed = a["nodes"][0]["wall"][mode]["value"]
        _value(b["nodes"][0]["wall"][mode], observed, tolerance=1e-6)
        assert scaled["nodes"][0]["wall"][mode]["value"] == pytest.approx(observed, abs=1e-6)
    circle1 = AnalyticCircleCarrier((0., 0.), 2., 0., 0., "full", periodic=True)
    circle2 = replace(circle1, start_angle=3., sense=-1)
    assert _run((target,), (_wall(circle1),))["nodes"] == _run((target,), (_wall(circle2),))["nodes"]


def test_certified_resource_refusal_leaves_core_available(monkeypatch):
    """A one-panel cap cannot certify a curved weighted score, but analytic core remains usable."""
    from ..features import group_local_trend_adaptation as kernel

    monkeypatch.setattr(kernel, "MAX_PANELS", 1)
    target = _group("g", (3., 0.))
    circle = AnalyticCircleCarrier((0., 0.), 2., 0., 0., "circle", periodic=True)
    result = _run((target,), (_wall(circle),))
    node, = result["nodes"]
    _value(node["core"]["A"], .5)
    assert node["wall"]["A"]["status"] == "partial"
    assert node["wall"]["A"]["value"] is None
    assert node["wall"]["A"]["bounds"] is not None
    assert result["group_walls"][0]["numerical"]["resource_reason"] == "quadrature_resource_limit"


def test_unequal_source_weights_and_equal_node_summary_have_analytic_controls():
    """Weak reference improvement raises A at fixed weights; the scene gives one vote per node."""
    groups = (_group("a", (0., 0.)), _group("strong", (1., 0.), height=32.),
              _group("weak", (-1., 0.), 90., height=2.))
    base = _run(groups)
    _value(base["nodes"][0]["combined"]["A"], 2. / 3.)
    improved = _run((*groups[:2], replace(groups[2], overall_group_axis={"angle": 45., "direction_status": "computed"})))
    _value(improved["nodes"][0]["combined"]["A"], 5. / 6.)
    assert base["distance_scale"] == improved["distance_scale"]
    assert improved["scene"]["combined"]["A"]["value"] == pytest.approx(
        sum(node["combined"]["A"]["value"] for node in improved["nodes"]) / 3.)


def test_lower_median_at_exact_atom_and_continuous_plateau_end():
    """An atom and a gap use the lower quantile with no closeness threshold on CDF mass."""
    from ..features.group_local_trend_adaptation import _WallDistance, _scale_quantile, _wall_facts
    from ..features.group_local_trend_numerics import iv
    from ..features.group_local_trend_wall_numerics import target_run

    def ray(length):
        """Create the independent uniform-distance law of a wall on a ray."""
        wall = _wall_facts(_wall(AnalyticLineCarrier((0., 0.), (float(length), 0.), "line")))
        return _WallDistance(wall, "g", (target_run(wall.runs[0], (0., 0.)),), None)

    exact, _, certified = _scale_quantile((iv(1), iv(3)), ())
    assert certified and exact == iv(1)
    for distribution, atom, expected in ((ray(2), 4, 2), (ray(4), 1, 1)):
        interval, _, certified = _scale_quantile((iv(atom),), (distribution,))
        assert certified and interval.lo <= expected <= interval.hi


def test_parallel_offsets_remain_distinct_under_the_same_original_wall_vote():
    """Length-weight distinct offset lines while rejecting a second coincident carrier address."""
    lower = AnalyticLineCarrier((0., 0.), (2., 0.), "lower")
    upper = AnalyticLineCarrier((2., 2.), (0., 2.), "upper")
    wall = _wall(lower)
    both = replace(wall, carriers=(lower, upper), support_intervals=(*wall.support_intervals, SupportInterval("upper", 0., 2.)),
                   coverage={**wall.coverage, "total_supported_length_m": 4.})
    result = _run((_group("a", (0., 0.)),), (both,))
    _value(result["distance_scale"], 2.)
    assert result["distance_scale"]["observed_source_pairs"] == 1
    _value(result["group_walls"][0]["original_length_m"], 4.)
    _value(result["nodes"][0]["wall"]["A"], 1.)
    duplicate = replace(lower, source_ref="upper", start=lower.end, end=lower.start)
    damaged = _run((_group("a", (0., 0.)),), (replace(both, carriers=(lower, duplicate)),))
    assert damaged["distance_scale"]["observed_source_pairs"] == 0
    assert damaged["group_walls"][0]["budget"]["value"] is None
    assert "unproved_canonical_wall_carrier_uniqueness" in damaged["group_walls"][0]["original_length_m"]["reasons"][0]


def test_pi_constants_bound_independent_rational_machin_enclosure():
    """Verify both stored bounds of mathematical pi without a binary64 transcendental."""
    from fractions import Fraction
    from ..features.group_local_trend_numerics import PI

    def atan_bounds(divisor, count):
        """Use exact rational powers and the first omitted alternating term."""
        total = sum((Fraction((-1) ** k, (2 * k + 1) * divisor ** (2 * k + 1)) for k in range(count)), Fraction(0))
        omitted = Fraction((-1) ** count, (2 * count + 1) * divisor ** (2 * count + 1))
        return tuple(sorted((total, total + omitted)))

    one, two = atan_bounds(5, 64), atan_bounds(239, 20)
    lower, upper = 16 * one[0] - 4 * two[1], 16 * one[1] - 4 * two[0]
    assert Fraction(PI.lo) < lower < upper < Fraction(PI.hi)


def test_true_zero_mass_decay_and_excluded_wall_stay_distinct():
    """Exact coincident centers use P=1 and an excluded wall remains audit only."""
    groups = (_group("a", (0., 0.)), _group("b", (0., 0.), 90.))
    wall = _wall(AnalyticLineCarrier((0., 1.), (2., 1.), "ref"), scope_status="excluded")
    result = _run(groups, (wall,))
    assert result["scope"]["walls"][0]["scope_status"] == "excluded"
    assert not result["group_walls"]
    assert result["distance_scale"]["all_distances_zero"]
    assert result["distance_scale"]["expected_source_pairs"] == 1
    _value(result["pairs"][0]["endpoints"]["a"]["influence"], 1.)
    _value(result["nodes"][0]["combined"]["A"], 0.)
    _value(result["nodes"][0]["combined"]["B"], 1.)
