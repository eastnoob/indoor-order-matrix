"""Prepare a current read-only IFC owner using the corrected, source-bound wall intent."""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import uuid
from dataclasses import replace

ROOT = Path(__file__).resolve().parents[3]
if __name__ == "__main__" and "--" in sys.argv:
    # Direct portable Blender execution needs both project and native helper imports.
    sys.path[:0] = [str(ROOT), str(Path(__file__).parent)]

from scripts.design.group_level.capture_group_local_trend_real_model import (
    BINARY, live_body_proofs, qualify_and_install, write_json,
)
from scripts.design.group_level.local_trend_intent_preflight import (
    read_intended_domain, require_authority,
)


def _pin(path):
    """Bind a file to its actual absolute path, size and bytes."""
    path = Path(path).resolve()
    with path.open("rb") as stream:
        return {"path": str(path), "bytes": path.stat().st_size,
                "sha256": hashlib.file_digest(stream, "sha256").hexdigest()}


def _sampling(bounds, spacing):
    """Cover the domain's complete local extent including the final partial cells."""
    from features.analysis_requests import GridSampling

    if (type(spacing) not in (int, float) or not math.isfinite(spacing) or spacing <= 0):
        raise ValueError("spacing_m must be positive and finite")
    x, y, right, top = bounds
    return GridSampling((x, y), spacing, math.ceil((top - y) / spacing),
                        math.ceil((right - x) / spacing))


def _capture_in_blender(source_ifc, output, transaction):
    """Observe every linked product before authoring a transient camera in memory."""
    import bpy
    if Path(bpy.app.binary_path).resolve() != BINARY.resolve():
        raise RuntimeError("the project portable Blender is required")
    bpy.ops.preferences.addon_enable(module="bonsai")
    import bonsai.tool as tool
    from bonsai.bim.ifc import IfcStore
    from adapters.blender_analysis_capture import (
        begin_analysis_capture, capture_next_batch, finalize_capture,
    )
    from adapters.bonsai_analysis_plane import (
        create_native_drawing, plane_from_camera, read_camera_binding,
    )

    source = _pin(source_ifc)
    if bpy.ops.bim.load_project(filepath=str(source_ifc), use_relative_path=False,
            should_start_fresh_session=True, import_without_ifc_data=False) != {"FINISHED"}:
        raise ValueError("Bonsai model load failed")
    model = IfcStore.get_file()
    if model is None or Path(IfcStore.path).resolve() != source_ifc:
        raise ValueError("Bonsai link differs from the requested IFC")
    storey, = model.by_type("IfcBuildingStorey")
    originals = qualify_and_install(model, tool, bpy)
    job = begin_analysis_capture(bpy_context=bpy.context, scene_token=transaction, batch_size=8)
    while job.next_index < len(job.entities) and not job.cancelled:
        capture_next_batch(job, max_seconds=.5)
    captured = finalize_capture(job)
    _, audit = live_body_proofs(originals, captured, bpy, tool)
    # Capture before creating the drawing so the camera and its display group
    # never become products in the independent, file-backed model inventory.
    camera = create_native_drawing(storey_ref="ifc-object:" + storey.GlobalId)
    plane = plane_from_camera(read_camera_binding(camera, role="geometry_author"), name="Analysis plane")
    if source != _pin(source_ifc):
        raise ValueError("source changed during the native capture")
    transport = output / "capture.json"
    write_json(transport, captured.to_dict())
    write_json(output / "capture_receipt.json", {
        "transaction": transaction, "source": source, "capture": _pin(transport),
        "binary": str(BINARY), "version": bpy.app.version_string, "body_parity": audit,
        "camera_plane": plane.to_dict(), "camera_created_after_capture": True,
    })


def _capture(source, output):
    """Start a fresh native process and accept only its own complete capture."""
    transaction = uuid.uuid4().hex
    output.mkdir(parents=True)
    portable = BINARY.parents[2]
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1",
           "BLENDER_USER_EXTENSIONS": str(portable / "Data/user_extensions"),
           "BLENDER_SYSTEM_EXTENSIONS": str(BINARY.parent / "5.2/extensions")}
    command = [str(BINARY), "-b", "--python-exit-code", "1", "--python", str(Path(__file__).resolve()),
               "--", source["path"], str(output), transaction]
    with (output / "blender.log").open("wb") as log:
        subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                       timeout=3600, check=True)
    receipt = json.loads((output / "capture_receipt.json").read_bytes())
    if (receipt["transaction"] != transaction or receipt["source"] != source
            or receipt["capture"] != _pin(output / "capture.json")):
        raise ValueError("native source, transaction or capture changed")
    return receipt


