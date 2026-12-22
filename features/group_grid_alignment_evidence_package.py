"""Publish whole-group IFC-grid relationships through the shared package contract."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path

from .evidence_package_parameters import ParameterSchema, ParameterSpec
from .evidence_package_storage import (
    load_processed_entry, load_raw_entry, processed_cache_key, save_processed_output, save_raw_output,
)
from .field_core import (
    EvidenceChannelRecord, EvidenceChannelReference, EvidenceOutputChannel,
    EvidenceOutputProcessor, EvidenceOutputScale, EvidencePackage, FieldQuery,
    FieldResultEnvelope, FieldResultStatus, _canonical_json, _json_value,
    build_evidence_package_contract, build_field_result_cache_identity,
    evaluate_evidence_package_freshness, fingerprint_evidence_dependency,
)
from . import group_grid_alignment as kernel
from .group_distance import GroupProjection
from .package_analysis_context import resolve_package_analysis_context
from .scene_contract import AnalysisPlane, AuthoredGrid, AuthoredGridAxis


PACKAGE_ID = "group-grid-alignment"
PACKAGE_SCHEMA = "group-grid-alignment-package/v1"
OUTPUT_FUNCTION_ID = "whole_group_finite_grid_relations"
OUTPUT_FUNCTION_VERSION = "whole-group-finite-grid-relations/1"
SOURCE_CHANNEL = "frame_geometry_input"
PARAMETER_SCHEMA = ParameterSchema(
    PACKAGE_ID, "group-grid-alignment-parameters/1",
    (ParameterSpec("integration_max_triangles", int, kernel.INTEGRATION_MAX_TRIANGLES, minimum=1),),
)


def _geometry_inputs(source_envelopes: tuple[FieldResultEnvelope, ...]) -> tuple:
    """Find this producer's facts while keeping supplied PCA envelopes untouched."""
    records = []
    for source in source_envelopes:
        matching = tuple(record for record in (source.value or {}).get("channels", ()) if record.channel == SOURCE_CHANNEL)
        if matching:
            if len(matching) != 1:
                raise ValueError("each group needs one Frame geometry input")
            records.append((source, matching[0].observation))
    if not records:
        raise ValueError("Frame geometry inputs are required")
    return tuple(records)


def _registered_source(identity):
    """Apply the shared-scene checks only to the owner's registered source format."""
    scope = identity.get("current_scope") if isinstance(identity, Mapping) else None
    return isinstance(scope, Mapping) and scope.get("schema") == "current-complete-original-scope/3"


def _same_binding(actual, expected):
    """Compare the wire representation so a boolean cannot replace a coordinate."""
    return _canonical_json(actual) == _canonical_json(expected)


def _group_bindings(inputs, pca_sources):
    """Bind every channel to its own originals, adding Trend only to direction lineage."""
    trends = {source.target["id"]: [] for source, _ in inputs}
    for item in pca_sources:
        trends[item.target["id"]].append(item)
    bindings = {}
    for source, _ in inputs:
        identity = source.target["id"]
        geometry = EvidenceChannelReference.from_envelope(source, SOURCE_CHANNEL)
        directions = tuple(EvidenceChannelReference.from_envelope(item, "overall_group_axis")
                           for item in trends[identity])
        source_ids = tuple(sorted({ref for item in (source, *trends[identity]) for ref in item.source_ids}))
        for channel in kernel.CHANNELS:
            refs = (geometry, *directions) if channel.startswith("direction_") else (geometry,)
            bindings[identity, channel] = source_ids, refs
    return bindings


