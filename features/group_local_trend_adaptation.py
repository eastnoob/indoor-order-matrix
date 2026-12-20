"""Pure R55 original-group local trend adaptation on confirmed neutral facts."""

from dataclasses import dataclass
from decimal import Decimal
from itertools import combinations
from math import dist, isfinite
from types import MappingProxyType
from typing import Any, Iterable, Mapping

from .confirmed_analysis_scope import ConfirmedAnalysisScope, GroupScopeAdmission
from .group_distance import EuclideanPairObservation
from .group_local_trend_inputs import GroupLocalTrendFact
from .group_local_trend_numerics import (
    ABS_TARGET, DOWN, MAX_PANELS, MAX_TOTAL_PANELS, ONE, PI, QUANTILE_PROBES, QUANTILE_TARGET,
    ZERO, Interval, NumericalLimit, alignment_from_dot, angle_degrees, degree_alignment, float_bounds, iv,
    maximum, minimum, precision_policy, sincos, weight,
)
from .group_local_trend_wall_geometry import (
    AnalyticCircleCarrier, AnalyticLineCarrier, OriginalWallFact, _line_key, canonicalize_support_intervals,
)
from .group_local_trend_wall_numerics import carrier_occupancy, core_integrals, integrate, norm, station_run, target_run

_RECIPE = "group-local-trend-adaptation/R55/1"
_WALL_CORE_POLICY = "constant_original_wall_tangent_independent_of_size/1"
_MODES = ("A", "B")


def local_trend_adaptation_recipe() -> dict[str, Any]:
    """Return the versioned calculation policy for identity binding before evaluation."""
    return {"recipe": _RECIPE, "numerical_policy": {
        **precision_policy(), "wall_direction_core_policy": _WALL_CORE_POLICY}}


def _containers(value, mapping_type):
    """Detach all mapping and sequence containers, in either output direction."""
    if isinstance(value, Mapping):
        return mapping_type({key: _containers(item, mapping_type) for key, item in value.items()})
    if isinstance(value, (tuple, list)):
        return tuple(_containers(item, mapping_type) for item in value)
    return value


@dataclass(frozen=True)
class LocalTrendAdaptationResult:
    """Immutable raw result before package publication and freshness checks."""

    scope: Mapping[str, Any]
    numerical_policy: Mapping[str, Any]
    distance_scale: Mapping[str, Any]
    height_scale: Mapping[str, Any]
    length_scale: Mapping[str, Any]
    pairs: tuple[Mapping[str, Any], ...]
    group_walls: tuple[Mapping[str, Any], ...]
    nodes: tuple[Mapping[str, Any], ...]
    scene: Mapping[str, Any]
    recipe: str = _RECIPE

    def __post_init__(self):
        """Detach the result from intermediate computation containers."""
        for name in self.__dataclass_fields__:
            object.__setattr__(self, name, _containers(getattr(self, name), MappingProxyType))

    def to_dict(self):
        """Return fresh plain records with the complete outward interval receipts."""
        return {name: _containers(getattr(self, name), dict) for name in self.__dataclass_fields__}


@dataclass(frozen=True)
class _Pair:
    """One canonical unordered pair with independent distance and alignment."""

    ids: tuple[str, str]
    distance: Interval | None
    distance_reason: str | None
    distance_basis: str | None
    upstream_pair_id: str | None
    alignment: tuple[Interval, Interval] | None
    direction_reason: str | None


@dataclass(frozen=True)
class _Wall:
    """Canonical length facts kept distinct from the observed subset."""

    fact: OriginalWallFact
    runs: tuple
    observed: Interval | None
    length: Interval | None
    envelope: Interval | None
    occupancy: Interval | None
    reason: str | None


@dataclass(frozen=True)
class _WallDistance:
    """Wall geometry at a target before any tangent or height checks."""

    wall: _Wall
    group_id: str
    runs: tuple
    reason: str | None

    @property
    def measured(self):
        """Require original reliable length and a usable law on every run."""
        return self.wall.length is not None and bool(self.runs) and self.reason is None

    def cdf(self, threshold):
        """Normalize once by original length, even with multiple support runs."""
        lengths = tuple(item.mass_below(threshold) for item in self.runs)
        if all(full for _, full in lengths):
            return ONE
        return (sum((length for length, _ in lengths), ZERO) / self.wall.length).clamp(ZERO.lo, ONE.hi)


@dataclass(frozen=True)
class _Contribution:
    """A source's common A/B mass, numerators and independent core evidence."""

    source_id: str
    denominator: Interval | None
    numerators: tuple[Interval, Interval] | None
    core_mass: Interval | None
    core_sums: tuple[Interval, Interval] | None
    weighted_reason: str | None
    core_reason: str | None
    kind: str


def _finite(value):
    """Accept numeric facts without coercing strings or booleans."""
    return type(value) is int or type(value) is float and isfinite(value)


def _record(value=None, *, reasons=(), invalid=False, tolerance=None, certified=True):
    """Publish outward bounds and distinguish incomplete evidence from accuracy limits."""
    reasons = tuple(dict.fromkeys(reason for reason in reasons if reason))
    bounds = None if value is None else float_bounds(value)
    point = None if bounds is None else float(value.midpoint)
    numeric_reason = None
    if value is not None:
        if bounds is None:
            numeric_reason = "finite_serialization_limit"
        elif tolerance is not None and value.width > tolerance:
            numeric_reason = "numerical_width_target_unmet"
        elif not certified:
            numeric_reason = "numerical_certificate_unavailable"
        elif point == 0 and (value.lo > 0 or value.hi < 0):
            numeric_reason = "point_underflow"
    usable = bounds is not None and numeric_reason is None and not invalid
    if invalid:
        status = "invalid"
    elif numeric_reason or usable and reasons:
        status = "partial"
    else:
        status = "computed" if usable else "not_available"
    return {"status": status, "value": point if usable else None, "bounds": bounds,
            "decimal_bounds": None if value is None else (str(value.lo), str(value.hi)),
            "reasons": (*reasons, numeric_reason) if numeric_reason else reasons,
            "numerical_status": "bounded" if bounds is not None else "unavailable"}


