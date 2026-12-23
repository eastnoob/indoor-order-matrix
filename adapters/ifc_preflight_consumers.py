"""Prepare complete Form and Isovist inputs without starting either measurement."""

from collections import defaultdict
from dataclasses import replace
from math import fsum

import numpy as np

from .free_space_isovist import _verified_inputs
from .ifc_analysis_geometry import (
    MEMBER_SELECTION, SOURCE_SURFACE_POLICY, _entity_ref, _identity_context,
    analysis_owner_counts, check_analysis_owner, read_exact_analysis_part,
)
from .ifc_bonsai import _native_length_unit, _native_world_transform
from .ifc_form_facts import read_form_facts
from .ifc_isovist import _representations, _surface_items, build_isovist_scene

if "." in __package__:
    from ..features.evidence_preflight import CheckItem, REQUIRED
    from ..features.field_core import fingerprint_evidence_dependency
    from ..features.group_form_scale_scene_input import FORM_SELECTION, selected_form_member
    from ..features.group_local_trend_inputs import prepared_member_selections
    from ..features.scene_contract import MeshGeometry3D
else:
    from features.evidence_preflight import CheckItem, REQUIRED
    from features.field_core import fingerprint_evidence_dependency
    from features.group_form_scale_scene_input import FORM_SELECTION, selected_form_member
    from features.group_local_trend_inputs import prepared_member_selections
    from features.scene_contract import MeshGeometry3D


def _row(rule, level, message, objects=(), *, remedy="", selected=""):
    """Report original occurrences so a caller can find every affected object."""
    return CheckItem(rule, level, message, REQUIRED[rule], tuple(objects), remedy, selected, "package_input")


def _tessellated_body(product, rep, scale, transform):
    """Keep item attribution and referenced world vertices on a non-triangular Body."""
    import ifcopenshell.geom as geom

    settings = geom.settings()
    settings.set("use-world-coords", True)
    settings.set("disable-opening-subtractions", False)
    parts = tuple(_surface_items(product, rep, settings, scale, transform))
    # A native tessellation can silently drop unsupported siblings. Explicit
    # source item coverage is required before measuring the remaining extents.
    if {item.id() for item in rep.Items} != {key for key, _, _ in parts}:
        raise ValueError("incomplete Body item attribution")
    for key, triangles, audit in parts:
        cross = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        if not np.isfinite(cross).all() or not np.all(np.linalg.norm(cross, axis=1) > 0):
            raise ValueError("invalid Body triangles")
        yield MeshGeometry3D(
            id=f"mesh:ifc-body:{product.GlobalId}:{_entity_ref(rep)}:{key}",
            vertices=triangles.reshape(-1, 3).tolist(),
            triangle_indices=[(3*i, 3*i+1, 3*i+2) for i in range(len(triangles))],
            normals=(), is_manifold=None, is_closed=None, units="m",
            local_to_world_provenance={"method": "IfcOpenShell world SI", "source_scale_to_metres": scale,
                                       "world_transform_applied": True, "world_transform_with_metre_translation": transform},
            source_representation_id=_entity_ref(rep),
            tessellation_settings={"representation_identifier": "Body", "method": "IfcOpenShell",
                                   "source_part_ref": f"ifc-step:{key}", **audit},
        )


def _form_meshes(product, name, scale, transform):
    """Read one whole selected representation under the Form surface contract."""
    reps = _representations(product, name)
    if len(reps) != 1 or not reps[0].Items:
        raise ValueError(f"missing, empty or ambiguous {name}")
    rep, = reps
    _identity_context(rep)
    # Preserve face references for direct triangles, including coordinates on
    # zero-area faces that still contribute to the full dimension inventory.
    if name == "Body" and (product.HasOpenings or not all(
        item.is_a("IfcTriangulatedFaceSet") or
        (item.is_a("IfcPolygonalFaceSet") and all(len(face.CoordIndex) == 3 for face in item.Faces))
        for item in rep.Items
    )):
        meshes = tuple(_tessellated_body(product, rep, scale, transform))
    else:
        meshes = tuple(read_exact_analysis_part(
            item, source_id=product.GlobalId, representation_ref=_entity_ref(rep), length_scale=scale,
            world_transform=transform, retain_local_witness=True, representation_identifier=name,
        )[0] for item in rep.Items)
    return rep, meshes


