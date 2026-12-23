"""Read IFC evidence declarations before any package runs or reads a cache."""

from __future__ import annotations

from collections import Counter, defaultdict
import math
import re

from . import ifc_bonsai as native
from .ifc_form_facts import IFC_FURNITURE_CATEGORIES, read_form_facts
from .ifc_isovist import (
    _direct_view_optics, _is_scene_product, _material_facts, _representations, _wall_status,
)

if "." in __package__:
    from ..features.evidence_preflight import CheckItem, REQUIRED
    from ..features.group_grid_alignment import _line_fact
else:
    from features.evidence_preflight import CheckItem, REQUIRED
    from features.group_grid_alignment import _line_fact


def _item(rule, level, message, objects=(), remedy="", selected="", stage="source", packages=None):
    """Use the checklist's package registry and freeze all diagnostic references."""
    return CheckItem(rule, level, message, packages or REQUIRED[rule],
                     tuple(sorted(set(objects))), remedy, selected, stage)


def _ref(entity):
    """Keep a locatable STEP reference even when the required GlobalId is invalid."""
    return (getattr(entity, "GlobalId", None) or "").strip() or f"ifc-step:{entity.id()}"


def _identity(model, digest):
    """Detect collisions before constructing any product, group or type lookup."""
    projects = model.by_type("IfcProject")
    objects = model.by_type("IfcObjectDefinition")
    counts = Counter(obj.GlobalId for obj in objects)
    errors = set()
    for obj in objects:
        guid = obj.GlobalId
        if not guid or guid != guid.strip() or counts[guid] != 1:
            errors.update((_ref(obj), f"ifc-step:{obj.id()}"))
    if len(projects) != 1 or errors or not re.fullmatch(r"[a-f0-9]{64}", digest or ""):
        return _item("identity", "red", f"项目数 {len(projects)}，源摘要或对象身份缺失、重复或无效",
                     errors or map(_ref, projects), "核对当前文件、唯一 IfcProject 和各对象的 GlobalId")
    return _item("identity", "green", f"项目及 {len(objects)} 个对象定义的身份唯一",
                 (_ref(projects[0]),), selected=f"sha256:{digest}")


def _units(model):
    """Require one explicit project unit with a finite, acyclic path to metres."""
    project, = model.by_type("IfcProject")
    units = [unit for unit in getattr(project.UnitsInContext, "Units", ()) or ()
             if getattr(unit, "UnitType", None) == "LENGTHUNIT"]
    if len(units) != 1:
        raise ValueError(f"项目声明了 {len(units)} 份长度单位")
    # Guard the native conversion walk against circular or mismatched definitions.
    unit = units[0]
    seen = set()
    while unit.is_a("IfcConversionBasedUnit"):
        if unit.id() in seen or getattr(unit, "ConversionOffset", 0.0) != 0.0:
            raise ValueError("长度单位循环引用或带偏移")
        seen.add(unit.id())
        factor = unit.ConversionFactor
        if float(factor.ValueComponent.wrappedValue) <= 0:
            raise ValueError("长度换算因子必须为正数")
        unit = factor.UnitComponent
    if not unit.is_a("IfcSIUnit") or unit.Name != "METRE":
        raise ValueError("长度单位无法追溯至米")
    name, scale, present, _ = native._native_length_unit(model)
    if not present or not math.isfinite(scale) or scale <= 0:
        raise ValueError("缺少可验证的长度单位")
    return _item("units", "green", "项目长度单位已核实", (_ref(project),),
                 selected=f"{name} × {scale:g} → m"), scale


