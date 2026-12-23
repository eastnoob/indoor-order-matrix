"""Revalidate recorded wall-domain intent directly against the current file scene."""

from dataclasses import replace
import hashlib
import json
from pathlib import Path

import numpy as np
from shapely.geometry import shape

from .blender_analysis_session import prepare_domain_revalidation_inputs
from .bonsai_live import StructuralContext

if "." in __package__:
    from ..features._analysis_domain_handoff import _session, domain_handoff
    from ..features.confirmed_analysis_scope import prepare_confirmed_analysis_scope
    from ..features.scene_contract import AnalysisPlane
    from ..scripts.design.group_level.local_trend_intent_preflight import read_intended_domain
else:
    from features._analysis_domain_handoff import _session, domain_handoff
    from features.confirmed_analysis_scope import prepare_confirmed_analysis_scope
    from features.scene_contract import AnalysisPlane
    from scripts.design.group_level.local_trend_intent_preflight import read_intended_domain


def _recorded_intent(path, source):
    """Validate the accepted event and its exact polygon independently of saved flags."""
    manifest, outline, result_sha = read_intended_domain(path, expected_source=source)
    if manifest.get("schema") != "confirmed-wall-domain/1" or not result_sha:
        raise ValueError("an accepted confirmed-wall-domain/1 manifest and result are required")
    result_bytes = path.with_name("confirmed_domain_result.json").read_bytes()
    if hashlib.sha256(result_bytes).hexdigest() != result_sha:
        raise ValueError("confirmed domain result changed during inspection")
    result = json.loads(result_bytes)
    state = _session(result["session_state"])
    polygon = shape(outline)
    identity = result["source_identity"]
    event = state["events"][-1] if state["events"] else {}
    action = event.get("action", {})
    if (state["invalidated"] or state["conflict"]
            or event.get("status") != "accepted" or action.get("kind") != "confirm"
            or event.get("binding") != state["current_binding"]
            or state["events"] != result["events"]
            or state["current_binding"] != manifest["confirmation_binding"]
            or state["current_binding"]["acknowledged_conflicts"]
            or state["current_version_id"] != manifest["selected_candidate_version_id"]
            or state["revision"] != manifest["session_revision"]
            or state["revision"] != result["session_revision"]
            or identity["project_global_id"] != manifest["loaded_ifc"]["project_global_id"]
            or Path(identity["ifc_source_identity"]).resolve() != Path(source["path"])
            or result["selected_candidate_id"] != manifest["selected_candidate_id"]
            or result["analysis_domain"] != manifest["confirmed_domain"]
            or not polygon.equals(shape(result["scope_polygon"]))):
        raise ValueError("confirmed domain disagrees with its accepted session or outline")
    return manifest, polygon, result_sha, action


def _current_scene(scene, manifest, source):
    """Use B4's XY datum and ensure the file, project, storey and frame agree."""
    plane = AnalysisPlane.from_dict(manifest["analysis_plane"])
    context = StructuralContext.from_plane(plane, b4_parameters=manifest["parameters"])
    original = scene.context.analysis_plane
    world = dict(scene.context.world_coordinate_system)
    loaded = manifest["loaded_ifc"]
    if (not world.get("project_global_id") or world["project_global_id"] != loaded["project_global_id"]
            or Path(loaded.get("ifc_path", source["path"])).resolve() != Path(source["path"])
            or Path(world.get("ifc_source_identity", source["path"])).resolve() != Path(source["path"])
            or world.get("source_sha256", source["sha256"]) != source["sha256"]
            or scene.context.source_schema != loaded["schema"]
            or (loaded.get("storey_ref") and loaded["storey_ref"] not in scene.context.level_references)):
        raise ValueError("file scene and confirmed project or storey differ")
    if (scene.context.analysis_length_unit != "m" or original.origin != context.analysis_plane.origin
            or original.basis != context.analysis_plane.basis
            or context.structural_frame_key != manifest["confirmation_binding"]["frame_id"]):
        raise ValueError("file scene and confirmed structural frame or parameters differ")
    # Attach only verified source facts. Camera elevation does not displace B4's
    # XY carrier or transform the already world-metre Body and substitute meshes.
    world.update(frame="world", ifc_source_identity=source["path"], source_sha256=source["sha256"])
    return replace(scene, context=replace(scene.context, analysis_plane=context.analysis_plane,
                                          world_coordinate_system=world)), context


def _blender_comparison(structural, manifest):
    """Recreate the documented native translation arithmetic for B4 comparison only."""
    camera = manifest.get("camera", {}).get("provenance", {})
    if (not manifest.get("capture_complete") or not manifest.get("capture_sha256")
            or not camera.get("blender_version") or camera.get("blender_unit_scale_to_m") != 1
            or camera.get("blender_version") != manifest.get("blender", {}).get("version")
            or camera.get("project_global_id") != manifest["loaded_ifc"]["project_global_id"]):
        raise ValueError("confirmed outline differs and no Blender comparison is available")
    offsets = {}
    for obj in structural.source_objects:
        if not obj.geometry_refs:
            continue
        transform = np.asarray(obj.world_transform, dtype=float)
        if (obj.provenance.get("mesh_coordinate_space") != "world"
                or obj.provenance.get("mesh_transform_applied") is not True
                or transform.shape != (4, 4) or not np.isfinite(transform).all()
                or not np.array_equal(transform[:3, :3], np.eye(3))
                or not np.array_equal(transform[3], [0, 0, 0, 1])):
            raise ValueError("Blender comparison requires translation-only world meshes")
        for ref in obj.geometry_refs:
            if ref in offsets:
                raise ValueError("ambiguous structural mesh placement")
            offsets[ref] = transform[:3, 3]
    meshes = []
    for mesh in structural.geometries:
        if mesh.units != "m" or mesh.id not in offsets:
            raise ValueError("unqualified structural mesh placement or units")
        # Blender stores local vertices and translations separately. Rounding
        # only the world result changes sections along the diagonal wall.
        offset = offsets[mesh.id]
        local = np.asarray(mesh.vertices, dtype=float) - offset
        vertices = np.float32(local) + np.float32(offset)
        if not np.isfinite(vertices).all():
            raise ValueError("non-finite Blender comparison geometry")
        meshes.append(replace(mesh, vertices=vertices.tolist()))
    return replace(structural, geometries=tuple(meshes))