def _form_choice(product, source, scale, owners, family, category, sha):
    """Prefer complete Analysis while preserving the original semantic bindings."""
    guid = product.GlobalId
    member_id = f"ifc-object:{guid}"
    transform, error = _native_world_transform(product, scale, guid)
    if error:
        raise ValueError("unverified original placement")
    rejected = None
    for name in ("Analysis", "Body"):
        try:
            if name == "Analysis":
                check_analysis_owner(product, owners)
            rep, meshes = _form_meshes(product, name, scale, transform)
            fact = {
                "version": FORM_SELECTION, "selection_policy": MEMBER_SELECTION, "consumer": "group_form_scale",
                "source_sha256": sha, "original_member_id": member_id, "original_source_id": guid,
                "original_step_id": product.id(), "form_scale_family": family, "form_scale_category": category,
                "representation_identifier": name, "representation_refs": (_entity_ref(rep),),
                "geometry_refs": tuple(mesh.id for mesh in meshes), "selected_meshes": meshes,
                "mesh_fingerprint": fingerprint_evidence_dependency(meshes),
                "source_refs": (member_id, guid, _entity_ref(rep), *(_entity_ref(i) for i in rep.Items),
                                *(mesh.id for mesh in meshes)),
                "rejected_analysis": rejected, "complete": True, "transform_applied": True,
                "coordinate_space": "world", "frame": "world", "world_transform": transform,
                "overlap_policy": SOURCE_SURFACE_POLICY, "method": "complete selected IFC surface parts",
                "geometry_error": {"conversion": "world metre floating-point geometry, error bound unknown"},
            }
            if name == "Analysis":
                fact.update(substitute_object_id=member_id + ":analysis", substitute_kind="MassPatch",
                            analysis_role="analysis_geometry_substitute")
            # Validate with the consumer before assigning a green or yellow check.
            selected_form_member(source, fact)
            return fact
        except Exception as error:
            if name == "Body":
                raise ValueError(f"Analysis: {rejected}, Body: {error}") from error
            rejected = str(error) or type(error).__name__


def _prepare_form(model, scene, members, sha, rows):
    """Quarantine per-member errors without dropping other original groups."""
    _, scale, declared, _ = _native_length_unit(model)
    if not declared or not members:
        raise ValueError("缺少明确长度单位或原组成员")
    families, categories = read_form_facts(model, sha)
    objects = {obj.id: obj for obj in scene.source_objects}
    products = {p.GlobalId: p for p in model.by_type("IfcProduct")}
    owners = analysis_owner_counts(products.values())
    choices = {}
    for key in sorted(members):
        guid = key.removeprefix("ifc-object:")
        try:
            fact = _form_choice(products[guid], objects[key], scale, owners, families[guid], categories[guid], sha)
        except Exception as error:
            rows.append(_row("form_geometry", "red", f"无法取得完整形态和尺寸依据，{error}", (key,),
                             remedy="核对原件、表示和放置后复查"))
            continue
        choices[key] = fact
        rejected = fact["rejected_analysis"]
        rows.append(_row("form_geometry", "yellow" if rejected else "green",
                         f"替身不可用，已核验完整原件。{rejected}" if rejected else "已核验完整替身和尺寸依据",
                         (key,), remedy="修复或重新导出替身" if rejected else "",
                         selected=fact["representation_identifier"]))
    return choices


def prepare_checked_local_trend(scope, form):
    """Bind exact source extents only where the two consumers selected the same representation."""
    scene = scope.original_scene
    sources = {source.id: source for source in scene.source_objects}
    digest = scene.context.world_coordinate_system.get("source_sha256")
    up = scope.metric_scene.context.analysis_plane.basis[2]
    selections = []
    for selection in prepared_member_selections(scope):
        fact = form.get(selection.member_id)
        if not fact or fact["representation_identifier"] != selection.representation:
            # A vertical Analysis may qualify for Form while Trend uses Body.
            selections.append(selection)
            continue
        if (not digest or fact["source_sha256"] != digest or fact["selection_policy"] != MEMBER_SELECTION
                or tuple(fact["representation_refs"]) != selection.selected_refs
                or fact.get("substitute_object_id") != selection.substitute_id):
            raise ValueError(f"source height differs from the Trend selection for {selection.member_id}")
        member = selected_form_member(sources[selection.member_id], fact)
        # Keep the original Trend projection and its mesh IDs. The exact reader
        # has already removed unused coordinates while retaining zero-face vertices.
        parts = []
        for mesh in member.meshes:
            settings = mesh.tessellation_settings
            accounting = settings.get("surface_accounting")
            if not accounting:
                # A remeshed Body supplies no independent source-coordinate witness.
                parts = []
                break
            levels = [fsum(x * d for x, d in zip(vertex, up)) for vertex in mesh.vertices]
            parts.append({
                "source_part_ref": accounting["source_part_ref"], "mesh_ref": mesh.id,
                "selected_representation_ref": mesh.source_representation_id,
                "representation_identifier": selection.representation, "source_id": selection.source_id,
                "source_sha256": digest, "mesh_fingerprint": fact["mesh_fingerprint"],
                "height_source": settings["version"], "up": up,
                "referenced_extent_m": (min(levels), max(levels)),
            })
        selections.append(replace(selection, parts=tuple(parts)))
    return tuple(selections)


