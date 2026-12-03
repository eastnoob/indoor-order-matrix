"""Bounded analytic wall distance laws, core integrals and weighted quadrature."""

from dataclasses import dataclass
from decimal import Decimal
import heapq
from itertools import count

from .group_local_trend_numerics import (
    ABS_TARGET, DOWN, MAX_DEPTH, MAX_PANELS, NEAR, ONE, PI, TURN, UP, ZERO, Interval, NumericalLimit,
    alignment_from_dot, first_quadrant_atan2, iv, maximum, minimum, polar_angle, reduce_turn, sincos, weight,
)
from .group_local_trend_wall_geometry import AnalyticCircleCarrier, AnalyticLineCarrier


@dataclass(frozen=True)
class StationRun:
    """A canonical support interval in metric units with proved endpoint semantics."""

    carrier: AnalyticLineCarrier | AnalyticCircleCarrier
    start: Interval
    end: Interval
    full_circle: bool
    source_refs: tuple[str, ...]
    ring_refs: tuple[str, ...]

    @property
    def length(self):
        """Measure the original unsplit support in arc length."""
        return self.end - self.start


def _xy_delta(point, origin):
    """Subtract in directed arithmetic before taking a geometric norm."""
    return tuple(iv(left) - right for left, right in zip(point, origin))


def norm(x, y):
    """Compute an enclosed length from orthogonal components."""
    return (x.square() + y.square()).sqrt()


def station_run(carrier, support, endpoint_policy):
    """Use analytic terminal endpoints only when the accepted record marks them."""
    start, end = iv(support.start), iv(support.end)
    if isinstance(carrier, AnalyticLineCarrier):
        exact_end = norm(*_xy_delta(carrier.end, carrier.start))
    elif carrier.periodic:
        exact_end = iv(carrier.radius) * TURN
    else:
        span = (iv(carrier.end_angle) - carrier.start_angle if carrier.angular_span is None
                else iv(carrier.angular_span))
        if span.hi > TURN.lo:
            raise NumericalLimit("unproved_finite_arc_span")
        exact_end = iv(carrier.radius) * span
    marked_terminal = endpoint_policy == "finite_analytic_endpoints_v1" and support.end == carrier.length
    end = exact_end if marked_terminal else end
    if start.hi >= end.lo or (not marked_terminal and end.hi > exact_end.lo):
        raise NumericalLimit("unproved_metric_support_station")
    return StationRun(carrier, start, end, isinstance(carrier, AnalyticCircleCarrier)
                      and carrier.periodic and marked_terminal and start == ZERO, support.source_refs, support.ring_refs)


def carrier_occupancy(runs):
    """Return original wall U, envelope length, and length-weighted carrier occupancy."""
    run_groups = {}
    for run in runs:
        run_groups.setdefault(run.carrier.source_ref, []).append(run)
    observed, envelope, occupied_quality = ZERO, ZERO, ZERO
    for group in run_groups.values():
        occupied = sum((run.length for run in group), ZERO)
        carrier = group[0].carrier
        if isinstance(carrier, AnalyticCircleCarrier) and carrier.periodic:
            circumference = iv(carrier.radius) * TURN
            seam_gap = ZERO if group[0].full_circle else circumference - group[-1].end + group[0].start
            gaps = [seam_gap, *(right.start - left.end for left, right in zip(group, group[1:]))]
            span = circumference - maximum(*gaps)
        else:
            span = group[-1].end - group[0].start
        observed += occupied
        envelope += span
        occupied_quality += occupied * (occupied / span).clamp(ZERO.lo, ONE.hi)
    return observed, envelope, (occupied_quality / observed).clamp(ZERO.lo, ONE.hi)


