"""Publish descriptive original-group form, dimensions and external spatial refs."""

from collections.abc import Mapping
from dataclasses import asdict, replace
from functools import partial
from itertools import combinations
import json
import math
from pathlib import Path

import numpy as np
import scipy

from . import group_form_scale as kernel
from . import group_form_scale_v4 as v4
from . import group_form_scale_v5 as v5
from . import group_form_scale_v6 as v6
from . import group_form_scale_v7 as v7
from .evidence_package_parameters import ParameterSchema, ParameterSpec
from .evidence_package_storage import (
    load_processed_entry, load_raw_entry, processed_cache_key,
    save_processed_output, save_raw_output,
)
from .field_core import (
    EvidenceChannelRecord, EvidenceChannelReference, EvidenceOutputChannel,
    EvidenceOutputProcessor, EvidenceOutputScale, EvidencePackage,
    EvidencePackageChannelReference, EvidencePackageDependency, FieldQuery,
    FieldResultEnvelope, FieldResultStatus, _json_value,
    build_evidence_package_contract, build_field_result_cache_identity,
    evaluate_evidence_package_freshness, fingerprint_evidence_dependency,
    serialize_evidence_package_output,
)
from .group_form_scale_scene_input import FORM_SELECTION, GEOMETRY_FAILURE, _qualification_reason
from .package_analysis_context import resolve_package_analysis_context
from .scene_contract import AuthoredGroup, MeshGeometry3D


PACKAGE_ID = "group_form_scale"
OUTPUT_FUNCTION_ID = "describe_group_form_scale"
OUTPUT_FUNCTION_VERSION = "3"
OBSERVATION_SCHEMA = "group-form-scale-observations/v3"
V4_OUTPUT_FUNCTION_VERSION = "4"
V4_OBSERVATION_SCHEMA = "group-form-scale-observations/v4"
V5_OUTPUT_FUNCTION_VERSION = "5"
V5_OBSERVATION_SCHEMA = "group-form-scale-observations/v5"
V6_OUTPUT_FUNCTION_VERSION = "6"
V6_OBSERVATION_SCHEMA = "group-form-scale-observations/v6"
V7_OUTPUT_FUNCTION_VERSION = "7"
V7_OBSERVATION_SCHEMA = "group-form-scale-observations/v7"
V4_SCORE_CHANNELS = ("group_member_form_similarity", "group_composition_similarity")
SOURCE_CHANNEL = "form_scale_input"
CHANNELS = ("group_description", "composition_comparison", "group_member_form_difference",
            "member_form_scale_relations", "spatial_context")
V4_CHANNELS = CHANNELS + V4_SCORE_CHANNELS
V6_CHANNELS = V4_CHANNELS + (v6.CHANNEL,)
V7_SCORES = {v7.CATEGORY_CHANNEL: "category_count_similarity", v7.PAIRED_CHANNEL: "paired_furniture_similarity"}
V7_CHANNELS = tuple(name for name in CHANNELS if name != CHANNELS[2]) + tuple(V7_SCORES)
STANDARDIZATION_PROCESSOR_ID = "group_form_scale_standardize_form_values"
STANDARDIZATION_PROCESSOR_VERSION = "group-form-scale-standardized-values/1"
STANDARDIZATION_FORM_SCALE_ID = "group-form-scale.member-form-emd-unit-interval/v1"
PARAMETER_SCHEMA = ParameterSchema(PACKAGE_ID, "group-form-scale-parameters/v2", (
    ParameterSpec("sample_count", int, minimum=2),
    ParameterSpec("yaw_steps", int, minimum=1),
    ParameterSpec("sampling_seed", int, minimum=0),
    ParameterSpec("point_validation_tolerance", float, minimum=0),
    ParameterSpec("transport_tolerance", float, minimum=1e-10),
    ParameterSpec("transport_max_iterations", int, minimum=1),
    ParameterSpec("rectangle_area_relative_tolerance", float, minimum=0),
    ParameterSpec("dimension_tolerance_m", float, unit="m", minimum=0),
    *(ParameterSpec(name, dict, unit="request_context") for name in (
        "coordinate_context", "geometry_qualification", "scope", "sampling_method", "solver_methods")),
))


def _pair_id(a, b):
    """Address a canonical pair inside the source namespace without delimiter ambiguity."""
    return json.dumps(sorted((a, b)), ensure_ascii=False, separators=(",", ":"))


def _target(identity, *, pair=False):
    """Preserve the original source identity as the public analysis target."""
    return {"kind": "furniture_group_pair" if pair else "furniture_group",
            "id": identity, "identity": identity}


def _methods(recipe):
    """Describe the actual fixed implementation and backend, not pretend tuning knobs."""
    return {
        "sampling_method": {"id": kernel.SAMPLER, "numpy_version": np.__version__,
                            "sampling_seed": recipe.sampling_seed, "sample_count": recipe.sample_count,
                            "representation_identifier": "Analysis", "substitute_kind": "MassPatch",
                            "overlap_policy": kernel.OVERLAP_POLICY,
                            "surface_measure": "retained positive-area source faces including overlap/internal faces; not a union exterior"},
        "solver_methods": {
            "point_assignment": "scipy.optimize.linear_sum_assignment; unregularized Euclidean mean",
            "group_transport": "scipy.optimize.linprog(method=highs); unregularized balanced transport",
            "scipy_version": scipy.__version__, "highs_version": kernel._HIGHS_VERSION,
            "point_termination": "finite exact assignment on each declared yaw-grid cost matrix",
            "transport_max_iterations": recipe.transport_max_iterations,
            "transport_feasibility_tolerance": recipe.transport_tolerance,
            "dimension_method": kernel.DIMENSION_METHOD,
        },
    }


def _trial_methods(recipe, implementation):
    """Bind the actual trial method, its numerical backends and dimension policy."""
    if implementation is v7:
        return {
            "sampling_method": {"id": v7.ALGORITHM, "calibration": v7.CALIBRATION,
                                "surface_moment_order": v4.DEGREE, "numpy_version": np.__version__,
                                "representation_identifier": "Analysis", "substitute_kind": "MassPatch",
                                "overlap_policy": kernel.OVERLAP_POLICY},
            "solver_methods": {"assignment": v7.ASSIGNMENT_METHOD, "edge": v7.EDGE_METHOD,
                               "category_identity": v7.CATEGORY_METHOD, "family_identity": v4.FAMILY_METHOD,
                               "dimension_method": kernel.DIMENSION_METHOD, "scipy_version": scipy.__version__},
        }
    return {
        "sampling_method": {"id": implementation.ALGORITHM, "calibration": implementation.CALIBRATION,
                            "surface_moment_order": v4.DEGREE, "numpy_version": np.__version__,
                            "representation_identifier": "Analysis", "substitute_kind": "MassPatch",
                            "overlap_policy": kernel.OVERLAP_POLICY},
        "solver_methods": {
            "group_transport": "scipy.optimize.linprog(method=highs); equal member mass",
            "composition_assignment": implementation.ASSIGNMENT_METHOD, "family_identity": v4.FAMILY_METHOD,
            **({"category_identity": v5.CATEGORY_METHOD} if implementation is v5 else {}),
            "scipy_version": scipy.__version__, "highs_version": kernel._HIGHS_VERSION,
            "transport_max_iterations": recipe.transport_max_iterations,
            "transport_feasibility_tolerance": recipe.transport_tolerance,
            "dimension_method": kernel.DIMENSION_METHOD,
        },
    }


