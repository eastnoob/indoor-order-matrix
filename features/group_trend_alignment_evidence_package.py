"""Publish the two existing group directions for one confirmed model snapshot."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

from . import group_trend_alignment_field as trend
from ._authored_group_inventory import _build_authored_group_inventory
from .current_scope_entry import REFERENCE_SCOPE, mark_envelopes, revalidate_entry_owner, scoped_identity
from .evidence_package_storage import (
    load_processed_entry, load_raw_entry, processed_cache_key, save_processed_output, save_raw_output,
)
from .field_core import (
    EvidenceChannelRecord, EvidenceChannelReference, EvidenceOutputChannel, EvidenceOutputProcessor,
    EvidenceOutputScale, EvidencePackage, FieldQuery, FieldResultEnvelope, FieldResultStatus,
    _json_value, build_evidence_package_contract, build_field_result_cache_identity,
    evaluate_evidence_package_freshness, fingerprint_evidence_dependency,
)
from .package_analysis_context import resolve_package_analysis_context


PACKAGE_ID = "group-trend-alignment"
PACKAGE_SCHEMA = "group-trend-alignment/v1"
PRODUCER = "features.group_trend_alignment_evidence_package"
OUTPUT_FUNCTION_VERSION = "group-trend-alignment-output/1"
SOURCE_CHANNEL = "group_trend_geometry"


def _current_query(scene, query):
    """Restore the typed owner plane and reject unsupported requests before lookup."""
    plane = scene.context.analysis_plane
    if query is None:
        return FieldQuery(frame="world", plane=plane)
    if not isinstance(query, FieldQuery):
        raise TypeError("query must be a FieldQuery")
    if _json_value(query.plane) != plane.to_dict():
        raise ValueError("current trend query plane differs from the current scene")
    if query.domain_id is not None or query.height_band is not None:
        raise ValueError("Trend Alignment does not support domain or height-band filters")
    return replace(query, plane=plane)


def _geometry_sources(scene, groups, query, model, scope_digest, recipe):
    """Record authored Body and substitute inputs without repeating the scene meshes."""
    objects = {item.id: item for item in scene.source_objects}
    # Keep all declared candidates, including rejected or unresolved bindings.
    # Only the existing kernel can turn one into a usable Analysis substitute.
    geometry = {}
    for member in {ref for group in groups for ref in group["member_refs"]}:
        item = objects[member]
        bindings = item.factual_properties.get("OM_FunctionSubstitutes")
        candidates = {}
        if isinstance(bindings, (tuple, list)):
            for binding in bindings:
                ref = binding.get("substitute_id") if isinstance(binding, Mapping) else None
                if isinstance(ref, str) and ref in objects:
                    candidates[ref] = objects[ref].geometry_refs
        geometry[member] = {"body_geometry": item.geometry_refs, "declared_bindings": bindings,
                            "substitute_geometry": candidates}
    # Raw receipts use a JSON plane so freshly calculated and deserialized
    # input records compare directly. The compatibility view keeps the typed plane.
    wire_query = replace(query, plane=scene.context.analysis_plane.to_dict())
    sources = []
    for group in groups:
        target = {"kind": "furniture_group", "id": group["id"], "identity": group["id"]}
        members = {ref: geometry[ref] for ref in group["member_refs"]}
        facts = {"group": group, "members": members, "scope_digest": scope_digest,
                 "length_unit": scene.context.analysis_length_unit,
                 "geometry_tolerance": scene.context.geometry_tolerance,
                 "topology_tolerance": scene.context.topology_tolerance}
        identity = build_field_result_cache_identity(
            target=target, query=wire_query, channel_declarations=({"channel": SOURCE_CHANNEL},),
            input_fingerprint=fingerprint_evidence_dependency(facts), source_fingerprint=model,
            recipe_fingerprint=recipe, algorithm_version=OUTPUT_FUNCTION_VERSION, schema_version=PACKAGE_SCHEMA)
        source_ids = tuple(sorted({group["id"], *group["declared_member_refs"],
                                   *(ref for item in members.values() for ref in item["substitute_geometry"])}))
        record = EvidenceChannelRecord(
            channel=SOURCE_CHANNEL, required=True, polarity="descriptive", observation=facts,
            source_ids=source_ids, provenance={"inherits_top_level": True})
        sources.append(FieldResultEnvelope(
            target=target, query=wire_query, raw_status=FieldResultStatus.COMPUTED,
            channel_set=(SOURCE_CHANNEL,), value={"channels": (record,)}, source_ids=source_ids,
            cache_identity=identity, provenance={"method": "confirmed_group_geometry_inventory",
                                                "algorithm_version": OUTPUT_FUNCTION_VERSION,
                                                "schema_version": PACKAGE_SCHEMA}))
    return tuple(sorted(sources, key=lambda source: source.cache_identity["identity"]))


def _prepare(scope, query, groups):
    """Bind the model, admitted scene, scope and all direction policies before computing."""
    identity = scoped_identity(scope, compact_scope=True)
    binding = identity["current_scope"]
    scope_digest = fingerprint_evidence_dependency(binding)
    # A frame is data-dependent. Bind its policy even before we know which
    # groups, if any, will publish a 90-degree rather than a 180-degree axis.
    policies = trend._trend_recipe()
    recipe = fingerprint_evidence_dependency({"producer": OUTPUT_FUNCTION_VERSION, "trend": policies})
    sources = _geometry_sources(scope.metric_scene, groups, query, identity["id"], scope_digest, recipe)
    contract = build_evidence_package_contract(
        package_id=PACKAGE_ID, package_schema=PACKAGE_SCHEMA, producer=PRODUCER,
        target_ids=tuple(group["id"] for group in groups),
        dependencies={"scene": binding["metric_scene_fingerprint"], "model": identity["id"],
                      "source": fingerprint_evidence_dependency([source.cache_identity for source in sources]),
                      "plane": fingerprint_evidence_dependency(query.plane),
                      "query": fingerprint_evidence_dependency(query), "recipe": recipe,
                      "channels": fingerprint_evidence_dependency(trend._CHANNELS)},
        algorithm_version=OUTPUT_FUNCTION_VERSION, schema_version=PACKAGE_SCHEMA)
    return sources, contract, fingerprint_evidence_dependency(policies)


def _publish(envelopes, sources):
    """Project existing intrinsic channels losslessly onto addressable raw outputs."""
    by_id = {item.target["id"]: item for item in sources}
    for envelope in envelopes:
        source = by_id[envelope.target["id"]]
        lineage = (EvidenceChannelReference.from_envelope(source, SOURCE_CHANNEL),)
        # Preserve the original envelope identity independently of the package
        # address. Current scope is reapplied only after validating the saved data.
        header = {"identity": envelope.cache_identity, "explanation": envelope.explanation,
                  "fingerprint": fingerprint_evidence_dependency({"source": source.cache_identity,
                                                                 "intrinsic": envelope})}
        for record in envelope.value["channels"]:
            yield EvidenceOutputChannel(
                target=envelope.target, channel=record.channel, observation=record.observation,
                status=record.status, source_ids=record.source_ids, derived_from=lineage,
                scale=EvidenceOutputScale(meaning=trend._CHANNELS[record.channel], units=record.units),
                provenance={**envelope.provenance, "intrinsic": header, "channel_provenance": record.provenance},
                explanation=record.explanation)


def _restore_recipe(envelope, recipe_fingerprint):
    """Rebind a validated legacy group's address without rewriting the saved publication."""
    identity = envelope.cache_identity
    if identity["recipe_fingerprint"] == recipe_fingerprint:
        return envelope
    if identity["recipe_fingerprint"] != trend._CURRENT_VERSION:
        raise ValueError("Trend group recipe differs from the current publication")
    # Old headers named only the base version. The already matched geometry
    # source binds the entire policy, including the substitute registry.
    return replace(envelope, cache_identity=build_field_result_cache_identity(
        target=envelope.target, query=envelope.query, channel_declarations=trend._CHANNEL_DECLARATIONS,
        input_fingerprint=identity["input_fingerprint"], source_fingerprint=identity["source_fingerprint"],
        recipe_fingerprint=recipe_fingerprint, algorithm_version=identity["algorithm_version"],
        schema_version=identity["schema_version"]))


