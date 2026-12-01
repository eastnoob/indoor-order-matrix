"""Probe sampling and yaw sensitivity on accepted, saved IFC Analysis substitutes.

This exercises the production kernel on the exact two-group saved source input;
it is not an independent numerical oracle or an architectural calibration.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, replace
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from features.group_form_scale import FormScaleRecipe, calculate_group_form_scale  # noqa: E402
from features.group_form_scale_evidence_package import _geometry_from_payload  # noqa: E402
from features.scene_contract import AuthoredGroup  # noqa: E402
from scripts.design.group_level.run_group_form_scale_ifc import _fingerprint, _write_json  # noqa: E402


def _load_saved_inputs(input_dir, accepted_manifest):
    """Reuse frozen exact source envelopes without remeshing or replaying placement."""
    frozen = json.loads(accepted_manifest.read_text(encoding="utf-8"))
    for name in ("raw_cache.json", "source_manifest.json"):
        path = input_dir / name
        relative = path.resolve().relative_to(ROOT).as_posix()
        actual = _fingerprint(path)
        expected = frozen[relative]
        if actual["sha256"] != expected["sha256"] or actual["bytes"] != expected["bytes"]:
            raise ValueError(f"saved accepted input changed: {relative}")
    cache = json.loads((input_dir / "raw_cache.json").read_text(encoding="utf-8"))
    source_manifest = json.loads((input_dir / "source_manifest.json").read_text(encoding="utf-8"))
    groups, members, contexts = [], {}, []
    for envelope in cache["raw_output"]["source_envelopes"]:
        observation = envelope["value"]["channels"][0]["observation"]
        groups.append(AuthoredGroup.from_dict(observation["group"]))
        contexts.append(observation["context"])
        for payload in observation["members"]:
            members[payload["member_id"]] = _geometry_from_payload(payload)
    if any(context != contexts[0] for context in contexts[1:]):
        raise ValueError("saved group inputs do not share one execution context")
    return groups, members, contexts[0], cache, source_manifest


def _summarize(result, elapsed):
    """Retain every requested row and the sampling diagnostics needed for comparison."""
    descriptions = {
        member["member_id"]: member
        for group in result["groups"].values() for member in group["members"]
    }
    pairs = {}
    for pair_id, pair in result["pairs"].items():
        if pair["form"]["status"] != "computed":
            raise AssertionError("real selected input did not produce complete DF")
        pairs[pair_id] = {
            "DF": pair["form"]["value"],
            "mass_a": pair["form"]["mass_a"], "mass_b": pair["form"]["mass_b"],
            "transport_plan": pair["form"]["transport_plan"],
            "rows": [{"member_a": row["member_a"], "member_b": row["member_b"],
                      "cF": row["cF"]["value"],
                      "best_yaw_rad": row["cF"]["diagnostics"]["best_yaw_rad"]}
                     for row in pair["relations"]],
        }
    return {
        "recipe": result["recipe"], "kernel_seconds": elapsed, "pairs": pairs,
        "members": {
            member_id: {
                "dimensions_m": {axis: member[axis]["value"] for axis in ("H", "L", "W")},
                "sampling": {key: member["sampling"][key] for key in
                             ("fingerprint", "centroid", "rms", "surface_area", "normalization_residual")},
            } for member_id, member in descriptions.items()
        },
        "diagnostics": result["diagnostics"],
    }


def _ranges(values):
    """Describe observed finite-run spread without turning it into an error bound."""
    return {"minimum": min(values), "maximum": max(values), "range": max(values) - min(values),
            "mean": float(np.mean(values)), "population_std": float(np.std(values))}


def _aggregate(runs, sample_counts, baseline_recipe):
    """Separate random-sample variation from yaw refinement on fixed point sets."""
    pair_ids = list(runs[0]["pairs"])
    groups = {}
    for count in sample_counts:
        selected = [run for run in runs if run["recipe"]["sample_count"] == count
                    and run["recipe"]["yaw_steps"] == baseline_recipe.yaw_steps]
        groups[str(count)] = {}
        for pair_id in pair_ids:
            first = selected[0]["pairs"][pair_id]
            groups[str(count)][pair_id] = {
                "DF": _ranges([run["pairs"][pair_id]["DF"] for run in selected]),
                "rows": [{"member_a": row["member_a"], "member_b": row["member_b"],
                          "cF": _ranges([run["pairs"][pair_id]["rows"][i]["cF"] for run in selected])}
                         for i, row in enumerate(first["rows"])],
                "kernel_seconds": _ranges([run["kernel_seconds"] for run in selected]),
            }
    baseline = next(run for run in runs if run["recipe"] == asdict(baseline_recipe))
    dimension_deltas = [abs(member["dimensions_m"][axis] - baseline["members"][member_id]["dimensions_m"][axis])
                        for run in runs for member_id, member in run["members"].items()
                        for axis in ("H", "L", "W")]
    yaw = []
    for run in runs:
        if (run["recipe"]["sample_count"] == baseline_recipe.sample_count
                and run["recipe"]["sampling_seed"] == baseline_recipe.sampling_seed):
            same_samples = all(run["members"][key]["sampling"]["fingerprint"]
                               == baseline["members"][key]["sampling"]["fingerprint"]
                               for key in baseline["members"])
            yaw.append({"yaw_steps": run["recipe"]["yaw_steps"], "identical_sample_fingerprints": same_samples,
                        "kernel_seconds": run["kernel_seconds"],
                        "pairs": {pair_id: {"DF": run["pairs"][pair_id]["DF"],
                                             "DF_minus_baseline": run["pairs"][pair_id]["DF"] - baseline["pairs"][pair_id]["DF"],
                                             "row_cF_minus_baseline": [row["cF"] - original["cF"] for row, original in
                                                                      zip(run["pairs"][pair_id]["rows"], baseline["pairs"][pair_id]["rows"])]}
                                  for pair_id in pair_ids}})
    if max(dimension_deltas) != 0 or any(not row["identical_sample_fingerprints"] for row in yaw):
        raise AssertionError("dimension or fixed-sample yaw experiment was contaminated")
    return {"sampling_seed_spread_by_K": groups, "yaw_refinement_fixed_K_seed": yaw,
            "maximum_dimension_change_m": max(dimension_deltas),
            "interpretation": "observed variability in this selected real pair; not certified error, convergence proof, or architectural thresholds"}


def _plot(runs, path, baseline_recipe):
    """Show all six member costs and DF at each sampled recipe without smoothing."""
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    selected = [run for run in runs if run["recipe"]["yaw_steps"] == baseline_recipe.yaw_steps]
    pair_id = next(iter(selected[0]["pairs"]))
    seeds = sorted({run["recipe"]["sampling_seed"] for run in selected})
    fig, axes = plt.subplots(2, 4, figsize=(16, 8), constrained_layout=True)
    row_count = len(selected[0]["pairs"][pair_id]["rows"])
    for index, ax in enumerate(axes.flat):
        if index > row_count:
            ax.axis("off")
            continue
        for seed in seeds:
            same_seed = sorted((run for run in selected if run["recipe"]["sampling_seed"] == seed),
                               key=lambda run: run["recipe"]["sample_count"])
            values = [run["pairs"][pair_id]["DF"] if index == row_count
                      else run["pairs"][pair_id]["rows"][index]["cF"] for run in same_seed]
            ax.plot([run["recipe"]["sample_count"] for run in same_seed], values, "o-", label=str(seed))
        ax.set_title("Group DF" if index == row_count else f"Member relation {index + 1}: cF")
        ax.set_xlabel("K surface samples per original member")
        ax.set_ylabel("Descriptive form difference [0, sqrt(2)]")
        ax.grid(alpha=.25)
    axes.flat[0].legend(title="Seed", fontsize=8)
    fig.suptitle(f"Actual saved Analysis substitutes: 2 original groups / 5 members / 6 rows\n"
                 f"M={baseline_recipe.yaw_steps}; retained source overlaps; empirical spread, not a calibrated error bound")
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main(argv=None):
    """Run explicit finite recipes against frozen accepted real-source envelopes."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--accepted-manifest", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--sample-counts", type=int, nargs="+", required=True)
    parser.add_argument("--seeds", type=int, nargs="+", required=True)
    parser.add_argument("--yaw-steps", type=int, nargs="+", required=True)
    args = parser.parse_args(argv)
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise FileExistsError("choose an empty output directory to retain earlier experiment evidence")
    groups, members, context, cache, source_manifest = _load_saved_inputs(args.input_dir.resolve(), args.accepted_manifest.resolve())
    source_before = _fingerprint(source_manifest["source_identity"]["path"])
    if source_before != source_manifest["source_identity"]:
        raise ValueError("original IFC differs from the accepted saved geometry source")
    recipe = FormScaleRecipe(**context["recipe"])
    if (recipe.sample_count not in args.sample_counts or recipe.sampling_seed not in args.seeds
            or recipe.yaw_steps not in args.yaw_steps):
        raise ValueError("explicit experiment recipes must include the saved baseline")
    recipes = [replace(recipe, sample_count=count, sampling_seed=seed)
               for count in args.sample_counts for seed in args.seeds]
    recipes += [replace(recipe, yaw_steps=steps) for steps in args.yaw_steps if steps != recipe.yaw_steps]
    runs = []
    for candidate in recipes:
        started = perf_counter()
        result = calculate_group_form_scale(groups, members, up=context["up"], recipe=candidate)
        summary = _summarize(result, perf_counter() - started)
        runs.append(summary)
        _write_json(output / f"K{candidate.sample_count}-M{candidate.yaw_steps}-seed{candidate.sampling_seed}.json", summary)
        print(json.dumps({"recipe": asdict(candidate), "DF": next(iter(summary["pairs"].values()))["DF"],
                          "seconds": summary["kernel_seconds"]}), flush=True)
    # Exact baseline reproduction confirms that reconstruction did not alter any
    # selected vertices, placement, geometry identity or numerical recipe.
    baseline = next(run for run in runs if run["recipe"] == asdict(recipe))
    original_form = next(row for row in cache["raw_output"]["outputs"] if row["channel"] == "group_member_form_difference")
    if next(iter(baseline["pairs"].values()))["DF"] != original_form["observation"]:
        raise AssertionError("reconstructed baseline did not reproduce accepted DF exactly")
    source_after = _fingerprint(source_manifest["source_identity"]["path"])
    if source_before != source_after:
        raise AssertionError("source IFC changed during read-only experiment")
    aggregate = _aggregate(runs, args.sample_counts, recipe)
    _plot(runs, output / "sampling_sensitivity.png", recipe)
    report = {"schema": "group-form-scale-real-sampling-probe/v1", "created_utc": datetime.now(timezone.utc).isoformat(),
              "source_before": source_before, "source_after": source_after, "source_unchanged": True,
              "accepted_input_cache": _fingerprint(args.input_dir / "raw_cache.json"),
              "input_reconstruction": "exact accepted source envelopes; existing geometry constructor; no IFC parse, remeshing, Body read, or placement replay",
              "group_ids": [group.id for group in groups], "member_ids": sorted(members),
              "baseline_recipe": asdict(recipe), "baseline_DF_reproduced_exactly": True,
              "overlap_policy": source_manifest["overlap_policy"],
              "overlap_interpretation": "internal/overlap faces remain in source measure; varying K/seed/yaw does not isolate or bound representation-overlap bias",
              "sampling_design": "fixed seeds at each K; samples across different K are not nested because the production RNG recipe consumes different draw counts",
              "summary": aggregate, "runs": runs,
              "limits": ["two selected real groups only", "same source representation in every run",
                         "no monotone convergence or certified sampling-error claim", "no final production defaults or architectural threshold calibration"]}
    _write_json(output / "report.json", report)
    print(json.dumps({"output_directory": str(output), "run_count": len(runs), "summary": aggregate}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