def _trial(version):
    """Select the implementation and observation schema for the explicit trial version."""
    return {V4_OUTPUT_FUNCTION_VERSION: (v4, V4_OBSERVATION_SCHEMA),
            V5_OUTPUT_FUNCTION_VERSION: (v5, V5_OBSERVATION_SCHEMA),
            V6_OUTPUT_FUNCTION_VERSION: (v5, V6_OBSERVATION_SCHEMA),
            V7_OUTPUT_FUNCTION_VERSION: (v7, V7_OBSERVATION_SCHEMA)}.get(version, (None, OBSERVATION_SCHEMA))


def _representation_source(members):
    """Describe the selected inventory while leaving historical Analysis receipts intact."""
    selections = [member.provenance.get("geometry_qualification") for member in members.values()]
    selected = [fact for fact in selections if isinstance(fact, Mapping) and fact.get("version") == FORM_SELECTION]
    if not selected:
        return {}
    if len(selected) != len(selections):
        raise ValueError("preflight must qualify every original Form member")
    names = {fact["representation_identifier"] for fact in selected}
    return {"representation_identifier": next(iter(names)) if len(names) == 1 else "mixed",
            "substitute_kind": "MassPatch" if names == {"Analysis"} else None,
            "selection_version": FORM_SELECTION,
            "extent_measure": "complete selected source ranges, representation recorded on each member"}


def _geometry_payload(geometry):
    """Bind exact selected meshes and qualification into one finite source fact."""
    return {"member_id": geometry.member_id, "meshes": [mesh.to_dict() for mesh in geometry.meshes],
            "type_ref": geometry.type_ref, "variant_ref": geometry.variant_ref,
            "source_refs": list(geometry.source_refs), "complete": geometry.complete,
            "provenance": _json_value(geometry.provenance)}


def _geometry_from_payload(payload):
    """Reconstruct the kernel input without repeating placements or unit conversion."""
    data = _json_value(payload)
    data["meshes"] = tuple(MeshGeometry3D.from_dict(mesh) for mesh in data["meshes"])
    return kernel.MemberGeometry(**data)


def _quantity_scales():
    """Declare each nested number's meaning instead of assigning a table a fake axis."""
    return {
        "group-form-scale.member-count/v1": {"units": "count", "value_range": None,
                                             "meaning": "original member count; zero means empty"},
        kernel.FORM_SCALE: {"units": "dimensionless", "value_range": [0., math.sqrt(2)],
                            "meaning": "increasing normalized Analysis substitute form difference",
                            "endpoint_meanings": ["indistinguishable finite representations/distributions",
                                                   "universal theoretical bound; not greatest architectural difference"]},
        kernel.HEIGHT_SCALE: {"units": "m", "value_range": None, "meaning": "Analysis substitute range along explicit up; zero is valid"},
        kernel.EXTENT_SCALE: {"units": "m", "value_range": None, "meaning": "Analysis substitute horizontal long/short ranges; zero is valid"},
        kernel.RATIO_SCALE: {"units": "dimensionless", "value_range": None,
                             "meaning": "positive finite B/A ratio; one means equal named dimension"},
        kernel.SPREAD_SCALE: {"units": "m when convertible; otherwise source units", "value_range": None,
                              "meaning": "surface-sample RMS diagnostic; not a replacement for H/L/W"},
        "group-form-scale.form-transport-mass/v1": {"units": "dimensionless", "value_range": [0, 1],
                                                   "endpoint_meanings": ["no mass", "all mass"],
                                                   "meaning": "balanced member mass, not confidence or support"},
    }


def _nested_status(value):
    """Aggregate quantity states without discarding any independently usable subquantity."""
    states = []
    def collect(item):
        """Visit only explicit quantity/status records, leaving categorical facts alone."""
        if isinstance(item, Mapping):
            if "value" in item and "status" in item:
                states.append(item["status"])
            else:
                for nested in item.values():
                    collect(nested)
        elif isinstance(item, (list, tuple)):
            for nested in item:
                collect(nested)
    collect(value)
    if not states or all(state == "computed" for state in states):
        return FieldResultStatus.COMPUTED
    if len(set(states)) == 1:
        return FieldResultStatus(states[0])
    return FieldResultStatus.PARTIAL


def _output(target, channel, observation, status, lineage, source_ids, provenance):
    """Publish one raw descriptive channel with its actual lineage and numerical scale."""
    schema = provenance["schema_version"]
    if schema in (V4_OBSERVATION_SCHEMA, V5_OBSERVATION_SCHEMA, V6_OBSERVATION_SCHEMA, V7_OBSERVATION_SCHEMA) and channel != "spatial_context":
        scale = _trial_scale(channel, schema)
        explanation = provenance.get("quantity_reason")
        if not explanation and status is not FieldResultStatus.COMPUTED:
            explanation = "Nested states and provenance explain unavailable or incomplete readings."
        return EvidenceOutputChannel(target, channel, observation, status, scale, tuple(lineage),
                                     tuple(sorted(set(source_ids))), provenance, explanation or "")
    scale_id = {
        "group_description": "group-form-scale.group-description/v2",
        "composition_comparison": "group-form-scale.composition-comparison/v3",
        "group_member_form_difference": kernel.FORM_SCALE,
        "member_form_scale_relations": "group-form-scale.member-form-scale-relations/v2",
        "spatial_context": "group-form-scale.spatial-context/v2",
    }[channel]
    scale = EvidenceOutputScale(
        meaning=("Increasing complete-group normalized Analysis substitute member form difference" if channel == CHANNELS[2]
                 else "Structured descriptive facts; nested quantities retain independent scales and states"),
        scale_id=scale_id,
        units="dimensionless" if channel == CHANNELS[2] else None,
        value_range=(0., math.sqrt(2)) if channel == CHANNELS[2] else None,
        endpoint_meanings=("indistinguishable finite representations/distributions",
                           "universal theoretical bound; not greatest architectural difference") if channel == CHANNELS[2] else None,
        normalization_method="centered unit-RMS complete Analysis source-surface samples; yaw-only mean Euclidean assignment" if channel == CHANNELS[2] else None)
    return EvidenceOutputChannel(target, channel, observation, status, scale, tuple(lineage),
                                 tuple(sorted(set(source_ids))), provenance,
                                 "Nested states and provenance explain unavailable or incomplete readings."
                                 if status is not FieldResultStatus.COMPUTED else "")


