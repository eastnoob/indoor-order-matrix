"""Shared geometry evidence for the two current, independently selected Distance ports."""

from collections.abc import Mapping
from itertools import combinations
import math

from .field_core import (
    EvidenceChannelRecord, EvidenceChannelReference, FieldQuery, FieldResultEnvelope,
    FieldResultStatus, _canonical_json, build_field_result_cache_identity, fingerprint_evidence_dependency,
)

PORTS = {"euclidean_distance": "center_to_center_euclidean", "path_distance": "centroid_free_space_hybrid"}
PAIR_CHANNEL = "selected_group_distance_observation"
SCENE_CHANNEL = "group_distance_geometry_registration"
SHARED_SCHEMA = "group-distance-semantic/v2"
LEGACY_SCHEMA = "group-distance-semantic/v1"


def pair_targets(ids, source):
    """Derive a closed address set before reading any pair measurements."""
    from . import group_distance as kernel
    pairs = {pair: kernel._pair_id(pair, source) for pair in combinations(ids, 2)}
    return pairs or {(): "empty-scope:" + fingerprint_evidence_dependency(source)[:24]}


def pair_members(group_ids, members):
    """Look up the registered endpoints only, including the empty-scope diagnostic."""
    return tuple(sorted({str(ref) for group in group_ids for ref in members[group]})) or ("group-distance-input",)


def centroid_query(registration):
    """Exclude route-only request details from the centroid publication."""
    return FieldQuery("group-centroid-scope", frame=registration["frame"],
                      plane=registration["analysis_plane"], revision="centroid/1")


def scene_source(registration, query, port, inputs, parameters):
    """Publish the sole complete roster in a typed channel, bound to the selected inputs."""
    fingerprint = inputs["registration"]
    address = "distance-registration:" + fingerprint
    target = {"kind": "layout_scene", "id": address, "identity": address}
    version = f"group-distance-{port}/2"
    provenance = {"method": "group_distance_geometry_registration", "algorithm_version": version,
                  "schema_version": SHARED_SCHEMA, "dependency_fingerprints": inputs}
    if port == "path_distance":
        provenance.update({name: parameters[name] for name in ("query_context", "free_space_result_ref")})
    identity = build_field_result_cache_identity(
        target=target, query=query, channel_declarations=({"channel": SCENE_CHANNEL, "polarity": "descriptive"},),
        input_fingerprint=fingerprint_evidence_dependency(inputs), source_fingerprint=inputs["geometry"],
        recipe_fingerprint=inputs["recipe"], algorithm_version=version, schema_version=SHARED_SCHEMA)
    record = EvidenceChannelRecord(channel=SCENE_CHANNEL, required=True, polarity="descriptive",
        observation=registration, source_ids=(fingerprint,), provenance={"inherits_top_level": True})
    return FieldResultEnvelope(target=target, query=query, raw_status=FieldResultStatus.COMPUTED,
        channel_set=(SCENE_CHANNEL,), value={"channels": (record,)}, source_ids=(fingerprint,),
        provenance=provenance, cache_identity=identity)


def pair_provenance(scene):
    """Bind the pair's own source to the same scene referenced by the output lineage."""
    return {"method": "independent_group_distance", "algorithm_version": scene.provenance["algorithm_version"],
            "schema_version": SHARED_SCHEMA, "registration_ref": scene.cache_identity["identity"]}


def pair_identity(target, query, selected, inputs, version, schema):
    """Bind the selected raw observation and input digests without embedding scene geometry."""
    return build_field_result_cache_identity(target=target, query=query,
        channel_declarations=({"channel": PAIR_CHANNEL, "polarity": "descriptive", "units": "m"},),
        input_fingerprint=fingerprint_evidence_dependency({"selected": selected, "inputs": inputs}),
        source_fingerprint=inputs["geometry"], recipe_fingerprint=inputs["recipe"],
        algorithm_version=version, schema_version=schema)


def uses_shared_registration(raw):
    """Reject partial migrations as v2 instead of letting them fall back to legacy parsing."""
    return (any(row.provenance.get("schema_version") == SHARED_SCHEMA or "registration_ref" in row.provenance
                for row in raw.outputs)
            or any(source.target["kind"] == "layout_scene" or source.cache_identity["schema_version"] == SHARED_SCHEMA
                   for source in raw.source_envelopes))


