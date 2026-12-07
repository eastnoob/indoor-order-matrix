"""Owned Pixi child for fresh actual-model reducer and local-trend publication."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import faulthandler
import gc
import hashlib
import json
import os
from pathlib import Path
import sys
from time import monotonic

from shapely.geometry import shape

from adapters.blender_analysis_capture import CanonicalCaptureInput, plain
from adapters.blender_analysis_session import evaluate_domain_request
from adapters.bonsai_confirmed_scope_owner import BonsaiScopeObservation, BonsaiScopeSession
from adapters.bonsai_live import StructuralContext, load_bonsai_capture
from features.scene_contract import AnalysisPlane
from features.geometry_views import _projection_reuse_context
from features.group_local_trend_storage import LocalTrendObjectStore, POINTER_SCHEMA

from .group_local_trend_body_proof import direct_body, prove_body_geometry
from .run_group_local_trend_ifc import (CurrentBonsaiIfcProvider, QualifiedIfcObservation,
    _PinnedMetricSource, _source_pin, run_current_ifc)


def write_json(path, value):
    """Persist strict plain receipts without hiding unsupported transport values."""
    Path(path).write_text(json.dumps(plain(value), ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")


def host_guard(payload, secret):
    """Require the private pipe secret and a still-running authorized native host."""
    import psutil
    if (hashlib.sha256(secret.encode()).hexdigest() != os.environ.get("LOCAL_TREND_HOST_TOKEN_SHA256")
            or payload["transaction_id"] != os.environ.get("LOCAL_TREND_HOST_TRANSACTION")):
        raise ValueError("live host invocation capability is missing")
    host = psutil.Process(payload["host_pid"])
    if (not host.is_running() or Path(host.exe()).resolve() != Path(payload["native_binary"]).resolve()
            or "capture_group_local_trend_real_model.py" not in " ".join(host.cmdline())):
        raise ValueError("actual live headless native host is absent")
    _source_pin(payload["source"]["path"])


def intended_outline(payload):
    """Read spatial intent only; no historical session or confirmation is adopted."""
    if "confirmed_domain" in payload and "outline" in payload["confirmed_domain"]:
        return payload["confirmed_domain"]["outline"]
    if payload.get("scope_polygon"):
        return payload["scope_polygon"]
    if "analysis_domain" in payload and payload["analysis_domain"] and "outline" in payload["analysis_domain"]:
        return payload["analysis_domain"]["outline"]
    if "outline" in payload:
        return payload["outline"]
    if "domain" in payload and payload["domain"]:
        return payload["domain"]["outline"]
    raise ValueError("intended domain has no explicit recorded outline")


def read_intended(path):
    """Resolve the historical outline as geometry evidence, without using its session."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema") == "confirmed-wall-domain/1" and "outline" not in payload["confirmed_domain"]:
        result_path = path.with_name("confirmed_domain_result.json")
        result = json.loads(result_path.read_text(encoding="utf-8"))
        version = payload["selected_candidate_version_id"]
        matches = [candidate for candidate in result["candidates"] if candidate["version_id"] == version]
        if len(matches) != 1 or result["current"]["candidate_version_id"] != version:
            raise ValueError("recorded intended manifest/result geometry is inconsistent")
        return payload, matches[0]["outline"], hashlib.sha256(result_path.read_bytes()).hexdigest()
    return payload, intended_outline(payload), None


def match_intended_candidate(candidates, outline):
    """Match fresh geometry and topology, independent of any saved S-number."""
    intended = shape(outline)
    matches = []
    for candidate in candidates:
        if not candidate.get("outline"):
            continue
        polygon = shape(candidate["outline"])
        if polygon.equals(intended):
            matches.append(candidate)
    if len(matches) != 1:
        raise ValueError(f"known intended region must match exactly one fresh candidate; matches={len(matches)}")
    return matches[0]


def validate_intended_plane(intended, current):
    """Require the recorded intent and fresh drawing to use identical coordinates."""
    recorded = AnalysisPlane.from_dict(intended["analysis_plane"])
    # Camera identities are fresh, but identical polygon coordinates express
    # the same spatial intent only when their full metre frames also agree.
    if recorded.origin != current.origin or recorded.basis != current.basis:
        raise ValueError("recorded intended region and fresh plane geometry differ")
    return {"recorded": recorded.to_dict(), "current": current.to_dict(),
            "origin_and_basis_equal": True, "identity_reused": False}