def _modes(values, **kwargs):
    """Return A/B as separate directional readings from the shared subset."""
    return {mode: _record(None if values is None else values[index], **kwargs) for index, mode in enumerate(_MODES)}


def _indexed(items, item_type, attribute):
    """Validate record type and unique original identity, then sort canonically."""
    result = {}
    for item in items:
        if not isinstance(item, item_type):
            raise TypeError(f"expected {item_type.__name__} records")
        identity = getattr(item, attribute)
        if not isinstance(identity, str) or not identity or identity in result:
            raise ValueError(f"invalid or duplicate {attribute}")
        result[identity] = item
    return dict(sorted(result.items()))


def _scope_inputs(scope, groups, walls):
    """Bind input records to the admitted complete-original-group scope snapshot."""
    if not isinstance(scope, ConfirmedAnalysisScope) or not scope.content_fingerprint:
        raise TypeError("a bound ConfirmedAnalysisScope is required")
    admitted = tuple(scope.admitted_group_ids)
    if len(set(admitted)) != len(admitted) or set(groups) != set(admitted):
        raise ValueError("group facts must cover exactly the admitted original group identities")
    declared = scope.binding.get("admitted_group_ids")
    if declared is not None and (len(declared) != len(admitted) or set(declared) != set(admitted)):
        raise ValueError("inconsistent confirmed admitted group roster")
    audits = _indexed(scope.group_admissions, GroupScopeAdmission, "group_id")
    if audits and {key for key, item in audits.items() if item.status == "admitted"} != set(admitted):
        raise ValueError("admission audit disagrees with the confirmed roster")
    if scope.complete and any(item.status == "unresolved" for item in audits.values()):
        raise ValueError("complete scope cannot contain unresolved admission evidence")
    for identity, fact in groups.items():
        if fact.coverage.get("scope_content_fingerprint") != scope.content_fingerprint or not fact.member_ids:
            raise ValueError(f"group outside the complete original scope: {identity}")
        if len(set(fact.member_ids)) != len(fact.member_ids) or (audits and set(fact.member_ids) != set(audits[identity].member_ids)):
            raise ValueError(f"group member roster disagrees with its original admission: {identity}")
    for identity, fact in walls.items():
        if (fact.coverage.get("scope_content_fingerprint") != scope.content_fingerprint
                or fact.coverage.get("domain_ref") != scope.analysis_domain.id
                or fact.coverage.get("scope_status") not in {"admitted", "unresolved", "excluded"}):
            raise ValueError(f"wall outside the confirmed roster binding: {identity}")
    return audits


def _input_distances(pairs, groups):
    """Index typed upstream observations at unique unordered in-scope addresses."""
    if pairs is None:
        return None
    indexed = {}
    for pair in _indexed(pairs, EuclideanPairObservation, "pair_id").values():
        if not isinstance(pair.group_ids, (tuple, list)) or any(
            not isinstance(item, str) or not item for item in pair.group_ids
        ):
            raise ValueError("malformed Euclidean pair endpoint identity")
        ids = tuple(sorted(pair.group_ids))
        if len(ids) != 2 or ids[0] == ids[1] or any(item not in groups for item in ids) or ids in indexed:
            raise ValueError("malformed, duplicate or out-of-scope Euclidean pair address")
        indexed[ids] = pair
    return indexed


def _axis(fact):
    """Read only a usable overall group axis from the accepted descriptor."""
    descriptor = fact.overall_group_axis
    if (descriptor.get("period_degrees", 180) != 180
            or any(issue.get("reason") == "single_group_axis_required" for issue in fact.failures)):
        return None, "single_group_axis_required"
    if descriptor.get("direction_status") != "computed":
        return None, "missing_overall_group_axis"
    angle = descriptor.get("angle")
    if not _finite(angle):
        return None, "invalid_overall_group_axis"
    return angle_degrees(angle), None


def _center(fact):
    """Use only the admitted complete Body union centroid as distance origin."""
    return fact.union_centroid if fact.coverage.get("geometry_complete") is True else None


def _pair_distance(first, second, upstream):
    """Use the bound upstream atom or measure from the same accepted centroids."""
    left, right = _center(first), _center(second)
    if left is None or right is None:
        return None, "missing_complete_union_centroid", None, None
    if upstream is None:
        return norm(*(iv(a) - b for a, b in zip(left, right))), None, "complete_group_body_union_centroids", None
    pair = upstream.get((first.group_id, second.group_id))
    if pair is None:
        return None, "missing_supplied_euclidean_pair", None, None
    reading = pair.reading
    if not isinstance(reading, Mapping) or reading.get("status") != "computed":
        return None, "upstream_euclidean_pair_unavailable", None, pair.pair_id
    value = reading.get("value")
    by_id = {first.group_id: first, second.group_id: second}
    refs = tuple(by_id[identity].coverage.get("centroid_source_ref") for identity in pair.group_ids)
    bad = "invalid_supplied_euclidean_pair"
    if (not _finite(value) or value < 0 or reading.get("units") != "m" or not all(refs)
            or not isinstance(reading.get("centroid_source_refs"), (tuple, list))
            or tuple(reading["centroid_source_refs"]) != refs or value != dist(left, right)
            or (value == 0 and left != right) or not isinstance(pair.geometry_audit, Mapping)):
        return None, bad, None, pair.pair_id
    for identity, ref in zip(pair.group_ids, refs):
        row = pair.geometry_audit.get(identity)
        if (not isinstance(row, Mapping) or row.get("centroid_source_ref") != ref
                or not isinstance(row.get("centroid"), (tuple, list)) or tuple(row["centroid"]) != _center(by_id[identity])):
            return None, bad, None, pair.pair_id
    return iv(value), None, "bound_euclidean_pair_observation", pair.pair_id