def _sight_rows(sight):
    """Keep unresolved optics distinct from absent geometry and verified exclusions."""
    products = defaultdict(list)
    for part in sight.parts:
        products[part.source_id].append(part)
    for key, parts in products.items():
        name = parts[0].representation
        rejected = parts[0].provenance.get("rejected_analysis")
        issues = sorted({p.reason for p in parts if p.optics == "unknown"})
        if rejected:
            issues.insert(0, f"替身不可用，已核验原件。{rejected}")
        yield _row("sight_geometry", "yellow" if issues else "green",
                   "，".join(issues) or "已核验世界坐标三角面与光学依据", (key,), selected=name,
                   remedy="修复替身" if rejected else "核实墙体、开口或材料属性" if issues else "")
    for key, reason in sight.excluded.items():
        yield _row("sight_geometry", "green", f"外墙按约定排除。{reason}", (key,), selected="excluded")
    for key, reason in sight.missing.items():
        yield _row("sight_geometry", "red", f"视线所需几何缺失。{reason}", (key,), remedy="核对原件、表示和放置")
    if not products and not sight.missing:
        yield _row("sight_geometry", "red", "未取得可核验的视线几何", remedy="核对家具组和实体范围")


def prepare_consumers(model, scene, *, source_sha256, wall_external=None):
    """Return preflight rows, direct Form facts and a single full-source visibility scene."""
    groups = {group.id: group.member_refs for group in scene.authored_groups
              if group.group_role in {"furniture", "furniture_group"}}
    members = {ref for refs in groups.values() for ref in refs}
    rows, qualification, sight = [], {}, None
    try:
        qualification = _prepare_form(model, scene, members, source_sha256, rows)
    except Exception as error:
        rows.append(_row("form_geometry", "red", f"形态输入核验中断。{error}", sorted(members),
                         remedy="核对成员身份和单位"))
    # Failure of one reader must not suppress evidence from the other.
    try:
        sight = build_isovist_scene(model, groups, wall_external=wall_external, member_body_fallback=True,
                                    source_sha256=source_sha256)
        rows.extend(_sight_rows(sight))
    except Exception as error:
        rows.append(_row("sight_geometry", "red", f"视线场景核验中断。{error}", sorted(members),
                         remedy="核对源模型的单位、身份和遮挡物"))
    return tuple(rows), qualification, sight


def prepare_checked_isovist(scope, isovist_scene, free_space_result, *, eye_height_m, floor_offset_m,
                            observation_sampling_mode="cell_center"):
    """Bind the checked IFC surfaces to the batch's existing (route, publication) pair."""
    from .ifc_preflight_route import _check_plan

    route, publication = free_space_result
    # Verify support exclusion and the chosen floor against this owner before
    # trusting either the requested eye datum or the published occupancy cells.
    _check_plan(route, scope)
    if floor_offset_m != route.floor_offset_m:
        raise ValueError("observer floor differs from the checked support")
    if observation_sampling_mode != route.request.occupancy_mode:
        raise ValueError("observation sampling differs from the checked Free Space request")

    # Check the whole inventory before limiting the target roster. Outside groups
    # still contribute their selected surfaces to every visibility query.
    original = scope.original_scene
    groups = {group.id: group.member_refs for group in original.authored_groups
              if group.group_role in {"furniture", "furniture_group"}}
    if isovist_scene.groups != groups or isovist_scene.missing:
        raise ValueError("checked sight geometry or original group membership is incomplete")
    digest = original.context.world_coordinate_system.get("source_sha256")
    members = {member for refs in groups.values() for member in refs}
    selected = {}
    for part in isovist_scene.parts:
        if part.source_id not in members:
            continue
        facts = part.provenance
        if (not digest or facts.get("source_sha256") != digest or facts.get("selection_policy") != MEMBER_SELECTION
                or part.representation not in ("Analysis", "Body")
                or bool(facts.get("rejected_analysis")) != (part.representation == "Body")
                or selected.setdefault(part.source_id, part.representation) != part.representation):
            raise ValueError("sight selection differs from the checked IFC source")
    if selected.keys() != members:
        raise ValueError("missing selected sight geometry for an original group member")

    # The support-qualified child is the producer's actual input. Rebuilding
    # from the unfiltered room would include the supporting slab as an obstacle.
    inputs = _verified_inputs(scope, route.scene, publication, route.request, None, floor_offset_m, eye_height_m)
    if (isovist_scene.source_scope_identity not in (None, inputs.source_scope_identity)
            or isovist_scene.world_frame_identity not in (None, inputs.world_frame_identity)):
        raise ValueError("sight scene belongs to another source scope or world frame")
    scene = replace(isovist_scene, groups={key: groups[key] for key in scope.admitted_group_ids},
                    source_scope_identity=inputs.source_scope_identity,
                    world_frame_identity=inputs.world_frame_identity)
    return inputs, scene, publication["raw_output"]