def fresh_confirmation(prepared, candidate, authority):
    """Bind prior human spatial intent to this observed candidate through the reducer."""
    return {"kind": "confirm", "action_id": "actual-model-revalidated-intent-" + os.urandom(8).hex(),
            "actor": "user-authorized-agent", "time": datetime.now(timezone.utc).isoformat(),
            "reason": authority, "candidate_version_id": candidate["version_id"],
            "expected_candidate_identity": candidate["identity"],
            "expected_session_revision": prepared["session_revision"],
            "expected_source_revision": prepared["provenance"]["source_revision"],
            "expected_plane_identity": prepared["provenance"]["frame_id"],
            "expected_request_identity": prepared["provenance"]["request_id"],
            "acknowledged_conflict_ids": []}


def _read_host_capture(directory):
    """Decode the current compact transport or the historical plain capture."""
    path = Path(directory) / "live_capture.json"
    pin = os.environ.get("LOCAL_TREND_HOST_CAPTURE_SHA256")
    if pin is not None:
        return LocalTrendObjectStore(directory).read_pointer(path, sha256_pin=pin)
    payload = json.loads(path.read_bytes())
    if type(payload) is not dict:
        raise ValueError("invalid actual host capture")
    if payload.get("schema") == POINTER_SCHEMA:
        return LocalTrendObjectStore(directory).read_pointer(path)
    if payload.get("schema") not in (None, "actual-local-trend-host-capture/1"):
        raise ValueError("unknown actual host capture schema")
    return payload