def _group_inventory(model, scene):
    """Compare actual IFC relationships with the adapter and current scene separately."""
    raw = {}
    invalid = set()
    for group in model.by_type("IfcGroup"):
        if group.ObjectType != "furniture_group":
            continue
        refs = []
        for relation in group.IsGroupedBy or ():
            if not relation.RelatedObjects:
                invalid.add(_ref(group))
            for member in relation.RelatedObjects or ():
                if not member.is_a("IfcFurniture"):
                    invalid.update((_ref(group), _ref(member)))
                refs.append("ifc-object:" + _ref(member))
        if not refs:
            invalid.add(_ref(group))
        raw["ifc-group:" + _ref(group)] = (_ref(group), Counter(refs))
    # Preserve shared membership across groups, including the original multiplicity
    # of each assignment. Equal group counts do not establish the same membership.
    native_groups = native._native_group_records(model)
    for stage, records in (("source", native_groups), ("scene", getattr(scene, "authored_groups", ()))):
        if stage == "scene" and scene is None:
            break
        rows = [group for group in records if group.group_role == "furniture_group"]
        actual = {group.id: (group.source_id, Counter(group.member_refs)) for group in rows}
        failed = {key for key in raw.keys() | actual.keys() if raw.get(key) != actual.get(key)}
        failed.update(key for key, count in Counter(g.id for g in rows).items() if count > 1)
        if stage == "source":
            failed.update(invalid)
        if failed or not raw:
            yield _item("groups", "red", "缺少原家具组、成员引用无效或组与成员交接不符",
                        failed, "核对家具组声明和成员引用" if stage == "source" else "重新采集完整原组和成员",
                        stage=stage)
        else:
            count = len({ref for _, refs in raw.values() for ref in refs})
            yield _item("groups", "green", f"{len(raw)} 个原组，{count} 件不同家具，逐组成员一致",
                        raw, selected="IfcRelAssignsToGroup", stage=stage)


def _body_rows(model, scale):
    """Check original Body ownership, items and placement without tessellating surfaces."""
    passed, invalid, misplaced = [], [], []
    for product in model.by_type("IfcProduct"):
        if (not _is_scene_product(product) or product.is_a("IfcFeatureElementSubtraction")
                or product.is_a("IfcVirtualElement")):
            continue
        # Ordinary building proxies remain physical blockers. Only registered
        # analysis objects and geometry-free assemblies have another source.
        if native._native_source_role(product) == "analysis_substitute":
            continue
        if product.Representation is None and product.IsDecomposedBy and not product.is_a("IfcFurniture"):
            continue
        guid = _ref(product)
        bodies = _representations(product, "Body")
        if len(bodies) != 1 or not bodies[0].Items:
            invalid.append(guid)
        elif scale is not None and native._native_world_transform(product, scale, guid)[1] is not None:
            misplaced.append(guid)
        else:
            passed.append(guid)
    if invalid or not (passed or misplaced):
        yield _item("body_declarations", "red", "原件缺少唯一且非空的 Body 表示", invalid,
                    "检查成员、墙及其他遮挡实体的 Body 声明")
    if misplaced:
        yield _item("body_declarations", "red", "原件放置无法转换到世界坐标", misplaced, "核对放置链")
    if passed:
        yield _item("body_declarations", "green", "原件存在唯一且非空的 Body 声明", passed, selected="Body")


def _form_rows(model, digest):
    """Verify type relationships independently of the semantic furniture category."""
    families, categories = read_form_facts(model, digest)
    products = {_ref(product): product for product in model.by_type("IfcFurniture")}
    bad_types, bad_categories, native_ids, fallback = [], [], [], []
    for guid, family in families.items():
        product = products.get(guid)
        relations = getattr(product, "IsTypedBy", ()) or ()
        if (len(relations) != 1 or not getattr(relations[0], "RelatingType", None)
                or not relations[0].RelatingType.is_a("IfcFurnitureType")
                or family["type_ref"] != "ifc-type:" + _ref(relations[0].RelatingType)
                or family["status"] == "conflict"):
            bad_types.append(guid)
        category = categories[guid]
        if category["status"] != "qualified":
            bad_categories.append(guid)
        elif any(value in IFC_FURNITURE_CATEGORIES for value in category["source_values"]):
            native_ids.append(guid)
        elif family.get("nominal_model_id") and guid not in bad_types:
            fallback.append(guid)
        else:
            bad_categories.append(guid)
    if bad_types or not families:
        yield _item("types", "red", "家具缺少唯一类型关系，或来源族与类型冲突", bad_types,
                    "核对原组成员、IfcFurnitureType 及族与类型的对应关系")
    if valid := families.keys() - set(bad_types):
        yield _item("types", "green", "原件类型关系唯一", valid, selected="IfcRelDefinesByType")
    if bad_categories or not categories:
        yield _item("categories", "red", "家具类别未知或与当前版本的族映射冲突", bad_categories,
                    "补齐 PredefinedType 或核对当前源摘要、族与类型关系")
    if native_ids:
        yield _item("categories", "green", "家具类别可从原件或类型读取", native_ids, selected="PredefinedType")
    if fallback:
        yield _item("categories", "yellow", "未识别原生类别，已核对当前版本的族与类型映射",
                    fallback, "建议在 IFC 类型中填写 PredefinedType", f"category-map:{digest}")