def _output_bindings_match(raw, inputs):
    """Check published Grid claims against independent geometry inputs without rerunning Grid."""
    common = inputs[0][1]["context"]
    registered = _registered_source(common["source_identity"])
    query = inputs[0][0].query
    # The complete input set was already authenticated. Membership in that set
    # alone does not let one group reuse another group's otherwise valid refs.
    expected = _group_bindings(inputs, (item for item in raw.source_envelopes if "overall_group_axis" in item.channel_set))
    if {(row.target["identity"], row.channel) for row in raw.outputs} != expected.keys():
        return False
    reference = None
    for row in raw.outputs:
        # A valid payload digest does not establish that each output kept its
        # input's current Body provenance or the selected authored Grid.
        if (row.target["kind"] != "furniture_group" or row.target["id"] != row.target["identity"]
                or row.provenance.get("algorithm_version") != kernel.ALGORITHM_VERSION
                or not _same_binding(row.provenance.get("analysis_plane"), common["analysis_plane"])
                or not _same_binding(row.provenance.get("query"), query)
                or (registered and row.provenance.get("body_provenance") != common["body_provenance"])):
            return False
        if registered:
            source_ids, refs = expected[row.target["id"], row.channel]
            if row.source_ids != source_ids or set(row.derived_from) != set(refs):
                return False
            if row.channel == "direction_deviation" and isinstance(row.observation, Mapping) and "axis" in row.observation:
                # A missing or ambiguous Trend has no single source to cite.
                axis = row.observation["axis"]
                direction = refs[1] if len(refs) == 2 else None
                if not isinstance(axis, Mapping) or not _same_binding(axis.get("source_reference"), direction):
                    return False
        if row.channel == "grid_reference":
            current = row.observation.get("reference") if isinstance(row.observation, Mapping) else None
            if not isinstance(current, Mapping) or (reference is not None and not _same_binding(current, reference)):
                return False
            reference = current
    return (reference is not None and reference.get("grid_id") == common["grid"]["id"]
            and reference.get("source_id") == common["grid"]["source_id"]
            and _same_binding(reference.get("analysis_plane"), common["analysis_plane"])
            and _same_binding(reference.get("origin_offset"), common["origin_offset"])
            and _same_binding(reference.get("selection_provenance"), common["reference_provenance"])
            and _same_binding(reference.get("source_provenance"), common["grid"]["provenance"]))


def _output_records(source_envelopes: tuple[FieldResultEnvelope, ...]) -> tuple[EvidenceOutputChannel, ...]:
    """Calculate six independent descriptive channels without replacing any input."""
    inputs = _geometry_inputs(source_envelopes)
    common = inputs[0][1]["context"]
    if any(observation["context"] != common for _, observation in inputs):
        raise ValueError("Frame groups must share the supplied reference and geometry context")
    plane = AnalysisPlane.from_dict(_json_value(common["analysis_plane"]))
    pca_sources = tuple(source for source in source_envelopes if "overall_group_axis" in source.channel_set)
    result = kernel.calculate_group_grid_alignment(
        AuthoredGrid.from_dict(_json_value(common["grid"])),
        tuple(AuthoredGridAxis.from_dict(_json_value(axis)) for axis in common["axes"]),
        tuple(GroupProjection(**_json_value(observation["group"])) for _, observation in inputs),
        pca_sources, analysis_plane=plane, origin_offset=tuple(common["origin_offset"]),
        reference_provenance=common["reference_provenance"],
        group_completeness={source.target["id"]: observation["body_complete"] for source, observation in inputs},
        integration_max_triangles=common["integration_max_triangles"],
    )
    outputs = []
    bindings = _group_bindings(inputs, pca_sources)
    for source, _ in inputs:
        group = result["groups"][source.target["id"]]
        for channel in kernel.CHANNELS:
            source_ids, refs = bindings[source.target["id"], channel]
            reading = group["channels"][channel]
            status = FieldResultStatus(reading["status"])
            outputs.append(EvidenceOutputChannel(
                target=source.target, channel=channel, observation=reading, status=status,
                scale=EvidenceOutputScale(
                    meaning="Descriptive whole-group relationship; fields retain their own units and reference domains",
                ),
                derived_from=refs, source_ids=source_ids,
                provenance={"algorithm_version": kernel.ALGORITHM_VERSION, "schema_version": PACKAGE_SCHEMA,
                            "analysis_plane": plane.to_dict(), "query": _json_value(source.query),
                            "body_provenance": common["body_provenance"],
                            "units": {"area": "m2", "distance": "m", "angle": "degree",
                                      "share_coverage_ratio": "dimensionless"},
                            "descriptive_only": True, "processing_enabled": False},
                explanation=reading.get("reason", "") if status is not FieldResultStatus.COMPUTED else "",
            ))
    return tuple(outputs)