def _pairs(groups, axes, upstream):
    """Build symmetric evidence before computing asymmetric endpoint influence."""
    result = []
    for first, second in combinations(groups, 2):
        one, one_reason = axes[first]
        two, two_reason = axes[second]
        try:
            alignment = None if one is None or two is None else degree_alignment(one, two)
            direction_reason = one_reason or two_reason
        except NumericalLimit as error:
            alignment, direction_reason = None, str(error)
        distance, reason, basis, source = _pair_distance(groups[first], groups[second], upstream)
        result.append(_Pair((first, second), distance, reason, basis, source, alignment, direction_reason))
    return tuple(result)


def _wall_facts(fact):
    """Validate the accepted canonical support and the declaration of whole-wall length."""
    scope_status = fact.coverage["scope_status"]
    if scope_status != "admitted":
        return _Wall(fact, (), None, None, None, None, "wall_scope_" + scope_status)
    carriers = {carrier.source_ref: carrier for carrier in fact.carriers}
    policy = fact.coverage.get("metric_endpoint_policy")
    supports = canonicalize_support_intervals(fact.support_intervals)
    keys = {}
    for identity in {support.carrier_ref for support in supports}:
        carrier = carriers[identity]
        key = (carrier.kind, carrier.center, carrier.radius) if isinstance(carrier, AnalyticCircleCarrier) else ("line", *_line_key(carrier))
        keys.setdefault(key, []).append(identity)
    # Task 2 normalizes exact coincident carriers before writing a fact. A
    # malformed bypass cannot earn extra length by choosing different refs.
    duplicates = {item for identities in keys.values() if len(identities) > 1 for item in identities}
    runs, reasons = [], []
    if duplicates:
        reasons.append("unproved_canonical_wall_carrier_uniqueness")
    for support in supports:
        if support.carrier_ref in duplicates:
            continue
        try:
            runs.append(station_run(carriers[support.carrier_ref], support, policy))
        except NumericalLimit as error:
            reasons.append(str(error))
    observed = sum((run.length for run in runs), ZERO) if runs else None
    total = fact.coverage.get("total_supported_length_m")
    if total is not None and (not _finite(total) or total < 0):
        reasons.append("invalid_declared_original_wall_length")
    if (fact.coverage.get("support_status") != "computed" or not runs or reasons
            or not _finite(total) or total <= 0 or total != fact.supported_length_m):
        reasons.append("incomplete_original_wall_length")
        return _Wall(fact, tuple(runs), observed, None, None, None, "; ".join(reasons))
    try:
        length, envelope, occupancy = carrier_occupancy(runs)
    except NumericalLimit as error:
        return _Wall(fact, tuple(runs), observed, None, None, None, str(error))
    return _Wall(fact, tuple(runs), observed, length, envelope, occupancy, None)


def _wall_distance(fact, wall):
    """Preserve observed distances independently of direction, height and full length."""
    center = _center(fact)
    if center is None:
        return _WallDistance(wall, fact.group_id, (), "missing_complete_union_centroid")
    runs, reasons = [], []
    for item in wall.runs:
        try:
            row = target_run(item, center)
            runs.append(row)
            if row.reason and row.atom is None:
                reasons.append(row.reason)
        except NumericalLimit as error:
            reasons.append(str(error))
    return _WallDistance(wall, fact.group_id, tuple(runs), "; ".join(reasons) if reasons else wall.reason)


def _scale_quantile(atoms, distributions, failures=None):
    """Find the strict-positive lower median with exact CDF equality on the upper side."""
    if not distributions:
        middle = (len(atoms) - 1) // 2
        lower, upper = (sorted(getattr(item, key) for item in atoms)[middle] for key in ("lo", "hi"))
        bracket = Interval(lower, upper)
        return bracket, 0, lower > 0 and bracket.width <= DOWN.multiply(QUANTILE_TARGET, upper)
    count = len(atoms) + len(distributions)
    low = ZERO.lo
    high = max([item.hi for item in atoms] + [max(run.maximum_distance.hi for run in law.runs) for law in distributions])
    probes = 0

    def mark(threshold):
        """Classify only one-sided comparisons to the exact half measure."""
        nonlocal probes
        probes += 1
        below = sum(item.hi <= threshold for item in atoms)
        possibly_below = sum(item.lo <= threshold for item in atoms)
        try:
            mass = Interval(Decimal(below), Decimal(possibly_below)) + sum((law.cdf(threshold) for law in distributions), ZERO)
        except NumericalLimit as error:
            if failures is not None:
                failures.append(str(error))
            # The pre-existing low/high bracket stays valid when this probe
            # cannot classify. An uncertain comparison cannot move either end.
            return 0
        if (2 * mass).hi < count:
            return -1
        if (2 * mass).lo >= count:
            return 1
        return 0

    # Exact atoms and support endpoints can certify plateau boundaries early.
    landmarks = {item.hi for item in atoms if item.lo == item.hi}
    landmarks.update(run.maximum_distance.hi for law in distributions for run in law.runs
                     if run.maximum_distance.lo == run.maximum_distance.hi)
    for candidate in sorted(landmarks)[:32]:
        if low < candidate < high:
            side = mark(candidate)
            if side > 0:
                high = candidate
                break
            if side < 0:
                low = candidate
    while probes < QUANTILE_PROBES:
        bracket = Interval(low, high)
        if low > 0 and bracket.width <= DOWN.multiply(QUANTILE_TARGET, high):
            return bracket, probes, True
        mid = bracket.midpoint
        if mid in (low, high):
            break
        side = mark(mid)
        if side < 0:
            low = mid
        elif side > 0:
            high = mid
        else:
            old = low, high
            left, right = Interval(low, mid).midpoint, Interval(mid, high).midpoint
            for candidate in (left, right):
                if probes >= QUANTILE_PROBES:
                    break
                side = mark(candidate)
                if side < 0:
                    low = candidate
                elif side > 0:
                    high = candidate
                    break
            if old == (low, high):
                break
    return Interval(low, high), probes, False