@dataclass(frozen=True)
class TargetRun:
    """One distance and tangent law evaluated relative to a specified target."""

    run: StationRun
    lower: Interval
    upper: Interval
    radius: Interval | None
    offset: Interval
    projection: Interval | None
    phase: Interval | None
    tangent: tuple[Interval, Interval] | None
    minimum_distance: Interval
    maximum_distance: Interval
    reason: str | None = None

    @property
    def length(self):
        """Retain the support measure from the original metric carrier."""
        return self.run.length

    @property
    def curvature(self):
        """Use unit-speed straight or circular curvature in derivative bounds."""
        return ZERO if self.radius is None else ONE / self.radius

    @property
    def atom(self):
        """A target at a circle center yields a constant positive distance."""
        return self.radius if self.radius is not None and self.offset == ZERO else None

    def distance_at(self, parameter):
        """Evaluate the centered line or circular chord law on an interval."""
        if self.radius is None:
            return norm(self.offset, parameter - self.projection)
        if self.atom is not None:
            return self.atom
        if self.phase is None:
            raise NumericalLimit(self.reason or "unproved_circle_phase")
        sine, _ = sincos((parameter - self.phase) / 2)
        return ((self.offset - self.radius).square() + 4 * self.offset * self.radius * sine.square()).sqrt()

    def alignment_at(self, parameter, direction):
        """Use the local analytic tangent, with no inferred aggregate wall direction."""
        if self.tangent is not None:
            return _alignment_product(self.tangent, direction)
        if self.reason is not None:
            raise NumericalLimit(self.reason)
        sine, cosine = sincos(parameter)
        return _alignment_product((-sine, cosine), direction)

    def mass_below(self, threshold):
        """Enclose the original occupied length whose distance is at most the threshold."""
        r = iv(threshold)
        if r.hi < self.minimum_distance.lo or (self.atom is None and r.hi == 0):
            return ZERO, False
        if r.lo >= self.maximum_distance.hi:
            return self.length, True
        if self.atom is not None:
            return Interval(ZERO.lo, self.length.hi), False
        if self.radius is None:
            # Factor the radicand so near-tangent thresholds remain stable.
            delta = maximum(ZERO, r - self.offset)
            half_width = (delta * (r + self.offset)).sqrt()
            return _overlap(self.lower, self.upper, self.projection - half_width, self.projection + half_width), False
        n = maximum(ZERO, (r - abs(self.offset - self.radius)) * (r + abs(self.offset - self.radius)))
        entire = 4 * self.offset * self.radius
        remainder = maximum(ZERO, entire - n)
        alpha = 2 * first_quadrant_atan2(n.sqrt(), remainder.sqrt())
        if self.run.full_circle:
            return (2 * self.radius * alpha).clamp(ZERO.lo, self.length.hi), False
        if self.phase is None or self.reason is not None:
            raise NumericalLimit(self.reason or "unproved_circle_phase")
        # Both normalized phases lie in [-4, 4]. Five bounded turns cover all
        # possible intersections along this single-turn interval.
        total = sum((_overlap(self.lower, self.upper, self.phase + k * TURN - alpha,
                              self.phase + k * TURN + alpha) for k in range(-2, 3)), ZERO)
        return (self.radius * total).clamp(ZERO.lo, self.length.hi), False


def _alignment_product(tangent, direction):
    """Apply axial alignment to a common tangent and direction certificate."""
    return alignment_from_dot(tangent[0] * direction[0] + tangent[1] * direction[1])


def _overlap(left, right, window_a, window_b):
    """Measure an intersection without fabricating mass at a point of contact."""
    return maximum(ZERO, minimum(right, window_b) - maximum(left, window_a))


def _extreme_membership(left, right, candidate):
    """Distinguish certainly included, possibly included and certainly excluded extrema."""
    if left.hi <= candidate.lo and candidate.hi <= right.lo:
        return "certain"
    if left.lo <= candidate.hi and candidate.lo <= right.hi:
        return "possible"
    return "outside"


def _circle_angles(run, radius):
    """Map metric stations to an increasing bounded angular interval."""
    if run.full_circle:
        # A mathematically full turn may be integrated on any seam or sense.
        return ZERO, TURN
    carrier = run.carrier
    phase = reduce_turn(iv(carrier.start_angle))
    if carrier.sense == 1:
        lower = reduce_turn(phase + run.start / radius)
    else:
        lower = reduce_turn(phase - run.end / radius)
    return lower, lower + run.length / radius


def target_run(run, center):
    """Construct independent distance/tangent facts for one target and support interval."""
    carrier = run.carrier
    if isinstance(carrier, AnalyticLineCarrier):
        dx, dy = _xy_delta(carrier.end, carrier.start)
        length = norm(dx, dy)
        vx, vy = dx / length, dy / length
        x, y = _xy_delta(center, carrier.start)
        projection = (x * dx + y * dy) / length
        offset = abs((x * dy - y * dx) / length)
        nearest = norm(offset, maximum(ZERO, run.start - projection, projection - run.end))
        farthest = maximum(norm(offset, run.start - projection), norm(offset, run.end - projection))
        return TargetRun(run, run.start, run.end, None, offset, projection, None, (vx, vy), nearest, farthest)
    radius = iv(carrier.radius)
    x, y = _xy_delta(center, carrier.center)
    rho = norm(x, y)
    global_nearest, global_farthest = abs(rho - radius), rho + radius
    try:
        lower, upper = _circle_angles(run, radius)
        phase = None if rho == ZERO else polar_angle(y, x)
    except NumericalLimit as error:
        return TargetRun(run, ZERO, ZERO, radius, rho, None, None, None,
                         Interval(global_nearest.lo, global_farthest.hi),
                         Interval(global_nearest.lo, global_farthest.hi), str(error))
    temporary = TargetRun(run, lower, upper, radius, rho, None, phase, None, global_nearest, global_farthest)
    if temporary.atom is not None or run.full_circle:
        return temporary
    ends = [temporary.distance_at(lower), temporary.distance_at(upper)]
    nearest, farthest = minimum(*ends), maximum(*ends)
    for candidate, extreme, find_minimum in ((phase, global_nearest, True), (phase + PI, global_farthest, False)):
        positions = {_extreme_membership(lower, upper, candidate + k * TURN) for k in range(-2, 3)}
        if find_minimum:
            nearest = extreme if "certain" in positions else Interval(extreme.lo, nearest.hi) if "possible" in positions else nearest
        else:
            farthest = extreme if "certain" in positions else Interval(farthest.lo, extreme.hi) if "possible" in positions else farthest
    return TargetRun(run, lower, upper, radius, rho, None, phase, None, nearest, farthest)


