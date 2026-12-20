"""Run a confirmed IFC isovist package and publish reproducible inspection artifacts."""

import argparse
from dataclasses import replace
from pathlib import Path
from time import perf_counter

import numpy as np

from features.isovist_evidence_package import DEFAULT_SAMPLES_PER_GROUP, run_isovist_package
from features.isovist_scene import SceneCoverageDeclaration
from scripts.design.group_level.isovist_native_scope import (
    owner_for_sampling, prepare_native_owner, write_json,
)


class _InventoryOwner:
    """Offer model-only coverage when each physical product has an explicit disposition."""

    def __init__(self, owner, receipt):
        """Keep the native session responsible for currentness."""
        self.owner = owner
        self.receipt = receipt

    def revalidate_current_scope(self):
        """Use the underlying owner on every call, including a warm replay."""
        return self.owner.revalidate_current_scope()

    def prepare_isovist_inputs(self, scope, *, observation_sampling_mode="cell_center",
                               **free_space_options):
        """Restrict a model-only claim to the query hull after full source accounting."""
        inputs, scene, free = self.owner.prepare_isovist_inputs(
            scope, observation_sampling_mode=observation_sampling_mode, **free_space_options)
        return self._with_inventory_coverage(inputs, scene, free)

    def _with_inventory_coverage(self, inputs, scene, free):
        """Check the native inventory against all represented, excluded and missing products."""
        source = self.owner.capture_current().isovist
        represented = {p.source_id for p in scene.parts} | set(scene.missing) | set(scene.excluded)
        guids = {source_id.removeprefix("ifc-object:") for source_id in represented}
        products = source.model.by_type("IfcProduct")
        # No inferred coverage from extents. Unsupported product classes with
        # physical representations or unaccounted elements veto the declaration.
        for item in products:
            if item.GlobalId in guids:
                continue
            if (item.is_a("IfcVirtualElement") or item.is_a("IfcFeatureElementSubtraction")
                    or item.is_a("IfcGrid") or item.is_a("IfcAnnotation")
                    or item.is_a("IfcSpatialElement") and item.Representation is None):
                continue
            if item.is_a("IfcElement") or item.is_a("IfcProxy") or item.Representation is not None:
                print("No coverage declaration. Unaccounted source", item.GlobalId, flush=True)
                return inputs, scene, free
        # Bound the actual finite segments, including crossings outside the
        # selected floor polygon. This says nothing about unmodelled reality.
        points = [piece.eye_xyz for piece in inputs.pieces if piece.eye_xyz is not None]
        members = {m for ids in scene.groups.values() for m in ids}
        for part in scene.parts:
            if part.source_id in members:
                points.extend((part.triangles.min(axis=(0, 1)), part.triangles.max(axis=(0, 1))))
        if not points:
            return inputs, scene, free
        proof = SceneCoverageDeclaration(
            (np.min(points, axis=0), np.max(points, axis=0)),
            "File-only direct sight. Native product inventory matched the capture. All physical "
            "sources accounted for as geometry, excluded or unresolved. No real-world completeness claim.",
            ("ifc:" + self.receipt["source"]["sha256"], "capture:" + self.receipt["capture_sha256"]),
        )
        return inputs, replace(scene, coverage=proof), free


def run(owner, receipt, out, *, spacing_m, samples=None, refine=False, model_coverage=False,
        observation_sampling_mode=None, cache_dir=None, use_cache=True,
        owner_preparation_seconds=None):
    """Vary sampling factors separately and retain the original current scope."""
    out = Path(out)
    # Every run writes its own inspection artifacts. Only calculation storage
    # follows the model, or the caller's existing flat Free Space directory.
    model_path = receipt["source"]["path"] if cache_dir is None else None
    base_budget = DEFAULT_SAMPLES_PER_GROUP if samples is None else samples
    cases = [("base", spacing_m, base_budget)]
    if refine:
        cases += [("more-targets", spacing_m, base_budget * 2), ("finer-grid", spacing_m / 2, base_budget)]
    summaries = {}
    manifest = dict(owner=receipt, cases=summaries)
    if owner_preparation_seconds is not None:
        # Native capture and confirmation are shared by all refinements.
        manifest["owner_preparation_seconds"] = owner_preparation_seconds
    for name, spacing, budget in cases:
        current = owner if spacing == spacing_m else owner_for_sampling(owner, spacing_m=spacing,
                                                                        eye_height_m=receipt["eye_height_m"])
        if model_coverage:
            current = _InventoryOwner(current, receipt)
        folder = out / name
        folder.mkdir()
        start = perf_counter()
        print("Starting current package", name, spacing, budget, flush=True)
        # Leave omitted controls to the package so its audit can distinguish
        # defaults from explicit values, including the refinement override.
        controls = {}
        if samples is not None or budget != base_budget:
            controls["samples_per_group"] = budget
        if observation_sampling_mode is not None:
            controls["observation_sampling_mode"] = observation_sampling_mode
        result = run_isovist_package(scene_id=receipt["source"]["sha256"], current_owner=current,
                                      cache_dir=cache_dir, model_path=model_path, use_cache=use_cache, **controls)
        print("Calculated", name, len(result.inputs.pieces), perf_counter() - start, flush=True)
        from scripts.design.group_level.isovist_run_receipt import publish
        summaries[name] = publish(folder, result, spacing, budget, perf_counter() - start)
        write_json(out / "manifest.json", manifest)
        del result
    return summaries


def main():
    """Pin inputs through the native owner and keep all analysis artifacts in a new directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source-ifc", "intended-domain", "output", "authority"):
        parser.add_argument("--" + name, required=True)
    for name in ("support-slab-id", "support-authority", "capture-receipt", "capture-sha256"):
        parser.add_argument("--" + name)
    parser.add_argument("--spacing-m", type=float, default=1.)
    parser.add_argument("--eye-height-m", type=float, default=1.5)
    parser.add_argument("--samples", type=int)
    parser.add_argument("--refine", action="store_true")
    parser.add_argument("--cache-dir", type=Path,
                        help="Share a flat Free Space cache directory instead of the model sidecar.")
    parser.add_argument("--no-cache", dest="use_cache", action="store_false",
                        help="Skip reads and writes for both Free Space and visibility.")
    parser.add_argument("--model-coverage", action="store_true",
                        help="Audit every physical product before declaring file-only scene coverage.")
    parser.add_argument("--observation-sampling-mode",
                        choices=("cell_center", "free_component"),
                        help="Choose the default center sample or the conservative free-component fallback.")
    options = vars(parser.parse_args())
    run_options = {key: options.pop(key) for key in (
        "samples", "refine", "model_coverage", "observation_sampling_mode", "cache_dir", "use_cache")}
    start = perf_counter()
    owner, receipt = prepare_native_owner(**options)
    run(owner, receipt, options["output"], spacing_m=options["spacing_m"],
        owner_preparation_seconds=perf_counter() - start, **run_options)


if __name__ == "__main__":
    main()