def _validate_scene(scene, port, contract):
    """Recreate the scene identity from its contents and independently supplied contract."""
    from . import group_distance_evidence_package as owner
    from .current_scope_entry import validate_scope_reference

    if scene.channel_set != (SCENE_CHANNEL,) or len(scene.value["channels"]) != 1:
        raise ValueError("Distance requires one geometry registration channel")
    registration = scene.value["channels"][0].observation
    if (not isinstance(registration, Mapping)
            or set(registration) != {"source", "analysis_plane", "frame", "origin_offset", "members"}
            or not isinstance(registration["source"], Mapping)
            or not isinstance(registration["members"], Mapping)):
        raise ValueError("Invalid Distance geometry registration")
    scope = registration["source"].get("current_scope")
    validate_scope_reference(scope)
    for group, refs in registration["members"].items():
        if (not isinstance(group, str) or not group or not isinstance(refs, tuple)
                or any(not isinstance(ref, str) or not ref for ref in refs)):
            raise ValueError("Invalid registered Distance group or member")
    inputs = scene.provenance.get("dependency_fingerprints")
    if (not isinstance(inputs, Mapping) or not {"geometry", "recipe", "registration"} <= inputs.keys()
            or fingerprint_evidence_dependency(registration) != inputs["registration"]):
        raise ValueError("Distance geometry registration differs from its fingerprint")
    if contract is not None and (
            contract.package_id != owner.PACKAGE_ID or contract.output_port != port
            or contract.schema_version != SHARED_SCHEMA or contract.algorithm_version != f"group-distance-{port}/2"
            or contract.input_fingerprints != inputs or contract.source_fingerprint != inputs["geometry"]):
        raise ValueError("Distance registration differs from the selected raw contract")
    if port == "euclidean_distance":
        query = centroid_query(registration)
        values = {}
    else:
        query = scene.query
        if (fingerprint_evidence_dependency(query) != inputs.get("selected_query")
                or fingerprint_evidence_dependency(scope) != inputs.get("publication_scope")):
            raise ValueError("Path registration differs from the selected query or scope")
        if contract is None:
            values = {name: scene.provenance.get(name)
                      for name in ("query_context", "free_space_result_ref")}
        else:
            values = contract.parameter_projection["values"]
        if not {"query_context", "free_space_result_ref"} <= values.keys():
            raise ValueError("Path registration lacks query or free-space reference")
    # Python equality merges booleans with numbers. Compare the actual wire
    # declarations, including route metadata and coordinates, before reuse.
    if _canonical_json(scene) != _canonical_json(scene_source(registration, query, port, inputs, values)):
        raise ValueError("Distance registration source identity or query differs")
    return registration, inputs


def _check_endpoints(selected, ids, members, port):
    """Check both endpoint audits, including the original member lineage for native routes."""
    audits = selected.get("geometry_audit")
    if not isinstance(audits, Mapping) or set(audits) != set(ids):
        raise ValueError("Distance geometry audit must cover both registered endpoints")
    for group in ids:
        audit = audits[group]
        if not isinstance(audit, Mapping):
            raise ValueError("Invalid Distance endpoint audit")
        # Missing endpoint geometry retains a reason instead of a centroid.
        unavailable = audit.get("status") in ("not_available", "invalid")
        if ("source_refs" in audit or not unavailable) and audit.get("source_refs") != members[group]:
            raise ValueError("Distance endpoint member refs differ from registration")
    if port == "path_distance" and ids and "repair_diagnostics" not in selected:
        lineage = selected.get("lineage")
        if (not isinstance(lineage, Mapping)
                or lineage.get("group_source_refs") != {group: members[group] for group in ids}):
            raise ValueError("Path member lineage differs from registration")