def _distance_scale(pairs, wall_distances, scope_complete):
    """Give one vote per valid unordered pair or target/original-wall distance law."""
    atoms, distributions, source_rows, omitted = [], [], [], []
    zeros = 0
    for pair in pairs:
        source = {"kind": "group_pair", "group_ids": pair.ids, "upstream_pair_id": pair.upstream_pair_id}
        if pair.distance is None or pair.distance.lo <= 0 < pair.distance.hi:
            omitted.append({**source, "reason": pair.distance_reason or "unproved_positive_group_distance"})
        elif pair.distance == ZERO:
            zeros += 1
            source_rows.append({**source, "measure": "zero_dirac"})
        else:
            atoms.append(pair.distance)
            source_rows.append({**source, "measure": "positive_dirac"})
    for law in wall_distances:
        source = {"kind": "group_wall", "group_id": law.group_id, "wall_id": law.wall.fact.wall_id}
        if not law.measured:
            omitted.append({**source, "reason": law.reason or "incomplete_wall_distance_measure"})
            continue
        atom = law.runs[0].atom
        if atom is not None and all(run.atom == atom for run in law.runs):
            atoms.append(atom)
            measure = "positive_dirac"
        else:
            distributions.append(law)
            measure = "original_wall_length_probability_measure"
        source_rows.append({**source, "measure": measure})
    positive = len(atoms) + len(distributions)
    reasons = []
    if omitted:
        reasons.append("incomplete_distance_source_pair_coverage")
    if not scope_complete:
        reasons.append("unresolved_original_group_admission")
    scale, probes, usable = None, 0, False
    if positive:
        failures = []
        scale, probes, usable = _scale_quantile(atoms, distributions, failures)
        if not usable:
            reasons.extend((*failures, "quantile_probe_limit" if probes >= QUANTILE_PROBES
                            else "quantile_relative_width_target_unmet"))
    all_zero = positive == 0 and zeros > 0
    if all_zero:
        scale, usable = ZERO, True
    if not positive and not all_zero:
        reasons.append("no_observed_distance_mass")
    reading = _record(scale, reasons=reasons, certified=usable)
    reading.update(expected_source_pairs=len(pairs) + len(wall_distances), observed_source_pairs=positive + zeros,
                   observed_mass=positive + zeros, positive_mass=positive, zero_mass=zeros, omitted_mass=len(omitted),
                   expected_source_pairs_lower_bound=not scope_complete, all_distances_zero=all_zero,
                   source_rows=tuple(source_rows), omitted_source_rows=tuple(omitted), probes=probes,
                   units="m", method="strict_positive_length_measure_lower_median")
    return scale if usable else None, all_zero, reading


def _factor(value, *, max_value=None, allowed=True):
    """Separate absent factors, invalid values and valid degenerate zero evidence."""
    if value is None:
        return None, "missing", False
    if not _finite(value) or value < 0 or (max_value is not None and value > max_value):
        return None, "invalid", True
    if not allowed:
        return None, "unproved", False
    return iv(value), None, False


def _factor_rows(groups, walls):
    """Prepare factors by original identity without substituting a missing term."""
    result = {}
    for identity, item in groups.items():
        # A direct kernel caller may supply a frame alongside lengths measured
        # on an arbitrary side. Those lengths cannot enter the common scale.
        complete = (item.coverage.get("geometry_complete") is True
                    and item.overall_group_axis.get("period_degrees", 180) == 180)
        length = _factor(item.occupied_length_m, allowed=complete)
        envelope, _, invalid_envelope = _factor(item.envelope_length_m)
        occupancy = _factor(item.axis_projection_coverage, max_value=1, allowed=complete)
        inconsistent = length[0] is not None and envelope is not None and (
            length[0].lo > envelope.hi or (occupancy[0] is not None and envelope.lo > 0
            and item.occupied_length_m / item.envelope_length_m != item.axis_projection_coverage)
        )
        if invalid_envelope or inconsistent:
            length = occupancy = (None, "invalid", True)
        result["group", identity] = {
            "height": _factor(item.mean_own_height_m, allowed=item.coverage.get("mean_is_complete") is True),
            "length": length, "occupancy": occupancy,
        }
    for identity, item in walls.items():
        if item.fact.coverage["scope_status"] != "excluded":
            invalid_length = "invalid_declared_original_wall_length" in (item.reason or "")
            result["wall", identity] = {
                "height": _factor(item.fact.height_m, allowed=item.fact.coverage["scope_status"] == "admitted"
                                  and item.fact.coverage.get("height_status", "computed") == "computed"),
                "length": (item.length, item.reason, invalid_length),
                "occupancy": (item.occupancy, item.reason, invalid_length),
            }
    return result


