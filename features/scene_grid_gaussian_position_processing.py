"""Publish and authenticate nearest observed Grid-registered Gaussian recurrence."""

from __future__ import annotations

from importlib import metadata
import json
import math

from .field_core import (
    EvidenceOutputChannel, EvidenceOutputProcessor, EvidenceOutputScale,
    EvidencePackageChannelReference, FieldResultStatus, _json_value,
    fingerprint_evidence_dependency,
)
from .grid_position_atlas import (
    ALGORITHM_VERSION as ATLAS_VERSION, SCHEMA_VERSION as ATLAS_SCHEMA,
    RESIDUAL_POLICY, PositionAtlasUnavailable, build_position_atlas,
)
from .grid_position_rooted_gaussian import ALGORITHM_VERSION, NUMERICAL_RECIPE, GaussianPositionUnavailable
from .scene_grid_position_processing import CHANNEL, _bindings, _finite, _scene_input


PROCESSOR_VERSION = "scene-grid-rooted-gaussian-processing/1"
SCALE_ID = "grid-rooted-gaussian-recurrence-discrepancy/1"
MEASUREMENT_SCOPE = {
    "centroid_anchor": True, "full_body_relation": False,
    "reference": "nearest other observed original root in a common finite Grid-registered context",
    "support": "complete rectangular Grid inventory; nonzero spans satisfy two-span support",
    "occurrence_mass": "one per original group; coincident multiplicity retained",
    "continuity": "all rows continuous for fixed original scope in the outer-domain strict interior",
    "boundary_policy": "outer-boundary and outside roots make the complete context unavailable; internal axes admitted",
    "scales": "fixed model resolution in ordinal bays, not architectural tolerances",
    "quality_design_intent_or_calibrated_D": False,
}
_SCALE = EvidenceOutputScale(
    meaning="Nearest observed Grid-registered rooted centroid-pattern discrepancy; larger means less recurrence, not quality, intent or physical movement",
    scale_id=SCALE_ID, units="dimensionless", value_range=(0, 1),
    normalization_method="min(j!=i) (A+B-2*exp(-d2/(2*sigma**2))*C)/(A+B); fixed scales; no scene min/max or rank rescaling",
    endpoint_meanings=("Exact compatible nonzero Grid registration and matching weighted common-view point multisets",
                       "No normalized common overlap; not a calibrated disorder endpoint"),
)


def _versions():
    """Bind the fixed recipe and installed arithmetic dependencies to cache identity."""
    return {"processor": PROCESSOR_VERSION, "atlas": ATLAS_VERSION, "atlas_schema": ATLAS_SCHEMA,
        "atlas_residual_policy": RESIDUAL_POLICY["version"], "comparison": ALGORITHM_VERSION,
        **{name: metadata.version(name) for name in ("numpy", "scipy", "shapely")}}


def _canonical(value):
    """Compare complete detached facts while distinguishing booleans from numbers."""
    return json.dumps(_json_value(value), sort_keys=True, allow_nan=False, separators=(",", ":"))