def _check_reading(port, row, source, record):
    """Require coherent metre observations before consumption, without recomputing distances."""
    from .group_distance_evidence_package import _as_status

    obs = row.observation
    reading = record.observation.get(PORTS[port])
    status = obs.get("raw_status")
    if (not isinstance(reading, Mapping) or _canonical_json(obs.get("distance")) != _canonical_json(reading)
            or "value" not in obs or "value" not in reading or status != reading.get("status")
            or not record.units == row.scale.units == obs.get("units") == reading.get("units") == "m"
            or not source.raw_status == record.status == row.status == _as_status(status)):
        raise ValueError("Inconsistent Distance status, units or measurement")
    for value in (obs["value"], reading["value"]):
        if value is not None and (type(value) not in (float, int) or not math.isfinite(value) or value < 0):
            raise ValueError("Invalid Distance measurement")
    if port == "euclidean_distance" and (
            status not in ("computed", "not_available", "invalid")
            or (status == "computed") != (reading["value"] is not None)
            or (status == "computed") != (obs["value"] is not None)
            or (not obs["group_ids"] and status != "not_available")):
        raise ValueError("Invalid Euclidean measurement status")
    # The raw port itself is a consumer-facing result. A different version
    # at the same address must still agree with its own source measurement.
    if type(obs["value"]) is not type(reading["value"]) or obs["value"] != reading["value"]:
        raise ValueError("Distance value differs from its source measurement")


def validate_registration(raw, contract=None, *, port=None):
    """Check scene, pair membership, addresses and exact lineage without remeasuring distances."""
    from . import group_distance_evidence_package as owner

    if (raw.package_id != owner.PACKAGE_ID or raw.output_function != owner.OUTPUT_FUNCTION_ID
            or raw.output_function_version != owner.OUTPUT_FUNCTION_VERSION or raw.dependencies):
        raise ValueError("Invalid Distance publication owner")
    selected_port = contract.output_port if contract is not None else port or "euclidean_distance"
    if selected_port not in PORTS or (port is not None and port != selected_port):
        raise ValueError("Unknown registered Distance port")
    scenes = [source for source in raw.source_envelopes if source.target["kind"] == "layout_scene"]
    if len(scenes) != 1 or len(raw.source_envelopes) != len(raw.outputs) + 1:
        raise ValueError("Distance requires one scene registration and a source for every pair")
    scene = scenes[0]
    registration, inputs = _validate_scene(scene, selected_port, contract)
    members = registration["members"]
    expected = pair_targets(sorted(members), inputs["registration"])
    scene_ref = EvidenceChannelReference.from_envelope(scene, SCENE_CHANNEL)
    registered_query = _canonical_json(scene.query)
    provenance = pair_provenance(scene)
    sources = {source.target["identity"]: source for source in raw.source_envelopes if source is not scene}
    # Pop addresses from the independently reconstructed roster: duplicate, missing,
    # reversed and foreign endpoints cannot pass by merely preserving the pair count.
    for row in raw.outputs:
        obs = row.observation
        ids = obs.get("group_ids") if isinstance(obs, Mapping) else None
        if not isinstance(ids, tuple) or any(not isinstance(group, str) for group in ids):
            raise ValueError("Distance requires canonical pair endpoints")
        address = expected.pop(ids, None)
        source = sources.pop(address, None)
        if (source is None or source.channel_set != (PAIR_CHANNEL,) or len(source.value["channels"]) != 1
                or row.target != {"kind": "furniture_group_pair", "id": address, "identity": address}
                or row.channel != selected_port or obs.get("pair_id") != address or source.target != row.target):
            raise ValueError("Distance pair or source address differs from registration")
        record = source.value["channels"][0]
        selected = record.observation
        refs = pair_members(ids, members)
        if (not isinstance(selected, Mapping) or selected.get("pair_id") != address
                or selected.get("group_ids") != ids or _canonical_json(source.query) != registered_query
                or not record.required or record.polarity != "descriptive"
                or not row.provenance == source.provenance == record.provenance == provenance
                or not row.source_ids == source.source_ids == record.source_ids == refs
                or len(row.derived_from) != 2 or set(row.derived_from) != {
                    scene_ref, EvidenceChannelReference.from_envelope(source, PAIR_CHANNEL)}
                or source.cache_identity != pair_identity(row.target, scene.query, selected, inputs,
                                                          provenance["algorithm_version"], SHARED_SCHEMA)):
            raise ValueError("Distance pair source or registration reference differs")
        _check_endpoints(selected, ids, members, selected_port)
        _check_reading(selected_port, row, source, record)
    if expected or sources:
        raise ValueError("Incomplete registered Distance pair scope")
    return registration