def _positive_median(factors, key, scope_complete):
    """Give known positive factors one vote per original source in the common median."""
    votes, missing, zero = [], [], []
    for (kind, source_id), row in factors.items():
        value, reason, invalid = row[key]
        if value is None or (value.lo == 0 < value.hi):
            missing.append({"kind": kind, "source_id": source_id, "reason": reason or "unproved_positive", "invalid": invalid})
        elif value == ZERO:
            zero.append({"kind": kind, "source_id": source_id})
        else:
            votes.append((kind, source_id, value))
    lows, highs = (sorted(getattr(value, endpoint) for _, _, value in votes) for endpoint in ("lo", "hi"))
    median = None
    if votes:
        middle = len(votes) // 2
        median = Interval(lows[middle], highs[middle])
        if len(votes) % 2 == 0:
            median = (median + Interval(lows[middle - 1], highs[middle - 1])) / 2
    reasons = tuple(reason for applies, reason in ((missing, "incomplete_positive_factor_roster"),
                    (not scope_complete, "unresolved_original_group_admission"), (not votes, "no_positive_factor")) if applies)
    receipt = _record(median, reasons=reasons)
    receipt.update(source_rows=tuple({"kind": kind, "source_id": identity} for kind, identity, _ in votes),
                   omitted_source_rows=tuple(missing), zero_source_rows=tuple(zero),
                   expected_sources=len(factors), units="m")
    return median, receipt


def _budget(factors, height_scale, length_scale):
    """Evaluate the fixed fourth-root budget without filling absent geometry factors."""
    reasons = tuple(f"{name}:{reason}" for name, (value, reason, _) in factors.items() if value is None)
    invalid = any(invalid for _, _, invalid in factors.values())
    if height_scale is None or length_scale is None:
        reasons += ("missing_positive_geometry_scale",)
    if reasons:
        return None, reasons, invalid
    height, length, occupancy = (factors[factor][0] for factor in ("height", "length", "occupancy"))
    return ((height / height_scale) * (length / length_scale) * occupancy).fourth_root(), (), False


def _pair_output(pair, budgets, contributions, scale, scale_available, scale_reasons, geometry_reasons):
    """Publish symmetric raw evidence and asymmetric endpoint source budgets."""
    endpoints = {}
    for target, source in (pair.ids, pair.ids[::-1]):
        budget, reasons, invalid = budgets["group", source]
        influence = (budget * weight(scale, pair.distance)
                     if budget is not None and pair.distance is not None and scale_available else None)
        influence_reason = "missing_complete_group_influence" if influence is None else None
        denominator = influence if pair.alignment is not None else None
        numerators = None if denominator is None else tuple(denominator * value for value in pair.alignment)
        weighted_reason = pair.direction_reason or influence_reason
        core_mass = ONE if pair.alignment is not None else None
        contributions[target].append(_Contribution(source, denominator, numerators, core_mass, pair.alignment,
                                                   weighted_reason, pair.direction_reason, "group"))
        endpoints[target] = {"source_group_id": source, "budget": _record(budget, reasons=(*reasons, *geometry_reasons), invalid=invalid),
                             "influence": _record(influence, reasons=(*reasons, *geometry_reasons, *scale_reasons, influence_reason), invalid=invalid),
                             "denominator": _record(denominator, reasons=(weighted_reason, *scale_reasons, *geometry_reasons)),
                             "numerators": _modes(numerators, reasons=(weighted_reason, *scale_reasons, *geometry_reasons))}
    return {"group_ids": pair.ids, "distance": {**_record(pair.distance, reasons=(pair.distance_reason,),
             invalid=pair.distance_reason == "invalid_supplied_euclidean_pair"), "basis": pair.distance_basis,
             "upstream_pair_id": pair.upstream_pair_id, "units": "m"},
            "alignment": _modes(pair.alignment, reasons=(pair.direction_reason,), tolerance=ABS_TARGET,
                                invalid=pair.direction_reason == "invalid_overall_group_axis"), "endpoints": endpoints}


def _direction_vector(axis):
    """Preserve exact plan cardinal directions when the accepted axis is cardinal."""
    if axis == ZERO:
        return ONE, ZERO
    if axis == iv(90):
        return ZERO, ONE
    sine, cosine = sincos(axis * PI / 180)
    return cosine, sine


def _constant_wall_alignment(wall, direction):
    """Read one original-wall direction without requiring a physical support measure."""
    carriers = wall.fact.carriers
    if (wall.fact.coverage["scope_status"] != "admitted" or not carriers
            or any(not isinstance(carrier, AnalyticLineCarrier) for carrier in carriers)
            or len({_line_key(carrier)[:2] for carrier in carriers}) != 1):
        return None
    # Constant tangents have the same A/B at every station. No unknown support
    # length, occupancy or height is needed, and carrier pieces add no votes.
    carrier = carriers[0]
    dx, dy = (iv(end) - start for start, end in zip(carrier.start, carrier.end))
    length = norm(dx, dy)
    dot = (dx * direction[0] + dy * direction[1]) / length
    return alignment_from_dot(dot)