def _read_intrinsic(raw, sources, query, recipe_fingerprint):
    """Restore the typed group view and check both channel rosters against current facts."""
    if raw.source_envelopes != sources or raw.dependencies:
        raise ValueError("Trend source inventory differs from the current scene")
    outputs = {(item.target["identity"], item.channel): item for item in raw.outputs}
    envelopes = []
    for source in sorted(sources, key=lambda item: item.target["id"]):
        rows = [outputs[source.target["identity"], name] for name in trend._CHANNELS]
        provenance = dict(rows[0].provenance)
        header = provenance.pop("intrinsic")
        provenance.pop("channel_provenance")
        records = tuple(EvidenceChannelRecord(
            channel=item.channel, required=True, polarity="descriptive", observation=item.observation,
            units=item.scale.units, status=item.status, source_ids=item.source_ids,
            provenance=item.provenance["channel_provenance"], explanation=item.explanation)
            for item in rows)
        envelope = FieldResultEnvelope(
            target=source.target, query=query, raw_status=rows[0].status, channel_set=tuple(trend._CHANNELS),
            value={"channels": records}, source_ids=rows[0].source_ids, provenance=provenance,
            cache_identity=header["identity"], explanation=header["explanation"])
        envelopes.append(envelope)
    # The shared reader validates receipt bytes. This projection also rejects
    # crossed group addresses, mismatched lineage and incomplete channel pairs.
    if len(raw.outputs) != len(sources) * len(trend._CHANNELS) or any(
            outputs[row.target["identity"], row.channel] != row for row in _publish(envelopes, sources)):
        raise ValueError("Trend publication does not match its intrinsic records")
    return tuple(_restore_recipe(envelope, recipe_fingerprint) for envelope in envelopes)


