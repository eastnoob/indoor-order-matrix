"""Neutral world-metre parts and group membership for isovist calculations."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Literal

import numpy as np


@dataclass(frozen=True)
class SceneCoverageDeclaration:
    """Declare an exhaustively inventoried world-space region for visibility queries.

    Every potential occluding source intersecting ``bounds`` must be represented
    by a part or retained in the scene's missing-source ledger. The declaration
    applies only inside the bounds; a clear ray outside them cannot prove visibility.
    """

    bounds: tuple[tuple[float, float, float], tuple[float, float, float]]
    completeness_basis: str
    evidence_refs: tuple[str, ...]

    def __post_init__(self):
        """Validate the declared query domain and retain its completeness evidence."""
        bounds = np.asarray(self.bounds, dtype=np.float64)
        if (bounds.shape != (2, 3) or not np.isfinite(bounds).all()
                or np.any(bounds[0] > bounds[1])):
            raise ValueError("scene coverage bounds must be finite ordered world coordinates")
        if not isinstance(self.completeness_basis, str) or not self.completeness_basis.strip():
            raise ValueError("scene coverage requires a nonempty completeness basis")
        if not isinstance(self.evidence_refs, (tuple, list)):
            raise ValueError("scene coverage requires a sequence of evidence references")
        evidence_refs = tuple(self.evidence_refs)
        if (not evidence_refs or any(not isinstance(item, str) or not item.strip() for item in evidence_refs)
                or len(evidence_refs) != len(set(evidence_refs))):
            raise ValueError("scene coverage requires unique nonempty evidence references")
        object.__setattr__(self, "bounds", (tuple(map(float, bounds[0])), tuple(map(float, bounds[1]))))
        object.__setattr__(self, "completeness_basis", self.completeness_basis.strip())
        object.__setattr__(self, "evidence_refs", evidence_refs)


@dataclass(frozen=True, eq=False)
class Part:
    """One source part with a shared optical decision and reversible face identity."""

    source_id: str
    part_id: str
    triangles: np.ndarray
    optics: Literal['opaque', 'glass', 'unknown']
    material_ids: tuple[str, ...] = ()
    type_id: str | None = None
    representation: str | None = None
    reason: str = ''
    provenance: Mapping = field(default_factory=dict)

    def __post_init__(self):
        """Detach the triangle buffer from source memory before native geometry expires."""
        xyz = np.asarray(self.triangles, dtype=np.float64)
        if xyz.ndim != 3 or xyz.shape[1:] != (3, 3) or not len(xyz) or not np.isfinite(xyz).all():
            raise ValueError('expected nonempty finite world triangles (F,3,3)')
        # Preserve individual face addresses but never admit a wholly empty
        # physical part. Adapters can then quarantine the entire failed source.
        with np.errstate(over="ignore", invalid="ignore"):
            areas = np.linalg.norm(np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0]), axis=1)
        if not np.isfinite(areas).all() or not np.any(areas > 0):
            raise ValueError('degenerate or non-finite part geometry')
        for name in ('source_id', 'part_id'):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f'{name} must be a nonempty stable string identity')
        for name in ('type_id', 'representation'):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f'{name} must be a nonempty string or None')
        if self.optics not in ('opaque', 'glass', 'unknown'):
            raise ValueError('invalid part identity or optics')
        if not isinstance(self.reason, str):
            raise TypeError('part reason must be a string')
        if not isinstance(self.provenance, Mapping):
            raise TypeError('part provenance must be a mapping')
        if not isinstance(self.material_ids, (tuple, list)):
            raise TypeError('material identities must be a sequence')
        material_ids = tuple(self.material_ids)
        if any(not isinstance(value, str) or not value.strip() for value in material_ids):
            raise ValueError('material identities must be nonempty strings')
        object.__setattr__(self, 'triangles', np.frombuffer(xyz.tobytes(), dtype=np.float64).reshape(xyz.shape))
        object.__setattr__(self, 'material_ids', material_ids)
        object.__setattr__(self, 'provenance', MappingProxyType(dict(self.provenance)))


@dataclass(frozen=True)
class IsovistScene:
    """Share one set of surfaces between all admitted targets and all sight lines.

    All unresolved source geometry goes into ``missing``.
    Optional ``missing_bounds`` localizes a failed source to an axis-aligned
    world box; a located uncertain window remains a part, affecting just the
    rays hitting it.
    Opening IDs map to a host and the IDs of fills, kept as separate products.
    """

    parts: tuple[Part, ...]
    groups: Mapping[str, tuple[str, ...]]
    missing: Mapping[str, str] = field(default_factory=dict)
    excluded: Mapping[str, str] = field(default_factory=dict)
    openings: Mapping[str, tuple[str, tuple[str, ...]]] = field(default_factory=dict)
    missing_bounds: Mapping[str, tuple[tuple[float, float, float], tuple[float, float, float]]] = field(
        default_factory=dict
    )
    source_scope_identity: str | None = None
    world_frame_identity: str | None = None
    coverage: SceneCoverageDeclaration | None = None

    def __post_init__(self):
        """Freeze membership and reject ambiguous or invalid source geometry."""
        parts = tuple(self.parts)
        if any(not isinstance(part, Part) for part in parts):
            raise TypeError('scene parts must contain normalized Part values')
        if len({(p.source_id, p.part_id) for p in parts}) != len(parts):
            raise ValueError('duplicate isovist part')
        object.__setattr__(self, 'parts', parts)
        if not isinstance(self.groups, Mapping):
            raise TypeError('scene groups must be a mapping')
        if any(not isinstance(ids, (tuple, list)) for ids in self.groups.values()):
            raise TypeError('scene group members must be sequences of source identities')
        groups = {key: tuple(ids) for key, ids in self.groups.items()}
        for group_id, member_ids in groups.items():
            if not isinstance(group_id, str) or not group_id.strip():
                raise ValueError('scene group identities must be nonempty strings')
            if any(not isinstance(source_id, str) or not source_id.strip() for source_id in member_ids):
                raise ValueError(f'scene group {group_id!r} has an invalid member identity')
            if len(member_ids) != len(set(member_ids)):
                raise ValueError(f'scene group {group_id!r} has duplicate member identities')
        object.__setattr__(self, 'groups', MappingProxyType(groups))
        if not isinstance(self.missing, Mapping):
            raise TypeError('scene missing ledger must be a mapping')
        if not isinstance(self.missing_bounds, Mapping):
            raise TypeError('scene missing bounds must be a mapping')
        missing = dict(self.missing)
        # An omitted member may obstruct other targets even when its own group
        # has no usable surfaces. Do not certify a clear path through that gap.
        represented = {part.source_id for part in parts} | set(self.excluded)
        for members in groups.values():
            for member in members:
                if member not in represented:
                    missing.setdefault(member, "missing_member_geometry")
        if any(not isinstance(source_id, str) or not source_id.strip()
               or not isinstance(reason, str) or not reason.strip()
               for source_id, reason in missing.items()):
            raise ValueError('scene missing entries require source identities and reasons')
        bounds = {}
        for key, value in self.missing_bounds.items():
            if key not in missing:
                raise ValueError('missing bounds must refer to a missing source')
            pair = np.asarray(value, dtype=np.float64)
            if (pair.shape != (2, 3) or not np.isfinite(pair).all()
                    or np.any(pair[0] > pair[1])):
                raise ValueError('missing source bounds must be finite ordered world coordinates')
            bounds[key] = (tuple(map(float, pair[0])), tuple(map(float, pair[1])))
        object.__setattr__(self, 'missing', MappingProxyType(missing))
        object.__setattr__(self, 'missing_bounds', MappingProxyType(bounds))
        if not isinstance(self.excluded, Mapping) or not isinstance(self.openings, Mapping):
            raise TypeError('scene exclusion and opening ledgers must be mappings')
        excluded = dict(self.excluded)
        if any(not isinstance(source_id, str) or not source_id.strip()
               or not isinstance(reason, str) or not reason.strip()
               for source_id, reason in excluded.items()):
            raise ValueError('scene exclusion entries require source identities and reasons')
        openings = dict(self.openings)
        for opening_id, value in openings.items():
            if not isinstance(opening_id, str) or not opening_id.strip():
                raise ValueError('opening identities must be nonempty strings')
            if (not isinstance(value, (tuple, list)) or len(value) != 2
                    or not isinstance(value[0], str) or not value[0].strip()
                    or not isinstance(value[1], (tuple, list))
                    or any(not isinstance(source_id, str) or not source_id.strip() for source_id in value[1])):
                raise ValueError(f'opening {opening_id!r} has invalid source identities')
            openings[opening_id] = (value[0], tuple(value[1]))
        for key in ('excluded', 'openings'):
            ledger = excluded if key == 'excluded' else openings
            object.__setattr__(self, key, MappingProxyType(ledger))
        for name in ("source_scope_identity", "world_frame_identity"):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f"{name} must be a nonempty string or None")
        coverage = self.coverage
        if coverage is not None and not isinstance(coverage, SceneCoverageDeclaration):
            raise TypeError("coverage must be a SceneCoverageDeclaration or None")
        if coverage is not None and (self.source_scope_identity is None or self.world_frame_identity is None):
            raise ValueError("scene coverage requires explicit source-scope and world-frame identities")


