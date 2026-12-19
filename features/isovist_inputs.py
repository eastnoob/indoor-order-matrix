"""Build area-weighted eye locations from exact, plane-local free-space samples."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from math import fsum, isclose, isfinite

from shapely import point_on_surface
from shapely.errors import GEOSException
from shapely.geometry import Point, Polygon, box
from shapely.geometry.base import BaseGeometry

from .analysis_requests import GridSampling, cell_center
from .field_core import FieldStatus, _freeze
from .scene_contract import AnalysisPlane, _number


@dataclass(frozen=True, slots=True)
class IsovistPiece:
    """Keep an in-domain free fragment even when its world eye point is unavailable."""

    piece_id: str
    target_id: str
    polygon: BaseGeometry
    xy: tuple[float, float] | None
    eye_xyz: tuple[float, float, float] | None
    reason: str | None

    @property
    def area_m2(self) -> float:
        """Use the measured area including the effect of any holes."""
        return self.polygon.area


@dataclass(frozen=True, slots=True)
class IsovistCell:
    """One published cell, carrying its upstream Boolean and exact target identity."""

    target_id: str
    row: int
    column: int
    value: bool | None
    raw_status: str
    area_m2: float
    explanation: str = ""
    source_ids: tuple[str, ...] = ()
    pieces: tuple[IsovistPiece, ...] = ()

    @property
    def weight(self) -> int | None:
        """Keep uncertain eligibility distinct from zero occupied area."""
        return None if self.value is None else int(self.value)


@dataclass(frozen=True, slots=True)
class IsovistInputs:
    """Share a single observation measure between free-cell and original-group targets."""

    cells: tuple[IsovistCell, ...]
    group_ids: tuple[str, ...]
    plane: AnalysisPlane
    sampling: GridSampling
    floor_offset_m: float | None
    eye_height_m: float
    scope_fingerprint: str | None
    result_ref: Mapping | None
    source_scope_identity: str | None = None
    world_frame_identity: str | None = None
    observation_sampling_mode: str = "cell_center"

    @property
    def pieces(self) -> tuple[IsovistPiece, ...]:
        """Return free support in lattice order, including unlocated fragments."""
        return tuple(piece for cell in self.cells for piece in cell.pieces)

    @property
    def known_area_m2(self) -> float:
        """Count the full known free area regardless of eye availability."""
        return fsum(cell.area_m2 for cell in self.cells if cell.value is True)

    @property
    def unknown_area_m2(self) -> float:
        """Report the area that prevents normalization when eligibility is unresolved."""
        return fsum(cell.area_m2 for cell in self.cells
                    if cell.value is None and cell.raw_status != FieldStatus.OUTSIDE.value)

    @property
    def conditions(self) -> tuple[str, ...]:
        """Inherit conditional occupancy as well as conditional freedom."""
        return tuple(dict.fromkeys(cell.explanation for cell in self.cells if cell.raw_status == "conditional"))


def cell_bounds(sampling, row, column):
    """Reconstruct the exact bounds using the producer's indexing convention."""
    x, y = sampling.origin
    s = sampling.spacing
    return x + column * s, y + row * s, x + (column + 1) * s, y + (row + 1) * s


def _polygons(geometry):
    """Discard boundary contacts without dropping narrow positive-area components."""
    if isinstance(geometry, Polygon):
        if geometry.area > 0:
            yield geometry
    else:
        for part in getattr(geometry, "geoms", ()):
            yield from _polygons(part)


def _piece(target_id, index, polygon, center, plane, height, *, strict_center=False):
    """Require a strict interior witness before transforming plane coordinates to world metres."""
    piece_id = f"{target_id}:piece:{index}"
    try:
        if polygon.contains(center):
            point = center
        else:
            point = None if strict_center else point_on_surface(polygon)
        xy = (point.x, point.y) if point is not None and polygon.contains(point) else None
    except GEOSException:
        xy = None
    if xy is None or height is None:
        reason = "interior_point_unavailable" if xy is None else "floor_elevation_unknown"
        return IsovistPiece(piece_id, target_id, polygon, xy, None, reason)
    # The request plane can be translated and rotated independently of world XY.
    u, v, normal = plane.basis
    eye = tuple(plane.origin[i] + xy[0] * u[i] + xy[1] * v[i] + height * normal[i] for i in range(3))
    if not all(map(isfinite, eye)):
        return IsovistPiece(piece_id, target_id, polygon, xy, None, "eye_out_of_range")
    return IsovistPiece(piece_id, target_id, polygon, xy, eye, None)