def core_integrals(target, axis, direction):
    """Integrate unweighted A/B exactly in measure, with bounded analytic trigonometry."""
    length = target.length
    if target.reason is not None:
        raise NumericalLimit(target.reason)
    if target.radius is None:
        return tuple(length * item for item in target.alignment_at(target.lower, direction))
    if target.run.full_circle:
        return length / 2, length / 2
    half = length / 2
    # Tangent is angle + π/2: the second harmonic changes sign and the
    # fourth is unchanged. The antiderivatives use the same metric measure.
    terms = tuple(sincos(order * (target.upper - axis))[0] - sincos(order * (target.lower - axis))[0]
                  for order in (2, 4))
    return ((half - target.radius * terms[0] / 4).clamp(ZERO.lo, length.hi),
            (half + target.radius * terms[1] / 8).clamp(ZERO.lo, length.hi))


def _ray_integral(target, scale):
    """Integrate the straight collinear distance piecewise at the target projection."""
    left, right = target.lower - target.projection, target.upper - target.projection
    magnitude_a, magnitude_b = abs(left), abs(right)
    if right.hi <= 0:
        low, high = magnitude_b, magnitude_a
    elif left.lo >= 0:
        low, high = magnitude_a, magnitude_b
    elif left.hi <= 0 <= right.lo:
        low, high = ZERO, None
    else:
        return None
    # Antiderivative is monotone in s for a fixed interval, but its terms
    # cancel. Use directed intervals and let the adaptive method handle any
    # station where a tight analytic difference cannot be shown.
    def integrate_at(s, a, b):
        """Evaluate the closed form at a fixed positive scale."""
        a, b = s + a, s + b
        return 4 * s.fourth_root() * (b.sqrt() * b.fourth_root() - a.sqrt() * a.fourth_root()) / 3

    def evaluate(s):
        """Split an axis through the center into its two nonnegative rays."""
        if high is not None:
            return integrate_at(s, low, high)
        return integrate_at(s, ZERO, magnitude_a) + integrate_at(s, ZERO, magnitude_b)

    lower, upper = evaluate(iv(scale.lo)), evaluate(iv(scale.hi))
    return Interval(lower.lo, upper.hi).clamp(ZERO.lo, target.length.hi)


def _integrand(target, t, scale, direction):
    """Evaluate one shared distance weight and optional A/B integrands."""
    parameter = target.lower + (target.upper - target.lower) * t
    distance = target.distance_at(parameter)
    value = weight(scale, distance)
    if direction is None:
        return distance, (value,)
    return distance, (value, *(value * item for item in target.alignment_at(parameter, direction)))


def _derivative_bounds(target, least_distance, scale):
    """Bound Lipschitz and four derivatives of the distance weight on a panel."""
    if scale is None:
        return (ZERO,) * 5
    floor = iv(least_distance)
    g = iv(scale.lo) + floor
    w1 = ONE / (4 * g)
    if floor == ZERO:
        return w1, None, None, None, None
    w2 = 5 * w1 / (4 * g)
    w3 = 9 * w2 / (4 * g)
    w4 = 13 * w3 / (4 * g)
    k = target.curvature
    # From d² = x·x at unit speed, v·a=0 and curvature is constant.
    # Taking absolute values isolates the potentially singular terms at d=0.
    d2 = ONE / floor + k
    d3 = k.square() + 3 * d2 / floor
    d4 = k.square() * k + (7 * k.square() + 4 * d3 + 3 * d2.square()) / floor
    return (w1, w1, w2 + w1 * d2, w3 + 3 * w2 * d2 + w1 * d3,
            w4 + 6 * w3 * d2 + w2 * (3 * d2.square() + 4 * d3) + w1 * d4)


