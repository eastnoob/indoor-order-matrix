"""Inspect file facts, full-model geometry and current admitted inputs without running fields."""
from dataclasses import dataclass, replace
from hashlib import file_digest
from math import isfinite
from pathlib import Path

from .ifc_bonsai import _load_ifcopenshell, _native_length_unit, load_ifc_neutral_scene
from .ifc_local_trend_geometry import prepare_confirmed_wall_support_roster, read_ifc_wall_axis
from .ifc_preflight_consumers import prepare_checked_local_trend, prepare_consumers
from .ifc_preflight_facts import inspect_ifc_facts
from .ifc_preflight_proxies import prepare_proxies
from .ifc_preflight_scope import prepare_file_scope

if "." in __package__:
    from ..features.current_scope_entry import current_body_projections
    from ..features.evidence_batch import check_jobs, run_evidence_batch
    from ..features.evidence_geometry_selection import prepare_geometry
    from ..features.evidence_preflight import CheckItem, PACKAGES, REQUIRED, PreflightReport, build_report
else:
    from features.current_scope_entry import current_body_projections
    from features.evidence_batch import check_jobs, run_evidence_batch
    from features.evidence_geometry_selection import prepare_geometry
    from features.evidence_preflight import CheckItem, PACKAGES, REQUIRED, PreflightReport, build_report


def _digest(path):
    """Pin the content consumed by the readers, including the separate acceptance record."""
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


@dataclass(frozen=True)
class FileInspection:
    """Keep large qualified inputs private to one invocation, outside the UI report."""

    report: PreflightReport
    files: tuple = ()
    scope: object = None
    route: object = None
    form: object = None
    sight: object = None
    selections: tuple = ()
    walls: tuple = ()
    grid: object = None
    eye_height_m: float = 1.5

    def is_current(self):
        """Detect source or acceptance edits even if file size and timestamps are reused."""
        try:
            return bool(self.files) and all(_digest(path) == digest for path, digest in self.files)
        except OSError:
            return False


def _finding(rule, message, remedy="", *, objects=(), selected=""):
    """Attach every shared prerequisite to its complete consumer list."""
    return CheckItem(rule, "red" if remedy else "green", message, REQUIRED[rule],
                     tuple(objects), remedy, selected, "input")


def _wall_support(model, scope, enclosure):
    """Keep native Axis and original B4 material cuts available to Local Trend."""
    from ifcopenshell.util.unit import calculate_unit_scale

    scale = _native_length_unit(model)[1]
    angle = calculate_unit_scale(model, "PLANEANGLEUNIT")
    scene = scope.original_scene
    directions = tuple(
        read_ifc_wall_axis(model.by_guid(row.source_id), wall_id=row.id, length_scale=scale,
                           world_transform=row.world_transform, plane=scene.context.analysis_plane,
                           angular_scale=angle)
        for row in scene.source_objects if row.source_role == "wall")
    return prepare_confirmed_wall_support_roster(scope, source_directions=directions, enclosure=enclosure)


def _inspect_file(model, scene, *, files, intended_domain, spacing_m, eye_height_m, support_id, grid_id):
    """Run independent inspections even after a deterministic blocking finding."""
    _, digest = files[0]
    rows = list(inspect_ifc_facts(model, source_sha256=digest, scene=scene, grid_id=grid_id))
    grid = next((g for g in scene.authored_grids if grid_id in (None, g.id, g.source_id)), None)
    try:
        scene, proxies = prepare_proxies(model, scene)
        rows.extend(proxies)
        scene, geometry = prepare_geometry(scene)
        rows.extend(geometry)
    except Exception as error:
        rows.append(CheckItem("geometry", "red", f"几何检查未完成，{error}", PACKAGES,
                              remedy="核对原件、替身及其绑定", stage="scene"))
    return _inspect_inputs(model, scene, rows, files=files, intended_domain=intended_domain,
                           spacing_m=spacing_m, eye_height_m=eye_height_m, support_id=support_id, grid=grid)


