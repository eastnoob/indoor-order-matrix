"""Independently verify retained wall replay identities and compact delivery bindings."""

from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path


OUTPUT = Path(__file__).resolve().parent
WORKSPACE = OUTPUT.parents[3]
CHECKPOINT = WORKSPACE / ".superpowers/sdd/2026-12-02-group-local-trend-adaptation-implementation/task-12-validated-inputs.json"
BASELINE = WORKSPACE / "outputs/design/group_local_trend_ifc/direction-use-20261205/scored-plan-recomputed/numerical-result.json"
ACCEPTED_CODE = {
    "adapters/ifc_local_trend_geometry.py": "a362c11ef8b90226ed10f8110611f726377ec53f15de3f4cf9368c395389dfbc",
    "adapters/ifc_wall_direction.py": "14e09b62be414bcc749f01892af358d9ff8650791f3fa7ab7d72217f51bf9f8e",
    "features/group_local_trend_adaptation.py": "afaacca8026ad52592ca9df562b735592ae40fc33df5aadbceb49067d8fce720",
}


def read_json(path):
    """Read one explicit compact verification input."""
    return json.loads(path.read_bytes())


def digest(path):
    """Compute the actual byte identity without trusting a published label."""
    return sha256(path.read_bytes()).hexdigest()


def inspect_delivery(numerical_only=False):
    """Check every original identity and every contribution before checking visual binding."""
    checkpoint = read_json(CHECKPOINT)
    facts = read_json(OUTPUT / "corrected-wall-facts.json")
    result = read_json(OUTPUT / "numerical-result.json")
    receipt = read_json(OUTPUT / "replay-receipt.json")
    findings, failures = [], []

    def require(condition, description):
        """Retain an explicit independent assertion rather than silently omit a check."""
        (findings if condition else failures).append(description)

    # Exact rosters distinguish better geometry extraction from scope expansion.
    groups = {item["group_id"]: item for item in checkpoint["groups"]}
    walls = {item["wall_id"]: item for item in facts}
    original_walls = {item["wall_id"]: item for item in checkpoint["walls"]}
    require(len(groups) == 37 and sum(len(item["member_ids"]) for item in groups.values()) == 95,
            "Original checkpoint contains 37 distinct groups and 95 members")
    require(set(walls) == set(original_walls) and len(walls) == 11,
            "All 11 original wall identities are preserved")
    require(all(walls[key]["coverage"]["scope_status"] == original_walls[key]["coverage"]["scope_status"] for key in walls),
            "Original wall admission/exclusion is unchanged")
    admitted = {key for key, wall in walls.items() if wall["coverage"]["scope_status"] == "admitted"}
    require(len(admitted) == 8 and len(walls) - len(admitted) == 3,
            "Exactly 8 walls are admitted and 3 excluded")
    require(all(wall["carriers"] for wall in walls.values()),
            "Every original wall has a usable direction carrier")
    require(all(walls[key]["status"] == "computed" and walls[key]["coverage"]["support_status"] == "computed"
                and walls[key]["coverage"]["height_status"] == "computed" and walls[key]["height_m"] == 4.5
                for key in admitted),
            "All 8 admitted walls have complete support evidence and measured 4.5 m heights")
    require(result["scope"]["content_fingerprint"] == checkpoint["scope"]["content_fingerprint"],
            "Confirmed domain content fingerprint is unchanged")
    numerical_groups = {item["group_id"]: item for item in result["scope"]["group_facts"]}
    require(set(numerical_groups) == set(groups)
            and all(numerical_groups[key]["member_ids"] == groups[key]["member_ids"] for key in groups),
            "Numerical group/member roster exactly matches the retained checkpoint")
    require({item["wall_id"] for item in result["scope"]["walls"]} == set(walls),
            "Numerical scope retains all original wall identities")
    expected_pairs = {(group, wall) for group in groups for wall in admitted}
    actual_pairs = [(row["group_id"], row["wall_id"]) for row in result["group_walls"]]
    require(len(actual_pairs) == 296 and set(actual_pairs) == expected_pairs and len(set(actual_pairs)) == len(actual_pairs),
            "All 296 expected group-wall pairs appear exactly once")
    require(all(row["budget"]["status"] == "computed" and isfinite(row["budget"]["value"])
                and row["budget"]["value"] > 0 and row["budget"]["bounds"][0] > 0
                and row["contribution"]["denominator"]["status"] == "computed"
                and row["contribution"]["denominator"]["value"] > 0
                and row["contribution"]["denominator"]["bounds"][0] > 0
                for row in result["group_walls"]),
            "Every group-wall pair has a proved positive budget and denominator")
    require(Counter(row["core"]["basis"] for row in result["group_walls"]) == {"original_wall_constant_tangent": 296},
            "All 296 core direction votes use their original wall's constant tangent")
    nodes = {item["group_id"]: item for item in result["nodes"]}
    require(set(nodes) == set(groups) and all(node[stream][mode]["status"] == "computed"
            for node in nodes.values() for stream in ("group", "wall", "combined", "core") for mode in ("A", "B")),
            "All 37 original group nodes have complete group/wall/combined/core A/B values")
    require(all(channel["status"] == "computed" and channel["observed_groups"] == 37
                and channel["expected_groups"] == 37 and not channel["omitted_group_ids"]
                and not channel["partial_group_ids"] for stream in result["scene"].values() for channel in stream.values()),
            "Every scene stream contains all 37 groups without partial or omitted groups")
    actual_code = {name: digest(WORKSPACE / name) for name in ACCEPTED_CODE}
    require(actual_code == ACCEPTED_CODE == receipt["code_sha256"],
            "Actual geometry, direction and unchanged numerical kernel bytes match accepted reviewed code")
    require(result["recipe"] == "group-local-trend-adaptation/R55/1",
            "Existing R55 numerical recipe is unchanged")
    require(receipt["extraction"]["checkpoint_sha256"] == digest(CHECKPOINT),
            "Replay binds the actual Task12 checkpoint bytes")
    require(digest(Path(checkpoint["source_directory"]) / "manifest.json")
            == checkpoint["source_manifest_sha256"] == receipt["extraction"]["source_manifest_sha256"],
            "Actual immutable source manifest matches checkpoint and replay pins")
    require(receipt["scores_recomputed"] and receipt["status"] == "complete" and receipt["check_status"] == "pass"
            and not receipt["fresh_native_run"] and not receipt["new_domain_confirmation"]
            and not receipt["extraction"]["fresh_native_capture"] and not receipt["extraction"]["domain_revalidated"],
            "Replay scope accurately declares retained sources without fresh capture or domain confirmation")
    stable_names = ("corrected-wall-facts.json", "corrected-wall-summary.json",
                    "independent-check.json", "numerical-result.json", "replay_wall_bodies.py")
    for name in stable_names:
        path, pin = OUTPUT / name, receipt["files"][name]
        require(path.stat().st_size == pin["bytes"] and digest(path) == pin["sha256"], "Replay file binding: " + name)

    visual = None
    if not numerical_only:
        # A current numerical result is insufficient: each displayed scalar and image
        # must independently bind to that result and to the final renderer receipt.
        visual = read_json(OUTPUT / "combined-plan/scores-summary.json")
        require(visual["input_numerical_result_sha256"] == digest(OUTPUT / "numerical-result.json")
                and visual["baseline_numerical_result_sha256"] == digest(BASELINE),
                "Plan summary binds actual current and prior numerical result bytes")
        require(visual["checkpoint_sha256"] == digest(CHECKPOINT) and visual["current_code_sha256"] == actual_code,
                "Plan summary binds the actual original checkpoint and accepted code")
        require(visual["renderer_sha256"] == digest(OUTPUT / "render_minimal_plan.py"),
                "Plan summary binds actual final renderer bytes")
        image_path = OUTPUT / "combined-plan/combined_AB.png"
        require(visual["rendered_file"] == {"bytes": image_path.stat().st_size, "sha256": digest(image_path)},
                "Plan summary binds the final PNG bytes")
        require(set(visual["groups"]) == set(nodes), "Plan includes all and only the 37 original group values")
        for key, node in nodes.items():
            for mode in ("A", "B"):
                displayed = visual["groups"][key]["channels"]["combined_" + mode]["new"]
                require(all(displayed[field] == node["combined"][mode][field] for field in ("value", "status", "bounds", "reasons")),
                        "Displayed combined scalar/bounds/state: " + key + "/" + mode)
        for mode in ("A", "B"):
            shown = visual["scene"]["scene_combined_" + mode]
            current = result["scene"]["combined"][mode]
            require(all(shown["new"][field] == current[field] for field in ("value", "status", "bounds", "reasons"))
                    and shown["expected_groups"] == shown["observed_groups"] == 37,
                    "Displayed scene combined scalar/bounds/state: " + mode)
        require(visual["coverage"]["walls_with_positive_weighted_contribution"] == 8
                and set(visual["coverage"]["positive_weighted_wall_ids"]) == admitted,
                "Plan coverage identifies all 8 actual positive-weight walls")
        require(all(counts["member"] == 95 and counts["axis"] == counts["label"] == 37
                    and counts["wall-body"] == 11 for counts in visual["visible_artist_counts"].values()),
                "Each rendered panel records 95 members, 37 axes/labels and 11 wall Bodies")
        material = visual["wall_material_support"]
        require({item["wall_id"] for item in material} == admitted and len(material) == 8,
                "W01-W08 material annotations cover exactly the admitted original walls")
        for item in material:
            support = [[part["start"], part["end"]] for part in walls[item["wall_id"]]["support_intervals"]]
            require(item["current_related_support_intervals_m"] == support,
                    "Displayed related support matches numerical wall facts: " + item["label"])
        gap_kinds = {item["label"]: [gap["gap_kind"] for gap in item["gaps_within_related_support_envelope"]]
                     for item in material if item["gaps_within_related_support_envelope"]}
        require(gap_kinds == {"W03": ["complete_body_absence"] * 3,
                              "W04": ["confirmed_domain_exclusion"], "W05": ["complete_body_absence"]},
                "Actual classified support gaps distinguish full Body absence from confirmed-domain exclusion")
        w04 = next(item for item in material if item["label"] == "W04")
        gap = w04["gaps_within_related_support_envelope"][0]
        require(len(w04["full_body_longitudinal_intervals_m"]) == 1
                and gap["domain_contact_type"] == "MultiPoint"
                and gap["domain_contact_length_m"] == gap["domain_contact_area_m2"] == 0
                and gap["complete_body_projection_material_overlap_m"] > 0,
                "W04 caption correctly retains continuous Body with endpoint-only domain relation")
        for name, pin in receipt["files"].items():
            path = OUTPUT / name
            require(path.exists() and path.stat().st_size == pin["bytes"] and digest(path) == pin["sha256"],
                    "Final receipt file binding: " + name)

    return {"schema": "independent-retained-wall-delivery-review/1",
            "status": "pass" if not failures else "fail", "spec": "PASS" if not failures else "FAIL",
            "quality": "Approved" if not failures else "Changes requested", "numerical_only": numerical_only,
            "checks_passed": len(findings), "failures": failures, "checks": findings,
            "scope": "Retained complete Body replay; no new native capture or domain confirmation; original run07 unchanged",
            "original_groups": 37, "original_members": 95, "original_walls": 11,
            "admitted_walls": len(admitted), "positive_group_wall_pairs": len(actual_pairs),
            "combined": {mode: result["scene"]["combined"][mode]["value"] for mode in ("A", "B")},
            "reviewed_code_sha256": actual_code,
            "replay_receipt_sha256": digest(OUTPUT / "replay-receipt.json"),
            "plan_summary_sha256": None if visual is None else digest(OUTPUT / "combined-plan/scores-summary.json")}


def main():
    """Write a compact review result; return failure when any independent assertion fails."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--numerical-only", action="store_true")
    args = parser.parse_args()
    report = inspect_delivery(args.numerical_only)
    name = "independent-delivery-numerical.json" if args.numerical_only else "independent-delivery-review.json"
    (OUTPUT / name).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "checks"}, ensure_ascii=False))
    raise SystemExit(0 if report["status"] == "pass" else 1)


if __name__ == "__main__":
    main()
