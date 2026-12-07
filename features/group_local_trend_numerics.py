"""Directed interval arithmetic for R55, conditional on the accepted input facts."""

from dataclasses import dataclass
from decimal import Context, Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN
from math import inf, isfinite, nextafter


DOWN = Context(prec=60, rounding=ROUND_FLOOR)
UP = Context(prec=60, rounding=ROUND_CEILING)
NEAR = Context(prec=60, rounding=ROUND_HALF_EVEN)
# The first 80 fractional digits of pi, bracketed by the next decimal grid
# point. This bound follows, for example, from the alternating Machin identity
# pi = 16 atan(1/5) - 4 atan(1/239) with 64 and 20 retained terms respectively.
_PI_LO = Decimal("3.14159265358979323846264338327950288419716939937510582097494459230781640628620899")
_PI_HI = Decimal("3.14159265358979323846264338327950288419716939937510582097494459230781640628620900")


class NumericalLimit(ValueError):
    """The deterministic recipe cannot prove the requested arithmetic result."""


@dataclass(frozen=True)
class Interval:
    """Closed interval whose arithmetic uses explicit directed Decimal contexts."""

    lo: Decimal
    hi: Decimal

    def __add__(self, other):
        """Enclose a sum, preserving exact integer and terminating-decimal branches."""
        other = iv(other)
        return Interval(DOWN.add(self.lo, other.lo), UP.add(self.hi, other.hi))

    __radd__ = __add__

    def __neg__(self):
        """Reverse interval order without applying the ambient Decimal context."""
        return Interval(self.hi.copy_negate(), self.lo.copy_negate())

    def __sub__(self, other):
        """Enclose all differences."""
        other = iv(other)
        return Interval(DOWN.subtract(self.lo, other.hi), UP.subtract(self.hi, other.lo))

    def __rsub__(self, other):
        """Enclose a reflected difference."""
        return iv(other) - self

    def __mul__(self, other):
        """Enclose a product over all allowed endpoint signs."""
        other = iv(other)
        if self.lo >= 0 and other.lo >= 0:
            return Interval(DOWN.multiply(self.lo, other.lo), UP.multiply(self.hi, other.hi))
        endpoints = ((self.lo, other.lo), (self.lo, other.hi), (self.hi, other.lo), (self.hi, other.hi))
        return Interval(min(DOWN.multiply(x, y) for x, y in endpoints),
                        max(UP.multiply(x, y) for x, y in endpoints))

    __rmul__ = __mul__

    def __truediv__(self, other):
        """Enclose division only when the divisor has a proved nonzero sign."""
        other = iv(other)
        if other.lo <= 0 <= other.hi:
            raise NumericalLimit("unproved_nonzero_divisor")
        if self.lo >= 0 and other.lo > 0:
            return Interval(DOWN.divide(self.lo, other.hi), UP.divide(self.hi, other.lo))
        return self * Interval(DOWN.divide(ONE.lo, other.hi), UP.divide(ONE.hi, other.lo))

    def __abs__(self):
        """Enclose absolute magnitude without discarding a possible zero."""
        if self.lo >= 0:
            return self
        if self.hi <= 0:
            return -self
        return Interval(ZERO.lo, max(self.lo.copy_abs(), self.hi))

    def square(self):
        """Enclose the square without interval dependency across a sign change."""
        magnitude = abs(self)
        return magnitude * magnitude

    def sqrt(self):
        """Widen correctly rounded Decimal square roots, preserving exact roots."""
        if self.lo < 0:
            raise NumericalLimit("negative_square_root_bound")
        low, high = NEAR.sqrt(self.lo), NEAR.sqrt(self.hi)
        if UP.multiply(low, low) > self.lo:
            low = DOWN.next_minus(low)
        if DOWN.multiply(high, high) < self.hi:
            high = UP.next_plus(high)
        return Interval(low, high)

    def fourth_root(self):
        """Apply the fixed two square roots in the R55 influence recipe."""
        return self.sqrt().sqrt()

    def clamp(self, low, high):
        """Intersect with an independently proved physical range."""
        lower, upper = max(self.lo, low), min(self.hi, high)
        if lower > upper:
            raise NumericalLimit("inconsistent_physical_enclosure")
        return Interval(lower, upper)

    @property
    def midpoint(self):
        """Return a working scalar inside the enclosure."""
        return NEAR.divide(NEAR.add(self.lo, self.hi), TWO.lo)

    @property
    def width(self):
        """Return an upward bound on the full enclosure width."""
        return UP.subtract(self.hi, self.lo)