def _wall_output(law, axis_fact, budget_fact, work, scale, scale_available, scale_reasons, geometry_reasons):
    """Use identical wall shares in both weighted numerators and their denominator."""
    wall, runs = law.wall, law.runs
    reasons = (wall.reason, law.reason)
    measured_runs = tuple(run for run in runs if run.reason is None or run.atom is not None)
    nearest = minimum(*(run.minimum_distance for run in measured_runs)) if measured_runs else None
    farthest = maximum(*(run.maximum_distance for run in measured_runs)) if measured_runs else None
    axis, axis_reason = axis_fact
    rad = None if axis is None else axis * PI / 180
    direction = None if axis is None else _direction_vector(axis)
    budget, budget_reasons, invalid_budget = budget_fact
    full_length = wall.length
    core_mass, core_sums, denominator, numerators = None, None, None, None
    core_reason = axis_reason or wall.reason
    weighted_reason = core_reason or ("missing_complete_wall_influence" if budget is None or not scale_available else None)
    distance_values, core_values, weighted_values, run_receipts = [], [], [], []
    panels = 0

    def quadrature(run, tangent):
        """Share one deterministic resource budget across all runs and target/wall rows."""
        nonlocal panels
        values, used, method = integrate(run, scale, tangent, rad,
                                         min(MAX_PANELS - panels, MAX_TOTAL_PANELS - work[0]))
        panels += used
        work[0] += used
        return values, method

    by_station = {run.run: run for run in runs}
    for station in wall.runs:
        run = by_station.get(station)
        core, distance, weighted = None, None, None
        tangent_failure, numeric_failure, method = None, None, None
        if direction is not None:
            try:
                # The unweighted core asks only for tangent. The carrier's own
                # anchor gives a simple auxiliary law even without a target centroid.
                carrier = station.carrier
                anchor = carrier.center if isinstance(carrier, AnalyticCircleCarrier) else carrier.start
                core = core_integrals(target_run(station, anchor), rad, direction)
                core_values.append((station.length, *core))
            except NumericalLimit as error:
                tangent_failure = str(error)
        if run is not None and full_length is not None and scale_available:
            score_tangent = direction if core is not None and budget is not None else None
            try:
                values, method = quadrature(run, score_tangent)
                distance = values[0]
                distance_values.append(distance)
                if len(values) == 3:
                    weighted = values
                    weighted_values.append((run.length, *weighted))
            except NumericalLimit as error:
                numeric_failure = str(error)
                # A failed tangent still permits evaluation of the same distance law.
                if score_tangent is not None:
                    try:
                        values, method = quadrature(run, None)
                        distance = values[0]
                        distance_values.append(distance)
                    except NumericalLimit as distance_error:
                        numeric_failure = f"{numeric_failure}; {distance_error}"
        run_receipts.append({"carrier_ref": station.carrier.source_ref, "length_m": _record(station.length),
                             "station_start_m": _record(station.start), "station_end_m": _record(station.end),
                             "full_circle": station.full_circle, "source_refs": station.source_refs,
                             "ring_refs": station.ring_refs,
                             "direction_status": "computed" if core is not None else "not_available",
                             "distance_integral": _record(distance, reasons=(numeric_failure,)),
                             "core_integrals": _modes(core, reasons=(tangent_failure or axis_reason,)),
                             "weighted_integrals": None if weighted is None else {
                                 "denominator": _record(weighted[0]), "numerators": _modes(weighted[1:])},
                             "weighted_length_used": weighted is not None, "tangent_reason": tangent_failure or axis_reason,
                             "numerical_reason": numeric_failure, "method": method})
    if full_length is not None and core_values:
        core_mass = ONE if len(core_values) == len(wall.runs) else (
            sum((item[0] for item in core_values), ZERO) / full_length).clamp(ZERO.lo, ONE.hi)
        core_sums = tuple((sum((item[index] for item in core_values), ZERO) / full_length).clamp(ZERO.lo, ONE.hi)
                          for index in (1, 2))
    if len(core_values) != len(wall.runs):
        core_reason = core_reason or "incomplete_wall_tangent_length"
    core_basis = "related_support_tangent_integral"
    if direction is not None:
        try:
            constant = _constant_wall_alignment(wall, direction)
            if constant is not None:
                core_mass, core_sums, core_reason = ONE, constant, None
                core_basis = "original_wall_constant_tangent"
        except NumericalLimit as error:
            core_reason = str(error)
    if full_length is not None and budget is not None and weighted_values:
        terms = tuple((sum((item[index] for item in weighted_values), ZERO) / full_length).clamp(ZERO.lo, ONE.hi)
                      for index in (1, 2, 3))
        denominator, *numerators = tuple(budget * term for term in terms)
        numerators = tuple(numerators)
    if len(weighted_values) != len(wall.runs):
        weighted_reason = weighted_reason or "incomplete_wall_weighted_length"
    work_reason = "quadrature_resource_limit" if panels >= MAX_PANELS or work[0] >= MAX_TOTAL_PANELS else None
    normalized = (sum(distance_values, ZERO) / full_length).clamp(ZERO.lo, ONE.hi) if distance_values else None
    if full_length is not None and any(
        (sum((item[index] for item in weighted_values), ZERO) / full_length).width > ABS_TARGET
        for index in (1, 2, 3)
    ):
        weighted_reason = weighted_reason or "wall_quadrature_width_target_unmet"
    fraction_consumed = (sum((item[0] for item in weighted_values), ZERO) / full_length).clamp(ZERO.lo, ONE.hi) if weighted_values else None
    contribution = _Contribution(wall.fact.wall_id, denominator, numerators, core_mass, core_sums,
                                 weighted_reason, core_reason, "wall")
    weighted_reasons = (weighted_reason, *budget_reasons, *scale_reasons, *geometry_reasons)
    row = {"group_id": law.group_id, "wall_id": wall.fact.wall_id, "source_status": wall.fact.status,
           "scope_status": wall.fact.coverage["scope_status"], "observed_length_m": _record(wall.observed, reasons=(wall.reason,)),
           "original_length_m": _record(full_length, reasons=(wall.reason,)), "envelope_length_m": _record(wall.envelope, reasons=(wall.reason,)),
           "occupancy": _record(wall.occupancy, reasons=(wall.reason,)),
           "distance_range": {"nearest": _record(nearest, reasons=reasons),
                              "farthest": _record(farthest, reasons=reasons)},
           "normalized_distance_integral": _record(normalized, tolerance=ABS_TARGET,
               reasons=(*reasons, work_reason, *scale_reasons,
                        "incomplete_wall_distance_integral" if len(distance_values) != len(wall.runs) else None)),
           "budget": _record(budget, reasons=(*budget_reasons, *geometry_reasons), invalid=invalid_budget),
           "weighted_length_fraction": _record(fraction_consumed, reasons=(weighted_reason,)),
           "core": {"basis": core_basis, "source_mass": _record(core_mass, reasons=(core_reason,)),
                    "numerators": _modes(core_sums, reasons=(core_reason,), tolerance=ABS_TARGET)},
           "contribution": {"denominator": _record(denominator, reasons=weighted_reasons, tolerance=ABS_TARGET),
                            "numerators": _modes(numerators, reasons=weighted_reasons, tolerance=ABS_TARGET)},
           "numerical": {"panels": panels, "resource_reason": work_reason, "runs": tuple(run_receipts)}}
    return row, contribution