def _alignment_bound(harmonic, derivative):
    """Bound a cosine harmonic derivative for the wall tangent readout."""
    value = ONE
    for _ in range(derivative):
        value *= harmonic
    return value / 2 if derivative else ONE


def _panel(target, scale, direction, a, b, left, right):
    """Return a rigorous Simpson panel or a Lipschitz midpoint panel at singularities."""
    midpoint = NEAR.divide(NEAR.add(a, b), Decimal(2))
    distance, values = _integrand(target, midpoint, scale, direction)
    h = target.length * (iv(b) - a)
    least_distance = max(ZERO.lo, (distance - h / 2).lo)
    gradient, *w_derivatives = _derivative_bounds(target, least_distance, scale)
    curvature = target.curvature
    harmonics = (ZERO,) if direction is None else (ZERO, 2 * curvature, 4 * curvature)
    outputs = []
    for index, (mid, harmonic) in enumerate(zip(values, harmonics)):
        lipschitz = gradient + _alignment_bound(harmonic, 1)
        error = (lipschitz * h.square() / 4).hi
        approx = h * mid
        if w_derivatives[-1] is not None:
            # Product derivative, with binomial coefficients for order four.
            terms = (ONE, *w_derivatives)
            fourth = sum((coeff * terms[order] * _alignment_bound(harmonic, 4 - order)
                          for order, coeff in enumerate((1, 4, 6, 4, 1))), ZERO)
            simpson_error = (fourth * h.square().square() * h / 2880).hi
            if simpson_error < error:
                approx = h * (left[index] + 4 * mid + right[index]) / 6
                error = simpson_error
        outputs.append((approx + Interval(error.copy_negate(), error)).clamp(ZERO.lo, h.hi))
    return midpoint, values, tuple(outputs)


def _adaptive(target, scale, direction, width_target, available_panels):
    """Refine the largest bounded panel until all integrands meet one length tolerance."""
    if available_panels < 1:
        raise NumericalLimit("quadrature_panel_limit")
    first, last = Decimal(0), Decimal(1)
    left = _integrand(target, first, scale, direction)[1]
    right = _integrand(target, last, scale, direction)[1]
    middle, mid, total = _panel(target, scale, direction, first, last, left, right)
    serial = count()
    queue = []

    def add(depth, a, b, center, left_values, mid_values, right_values, bounds):
        """Queue a splittable panel deterministically by its largest error."""
        if depth < MAX_DEPTH:
            heapq.heappush(queue, (max(value.width for value in bounds).copy_negate(), next(serial),
                                   depth, a, b, center, left_values, mid_values, right_values, bounds))

    add(0, first, last, middle, left, mid, right, total)
    panels = 1
    while max(value.width for value in total) > width_target and panels < available_panels and queue:
        _, _, depth, a, b, center, left, mid, right, old = heapq.heappop(queue)
        left_t, left_mid, left_bounds = _panel(target, scale, direction, a, center, left, mid)
        right_t, right_mid, right_bounds = _panel(target, scale, direction, center, b, mid, right)
        # Replace the lower and upper sums independently so old panel width
        # does not leak back into the refined enclosure.
        total = tuple(Interval(DOWN.add(DOWN.subtract(current.lo, former.lo), DOWN.add(low.lo, high.lo)),
                               UP.add(UP.subtract(current.hi, former.hi), UP.add(low.hi, high.hi)))
                      for current, former, low, high in zip(total, old, left_bounds, right_bounds))
        add(depth + 1, a, center, left_t, left, left_mid, mid, left_bounds)
        add(depth + 1, center, b, right_t, mid, right_mid, right, right_bounds)
        panels += 1
    return total, panels, "bounded_adaptive_simpson_lipschitz"


def integrate(target, scale, direction, axis, available_panels):
    """Return distance and optional weighted A/B integrals with one observed length."""
    tolerance = DOWN.multiply(ABS_TARGET / 16, target.length.lo)
    available_panels = min(available_panels, MAX_PANELS)
    if scale is None or target.atom is not None:
        w = ONE if scale is None else weight(scale, target.atom)
        distance = w * target.length
        aligned = () if direction is None else tuple(w * value for value in core_integrals(target, axis, direction))
        return (distance, *aligned), 0, "constant_distance_or_decay"
    if target.radius is None:
        projection_ray = _ray_integral(target, scale) if target.offset == ZERO else None
        integral, panels, method = ((projection_ray,), 0, "collinear_line_antiderivative") if (
            projection_ray is not None and projection_ray.width <= tolerance) else _adaptive(target, scale, None, tolerance, available_panels)
        aligned = () if direction is None else tuple(integral[0] * value for value in target.alignment_at(target.lower, direction))
        return (*integral, *aligned), panels, method
    return _adaptive(target, scale, direction, tolerance, available_panels)