def run(args, *, secret):
    """Prepare a fresh current domain and publish cold/warm actual-model results."""
    payload = _read_host_capture(args.output)
    host_guard(payload, secret)
    intended_bytes = args.intended_domain.read_bytes()
    intended, outline, intended_result_sha256 = read_intended(args.intended_domain)
    if intended.get("source") != payload["source"]:
        # Compare normalized paths because Windows serialization can use either separator.
        source = intended.get("source", {})
        if (source.get("sha256") != payload["source"]["sha256"]
                or source.get("bytes") != payload["source"]["bytes"]
                or Path(source.get("path", "")).resolve() != Path(payload["source"]["path"]).resolve()):
            raise ValueError("recorded spatial intent belongs to a different source")
    captured = CanonicalCaptureInput(**payload["capture"])
    plane = AnalysisPlane.from_dict(payload["analysis_plane"])
    plane_comparison = validate_intended_plane(intended, plane)
    parameters = {"tolerance_mm2": 10., "contact_distance_m": 1e-6, "aperture_area_budget_m2": 1e-6}
    context = StructuralContext.from_plane(plane, b4_parameters=parameters)
    live = load_bonsai_capture(captured, plane=plane)
    prepared = evaluate_domain_request(live.scene, context=context, prior=None, action=None).to_dict()
    write_json(args.output / "domain_prepare.json", prepared)
    candidate = match_intended_candidate(prepared["candidates"], outline)
    action = fresh_confirmation(prepared, candidate, args.authority)
    confirmed = evaluate_domain_request(live.scene, context=context, prior=prepared, action=action).to_dict()
    write_json(args.output / "domain_confirm.json", confirmed)
    if confirmed["current"]["status"] != "active" or confirmed["attempt"]["status"] != "accepted":
        raise ValueError("fresh intended-domain confirmation was refused")
    session = BonsaiScopeSession(confirmed)
    observation = BonsaiScopeObservation(captured, context)
    # CanonicalCaptureInput owns detached immutable fields. The original mutable
    # transport and initial domain scene no longer participate in publication.
    del payload["capture"]
    del live, prepared, confirmed
    gc.collect()

    @contextmanager
    def transaction():
        """Fence both provider publications with the still-blocked actual host."""
        host_guard(payload, secret)
        yield
        host_guard(payload, secret)

    def read_qualified(native):
        """Independently verify complete source triangle geometry in the live transport."""
        host_guard(payload, secret)
        metric = _PinnedMetricSource(native, payload["source"])
        scale = metric._length_scale()
        rows = {row["id"]: row for row in captured.records}
        for source_id, proof in payload["selected_body"].items():
            row = rows[source_id]
            entity = native.by_id(row["step_id"])
            points, faces, selected, _, _ = direct_body(entity, scale)
            if selected != proof["representations"]:
                raise ValueError("actual source Body selection changed")
            prove_body_geometry(points, faces, proof["placement_world_m"], row["mesh"])
        return QualifiedIfcObservation(observation, Path(payload["source"]["path"]), payload["selected_body"])

    provider = CurrentBonsaiIfcProvider(session, transaction, read_qualified)
    summaries = []
    for name, warm in (("cold", False), ("warm", True), ("independent_no_cache", False)):
        print(json.dumps({"stage": name + "_start"}), flush=True)
        started = monotonic()
        # Passive Python stacks identify long geometry/publication stages without
        # adding an alternate computation path or changing any accepted checks.
        faulthandler.dump_traceback_later(300, repeat=True)
        try:
            # Reuse only exact pure projections within this invocation. Current
            # source/scope/Analysis guards still run, and all three phases start
            # with separate empty contexts, including the independent rerun.
            with _projection_reuse_context() as projection_reuse:
                result = run_current_ifc(scene_id="layout_scene:actual-local-trend", output=args.output / name,
                    provider=provider, compact_storage_root=args.output, use_raw_cache=name != "independent_no_cache",
                    require_raw_cache_hit=warm)
                projection_stats = projection_reuse.stats()
            print(json.dumps({"stage": name + "_projection_reuse", **projection_stats}), flush=True)
        finally:
            faulthandler.cancel_dump_traceback_later()
        if result["raw_output"] is None:
            write_json(args.output / (name + "_unavailable.json"), result)
            raise ValueError(f"actual {name} publication unavailable: {result['status']}")
        manifest = json.loads((args.output / name / "manifest.json").read_text(encoding="utf-8"))
        summary = {"name": name, "manifest_sha256": result["manifest_sha256"],
                   "cache_hit": result["cache_hit"], "scope_fingerprint": result["scope"].content_fingerprint,
                   "admitted_groups": list(result["scope"].admitted_group_ids),
                   "output_identity": result["raw_output"].output_identity,
                   "payload_fingerprint": manifest["payload_fingerprint"]}
        summaries.append(summary)
        print(json.dumps(summary), flush=True)
        print(json.dumps({"stage": name + "_complete", "elapsed_seconds": monotonic() - started}), flush=True)
        # Only scalar summary identities are needed by the final parity check.
        # Release this full publication before constructing the next invocation.
        del result
        gc.collect()
    if (summaries[0]["cache_hit"] or not summaries[1]["cache_hit"] or summaries[2]["cache_hit"]
            or len({row["output_identity"] for row in summaries}) != 1
            or len({row["payload_fingerprint"] for row in summaries}) != 1
            or len({row["scope_fingerprint"] for row in summaries}) != 1):
        raise ValueError("cold/warm/no-cache actual publication content differs")
    write_json(args.output / "run_receipt.json", {
        "schema": "actual-local-trend-run/1", "status": "awaiting_host_postcheck",
        "source": payload["source"], "runs": summaries, "domain_candidate": candidate["version_id"],
        "domain_area_m2": shape(candidate["outline"]).area, "domain_parameters": parameters,
        "intent_authority": args.authority, "intended_domain_path": str(args.intended_domain),
        "intended_domain_sha256": hashlib.sha256(intended_bytes).hexdigest(),
        "intended_result_sha256": intended_result_sha256,
        "intended_plane_comparison": plane_comparison,
        "historical_session_adopted": False, "fresh_confirmation_action": action,
        "body_policy": payload["body_policy"], "body_count": len(payload["selected_body"]),
        "transaction_id": payload["transaction_id"]})


def main():
    """Accept only a live owned invocation with a private stdin capability."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--intended-domain", type=Path, required=True)
    parser.add_argument("--authority", required=True)
    args = parser.parse_args()
    run(args, secret=sys.stdin.read())


if __name__ == "__main__":
    main()