def _aggregate(sources, *, reasons=(), core=False):
    """Compute a score from one common source subset with independent channel coverage."""
    valid, zero, omitted = [], [], []
    for item in sources:
        denominator, numerators, reason = ((item.core_mass, item.core_sums, item.core_reason) if core else
                                           (item.denominator, item.numerators, item.weighted_reason))
        if denominator is not None and denominator.lo > 0 and numerators is not None:
            valid.append((item.source_id, denominator, numerators, reason, item.kind))
        elif denominator == ZERO and numerators == (ZERO, ZERO) and reason is None:
            zero.append({"source_id": item.source_id, "kind": item.kind})
        else:
            omitted.append({"source_id": item.source_id, "kind": item.kind, "reason": reason or "no_positive_source_mass"})
    observed = len(valid) + len(zero)
    # A measured zero contributes to the observed support sum. Positive mass
    # is required only for dividing that sum into an adaptation score.
    denominator = sum((item[1] for item in valid), ZERO) if observed else None
    numerators = tuple(sum((item[2][index] for item in valid), ZERO) for index in range(2)) if observed else None
    values = tuple((value / denominator).clamp(ZERO.lo, ONE.hi) for value in numerators) if valid else None
    if omitted or any(item[3] for item in valid):
        reasons += ("incomplete_reference_coverage",)
    score_reasons = reasons if valid else (*reasons, "no_positive_common_denominator")
    mass_reasons = reasons if observed else (*reasons, "no_observed_reference_mass")
    result = _modes(values, reasons=score_reasons, tolerance=ABS_TARGET)
    result.update(denominator=_record(denominator, reasons=mass_reasons),
                  numerators=_modes(numerators, reasons=mass_reasons),
                  coverage={"expected_sources": len(sources), "observed_sources": observed,
                            "used_source_ids": tuple(item[0] for item in valid),
                            "used_sources": tuple({"source_id": item[0], "kind": item[4]} for item in valid),
                            "zero_mass_source_ids": tuple(item["source_id"] for item in zero),
                            "zero_mass_sources": tuple(zero),
                            "partial_sources": tuple({"source_id": item[0], "kind": item[4], "reason": item[3]}
                                                     for item in valid if item[3]),
                            "omitted_sources": tuple(omitted)})
    return result, values


def _node(identity, group_sources, wall_sources, scope_reasons, weighted_reasons):
    """Keep group-only, wall-only, combined and core streams independent."""
    groups, group_values = _aggregate(group_sources, reasons=weighted_reasons)
    walls, wall_values = _aggregate(wall_sources, reasons=weighted_reasons)
    combined, combined_values = _aggregate((*group_sources, *wall_sources), reasons=weighted_reasons)
    core, core_values = _aggregate((*group_sources, *wall_sources), reasons=scope_reasons, core=True)
    groups["core"], _ = _aggregate(group_sources, reasons=scope_reasons, core=True)
    walls["core"], _ = _aggregate(wall_sources, reasons=scope_reasons, core=True)
    return {"group_id": identity, "group": groups, "wall": walls, "combined": combined, "core": core}, {
        "group": group_values, "wall": wall_values, "combined": combined_values, "core": core_values}


def _scene(nodes, intervals, scope_reasons):
    """Average one scalar per observed original group in each independent summary."""
    result = {}
    for channel in ("group", "wall", "combined", "core"):
        summary = {}
        for index, mode in enumerate(_MODES):
            present, omitted, partial = [], [], []
            for node in nodes:
                identity = node["group_id"]
                record = node[channel][mode]
                if record["value"] is None:
                    omitted.append(identity)
                else:
                    present.append((identity, intervals[identity][channel][index]))
                    if record["status"] != "computed":
                        partial.append(identity)
            value = sum((item for _, item in present), ZERO) / len(present) if present else None
            reasons = scope_reasons
            if omitted or partial:
                reasons += ("incomplete_original_group_node_coverage",)
            if not present:
                reasons += ("no_valid_original_group_nodes",)
            summary[mode] = {**_record(value, reasons=reasons, tolerance=ABS_TARGET),
                             "expected_groups": len(nodes), "observed_groups": len(present),
                             "used_group_ids": tuple(key for key, _ in present), "partial_group_ids": tuple(partial),
                             "omitted_group_ids": tuple(omitted)}
        result[channel] = summary
    return result


