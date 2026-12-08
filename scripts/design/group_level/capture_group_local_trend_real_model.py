"""Own a fresh headless Bonsai model while its private Pixi worker computes."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    # Blender's direct --python mode may expose the script directory, not its project root.
    sys.path.insert(0, str(ROOT))

from scripts.design.group_level.local_trend_intent_preflight import (
    checked_runtime_code_provenance, runtime_code_provenance, validate_pixi_manifest)


PINNED_SOURCE = Path(
    "D:/PROJECTS/understandOtherPackage/order_analyzer/outputs/full-rhino-ifc-2026-09-23/"
    "live-rhino-10500-furniture-groups.ifc"
).resolve()
PINNED_BYTES = 408618044
PINNED_PROJECT = "2uGd6yom9GZe5$z7LfbGW0"
BINARY = Path("D:/Blender/BlenderPortableLTS5.2/App/Blender64/blender.exe")
SHA256 = "1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077"


def _validate_manifest(pixi_manifest):
    """Require a Pixi manifest and its same-directory lock before model load."""
    return validate_pixi_manifest(pixi_manifest)


def _source_bytes_pin(source_ifc):
    """Check the exact source path and bytes without parsing or loading the IFC model."""
    source_ifc = Path(source_ifc).resolve()
    if source_ifc != PINNED_SOURCE:
        raise ValueError("local trend current run requires the pinned IFC path")
    if not source_ifc.is_file():
        raise ValueError(f"pinned IFC does not exist: {source_ifc}")
    with source_ifc.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    if checksum != SHA256 or source_ifc.stat().st_size != PINNED_BYTES:
        raise ValueError("actual-model source pin changed")
    return {"path": str(source_ifc), "bytes": PINNED_BYTES, "sha256": SHA256}


def _open_pinned_ifc(source_ifc, source_bytes):
    """Parse the already pinned IFC and verify its registered schema and project."""
    import ifcopenshell
    model = ifcopenshell.open(str(Path(source_ifc).resolve()))
    projects = tuple(model.by_type("IfcProject"))
    if model.schema != "IFC4" or len(projects) != 1 or projects[0].GlobalId != PINNED_PROJECT:
        raise ValueError("pinned IFC must contain its one registered IFC4 project")
    return {**source_bytes,
            "schema": "IFC4", "project_global_id": PINNED_PROJECT}


def source_fingerprint(source_ifc):
    """Check the exact authorized source, schema and project before native loading."""
    source_bytes = _source_bytes_pin(source_ifc)
    return _open_pinned_ifc(source_ifc, source_bytes)


def write_json(path, value):
    """Retain one strict transport or receipt without an arbitrary object fallback."""
    Path(path).write_text(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")


def qualify_and_install(model, tool, bpy):
    """Install every native source Body face in this temporary Bonsai scene.

    The default geometry kernel welds and removes authored source triangles.
    A fresh task-owned mesh preserves all selected Body items and multiplicities;
    the IFC is unchanged. A subsequent evaluated capture independently proves it.
    """
    import ifcopenshell.util.placement
    import ifcopenshell.util.unit
    import numpy as np
    from mathutils import Matrix
    from group_local_trend_body_proof import direct_body, indexed_body_mesh

    scale = ifcopenshell.util.unit.calculate_unit_scale(model)
    groups = [group for group in model.by_type("IfcGroup") if group.ObjectType == "furniture_group"]
    members = {member.id(): member for group in groups for relation in group.IsGroupedBy
               for member in relation.RelatedObjects}
    entities = {**members, **{wall.id(): wall for wall in model.by_type("IfcWall")}}
    originals = {}
    for step, entity in sorted(entities.items()):
        obj = tool.Ifc.get_object(entity)
        if obj is None or obj.type != "MESH" or obj.modifiers:
            raise ValueError(f"qualified unmodified native mesh required for {entity.GlobalId}")
        reps = [rep for rep in entity.Representation.Representations if rep.RepresentationIdentifier == "Body"]
        active = tool.Geometry.get_active_representation(obj)
        if len(reps) != 1 or active is None or active.id() != reps[0].id():
            raise ValueError(f"active representation is not the complete native Body: {entity.GlobalId}")
        points, faces, selected, item_ids, offsets = direct_body(entity, scale)
        # Exact coordinate aliases are harmless to the original triangle
        # multiset, but separate aliases make a closed native wall look open
        # to indexed topology. Deduplicate exact source coordinates only;
        # preserve every face instance, including duplicates and degeneracies.
        mesh_points, mesh_faces, alias_audit = indexed_body_mesh(points, faces)
        placement = np.asarray(ifcopenshell.util.placement.get_local_placement(entity.ObjectPlacement), dtype=float)
        placement[:3, 3] *= scale
        mesh = bpy.data.meshes.new("LocalTrend exact Body " + entity.GlobalId)
        mesh.from_pydata(mesh_points.tolist(), [], mesh_faces.tolist())
        mesh.update()
        tool.Geometry.get_mesh_props(mesh).ifc_definition_id = reps[0].id()
        mesh["ios_item_ids"] = item_ids
        tool.Blender.Attribute.fill_attribute(mesh, "ios_item_ids", "FACE", "INT", item_ids)
        obj.data = mesh
        obj.matrix_world = Matrix(placement.tolist())
        originals["ifc-object:" + entity.GlobalId] = {
            "entity": entity, "object": obj, "points": points, "faces": faces,
            "placement": placement.tolist(), "selected": selected, "item_ids": item_ids,
            "offsets": offsets, "mesh_name": mesh.name, "alias_audit": alias_audit}
    bpy.context.view_layer.update()
    return originals


def live_body_proofs(originals, captured, bpy, tool):
    """Independently prove actual representation, item faces and evaluated coordinates."""
    import ifcopenshell.util.placement
    import ifcopenshell.util.unit
    import numpy as np
    from group_local_trend_body_proof import direct_body, mesh_digest, prove_body_geometry

    rows = {row["id"]: row for row in captured.records}
    proofs, audit = {}, {}
    scale = ifcopenshell.util.unit.calculate_unit_scale(tool.Ifc.get())
    for source_id, original in originals.items():
        row = rows[source_id]
        obj, entity = original["object"], original["entity"]
        active = tool.Geometry.get_active_representation(obj)
        mesh = row.get("mesh") or {}
        checks = {"linked_entity": tool.Ifc.get_entity(obj) == entity,
            "active_representation": active is not None and "ifc-step:" + str(active.id())
                == original["selected"][0]["representation"],
            "extracted": row.get("status") == "extracted", "no_modifiers": len(obj.modifiers) == 0,
            "world_transform": [list(matrix_row) for matrix_row in obj.matrix_world]
                == [list(matrix_row) for matrix_row in mesh.get("world_transform", ())],
            "metre_scale": bpy.context.scene.unit_settings.scale_length == mesh.get("blender_world_to_m")}
        if not all(checks.values()):
            details = {"failed_checks": [name for name, passed in checks.items() if not passed],
                       "capture_status": row.get("status"), "capture_error": row.get("error")}
            raise ValueError(f"actual native Body binding changed: {source_id}: {json.dumps(details)}")
        obj.data.calc_loop_triangles()
        local = np.asarray([tuple(vertex.co) for vertex in obj.data.vertices], dtype=float)
        faces = [tuple(triangle.vertices) for triangle in obj.data.loop_triangles]
        ids = [attribute.value for attribute in obj.data.attributes["ios_item_ids"].data]
        if ids != original["item_ids"]:
            raise ValueError(f"actual native Body item coverage changed: {source_id}")
        # Reread native facts instead of using only the pre-worker snapshots.
        # The main-thread fence prevents ordinary edits; these checks make the
        # final acceptance claim independently observable as well.
        native_points, native_faces, selected, item_ids, offsets = direct_body(entity, scale)
        placement = np.asarray(ifcopenshell.util.placement.get_local_placement(entity.ObjectPlacement), dtype=float)
        placement[:3, 3] *= scale
        if (selected != original["selected"] or item_ids != original["item_ids"]
                or offsets != original["offsets"]
                or not np.array_equal(native_points, original["points"])
                or not np.array_equal(native_faces, original["faces"])
                or not np.array_equal(placement, original["placement"])):
            raise ValueError(f"actual native source Body or placement changed: {source_id}")
        parity = prove_body_geometry(original["points"], original["faces"], original["placement"],
            row["mesh"], live_local_m=local, live_triangles=faces)
        proofs[source_id] = {"representations": original["selected"],
                             "placement_world_m": original["placement"],
                             "mesh_digest": mesh_digest(row["mesh"])}
        audit[source_id] = {**parity, "temporary_body_mesh": original["mesh_name"],
                            "source_item_offsets": original["offsets"],
                            "exact_alias_indexing": original["alias_audit"],
                            "live_representation_step": active.id()}
    return proofs, audit


def check_native_inventory(model, captured, camera, binding):
    """Reread authored membership, product inventory and qualified camera binding."""
    from adapters.blender_analysis_capture import plain
    from adapters.bonsai_analysis_plane import read_camera_binding
    from adapters.ifc_bonsai import _native_group_records

    if [group.to_dict() for group in _native_group_records(model)] != plain(captured.identity["authored_groups"]):
        raise ValueError("actual native authored group membership changed")
    current = {(entity.id(), entity.GlobalId) for entity in model.by_type("IfcProduct")}
    if current != {(row["step_id"], row["global_id"]) for row in captured.records}:
        raise ValueError("actual native product inventory changed")
    if read_camera_binding(camera, role="geometry_author").to_dict() != binding.to_dict():
        raise ValueError("actual native geometry-author camera binding changed")


def run(args):
    """Keep the actual Blender main thread frozen through an authenticated owned run."""
    code_before = runtime_code_provenance(ROOT)
    # Resolve and validate human-provided intent before importing Blender or
    # opening the IFC. The authority note is recorded text, not an identity token.
    sys.path.insert(0, str(ROOT))
    from scripts.design.group_level.local_trend_intent_preflight import (
        read_intended_domain, require_authority)

    authority = require_authority(args.authority)
    source_ifc = Path(args.source_ifc).resolve()
    pixi_manifest = _validate_manifest(args.pixi_manifest)
    source_bytes = _source_bytes_pin(source_ifc)
    read_intended_domain(args.intended_domain, expected_source=source_bytes)
    if not Path(args.output).is_dir():
        raise ValueError("the launcher must create a new output directory before capture")
    source = _open_pinned_ifc(source_ifc, source_bytes)
    import bpy
    if Path(bpy.app.binary_path).resolve() != BINARY.resolve():
        raise ValueError("only the authorized portable Blender may own this run")
    bpy.ops.preferences.addon_enable(module="bonsai")
    import bonsai.tool as tool
    from bonsai.bim.ifc import IfcStore

    sys.path.insert(0, str(Path(__file__).parent))
    from adapters.blender_analysis_capture import begin_analysis_capture, capture_next_batch, finalize_capture
    from adapters.bonsai_analysis_plane import create_native_drawing, plane_from_camera, read_camera_binding
    from features.group_local_trend_storage import LocalTrendObjectStore

    if bpy.ops.bim.load_project(filepath=str(source_ifc), use_relative_path=False,
            should_start_fresh_session=True, import_without_ifc_data=False) != {"FINISHED"}:
        raise ValueError("actual Bonsai model load failed")
    model = IfcStore.get_file()
    if model is None or Path(IfcStore.path).resolve() != source_ifc:
        raise ValueError("actual Bonsai link differs from authorized source")
    storeys = model.by_type("IfcBuildingStorey")
    if len(storeys) != 1:
        raise ValueError("one actual storey required")
    storey = "ifc-object:" + storeys[0].GlobalId
    original_group_steps = {group.id() for group in model.by_type("IfcGroup")}
    camera = create_native_drawing(storey_ref=storey)
    binding = read_camera_binding(camera, role="geometry_author")
    plane = plane_from_camera(binding, name="Analysis plane")
    added_groups = [group for group in model.by_type("IfcGroup") if group.id() not in original_group_steps]
    camera_entity = tool.Ifc.get_entity(camera)
    if (len(added_groups) != 1 or added_groups[0].ObjectType != "DRAWING"
            or [member.id() for relation in added_groups[0].IsGroupedBy
                for member in relation.RelatedObjects] != [camera_entity.id()]):
        raise ValueError("temporary native drawing introduced unexpected source groups")
    # The drawing annotation supplies a qualified camera, while its temporary
    # DRAWING group is display metadata rather than authored physical grouping.
    # Remove only this freshly created in-memory group so strict comparison to
    # every original native group stays unchanged. No capture facts are filtered.
    drawing_group_step = added_groups[0].id()
    tool.Ifc.run("group.remove_group", group=added_groups[0])
    if {group.id() for group in model.by_type("IfcGroup")} != original_group_steps:
        raise ValueError("original native group inventory changed during camera preparation")
    originals = qualify_and_install(model, tool, bpy)
    job = begin_analysis_capture(bpy_context=bpy.context, scene_token=uuid.uuid4().hex, batch_size=8)
    while job.next_index < len(job.entities) and not job.cancelled:
        capture_next_batch(job, max_seconds=.5)
    captured = finalize_capture(job)
    check_native_inventory(model, captured, camera, binding)
    proofs, audit = live_body_proofs(originals, captured, bpy, tool)
    transaction_id = uuid.uuid4().hex
    payload = {"schema": "actual-local-trend-host-capture/1", "source": source,
               "capture": captured.to_dict(), "analysis_plane": plane.to_dict(),
               "storey_ref": storey, "selected_body": proofs, "body_parity": audit,
               "host_pid": os.getpid(), "transaction_id": transaction_id,
               "native_binary": str(BINARY), "body_policy": "temporary complete direct-source Body installation"}
    payload["temporary_drawing_group_exclusion"] = {
        "step": drawing_group_step, "only_member": camera_entity.GlobalId,
        "method": "removed newly created display-only DRAWING group from temporary native model before capture",
        "original_group_steps_unchanged": True}
    transport = args.output / "live_capture.json"
    # Retain the previous native-to-JSON boundary before enforcing the compact
    # store's exact JSON tree types, including any JSON-compatible carrier values.
    payload = json.loads(json.dumps(payload, ensure_ascii=False, sort_keys=True,
                                   separators=(",", ":"), allow_nan=False))
    LocalTrendObjectStore(args.output).write_pointer(transport, payload)
    transport_sha256 = hashlib.sha256(transport.read_bytes()).hexdigest()
    del payload
    print(json.dumps({"stage": "qualified_capture", "bodies": len(proofs), "transport": str(transport)}), flush=True)
    command = ["pixi", "run", "--as-is", "--manifest-path", str(pixi_manifest),
               "python", "-m", "scripts.design.group_level.group_local_trend_real_worker",
               str(args.output), "--intended-domain", str(args.intended_domain),
               "--authority", authority]
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    # The token travels through a private inherited pipe. A retained transport
    # alone cannot claim this live headless host or instantiate the provider.
    secret = uuid.uuid4().hex
    env["LOCAL_TREND_HOST_TOKEN_SHA256"] = hashlib.sha256(secret.encode()).hexdigest()
    env["LOCAL_TREND_HOST_TRANSACTION"] = transaction_id
    env["LOCAL_TREND_HOST_CAPTURE_SHA256"] = transport_sha256
    with (args.output / "worker_stdout.log").open("w", encoding="utf-8") as stdout, (
            args.output / "worker_stderr.log").open("w", encoding="utf-8") as stderr:
        completed = subprocess.run(command, cwd=ROOT, env=env, input=secret, text=True,
                                   stdout=stdout, stderr=stderr, timeout=7200)
    if completed.returncode:
        raise RuntimeError(f"actual-model worker failed ({completed.returncode}); see worker_stderr.log")
    if source_fingerprint(source_ifc) != source or IfcStore.get_file() is not model or Path(IfcStore.path).resolve() != source_ifc:
        raise ValueError("actual host source changed before final publication acceptance")
    check_native_inventory(model, captured, camera, binding)
    # No event loop, timer or user interaction ran while the main thread waited.
    # Check all actual linked objects, representation IDs and vertex bytes again.
    after, after_audit = live_body_proofs(originals, captured, bpy, tool)
    if after != proofs or after_audit != audit:
        raise ValueError("actual host Body facts changed while worker computed")
    if hashlib.sha256(transport.read_bytes()).hexdigest() != transport_sha256:
        raise ValueError("actual host capture pointer changed before final acceptance")
    # The host and child each bind their own imports; the child receipt is also
    # pinned below so the accepted native transaction retains both identities.
    code_provenance = checked_runtime_code_provenance(code_before)
    write_json(args.output / "host_acceptance.json", {
        "schema": "actual-local-trend-live-host-acceptance/1", "status": "accepted",
        "source": source, "transaction_id": transaction_id, "host_pid": os.getpid(),
        "native_binary": str(BINARY), "body_count": len(proofs),
        "transport_sha256": transport_sha256,
        "worker_receipt_sha256": hashlib.sha256((args.output / "run_receipt.json").read_bytes()).hexdigest(),
        "code_provenance": code_provenance,
        "native_group_membership_product_inventory_camera_rechecked": True,
        "native_body_items_coordinates_placements_rechecked": True,
        "main_thread_guard": "synchronous headless main thread; no event-loop yield during owned child",
        "source_ifc_written": False})


def main():
    """Read only explicit source-independent output, intent and executable arguments."""
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--intended-domain", type=Path, required=True)
    parser.add_argument("--authority", required=True)
    parser.add_argument("--source-ifc", type=Path, required=True)
    parser.add_argument("--pixi-manifest", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    run(args)


if __name__ == "__main__":
    main()