def build_group_grid_alignment_evidence_package(
    *, output_processor: EvidenceOutputProcessor | None = None,
) -> EvidencePackage:
    """Return raw Grid publication with explicitly optional runtime processing."""
    return EvidencePackage(
        package_id=PACKAGE_ID, output_function_id=OUTPUT_FUNCTION_ID,
        output_function_version=OUTPUT_FUNCTION_VERSION, output_function=_output_records,
        output_processor=output_processor,
    )


def _validate_axis_sources(axis_envelopes, groups, source_identity, query) -> None:
    """Reject stale/same-ID directions before they can be cached as current evidence."""
    if not axis_envelopes:
        return
    if source_identity.get("current_scope") is not None:
        # The current facade rebuilt and compared complete observations using
        # the same operation snapshot; retain a distinct scope-bound lineage.
        scope = source_identity["current_scope"]
        if any(_json_value(source.provenance.get("confirmed_scope")) != _json_value(scope)
               or source.provenance.get("model_currentness") != "current" for source in axis_envelopes):
            raise ValueError("PCA sources differ from the current scope binding")
        return
    original = source_identity.get("original_ifc", source_identity)
    source_hash = original.get("sha256") if isinstance(original, Mapping) else None
    if not isinstance(source_hash, str) or not source_hash:
        raise ValueError("supplied PCA requires the current original IFC sha256 identity")
    members = {group.group_id: set(group.source_refs) for group in groups}
    for source in axis_envelopes:
        # Matching target IDs establishes no version/currentness relationship.
        # Keep the existing envelopes intact; caller-authenticated source identity
        # and accepted typed member bindings establish the reuse boundary.
        if any(source.cache_identity.get(key) != source_hash
               for key in ("source_fingerprint", "input_fingerprint")):
            raise ValueError("PCA source fingerprint differs from the current original IFC")
        if (source.target["kind"] != "furniture_group" or source.target["identity"] != source.target["id"]
                or source.query.domain_id is not None or source.query.height_band is not None
                or source.query.frame != query.frame):
            raise ValueError("PCA target/query is not registered for full-height Frame input")
        records = tuple(record for record in (source.value or {}).get("channels", ())
                        if record.channel == "overall_group_axis")
        for record in records:
            if record.status is not FieldResultStatus.COMPUTED:
                continue
            observation = record.observation if isinstance(record.observation, Mapping) else {}
            # Support both producer schemas without rewriting the retained source
            # or silently choosing between conflicting membership declarations.
            if ("member_bindings" in observation and "member_bindings_audit" in observation
                    and _json_value(observation["member_bindings"]) != _json_value(observation["member_bindings_audit"])):
                raise ValueError("PCA original member binding records conflict")
            bindings = observation.get("member_bindings", observation.get("member_bindings_audit", ()))
            if (not isinstance(bindings, (tuple, list)) or not bindings
                    or any(not isinstance(binding, Mapping) or binding.get("status") != "accepted"
                           or not isinstance(binding.get("original_source_id"), str) for binding in bindings)
                    or {binding.get("original_source_id") for binding in bindings} != members[source.target["id"]]):
                raise ValueError("PCA original member bindings differ from the current Body group")