def calculate_local_trend_adaptation(
    scope: ConfirmedAnalysisScope,
    groups: Iterable[GroupLocalTrendFact],
    walls: Iterable[OriginalWallFact],
    *,
    euclidean_pairs: Iterable[EuclideanPairObservation] | None = None,
) -> LocalTrendAdaptationResult:
    """Calculate both R55 fields from current caller-qualified original-scope facts.

    A supplied upstream pair list is authoritative, including its missing rows.
    Each usable row independently agrees with the accepted Body centroid values
    and source references. Current consent and freshness belong to the caller.
    """
    by_group = _indexed(groups, GroupLocalTrendFact, "group_id")
    by_wall = _indexed(walls, OriginalWallFact, "wall_id")
    admissions = _scope_inputs(scope, by_group, by_wall)
    upstream = _input_distances(euclidean_pairs, by_group)
    axes = {identity: _axis(fact) for identity, fact in by_group.items()}
    pairs = _pairs(by_group, axes, upstream)
    wall_facts = {identity: _wall_facts(fact) for identity, fact in by_wall.items()}
    wall_distances = tuple(_wall_distance(group, wall) for group in by_group.values() for wall in wall_facts.values()
                           if wall.fact.coverage["scope_status"] != "excluded")
    scale, all_zero, scale_reading = _distance_scale(pairs, wall_distances, scope.complete)
    scale_available = scale is not None
    scale_reasons = () if scale_reading["status"] == "computed" else ("incomplete_or_unavailable_distance_scale",)
    scope_reasons = () if scope.complete else ("unresolved_original_group_admission",)
    if all_zero:
        scale = None
    factors = _factor_rows(by_group, wall_facts)
    h0, height = _positive_median(factors, "height", scope.complete)
    u0, length = _positive_median(factors, "length", scope.complete)
    # These medians are defined over available positive factors. Their omitted
    # sources already reduce the appropriate source coverage; a target's own
    # missing height cannot independently reduce its complete reference scores.
    geometry_reasons = () if h0 is not None and u0 is not None else ("unavailable_geometry_scales",)
    budgets = {key: _budget(value, h0, u0) for key, value in factors.items()}
    group_sources = {identity: [] for identity in by_group}
    wall_sources = {identity: [] for identity in by_group}
    pair_outputs = tuple(_pair_output(pair, budgets, group_sources, scale, scale_available, scale_reasons, geometry_reasons)
                         for pair in pairs)
    work, wall_outputs = [0], []
    for law in wall_distances:
        output, contribution = _wall_output(law, axes[law.group_id], budgets["wall", law.wall.fact.wall_id], work,
                                           scale, scale_available, scale_reasons, geometry_reasons)
        wall_outputs.append(output)
        wall_sources[law.group_id].append(contribution)
    nodes, intervals = [], {}
    for identity in by_group:
        node, bounds = _node(identity, tuple(group_sources[identity]), tuple(wall_sources[identity]), scope_reasons,
                             (*scope_reasons, *scale_reasons, *geometry_reasons))
        nodes.append(node)
        intervals[identity] = bounds
    scope_receipt = {"content_fingerprint": scope.content_fingerprint, "domain_id": scope.analysis_domain.id,
                     "complete": scope.complete, "status": scope.status, "admitted_group_ids": tuple(by_group),
                     "group_admissions": tuple({"group_id": key, "status": item.status, "member_ids": tuple(sorted(item.member_ids)),
                                               "reason": item.reason} for key, item in admissions.items()),
                     "group_facts": tuple({"group_id": key, "member_ids": item.member_ids,
                                           "source_ids": item.source_ids, "status": item.status,
                                           "geometry_complete": item.coverage.get("geometry_complete"),
                                           "mean_height_complete": item.coverage.get("mean_is_complete"),
                                           "usable_member_heights": item.coverage.get("usable_member_heights"),
                                           "direction_available": axes[key][0] is not None, "failures": item.failures}
                                          for key, item in by_group.items()),
                     "walls": tuple({"wall_id": key, "scope_status": item.coverage["scope_status"],
                                     "support_status": item.coverage.get("support_status"), "source_refs": item.source_refs,
                                     "failures": item.failures}
                                    for key, item in by_wall.items())}
    policy = {**local_trend_adaptation_recipe()["numerical_policy"], "panels_used_total": work[0],
              "calculation_graph": {"scale": ("group_pair_distance", "group_wall_distance_measure"),
                 "weighted_node": ("pair_and_wall_contributions", "scene_distance_scale", "scene_height_scale", "scene_length_scale"),
                 "core_node": ("pair_and_wall_geometric_alignment",), "scene": ("equal_original_group_nodes",)}}
    return LocalTrendAdaptationResult(scope_receipt, policy, scale_reading, height, length, pair_outputs, tuple(wall_outputs),
                                      tuple(nodes), _scene(nodes, intervals, scope_reasons))


__all__ = ["LocalTrendAdaptationResult", "calculate_local_trend_adaptation", "local_trend_adaptation_recipe"]