def _trial_scale(channel, schema):
    """Declare the trial numeric rulers and keep structured facts off scalar axes."""
    if schema == V7_OBSERVATION_SCHEMA:
        numeric = {
            v7.CATEGORY_CHANNEL: (v7.CATEGORY_SCALE, "Similarity of original category counts",
                                  ("no overlap", "identical qualified category counts"), "multiset Jaccard"),
            v7.PAIRED_CHANNEL: (v7.PAIRED_SCALE, "Average similarity of same-category matched furniture",
                                ("all paired edges have zero similarity", "all paired edges have unit similarity"),
                                v7.EDGE_METHOD),
        }
        if channel in numeric:
            identity, meaning, endpoints, method = numeric[channel]
            return EvidenceOutputScale(meaning, scale_id=identity, units="dimensionless",
                                       value_range=(0., 1.), endpoint_meanings=endpoints, normalization_method=method)
        names = {"group_description": "group-description", "composition_comparison": "composition-comparison",
                 "member_form_scale_relations": "member-form-scale-relations"}
        return EvidenceOutputScale("Structured original-member evidence with independent nested states",
                                   scale_id=f"group-form-scale.{names[channel]}/v7")
    is_v5 = schema in (V5_OBSERVATION_SCHEMA, V6_OBSERVATION_SCHEMA)
    implementation, suffix = (v5, "v5") if is_v5 else (v4, "v4")
    numeric = {
        v6.CHANNEL: (
            v6.SCALE, "Trial overall similarity of the original furniture groups",
            ("no supported similarity under the trial rule", "unit composition with no measured form penalty"),
            v6.METHOD),
        "group_member_form_difference": (
            implementation.FORM_DISTANCE_SCALE, "Order-four surface moment distance transported across member distributions",
            ("equal finite moment distributions", "theoretical normalized distance bound"),
            ("centered area moments and continuous horizontal alignment; transport within category"
             if is_v5 else "centered area moments with continuous horizontal alignment, then equal-member transport")),
        V4_SCORE_CHANNELS[0]: (
            implementation.FORM_SIMILARITY_SCALE, "Trial member form similarity of the original groups",
            ("theoretical least similarity on the selected ruler", "zero transported moment distance"),
            "one minus the transported order-four moment distance"),
        V4_SCORE_CHANNELS[1]: (
            implementation.COMPOSITION_SCALE, "Trial composition similarity of the original groups",
            ("zero total edge contribution", "all matched edges contribute one with equal original counts"),
            ("within-category maximum same-family assignment by effective extents divided by larger count"
             if is_v5 else "maximum same-family assignment, then form and named extent closeness divided by larger count")),
    }
    if channel in numeric:
        identity, meaning, endpoints, method = numeric[channel]
        return EvidenceOutputScale(meaning, scale_id=identity, units="dimensionless",
                                   value_range=(0., 1.), endpoint_meanings=endpoints,
                                   normalization_method=method)
    scale_id = {
        "group_description": f"group-form-scale.group-description/{suffix}",
        "composition_comparison": f"group-form-scale.composition-comparison/{suffix}",
        "member_form_scale_relations": f"group-form-scale.member-form-scale-relations/{suffix}",
    }[channel]
    return EvidenceOutputScale("Structured original-member evidence with independent nested states",
                               scale_id=scale_id)


def _spatial(pair, intrinsic_refs, source_ids, provenance, resolved, bindings):
    """Read only current source-bound distance channels, keeping failed refs audit-only."""
    pair_id = _pair_id(pair["group_a"], pair["group_b"])
    rows, external_refs = [], []
    for dependency in resolved:
        binding = bindings.get(dependency.ref, {})
        if binding.get("pair_id") not in {None, pair_id}:
            continue
        accepted = bool(binding.get("accepted") and dependency.channel is not None)
        current = dependency.channel if accepted else None
        status = current.status if current else FieldResultStatus.NOT_AVAILABLE
        if current is not None:
            external_refs.append(dependency.ref)
        rows.append({"reference": _json_value(dependency.ref), "status": status.value,
                     "value": _json_value(current.observation) if current else None,
                     "scale": _json_value(current.scale) if current else None,
                     "package_freshness": dependency.package_freshness,
                     "historical_status": dependency.channel_status.value if dependency.channel_status else None,
                     "binding": binding,
                     "reason": (None if status is FieldResultStatus.COMPUTED else current.explanation)
                     if current else (binding.get("reason") or dependency.explanation or "distance is unavailable")})
    states = [row["status"] for row in rows]
    status = (FieldResultStatus.COMPUTED if states and all(state == "computed" for state in states)
              else FieldResultStatus.PARTIAL if "computed" in states
              else FieldResultStatus(states[0]) if states and len(set(states)) == 1
              else FieldResultStatus.PARTIAL if states else FieldResultStatus.NOT_AVAILABLE)
    observation = {
        "schema": provenance["schema_version"], "group_a": pair["group_a"], "group_b": pair["group_b"],
        "relations_locator": {"package_id": PACKAGE_ID, "output_function": OUTPUT_FUNCTION_ID,
                              "target_identity": pair_id, "channel": "member_form_scale_relations"},
        "position_source_refs": _json_value(intrinsic_refs), "distances": rows,
        "reason": "distance context is absent" if not rows else None,
    }
    return _output(_target(pair_id, pair=True), "spatial_context", observation, status,
                   tuple(intrinsic_refs) + tuple(external_refs), source_ids, provenance)