def _source_envelopes(grid, axes, groups, axis_envelopes, *, query, plane, source_identity,
                      reference_provenance, body_provenance, origin_offset, group_completeness,
                      integration_max_triangles) -> tuple[FieldResultEnvelope, ...]:
    """Bind original geometry and extraction facts into reusable immutable inputs."""
    if not isinstance(grid, AuthoredGrid) or any(not isinstance(axis, AuthoredGridAxis) for axis in axes):
        raise TypeError("grid and axes must be authored source records")
    if not isinstance(query, FieldQuery) or _json_value(query.plane) != _json_value(plane.to_dict()):
        # The selected plane is an actual numerical dependency, not display metadata.
        raise ValueError("Frame query must identify the selected analysis plane exactly")
    if query.domain_id is not None or query.height_band is not None:
        raise ValueError("Frame query must request full-height whole-group Body without a cropped domain")
    if not groups or any(not isinstance(group, GroupProjection) for group in groups):
        raise ValueError("Frame requires original whole-group projection facts")
    ids = {group.group_id for group in groups}
    if len(ids) != len(groups):
        raise ValueError("Frame group identities cannot be duplicated")
    if any(not isinstance(source, FieldResultEnvelope) or source.target["id"] not in ids for source in axis_envelopes):
        raise ValueError("PCA sources must belong to the declared group scope")
    _validate_axis_sources(axis_envelopes, groups, source_identity, query)
    if set(group_completeness) != ids or any(type(value) is not bool for value in group_completeness.values()):
        raise ValueError("every supplied group's Body completeness must be explicit")
    common = {"grid": grid.to_dict(), "axes": [axis.to_dict() for axis in axes],
              "analysis_plane": plane.to_dict(), "source_identity": _json_value(source_identity),
              "reference_provenance": _json_value(reference_provenance),
              "body_provenance": _json_value(body_provenance), "origin_offset": list(origin_offset),
              "integration_max_triangles": integration_max_triangles}
    sources = []
    for group in sorted(groups, key=lambda item: item.group_id):
        target = {"kind": "furniture_group", "id": group.group_id, "identity": group.group_id}
        observation = {"context": common, "group": _json_value(group),
                       "body_complete": group_completeness[group.group_id]}
        identity = build_field_result_cache_identity(
            target=target, query=query,
            channel_declarations=({"channel": SOURCE_CHANNEL, "polarity": "descriptive"},),
            input_fingerprint=fingerprint_evidence_dependency(observation),
            source_fingerprint=fingerprint_evidence_dependency(source_identity),
            recipe_fingerprint=fingerprint_evidence_dependency({"kernel": kernel.ALGORITHM_VERSION,
                                                                "budget": integration_max_triangles}),
            algorithm_version=kernel.ALGORITHM_VERSION, schema_version=PACKAGE_SCHEMA,
        )
        source_ids = tuple(sorted(set((group.group_id, grid.id, *group.source_refs, *grid.axis_refs))))
        sources.append(FieldResultEnvelope(
            target=target, query=query, raw_status=FieldResultStatus.COMPUTED,
            channel_set=(SOURCE_CHANNEL,), value={"channels": (EvidenceChannelRecord(
                channel=SOURCE_CHANNEL, required=True, polarity="descriptive", observation=observation,
                source_ids=source_ids,
                provenance={"algorithm_version": kernel.ALGORITHM_VERSION, "schema_version": PACKAGE_SCHEMA},
            ),)}, source_ids=source_ids, cache_identity=identity,
            provenance={"algorithm_version": kernel.ALGORITHM_VERSION, "schema_version": PACKAGE_SCHEMA},
        ))
    return tuple(sources) + axis_envelopes


