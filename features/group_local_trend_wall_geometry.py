"""Serializable, conservative original-wall geometry facts."""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from math import cos, hypot, isfinite, sin, tau
from types import MappingProxyType
from typing import Any, Mapping

from shapely.geometry import LineString


def _plain(value: Any) -> Any:
    """Convert frozen nested evidence to JSON-compatible containers."""
    if isinstance(value, Mapping):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return tuple(_plain(item) for item in value)
    return value


def _point(value: Any, name: str) -> tuple[float, float]:
    """Validate one finite two-dimensional coordinate."""
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{name} must contain two coordinates")
    result = tuple(float(item) for item in value)
    if not all(isfinite(item) for item in result):
        raise ValueError(f"{name} must be finite")
    return result


def _freeze(value: Any) -> Any:
    """Recursively freeze provenance mappings."""
    if isinstance(value, Mapping):
        return MappingProxyType({str(key): _freeze(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    return value


@dataclass(frozen=True)
class AnalyticLineCarrier:
    """Finite line carrier with serializable endpoints and source lineage."""

    start: tuple[float, float]
    end: tuple[float, float]
    source_ref: str
    parameter_start: float = 0.0
    parameter_end: float | None = None
    kind: str = "line"
    parameter_sense: int = 1

    def __post_init__(self) -> None:
        """Validate endpoint, parameter and source identity."""
        object.__setattr__(self, "start", _point(self.start, "start"))
        object.__setattr__(self, "end", _point(self.end, "end"))
        if not self.source_ref:
            raise ValueError("source_ref must be non-empty")
        length = self.length
        if length <= 0.0:
            raise ValueError("line carrier must have positive length")
        if self.parameter_sense not in (-1, 1) or not isfinite(self.parameter_start):
            raise ValueError("line source parameter must be finite with a valid sense")
        if self.parameter_end is None:
            object.__setattr__(self, "parameter_end", self.parameter_start + length)
        elif not isfinite(float(self.parameter_end)) or self.parameter_end <= self.parameter_start:
            raise ValueError("parameter_end must exceed parameter_start")

    @property
    def length(self) -> float:
        """Return Euclidean carrier length in analysis metres."""
        return hypot(self.end[0] - self.start[0], self.end[1] - self.start[1])

    @property
    def tangent(self) -> tuple[float, float]:
        """Return the deterministic unit tangent in source sense."""
        length = self.length
        return ((self.end[0] - self.start[0]) / length, (self.end[1] - self.start[1]) / length)

    def tangent_at(self, distance: float) -> tuple[float, float]:
        """Evaluate the oriented tangent on the finite line."""
        self.point_at(distance)
        return self.tangent

    def point_at(self, distance: float) -> tuple[float, float]:
        """Evaluate a finite line by metric distance from its source start."""
        if not isfinite(distance) or distance < 0.0 or distance > self.length:
            raise ValueError("distance is outside the finite line")
        ratio = distance / self.length
        return (
            self.start[0] + ratio * (self.end[0] - self.start[0]),
            self.start[1] + ratio * (self.end[1] - self.start[1]),
        )

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable carrier record."""
        return {
            "kind": self.kind,
            "start": self.start,
            "end": self.end,
            "source_ref": self.source_ref,
            "parameter_start": self.parameter_start,
            "parameter_end": self.parameter_end,
            "parameter_sense": self.parameter_sense,
        }


@dataclass(frozen=True)
class AnalyticCircleCarrier:
    """Circular carrier or finite angular arc with serializable parameters."""

    center: tuple[float, float]
    radius: float
    start_angle: float
    end_angle: float
    source_ref: str
    periodic: bool = False
    sense: int = 1
    kind: str = "circle"
    source_parameters: tuple[float, ...] = ()
    angular_span: float | None = None

    def __post_init__(self) -> None:
        """Validate radius, angles and source identity."""
        object.__setattr__(self, "center", _point(self.center, "center"))
        if not isfinite(float(self.radius)) or float(self.radius) <= 0.0:
            raise ValueError("radius must be positive and finite")
        if not all(isfinite(float(value)) for value in (self.start_angle, self.end_angle)):
            raise ValueError("angles must be finite")
        if not self.source_ref:
            raise ValueError("source_ref must be non-empty")
        if self.sense not in (-1, 1):
            raise ValueError("sense must be -1 or 1")
        sweep = self.sweep
        if not self.periodic and not 0 < sweep <= tau:
            raise ValueError("finite arc sweep must be positive and at most one revolution")
        if self.angular_span is not None and self.start_angle + self.angular_span != self.end_angle:
            raise ValueError("explicit angular span disagrees with the nominal endpoint")
        if not isfinite(self.length) or self.length <= 0:
            raise ValueError("arc length must be finite and positive")
        parameters = tuple(float(value) for value in self.source_parameters)
        if not all(isfinite(value) for value in parameters):
            raise ValueError("source curve parameters must be finite")
        object.__setattr__(self, "source_parameters", parameters)

    @property
    def sweep(self) -> float:
        """Return the positive angular span independently of the phase where available."""
        if self.periodic:
            return tau
        return self.end_angle - self.start_angle if self.angular_span is None else self.angular_span

    @property
    def length(self) -> float:
        """Return the finite arc or full-circle metric length."""
        return float(self.radius) * self.sweep

    def point_at(self, distance: float) -> tuple[float, float]:
        """Evaluate a circular carrier by metric distance."""
        if not isfinite(distance) or distance < 0.0 or distance > self.length:
            raise ValueError("distance is outside the circular carrier")
        angle = self.start_angle + self.sense * distance / self.radius
        return (
            self.center[0] + self.radius * cos(angle),
            self.center[1] + self.radius * sin(angle),
        )

    def tangent_at(self, distance: float) -> tuple[float, float]:
        """Evaluate the oriented unit tangent at metric distance."""
        self.point_at(distance)
        angle = self.start_angle + self.sense * distance / self.radius
        return (-self.sense * sin(angle), self.sense * cos(angle))

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable carrier record."""
        return {
            "kind": self.kind,
            "center": self.center,
            "radius": self.radius,
            "start_angle": self.start_angle,
            "end_angle": self.end_angle,
            "source_ref": self.source_ref,
            "periodic": self.periodic,
            "sense": self.sense,
            "source_parameters": self.source_parameters,
            "angular_span": self.angular_span,
        }


@dataclass(frozen=True)
class SupportInterval:
    """Positive-length source support interval on a canonical wall carrier."""

    carrier_ref: str
    start: float
    end: float
    source_refs: tuple[str, ...] = ()
    ring_refs: tuple[str, ...] = ()
    contact_kind: str = "positive_length"

    def __post_init__(self) -> None:
        """Validate interval ordering and preserve source identities."""
        start, end = float(self.start), float(self.end)
        if not self.carrier_ref or not all(map(isfinite, (start, end))):
            raise ValueError("support requires a carrier and finite metric bounds")
        if start == end:
            raise ValueError("support interval must have positive length")
        if end < start:
            start, end = end, start
            object.__setattr__(self, "contact_kind", "positive_length_reversed_source")
        object.__setattr__(self, "start", start)
        object.__setattr__(self, "end", end)
        object.__setattr__(self, "source_refs", tuple(sorted({str(item) for item in self.source_refs})))
        object.__setattr__(self, "ring_refs", tuple(sorted({str(item) for item in self.ring_refs})))

    @property
    def length(self) -> float:
        """Return metric support length."""
        return self.end - self.start

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable support interval."""
        return {
            "carrier_ref": self.carrier_ref,
            "start": self.start,
            "end": self.end,
            "source_refs": self.source_refs,
            "ring_refs": self.ring_refs,
            "contact_kind": self.contact_kind,
        }


@dataclass(frozen=True)
class OriginalWallFact:
    """Original wall roster entry with proof, support and failure lineage."""

    wall_id: str
    status: str
    carriers: tuple[AnalyticLineCarrier | AnalyticCircleCarrier, ...] = ()
    support_intervals: tuple[SupportInterval, ...] = ()
    height_m: float | None = None
    proof_identities: tuple[str, ...] = ()
    coverage: Mapping[str, Any] = field(default_factory=dict)
    failures: tuple[Mapping[str, Any], ...] = ()
    source_refs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        """Validate immutable carrier and source evidence."""
        if not self.wall_id:
            raise ValueError("wall_id must be non-empty")
        if not isinstance(self.carriers, (tuple, list)) or not all(
            isinstance(item, (AnalyticLineCarrier, AnalyticCircleCarrier)) for item in self.carriers
        ):
            raise ValueError("carriers must contain analytic carrier records")
        if not isinstance(self.support_intervals, (tuple, list)) or not all(
            isinstance(item, SupportInterval) for item in self.support_intervals
        ):
            raise ValueError("support_intervals must contain SupportInterval records")
        known = {item.source_ref: item for item in self.carriers}
        if len(known) != len(self.carriers):
            raise ValueError("analytic carrier identities must be unique within one original wall")
        if any(item.carrier_ref not in known or item.start < 0 or item.end > known[item.carrier_ref].length
               for item in self.support_intervals):
            raise ValueError("canonical supports must lie inside their declared finite carriers")
        object.__setattr__(self, "carriers", tuple(self.carriers))
        object.__setattr__(self, "support_intervals", tuple(self.support_intervals))
        if self.height_m is not None and (not isfinite(float(self.height_m)) or self.height_m < 0.0):
            raise ValueError("height_m must be finite and nonnegative")
        object.__setattr__(self, "proof_identities", tuple(sorted({str(item) for item in self.proof_identities})))
        object.__setattr__(self, "coverage", _freeze(dict(self.coverage)))
        object.__setattr__(self, "failures", tuple(_freeze(dict(item)) for item in self.failures))
        object.__setattr__(self, "source_refs", tuple(sorted({str(item) for item in self.source_refs})))

    @property
    def supported_length_m(self) -> float:
        """Return the union length of the observed intervals, which may be partial."""
        return sum(item.length for item in canonicalize_support_intervals(self.support_intervals))

    @property
    def envelope_length_m(self) -> float | None:
        """Return the whole-wall envelope only when the supported stations are resolved."""
        if self.coverage.get("support_status") in {"partial", "not_available"}:
            return None
        metrics = self._carrier_metrics()
        return sum(envelope for _, envelope in metrics) if metrics else None

    @property
    def support_coverage(self) -> float | None:
        """Return length-weighted carrier occupancy for complete wall support only."""
        if self.coverage.get("support_status") in {"partial", "not_available"}:
            return None
        metrics = self._carrier_metrics()
        occupied = sum(length for length, _ in metrics)
        return sum((length / occupied) * (length / envelope) for length, envelope in metrics) if occupied else None

    def _carrier_metrics(self) -> tuple[tuple[float, float], ...]:
        """Measure each carrier envelope, ignoring the arbitrary seam of a closed curve."""
        grouped = {}
        for interval in canonicalize_support_intervals(self.support_intervals):
            grouped.setdefault(interval.carrier_ref, []).append(interval)
        metrics = []
        for carrier in self.carriers:
            runs = grouped.get(carrier.source_ref, ())
            if not runs:
                continue
            occupied = sum(item.length for item in runs)
            if isinstance(carrier, AnalyticCircleCarrier) and carrier.periodic:
                circumference = Fraction(carrier.length)
                seam = circumference - Fraction(runs[-1].end) + Fraction(runs[0].start)
                gaps = [Fraction(right.start) - Fraction(left.end) for left, right in zip(runs, runs[1:])]
                envelope = float(circumference - max((seam, *gaps)))
            else:
                envelope = runs[-1].end - runs[0].start
            metrics.append((occupied, max(occupied, envelope)))
        return tuple(metrics)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable original-wall fact."""
        return {
            "wall_id": self.wall_id,
            "status": self.status,
            "carriers": tuple(item.to_dict() for item in self.carriers),
            "support_intervals": tuple(item.to_dict() for item in self.support_intervals),
            "height_m": self.height_m,
            "supported_length_m": self.supported_length_m,
            "envelope_length_m": self.envelope_length_m,
            "support_coverage": self.support_coverage,
            "proof_identities": self.proof_identities,
            "coverage": _plain(self.coverage),
            "failures": _plain(self.failures),
            "source_refs": self.source_refs,
        }


def canonicalize_support_intervals(intervals: tuple[SupportInterval, ...]) -> tuple[SupportInterval, ...]:
    """Merge duplicate, reversed-source and subdivided intervals per carrier."""
    grouped: dict[str, list[SupportInterval]] = {}
    for item in intervals:
        grouped.setdefault(item.carrier_ref, []).append(item)
    result = []
    for carrier_ref in sorted(grouped):
        ordered = sorted(grouped[carrier_ref], key=lambda item: (item.start, item.end))
        for item in ordered:
            if result and result[-1].carrier_ref == carrier_ref and item.start <= result[-1].end:
                previous = result.pop()
                result.append(
                    SupportInterval(
                        carrier_ref,
                        previous.start,
                        max(previous.end, item.end),
                        previous.source_refs + item.source_refs,
                        previous.ring_refs + item.ring_refs,
                        previous.contact_kind if previous.contact_kind == item.contact_kind else "multiple_source_contacts",
                    )
                )
            else:
                result.append(item)
    return tuple(result)


def _line_key(carrier: AnalyticLineCarrier) -> tuple[Fraction, ...]:
    """Compute exact homogeneous coefficients on the binary source coordinate lattice."""
    x, y = map(Fraction, carrier.start)
    xx, yy = map(Fraction, carrier.end)
    a, b = y - yy, xx - x
    scale = a or b
    return a / scale, b / scale, (x * yy - xx * y) / scale


def _circle_runs(start, length, circumference):
    """Split one increasing circle interval at its seam without losing a small span."""
    if length >= circumference:
        return ((Fraction(0), circumference),)
    start %= circumference
    end = start + length
    pieces = ((start, min(end, circumference)), (Fraction(0), end - circumference))
    return tuple((left, right) for left, right in pieces if right > left)


def _same_circle_orientation(left, right):
    """Identify exactly coincident evaluators with the same station origin and sense."""
    return (left.start_angle, left.sweep, left.sense, left.periodic) == (
        right.start_angle, right.sweep, right.sense, right.periodic)


class WallSupportResolutionError(ValueError):
    """A valid source support has no distinct output metric station representation."""


def _canonical_circle(segments, first):
    """Return an analytic carrier and exact angular origin/span for station transfer."""
    circumference = Fraction(tau)
    if all(_same_circle_orientation(first, item) for item in segments):
        return first, Fraction(first.start_angle), Fraction(first.sweep)
    pieces = []
    for item in segments:
        span = Fraction(item.sweep)
        phase = Fraction(item.start_angle) - (span if item.sense == -1 else 0)
        pieces.extend(_circle_runs(phase, span, circumference))
    # Work on the exact values represented by the input floats, with the same
    # binary period as the native evaluator. Subtracting large float gaps can
    # otherwise erase a finite arc near zero or across the seam.
    union = []
    for start, end in sorted(pieces):
        if union and start <= union[-1][1]:
            union[-1] = (union[-1][0], max(end, union[-1][1]))
        else:
            union.append((start, end))
    gaps = [(right[0] - left[1], right[0]) for left, right in zip(union, union[1:])]
    gaps.append((circumference - union[-1][1] + union[0][0], union[0][0]))
    gap, start = max(gaps)
    span = circumference - gap
    phase = float(start if start <= circumference / 2 else start - circumference)
    carrier = AnalyticCircleCarrier(first.center, first.radius, phase, phase + float(span), first.source_ref,
                                    periodic=gap == 0, angular_span=float(span))
    return carrier, start, span


def canonicalize_wall_support(carriers, intervals, *, unresolved_intervals=None):
    """Normalize metric support, optionally collecting source intervals with unresolved runs."""
    grouped = {}
    aliases = {}
    for carrier in carriers:
        key = (("line", *_line_key(carrier)) if isinstance(carrier, AnalyticLineCarrier)
               else ("circle", carrier.center, carrier.radius))
        grouped.setdefault(key, []).append(carrier)
        aliases[carrier.source_ref] = key
    by_carrier = {carrier.source_ref: carrier for carrier in carriers}
    canonical = {}
    canonical_circles = {}
    for key, segments in grouped.items():
        first = min(segments, key=lambda item: item.source_ref)
        if isinstance(first, AnalyticLineCarrier):
            if len(segments) == 1:
                canonical[key] = first
            else:
                endpoints = tuple(point for item in segments for point in (item.start, item.end))
                canonical[key] = AnalyticLineCarrier(min(endpoints), max(endpoints), first.source_ref)
        else:
            canonical[key], phase, span = _canonical_circle(segments, first)
            canonical_circles[key] = (phase, span, canonical[key] is first)
    transferred = []
    for item in intervals:
        original = by_carrier[item.carrier_ref]
        key = aliases[item.carrier_ref]
        carrier = canonical[key]
        if original is carrier or (isinstance(carrier, AnalyticCircleCarrier) and canonical_circles[key][2]
                                   and _same_circle_orientation(original, carrier)):
            runs = (_circle_runs(Fraction(item.start), Fraction(item.end) - Fraction(item.start), Fraction(carrier.length))
                    if isinstance(carrier, AnalyticCircleCarrier) and carrier.periodic else ((item.start, item.end),))
        elif isinstance(carrier, AnalyticLineCarrier):
            endpoints = tuple(metric_line_parameter(carrier, point) for point in (original.start, original.end))
            start, end = endpoints
            runs = (tuple(start + (end - start) * distance / original.length
                          if distance not in (0., original.length) else start if distance == 0. else end
                          for distance in (item.start, item.end)),)
        else:
            # Transfer in exact angular coordinates and use the published metric
            # lengths only to convert at the source and destination boundaries.
            phase, span, _ = canonical_circles[key]
            source_scale = Fraction(original.sweep) / Fraction(original.length)
            destination_scale = Fraction(carrier.length) / span
            left = item.start if original.sense == 1 else item.end
            start = Fraction(original.start_angle) - phase + original.sense * Fraction(left) * source_scale
            angle_length = (Fraction(item.end) - Fraction(item.start)) * source_scale
            runs = tuple((lower * destination_scale, min(upper, span) * destination_scale)
                         for lower, upper in _circle_runs(start, angle_length, Fraction(tau)) if lower < span)
        unresolved = False
        for lower, upper in runs:
            exact_positive = upper > lower
            lower, upper = float(lower), float(upper)
            if exact_positive and upper == lower and isinstance(carrier, AnalyticCircleCarrier):
                if unresolved_intervals is None:
                    raise WallSupportResolutionError("positive circular support cannot be represented in canonical metric stations")
                # One collapsed run has unknown length in this station frame.
                # Its separately representable siblings still contribute known support.
                unresolved = True
                continue
            if lower != upper and (not isinstance(carrier, AnalyticCircleCarrier) or upper > lower):
                transferred.append(SupportInterval(carrier.source_ref, lower, upper, item.source_refs,
                                                   item.ring_refs, item.contact_kind))
        if unresolved:
            unresolved_intervals.append(item)
    return tuple(sorted(canonical.values(), key=lambda item: item.source_ref)), canonicalize_support_intervals(tuple(transferred))


def metric_line_parameter(carrier: AnalyticLineCarrier, point) -> float:
    """Project a physical point to a signed metric station on a line carrier."""
    if point == carrier.start:
        return 0.
    if point == carrier.end:
        return carrier.length
    return sum((coordinate - origin) * unit for coordinate, origin, unit in zip(point, carrier.start, carrier.tangent))


def support_intervals_for_rings(
    carrier: AnalyticLineCarrier,
    rings: tuple[Mapping[str, Any], ...],
    *,
    source_refs: tuple[str, ...] = (),
) -> tuple[SupportInterval, ...]:
    """Derive only positive-length line support from explicit domain rings."""
    axis = LineString((carrier.start, carrier.end))
    intervals = []
    for index, ring in enumerate(rings):
        points = tuple(ring.get("points", ring.get("exterior", ())))
        if len(points) < 2:
            continue
        boundary = LineString(points)
        overlap = axis.intersection(boundary)
        segments = []
        if overlap.geom_type == "LineString":
            segments = [overlap]
        elif overlap.geom_type == "MultiLineString":
            segments = list(overlap.geoms)
        for segment in segments:
            if segment.length <= 0.0:
                continue
            start_point = segment.coords[0]
            end_point = segment.coords[-1]
            start = hypot(start_point[0] - carrier.start[0], start_point[1] - carrier.start[1])
            end = hypot(end_point[0] - carrier.start[0], end_point[1] - carrier.start[1])
            intervals.append(
                SupportInterval(
                    carrier_ref=carrier.source_ref,
                    start=min(start, end),
                    end=max(start, end),
                    source_refs=source_refs,
                    ring_refs=(str(ring.get("ring_ref", f"ring-{index}")),),
                )
            )
    return canonicalize_support_intervals(tuple(intervals))


__all__ = [
    "AnalyticCircleCarrier",
    "AnalyticLineCarrier",
    "OriginalWallFact",
    "SupportInterval",
    "WallSupportResolutionError",
    "canonicalize_support_intervals",
    "canonicalize_wall_support",
    "support_intervals_for_rings",
]