def _process(package, raw, context, directory):
    """Cache a configured processor by raw content and recipe independently of direction reuse."""
    processor = package.output_processor
    if processor is None:
        return None, False
    path = None
    if directory is not None:
        path = directory / f"processed-{processed_cache_key(raw, processor)}.json"
        cached = load_processed_entry(path, raw_output=raw, processor=processor)
        if cached is not None:
            return cached.processed_output, True
    processed = package.process_output(raw, package_freshness="fresh", analysis_context=context)
    if path is not None and processed.error_code is None:
        save_processed_output(path, processed)
    return processed, False


def _run_group_trend_for_scope(scope, *, query=None, cache_directory=None, compact_scope=REFERENCE_SCOPE,
                               output_processor: EvidenceOutputProcessor | None = None):
    """Publish once for a snapshot already revalidated by this call's owner."""
    if compact_scope is not REFERENCE_SCOPE and type(compact_scope) is not bool:
        raise TypeError("compact scope binding must be a boolean")
    scene = scope.metric_scene
    query = _current_query(scene, query)
    context = resolve_package_analysis_context((), analysis_context=scene.context)
    groups = _build_authored_group_inventory(scene)["eligible_groups"]
    if not groups:
        # The shared publication requires a real input and output. An empty
        # compatibility tuple remains useful to downstream exclusion handling.
        status = {"freshness": "unavailable", "recompute_required": True, "affected_targets": [],
                  "reasons": [{"code": "no_eligible_authored_groups"}]}
        return {"raw_output": None, "envelopes": (), "processed_output": None,
                "contract": None, "cache_key": None, "cache_hit": False, "processed_cache_hit": False,
                "cache_status": status, "status": status, "analysis_context": context,
                "package_freshness": "unavailable", "model_currentness": "current"}

    sources, contract, recipe_fingerprint = _prepare(scope, query, groups)

    def calculate(inputs):
        """Use only the admitted scene that supplied these input facts."""
        intrinsic = trend._current_group_trend_intrinsic(
            scene, query=query, source_fingerprint=inputs[0].cache_identity["source_fingerprint"],
            recipe_fingerprint=recipe_fingerprint)
        return _publish(intrinsic, inputs)

    package = EvidencePackage(PACKAGE_ID, "group_trend_alignment", OUTPUT_FUNCTION_VERSION,
                              calculate, output_processor=output_processor)
    key = contract["package_identity"]
    directory = None if cache_directory is None else Path(cache_directory) / PACKAGE_ID
    path = None if directory is None else directory / f"raw-{key}.json"
    cached = None if path is None else load_raw_entry(path, cache_key=key, contract=contract, package=package)
    if cached is not None:
        try:
            raw = cached.raw_output
            intrinsic = _read_intrinsic(raw, sources, query, recipe_fingerprint)
        except (KeyError, TypeError, ValueError, IndexError):
            cached = None
    # Preserve why calculation was needed even after a successful rebuild.
    cache_status = evaluate_evidence_package_freshness(
        cached_contract=None if cached is None else cached.cached_contract, current_contract=contract)
    if cached is None:
        if path is None:
            cache_status["reasons"][0]["code"] = "cache_disabled"
        elif path.exists():
            cache_status["reasons"][0]["code"] = "package_invalid"
        raw = package.evaluate(sources, analysis_context=context)
        intrinsic = _read_intrinsic(raw, sources, query, recipe_fingerprint)
        if path is not None:
            save_raw_output(path, cache_key=key, contract=contract, raw_output=raw)
    else:
        cache_status["reuse_origin"] = dict(cached.reuse_origin)
    status = evaluate_evidence_package_freshness(cached_contract=contract, current_contract=contract)
    processed, processed_hit = _process(package, raw, context, directory)
    return {"raw_output": raw, "envelopes": mark_envelopes(intrinsic, "current", scope, compact_scope=compact_scope),
            "processed_output": processed, "contract": contract, "cache_key": key, "cache_hit": cached is not None,
            "processed_cache_hit": processed_hit, "cache_status": cache_status, "status": status,
            "analysis_context": context, "package_freshness": status["freshness"], "model_currentness": "current"}


def run_group_trend_alignment_package(*, current_owner, query=None, cache_directory=None, compact_scope=REFERENCE_SCOPE,
                                      output_processor: EvidenceOutputProcessor | None = None):
    """Return references by default; explicit False/True retain the full /1 and local /2 views."""
    return _run_group_trend_for_scope(
        revalidate_entry_owner(current_owner), query=query, cache_directory=cache_directory,
        compact_scope=compact_scope, output_processor=output_processor)


__all__ = ["PACKAGE_ID", "PACKAGE_SCHEMA", "run_group_trend_alignment_package"]