def _inspect_inputs(model, scene, rows, *, files, intended_domain, spacing_m, eye_height_m, support_id, grid):
    """Validate the prepared neutral scene's actual scope and consumer requirements."""
    path, digest = files[0]
    scope = route = None
    walls = selections = ()
    try:
        if not intended_domain:
            raise ValueError("尚未提供已确认区域")
        for record in (intended_domain, intended_domain.with_name("confirmed_domain_result.json")):
            files += ((record, _digest(record)),)
        scope, enclosure = prepare_file_scope(scene, source_path=path, source_sha256=digest,
                                              intended_domain=intended_domain, with_enclosure=True)
        if not scope.complete or not scope.admitted_group_ids:
            failed = [m for row in scope.group_admissions for m in row.unresolved_member_ids]
            rows.append(_finding("scope", "原组投影不完整或确认区域未准入任何组",
                                 "核对原组与区域", objects=failed))
        else:
            rows.append(_finding("scope", f"已复核确认区域，共准入 {len(scope.admitted_group_ids)} 组",
                                 objects=scope.admitted_group_ids, selected=scope.analysis_domain.id))
    except Exception as error:
        rows.append(_finding("scope", f"分析区域未核实，{error}", "确认当前 IFC 的分析区域后复查"))
    # Preserve the complete model as the occluder inventory. Only the targets
    # and Form inputs are limited to current admitted groups.
    consumer_rows, form, sight = prepare_consumers(model, scene, source_sha256=digest)
    if scope and scope.complete and scope.admitted_group_ids:
        admitted = {ref for group in scope.metric_scene.authored_groups for ref in group.member_refs}
        form = {key: value for key, value in form.items() if key in admitted}
        originals = {ref for group in scene.authored_groups if group.group_role == "furniture_group"
                     for ref in group.member_refs}
        rows = list(_scope_rows((*rows, *consumer_rows), admitted, originals))
    else:
        rows.extend(consumer_rows)
    if scope is None:
        for rule in ("projections", "wall_geometry"):
            rows.append(_finding(rule, "依赖未核实的分析区域", "先处理 scope 项"))
    else:
        try:
            projections = current_body_projections(scope)
            if not scope.complete or not projections or {g.group_id for g in projections} != set(scope.admitted_group_ids):
                raise ValueError("原组不完整")
            rows.append(_finding("projections", "原组与原件投影对应", objects=scope.admitted_group_ids))
        except Exception as error:
            rows.append(_finding("projections", f"原件投影未核实，{error}", "修复原件的平面投影"))
        try:
            selections = prepare_checked_local_trend(scope, form)
            walls = _wall_support(model, scope, enclosure)
            if not walls or not selections:
                raise ValueError("缺少所需墙体或成员")
            meshes = {mesh.id for mesh in scene.geometries}
            # Strict native source objects refer to the actual selected STEP
            # representation. Match it to the wall's unique Body declaration.
            body_refs = {wall.GlobalId: tuple(f"ifc-step:{rep.id()}" for rep in
                         getattr(wall.Representation, "Representations", ())
                         if rep.RepresentationIdentifier == "Body") for wall in model.by_type("IfcWall")}
            bodies = {obj.id for obj in scene.source_objects if obj.source_role == "wall"
                      and obj.geometry_refs and meshes.issuperset(obj.geometry_refs)
                      and len(body_refs.get(obj.source_id, ())) == 1
                      and obj.provenance.get("exact_selected_representation_refs") == body_refs[obj.source_id]
                      and not any(issue.code == "invalid_ifc_placement" for issue in obj.uncertainties)}
            rows.extend(_wall_rows(walls, bodies))
        except Exception as error:
            rows.append(_finding("wall_geometry", f"围合墙或成员几何未核实，{error}", "核对原件高度与围合依据"))
    try:
        for value, name in ((spacing_m, "采样间距"), (eye_height_m, "眼高")):
            if isinstance(value, bool) or not isfinite(value) or value <= 0:
                raise ValueError(f"{name}须为有限正数")
        if scope is None:
            raise ValueError("须先核实分析区域")
        from .ifc_preflight_route import prepare_route
        route = prepare_route(scope, spacing_m=spacing_m, support_id=support_id)
        rows = route.apply_occupancy_checks(rows)
        rows.append(_finding("sampling", f"整高投影，采样间距 {spacing_m:g} m，眼高 {eye_height_m:g} m",
                             selected=str(route.support_id)))
    except Exception as error:
        rows.append(_finding("sampling", f"采样输入未核实，{error}", "核对确认区域、楼板、眼高及采样间距"))
    try:
        from .ifc_evidence_jobs import file_jobs
        rows.append(check_jobs(file_jobs()))
    except Exception as error:
        rows.append(CheckItem("jobs", "red", f"无法装载全部执行入口，{error}", PACKAGES,
                              remedy="核对证据包安装及执行入口", stage="batch"))
    if any(_digest(file) != expected for file, expected in files):
        rows.append(CheckItem("current", "red", "检查期间输入发生变化", PACKAGES,
                              remedy="重新检查当前输入", stage="batch"))
    report = build_report(rows, source_sha256=digest, scope_ref=scope.content_fingerprint if scope else "")
    return FileInspection(report, files, scope, route, form, sight, selections, walls, grid, eye_height_m)


