"""Case-sensitive metres per declared analysis or source length unit."""

from types import MappingProxyType


METRES_PER_UNIT = MappingProxyType({
    "am": 1e-18, "fm": 1e-15, "pm": 1e-12, "nm": 1e-9,
    "um": 1e-6, "mm": 1e-3, "cm": 1e-2, "dm": 1e-1, "m": 1.,
    "dam": 1e1, "hm": 1e2, "km": 1e3, "Mm": 1e6, "Gm": 1e9,
    "Tm": 1e12, "Pm": 1e15, "Em": 1e18, "in": .0254, "ft": .3048,
})
