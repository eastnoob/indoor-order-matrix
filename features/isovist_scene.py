"""World-metre isovist scene and the project's default direct-view rules."""

from collections.abc import Mapping
from dataclasses import dataclass, field
import re
from types import MappingProxyType
from typing import Literal

import numpy as np


@dataclass(frozen=True, eq=False)
class Part:
    """One product item with a common optical decision and reversible face identity."""

    source_id: str
    part_id: str
    triangles: np.ndarray
    optics: Literal['opaque', 'glass', 'unknown']
    material_ids: tuple[str, ...] = ()
    type_id: str | None = None
    representation: str = 'Body'
    reason: str = ''
    provenance: Mapping = field(default_factory=dict)

    def __post_init__(self):
        """Detach the triangle buffer from IFC memory before the native shape expires."""
        xyz = np.asarray(self.triangles, dtype=np.float64)
        if xyz.ndim != 3 or xyz.shape[1:] != (3, 3) or not len(xyz) or not np.isfinite(xyz).all():
            raise ValueError('expected nonempty finite world triangles (F,3,3)')
        if not self.source_id or not self.part_id or self.optics not in ('opaque', 'glass', 'unknown'):
            raise ValueError('invalid part identity or optics')
        object.__setattr__(self, 'triangles', np.frombuffer(xyz.tobytes(), dtype=np.float64).reshape(xyz.shape))
        object.__setattr__(self, 'material_ids', tuple(self.material_ids))
        object.__setattr__(self, 'provenance', MappingProxyType(dict(self.provenance)))


@dataclass(frozen=True)
class IsovistScene:
    """Share one set of surfaces between all admitted targets and all sight lines.

    Only missing geometry without a qualified location goes into ``missing``.
    A located uncertain window remains a part, affecting just the rays hitting it.
    Opening IDs map to a host and the IDs of fills, kept as separate products.
    """

    parts: tuple[Part, ...]
    groups: Mapping[str, tuple[str, ...]]
    missing: Mapping[str, str] = field(default_factory=dict)
    excluded: Mapping[str, str] = field(default_factory=dict)
    openings: Mapping[str, tuple[str, tuple[str, ...]]] = field(default_factory=dict)

    def __post_init__(self):
        """Freeze membership and reject duplicate surface identities."""
        parts = tuple(self.parts)
        if len({(p.source_id, p.part_id) for p in parts}) != len(parts):
            raise ValueError('duplicate isovist part')
        object.__setattr__(self, 'parts', parts)
        groups = {key: tuple(ids) for key, ids in self.groups.items()}
        object.__setattr__(self, 'groups', MappingProxyType(groups))
        for key in ('missing', 'excluded', 'openings'):
            object.__setattr__(self, key, MappingProxyType(dict(getattr(self, key))))


def direct_view_optics(*, role, materials, aspect=None, conflict=None):
    """Apply §28–30 to bound IFC facts only, never to display style or transmittance."""
    if conflict:
        return 'unknown', conflict
    if aspect in ('lining', 'framing'):
        return 'opaque', 'frame'
    if aspect == 'glazing':
        return 'glass', 'glazing_constituent'
    # A single whole-window association can describe the frame alone.
    if role in ('window', 'curtain_wall'):
        return 'unknown', 'unresolved_frame_and_glazing'
    glass = [bool(re.search(r'\b(glass|glazing)\b|玻璃', f'{name} {category}', re.IGNORECASE))
             for _, name, category in materials]
    if any(glass):
        if role == 'door' or not all(glass):
            return 'unknown', 'unresolved_material_parts'
        return 'glass', 'glass_material'
    return 'opaque', 'physical_surface'