def _output_records(context, *, pairs=None, bindings=None, version=OUTPUT_FUNCTION_VERSION, runtime=None, prior_memo=None):
    """Compute intrinsic channels once and append independent external spatial references."""
    sources = context.source_envelopes
    records = {}
    for source in sources:
        if source.channel_set != (SOURCE_CHANNEL,):
            raise ValueError("form/scale requires its exact qualified input channel")
        record = next(item for item in source.value["channels"] if item.channel == SOURCE_CHANNEL)
        records[source.target["id"]] = (source, record.observation)
    common = next(iter(records.values()))[1]["context"]
    if any(observation["context"] != common for _, observation in records.values()):
        raise ValueError("form/scale groups must share explicit source/coordinate/recipe facts")
    groups = [AuthoredGroup.from_dict(_json_value(observation["group"])) for _, observation in records.values()]
    members = {}
    for _, observation in records.values():
        for payload in observation["members"]:
            member = _geometry_from_payload(payload)
            if member.member_id in members and _geometry_payload(members[member.member_id]) != _geometry_payload(member):
                raise ValueError("shared original member Analysis substitute facts conflict")
            members[member.member_id] = member
    recipe = kernel.FormScaleRecipe(**common["recipe"])
    implementation, schema = _trial(version)
    quantity_scales = _quantity_scales()
    selection = _representation_source(members)
    if selection:
        quantity_scales.pop(kernel.HEIGHT_SCALE)
        quantity_scales.pop(kernel.EXTENT_SCALE)
        quantity_scales[v7.MEMBER_HEIGHT] = {"units": "m", "value_range": None,
                                             "meaning": "selected surface range along explicit up"}
        quantity_scales[v7.MEMBER_EXTENT] = {"units": "m", "value_range": None,
                                             "meaning": "selected surface horizontal long/short ranges"}
    if implementation:
        source = common["source_identity"]
        # Family namespaces can span revisions. The metric memo binds the entire versioned source.
        source_fingerprint = fingerprint_evidence_dependency(source) if _versioned_source(source) else None
        calculate = {v4: v4.calculate_group_form_scale_v4, v5: v5.calculate_group_form_scale_v5,
                     v7: v7.calculate_group_form_scale_v7}[implementation]
        result = calculate(groups, members, up=common["up"], recipe=recipe, pairs=pairs,
                           runtime=runtime, prior_memo=prior_memo, source_fingerprint=source_fingerprint,
                           **common["numeric_request"])
        quantity_scales.pop(kernel.FORM_SCALE)
        quantity_scales.pop(kernel.SPREAD_SCALE)
        if implementation is v7:
            score_channels = tuple(V7_SCORES)
            quantity_scales[v4.FORM_DISTANCE_SCALE] = {"units": "dimensionless", "value_range": [0., 1.],
                                                       "meaning": "member surface-moment distance"}
        else:
            score_channels = (CHANNELS[2], *V4_SCORE_CHANNELS,
                              *((v6.CHANNEL,) if version == V6_OUTPUT_FUNCTION_VERSION else ()))
        for name in score_channels:
            scale = _trial_scale(name, schema)
            quantity_scales[scale.scale_id] = _json_value(scale)
    else:
        result = kernel.calculate_group_form_scale(groups, members, up=common["up"], recipe=recipe, pairs=pairs)
    provenance = {"algorithm_version": (implementation or kernel).ALGORITHM, "schema_version": schema,
                  "quantity_scales": quantity_scales, "diagnostics": result["diagnostics"],
                  "recipe": result["recipe"], "descriptive_only": True,
                  "representation_source": {"representation_identifier": "Analysis", "substitute_kind": "MassPatch",
                                            "overlap_policy": kernel.OVERLAP_POLICY,
                                            "surface_measure": "overlapping/internal source faces retained; not a union exterior",
                                            "extent_measure": "complete selected Analysis referenced-vertex substitute ranges",
                                            **selection}}
    if implementation:
        provenance["calibration"] = implementation.CALIBRATION
    outputs = []
    for group_id, description in result["groups"].items():
        source = records[group_id][0]
        status = _nested_status(description)
        # Original membership/count remain known even when every substitute quantity is missing.
        if status is not FieldResultStatus.COMPUTED:
            status = FieldResultStatus.PARTIAL
        outputs.append(_output(source.target, "group_description", description, status,
                               (EvidenceChannelReference.from_envelope(source, SOURCE_CHANNEL),),
                               source.source_ids, provenance))
    for pair_id, pair in result["pairs"].items():
        endpoints = [records[pair[key]][0] for key in ("group_a", "group_b")]
        refs = tuple(EvidenceChannelReference.from_envelope(source, SOURCE_CHANNEL) for source in endpoints)
        source_ids = tuple(ref for source in endpoints for ref in source.source_ids)
        target = _target(pair_id, pair=True)
        composition = {"schema": schema, "group_a": pair["group_a"],
                       "group_b": pair["group_b"], **pair["composition"]}
        incomplete = (composition["conclusion"] == "unknown" or
                      (implementation and composition["family_composition"]["conclusion"] == "unknown") or
                      (implementation is v5 and composition["category_composition"]["conclusion"] == "unknown") or
                      (implementation is v7 and composition["category_count_overlap"]["exact"] is None))
        composition_status = FieldResultStatus.PARTIAL if incomplete else FieldResultStatus.COMPUTED
        composition_provenance = {**provenance, "composition_method": kernel.COMPOSITION_METHOD}
        if implementation:
            composition_provenance.update(family_method=v4.FAMILY_METHOD, assignment_method=implementation.ASSIGNMENT_METHOD)
        if implementation in (v5, v7):
            composition_provenance["category_method"] = implementation.CATEGORY_METHOD
        outputs.append(_output(target, "composition_comparison", composition, composition_status,
                               refs, source_ids, composition_provenance))
        if implementation is not v7:
            outputs.append(_output(target, "group_member_form_difference", pair["form"]["value"],
                                   FieldResultStatus(pair["form"]["status"]), refs, source_ids,
                                   {**provenance, "form": pair["form"],
                                    **({"quantity_reason": pair["form"]["reason"]} if implementation else {}),
                                    "relations_locator": {"target_identity": pair_id, "channel": CHANNELS[3]}}))
        relations = {"schema": schema, "group_a": pair["group_a"],
                     "group_b": pair["group_b"], "ratio_direction": "B/A", "relations": pair["relations"]}
        if implementation is v7:
            for name, key in V7_SCORES.items():
                quantity = pair[key]
                outputs.append(_output(target, name, quantity["value"], FieldResultStatus(quantity["status"]),
                                       refs, source_ids, {**provenance, "quantity_reason": quantity["reason"],
                                                          key: quantity}))
        elif implementation:
            for name, key, basis in zip(V4_SCORE_CHANNELS, ("form_similarity", "composition_similarity"),
                                        (CHANNELS[2], CHANNELS[1])):
                quantity = pair[key]
                explanation = {**provenance, "quantity_reason": quantity["reason"],
                               "evidence_locator": {"target_identity": pair_id, "channel": basis}}
                outputs.append(_output(target, name, quantity["value"], FieldResultStatus(quantity["status"]),
                                       refs, source_ids, explanation))
        if version == V6_OUTPUT_FUNCTION_VERSION:
            # Publish the combined reading from the same pair facts and retain its scoring basis.
            overall = v6.overall_similarity(pair)
            outputs.append(_output(target, v6.CHANNEL, overall["value"], FieldResultStatus(overall["status"]),
                                   refs, source_ids, {**provenance, "quantity_reason": overall["reason"],
                                                      "overall_similarity": overall}))
        outputs.append(_output(target, "member_form_scale_relations", relations, _nested_status(relations),
                               refs, source_ids, provenance))
        outputs.append(_spatial(pair, refs, source_ids, provenance, context.resolved_dependencies, bindings or {}))
    return tuple(outputs)


def _raw_package_reference(raw_output, output):
    """Point a processed channel at the exact raw target/channel it transforms."""
    return EvidencePackageChannelReference(
        raw_output.package_id, raw_output.output_identity,
        output.target["identity"], output.channel,
    )


def _normalize_form_quantity(quantity):
    """Add a unit-interval view for one finite cF quantity without changing its raw value."""
    item = _json_value(quantity)
    if not isinstance(item, Mapping):
        return {"value": None, "status": "invalid", "reason": "form quantity is not structured"}
    normalized = dict(item)
    value = item.get("value")
    if item.get("status") == FieldResultStatus.COMPUTED.value and isinstance(value, (int, float)):
        if math.isfinite(float(value)) and 0 <= float(value) <= math.sqrt(2):
            normalized["value"] = float(value) / math.sqrt(2)
            normalized["scale_id"] = STANDARDIZATION_FORM_SCALE_ID
            normalized["normalization"] = "value / sqrt(2); theoretical cF/DF upper bound"
            return normalized
    normalized["value"] = None
    normalized["reason"] = item.get("reason") or "form quantity is unavailable for normalization"
    return normalized