def _current_capture(source, receipt_path, receipt_sha):
    """Reopen the complete IFC and compare it with the independently pinned capture."""
    data = receipt_path.read_bytes()
    if hashlib.sha256(data).hexdigest() != receipt_sha:
        raise ValueError("native capture receipt digest differs")
    receipt = json.loads(data)
    if receipt["source"] != source or Path(receipt["binary"]).resolve() != BINARY.resolve():
        raise ValueError("capture belongs to a different source or runtime")
    capture_path = receipt_path.with_name("capture.json")
    # Hash and decode the same bytes so a file replacement during the native
    # model read cannot switch the captured geometry behind the receipt.
    capture_bytes = capture_path.read_bytes()
    if receipt["capture"] != {"path": str(capture_path), "bytes": len(capture_bytes),
                              "sha256": hashlib.sha256(capture_bytes).hexdigest()}:
        raise ValueError("native capture bytes differ from the pinned receipt")
    import ifcopenshell
    from adapters.blender_analysis_capture import CanonicalCaptureInput
    from adapters.bonsai_confirmed_scope_owner import ifc_model_digest
    from adapters.ifc_bonsai import _native_group_records, capture_native_grid_facts, GRID_CAPTURE_FIELDS

    model = ifcopenshell.open(source["path"])
    model_sha = ifc_model_digest(model)
    if _pin(source["path"]) != source:
        raise ValueError("source changed while opening the IFC")
    payload = json.loads(capture_bytes)
    del capture_bytes
    identity = payload["identity"]
    projects = model.by_type("IfcProject")
    inventory = {(item.id(), item.GlobalId, item.is_a()) for item in model.by_type("IfcProduct")}
    records = {(row["step_id"], row["global_id"], row["ifc_class"]) for row in payload["records"]}
    if (not payload["capture_complete"] or payload["observation"]["scene_token"] != receipt["transaction"]
            or identity["external_dependencies"]["linked_ifc"] != source["sha256"]
            or len(projects) != 1 or identity["project_global_id"] != projects[0].GlobalId
            or identity["schema"] != model.schema or inventory != records
            or identity["authored_groups"] != [g.to_dict() for g in _native_group_records(model)]):
        raise ValueError("live product or group inventory does not match the current IFC")
    current_grids = capture_native_grid_facts(model)
    if any(identity.get(name) != current_grids[name] for name in GRID_CAPTURE_FIELDS):
        raise ValueError("native Grid inventory does not match the current IFC; recapture required")
    # This digest belongs to the independently reopened file handle. The linked
    # IFC hash above ties it to the same immutable file read by portable Blender.
    identity["isovist_model_sha256"] = model_sha
    return model, CanonicalCaptureInput(**payload), receipt


def _observed_floor(model, capture, scene, slab_id, authority):
    """Bind one selected slab's measured top and support decision to this capture."""
    from adapters.blender_analysis_capture import digest
    from adapters.blender_analysis_session import _support_binding_from_source
    from adapters.bonsai_space_authoring import resolve_slab_datum, validate_captured_slab_datum

    if slab_id is None:
        return None, None
    row, = (item for item in capture.records if item["global_id"] == slab_id)
    datum = resolve_slab_datum(model, row["id"], mesh=row["mesh"])
    validate_captured_slab_datum(scene, datum)
    if authority is None:
        return datum, None
    selection = {"authority": require_authority(authority), "datum": datum,
                 "source": capture.identity["external_dependencies"]["linked_ifc"]}
    support = _support_binding_from_source(scene, source_id=slab_id,
        storey_ref=datum["storey_ref"], confirmation_id="isovist-support:" + digest(selection))
    return datum, support


def _confirm(scene, context, outline, authority, output):
    """Recompute candidates and apply the reducer to exactly one matching polygon."""
    from adapters.blender_analysis_session import evaluate_domain_request
    from scripts.design.group_level.group_local_trend_real_worker import (
        fresh_confirmation, match_intended_candidate,
    )

    prepared = evaluate_domain_request(scene, context=context, prior=None, action=None).to_dict()
    write_json(output / "domain_prepare.json", prepared)
    candidate = match_intended_candidate(prepared["candidates"], outline)
    action = fresh_confirmation(prepared, candidate, authority)
    confirmed = evaluate_domain_request(scene, context=context, prior=prepared, action=action).to_dict()
    write_json(output / "domain_confirm.json", confirmed)
    if (confirmed["current"]["status"] != "active" or confirmed["attempt"]["status"] != "accepted"
            or confirmed["current"]["candidate_version_id"] != candidate["version_id"]):
        raise ValueError("fresh intended-domain confirmation was refused")
    return confirmed


