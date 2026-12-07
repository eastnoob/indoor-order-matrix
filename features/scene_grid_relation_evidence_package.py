"""Authenticate an existing Grid publication and cache one raw scene relation."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

from . import group_grid_alignment_evidence_package as upstream
from . import scene_grid_relation as kernel
from .evidence_package_storage import (
    load_processed_entry, load_raw_entry, processed_cache_key, save_processed_output, save_raw_output,
)
from .field_core import (
    EvidenceChannelRecord, EvidenceChannelReference, EvidenceOutputChannel, EvidenceOutputScale,
    EvidencePackage, EvidencePackageChannelReference, EvidencePackageDependency,
    EvidenceOutputProcessor, EvidencePackageOutput, FieldQuery, FieldResultEnvelope, FieldResultStatus, _json_value,
    build_evidence_package_contract, build_field_result_cache_identity, evaluate_evidence_package_freshness,
    fingerprint_evidence_dependency, serialize_evidence_package_output,
)
from .group_distance import GroupProjection
from .package_analysis_context import resolve_package_analysis_context
from .scene_contract import AnalysisPlane, AuthoredGrid, AuthoredGridAxis

PACKAGE_ID = "scene-grid-relation"
PACKAGE_SCHEMA = "scene-grid-relation-package/v1"
OUTPUT_FUNCTION_ID = "whole_scene_finite_grid_relations"
OUTPUT_FUNCTION_VERSION = "whole-scene-finite-grid-relations/1"
SOURCE_CHANNEL = "scene_relation_context"


def _authenticate(grid_result, current_grid_sources, current_grid_contract, context):
    """Bind caller-authenticated current facts before looking up any scene receipt.

    The caller establishes original IFC currentness (for example through strict
    Grid replay). This adapter checks that handoff; it does not reopen the IFC.
    """
    if not isinstance(grid_result, Mapping):
        raise TypeError("grid_result must be an authenticated Grid run result")
    raw = grid_result.get("raw_output")
    if (not isinstance(raw, EvidencePackageOutput) or raw.package_id != upstream.PACKAGE_ID
            or raw.output_function != upstream.OUTPUT_FUNCTION_ID
            or raw.output_function_version != upstream.OUTPUT_FUNCTION_VERSION):
        raise ValueError("upstream must be the current existing Grid package producer")
    status = grid_result.get("status", {})
    if (status.get("freshness") != "fresh" or status.get("recompute_required") is not False
            or grid_result.get("package_freshness") != "fresh"):
        raise ValueError("upstream Grid package must be currently fresh")
    sources = tuple(sorted(current_grid_sources, key=lambda source: source.cache_identity["identity"]))
    if not sources or sources != raw.source_envelopes:
        raise ValueError("upstream Grid sources differ from independently current sources")
    freshness = evaluate_evidence_package_freshness(
        cached_contract=grid_result.get("contract"), current_contract=current_grid_contract)
    if freshness["freshness"] != "fresh":
        raise ValueError("upstream Grid contract differs from the independently current contract")
    inputs = upstream._geometry_inputs(sources)
    common = inputs[0][1]["context"]
    if any(observation["context"] != common for _, observation in inputs):
        raise ValueError("upstream Grid groups must share one context")
    groups = tuple(GroupProjection(**_json_value(observation["group"])) for _, observation in inputs)
    completeness = {source.target["id"]: observation["body_complete"] for source, observation in inputs}
    if any(source.target != {"kind": "furniture_group", "id": group.group_id, "identity": group.group_id}
           for (source, _), group in zip(inputs, groups)):
        raise ValueError("Grid group/target identity binding is invalid")
    members = [member for group in groups for member in group.source_refs]
    if (any(not group.source_refs for group in groups)
            or any(not isinstance(member, str) or not member.strip() for member in members)
            or len(set(members)) != len(members)):
        raise ValueError("group member declarations must be unique nonempty identities")
    query = inputs[0][0].query
    if any(source.query != query for source, _ in inputs):
        raise ValueError("Grid groups must share the current query")
    plane = AnalysisPlane.from_dict(_json_value(common["analysis_plane"]))
    if plane != context.primary_plane:
        raise ValueError("upstream Grid plane differs from the current selected plane")
    axis_sources = tuple(source for source in sources if "overall_group_axis" in source.channel_set)
    # Rebuild only source envelopes, using the existing admission gates;
    # neither the Grid geometry kernel nor PCA is recalculated here.
    expected_sources = upstream._source_envelopes(
        AuthoredGrid.from_dict(_json_value(common["grid"])),
        tuple(AuthoredGridAxis.from_dict(_json_value(axis)) for axis in common["axes"]),
        groups, axis_sources, query=query, plane=plane, source_identity=common["source_identity"],
        reference_provenance=common["reference_provenance"], body_provenance=common["body_provenance"],
        origin_offset=tuple(common["origin_offset"]), group_completeness=completeness,
        integration_max_triangles=common["integration_max_triangles"],
    )
    if sources != tuple(sorted(expected_sources, key=lambda source: source.cache_identity["identity"])):
        raise ValueError("upstream Grid source identities do not bind current group/Body/context facts")
    parameters = upstream.PARAMETER_SCHEMA.resolve({"integration_max_triangles": common["integration_max_triangles"]})
    recipe = {"kernel": upstream.kernel.ALGORITHM_VERSION, "publication": upstream.OUTPUT_FUNCTION_VERSION,
              "channels": upstream.kernel.CHANNELS, "parameters": parameters.identity_payload()}
    expected_dependencies = {
        "scene": fingerprint_evidence_dependency(common["source_identity"]),
        "plane": fingerprint_evidence_dependency(plane.to_dict()), "query": fingerprint_evidence_dependency(query),
        "recipe": fingerprint_evidence_dependency(recipe), "channels": fingerprint_evidence_dependency(upstream.kernel.CHANNELS)}
    dependencies = {item["name"]: item["fingerprint"] for item in current_grid_contract["dependencies"]}
    # Existing Grid model/source digests retain original PCA input order, which
    # sorted saved sources cannot recover. Their authentication is the explicit
    # current contract/source equality above; other bindings remain checkable.
    if (any(dependencies[name] != value for name, value in expected_dependencies.items())
            or current_grid_contract["package_id"] != upstream.PACKAGE_ID
            or current_grid_contract["package_schema"] != upstream.PACKAGE_SCHEMA
            or current_grid_contract["producer"] != upstream.__name__
            or current_grid_contract["algorithm_version"] != upstream.OUTPUT_FUNCTION_VERSION
            or current_grid_contract["schema_version"] != upstream.PACKAGE_SCHEMA
            or set(current_grid_contract["target_ids"]) != {group.group_id for group in groups}):
        raise ValueError("upstream Grid contract does not bind supplied current facts")
    expected_keys = {(group.group_id, channel) for group in groups for channel in upstream.kernel.CHANNELS}
    if {(output.target["identity"], output.channel) for output in raw.outputs} != expected_keys:
        raise ValueError("upstream Grid output must retain the complete group/channel scope")
    for output in raw.outputs:
        if (output.target["kind"] != "furniture_group" or output.target["id"] != output.target["identity"]
                or output.provenance.get("algorithm_version") != upstream.kernel.ALGORITHM_VERSION
                or _json_value(output.provenance.get("analysis_plane")) != plane.to_dict()
                or _json_value(output.provenance.get("query")) != _json_value(query)):
            raise ValueError("upstream Grid output source/plane/query binding is invalid")
    grid_references = tuple(output.observation["reference"] for output in raw.outputs
                            if output.channel == "grid_reference")
    reference = grid_references[0]
    if (any(item != reference for item in grid_references)
            or reference["grid_id"] != common["grid"]["id"]
            or reference["source_id"] != common["grid"]["source_id"]
            or _json_value(reference["analysis_plane"]) != _json_value(common["analysis_plane"])
            or reference["origin_offset"] != common["origin_offset"]
            or reference["selection_provenance"] != common["reference_provenance"]
            or reference["source_provenance"] != common["grid"]["provenance"]):
        raise ValueError("upstream finite Grid reference differs from the current context")
    return raw, sources, groups, completeness, {**_json_value(common), "query": _json_value(query)}


def build_scene_grid_relation_evidence_package(*, scene_id, grid_output, grid_context,
                                              group_completeness, scene_source, domain_binding=None,
                                              output_processor: EvidenceOutputProcessor | None = None) -> EvidencePackage:
    """Build the unchanged raw publication with an explicitly optional processed port."""
    if not isinstance(scene_id, str) or not scene_id.strip():
        raise ValueError("scene_id must explicitly identify the layout_scene")

    def output_records(package_input):
        """Retain all upstream channels and publish exactly one scene relation."""
        expected = tuple(sorted((*grid_output.source_envelopes, scene_source),
                                key=lambda source: source.cache_identity["identity"]))
        if (tuple(sorted(package_input.source_envelopes, key=lambda source: source.cache_identity["identity"])) != expected
                or not package_input.resolved_dependencies
                or any(item.package_freshness != "fresh" for item in package_input.resolved_dependencies)):
            raise ValueError("scene publication requires its exact fresh Grid dependency")
        groups = tuple(GroupProjection(**_json_value(observation["group"]))
                       for _, observation in upstream._geometry_inputs(package_input.source_envelopes))
        relation = kernel.calculate_scene_grid_relation(groups, grid_output, grid_context=grid_context,
            group_completeness=group_completeness, domain_binding=domain_binding)
        return (EvidenceOutputChannel(
            target={"kind": "layout_scene", "id": scene_id, "identity": scene_id}, channel=kernel.CHANNEL,
            observation=relation, status=FieldResultStatus.COMPUTED,
            scale=EvidenceOutputScale(meaning="Descriptive finite-Grid, whole-Body and centroid-anchor relationships"),
            derived_from=(EvidenceChannelReference.from_envelope(scene_source, SOURCE_CHANNEL),
                          *(item.ref for item in package_input.resolved_dependencies)),
            source_ids=tuple(sorted({identity for source in package_input.source_envelopes for identity in source.source_ids})),
            provenance={"algorithm_version": kernel.ALGORITHM_VERSION, "schema_version": PACKAGE_SCHEMA,
                        "analysis_plane": grid_context["analysis_plane"], "query": grid_context["query"],
                        "descriptive_only": True, "processing_enabled": False}),)

    return EvidencePackage(package_id=PACKAGE_ID, output_function_id=OUTPUT_FUNCTION_ID,
        output_function_version=OUTPUT_FUNCTION_VERSION, output_function=None, context_output_function=output_records,
        output_processor=output_processor)


def _run_scene_grid_relation_intrinsic(grid_result, *, scene_id, current_grid_sources, current_grid_contract,
                                   domain_binding=None, analysis_context=None, package_planes=None,
                                   cache_path: Path | None = None, output_processor: EvidenceOutputProcessor | None = None,
                                   require_raw_cache_hit: bool = False) -> dict:
    """Own strict raw reuse and optional processing after current Grid authentication.

    Nonempty scope is required by the existing Grid/EvidencePackage contracts.
    Use the pure kernel for an explicit authenticated empty Grid context.
    """
    current_grid_sources = tuple(current_grid_sources)
    if domain_binding is not None:
        if not isinstance(domain_binding, Mapping) or domain_binding.get("status") not in {"absent", "authenticated"}:
            raise ValueError("domain_binding must explicitly be absent or authenticated")
        if domain_binding["status"] == "authenticated" and (
                not isinstance(domain_binding.get("domain_id"), str) or not domain_binding["domain_id"].strip()
                or any(not isinstance(domain_binding.get(key), Mapping) or not domain_binding[key]
                       for key in ("source_identity", "provenance"))):
            raise ValueError("authenticated domain_binding requires domain_id, source_identity and provenance")
        if domain_binding["status"] == "absent" and any(key in domain_binding for key in ("domain_id", "id", "identity")):
            raise ValueError("absent domain_binding cannot claim a domain identity")
    context = resolve_package_analysis_context(current_grid_sources,
        analysis_context=analysis_context, package_planes=package_planes)
    raw, sources, groups, completeness, grid_context = _authenticate(
        grid_result, current_grid_sources, current_grid_contract, context)
    references = tuple(EvidencePackageChannelReference(raw.package_id, raw.output_identity,
                       output.target["identity"], output.channel) for output in raw.outputs)
    dependency = EvidencePackageDependency(raw.package_id, raw.output_identity, references,
                                          source_output=raw, package_freshness="fresh")
    recipe = {"kernel": kernel.ALGORITHM_VERSION, "schema": kernel.SCHEMA_VERSION,
              "publication": OUTPUT_FUNCTION_VERSION, "package_schema": PACKAGE_SCHEMA}
    query = FieldQuery(**grid_context["query"])
    scene_target = {"kind": "layout_scene", "id": scene_id, "identity": scene_id}
    scene_facts = {"upstream": serialize_evidence_package_output(raw), "current_contract": current_grid_contract,
                   "domain_binding": domain_binding, "recipe": recipe}
    # The shared raw identity excludes observations. A real scene-context input
    # therefore binds exact upstream content, domain declaration and scene recipe.
    scene_identity = build_field_result_cache_identity(
        target=scene_target, query=query, channel_declarations=({"channel": SOURCE_CHANNEL},),
        input_fingerprint=fingerprint_evidence_dependency(scene_facts),
        source_fingerprint=fingerprint_evidence_dependency(grid_context["source_identity"]),
        recipe_fingerprint=fingerprint_evidence_dependency(recipe),
        algorithm_version=kernel.ALGORITHM_VERSION, schema_version=PACKAGE_SCHEMA)
    scene_source = FieldResultEnvelope(
        target=scene_target, query=query, raw_status=FieldResultStatus.COMPUTED,
        channel_set=(SOURCE_CHANNEL,), value={"channels": (EvidenceChannelRecord(
            SOURCE_CHANNEL, True, "descriptive", observation={
                "upstream_output_identity": raw.output_identity,
                "upstream_payload_fingerprint": scene_facts["upstream"]["payload_fingerprint"],
                "current_contract_identity": current_grid_contract["package_identity"],
                "domain_binding": domain_binding, "recipe": recipe}, provenance={"inherits_top_level": True}),)},
        source_ids=tuple(sorted({identity for source in sources for identity in source.source_ids})),
        cache_identity=scene_identity, provenance={"algorithm_version": kernel.ALGORITHM_VERSION,
                                                  "schema_version": PACKAGE_SCHEMA})
    sources = tuple(sorted((*sources, scene_source), key=lambda source: source.cache_identity["identity"]))
    package = build_scene_grid_relation_evidence_package(scene_id=scene_id, grid_output=raw,
        grid_context=grid_context, group_completeness=completeness, scene_source=scene_source,
        domain_binding=domain_binding, output_processor=output_processor)
    contract = build_evidence_package_contract(
        package_id=PACKAGE_ID, package_schema=PACKAGE_SCHEMA, producer=__name__, target_ids=(scene_id,),
        dependencies={"scene": fingerprint_evidence_dependency(grid_context["source_identity"]),
            "model": fingerprint_evidence_dependency({"grid_context": grid_context, "groups": groups,
                                                       "complete": completeness, "domain_binding": domain_binding}),
            "source": fingerprint_evidence_dependency({"raw": serialize_evidence_package_output(raw),
                                                       "current_contract": current_grid_contract}),
            "plane": fingerprint_evidence_dependency(context.primary_plane.to_dict()),
            "query": fingerprint_evidence_dependency(grid_context["query"]),
            "recipe": fingerprint_evidence_dependency(recipe), "channels": fingerprint_evidence_dependency((kernel.CHANNEL,))},
        algorithm_version=OUTPUT_FUNCTION_VERSION, schema_version=PACKAGE_SCHEMA)
    cache_key = contract["package_identity"]
    cached = load_raw_entry(cache_path, cache_key=cache_key, contract=contract, package=package) if cache_path is not None else None
    cache_hit = (cached is not None and cached.raw_output.source_envelopes == sources
                 and cached.raw_output.dependencies == (replace(dependency, source_output=None),))
    if require_raw_cache_hit and not cache_hit:
        # Strict replay cannot replace rejected raw evidence or enter processing.
        raise ValueError("scene Grid replay requires a current raw cache hit")
    cache_status = evaluate_evidence_package_freshness(
        cached_contract=cached.cached_contract if cache_hit else None, current_contract=contract)
    if cache_hit:
        cache_status["parameter_status"] = None if cached.parameter_status is None else dict(cached.parameter_status)
        cache_status["reuse_origin"] = dict(cached.reuse_origin)
    output = cached.raw_output if cache_hit else package.evaluate(sources, dependencies=(dependency,), analysis_context=context)
    if cache_path is not None and not cache_hit:
        save_raw_output(cache_path, cache_key=cache_key, contract=contract, raw_output=output)
    status = evaluate_evidence_package_freshness(cached_contract=contract, current_contract=contract)
    processed_output, processed_lookup = None, None
    if output_processor is not None:
        from .scene_grid_position_processing import validate_scene_grid_position_outputs
        processed_path = (None if cache_path is None else Path(cache_path).parent / (
            "processed-" + processed_cache_key(output, output_processor) + ".json"))
        processed_lookup = (load_processed_entry(processed_path, raw_output=output, processor=output_processor)
                            if processed_path is not None and status["freshness"] == "fresh" else None)
        if processed_lookup is not None:
            try:
                validate_scene_grid_position_outputs(output, processed_lookup.processed_output.outputs)
            except (ValueError, TypeError, KeyError, IndexError):
                # A semantically invalid processed receipt cannot invalidate its authenticated raw parent.
                processed_lookup = None
        processed_output = (processed_lookup.processed_output if processed_lookup is not None else
            package.process_output(output, package_freshness=status["freshness"], analysis_context=context))
        if processed_output.error_code is None:
            try:
                validate_scene_grid_position_outputs(output, processed_output.outputs)
            except (ValueError, TypeError, KeyError, IndexError) as error:
                processed_output = replace(processed_output, outputs=(), error_code="OUTPUT_PROCESSING_FAILED",
                                           explanation=f"Output processing failed: {error}")
        if processed_path is not None and processed_lookup is None and processed_output.error_code is None:
            save_processed_output(processed_path, processed_output)
        if processed_lookup is not None:
            cache_status["processed_parameter_status"] = (
                None if processed_lookup.parameter_status is None else dict(processed_lookup.parameter_status))
            cache_status["processed_reuse_origin"] = dict(processed_lookup.reuse_origin)
    return {"raw_output": output, "processed_output": processed_output, "contract": contract, "cache_key": cache_key,
            "cache_hit": cache_hit, "cache_status": cache_status, "status": status,
            "processed_cache_hit": processed_lookup is not None,
            "package_freshness": status["freshness"], "analysis_context": context}


def run_scene_grid_relation_package_from_retained_facts(grid_result, **options):
    """Authenticate explicit historical Grid context without current model claims."""
    from .current_scope_entry import label_result
    return label_result(_run_scene_grid_relation_intrinsic(grid_result, **options), "historical")


def run_scene_grid_relation_package(grid_result=None, *, current_owner, scene_id,
        current_grid_sources=None, current_grid_contract=None, grid_options=None, **options):
    """Revalidate before independently rebuilding expected Grid source/contract facts."""
    from .current_scope_entry import (current_grid_arguments, label_result, revalidate_entry_owner,
                                     require_same_facts, scope_binding)
    scope = revalidate_entry_owner(current_owner)
    if options.get("analysis_context") is None and options.get("package_planes") is None:
        options["analysis_context"] = scope.metric_scene.context
    grid_options = dict(grid_options or {})
    if "query" not in grid_options:
        grid_options["query"] = FieldQuery(frame="world", plane=scope.metric_scene.context.analysis_plane)
    arguments = current_grid_arguments(scope, **grid_options)
    internally_produced = grid_result is None
    if internally_produced:
        grid_result = upstream._run_group_grid_alignment_intrinsic(**arguments)
        grid_result = label_result(grid_result, "current", scope)
    if grid_result.get("model_currentness") != "current":
        raise ValueError("historical Grid publication cannot authorize current scene relation")
    require_same_facts(grid_result.get("confirmed_scope"), scope_binding(scope),
                       "Grid publication differs from current confirmed scope")
    # Expected preparation invokes no Grid numerical kernel or cache. This is
    # independent of whatever source/contract the supplied receipt claims.
    expected_sources, expected_contract = upstream.prepare_group_grid_contract(**arguments)
    if current_grid_sources is not None:
        require_same_facts(tuple(current_grid_sources), expected_sources, "supplied Grid sources are not current")
    if current_grid_contract is not None:
        require_same_facts(current_grid_contract, expected_contract, "supplied Grid contract is not current")
    require_same_facts(grid_result["contract"], expected_contract, "upstream Grid contract is not current")
    require_same_facts(tuple(sorted(grid_result["raw_output"].source_envelopes,
        key=lambda source: source.cache_identity["identity"])), expected_sources,
        "upstream Grid sources are not the independently current sources")
    if not internally_produced:
        authenticate = getattr(current_owner, "authenticate_current_grid_publication", None)
        if not callable(authenticate):
            raise ValueError("external current Grid requires its owning producer/read authentication")
        authenticate(scope, grid_result, expected_sources, expected_contract)
    options.pop("domain_binding", None)
    domain = {"status": "authenticated", "domain_id": scope.analysis_domain.id,
              "source_identity": arguments["source_identity"], "provenance": scope_binding(scope)}
    return label_result(_run_scene_grid_relation_intrinsic(grid_result, scene_id=scene_id,
        current_grid_sources=expected_sources, current_grid_contract=expected_contract,
        domain_binding=domain, **options), "current", scope)


__all__ = ["PACKAGE_ID", "PACKAGE_SCHEMA", "build_scene_grid_relation_evidence_package",
           "run_scene_grid_relation_package", "run_scene_grid_relation_package_from_retained_facts"]