def _check_axes(raw, grid, axes, scale, module):
    """Reconcile each authored axis, including declarations that failed to extract."""
    failed = set()
    transform, error = native._native_world_transform(raw, scale, _ref(raw))
    provenance = grid.provenance
    if (error or provenance.get("placement_reliable") is not True or provenance.get("length_unit") != "m"
            or provenance.get("world_transform") != transform):
        failed.add(grid.id)
    declared = provenance.get("declared_axes", {})
    expected = []
    for family in ("UAxes", "VAxes", "WAxes"):
        originals = getattr(raw, family, ()) or ()
        rows = declared.get(family, ())
        if len(originals) != len(rows) or (family != "WAxes" and not originals):
            failed.add(grid.id + ":" + family)
        for index, original in enumerate(originals):
            key = f"ifc-grid-axis:{grid.source_id}:{original.id()}"
            expected.append(key)
            row = rows[index] if index < len(rows) else {}
            axis = axes.get(key)
            curve = original.AxisCurve
            if (not axis or not curve or row.get("extraction_status") != "computed"
                    or row.get("axis_id") != key or row.get("source_id") != f"ifc-step:{original.id()}"
                    or axis.source_id != row["source_id"] or axis.list_identifier != family
                    or row.get("list_identifier") != family or axis.same_sense is not original.SameSense
                    or row.get("curve_source_id") != f"ifc-step:{curve.id()}"
                    or axis.provenance.get("curve_source_id") != row["curve_source_id"]):
                failed.add(key)
                continue
            # Reapply the source transform and orientation to the actual curve.
            # An id-preserving swap of equal-length polylines must still be visible.
            points, _ = native._native_curve_points(curve, scale, module)
            points = native._transform_points(points, transform)
            if not original.SameSense:
                points = tuple(reversed(points))
            if axis.curve_points != points or len(set(points)) < 2:
                failed.add(key)
    if tuple(expected) != grid.axis_refs or len(set(expected)) != len(expected):
        failed.add(grid.id)
    failed.update(axes.keys() - set(expected))
    return failed