def iv(value):
    """Lift an exact decimal, binary float, or integer to a point interval."""
    if isinstance(value, Interval):
        return value
    decimal = Decimal.from_float(value) if isinstance(value, float) else Decimal(value)
    return Interval(decimal, decimal)


ZERO, ONE, TWO = iv(0), iv(1), iv(2)
NEG_ONE = -ONE
PI = Interval(_PI_LO, _PI_HI)
TURN = 2 * PI
HALF_PI = PI / 2
ABS_TARGET = Decimal("0.000001")
QUANTILE_TARGET = Decimal("0.000000000001")
QUANTILE_PROBES = 192
ANGLE_REDUCTION_WIDTH = Decimal("1e-15")
SERIES_TAIL_TARGET = Decimal("1e-55")
SINCOS_STEPS = 24
ATAN_STEPS = 99
MAX_PANELS = 8192
MAX_DEPTH = 42
MAX_TOTAL_PANELS = 262144


def precision_policy():
    """Describe the fixed numerical resources and their conditional arithmetic basis."""
    return {"algorithm": "r55-decimal-interval-simpson/1", "decimal_precision": DOWN.prec,
            "scale_relative_width": str(QUANTILE_TARGET), "scale_max_probes": QUANTILE_PROBES,
            "integral_and_scalar_absolute_width": str(ABS_TARGET), "max_panels_per_row": MAX_PANELS,
            "max_depth": MAX_DEPTH, "max_panels_total": MAX_TOTAL_PANELS,
            "angle_reduction_max_width_rad": str(ANGLE_REDUCTION_WIDTH),
            "sine_cosine_max_updates": SINCOS_STEPS, "arctangent_max_updates": ATAN_STEPS,
            "transcendental_tail_target": str(SERIES_TAIL_TARGET),
            "enclosure_basis": "accepted binary source facts and declared mathematical carrier endpoints",
            "upstream_geometry_precision_included": False}


def float_bounds(value):
    """Serialize a finite interval without losing its enclosure on binary64 conversion."""
    endpoints = [float(value.lo), float(value.hi)]
    if not all(map(isfinite, endpoints)):
        return None
    if Decimal.from_float(endpoints[0]) > value.lo:
        endpoints[0] = nextafter(endpoints[0], -inf)
    if Decimal.from_float(endpoints[1]) < value.hi:
        endpoints[1] = nextafter(endpoints[1], inf)
    return tuple(endpoints) if all(map(isfinite, endpoints)) else None


def maximum(*values):
    """Enclose the maximum of independent or related interval values."""
    return Interval(max(value.lo for value in values), max(value.hi for value in values))


def minimum(*values):
    """Enclose the minimum of independent or related interval values."""
    return Interval(min(value.lo for value in values), min(value.hi for value in values))


def reduce_turn(angle):
    """Subtract an integer number of mathematical turns and bound the remainder."""
    turns = int(NEAR.divide(angle.midpoint, TURN.midpoint).to_integral_value(rounding=ROUND_HALF_EVEN))
    reduced = angle - turns * TURN
    if reduced.lo < -4 or reduced.hi > 4 or reduced.width > ANGLE_REDUCTION_WIDTH:
        raise NumericalLimit("angle_reduction_precision_limit")
    return reduced