def _handoff(inputs, action=None):
    """Run the canonical reducer with the current file revision and chosen B2 evidence."""
    return domain_handoff(
        inputs["scene"], candidates=(), session_state=None, action=action,
        expected_session_revision=0, expected_source_revision=inputs["source_revision"],
        frame_request=inputs["frame"], b2=inputs["b2"], b2_request=inputs["request"],
        source_revision=inputs["source_revision"], frame_id=inputs["frame_id"],
    )


def _match(inputs, polygon, binding):
    """Require equality of the frame, request, entire polygon and B2 proposal."""
    preview = _handoff(inputs)
    if any(preview["provenance"][key] != binding[key] for key in ("frame_id", "request_id")):
        raise ValueError("current wall request differs from recorded intent")
    matches = [row for row in preview["candidates"]
               if row.get("outline") and polygon.equals(shape(row["outline"]))]
    if not matches:
        return None
    if len(matches) > 1:
        raise ValueError("confirmed outline matches multiple current wall candidates")
    candidate, = matches
    if candidate["source"] != "inferred" or candidate["identity"] != binding["candidate_identity"]:
        raise ValueError("current candidate evidence differs from recorded intent")
    return candidate


def _revalidate(scene, context, manifest, polygon, result_sha, accepted_action):
    """Replay an accepted action against one exact proposal with a new file revision."""
    inputs = prepare_domain_revalidation_inputs(scene, context=context)
    binding = manifest["confirmation_binding"]
    mode = "ifc-world"
    candidate = _match(inputs, polygon, binding)
    if candidate is None:
        # Keep the current file revision, structural meshes and member scene.
        # Only the enclosure comparison may emulate native coordinate storage.
        comparison = _blender_comparison(inputs["scene"], manifest)
        inputs["b2"] = prepare_domain_revalidation_inputs(comparison, context=context)["b2"]
        mode = "blender-local-translation-binary32"
        candidate = _match(inputs, polygon, binding)
        if candidate is None:
            raise ValueError("confirmed outline must match one current wall candidate exactly")
    # A file reader and a native capture have distinct adapter revisions.
    # Preserve the original action alongside a clearly identified replay.
    action = {
        "kind": "confirm", "action_id": f"file-intent:{result_sha}",
        "actor": "recorded-intent-replay", "time": accepted_action["time"],
        "reason": f"Replay {accepted_action['action_id']} from confirmed result sha256:{result_sha}",
        "recorded_action": accepted_action, "comparison": mode,
        "candidate_version_id": candidate["version_id"], "expected_candidate_identity": candidate["identity"],
        "expected_session_revision": 0,
        "expected_source_revision": inputs["source_revision"],
        "expected_plane_identity": binding["frame_id"],
        "expected_request_identity": binding["request_id"],
        "acknowledged_conflict_ids": [],
    }
    current = _handoff(inputs, action)
    if (current["attempt"]["status"] != "accepted" or current["current"]["status"] != "active"
            or current["current"]["candidate_version_id"] != candidate["version_id"]
            or not polygon.equals(shape(current["scope_polygon"]))):
        raise ValueError("current wall-domain confirmation refused")
    provenance = current["analysis_domain"].provenance
    recorded = manifest["confirmed_domain"]["provenance"]
    if any(tuple(provenance.get(key, ())) != tuple(recorded.get(key, ()))
           for key in ("source_refs", "boundary_member_source_ids")):
        raise ValueError("current boundary sources differ from the confirmed domain")
    # Let the original scope owner replay the event and audit complete groups.
    scope = prepare_confirmed_analysis_scope(
        scene, domain_session=current, current_session_state=current["session_state"],
        current_source_revision=inputs["source_revision"], current_frame_id=inputs["frame_id"],
        frame_request=inputs["frame"], domain_scene=inputs["scene"],
        b2=inputs["b2"], b2_request=inputs["request"],
    )
    return scope, inputs["b2"]


def prepare_file_scope(scene, *, source_path, source_sha256, intended_domain, with_enclosure=False):
    """Verify recorded intent and optionally return its current B2 enclosure with the scope."""
    if not intended_domain:
        raise ValueError("a confirmed current analysis domain is required")
    try:
        path = Path(source_path).resolve()
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != source_sha256:
            raise ValueError("source changed after the current IFC read")
        source = {"path": str(path), "bytes": path.stat().st_size, "sha256": digest}
        manifest, polygon, result_sha, action = _recorded_intent(Path(intended_domain).resolve(), source)
        scene, context = _current_scene(scene, manifest, source)
        scope, enclosure = _revalidate(scene, context, manifest, polygon, result_sha, action)
        return (scope, enclosure) if with_enclosure else scope
    except (OSError, KeyError, TypeError, AttributeError) as error:
        raise ValueError(f"cannot verify confirmed file scope, {error}") from error