def _grid_rows(model, scene, grid_id, scale):
    """Verify a single chosen grid and distinguish extraction from scene transport."""
    grids = model.by_type("IfcGrid")
    candidates = [g for g in grids if grid_id is None or grid_id in (_ref(g), "ifc-grid:" + _ref(g))]
    if len(candidates) != 1:
        yield _item("grid_axes", "red", "缺少轴网或未能确定唯一参照轴网", map(_ref, grids),
                    "选择当前 IFC 中的一套有效轴网")
        return
    raw, = candidates
    key = "ifc-grid:" + _ref(raw)
    if scale is None:
        yield _item("grid_axes", "red", "长度单位未核实，无法验证轴线世界坐标", (key,), "先核对项目单位")
        return
    module = native._load_ifcopenshell()
    records, extracted, _ = native._native_grid_records(model, scale, module)
    grid, = [row for row in records if row.id == key]
    prefix = f"ifc-grid-axis:{grid.source_id}:"
    selected = [axis for axis in extracted if axis.id.startswith(prefix)]
    axes = {axis.id: axis for axis in selected}
    failed = _check_axes(raw, grid, axes, scale, module)
    failed.update(key for key, count in Counter(axis.id for axis in selected).items() if count > 1)
    if failed:
        yield _item("grid_axes", "red", "轴线声明与读取结果、方向或世界坐标不符", failed,
                    "核对源轴线声明、放置和曲线读取")
        return
    yield _item("grid_axes", "green", f"轴网 #{raw.id()} 的 {len(axes)} 根轴线与原声明一致",
                axes, selected=key)
    if scene is None:
        return
    # Only the current scene participates here. Historical captures are separate
    # diagnostics, never a way to replace today's missing axes.
    received_grids = [row for row in scene.authored_grids if row.id == key]
    received = defaultdict(list)
    for axis in scene.authored_grid_axes:
        if axis.id.startswith(prefix):
            received[axis.id].append(axis)
    errors = {ref for ref, axis in axes.items() if received[ref] != [axis]}
    errors.update(received.keys() - axes.keys())
    if received_grids != [grid]:
        errors.add(key)
    if errors:
        yield _item("grid_axes", "red", "源文件轴网完整，场景交接缺轴或轴线记录与源不符", errors,
                    "重新采集该轴网的完整声明、方向和世界坐标", stage="scene")
    else:
        yield _item("grid_axes", "green", "场景逐根轴线与当前 IFC 一致", axes, selected=key, stage="scene")
        plane = getattr(getattr(scene, "context", None), "analysis_plane", None)
        if plane is not None:
            yield from _reference_lines(grid, axes, plane)


def _reference_lines(grid, axes, plane):
    """Use Grid's own line qualification without running its field or polygonizing cells."""
    depths = set()
    invalid = defaultdict(list)
    for family in grid.provenance["declared_axes"].values():
        for row in family:
            axis = axes[row["axis_id"]]
            try:
                _, _, depth = _line_fact(axis, row, plane, (0., 0.))
                depths.add(depth)
            except ValueError as error:
                invalid[str(error)].append(axis.id)
    for reason, refs in invalid.items():
        yield _item("grid_axes", "red", f"轴线无法作为当前分析平面的有限直线参照，{reason}",
                    refs, "核对轴线类型、直线性与放置", stage="package_input")
    if len(depths) > 1:
        yield _item("grid_axes", "red", "所选轴线不在同一标高", axes,
                    "核对轴网的标高及放置", stage="package_input")


def _wall_rows(model, wall_external):
    """Follow Isovist's occurrence, type, qualified boundary and unknown precedence."""
    walls = {_ref(wall): wall for wall in model.by_type("IfcWall")}
    boundary = {key.removeprefix("ifc-object:"): value for key, value in (wall_external or {}).items()}
    if (len(boundary) != len(wall_external or {}) or boundary.keys() - walls.keys()
            or any(type(value) is not bool for value in boundary.values())):
        yield _item("wall_classification", "red", "外墙边界来源绑定重复、无效或不属于当前墙体",
                    boundary, "重新核对当前墙的边界来源")
        boundary = {}
    if not walls:
        yield _item("wall_classification", "green", "源中没有墙体，外墙分类不适用")
    statuses = defaultdict(list)
    for guid, wall in walls.items():
        statuses[_wall_status(wall, boundary.get(guid))].append(guid)
    for (external, method), refs in statuses.items():
        if method in ("occurrence", "type"):
            yield _item("wall_classification", "green", "已取得墙体内外分类", refs,
                        selected=f"{method}: IsExternal={external}")
        elif method == "boundary_source":
            yield _item("wall_classification", "yellow", "缺少 IsExternal，采用已核实的边界",
                        refs, "建议补齐 IsExternal", f"boundary_source: IsExternal={external}")
        else:
            yield _item("wall_classification", "yellow", "IsExternal 缺失或冲突，相关视线保留未决",
                        refs, "建议核对墙实例或类型的 IsExternal", f"unknown ({method})")