def _standardize_form_scale(raw_output, parameters):
    """Project only form-difference quantities to a reviewed unit interval.

    Dimensions, ratios, composition facts and distance references remain in their
    native declared scales; no threshold, fusion score or distance weighting is
    introduced by this optional processed port.
    """
    del parameters
    outputs = []
    for raw in raw_output.outputs:
        reference = (_raw_package_reference(raw_output, raw),)
        if raw.channel == "group_member_form_difference":
            value = raw.observation
            usable = (raw.status in {FieldResultStatus.COMPUTED, FieldResultStatus.PARTIAL}
                      and isinstance(value, (int, float)) and math.isfinite(float(value)))
            observation = (float(value) / math.sqrt(2) if usable else None)
            status = raw.status if usable else (FieldResultStatus.PARTIAL if raw.status is FieldResultStatus.PARTIAL
                                                else raw.status)
            outputs.append(EvidenceOutputChannel(
                target=raw.target, channel="standardized_group_member_form_difference",
                observation=observation, status=status,
                scale=EvidenceOutputScale(
                    meaning="Dimensionless group form difference on the fixed theoretical cF/DF bound",
                    scale_id=STANDARDIZATION_FORM_SCALE_ID,
                    units="dimensionless", value_range=(0., 1.),
                    endpoint_meanings=("zero finite normalized form difference",
                                       "theoretical cF/DF upper bound"),
                    normalization_method="value / sqrt(2); no threshold or cross-channel fusion",
                ),
                derived_from=reference, source_ids=raw.source_ids,
                provenance={"method": "form_difference_bound_normalization",
                            "algorithm_version": STANDARDIZATION_PROCESSOR_VERSION,
                            "source_scale_id": raw.scale.scale_id,
                            "theoretical_upper_bound": math.sqrt(2),
                            "preserves_native_scales": True},
                explanation=("Raw DF is unavailable; no normalized value was manufactured."
                             if observation is None else ""),
            ))
        elif raw.channel == "member_form_scale_relations":
            observation = _json_value(raw.observation)
            usable = raw.status in {FieldResultStatus.COMPUTED, FieldResultStatus.PARTIAL}
            if usable and isinstance(observation, Mapping):
                observation = dict(observation)
                rows = []
                for row in observation.get("relations", ()):
                    normalized_row = dict(row)
                    if isinstance(row, Mapping) and "cF" in row:
                        normalized_row["cF_normalized"] = _normalize_form_quantity(row["cF"])
                    rows.append(normalized_row)
                observation["relations"] = rows
                observation["normalization"] = {
                    "form_quantity": "cF / sqrt(2)",
                    "theoretical_upper_bound": math.sqrt(2),
                    "dimensions_and_ratios": "preserved in native declared scales",
                }
            elif not usable:
                observation = None
            outputs.append(EvidenceOutputChannel(
                target=raw.target, channel="standardized_member_form_scale_relations",
                observation=observation, status=raw.status,
                scale=EvidenceOutputScale(
                    meaning="Structured member form/scale relations with cF unit-interval view",
                    scale_id="group-form-scale.member-form-scale-relations-standardized/v1",
                    normalization_method="nested cF values divided by sqrt(2); H/L/W and B/A ratios unchanged",
                ),
                derived_from=reference, source_ids=raw.source_ids,
                provenance={"method": "member_relation_form_normalization",
                            "algorithm_version": STANDARDIZATION_PROCESSOR_VERSION,
                            "theoretical_upper_bound": math.sqrt(2),
                            "preserves_native_scales": True},
                explanation=("Some nested cF values remain unavailable; native quantities are retained."
                             if raw.status is not FieldResultStatus.COMPUTED else ""),
            ))
    return tuple(outputs)


def build_group_form_scale_standardization_processor():
    """Configure the opt-in processed port for independent form-value normalization."""
    return EvidenceOutputProcessor(
        function_id=STANDARDIZATION_PROCESSOR_ID,
        version=STANDARDIZATION_PROCESSOR_VERSION,
        function=_standardize_form_scale,
    )


def build_group_form_scale_evidence_package(*, output_processor: EvidenceOutputProcessor | None = None,
                                            version=None):
    """Return the explicitly selected raw publisher and compatible processed port."""
    version = OUTPUT_FUNCTION_VERSION if version is None else version
    if version != OUTPUT_FUNCTION_VERSION and _trial(version)[0] is None:
        raise ValueError("unsupported Form + Scale output function version")
    if (version != OUTPUT_FUNCTION_VERSION and output_processor is not None
            and output_processor.function_id == STANDARDIZATION_PROCESSOR_ID):
        raise ValueError("the legacy Form + Scale normalization processor requires v3")
    return EvidencePackage(PACKAGE_ID, OUTPUT_FUNCTION_ID, version,
                           output_function=None, context_output_function=partial(_output_records, version=version),
                           output_processor=output_processor)


def _versioned_source(source_identity):
    """Require revision facts before accepting external distance as current context."""
    if not isinstance(source_identity, Mapping):
        return False
    return bool(source_identity.get("sha256") or source_identity.get("revision")
                or source_identity.get("content_fingerprint")
                or any(_versioned_source(value) for value in source_identity.values() if isinstance(value, Mapping)))


def _distance_member_binding(group, members, audit):
    """Resolve exactly one identity per authored member, excluding geometry references.

    Native distance preserves declared group.member_refs. A source object's explicit
    id/source_id pair can additionally register a member alias; the broad substitute
    source_refs list cannot, because it also contains representations and parts.
    Exact normalized membership rejects omitted, extra, duplicated or ambiguous
    identities instead of admitting a subset of the original members.
    """
    aliases = {}
    for member_id in group.member_refs:
        aliases.setdefault(member_id, set()).add(member_id)
        source = members[member_id].provenance.get("source_object")
        if isinstance(source, Mapping) and source.get("id") == member_id:
            alias = source.get("source_id")
            if isinstance(alias, str) and alias:
                aliases.setdefault(alias, set()).add(member_id)
    refs = audit.get(group.id, {}).get("source_refs", ())
    normalized = []
    if not isinstance(refs, (list, tuple)):
        return {"accepted": False, "reason": "distance member references are not an identity sequence"}
    for ref in refs:
        candidates = aliases.get(ref, ()) if isinstance(ref, str) else ()
        if len(candidates) != 1:
            return {"accepted": False, "reason": "distance contains an unknown or ambiguous original member identity"}
        normalized.append(next(iter(candidates)))
    if sorted(normalized) != sorted(group.member_refs):
        return {"accepted": False, "reason": "distance does not retain each original member exactly once"}
    return {"accepted": True, "reason": None, "distance_refs": list(refs),
            "original_member_ids": sorted(group.member_refs), "normalized_member_ids": sorted(normalized),
            "method": "exact authored member IDs or explicit source_object.id/source_id aliases"}


