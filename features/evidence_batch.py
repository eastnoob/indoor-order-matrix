"""Gate complete analysis runs before the first package or cache access."""
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from types import MappingProxyType

from .evidence_preflight import CheckItem, PACKAGES, PreflightReport


DEPENDENCIES = MappingProxyType({
    "free_space": (), "trend": (), "euclidean_distance": (), "geometry_relation": (),
    "form_scale": (), "isovist": ("free_space",), "path_distance": ("free_space",),
    "local_trend": ("trend",), "axis": ("trend",), "hierarchy": ("axis",),
    "grid": ("trend",), "scene_grid": ("grid",),
})


@dataclass(frozen=True)
class BatchResult:
    """Expose package results only after all current producers have finished."""

    status: str
    report: PreflightReport
    outputs: Mapping = field(default_factory=dict)
    error: str = ""


def check_jobs(jobs):
    """Require one callable for every checked consumer, in a valid dependency order."""
    declared = set(jobs)
    missing = {name for name in PACKAGES if not callable(jobs.get(name))}
    unexpected = declared - set(PACKAGES)
    seen = set()
    for job in PACKAGES:
        if job not in DEPENDENCIES or not seen.issuperset(DEPENDENCIES[job]):
            missing.add(job)
        seen.add(job)
    if missing or unexpected:
        return CheckItem("jobs", "red", "缺少执行入口或存在未登记的包", PACKAGES,
                         tuple(sorted(missing | unexpected)), "核对全部包与检查项的对应关系", stage="batch")
    return CheckItem("jobs", "green", "全部执行入口及依赖已登记", PACKAGES, PACKAGES, stage="batch")


def _validate_publication(job, result):
    """Reject failed processing while retaining legitimate unavailable measurements."""
    if result is None:
        raise ValueError("未取得当前计算结果")
    if not isinstance(result, Mapping):
        return
    if (result.get("model_currentness") == "historical"
            or result.get("package_freshness", "fresh") != "fresh"
            or result.get("status") in ("failed", "blocked", "error", "cancelled")):
        raise ValueError("未取得当前计算结果")
    # Distance publishes two independently cached ports. A successful raw
    # measurement does not prove that either processed field was published.
    if job in ("euclidean_distance", "path_distance"):
        for name in ("mean", "relative"):
            port = result.get(name)
            if port is None or port.status != "fresh" or port.publication.processed_output.error_code:
                raise ValueError(f"{name} 距离场加工失败")
    elif job in ("axis", "hierarchy", "form_scale", "grid"):
        receipt = result.get("processed_output")
        if receipt is None or receipt.error_code:
            raise ValueError(receipt.error_code if receipt else "缺少处理结果")


def run_evidence_batch(inspect_current, jobs):
    """Inspect afresh, then hand the exact snapshot and current upstream objects to each job."""
    jobs = dict(jobs)
    snapshot = inspect_current()
    report = snapshot.report
    startup = check_jobs(jobs)
    if startup.level == "red" and startup not in report.items:
        # A changed registry supersedes an earlier green check. Preserve any
        # independent failure to import the producers and its precise cause.
        prior = tuple(row for row in report.items if row.rule != "jobs" or row.level == "red")
        report = replace(report, items=(*prior, startup))
    if not report.can_run:
        return BatchResult("blocked", report)
    if not report.source_sha256 or not report.scope_ref or not snapshot.is_current():
        stale = CheckItem("current", "red", "模型或确认区域已变化", PACKAGES,
                          remedy="重新检查当前输入", stage="batch")
        return BatchResult("blocked", replace(report, items=(*report.items, stale)))
    outputs = {}
    for job in PACKAGES:
        try:
            parents = MappingProxyType({name: outputs[name] for name in DEPENDENCIES[job]})
            result = jobs[job](snapshot, parents)
            _validate_publication(job, result)
            # Even a cache hit may outlive the user's domain choice or source revision.
            if not snapshot.is_current():
                raise ValueError("运行期间模型或确认区域发生变化")
            outputs[job] = result
        except Exception as error:
            return BatchResult("failed", report, error=f"{job}: {type(error).__name__}: {error}")
    return BatchResult("completed", report, MappingProxyType(outputs))