def prepare_native_owner(*, source_ifc, intended_domain, output, spacing_m, authority,
                         eye_height_m=1.5, coverage=None, support_slab_id=None,
                         support_authority=None, capture_receipt=None, capture_sha256=None):
    """Prepare current owner and audit receipt from a verified file and a fresh reducer.

    A caller can share a pinned Body capture across invocations on the identical
    IFC. Confirmation, product inventory and the floor binding are always rebuilt.
    """
    from shapely.geometry import shape
    from adapters.bonsai_confirmed_scope_owner import (
        BonsaiConfirmedScopeOwner, BonsaiScopeObservation, BonsaiScopeSession, IFCIsovistSource,
    )
    from adapters.bonsai_live import StructuralContext, load_bonsai_capture
    from features.scene_contract import AnalysisPlane
    from scripts.design.group_level.group_local_trend_real_worker import validate_intended_plane

    source = _pin(source_ifc)
    intent = _pin(intended_domain)
    manifest, outline, result_sha = read_intended_domain(Path(intent["path"]), expected_source=source)
    if not result_sha or manifest.get("schema") != "confirmed-wall-domain/1":
        raise ValueError("an accepted confirmed wall-domain manifest and its result are required")
    authority = require_authority(authority)
    if support_authority is not None:
        require_authority(support_authority)
        if not support_slab_id:
            raise ValueError("support exclusion requires an exact selected slab")
    if (capture_receipt is None) != (capture_sha256 is None):
        raise ValueError("native capture reuse requires the receipt path and its SHA256")
    domain = shape(outline)
    sampling = _sampling(domain.bounds, spacing_m)
    output = Path(output).resolve()
    output.mkdir(parents=True)
    if capture_receipt is None:
        _capture(source, output / "native")
        capture_receipt = output / "native/capture_receipt.json"
        capture_sha256 = _pin(capture_receipt)["sha256"]
    path = Path(capture_receipt).resolve()
    model, capture, native = _current_capture(source, path, capture_sha256)
    camera = AnalysisPlane.from_dict(native["camera_plane"])
    comparison = validate_intended_plane(manifest, camera)
    context = StructuralContext.from_plane(camera, b4_parameters=manifest["parameters"])
    # The camera authors XY, while B4's actual structural datum supplies the
    # analysis origin used by the owner, free cells and the signed floor offset.
    plane = context.analysis_plane
    live = load_bonsai_capture(capture, plane=plane)
    datum, support = _observed_floor(model, capture, live.scene, support_slab_id, support_authority)
    floor = None if datum is None else datum["datum_z_m"] - plane.origin[2]
    confirmed = _confirm(live.scene, context, outline, authority, output)
    observation = BonsaiScopeObservation(capture, context, isovist=IFCIsovistSource(
        model=model, sampling=sampling, floor_offset_m=floor, eye_height_m=eye_height_m,
        coverage=coverage, support_binding=support))
    result_path = Path(intent["path"]).with_name("confirmed_domain_result.json")

    def capture_current():
        """Refuse drift of the underlying file or intent on every owner transaction."""
        if (_pin(source["path"]) != source or _pin(intent["path"]) != intent
                or _pin(result_path)["sha256"] != result_sha):
            raise ValueError("current source or selected spatial intent changed")
        return observation

    capture_current()
    owner = BonsaiConfirmedScopeOwner(capture_current=capture_current, session=BonsaiScopeSession(confirmed))
    receipt = {"source": source, "intent": intent, "intent_result_sha256": result_sha,
               "capture_receipt": str(path), "capture_sha256": capture_sha256,
               "capture_transaction": native["transaction"], "camera_check": comparison,
               "analysis_plane": plane.to_dict(), "sampling": sampling.to_dict(),
               "domain_area_m2": domain.area, "domain_bounds": list(domain.bounds),
               "domain_parameters": manifest["parameters"], "intent_authority": authority,
               "current": confirmed["current"], "confirmation_binding": confirmed["confirmation_binding"],
               "floor_datum": datum, "floor_offset_m": floor, "eye_height_m": eye_height_m,
               "support_authority": support_authority, "support": vars(support) if support else None,
               "source_ifc_written": False}
    write_json(output / "owner_receipt.json", receipt)
    return owner, receipt


def owner_for_sampling(owner, *, spacing_m, eye_height_m=1.5, coverage=None):
    """Reuse this immutable capture with a new query under the same session guard."""
    from shapely.geometry import shape
    from adapters.bonsai_confirmed_scope_owner import BonsaiConfirmedScopeOwner

    _, domain, _ = owner.session.snapshot()
    candidate, = (item for item in domain["candidates"]
                  if item["version_id"] == domain["current"]["candidate_version_id"])
    sampling = _sampling(shape(candidate["outline"]).bounds, spacing_m)

    def capture_current():
        """Recheck the original source before changing only the requested settings."""
        current = owner.capture_current()
        updated = replace(current.isovist, sampling=sampling, eye_height_m=eye_height_m,
                          coverage=current.isovist.coverage if coverage is None else coverage)
        return replace(current, isovist=updated)

    return BonsaiConfirmedScopeOwner(capture_current=capture_current, session=owner.session)


if __name__ == "__main__" and "--" in sys.argv:
    source_arg, output_arg, token = sys.argv[sys.argv.index("--") + 1:]
    _capture_in_blender(Path(source_arg), Path(output_arg), token)