def _opening_rows(model):
    """Check explicit void/fill ownership and retain unresolved optical intersections."""
    invalid, uncertain, valid = set(), set(), set()
    for opening in model.by_type("IfcOpeningElement"):
        guid = _ref(opening)
        voids, fills = opening.VoidsElements or (), opening.HasFillings or ()
        if (len(voids) != 1 or len(fills) > 1 or not voids[0].RelatingBuildingElement
                or any(not fill.RelatedBuildingElement for fill in fills)):
            invalid.add(guid)
        elif len(_representations(opening, "Body")) != 1:
            uncertain.add(guid)
        else:
            valid.add(guid)
    for relation in model.by_type("IfcRelVoidsElement") + model.by_type("IfcRelFillsElement"):
        if relation.is_a("IfcRelVoidsElement"):
            if not relation.RelatedOpeningElement or not relation.RelatingBuildingElement:
                invalid.add(_ref(relation))
        elif not relation.RelatingOpeningElement or not relation.RelatedBuildingElement:
            invalid.add(_ref(relation))
    # A plain window can carry a frame material without identifying its glazing.
    # Resolve only bound constituents, just as the optical consumer does.
    for kind, role in (("IfcWindow", "window"), ("IfcDoor", "door"), ("IfcCurtainWall", "curtain_wall")):
        for product in model.by_type(kind):
            guid = _ref(product)
            for body in _representations(product, "Body"):
                for item in body.Items:
                    materials, aspect, conflict = _material_facts(product, item.id())
                    optics, _ = _direct_view_optics(role=role, materials=materials, aspect=aspect, conflict=conflict)
                    if optics == "unknown":
                        uncertain.add(guid)
                    else:
                        valid.add(guid)
    if invalid:
        yield _item("openings", "red", "洞口与宿主或填充物的归属无法核实", invalid,
                    "核对 IfcRelVoidsElement 和 IfcRelFillsElement")
    if uncertain:
        yield _item("openings", "yellow", "洞口几何或框与玻璃对应未明，局部视线保留未决",
                    uncertain, "补齐洞口或部件与材料绑定", "unknown")
    if valid - uncertain or not (invalid or uncertain):
        yield _item("openings", "green", "洞口关系及适用的门窗材料已核对" if valid else "无须核对的洞口或门窗",
                    valid - uncertain)


def inspect_ifc_facts(model, *, source_sha256, scene=None, wall_external=None, grid_id=None) -> tuple[CheckItem, ...]:
    """Read original declarations and optionally compare today's complete scene handoff.

    The caller binds the digest to the open model. Retained captures must be
    inspected separately and cannot supply missing declarations to this check.
    """
    rows = []
    try:
        rows.append(_identity(model, source_sha256))
    except Exception as error:
        rows.append(_item("identity", "red", f"无法核实模型身份，{error}", remedy="检查源文件身份"))
    try:
        units, scale = _units(model)
        rows.append(units)
    except Exception as error:
        scale = None
        rows.append(_item("units", "red", f"项目长度单位未核实，{error}", remedy="声明唯一且可换算的长度单位"))

    # Isolate IFC reader failures by task. A bad grid cannot suppress a type
    # conflict, and an unreadable category cannot make the batch runnable.
    for rules, checks in (
        (("groups",), _group_inventory(model, scene)),
        (("body_declarations",), _body_rows(model, scale)),
        (("grid_axes",), _grid_rows(model, scene, grid_id, scale)),
        (("wall_classification",), _wall_rows(model, wall_external)),
        (("openings",), _opening_rows(model)),
        (("types", "categories"), _form_rows(model, source_sha256)),
    ):
        try:
            rows.extend(checks)
        except Exception as error:
            for rule in rules:
                rows.append(_item(rule, "red", f"IFC 读取未完成，{type(error).__name__} {error}",
                                  remedy="核对源声明和引用后重新检查"))
    return tuple(rows)