def _scope_rows(rows, admitted, originals):
    """Limit member-only checks to verified admissions, preserving every possible blocker."""
    outside = originals - admitted
    for row in rows:
        if row.rule not in {"types", "categories", "form_geometry", "trend_geometry"} or not row.objects:
            yield row
            continue
        excluded = tuple(ref for ref in row.objects if ref in outside or f"ifc-object:{ref}" in outside)
        if not excluded:
            yield row
            continue
        inside = tuple(ref for ref in row.objects if ref not in excluded)
        if inside:
            yield replace(row, objects=inside)
        yield replace(row, objects=excluded, level="green", message="已核实不属于本次准入组，此项不适用",
                      selected="excluded", remedy="")


def _wall_rows(walls, bodies):
    """Keep a local height unknown only when the original and contact are both proven."""
    for wall in walls:
        identity = (wall.wall_id,)
        scope = wall.coverage.get("scope_status")
        if scope == "excluded":
            yield _finding("wall_geometry", "本次围合未使用此墙", objects=identity, selected="excluded")
            continue
        supported = (scope == "admitted" and wall.wall_id in bodies and wall.support_intervals
                     and wall.coverage.get("support_status") == "computed")
        if supported and wall.height_m is not None and isfinite(wall.height_m) and wall.height_m > 0:
            yield _finding("wall_geometry", "围合墙原件、接触段与局部高度已核实", objects=identity, selected="Body")
        elif (supported and wall.status == "partial" and wall.height_m is None
              and {issue.get("reason") for issue in wall.failures} == {"unproven_related_wall_height"}):
            # Local Trend keeps incomplete_positive_factor_roster in its result.
            # Never infer a height from the bounding box or round the original mesh.
            yield CheckItem("wall_geometry", "yellow", "原墙和接触段已核实，接触处高度未决",
                            REQUIRED["wall_geometry"], identity, "核对墙体表面与确认边界的接触位置",
                            "Body / height unknown", "input")
        else:
            yield _finding("wall_geometry", "围合墙原件、接触段或高度依据不足",
                           "核对围合范围、墙体几何与放置", objects=identity)


def inspect_ifc(source, *, intended_domain=None, spacing_m=0.5, eye_height_m=1.5,
                support_id=None, grid_id=None):
    """Read one IFC and produce a diagnostic report even without a confirmed area."""
    path = Path(source).resolve()
    model = None
    digest = ""
    try:
        digest = _digest(path)
        model = _load_ifcopenshell().open(str(path))
        scene = load_ifc_neutral_scene(model, strict_representations=True)
        return _inspect_file(model, scene, files=((path, digest),),
                             intended_domain=Path(intended_domain).resolve() if intended_domain else None,
                             spacing_m=spacing_m, eye_height_m=eye_height_m,
                             support_id=support_id, grid_id=grid_id)
    except Exception as error:
        rows = list(inspect_ifc_facts(model, source_sha256=digest, grid_id=grid_id)) if model else []
        rows.append(CheckItem("reader", "red", f"检查中断，{type(error).__name__} {error}", PACKAGES,
                              remedy="核对 IFC 文件与读取环境后重试", stage="check"))
        return FileInspection(build_report(rows, complete=False, source_sha256=digest))


def run_ifc_batch(source, *, cache_directory, **options):
    """Reopen current inputs and authorize one complete batch without accepting saved reports."""
    snapshot = inspect_ifc(source, **options)
    try:
        from .ifc_evidence_jobs import file_jobs
        jobs = file_jobs(Path(cache_directory))
    except (ImportError, AttributeError):
        jobs = {}
    return run_evidence_batch(lambda: snapshot, jobs)