def sincos(angle):
    """Enclose sine and cosine using quadrant reduction and a Taylor remainder."""
    reduced = reduce_turn(angle)
    quadrant = int(NEAR.divide(reduced.midpoint, HALF_PI.midpoint).to_integral_value(rounding=ROUND_HALF_EVEN))
    remainder = reduced - quadrant * HALF_PI
    square = remainder.square()
    term_sin, term_cos = remainder, ONE
    sum_sin, sum_cos = term_sin, term_cos
    for index in range(1, SINCOS_STEPS + 1):
        term_sin = -term_sin * square / ((2 * index) * (2 * index + 1))
        term_cos = -term_cos * square / ((2 * index - 1) * (2 * index))
        sum_sin += term_sin
        sum_cos += term_cos
        if max(abs(term_sin).hi, abs(term_cos).hi) < SERIES_TAIL_TARGET:
            break
    # For |remainder| < 1 the first omitted Taylor terms are bounded by
    # these retained terms times |remainder|² and the next factorial ratio.
    error_sin = (abs(term_sin) * square / ((2 * index + 2) * (2 * index + 3))).hi
    error_cos = (abs(term_cos) * square / ((2 * index + 1) * (2 * index + 2))).hi
    sine = (sum_sin + Interval(error_sin.copy_negate(), error_sin)).clamp(NEG_ONE.lo, ONE.hi)
    cosine = (sum_cos + Interval(error_cos.copy_negate(), error_cos)).clamp(NEG_ONE.lo, ONE.hi)
    return ((sine, cosine), (cosine, -sine), (-sine, -cosine), (-cosine, sine))[quadrant % 4]


def _atan_small(x):
    """Enclose arctangent on a reduced interval using its alternating series."""
    square = x.square()
    term, total = x, x
    remainder = (abs(term) * square / 3).hi
    for index in range(1, ATAN_STEPS + 1):
        if remainder < SERIES_TAIL_TARGET:
            break
        term = -term * square
        total += term / (2 * index + 1)
        remainder = (abs(term) * square / (2 * index + 3)).hi
    return total + Interval(remainder.copy_negate(), remainder)


def _atan_unit(x):
    """Evaluate a nonnegative arctangent with an argument of at most one."""
    if x.hi <= Decimal("0.5"):
        return _atan_small(x)
    return PI / 4 + _atan_small((x - 1) / (x + 1))


def _atan_point(y, x):
    """Enclose the first-quadrant polar angle for two exact nonnegative values."""
    if y == 0:
        return ZERO
    if x == 0:
        return HALF_PI
    if y <= x:
        return _atan_unit(iv(y) / x)
    return HALF_PI - _atan_unit(iv(x) / y)


def first_quadrant_atan2(y, x):
    """Bound a first-quadrant atan2 by monotonicity in each coordinate."""
    return Interval(_atan_point(y.lo, x.hi).lo, _atan_point(y.hi, x.lo).hi)


def polar_angle(y, x):
    """Find a certified phase when the signs of the supplied offsets are known."""
    if x.lo < 0 < x.hi or y.lo < 0 < y.hi:
        raise NumericalLimit("unproved_polar_quadrant")
    angle = first_quadrant_atan2(abs(y), abs(x))
    if x.hi < 0 or (x.lo < 0 and x.hi == 0):
        angle = PI - angle
    if y.lo < 0:
        angle = -angle
    return angle


def angle_degrees(value):
    """Reduce an exact binary degree reading before converting to radians."""
    numerator, denominator = value.as_integer_ratio()
    return iv(numerator % (180 * denominator)) / denominator


def alignment_from_dot(dot):
    """Evaluate both R55 alignments from one proved unit-vector dot interval."""
    square = dot.clamp(NEG_ONE.lo, ONE.hi).square()
    return square, (2 * square - 1).square().clamp(ZERO.lo, ONE.hi)


def degree_alignment(left, right):
    """Evaluate A/B with exact treatment of the three analytic endpoints."""
    diff = abs(left - right)
    if diff == ZERO:
        return ONE, ONE
    if diff == iv(90):
        return ZERO, ONE
    if diff in (iv(45), iv(135)):
        return iv(Decimal("0.5")), ZERO
    return alignment_from_dot(sincos(diff * PI / 180)[1])


def weight(scale, distance):
    """Use the full scale interval with monotonic bounds for P to the fourth root."""
    if scale is None or distance.hi == 0:
        return ONE
    low = iv(scale.lo) / (iv(scale.lo) + distance.hi)
    high = iv(scale.hi) / (iv(scale.hi) + distance.lo)
    return Interval(low.lo, high.hi).clamp(ZERO.lo, ONE.hi).fourth_root()
