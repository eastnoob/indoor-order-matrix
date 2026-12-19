"""Join an owner-observed native IFC model to its confirmed free-space capture."""

from .bonsai_confirmed_scope_owner import ifc_model_digest
from .free_space_isovist import current_isovist_free_space
from .ifc_bonsai import _native_group_records
from .ifc_isovist import build_isovist_scene


def _verify_source(scope, model, capture):
    """Reject a different project, incomplete inventory, or edited native model."""
    expected = capture.identity.get("isovist_model_sha256")
    if not expected or ifc_model_digest(model) != expected:
        raise ValueError("native IFC content differs from the current capture")
    projects = model.by_type("IfcProject")
    if (len(projects) != 1 or projects[0].GlobalId != capture.project_global_id
            or model.schema != capture.schema):
        raise ValueError("native IFC project or schema differs from the current capture")
    # Compare every product, including objects outside the admitted group set.
    # Both renderings must use the same source owners for physical obstacles.
    products = {(item.id(), item.GlobalId, item.is_a()) for item in model.by_type("IfcProduct")}
    captured = {(row["step_id"], row["global_id"], row["ifc_class"]) for row in capture.records}
    if products != captured or _native_group_records(model) != scope.original_scene.authored_groups:
        raise ValueError("native IFC product or group inventory differs from the current capture")
    return expected


def assemble_isovist_inputs(scope, observation, *, observation_sampling_mode="cell_center",
                            **free_space_options):
    """Use full-model geometry for blocking and the exact admitted originals for targets."""
    source = observation.isovist
    expected = _verify_source(scope, source.model, observation.capture)
    inputs, free_space = current_isovist_free_space(scope, sampling=source.sampling,
        floor_offset_m=source.floor_offset_m, eye_height_m=source.eye_height_m,
        observation_sampling_mode=observation_sampling_mode,
        support_binding=source.support_binding, **free_space_options)
    groups = {group.id: group.member_refs for group in scope.metric_scene.authored_groups}
    scene = build_isovist_scene(source.model, groups, wall_external=source.wall_external,
        source_scope_identity=inputs.source_scope_identity,
        world_frame_identity=inputs.world_frame_identity, coverage=source.coverage)
    # The IFC handle remains mutable even though its enclosing observation is frozen.
    if ifc_model_digest(source.model) != expected:
        raise ValueError("native IFC model changed during isovist preparation")
    return inputs, scene, free_space