def build_isovist_inputs(*, cells, sampling, domain, plane, group_ids, floor_offset_m=None,
                         eye_height_m=1.5, scope_fingerprint=None, result_ref=None,
                         source_scope_identity=None, world_frame_identity=None,
                         observation_sampling_mode="cell_center") -> IsovistInputs:
    """Clip a complete lattice to a confirmed polygon in its declared local plane."""
    if not isinstance(plane, AnalysisPlane) or not isinstance(sampling, GridSampling):
        raise TypeError("a typed analysis plane and lattice are required")
    eye_height_m = _number(eye_height_m, "eye height", positive=True)
    if observation_sampling_mode not in {"cell_center", "free_component"}:
        raise ValueError("observation_sampling_mode must be cell_center or free_component")
    for name, value in (("source_scope_identity", source_scope_identity),
                        ("world_frame_identity", world_frame_identity)):
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise ValueError(f"{name} must be a nonempty string or None")
    height = None if floor_offset_m is None else _number(floor_offset_m, "floor offset") + eye_height_m
    cells = sorted(cells, key=lambda cell: (cell.row, cell.column))
    group_ids = tuple(group_ids)
    if len(set(group_ids)) != len(group_ids) or any(not isinstance(g, str) or not g.strip() for g in group_ids):
        raise ValueError("original group identities must be unique and nonempty")
    if (len(cells) != sampling.n_rows * sampling.n_cols
            or len({cell.target_id for cell in cells}) != len(cells)):
        raise ValueError("one distinct target per lattice cell is required")
    if domain.is_empty or not domain.is_valid or domain.area <= 0:
        raise ValueError("a valid positive-area observation domain is required")
    # An area comparison alone can hide a tiny disjoint island outside the lattice.
    extent = cell_bounds(sampling, sampling.n_rows - 1, sampling.n_cols - 1)
    if not box(*sampling.origin, *extent[2:]).covers(domain):
        raise ValueError("lattice does not cover the confirmed domain")
    result = []
    for index, cell in enumerate(cells):
        row, column = divmod(index, sampling.n_cols)
        if ((cell.row, cell.column) != (row, column) or type(cell.row) is not int or type(cell.column) is not int
                or not isinstance(cell.target_id, str) or not cell.target_id.strip()):
            raise ValueError("invalid cell target or grid address")
        status = FieldStatus(cell.raw_status)
        known = status in (FieldStatus.ESTABLISHED, FieldStatus.CONDITIONAL)
        if (known != (cell.value is not None) or known and type(cell.value) is not bool
                or status is FieldStatus.CONDITIONAL and not cell.explanation.strip()):
            raise ValueError("invalid free-space Boolean or condition")
        square = box(*cell_bounds(sampling, row, column))
        clipped = square.intersection(domain)
        area = clipped.area
        # A length tolerance must never erase a small positive-area fragment.
        center = Point(*cell_center(sampling.origin, sampling.spacing, row, column))
        center_inside = domain.contains(center)
        outside_status_invalid = (
            (area == 0) != (status is FieldStatus.OUTSIDE)
            if observation_sampling_mode == "free_component"
            else (status is FieldStatus.OUTSIDE) != (area == 0 or not center_inside)
        )
        if (not isclose(area, _number(cell.area_m2, "domain intersection area"), rel_tol=1e-10)
                or outside_status_invalid):
            raise ValueError("cell area or outside status differs from the confirmed domain")
        if not area:
            continue
        pieces = ()
        if cell.value is True:
            if observation_sampling_mode == "cell_center":
                pieces = (_piece(cell.target_id, 0, clipped, center, plane, height, strict_center=True),)
            else:
                parts = sorted(_polygons(clipped), key=lambda p: p.bounds)
                pieces = tuple(_piece(cell.target_id, i, part, center, plane, height) for i, part in enumerate(parts))
        result.append(replace(cell, area_m2=area, pieces=pieces, source_ids=tuple(cell.source_ids)))
    if not isclose(fsum(cell.area_m2 for cell in result), domain.area, rel_tol=1e-10):
        raise ValueError("lattice does not cover the confirmed domain")
    return IsovistInputs(
        tuple(result), group_ids, plane, sampling, floor_offset_m, eye_height_m,
        scope_fingerprint, _freeze(result_ref), source_scope_identity, world_frame_identity,
        observation_sampling_mode,
    )