def prepare_group_grid_contract(grid, axes, groups, axis_envelopes=(), *, query,
        source_identity, reference_provenance, body_provenance, group_completeness,
        origin_offset=(0., 0.), integration_max_triangles=kernel.INTEGRATION_MAX_TRIANGLES,
        analysis_context=None, package_planes=None, **unused):
    """Prepare exact source/contract data without a numerical kernel or cache read."""
    context = resolve_package_analysis_context((), analysis_context=analysis_context, package_planes=package_planes)
    plane = context.primary_plane
    parameters = PARAMETER_SCHEMA.resolve({"integration_max_triangles": integration_max_triangles})
    sources = _source_envelopes(
        grid, tuple(axes), tuple(groups), tuple(axis_envelopes), query=query, plane=plane,
        source_identity=source_identity, reference_provenance=reference_provenance,
        body_provenance=body_provenance, origin_offset=origin_offset,
        group_completeness=group_completeness,
        integration_max_triangles=parameters.effective_parameters["integration_max_triangles"],
    )
    recipe = {"kernel": kernel.ALGORITHM_VERSION, "publication": OUTPUT_FUNCTION_VERSION,
              "channels": kernel.CHANNELS, "parameters": parameters.identity_payload()}
    contract = build_evidence_package_contract(
        package_id=PACKAGE_ID, package_schema=PACKAGE_SCHEMA, producer=__name__,
        target_ids=tuple(source.target["identity"] for source in sources if SOURCE_CHANNEL in source.channel_set),
        dependencies={"scene": fingerprint_evidence_dependency(source_identity),
                      "model": fingerprint_evidence_dependency([_json_value(source) for source in sources]),
                      "source": fingerprint_evidence_dependency([source.cache_identity for source in sources]),
                      "plane": fingerprint_evidence_dependency(plane.to_dict()),
                      "query": fingerprint_evidence_dependency(query),
                      "recipe": fingerprint_evidence_dependency(recipe),
                      "channels": fingerprint_evidence_dependency(kernel.CHANNELS)},
        algorithm_version=OUTPUT_FUNCTION_VERSION, schema_version=PACKAGE_SCHEMA,
        parameter_snapshot=parameters,
    )
    return tuple(sorted(sources, key=lambda source: source.cache_identity["identity"])), contract