def _distance_bindings(dependencies, groups, members, query, source_identity):
    """Authenticate existing combined raw distance sources beyond target names/freshness.

    Independent semantic ports can omit document revision in their registration.
    This first producer accepts the existing combined source path with its full
    source-identity fingerprint and keeps unsupported bindings audit-only.
    """
    bindings = {}
    expected_source = fingerprint_evidence_dependency(source_identity)
    original_groups = {group.id: group for group in groups}
    for dependency in dependencies:
        upstream = dependency.source_output
        for ref in dependency.channels:
            binding = {"pair_id": None, "accepted": False, "reason": "unsupported or missing combined raw distance source"}
            bindings[ref] = binding
            if (upstream is None or dependency.package_id != "group-walk-distance"
                    or upstream.output_function != "group_walk_distance"
                    or upstream.output_function_version != "group-walk-distance-output/2"
                    or ref.port != "raw" or ref.channel not in {"euclidean_distance", "path_distance"}):
                continue
            output = next((item for item in upstream.outputs if item.target["identity"] == ref.target_identity
                           and item.channel == ref.channel), None)
            if output is None:
                continue
            observation = output.observation if isinstance(output.observation, Mapping) else {}
            ids = observation.get("group_ids", ())
            if len(ids) != 2 or any(identity not in original_groups for identity in ids) or ids[0] == ids[1]:
                binding["reason"] = "distance endpoints are not this original group scope"
                continue
            binding["pair_id"] = _pair_id(*ids)
            candidates = []
            for derived in output.derived_from:
                if not isinstance(derived, EvidenceChannelReference) or derived.channel != "group_distance_observation":
                    continue
                for source in upstream.source_envelopes:
                    if source.cache_identity["identity"] == derived.result_identity and source.target["identity"] == derived.target_identity:
                        candidates.append(source)
            if len(candidates) != 1:
                continue
            source = candidates[0]
            record = next(item for item in source.value["channels"] if item.channel == "group_distance_observation")
            original = record.observation
            audit = original.get("geometry_audit", {})
            member_bindings = {identity: _distance_member_binding(original_groups[identity], members, audit)
                               for identity in ids}
            if (not _versioned_source(source_identity)
                    or source.cache_identity["source_fingerprint"] != expected_source
                    or source.provenance.get("dependency_fingerprints", {}).get("source") != expected_source):
                binding["reason"] = "distance does not bind this complete revisioned source identity"
            elif (source.query.frame != query.frame or _json_value(source.query.plane) != _json_value(query.plane)
                  or source.query.domain_id is not None or source.query.height_band is not None):
                binding["reason"] = "distance query does not bind the same full-height original-group frame and plane"
            elif set(original.get("group_ids", ())) != set(ids):
                binding["reason"] = "distance output endpoints conflict with its original source"
            elif any(not item["accepted"] for item in member_bindings.values()):
                binding.update(reason="distance original member identity binding failed", member_bindings=member_bindings)
            else:
                binding.update(accepted=True, reason=None,
                               source_result_identity=source.cache_identity["identity"],
                               source_fingerprint=expected_source, member_bindings=member_bindings)
    return bindings


def _inputs(groups, members, *, up, recipe, query, plane, source_identity, numeric_request=None,
            version=OUTPUT_FUNCTION_VERSION):
    """Validate and bind only each group's geometry plus common execution context."""
    if not isinstance(recipe, kernel.FormScaleRecipe):
        raise TypeError("recipe must be a FormScaleRecipe")
    if not isinstance(source_identity, Mapping) or not source_identity:
        raise ValueError("source_identity must contain explicit source facts")
    if not isinstance(query, FieldQuery) or not query.frame:
        raise ValueError("query must name the explicit common frame")
    if _json_value(query.plane) != plane.to_dict() or query.domain_id is not None or query.height_band is not None:
        raise ValueError("query must bind the exact selected plane and complete Analysis substitute scope")
    vector = np.asarray(up, dtype=float)
    if vector.shape != (3,) or not np.isfinite(vector).all() or abs(float(np.linalg.norm(vector)) - 1) > 1e-12:
        raise ValueError("up must be an explicit finite unit vector")
    if not groups or any(not isinstance(group, AuthoredGroup) or group.group_role not in {"furniture", "furniture_group"} for group in groups):
        raise ValueError("groups must contain original authored furniture groups")
    if len({group.id for group in groups}) != len(groups):
        raise ValueError("original group identities must be unique")
    if not isinstance(members, Mapping):
        raise TypeError("members must map original IDs to MemberGeometry")
    retained = {}
    for member_id in sorted({ref for group in groups for ref in group.member_refs}):
        geometry = members.get(member_id)
        if geometry is None:
            geometry = kernel.MemberGeometry(member_id, (), None, None, (member_id,), False,
                                     {"qualification_reason": "original member Analysis substitute is missing", "frame": query.frame})
        if not isinstance(geometry, kernel.MemberGeometry) or member_id != geometry.member_id:
            raise ValueError("member mapping keys must match original MemberGeometry identities")
        qualification = geometry.provenance.get("geometry_qualification")
        preflight = isinstance(qualification, Mapping) and qualification.get("version") == FORM_SELECTION
        if preflight and (version != V7_OUTPUT_FUNCTION_VERSION or not numeric_request
                          or qualification["source_sha256"] != numeric_request["source_namespace"]
                          or qualification["frame"] != query.frame):
            raise ValueError("preflight Form selection requires v7 on the qualified revision and frame")
        # Nominal identity needs its own evidence even when no Analysis substitute geometry exists.
        if geometry.variant_ref is not None and (not isinstance(qualification, Mapping)
                                            or qualification.get("variant_qualified") is not True
                                            or qualification.get("variant_ref") != geometry.variant_ref
                                            or not qualification.get("variant_evidence")):
            raise ValueError("variant_ref requires positive explicit variant qualification")
        if geometry.meshes:
            reason = _qualification_reason(qualification, geometry.meshes, frame=query.frame, member_id=member_id)
            if not reason and (qualification["complete"] != geometry.complete
                               or set(qualification["source_refs"]) != set(geometry.source_refs)):
                reason = "Analysis substitute qualification conflicts with completeness or source references"
            if reason:
                if numeric_request is None or preflight:
                    raise ValueError(reason)
                geometry = replace(geometry, meshes=(), complete=False,
                                   provenance={**geometry.provenance, GEOMETRY_FAILURE: reason})
        retained[member_id] = geometry
    common = {"up": vector.tolist(), "recipe": asdict(recipe), "frame": query.frame,
              "analysis_plane": plane.to_dict(), "source_identity": _json_value(source_identity)}
    if numeric_request is None:
        algorithm, schema = kernel.ALGORITHM, OBSERVATION_SCHEMA
        common.update(_methods(recipe))
    else:
        implementation, schema = _trial(version)
        algorithm = implementation.ALGORITHM
        common.update(_trial_methods(recipe, implementation), numeric_request=numeric_request)
        selection = _representation_source(retained)
        if selection:
            common["sampling_method"].update(selection)
            common["solver_methods"]["dimension_method"] = v7.MEMBER_DIMENSIONS
    sources = []
    for group in sorted(groups, key=lambda item: item.id):
        target = _target(group.id)
        observation = {"group": group.to_dict(), "members": [_geometry_payload(retained[key]) for key in sorted(group.member_refs)],
                       "context": common}
        identity = build_field_result_cache_identity(
            target=target, query=query, channel_declarations=({"channel": SOURCE_CHANNEL, "polarity": "descriptive"},),
            input_fingerprint=fingerprint_evidence_dependency(observation),
            source_fingerprint=fingerprint_evidence_dependency(source_identity),
            recipe_fingerprint=fingerprint_evidence_dependency({
                "recipe": asdict(recipe), "sampling_method": common["sampling_method"],
                "solver_methods": common["solver_methods"]}),
            algorithm_version=algorithm, schema_version=schema)
        source_ids = tuple(sorted({group.id, *group.member_refs,
                                   *([group.source_id] if group.source_id else []),
                                   *(ref for member_id in group.member_refs for ref in retained[member_id].source_refs),
                                   *(retained[member_id].provenance["geometry_qualification"]["substitute_object_id"]
                                     for member_id in group.member_refs
                                     if isinstance(retained[member_id].provenance.get("geometry_qualification"), Mapping)
                                     and isinstance(retained[member_id].provenance["geometry_qualification"].get("substitute_object_id"), str))}))
        provenance = {"algorithm_version": algorithm, "schema_version": schema}
        sources.append(FieldResultEnvelope(target, query, FieldResultStatus.COMPUTED, (SOURCE_CHANNEL,),
                       {"channels": (EvidenceChannelRecord(SOURCE_CHANNEL, True, "descriptive", observation,
                                                            source_ids=source_ids, provenance=provenance),)},
                       source_ids=source_ids, provenance=provenance, cache_identity=identity))
    return tuple(sources), retained, common


