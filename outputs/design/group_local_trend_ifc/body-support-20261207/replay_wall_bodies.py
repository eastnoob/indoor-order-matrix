"""Recompute wall support from selected retained complete Body meshes.

This bounded tool does not acquire a current domain, read the complete saved
publication, launch Blender or modify an immutable run. Its scope is retained
Body geometry plus the already authenticated original numerical group facts.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import file_digest, sha256
import json
from itertools import combinations
from math import cos, hypot, isclose, isfinite, radians, sin, sqrt
from pathlib import Path
from statistics import median
import sys
from time import perf_counter
import zlib

import numpy as np
from shapely.geometry import MultiPoint, shape, mapping
from shapely.ops import unary_union
from scipy.integrate import quad


OUTPUT = Path(__file__).resolve().parent
W = OUTPUT.parents[3]
P = W / ".superpowers/sdd/2026-12-02-group-local-trend-adaptation-implementation"
SOURCE = W / "outputs/design/group_local_trend_ifc/real-model-20261204/live-run-07"
CHECKPOINT = P / "task-12-validated-inputs.json"
SOURCE_PIN = "ef342fca81e0a1973d5b661ebb0c7680c1bbfc24d70591a833e6c3b8d3b38b60"
REPLACE_CANDIDATE_RESULTS = False
sys.path.insert(0, str(W))

from adapters.ifc_local_trend_geometry import prepare_wall_support_roster
from features.confirmed_analysis_scope import ConfirmedAnalysisScope, GroupScopeAdmission
from features.group_local_trend_adaptation import calculate_local_trend_adaptation
from features.group_local_trend_inputs import GroupLocalTrendFact
from features.group_local_trend_storage import LocalTrendObjectStore
from features.scene_contract import AnalysisDomain


def digest(path):
    """Identify exact existing bytes with a bounded stream."""
    with Path(path).open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def encoded(value):
    """Encode finite compact JSON without copying geometry into logs."""
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


def write_once(name, value):
    """Keep results immutable unless the root authorizes a final candidate refresh."""
    target, payload = OUTPUT / name, encoded(value)
    if target.exists():
        if target.read_bytes() != payload:
            if not REPLACE_CANDIDATE_RESULTS:
                raise FileExistsError(target)
            target.write_bytes(payload)
    else:
        target.write_bytes(payload)
    return {"path": str(target), "bytes": len(payload), "sha256": sha256(payload).hexdigest()}


def stage(name, **fields):
    """Report compact progress rather than printing mesh coordinates."""
    print(json.dumps({"stage": name, **fields}, ensure_ascii=False), flush=True)


def selected_bodies(checkpoint):
    """Authenticate a capture skeleton and expand eleven small mesh children only."""
    if digest(SOURCE / "cold/manifest.json") != SOURCE_PIN:
        raise ValueError("immutable saved manifest differs")
    if checkpoint["source_manifest_sha256"] != SOURCE_PIN:
        raise ValueError("checkpoint is not bound to the retained saved manifest")
    prior_audit = json.loads((W / "outputs/design/group_local_trend_ifc/model-wall-audit-20261205/retained-wall-bodies.json").read_bytes())
    pointer = SOURCE / "live_capture.json"
    if digest(pointer) != prior_audit["capture_pointer_sha256"]:
        raise ValueError("capture pointer differs from the independently recorded inspection")
    descriptor = json.loads(pointer.read_bytes())["document"]
    payload = (SOURCE / "objects" / (descriptor["stored_sha256"] + ".zlib")).read_bytes()
    if len(payload) != descriptor["stored_bytes"] or sha256(payload).hexdigest() != descriptor["stored_sha256"]:
        raise ValueError("capture stored root differs")
    inflater = zlib.decompressobj()
    data = inflater.decompress(payload, descriptor["object_bytes"] + 1)
    if (len(data) != descriptor["object_bytes"] or not inflater.eof
            or inflater.unused_data or inflater.unconsumed_tail):
        raise ValueError("capture decompression identity differs")
    envelope = json.loads(data)
    if envelope["schema"] != "local-trend-json-object/1":
        raise ValueError("capture object schema differs")
    root, store = envelope["value"], LocalTrendObjectStore(SOURCE)
    if root["source"] != prior_audit["capture_source"]:
        raise ValueError("retained source identity differs from prior direct model audit")
    expected = {row["wall_id"]: row for row in checkpoint["walls"]}
    capture_plane = root["analysis_plane"]
    plane = next(iter(expected.values()))["coverage"]["analysis_plane"]
    if any(capture_plane[key] != plane[key] for key in ("basis", "identity", "revision")):
        raise ValueError("capture camera orientation/identity differs from retained B4 datum")
    basis, origin = np.asarray(plane["basis"]), np.asarray(plane["origin"])
    records, expanded = [], 0
    for index, raw in enumerate(root["capture"]["records"]):
        identity = raw.get("id")
        if identity not in expected:
            continue
        mesh = dict(raw["mesh"])
        for reference in envelope["refs"]:
            path = reference["path"]
            if path[:4] == ["capture", "records", index, "mesh"]:
                if len(path) != 5:
                    raise ValueError("unexpected nested mesh reference")
                mesh[path[4]] = store.read_document(reference["object"])
                expanded += 1
        if mesh["units"] != "m" or mesh["transform_applied"] is not True:
            raise ValueError("retained mesh does not have the verified common metric frame")
        if expected[identity]["coverage"]["analysis_plane"] != plane:
            raise ValueError("wall and capture analysis frame disagree")
        points = tuple(tuple(float(value) for value in basis @ (np.asarray(point) - origin))
                       for point in mesh["vertices"])
        faces = tuple(tuple(face) for face in mesh["triangles"])
        # Triangle projections preserve every real full-height gap. A global
        # convex hull would silently join distinct parts of one authored wall.
        projections = [MultiPoint([points[vertex][:2] for vertex in face]).convex_hull for face in faces]
        footprint = unary_union([polygon for polygon in projections if polygon.area > 0])
        body_ref = identity + ":whole-height-body"
        records.append({"wall_id": identity, "analysis_plane": plane,
                        "source_refs": [identity, *expected[identity]["source_refs"]],
                        "coverage": {"scope_content_fingerprint": checkpoint["scope"]["content_fingerprint"],
                                     "body_replay_source": "complete_retained_body_without_b4_cut"},
                        "cut_status": "not_a_source_of_selected_contour",
                        "body_projection": {"source_ref": body_ref, "geometry": mapping(footprint)},
                        "mesh": {"vertices": points, "faces": faces, "units": "m",
                                 "source_ref": identity + ":body-mesh",
                                 "body_projection_ref": body_ref, "analysis_plane": plane}})
    if {record["wall_id"] for record in records} != set(expected):
        raise ValueError("selected complete Body roster differs")
    receipt = {"capture_pointer_sha256": digest(pointer), "capture_root_stored_sha256": descriptor["stored_sha256"],
               "checkpoint_sha256": digest(CHECKPOINT), "source_manifest_sha256": SOURCE_PIN,
               "selected_mesh_children_expanded": expanded, "source": root["source"], "plane": plane,
               "capture_camera_plane": capture_plane,
               "frame_policy": "World metric mesh transformed into retained B4 datum, not camera-plane elevation",
               "fresh_native_capture": False, "domain_revalidated": False,
               "whole_capture_logical_hash_recomputed": False,
               "physical_section_policy": "No B4 cut reconstructed; complete retained Body only",
               "authored_axis_policy": "Prior direct IFC audit found no native Axis on all eleven original walls"}
    return tuple(records), receipt


def wall_summary(walls, prior):
    """Expose source availability and actual produced factors separately."""
    baseline = {item["wall_id"]: item for item in prior}
    return [{"wall_id": wall.wall_id, "scope_status": wall.coverage["scope_status"],
             "old_scope_status": baseline[wall.wall_id]["coverage"]["scope_status"],
             "direction_kinds": [item.kind for item in wall.carriers],
             "status": wall.status, "support_status": wall.coverage["support_status"],
             "height_m": wall.height_m, "support_length_m": wall.supported_length_m,
             "envelope_length_m": wall.envelope_length_m, "occupancy": wall.support_coverage,
             "intervals": [{"start": item.start, "end": item.end} for item in wall.support_intervals],
             "failures": [dict(item) for item in wall.failures]} for wall in walls]


def numeric_scope(record):
    """Restore retained mathematical bindings without fabricating a current owner."""
    # The pure kernel reads these audited mathematical facts only. No scene
    # is loaded or promoted to a fresh domain/session authorization.
    return ConfirmedAnalysisScope(
        None, None, AnalysisDomain.from_dict(record["domain"]), (), record["polygon"],
        tuple(record["admitted_group_ids"]),
        tuple(GroupScopeAdmission(**item) for item in record["admissions"]),
        record["binding"], record["session_state"], record["content_fingerprint"],
        record["complete"], record["status"])


def audit_result(result, walls, records, checkpoint):
    """Require actual positive budgets and independently rederive straight-wall geometry."""
    expected = {row["wall_id"] for row in checkpoint["walls"] if row["coverage"]["scope_status"] == "admitted"}
    admitted = {wall.wall_id for wall in walls if wall.coverage["scope_status"] == "admitted"}
    if admitted != expected:
        raise AssertionError({"admission_changed": sorted(admitted.symmetric_difference(expected))})
    by_record = {record["wall_id"]: record for record in records}
    domain, geometry_checks = shape(checkpoint["scope"]["polygon"]), []
    for wall in walls:
        if wall.wall_id not in admitted:
            continue
        if wall.coverage["support_status"] != "computed" or wall.height_m is None:
            raise AssertionError({"incomplete_admitted_wall": wall.wall_id})
        record = by_record[wall.wall_id]
        vertices = record["mesh"]["vertices"]
        full_height = max(point[2] for point in vertices) - min(point[2] for point in vertices)
        if not isclose(wall.height_m, full_height, rel_tol=0, abs_tol=1e-8):
            raise AssertionError({"height_does_not_match_this_uniform_height_source": wall.wall_id})
        carrier, = wall.carriers
        tangent = [(carrier.end[axis] - carrier.start[axis]) / carrier.length for axis in (0, 1)]
        body = shape(record["body_projection"]["geometry"])
        contact = body.intersection(domain)
        intervals = []

        def append_component(part):
            """Project actual connected positive contacts without any axial-solid gate."""
            if part.is_empty:
                return
            if part.geom_type == "Polygon":
                coordinates = part.exterior.coords
            elif part.geom_type == "LineString" and part.length > 0:
                coordinates = part.coords
            else:
                for child in getattr(part, "geoms", ()):
                    append_component(child)
                return
            values = [sum((coordinate[axis] - carrier.start[axis]) * tangent[axis] for axis in (0, 1))
                      for coordinate in coordinates]
            left, right = max(0., min(values)), min(carrier.length, max(values))
            if right > left:
                intervals.append((left, right))

        append_component(contact)
        union = []
        for left, right in sorted(intervals):
            if union and left <= union[-1][1]:
                union[-1] = (union[-1][0], max(union[-1][1], right))
            else:
                union.append((left, right))
        length = sum(right - left for left, right in union)
        envelope = union[-1][1] - union[0][0]
        if not isclose(wall.supported_length_m, length, rel_tol=0, abs_tol=1e-9):
            raise AssertionError({"projected_body_union_length_mismatch": wall.wall_id,
                                  "expected": length, "actual": wall.supported_length_m})
        if not isclose(wall.support_coverage, length / envelope, rel_tol=0, abs_tol=1e-9):
            raise AssertionError({"body_occupancy_mismatch": wall.wall_id})
        geometry_checks.append({"wall_id": wall.wall_id, "independent_intervals": union,
                                "length_m": length, "occupancy": length / envelope,
                                "height_m": full_height,
                                "produced_height_error_m": wall.height_m - full_height, "passes": True})
    rows = result["group_walls"]
    expected_pairs = {(group["group_id"], identity) for group in checkpoint["groups"] for identity in admitted}
    actual_pairs = {(row["group_id"], row["wall_id"]) for row in rows
                    if row["budget"]["value"] is not None and row["budget"]["value"] > 0
                    and row["contribution"]["denominator"]["value"] is not None
                    and row["contribution"]["denominator"]["value"] > 0}
    if actual_pairs != expected_pairs or len(rows) != len(expected_pairs):
        raise AssertionError({"positive_weighted_pairs": len(actual_pairs), "expected_pairs": len(expected_pairs)})
    return {"schema": "body-support-independent-check/1", "status": "pass",
            "admitted_walls": len(admitted), "positive_group_wall_pairs": len(actual_pairs),
            "independent_geometry_checks": geometry_checks,
            "height_absolute_validation_tolerance_m": 1e-8,
            "length_absolute_validation_tolerance_m": 1e-9,
            "occupancy_absolute_validation_tolerance": 1e-9,
            "three_excluded_walls_stay_excluded": len(walls) - len(admitted) == 3}


def independent_arithmetic(result, walls, checkpoint):
    """Recheck scale, budgets, integrals and all scores with separate binary64 math."""
    groups = {group["group_id"]: group for group in checkpoint["groups"]}
    walls = {wall.wall_id: wall for wall in walls if wall.coverage["scope_status"] == "admitted"}
    heights = [group["mean_own_height_m"] for group in groups.values()] + [wall.height_m for wall in walls.values()]
    lengths = [group["occupied_length_m"] for group in groups.values()] + [wall.supported_length_m for wall in walls.values()]
    h0, u0 = median(heights), median(lengths)
    checks, maximum_error = 0, 0.

    def require_close(actual, expected, label, tolerance=1e-7):
        """Compare independent approximations under an explicitly reported check tolerance."""
        nonlocal checks, maximum_error
        if not isclose(actual, expected, rel_tol=tolerance, abs_tol=tolerance):
            raise AssertionError({"independent_arithmetic_mismatch": label, "published": actual, "independent": expected})
        checks += 1
        maximum_error = max(maximum_error, abs(actual - expected))

    require_close(result["height_scale"]["value"], h0, "height median")
    require_close(result["length_scale"]["value"], u0, "length median")
    pair_distances = sorted(hypot(groups[first]["union_centroid"][0] - groups[last]["union_centroid"][0],
                                  groups[first]["union_centroid"][1] - groups[last]["union_centroid"][1])
                            for first, last in combinations(groups, 2))
    wall_geometry = {}
    for identity, wall in walls.items():
        carrier, = wall.carriers
        tangent = tuple((carrier.end[axis] - carrier.start[axis]) / carrier.length for axis in (0, 1))
        wall_geometry[identity] = (carrier.start, tangent, tuple((item.start, item.end) for item in wall.support_intervals),
                                   wall.supported_length_m)
    relations = []
    for group in groups.values():
        x, y = group["union_centroid"]
        for identity, (origin, tangent, intervals, length) in wall_geometry.items():
            dx, dy = x - origin[0], y - origin[1]
            along, across = dx * tangent[0] + dy * tangent[1], dx * -tangent[1] + dy * tangent[0]
            relations.append((along, across, intervals, length))

    def cdf(distance):
        """Sum one group-pair Dirac and one normalized interval law per original wall pair."""
        mass = sum(value <= distance for value in pair_distances)
        for along, across, intervals, length in relations:
            if abs(across) > distance:
                continue
            half = sqrt(max(0., distance * distance - across * across))
            mass += sum(max(0., min(right, along + half) - max(left, along - half))
                        for left, right in intervals) / length
        return mass

    target = (len(pair_distances) + len(relations)) / 2
    lower, upper = 0., max(pair_distances) * 2
    while cdf(upper) < target:
        upper *= 2
    for _ in range(100):
        middle = (lower + upper) / 2
        if cdf(middle) >= target:
            upper = middle
        else:
            lower = middle
    distance_scale = upper
    require_close(result["distance_scale"]["value"], distance_scale, "source-pair probability median")
    group_budgets = {identity: ((group["mean_own_height_m"] / h0) * (group["occupied_length_m"] / u0)
                                * group["axis_projection_coverage"]) ** .25 for identity, group in groups.items()}
    wall_budgets = {identity: ((wall.height_m / h0) * (wall.supported_length_m / u0)
                               * wall.support_coverage) ** .25 for identity, wall in walls.items()}
    numerators = {identity: {stream: {mode: 0. for mode in ("A", "B")}
                            for stream in ("group", "wall", "core")} for identity in groups}
    denominators = {identity: {stream: 0. for stream in ("group", "wall", "core")} for identity in groups}

    def align(first, last):
        """Evaluate the accepted unsigned A/B definitions without production helpers."""
        z = min(1., max(0., (first[0] * last[0] + first[1] * last[1]) ** 2))
        return {"A": z, "B": (2 * z - 1) ** 2}

    axes = {identity: (cos(radians(group["overall_group_axis"]["angle"])),
                       sin(radians(group["overall_group_axis"]["angle"]))) for identity, group in groups.items()}
    for target_id, group in groups.items():
        x, y = group["union_centroid"]
        for source_id, source in groups.items():
            if source_id == target_id:
                continue
            distance = hypot(x - source["union_centroid"][0], y - source["union_centroid"][1])
            influence = group_budgets[source_id] * (distance_scale / (distance_scale + distance)) ** .25
            alignment = align(axes[target_id], axes[source_id])
            denominators[target_id]["group"] += influence
            denominators[target_id]["core"] += 1
            for mode in alignment:
                numerators[target_id]["group"][mode] += influence * alignment[mode]
                numerators[target_id]["core"][mode] += alignment[mode]
    wall_rows = {(row["group_id"], row["wall_id"]): row for row in result["group_walls"]}
    for target_id, group in groups.items():
        x, y = group["union_centroid"]
        for source_id, (origin, tangent, intervals, length) in wall_geometry.items():
            dx, dy = x - origin[0], y - origin[1]
            along, across = dx * tangent[0] + dy * tangent[1], dx * -tangent[1] + dy * tangent[0]

            def integrand(station):
                """Evaluate the continuous fourth-root proximity law at one physical station."""
                distance = hypot(station - along, across)
                return (distance_scale / (distance_scale + distance)) ** .25

            integral = sum(quad(integrand, left, right, epsabs=1e-10, epsrel=1e-10)[0]
                           for left, right in intervals)
            influence = wall_budgets[source_id] * integral / length
            row = wall_rows[target_id, source_id]
            require_close(row["budget"]["value"], wall_budgets[source_id], "wall budget")
            require_close(row["contribution"]["denominator"]["value"], influence, "wall distance integral")
            alignment = align(axes[target_id], tangent)
            denominators[target_id]["wall"] += influence
            denominators[target_id]["core"] += 1
            for mode in alignment:
                require_close(row["contribution"]["numerators"][mode]["value"], influence * alignment[mode], "wall numerator " + mode)
                numerators[target_id]["wall"][mode] += influence * alignment[mode]
                numerators[target_id]["core"][mode] += alignment[mode]
    scene = {stream: {mode: 0. for mode in ("A", "B")} for stream in ("group", "wall", "combined", "core")}
    for node in result["nodes"]:
        identity = node["group_id"]
        for stream in scene:
            den = (denominators[identity]["group"] + denominators[identity]["wall"]
                   if stream == "combined" else denominators[identity][stream])
            for mode in ("A", "B"):
                num = (numerators[identity]["group"][mode] + numerators[identity]["wall"][mode]
                       if stream == "combined" else numerators[identity][stream][mode])
                score = num / den
                require_close(node[stream][mode]["value"], score, "node " + stream + mode)
                scene[stream][mode] += score / len(groups)
    for stream in scene:
        for mode in ("A", "B"):
            require_close(result["scene"][stream][mode]["value"], scene[stream][mode], "scene " + stream + mode)
    return {"status": "pass", "checks": checks, "absolute_and_relative_tolerance": 1e-7,
            "largest_absolute_difference": maximum_error, "independent_distance_scale_m": distance_scale,
            "method": "Independent binary64 median/CDF, SciPy quadrature, source budgets and direct node aggregation",
            "scope": "Arithmetic cross-check; does not replace the production interval certificate"}


def numerical_artifact_inventory():
    """Bind only stable numerical dependencies and outputs, excluding later render/review work."""
    names = ("corrected-wall-summary.json", "corrected-wall-facts.json", "numerical-result.json",
             "independent-check.json", "replay_wall_bodies.py")
    # Renderers and review notes are finalized independently after scoring. Their
    # later edits must not invalidate an otherwise unchanged numerical receipt.
    return {name: {"bytes": (OUTPUT / name).stat().st_size, "sha256": digest(OUTPUT / name)}
            for name in sorted(names)}


def main():
    """Prepare a bounded diagnosis, then optionally perform one actual current-kernel call."""
    global REPLACE_CANDIDATE_RESULTS
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", action="store_true", help="Run scoring only after the parent freezes the candidate")
    parser.add_argument("--replace-candidate-results", action="store_true",
                        help="Replace only this task-owned result after explicit root authorization")
    args = parser.parse_args()
    REPLACE_CANDIDATE_RESULTS = args.replace_candidate_results
    started = perf_counter()
    checkpoint = json.loads(CHECKPOINT.read_bytes())
    records, extraction = selected_bodies(checkpoint)
    stage("selected_body_inputs_ready", walls=len(records))
    domain = checkpoint["scope"]["polygon"]
    walls = prepare_wall_support_roster(records, domain=domain, domain_ref=checkpoint["scope"]["domain"]["id"])
    summary = wall_summary(walls, checkpoint["walls"])
    code = {name: digest(W / name) for name in ("adapters/ifc_local_trend_geometry.py",
                                              "adapters/ifc_wall_direction.py",
                                              "features/group_local_trend_adaptation.py")}
    diagnostic = {"schema": "retained-complete-body-wall-replay/1", "extraction": extraction,
                  "code_sha256": code, "walls": summary, "kernel_called": args.run}
    prefix = "corrected" if args.run else "before"
    write_once(prefix + "-wall-summary.json", diagnostic)
    for row in summary:
        stage("wall", **{key: row[key] for key in ("wall_id", "scope_status", "support_status",
                                                 "height_m", "support_length_m", "occupancy")})
    if not args.run:
        stage("preparation_complete_no_kernel_call", seconds=perf_counter() - started)
        return
    groups = tuple(GroupLocalTrendFact(**item) for item in checkpoint["groups"])
    stage("current_kernel_start", groups=len(groups), walls=len(walls))
    kernel_started = perf_counter()
    result = calculate_local_trend_adaptation(numeric_scope(checkpoint["scope"]), groups, walls).to_dict()
    kernel_seconds = perf_counter() - kernel_started
    stage("current_kernel_complete", seconds=kernel_seconds, group_walls=len(result["group_walls"]))
    for name, expected in code.items():
        if digest(W / name) != expected:
            raise ValueError("candidate changed during replay: " + name)
    checks = audit_result(result, walls, records, checkpoint)
    checks["arithmetic"] = independent_arithmetic(result, walls, checkpoint)
    result_bytes = encoded(result)
    if len(result_bytes) > 10 * 1024 ** 2:
        raise ValueError("current result exceeds the ten MiB retained diagnostic limit")
    write_once("numerical-result.json", result)
    write_once("corrected-wall-facts.json", [wall.to_dict() for wall in walls])
    write_once("independent-check.json", checks)
    receipt = {"schema": "retained-complete-body-wall-replay-receipt/1", "status": "complete",
               "created_utc": datetime.now(timezone.utc).isoformat(), "code_sha256": code,
               "extraction": extraction, "scores_recomputed": True, "fresh_native_run": False,
               "new_domain_confirmation": False, "kernel_elapsed_seconds": kernel_seconds,
               "total_elapsed_seconds": perf_counter() - started, "check_status": checks["status"],
               "positive_group_wall_pairs": checks["positive_group_wall_pairs"],
               "scene": result["scene"], "files": numerical_artifact_inventory()}
    write_once("replay-receipt.json", receipt)
    stage("independent_replay_pass", positive_wall_pairs=checks["positive_group_wall_pairs"],
          output=str(OUTPUT))


if __name__ == "__main__":
    main()