def _run_group_grid_alignment_intrinsic(
    grid: AuthoredGrid, axes: Iterable[AuthoredGridAxis], groups: Iterable[GroupProjection],
    axis_envelopes: Iterable[FieldResultEnvelope] = (), *, query: FieldQuery,
    source_identity: Mapping, reference_provenance: Mapping, body_provenance: Mapping,
    group_completeness: Mapping[str, bool], origin_offset=(0.0, 0.0),
    integration_max_triangles=kernel.INTEGRATION_MAX_TRIANGLES,
    analysis_context=None, package_planes=None, cache_path: Path | None = None,
    output_processor: EvidenceOutputProcessor | None = None, require_raw_cache_hit: bool = False,
) -> dict:
    """Own raw reuse, strict replay and independently cached optional processing."""
    context = resolve_package_analysis_context((), analysis_context=analysis_context, package_planes=package_planes)
    plane = context.primary_plane
    parameters = PARAMETER_SCHEMA.resolve({"integration_max_triangles": integration_max_triangles})
    sources = _source_envelopes(
        grid, tuple(axes), tuple(groups), tuple(axis_envelopes), query=query, plane=plane,
        source_identity=source_identity, reference_provenance=reference_provenance,
        body_provenance=body_provenance, origin_offset=origin_offset,
        group_completeness=group_completeness,
        integration_max_triangles=parameters.effective_parameters["integration_max_triangles"],
    )
    package = build_group_grid_alignment_evidence_package(output_processor=output_processor)
    recipe = {"kernel": kernel.ALGORITHM_VERSION, "publication": OUTPUT_FUNCTION_VERSION,
              "channels": kernel.CHANNELS, "parameters": parameters.identity_payload()}
    contract = build_evidence_package_contract(
        package_id=PACKAGE_ID, package_schema=PACKAGE_SCHEMA, producer=__name__,
        target_ids=tuple(source.target["identity"] for source in sources if SOURCE_CHANNEL in source.channel_set),
        dependencies={"scene": fingerprint_evidence_dependency(source_identity),
                      "model": fingerprint_evidence_dependency([_json_value(source) for source in sources]),
                      "source": fingerprint_evidence_dependency([source.cache_identity for source in sources]),
                      "plane": fingerprint_evidence_dependency(plane.to_dict()),
                      "query": fingerprint_evidence_dependency(query),
                      "recipe": fingerprint_evidence_dependency(recipe),
                      "channels": fingerprint_evidence_dependency(kernel.CHANNELS)},
        algorithm_version=OUTPUT_FUNCTION_VERSION, schema_version=PACKAGE_SCHEMA,
        parameter_snapshot=parameters,
    )
    cache_key = contract["package_identity"]
    cached = (load_raw_entry(cache_path, cache_key=cache_key, contract=contract, package=package)
              if cache_path is not None else None)
    expected_sources = tuple(sorted(sources, key=lambda source: source.cache_identity["identity"]))
    cache_hit = cached is not None and cached.raw_output.source_envelopes == expected_sources
    if cache_hit and _registered_source(source_identity):
        cache_hit = (_same_binding(cached.raw_output.source_envelopes, expected_sources)
                     and _output_bindings_match(cached.raw_output, _geometry_inputs(expected_sources)))
    if require_raw_cache_hit and not cache_hit:
        # Strict replay cannot calculate or publish replacement evidence for a rejected receipt.
        raise ValueError("Grid replay requires a current raw cache hit")
    # The reuse decision remains distinct from the fresh publication after recomputation.
    cache_status = evaluate_evidence_package_freshness(
        cached_contract=cached.cached_contract if cache_hit else None, current_contract=contract,
    )
    if cache_hit:
        cache_status["parameter_status"] = dict(cached.parameter_status)
        cache_status["reuse_origin"] = dict(cached.reuse_origin)
    raw_output = cached.raw_output if cache_hit else package.evaluate(sources, analysis_context=context)
    if cache_path is not None and not cache_hit:
        save_raw_output(cache_path, cache_key=cache_key, contract=contract, raw_output=raw_output)
    status = evaluate_evidence_package_freshness(cached_contract=contract, current_contract=contract)
    processed_output, processed_lookup = None, None
    if output_processor is not None:
        processed_path = (None if cache_path is None else Path(cache_path).parent / (
            "processed-" + processed_cache_key(raw_output, output_processor) + ".json"))
        processed_lookup = (load_processed_entry(processed_path, raw_output=raw_output, processor=output_processor)
                            if processed_path is not None and status["freshness"] == "fresh" else None)
        # Current publication freshness admits processing even after a cold raw-cache miss.
        processed_output = (processed_lookup.processed_output if processed_lookup is not None else
                            package.process_output(raw_output, package_freshness=status["freshness"],
                                                   analysis_context=context))
        if processed_path is not None and processed_lookup is None and processed_output.error_code is None:
            save_processed_output(processed_path, processed_output)
        if processed_lookup is not None:
            cache_status["processed_parameter_status"] = (
                None if processed_lookup.parameter_status is None else dict(processed_lookup.parameter_status))
            cache_status["processed_reuse_origin"] = dict(processed_lookup.reuse_origin)
    return {"raw_output": raw_output, "processed_output": processed_output, "contract": contract,
            "status": status, "processed_cache_hit": processed_lookup is not None,
            "cache_key": cache_key, "cache_hit": cache_hit, "cache_status": cache_status,
            "package_freshness": status["freshness"], "analysis_context": context}


def run_group_grid_alignment_package_from_retained_facts(*args, **options):
    """Replay authenticated historical Grid facts with non-current outer status."""
    from .current_scope_entry import label_result
    return label_result(_run_group_grid_alignment_intrinsic(*args, **options), "historical")


def run_group_grid_alignment_package(grid=None, axes=None, groups=None, axis_envelopes=None,
                                      *, current_owner, **options):
    """Gate before Grid/PCA source construction and current raw-cache reuse."""
    from .current_scope_entry import current_grid_arguments, label_result, revalidate_entry_owner
    scope = revalidate_entry_owner(current_owner)
    arguments = current_grid_arguments(scope, grid=grid, axes=axes, groups=groups,
                                       axis_envelopes=axis_envelopes, **options)
    result = label_result(_run_group_grid_alignment_intrinsic(**arguments), "current", scope)
    record = getattr(current_owner, "record_current_grid_publication", None)
    if callable(record):
        record(scope, result)
    return result


__all__ = ["PACKAGE_ID", "PACKAGE_SCHEMA", "SOURCE_CHANNEL", "PARAMETER_SCHEMA",
           "build_group_grid_alignment_evidence_package", "run_group_grid_alignment_package",
           "run_group_grid_alignment_package_from_retained_facts"]