def _run_group_form_scale_intrinsic(groups, members, *, up, recipe, parameter_sources,
                                 query, source_identity, cache_path=None, spatial_context=None,
                                 analysis_context=None, package_planes=None, pairs=None,
                                 output_processor: EvidenceOutputProcessor | None = None,
                                 require_raw_cache_hit: bool = False, version=None,
                                 numeric_mode=None, numeric_pairs=(), prior_memo=None, dimension_policy=None):
    """Own qualified input publication, versioned pair requests and shared raw receipt reuse."""
    groups = tuple(groups)
    context = resolve_package_analysis_context((), analysis_context=analysis_context, package_planes=package_planes)
    version = OUTPUT_FUNCTION_VERSION if version is None else version
    package = build_group_form_scale_evidence_package(output_processor=output_processor, version=version)
    implementation, schema = _trial(version)
    if prior_memo is not None and not isinstance(prior_memo, v4.MetricMemo):
        raise TypeError("prior_memo must be a Form + Scale metric memo")
    if not implementation and (numeric_mode is not None or numeric_pairs or prior_memo is not None):
        raise ValueError("explicit numeric requests require Form + Scale v4 or later")
    if implementation is not v5 and dimension_policy is not None:
        raise ValueError("dimension_policy requires Form + Scale v5 or v6")
    if not groups or any(not isinstance(group, AuthoredGroup) for group in groups):
        raise ValueError("groups must contain original authored furniture groups")
    if not isinstance(source_identity, Mapping):
        raise ValueError("source_identity must contain explicit source facts")
    if not isinstance(members, Mapping):
        raise ValueError("members must map original IDs to MemberGeometry")
    ids = {group.id for group in groups}
    selected = list(combinations(sorted(ids), 2)) if pairs is None else list(pairs)
    if any(not isinstance(pair, (tuple, list)) or len(pair) != 2 or pair[0] == pair[1]
           or any(identity not in ids for identity in pair) for pair in selected):
        raise ValueError("pairs must select two distinct scoped original group IDs")
    selected = sorted({tuple(sorted(pair)) for pair in selected})
    numeric_request = None
    runtime = {}
    if implementation:
        if any(not isinstance(item, kernel.MemberGeometry) or item.member_id != key
               for key, item in members.items()):
            raise ValueError("member mapping keys must match original MemberGeometry identities")
        namespace = source_identity.get("sha256") or source_identity.get("family_namespace")
        if namespace is not None and (not isinstance(namespace, str) or not namespace.strip()):
            raise ValueError("source family namespace must be a nonempty string")
        mode = "auto" if numeric_mode is None else numeric_mode
        extra = v4._pairs(numeric_pairs, ids)
        request = dict(source_namespace=namespace, numeric_mode=mode, pairs=selected, numeric_pairs=extra)
        if implementation is v5:
            policy = v5.validate_dimension_policy(dimension_policy)
            *_, dimensions, surfaces = v5.plan_requests(groups, members, **request, dimension_policy=policy)
            needed = dimensions | surfaces
        else:
            *_, needed = implementation.plan_requests(groups, members, **request)
        # Keep original metadata in the label path without materializing unused mesh bytes.
        members = {key: replace(item, meshes=(), complete=False) if key not in needed and item.meshes else item
                   for key, item in members.items()}
        numeric_request = {"source_namespace": namespace, "numeric_mode": mode,
                           "numeric_pairs": [list(pair) for pair in extra]}
        if implementation is v5:
            numeric_request["dimension_policy"] = policy
    sources, retained, common = _inputs(groups, members, up=up, recipe=recipe, query=query,
                                        plane=context.primary_plane, source_identity=source_identity,
                                        numeric_request=numeric_request, version=version)
    dependencies = tuple(spatial_context or ())
    if any(not isinstance(item, EvidencePackageDependency) for item in dependencies):
        raise TypeError("spatial_context must contain typed EvidencePackageDependency records")
    bindings = _distance_bindings(dependencies, groups, retained, query, source_identity)
    methods = {key: common[key] for key in ("sampling_method", "solver_methods")}
    channels = {V6_OUTPUT_FUNCTION_VERSION: V6_CHANNELS, V7_OUTPUT_FUNCTION_VERSION: V7_CHANNELS}.get(
        version, V4_CHANNELS if implementation else CHANNELS)
    algorithm = (implementation or kernel).ALGORITHM
    dependency_facts = [{"package_id": item.package_id, "output_identity": item.output_identity,
                         "package_freshness": item.package_freshness, "channels": _json_value(item.channels),
                         "payload_fingerprint": (serialize_evidence_package_output(item.source_output)["payload_fingerprint"]
                                                 if item.source_output is not None else None)} for item in dependencies]
    values = {**asdict(recipe), "coordinate_context": {key: common[key] for key in ("up", "frame", "analysis_plane")},
              "geometry_qualification": {key: {"source_refs": list(geometry.source_refs), "complete": geometry.complete,
                                           "meshes": [{"id": mesh.id, "source_representation_id": mesh.source_representation_id,
                                                       "units": mesh.units, "tessellation_settings": _json_value(mesh.tessellation_settings),
                                                       "local_to_world_provenance": _json_value(mesh.local_to_world_provenance)}
                                                      for mesh in geometry.meshes],
                                           "provenance": _json_value(geometry.provenance)} for key, geometry in retained.items()},
              "scope": {"group_ids": sorted(ids), "pair_selection": "all_unordered" if pairs is None else "explicit",
                        "pairs": [list(pair) for pair in selected], "spatial_context": dependency_facts,
                        "spatial_bindings": [{"reference": _json_value(ref), **binding} for ref, binding in bindings.items()]},
              **methods}
    if implementation:
        values["scope"]["numeric_request"] = numeric_request
    parameters = PARAMETER_SCHEMA.capture_calculated(values, sources=parameter_sources)
    package = replace(package, context_output_function=partial(
        _output_records, pairs=None if pairs is None else selected, bindings=bindings, version=version,
        runtime=runtime, prior_memo=prior_memo))
    contract = build_evidence_package_contract(
        package_id=PACKAGE_ID, package_schema=schema, producer=__name__,
        target_ids=tuple(sorted(ids | {_pair_id(*pair) for pair in selected})),
        dependencies={"scene": fingerprint_evidence_dependency(source_identity),
                      "model": fingerprint_evidence_dependency(sources),
                      "source": fingerprint_evidence_dependency([source.cache_identity for source in sources]),
                      "plane": fingerprint_evidence_dependency(context.primary_plane.to_dict()),
                      "recipe": fingerprint_evidence_dependency(parameters.identity_payload()),
                      "query": fingerprint_evidence_dependency(query),
                      "channels": fingerprint_evidence_dependency(channels)},
        algorithm_version=algorithm, schema_version=schema, parameter_snapshot=parameters)
    cache_key = contract["package_identity"]
    cached = load_raw_entry(cache_path, cache_key=cache_key, contract=contract, package=package) if cache_path is not None else None
    expected_sources = tuple(sorted(sources, key=lambda source: source.cache_identity["identity"]))
    hit = cached is not None and cached.raw_output.source_envelopes == expected_sources
    if require_raw_cache_hit and not hit:
        raise ValueError("Form + Scale replay requires a current raw cache hit")
    cache_status = evaluate_evidence_package_freshness(cached_contract=cached.cached_contract if hit else None,
                                                     current_contract=contract)
    if hit:
        cache_status.update(parameter_status=dict(cached.parameter_status), reuse_origin=dict(cached.reuse_origin))
    raw = cached.raw_output if hit else package.evaluate(sources, dependencies=dependencies, analysis_context=context)
    if cache_path is not None and not hit:
        save_raw_output(cache_path, cache_key=cache_key, contract=contract, raw_output=raw)
    status = evaluate_evidence_package_freshness(cached_contract=contract, current_contract=contract)
    processed_output, processed_lookup = None, None
    if output_processor is not None:
        processed_path = (None if cache_path is None else Path(cache_path).parent /
                          ("processed-" + processed_cache_key(raw, output_processor) + ".json"))
        processed_lookup = (load_processed_entry(processed_path, raw_output=raw, processor=output_processor)
                            if processed_path is not None and status["freshness"] == "fresh" else None)
        processed_output = (processed_lookup.processed_output if processed_lookup is not None else
                            package.process_output(raw, package_freshness=status["freshness"],
                                                    analysis_context=context))
        if processed_path is not None and processed_lookup is None and processed_output.error_code is None:
            save_processed_output(processed_path, processed_output)
        if processed_lookup is not None:
            cache_status["processed_parameter_status"] = (
                None if processed_lookup.parameter_status is None else dict(processed_lookup.parameter_status))
            cache_status["processed_reuse_origin"] = dict(processed_lookup.reuse_origin)
    return {"raw_output": raw, "processed_output": processed_output, "contract": contract, "status": status,
            "cache_key": cache_key, "cache_hit": hit, "cache_status": cache_status,
            "processed_cache_hit": processed_lookup is not None,
            "package_freshness": status["freshness"], "analysis_context": context,
            **({"runtime": runtime} if implementation else {})}


