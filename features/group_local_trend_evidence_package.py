"""Publish current R55 observations with direct source lineage and strict raw reuse.

The owner authenticates live source ownership and retains reducer transitions.
This boundary checks that handoff before constructing sources or reading storage;
neither a plane snapshot nor a saved scope is a currentness authority.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from functools import partial
from itertools import combinations
import json
from pathlib import Path

from .confirmed_analysis_scope import ConfirmedAnalysisScope, _scene_content
from .downstream_trend_cache import (
    INHERIT_TREND_CACHE, local_trend_preparation_options, resolve_trend_cache_directory,
)
from .evidence_package_storage import (
    load_processed_entry, load_raw_entry, processed_cache_key, save_processed_output, save_raw_output,
)
from .field_core import (
    EvidenceChannelRecord, EvidencePackage, FieldQuery,
    FieldResultEnvelope, FieldResultStatus, _canonical_json, _freeze, _json_value,
    build_evidence_package_contract, build_field_result_cache_identity,
    evaluate_evidence_package_freshness, fingerprint_evidence_dependency,
    deserialize_field_result_envelope,
)
from .group_local_trend_adaptation import (
    calculate_local_trend_adaptation, local_trend_adaptation_recipe,
)
from .group_local_trend_inputs import (
    GroupLocalTrendFact, SelectedMemberAnalysis, _reuse_group_local_trend_facts, build_group_local_trend_facts,
)
from .group_local_trend_wall_geometry import OriginalWallFact
from .package_analysis_context import resolve_package_analysis_context

from .group_local_trend_publication import (
    PACKAGE_ID, PACKAGE_SCHEMA, OUTPUT_FUNCTION_ID, OUTPUT_FUNCTION_VERSION,
    SCOPE_CHANNEL, GROUP_CHANNEL, NODE_CHANNELS, SCENE_CHANNELS, group_wall_channel,
    _wall_source_channel, _pair_id, _target, _outputs, _expected_addresses,
    validate_local_trend_publication,
)


@dataclass(frozen=True)
class LocalTrendCurrentInputs:
    """Owner-prepared facts after an independent current confirmed-scope gate.

    The bundle is immutable evidence, not consent. Live source authentication is
    the owner's responsibility. Optional selections audit the exact Analysis
    already installed in the independently checked final scope.
    No external distance atoms are accepted by this publication version.
    """

    scope: ConfirmedAnalysisScope
    trend_query: FieldQuery
    trend_envelopes: tuple[FieldResultEnvelope, ...]
    groups: tuple[GroupLocalTrendFact, ...]
    walls: tuple[OriginalWallFact, ...]
    source_identity: Mapping
    selected_analysis: tuple[SelectedMemberAnalysis, ...] = ()

    def __post_init__(self):
        """Detach owner containers without inventing freshness declarations."""
        for name in ("trend_envelopes", "groups", "walls", "selected_analysis"):
            object.__setattr__(self, name, tuple(getattr(self, name)))
        object.__setattr__(self, "source_identity", _freeze(self.source_identity))


def _scope_payload(scope):
    """Bind complete current content rather than trusting its opaque digest."""
    return {"content_fingerprint": scope.content_fingerprint, "binding": scope.binding,
            "domain": scope.analysis_domain.to_dict(), "domain_geometries": scope.domain_geometries,
            "polygon": scope.scope_polygon, "admitted_group_ids": sorted(scope.admitted_group_ids),
            "admissions": sorted(scope.group_admissions, key=lambda item: item.group_id),
            "original_scene": _scene_content(scope.original_scene),
            "metric_scene": _scene_content(scope.metric_scene),
            "session_state": scope.session_state, "complete": scope.complete, "status": scope.status}


def _validate_scope_binding(current, inputs):
    """Require full equality with the independently revalidated final scope."""
    scope = inputs.scope
    if not isinstance(current, ConfirmedAnalysisScope) or not isinstance(scope, ConfirmedAnalysisScope):
        raise TypeError("current owner must return a ConfirmedAnalysisScope")
    if _json_value(_scope_payload(scope)) != _json_value(_scope_payload(current)):
        raise ValueError("prepared inputs differ from independently current final scope")


def _authenticate(current, inputs):
    """Check complete current facts before source construction and cache access."""
    if not isinstance(inputs, LocalTrendCurrentInputs):
        raise TypeError("prepare_local_trend_inputs must return LocalTrendCurrentInputs")
    _validate_scope_binding(current, inputs)
    scope = inputs.scope
    if not isinstance(inputs.source_identity, Mapping) or not inputs.source_identity:
        raise ValueError("current owner must supply actual source identity/context")
    if not isinstance(inputs.trend_query, FieldQuery) or inputs.trend_query.plane != scope.metric_scene.context.analysis_plane:
        raise ValueError("trend query must match the independently current plane")
    # Compact local-trend provenance is a reference to the complete independently
    # checked metric scene. Verify it here before source construction or cache;
    # saved readers repeat the same join against the retained full scope source.
    compact_bindings = [source.provenance.get("confirmed_scope") for source in inputs.trend_envelopes]
    compact_bindings.append(inputs.source_identity.get("current_scope"))
    # A live-only reference has no resolver in the standalone saved reader.
    # Historical owners may omit bindings; reject unsupported claims before saving.
    if any(binding is not None and (not isinstance(binding, Mapping) or binding.get("schema") not in
           ("current-complete-original-scope/1", "current-complete-original-scope/2"))
           for binding in compact_bindings):
        raise ValueError("Unsupported Local Trend compact scope binding; use compact_scope=True")
    has_compact = any(isinstance(binding, Mapping)
        and binding.get("schema") == "current-complete-original-scope/2" for binding in compact_bindings)
    if has_compact:
        from .current_scope_entry import scope_binding
        expected_compact = scope_binding(scope, compact=True)
        # A compact publication uses one protocol throughout. Missing, unknown or
        # legacy claims cannot silently omit the complete-scene comparison.
        if any(_json_value(binding) != expected_compact for binding in compact_bindings):
            raise ValueError("compact scope binding differs from complete current scope")
    groups, walls, trends = {}, {}, {}
    for fact in inputs.groups:
        if not isinstance(fact, GroupLocalTrendFact) or fact.group_id in groups:
            raise ValueError("group facts must have unique original identities")
        groups[fact.group_id] = fact
    if set(groups) != set(scope.admitted_group_ids):
        raise ValueError("group facts must cover the exact admitted original roster")
    admissions = {item.group_id: item for item in scope.group_admissions}
    for source in inputs.trend_envelopes:
        if (not isinstance(source, FieldResultEnvelope) or source.query != inputs.trend_query
                or source.target["kind"] != "furniture_group" or source.target["identity"] != source.target["id"]
                or source.target["id"] not in groups or source.target["id"] in trends
                or source.provenance.get("method") != "group_self_description_trend_descriptors"):
            raise ValueError("trend sources must be unique current actual group trend envelopes")
        trends[source.target["id"]] = source
    for identity, fact in groups.items():
        if (fact.coverage.get("scope_content_fingerprint") != scope.content_fingerprint
                or identity not in admissions or admissions[identity].status != "admitted"
                or not fact.member_ids or len(set(fact.member_ids)) != len(fact.member_ids)
                or set(fact.member_ids) != set(admissions[identity].member_ids)):
            raise ValueError("group facts disagree with current original scope/member binding")
        axis = fact.overall_group_axis
        source = trends.get(identity)
        channel = None if source is None else next((item for item in (source.value or {}).get("channels", ())
            if item.channel == "overall_group_axis" and item.polarity == "descriptive"), None)
        lineage = fact.coverage.get("axis_lineage", {})
        if axis:
            if (channel is None or source.raw_status is not FieldResultStatus.COMPUTED
                    or channel.status is not FieldResultStatus.COMPUTED
                    or _json_value(axis) != _json_value(channel.observation.get("descriptor"))
                    or lineage.get("result_identity") != source.cache_identity["identity"]
                    or lineage.get("content_fingerprint") != fingerprint_evidence_dependency(channel)):
                raise ValueError("usable axis must bind the full actual current source channel")
        elif lineage and (channel is None or lineage.get("result_identity") != source.cache_identity["identity"]
                          or lineage.get("content_fingerprint") != fingerprint_evidence_dependency(channel)):
            raise ValueError("unavailable axis audit differs from its current source channel")
    for fact in inputs.walls:
        if (not isinstance(fact, OriginalWallFact) or fact.wall_id in walls
                or fact.coverage.get("scope_content_fingerprint") != scope.content_fingerprint
                or fact.coverage.get("domain_ref") != scope.analysis_domain.id
                or fact.coverage.get("scope_status") not in {"admitted", "unresolved", "excluded"}):
            raise ValueError("wall facts disagree with the current domain roster")
        walls[fact.wall_id] = fact
    if inputs.selected_analysis:
        expected = build_group_local_trend_facts(scope, trend_envelopes=inputs.trend_envelopes,
            trend_query=inputs.trend_query, selected_analysis=inputs.selected_analysis)
        if _json_value(tuple(sorted(expected, key=lambda item: item.group_id))) != _json_value(
                tuple(sorted(inputs.groups, key=lambda item: item.group_id))):
            raise ValueError("group facts differ from the current installed exact Analysis measurements")
    return groups, walls, trends


def _source(target, query, channels, source_ids, content, source_identity, recipe):
    """Bind actual prepared facts, never kernel results, in a real source envelope."""
    records = tuple(EvidenceChannelRecord(name, True, "descriptive", observation=_json_value(value),
        provenance={"inherits_top_level": True}) for name, value in channels.items())
    identity = build_field_result_cache_identity(target=target, query=query,
        channel_declarations=tuple({"channel": name} for name in channels),
        input_fingerprint=fingerprint_evidence_dependency(content),
        source_fingerprint=fingerprint_evidence_dependency(source_identity),
        recipe_fingerprint=fingerprint_evidence_dependency(recipe),
        algorithm_version=OUTPUT_FUNCTION_VERSION, schema_version=PACKAGE_SCHEMA)
    return FieldResultEnvelope(target, query, FieldResultStatus.COMPUTED, tuple(channels),
        value={"channels": records}, source_ids=tuple(sorted(set(source_ids))), cache_identity=identity,
        provenance={"algorithm_version": OUTPUT_FUNCTION_VERSION, "schema_version": PACKAGE_SCHEMA,
                    "method": "current_owner_prepared_original_facts"})


def _domain_source_ids(scope):
    """Find actual domain audit addresses without inventing a furniture source."""
    domain_ids = set(scope.analysis_domain.geometry_refs)
    if scope.analysis_domain.source_id:
        domain_ids.add(scope.analysis_domain.source_id)
    for mesh in scope.domain_geometries:
        domain_ids.add(mesh.id)
    return domain_ids


def _source_envelopes(scene_id, inputs, recipe):
    """Retain actual trend channels and expose group, wall and real domain proof."""
    scope = inputs.scope
    domain_ids = _domain_source_ids(scope)
    if not domain_ids:
        raise ValueError("no real current domain source is available for publication")
    sources = list(inputs.trend_envelopes)
    for fact in sorted(inputs.groups, key=lambda item: item.group_id):
        sources.append(_source(_target("furniture_group", fact.group_id), inputs.trend_query,
            {GROUP_CHANNEL: fact.to_dict()}, fact.source_ids, fact.to_dict(), inputs.source_identity, recipe))
    walls = {_wall_source_channel(fact.wall_id): fact.to_dict()
             for fact in sorted(inputs.walls, key=lambda item: item.wall_id)}
    sources.append(_source(_target("layout_scene", scene_id), inputs.trend_query,
        {SCOPE_CHANNEL: _scope_payload(scope), **walls},
        (*domain_ids, *(ref for fact in inputs.walls for ref in fact.source_refs)),
        {"scope": _scope_payload(scope), "walls": walls}, inputs.source_identity, recipe))
    # Use the actual canonical JSON transport on cold input as saved input does.
    # Native binary64 scalar subclasses (including IFC placement audit values)
    # then become builtin floats without changing serialized bytes or identities;
    # the strict reader still rejects Python-only values supplied directly.
    return tuple(sorted((deserialize_field_result_envelope(json.loads(_canonical_json(source))) for source in sources),
                        key=lambda item: item.cache_identity["identity"]))


def build_group_local_trend_evidence_package(*, scene_id=None, inputs=None, sources=(), output_processor=None):
    """Build the existing shared publication template; processing stays opt in."""
    def output_records(actual_sources):
        """Calculate only on a cold authenticated package invocation."""
        if inputs is None or not scene_id or tuple(actual_sources) != tuple(sources):
            raise ValueError("publication requires the exact authenticated current input bundle")
        result = calculate_local_trend_adaptation(inputs.scope, inputs.groups, inputs.walls).to_dict()
        return tuple(_outputs(scene_id, inputs, result, sources))

    return EvidencePackage(PACKAGE_ID, OUTPUT_FUNCTION_ID, OUTPUT_FUNCTION_VERSION,
                           output_records, output_processor=output_processor)


def _input_payload(inputs):
    """Canonicalize complete prepared contents without order-sensitive roster noise."""
    return {"groups": [fact.to_dict() for fact in sorted(inputs.groups, key=lambda item: item.group_id)],
             "walls": [fact.to_dict() for fact in sorted(inputs.walls, key=lambda item: item.wall_id)],
             "trend_envelopes": sorted(inputs.trend_envelopes, key=lambda item: item.target["id"]),
             "selections": sorted(inputs.selected_analysis, key=lambda item: item.member_id),
             "source_context": inputs.source_identity, "scope": _scope_payload(inputs.scope),
             "query": inputs.trend_query}


def _contract(scene_id, inputs, sources, recipe):
    """Bind full consumed content using only the seven existing dependency roles."""
    facts = _input_payload(inputs)
    dependencies = {"scene": {"scene_id": scene_id, "source": inputs.source_identity},
        "model": {"scope": _scope_payload(inputs.scope), "pair_scope": [pair for pair in combinations(
            sorted(inputs.scope.admitted_group_ids), 2)]},
        "source": {"facts": facts, "source_envelopes": sources},
        "plane": inputs.trend_query.plane.to_dict(), "query": inputs.trend_query,
        "recipe": recipe, "channels": sorted(_expected_addresses(scene_id, inputs))}
    return build_evidence_package_contract(package_id=PACKAGE_ID, package_schema=PACKAGE_SCHEMA,
        producer=__name__, target_ids=sorted({scene_id, *(fact.group_id for fact in inputs.groups),
            *(_pair_id(pair) for pair in combinations(sorted(inputs.scope.admitted_group_ids), 2))}),
        dependencies={key: fingerprint_evidence_dependency(value) for key, value in dependencies.items()},
        algorithm_version=OUTPUT_FUNCTION_VERSION, schema_version=PACKAGE_SCHEMA)


def _process_current_output(package, raw, context, *, cache_path, receipt_store):
    """Reuse only a successful transformation of this validated raw publication."""
    processor = package.output_processor
    if processor is None:
        return None, None

    # Older injected stores expose only the raw port. Keep processing in memory
    # unless the store also supports both halves of the processed receipt port.
    load = getattr(receipt_store, "load_processed_entry", None)
    save = getattr(receipt_store, "save_processed_output", None)
    if cache_path is not None:
        path = Path(cache_path).with_name(f"processed-{processed_cache_key(raw, processor)}.json")
        # The caller names the raw file and may have chosen the same basename.
        if path == Path(cache_path):
            path = path.with_suffix(".processed.json")
        load = partial(load_processed_entry, path)
        save = partial(save_processed_output, path)
    persistent = callable(load) and callable(save)
    lookup = load(raw_output=raw, processor=processor) if persistent else None
    if lookup is not None:
        return lookup.processed_output, lookup

    output = package.process_output(raw, package_freshness="fresh", analysis_context=context)
    if persistent and output.error_code is None:
        save(output)
    return output, None


def run_group_local_trend_package(*, scene_id, current_owner, prepared_inputs=None, analysis_context=None,
                                  package_planes=None, cache_path=None, output_processor=None,
                                  require_raw_cache_hit=False, receipt_store=None,
                                  trend_cache_directory=INHERIT_TREND_CACHE):
    """Revalidate consent and facts before reusing raw and optional processed results.

    The owner must retain success/refusal reducer state in its revalidation port.
    A supplied prepared snapshot is compared to independently prepared current
    contents, never used to fill in its own current authority.
    """
    if not isinstance(scene_id, str) or not scene_id.strip():
        raise ValueError("scene_id must explicitly identify the layout_scene")
    if receipt_store is not None and cache_path is not None:
        raise ValueError("choose either the local trend receipt port or the legacy cache path")
    current = current_owner.revalidate_current_scope()
    if not isinstance(current, ConfirmedAnalysisScope):
        raise TypeError("current owner must return its revalidated final ConfirmedAnalysisScope")
    inherited_trend_cache = trend_cache_directory is INHERIT_TREND_CACHE
    trend_cache_directory = resolve_trend_cache_directory(
        trend_cache_directory, cache_path=cache_path, receipt_store=receipt_store)
    # Owners with their own preparation path retain their existing one-argument port.
    preparation = local_trend_preparation_options(current_owner.prepare_local_trend_inputs,
        trend_cache_directory, inherited=inherited_trend_cache)
    # Preparation and verification may share only content-bound pure measurements;
    # every scope, lineage and external-snapshot check still runs independently.
    with _reuse_group_local_trend_facts():
        inputs = current_owner.prepare_local_trend_inputs(current, **preparation)
        _authenticate(current, inputs)
        if prepared_inputs is not None:
            _authenticate(current, prepared_inputs)
            if fingerprint_evidence_dependency(_input_payload(prepared_inputs)) != fingerprint_evidence_dependency(_input_payload(inputs)):
                raise ValueError("prepared snapshot differs from independently current input contents")
    if not _domain_source_ids(inputs.scope):
        return {"raw_output": None, "processed_output": None, "contract": None, "cache_key": None,
                "cache_hit": False, "cache_status": None, "package_freshness": "unavailable",
                "status": {"freshness": "unavailable", "recompute_required": True,
                           "reasons": [{"reason": "no_real_current_domain_audit_source"}], "affected_targets": [scene_id]},
                "scope": inputs.scope, "current_inputs": inputs, "processed_cache_hit": False,
                "analysis_context": None}
    recipe = {"kernel": local_trend_adaptation_recipe(), "publication": OUTPUT_FUNCTION_VERSION,
              "schema": PACKAGE_SCHEMA, "distance_source": "complete_original_body_centroids"}
    sources = _source_envelopes(scene_id, inputs, recipe)
    context = resolve_package_analysis_context(sources, analysis_context=analysis_context, package_planes=package_planes)
    package = build_group_local_trend_evidence_package(scene_id=scene_id, inputs=inputs,
        sources=sources, output_processor=output_processor)
    contract = _contract(scene_id, inputs, sources, recipe)
    cache_key = contract["package_identity"]
    if receipt_store is not None:
        cached = receipt_store.load_raw_entry(cache_key=cache_key, contract=contract, package=package)
    else:
        cached = load_raw_entry(cache_path, cache_key=cache_key, contract=contract, package=package) if cache_path is not None else None
    if cached is not None:
        try:
            # Return this exact validated publication on a hit, even for a
            # receipt store that materializes the property on each access.
            raw = cached.raw_output
            validate_local_trend_publication(raw, scene_id=scene_id, inputs=inputs, sources=sources)
        except (ValueError, TypeError, KeyError, IndexError):
            cached = None
    cache_hit = cached is not None
    if require_raw_cache_hit and not cache_hit:
        raise ValueError("local trend replay requires a current validated raw cache hit")
    cache_status = evaluate_evidence_package_freshness(
        cached_contract=cached.cached_contract if cached is not None else None, current_contract=contract)
    if not cache_hit:
        raw = package.evaluate(sources, analysis_context=context)
        validate_local_trend_publication(raw, scene_id=scene_id, inputs=inputs, sources=sources)
        if receipt_store is not None:
            receipt_store.save_raw_output(cache_key=cache_key, contract=contract, raw_output=raw)
        elif cache_path is not None:
            save_raw_output(cache_path, cache_key=cache_key, contract=contract, raw_output=raw)
    # Currentness is established by this invocation's independent owner gate,
    # full content binding and publication checks, not a self-contract comparison.
    status = {"freshness": "fresh", "recompute_required": False, "reasons": [],
              "affected_targets": [], "current_scope_fingerprint": inputs.scope.content_fingerprint,
              "authentication": "independent_current_owner_and_complete_fact_binding"}
    processed, processed_lookup = _process_current_output(
        package, raw, context, cache_path=cache_path, receipt_store=receipt_store)
    if processed_lookup is not None:
        cache_status["processed_parameter_status"] = (
            None if processed_lookup.parameter_status is None else dict(processed_lookup.parameter_status))
        cache_status["processed_reuse_origin"] = dict(processed_lookup.reuse_origin)
    return {"raw_output": raw, "processed_output": processed, "contract": contract, "cache_key": cache_key,
            "cache_hit": cache_hit, "cache_status": cache_status, "status": status,
            "package_freshness": "fresh", "analysis_context": context, "scope": inputs.scope,
            "current_inputs": inputs, "processed_cache_hit": processed_lookup is not None}


__all__ = ["LocalTrendCurrentInputs", "PACKAGE_ID", "PACKAGE_SCHEMA", "NODE_CHANNELS", "SCENE_CHANNELS",
           "group_wall_channel", "build_group_local_trend_evidence_package", "run_group_local_trend_package",
           "validate_local_trend_publication"]
