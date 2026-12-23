"""One immutable checklist for all evidence consumers, independent of the host UI."""
from collections import Counter
from dataclasses import dataclass, replace
from types import MappingProxyType


PACKAGES = (
    "free_space", "trend", "euclidean_distance", "geometry_relation", "form_scale",
    "isovist", "path_distance", "local_trend", "axis", "hierarchy", "grid", "scene_grid",
)
REQUIRED = MappingProxyType({
    "identity": PACKAGES, "units": PACKAGES, "scope": PACKAGES,
    "groups": PACKAGES[1:], "body_declarations": PACKAGES,
    "grid_axes": ("grid", "scene_grid"), "wall_classification": ("isovist",),
    "openings": ("isovist",), "categories": ("form_scale",), "types": ("form_scale",),
    "form_geometry": ("form_scale",), "sight_geometry": ("isovist",),
    "trend_geometry": ("trend", "local_trend", "axis", "hierarchy", "grid", "scene_grid"),
    "occupancy": ("free_space", "path_distance", "isovist"),
    "sampling": ("free_space", "path_distance", "isovist"),
    "wall_geometry": ("local_trend",),
    "projections": ("euclidean_distance", "path_distance", "geometry_relation"),
})
_LIGHTS = {"red": "红", "yellow": "黄", "green": "绿"}


@dataclass(frozen=True, slots=True)
class CheckItem:
    """One auditable finding, including the affected originals and selected input."""

    rule: str
    level: str
    message: str
    packages: tuple[str, ...]
    objects: tuple[str, ...] = ()
    remedy: str = ""
    selected: str = ""
    stage: str = "source"

    def __post_init__(self):
        """Reject bad levels or empty diagnostics before they can hide on a panel."""
        if self.level not in _LIGHTS or not self.rule.strip() or not self.message.strip():
            raise ValueError("invalid preflight rule, message or level")
        for field in ("packages", "objects"):
            values = getattr(self, field)
            if isinstance(values, str):
                raise ValueError(f"invalid {field} in {self.rule}")
            values = tuple(values)
            if not all(isinstance(v, str) and v for v in values):
                raise ValueError(f"invalid {field} in {self.rule}")
            object.__setattr__(self, field, tuple(dict.fromkeys(values)))
        if not self.packages or set(self.packages) - set(PACKAGES):
            raise ValueError(f"unregistered package in {self.rule}: {self.packages}")

    def to_dict(self):
        """Export detached lists so a UI filter cannot mutate the report."""
        return dict(rule=self.rule, level=self.level, message=self.message, stage=self.stage,
                    remedy=self.remedy, selected=self.selected,
                    objects=list(self.objects), packages=list(self.packages))


@dataclass(frozen=True, slots=True)
class PreflightReport:
    """Display the evidence and derive the batch decision from complete observations."""

    items: tuple[CheckItem, ...]
    complete: bool = True
    source_sha256: str = ""
    scope_ref: str = ""

    def __post_init__(self):
        """Keep every failure and explicitly identify missing checks, even after interruption."""
        rows = list(self.items)
        coverage = {(row.rule, job) for row in rows for job in row.packages}
        missing = tuple(f"{rule}/{job}" for rule, jobs in REQUIRED.items()
                        for job in jobs if (rule, job) not in coverage)
        if missing or self.complete is not True:
            object.__setattr__(self, "complete", False)
            rows.append(CheckItem("incomplete", "red", "检查未完成", PACKAGES, missing,
                                  "补齐列出的检查并重试", stage="check"))
        # Equal-priority findings retain their input order, including repeated objects.
        rows.sort(key=lambda row: tuple(_LIGHTS).index(row.level))
        object.__setattr__(self, "items", tuple(rows))

    @property
    def level(self):
        """Use the most severe row in the complete, unfiltered checklist."""
        return self.items[0].level

    @property
    def can_run(self):
        """Every red finding blocks every consumer."""
        return self.complete and self.level != "red"

    @property
    def groups(self):
        """Consolidate only identical findings, keeping package and object lists in detail."""
        groups = {}
        for row in self.items:
            key = row.rule, row.stage, row.level, row.message, row.selected, row.remedy
            if key in groups:
                previous = groups[key]
                row = replace(row, objects=previous.objects + row.objects,
                              packages=previous.packages + row.packages)
            groups[key] = row
        return tuple(groups.values())

    def to_dict(self):
        """Serialize counts and rows without embedding the source scene or its geometry."""
        counts = Counter(row.level for row in self.items)
        return dict(schema="ifc-evidence-preflight/1", source_sha256=self.source_sha256,
                    scope_ref=self.scope_ref, complete=self.complete, level=self.level,
                    can_run=self.can_run, counts={key: counts[key] for key in _LIGHTS},
                    items=[row.to_dict() for row in self.items],
                    groups=[row.to_dict() for row in self.groups])

    def to_text(self):
        """Render a compact list with the first object IDs and a count for each row."""
        counts = Counter(row.level for row in self.items)
        lines = [("可运行" if self.can_run else "禁止运行") + "  " +
                 "  ".join(f"{label} {counts[key]}" for key, label in _LIGHTS.items())]
        for row in self.groups:
            line = f"[{_LIGHTS[row.level]}] {row.stage}/{row.rule}  {row.message}"
            if row.objects:
                suffix = f" 等 {len(row.objects)} 项" if len(row.objects) > 3 else ""
                line += "  " + "、".join(row.objects[:3]) + suffix
            if row.selected:
                line += f"  采用 {row.selected}"
            if row.remedy:
                line += "  " + row.remedy
            lines.append(line)
        return "\n".join(lines)


def build_report(items, *, complete=True, source_sha256="", scope_ref=""):
    """Freeze a diagnostic run with its exact model and area references."""
    return PreflightReport(tuple(items), complete, source_sha256, scope_ref)