def run_group_form_scale_package_from_retained_facts(groups, members, **options):
    """Replay historical qualified inputs with an explicit non-current wrapper."""
    from .current_scope_entry import label_result
    return label_result(_run_group_form_scale_intrinsic(groups, members, **options), "historical")


def run_group_form_scale_package(groups=None, members=None, *, current_owner, **options):
    """Revalidate Body admission before obtaining Analysis members or planning pairs."""
    from .current_scope_entry import REFERENCE_SCOPE, label_result, revalidate_entry_owner, require_same_facts, scoped_identity
    from .group_form_scale_scene_input import _form_scale_scene_inputs_intrinsic
    scope = revalidate_entry_owner(current_owner)
    if options.get("analysis_context") is None and options.get("package_planes") is None:
        options["analysis_context"] = scope.metric_scene.context
    current_context = resolve_package_analysis_context((), analysis_context=options.get("analysis_context"),
        package_planes=options.get("package_planes"))
    plane = scope.metric_scene.context.analysis_plane
    if current_context.planes != (plane,):
        raise ValueError("Form + Scale package plane differs from current scope plane")
    query = options.get("query")
    if not isinstance(query, FieldQuery) or _json_value(query.plane) != plane.to_dict():
        raise ValueError("Form + Scale query plane differs from current scope plane")
    prepare = getattr(current_owner, "prepare_form_scale_qualification", None)
    if not callable(prepare):
        raise ValueError("current Form + Scale requires source-owned Analysis qualification")
    expected_groups, expected_members = _form_scale_scene_inputs_intrinsic(
        scope.metric_scene, geometry_qualification=prepare(scope))
    if groups is not None:
        require_same_facts(tuple(groups), expected_groups, "Form + Scale groups differ from current originals")
    if members is not None:
        require_same_facts(members, expected_members, "Form + Scale Analysis members differ from current facts")
    supplied_identity = options.pop("source_identity", None)
    identity = scoped_identity(scope, compact_scope=REFERENCE_SCOPE)
    if options.get("version") in ("4", "5", "6", "7"):
        # A scene fingerprint binds this evaluation, whereas category and
        # family assertions belong to the independently observed source model.
        prepare_namespace = getattr(current_owner, "prepare_form_scale_namespace", None)
        if callable(prepare_namespace):
            namespace = prepare_namespace(scope)
            if namespace is not None:
                identity["family_namespace"] = namespace
    if supplied_identity is not None:
        require_same_facts(supplied_identity, identity, "Form + Scale source identity differs from current scope")
    return label_result(_run_group_form_scale_intrinsic(expected_groups, expected_members,
        source_identity=identity, **options), "current", scope)


__all__ = ["PACKAGE_ID", "SOURCE_CHANNEL", "CHANNELS", "PARAMETER_SCHEMA",
           "STANDARDIZATION_PROCESSOR_ID", "STANDARDIZATION_PROCESSOR_VERSION",
           "STANDARDIZATION_FORM_SCALE_ID",
           "build_group_form_scale_evidence_package", "build_group_form_scale_standardization_processor",
           "run_group_form_scale_package", "run_group_form_scale_package_from_retained_facts"]