def _expected_outputs(raw, parameters):
    """Rebuild inexpensive complete comparisons from authenticated original sources."""
    record, groups, nodes = _scene_input(raw)
    bindings = _bindings(record, groups, nodes)
    atlas_binding, diagnostics, comparisons = None, None, None
    status, reason = FieldResultStatus.COMPUTED, ""
    try:
        atlas = build_position_atlas(_json_value(record.observation))
        atlas_binding = {"atlas_fingerprint": fingerprint_evidence_dependency(atlas),
            "group_ids": [row["group_id"] for row in atlas["groups"]],
            "canonical_xy": [row["canonical_xy"] for row in atlas["groups"]], "origins": atlas["origins"]}
        from .grid_position_rooted_gaussian import comparison_facts
        facts = comparison_facts(atlas_binding["canonical_xy"], atlas["origins"])
        if (facts["algorithm_version"] != ALGORITHM_VERSION
                or _canonical(facts["numerical_recipe"]) != _canonical(parameters["numerical_recipe"])):
            raise ValueError("Gaussian comparison recipe conflicts with the processing identity")
        comparisons = [[] for _ in groups]
        for pair in facts["pairs"]:
            denominator = pair["source_norm2"] + pair["peer_norm2"]
            rho = math.exp(-pair["registration_residual2"] / (2 * NUMERICAL_RECIPE["kernel_sigma_bays"] ** 2))
            difference = denominator - 2 * rho * pair["cross_overlap"]
            tolerance = NUMERICAL_RECIPE["arithmetic_guard_epsilon_multiplier"] * math.ulp(1.) * denominator
            if (not _finite(denominator) or denominator <= 0 or not _finite(difference)
                    or difference < -tolerance or difference > denominator + tolerance):
                raise GaussianPositionUnavailable("gaussian_binary64_overlap_bound_is_unresolved")
            # Clip only roundoff outside the mathematical overlap bounds.
            difference = min(denominator, max(0., difference))
            comparison = {**pair, "raw_difference": difference, "denominator": denominator,
                          "normalized_difference": difference / denominator}
            for index in (pair["i"], pair["j"]):
                comparisons[index].append(comparison)
        diagnostics = {"terminal_status": "COMPUTED", "observation_count": len(groups),
            "bay_count": len(atlas["origins"]), "pair_count": len(facts["pairs"]),
            "planned_pair_terms": facts["planned_pair_terms"], "dimensions": facts["dimensions"],
            "translations": facts["translations"], "numerical_recipe": facts["numerical_recipe"]}
    except (PositionAtlasUnavailable, GaussianPositionUnavailable) as error:
        status, reason, comparisons = FieldResultStatus.NOT_AVAILABLE, str(error), None
    reference = EvidencePackageChannelReference(raw.package_id, raw.output_identity, record.target["identity"], record.channel)
    outputs = []
    for index, identity in enumerate(sorted(groups)):
        observation, comparison = None, None
        if comparisons is not None:
            incident = comparisons[index]
            chosen = min(incident, key=lambda pair: (pair["normalized_difference"], pair["j"] if pair["i"] == index else pair["i"]))
            observation = chosen["normalized_difference"]
            comparison = {"index": index, "pairs": incident,
                "chosen_peer_index": chosen["j"] if chosen["i"] == index else chosen["i"],
                "raw_difference": chosen["raw_difference"], "denominator": chosen["denominator"]}
        outputs.append(EvidenceOutputChannel(
            target={"kind": "furniture_group", "id": identity, "identity": identity}, channel=CHANNEL,
            observation=observation, status=status, scale=_SCALE, derived_from=(reference,),
            source_ids=record.source_ids, explanation=reason,
            provenance={**bindings[identity], "gaussian_comparison": comparison, "atlas_binding": atlas_binding,
                "numerical_diagnostics": diagnostics, "recipe_versions": parameters["recipe_versions"],
                "ruler": "ordinal-bay Euclidean Gaussian", "descriptive_only": True,
                "measurement_scope": MEASUREMENT_SCOPE},
        ))
    return tuple(outputs)


def validate_scene_grid_gaussian_position_outputs(raw_output, outputs) -> None:
    """Authenticate fresh and saved facts by complete deterministic recomputation.

    Saved validation performs numerical comparison work, while skipping the
    processing callback, raw producers and storage writes.
    """
    outputs = tuple(outputs)
    if any(not isinstance(item, EvidenceOutputChannel) for item in outputs):
        raise ValueError("Gaussian processed outputs must be evidence output channels")
    expected = _expected_outputs(raw_output, {"recipe_versions": _versions(), "numerical_recipe": NUMERICAL_RECIPE})
    if _canonical(outputs) != _canonical(expected):
        raise ValueError("Gaussian publication conflicts with original scope, lineage, recipe or recomputed comparison facts")


def _summaries(raw, parameters):
    """Process one authenticated complete scene with the fixed Gaussian recipe."""
    if (_canonical(parameters["recipe_versions"]) != _canonical(_versions())
            or _canonical(parameters["numerical_recipe"]) != _canonical(NUMERICAL_RECIPE)):
        raise ValueError("the configured Gaussian processing recipe is no longer current")
    return _expected_outputs(raw, parameters)


def build_scene_grid_gaussian_position_processor() -> EvidenceOutputProcessor:
    """Configure the explicit fixed method without importing numerical libraries."""
    return EvidenceOutputProcessor(function_id="scene_grid_rooted_gaussian_recurrence", version=PROCESSOR_VERSION,
        function=_summaries, parameters={"recipe_versions": _versions(), "numerical_recipe": NUMERICAL_RECIPE,
            "atlas_residual_policy": RESIDUAL_POLICY, "measurement_scope": MEASUREMENT_SCOPE,
            "output_scale": _json_value(_SCALE)})


__all__ = ["build_scene_grid_gaussian_position_processor", "validate_scene_grid_gaussian_position_outputs"]
