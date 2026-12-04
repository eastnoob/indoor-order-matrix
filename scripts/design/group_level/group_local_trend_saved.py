"""Save and open pinned local-trend publications without current-domain authority."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations
import json
from math import isfinite
from pathlib import Path
from types import SimpleNamespace

from shapely.geometry import shape

if __package__.count(".") == 3:
    from ....features import field_core as core, group_local_trend_publication as publication
    from ....features.evidence_package_storage import serialize_raw_output_bytes
    from ....features.group_local_trend_storage import (
        MAX_MANIFEST_BYTES, LocalTrendObjectStore, _absolute, _checked_path, _encoded_size, _read_bytes)
    from ....features.group_local_trend_wall_geometry import AnalyticCircleCarrier, AnalyticLineCarrier, SupportInterval
else:
    from features import field_core as core, group_local_trend_publication as publication
    from features.evidence_package_storage import serialize_raw_output_bytes
    from features.group_local_trend_storage import (
        MAX_MANIFEST_BYTES, LocalTrendObjectStore, _absolute, _checked_path, _encoded_size, _read_bytes)
    from features.group_local_trend_wall_geometry import AnalyticCircleCarrier, AnalyticLineCarrier, SupportInterval


MANIFEST = "manifest.json"
SOURCE_IFC = "current-pinned-ifc"
CONTROL = "controlled-fixture"
FILES = ("raw_receipt.json", "contract.json", "status.json", "input_receipt.json",
         "long_results.json", "audit.json", "plan_geometry.json")
COMPACT_FILES = FILES[:4]
SAVED_V1 = "local-trend-saved/1"
SAVED_V2 = "local-trend-saved/2"

# These are explicitly enrolled releases of the saved publisher's view contract.
# A new renderer can reread either release without retroactively altering it.
ENROLLED_VIEWS = (
    ("group-local-trend-preview/1", 15432, "b5dfffc2e505cfc7e0a62b8bff81306e5620464b5308fb76283cc3388f25dc7c"),
    ("group-local-trend-preview/2", 25287, "9dc19a7f5f92257461323e7b6c54ee130e7b10350097d94905ad1909158c6a1f"),
    ("group-local-trend-preview/3", 27105, "3e07c61db00dafed577dce22c9b13c519d21262f2f4ad3aaf1b2a21e7039810d"),
)


@dataclass(frozen=True)
class SavedLocalTrend:
    """An independently pinned, retained publication and its authenticated joins."""

    directory: Path
    manifest_sha256: str
    manifest: dict
    raw: object
    contract: dict
    status: dict
    table: dict
    audit: dict
    plan: dict


def json_bytes(value):
    """Preserve JSON types and complete numeric receipts in deterministic bytes."""
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


def _manifest_bytes(value):
    """Keep the existing UTF-8 form within the version-independent marker limit."""
    _encoded_size(value, MAX_MANIFEST_BYTES - 1, label="manifest", ascii_only=False)
    return json_bytes(value)


def _object(fields):
    """Reject ambiguous JSON keys instead of accepting their last occurrence."""
    result = dict(fields)
    if len(result) != len(fields):
        raise ValueError("saved JSON has duplicate keys")
    return result


def _nonfinite(value):
    """Reject literal infinity and overflowed JSON exponents."""
    raise ValueError(f"saved JSON has a nonfinite number: {value}")


def _float(value):
    """Require a finite decoded binary64 value."""
    result = float(value)
    return result if isfinite(result) else _nonfinite(value)


def strict_json(payload):
    """Read one complete UTF-8 JSON document, rejecting duplicate or nonfinite data."""
    return json.loads(payload.decode("utf-8"), object_pairs_hook=_object,
                      parse_constant=_nonfinite, parse_float=_float)


def artifact_identity(payload):
    """Bind the byte count and digest of an already read artifact."""
    return {"bytes": len(payload), "sha256": sha256(payload).hexdigest()}


def body_mesh_digest(*, vertices, triangles, units, world_transform, blender_world_to_m, transform_applied):
    """Hash just the stable world-coordinate mesh evidence shared by capture and the plan."""
    values = {"vertices": [list(map(float, point)) for point in vertices], "triangles": triangles,
              "units": units, "world_transform": world_transform,
              "blender_world_to_m": blender_world_to_m, "transform_applied": transform_applied}
    return core.fingerprint_evidence_dependency(values)


def _view_identity(enrollment):
    """Encode one enrolled saved-view provenance record in the original manifest shape."""
    version, size, digest = enrollment
    return {"version": version, "implementation": {"bytes": size, "sha256": digest}}


def _source_pin(source, world, source_context, origin):
    """Require the registered on-disk IFC identity for an IFC-origin bundle."""
    if origin == SOURCE_IFC and (
            source["schema"] != "IFC4" or type(source["bytes"]) is not int or source["bytes"] <= 0
            or not isinstance(source["sha256"], str) or len(source["sha256"]) != 64
            or source != source_context.get("pinned_ifc")
            or source["project_global_id"] != world.get("project_global_id")
            or source["sha256"] != world.get("external_dependencies", {}).get("linked_ifc")):
        raise ValueError("saved IFC pin differs from the observed world source")


def _unique(records, key):
    """Index one complete roster without silently discarding duplicate identities."""
    result = {item[key]: item for item in records}
    if len(result) != len(records):
        raise ValueError(f"duplicate saved {key}")
    return result


def _require_polygon(record):
    """Check that a saved footprint can be shown as a complete, nonempty polygon."""
    polygon = shape(record)
    if polygon.geom_type not in {"Polygon", "MultiPolygon"} or not polygon.is_valid or polygon.area <= 0:
        raise ValueError("invalid saved plan polygon")


def _address(target, channel):
    """Identify an output by its original layer, identity and channel."""
    if target["id"] != target["identity"]:
        raise ValueError("saved output does not carry its original target identity")
    return target["kind"], target["id"], channel


def _row_id(output_id, address):
    """Keep punctuation and Unicode in original identities unambiguous."""
    return json.dumps([output_id, *address], ensure_ascii=False, separators=(",", ":"))


def _source_facts(raw):
    """Index all actual sources and find the sole scope, group and wall fact records."""
    envelopes = _unique([{"result_identity": item["cache_identity"]["identity"], "envelope": item}
                         for item in raw["source_envelopes"]], "result_identity")
    group_facts, wall_facts, scope_facts, trends = [], [], [], []
    for result_id, item in envelopes.items():
        envelope = item["envelope"]
        target = envelope["target"]
        if target["id"] != target["identity"]:
            raise ValueError("saved source target identity differs from its original ID")
        channels = _unique((envelope["value"] or {}).get("channels", ()), "channel")
        item["channels"] = {name: index for index, name in enumerate(channels)}
        if publication.SCOPE_CHANNEL in channels:
            scope = channels[publication.SCOPE_CHANNEL]["observation"]
            scope_facts.append((target, result_id, scope))
            for channel, record in channels.items():
                if channel == publication.SCOPE_CHANNEL:
                    continue
                wall = record["observation"]
                wall_id = wall["wall_id"]
                if channel != publication._wall_source_channel(wall_id):
                    raise ValueError("wall source address differs from its original wall")
                wall_facts.append(wall)
        elif publication.GROUP_CHANNEL in channels:
            group = channels[publication.GROUP_CHANNEL]["observation"]
            if list(channels) != [publication.GROUP_CHANNEL] or target["kind"] != "furniture_group" or group["group_id"] != target["id"]:
                raise ValueError("group fact differs from its original target")
            group_facts.append(group)
        else:
            trends.append(envelope)
    if len(scope_facts) != 1 or scope_facts[0][0]["kind"] != "layout_scene":
        raise ValueError("one real scope source envelope is required")
    target, result_id, scope = scope_facts[0]
    return (envelopes, target["id"], result_id, scope, _unique(group_facts, "group_id"),
            _unique(wall_facts, "wall_id"), _unique(
                [{"id": item["target"]["id"], "value": item} for item in trends], "id"))


def _group_plan(scope, groups, selected_body=None):
    """Copy each original Body projection, keeping missing members and exclusions visible."""
    scene = scope["original_scene"]
    authored = _unique(scene["authored_groups"], "id")
    members = _unique(scene["source_objects"], "id")
    geometries = _unique(scene["geometries"], "id")
    admissions = _unique(scope["admissions"], "group_id")
    admitted = {key for key, item in admissions.items() if item["status"] == "admitted"}
    if set(admissions) != set(authored) or admitted != set(groups) or sorted(admitted) != scope["admitted_group_ids"]:
        raise ValueError("saved original groups, scope admissions and numeric roster disagree")
    plan, audit = [], []
    for group_id, admission in admissions.items():
        group = authored[group_id]
        member_ids = admission["member_ids"]
        if sorted(set(group["member_refs"])) != member_ids or (group_id in groups and
                sorted(groups[group_id]["member_ids"]) != member_ids):
            raise ValueError("saved scope lost an original group member")
        evidence = _unique(admission["member_evidence"], "member_id")
        if (not set(evidence) <= set(member_ids) or
                (group["group_role"] == "furniture_group" and set(evidence) != set(member_ids))):
            raise ValueError("saved member Body evidence roster differs")
        footprint = admission["footprint"]
        if footprint is not None:
            _require_polygon(footprint)
        plan_members, audit_members = [], []
        for member_id in member_ids:
            original = members.get(member_id)
            proof = evidence.get(member_id, {"member_id": member_id, "status": "excluded",
                                             "reason": admission["reason"]})
            if proof["status"] == "computed":
                refs = proof["geometry_refs"]
                if (original is None or original["source_role"] == "analysis_substitute"
                        or refs != original["geometry_refs"] or not refs or
                        any(ref not in geometries for ref in refs)):
                    raise ValueError("member projection has no bound original Body geometry")
                for ref in refs:
                    geometry = geometries[ref]
                    # Saved plan geometry must trace to the admitted original mesh.
                    # A typed Analysis substitute never owns this projection.
                    provenance = geometry["local_to_world_provenance"]
                    if (geometry["units"] != "m" or not provenance or
                            provenance.get("world_transform_applied") is False):
                        raise ValueError("saved Body geometry lacks world metre provenance")
                if selected_body is not None:
                    # The native capture handoff stores one indexed mesh per original.
                    # Check it against the owner receipt, without opening the IFC.
                    body = selected_body.get(member_id)
                    if len(refs) != 1 or body is None or body["mesh_digest"] != body_mesh_digest(
                            vertices=geometry["vertices"], triangles=geometry["triangle_indices"], units=geometry["units"],
                            world_transform=provenance.get("capture_world_transform"),
                            blender_world_to_m=provenance.get("blender_world_to_m"),
                            transform_applied=provenance["world_transform_applied"]):
                        raise ValueError("saved member mesh differs from selected original Body proof")
                _require_polygon(proof["footprint"])
            elif group_id in admitted:
                raise ValueError("an admitted member is missing its complete Body footprint")
            plan_members.append({"member_id": member_id, "status": proof["status"],
                                 "reason": proof.get("reason"), "geometry_refs": proof.get("geometry_refs", []),
                                 "footprint": proof.get("footprint")})
            audit_members.append({"member_id": member_id, "original": original, "body_evidence": proof,
                                  "selected_ifc_body": None if selected_body is None else selected_body.get(member_id)})
        plan.append({"group_id": group_id, "code": group["provenance"].get("group_code"), "status": admission["status"],
                     "reason": admission["reason"], "footprint": footprint, "members": plan_members})
        audit.append({"group_id": group_id, "authored_group": group, "admission": admission,
                      "members": audit_members, "numeric_source": groups.get(group_id)})
    return plan, audit


def _wall_plan(walls, plane, scope):
    """Keep only proved support for drawing and preserve every original wall status."""
    result = []
    for wall_id, fact in walls.items():
        coverage = fact["coverage"]
        if (coverage.get("analysis_plane", plane) != plane or coverage["domain_ref"] != scope["domain"]["id"]
                or coverage["scope_content_fingerprint"] != scope["content_fingerprint"]):
            raise ValueError("saved wall support differs from the scope or plane")
        definitions = _unique(fact["carriers"], "source_ref")
        carriers, plan_carriers = {}, []
        for reference, definition in definitions.items():
            kind = definition["kind"]
            carrier_type = {"line": AnalyticLineCarrier,
                "derived_prismatic_wall_longitudinal_axis": AnalyticLineCarrier,
                "estimated_surface_pca_wall_longitudinal_axis": AnalyticLineCarrier,
                "circle": AnalyticCircleCarrier}.get(kind)
            if carrier_type is None:
                raise ValueError("saved wall carrier kind is not supported")
            # Rebuild every carrier through its validated geometry contract,
            # including excluded carriers with no drawable support. The derived
            # label records strict or estimated origin; the plan uses the
            # geometric line tag while the audit retains direction provenance.
            carrier = carrier_type(**definition)
            carriers[reference] = carrier
            plan_carriers.append({**carrier.to_dict(),
                "kind": "line" if isinstance(carrier, AnalyticLineCarrier) else "circle"})
        for interval in fact["support_intervals"]:
            carrier = carriers[interval["carrier_ref"]]
            support = SupportInterval(**interval)
            if support.start != interval["start"] or support.end != interval["end"] or not 0 <= support.start < support.end <= carrier.length:
                raise ValueError("saved wall interval is outside its original analytic carrier")
        result.append({"wall_id": wall_id, "status": fact["status"], "scope_status": coverage["scope_status"],
                       "support_status": coverage.get("support_status"), "carriers": plan_carriers,
                       "support_intervals": fact["support_intervals"], "source_refs": fact["source_refs"],
                       "failures": fact["failures"]})
    return result


def _bound_contract(manifest, receipt, contract, input_receipt, saved_facts):
    """Verify all seven package dependencies from retained content, without scoring."""
    raw = receipt["raw_output"]
    envelopes, scene_id, _, scope, groups, walls, trends = saved_facts
    if (contract != core._validate_evidence_package_contract(contract) or
            contract["package_id"] != publication.PACKAGE_ID or
            contract["package_schema"] != publication.PACKAGE_SCHEMA or
            contract["schema_version"] != publication.PACKAGE_SCHEMA or
            contract["algorithm_version"] != publication.OUTPUT_FUNCTION_VERSION or
            contract["producer"] not in {
                "features.group_local_trend_evidence_package",
                "order_analyzer.features.group_local_trend_evidence_package",
                "local_adaptation_worktree.features.group_local_trend_evidence_package",
            } or contract.get("artifacts") or "parameter_snapshot" in contract):
        raise ValueError("saved package contract producer, version or declaration differs")
    if (receipt["contract"] != contract or receipt["cache_key"] != contract["package_identity"]
            or manifest["package_identity"] != contract["package_identity"]
            or manifest["scene_id"] != scene_id or manifest["scope_fingerprint"] != scope["content_fingerprint"]):
        raise ValueError("saved package contract, scope or scene join differs")
    original_context = scope["original_scene"]["context"]
    metric_context = scope["metric_scene"]["context"]
    domain_context = scope["binding"]["current_inputs"]["domain_context"]
    plane = original_context["analysis_plane"]
    world = original_context["world_coordinate_system"]
    query = input_receipt["query"]
    if (any(context["analysis_plane"] != plane or context["world_coordinate_system"] != world
            or context["analysis_length_unit"] != "m" for context in (original_context, metric_context, domain_context))
            or any(item["envelope"]["query"] != query for item in envelopes.values()) or query["plane"] != plane
            or manifest["plane"] != plane or manifest["world"] != world):
        raise ValueError("saved source, domain and metric plane/world join differs")
    _source_pin(manifest["source"], world, input_receipt["source_context"], manifest["origin"])
    _validate_compact_scope_bindings(scope, trends, input_receipt["source_context"])
    ordered_groups = sorted(groups)
    pair_scope = list(combinations(ordered_groups, 2))
    expected = publication._expected_addresses(scene_id, SimpleNamespace(
        groups=[SimpleNamespace(group_id=key) for key in ordered_groups],
        walls=[SimpleNamespace(wall_id=key) for key in walls]))
    rows = {_address(item["target"], item["channel"]): item for item in raw["outputs"]}
    if rows.keys() != expected or len(rows) != len(raw["outputs"]):
        raise ValueError("saved publication lacks the exact original row roster")
    if sorted({scene_id, *groups, *(publication._pair_id(pair) for pair in pair_scope)}) != contract["target_ids"]:
        raise ValueError("saved contract target roster differs")
    for group_id, item in trends.items():
        envelope = item["value"]
        if (group_id not in groups or envelope["target"]["kind"] != "furniture_group"
                or envelope["provenance"].get("method") != "group_self_description_trend_descriptors"):
            raise ValueError("saved trend envelope differs from its admitted original")
    facts = {"groups": [groups[key] for key in ordered_groups], "walls": [walls[key] for key in sorted(walls)],
             "trend_envelopes": [trends[key]["value"] for key in sorted(trends)],
             "selections": input_receipt["selections"], "source_context": input_receipt["source_context"],
             "scope": scope, "query": query}
    scales = rows["layout_scene", scene_id, "scale_diagnostics"]["observation"]
    # The saved policy includes realized work and lineage alongside the fixed
    # recipe fields used by the input contract.
    policy = {key: value for key, value in scales["numerical_policy"].items()
              if key not in {"panels_used_total", "calculation_graph"}}
    recipe = {"kernel": {"recipe": scales["recipe"], "numerical_policy": policy},
              "publication": publication.OUTPUT_FUNCTION_VERSION, "schema": publication.PACKAGE_SCHEMA,
              "distance_source": "complete_original_body_centroids"}
    dependencies = {"scene": {"scene_id": scene_id, "source": facts["source_context"]},
                    "model": {"scope": scope, "pair_scope": pair_scope},
                    "source": {"facts": facts, "source_envelopes": raw["source_envelopes"]},
                    "plane": plane, "query": query, "recipe": recipe, "channels": sorted(expected)}
    declared = {item["name"]: item["fingerprint"] for item in contract["dependencies"]}
    if declared != {name: core.fingerprint_evidence_dependency(value) for name, value in dependencies.items()}:
        raise ValueError("saved package dependency payload differs from the contract")
    roster = rows["layout_scene", scene_id, "scope_diagnostics"]["observation"]["original_wall_roster"]
    if roster != facts["walls"]:
        raise ValueError("published wall roster differs from original wall evidence")
    return rows, recipe


def _validate_compact_scope_bindings(scope, trends, source_context):
    """Join compact current bindings to the independently retained complete scene."""
    bindings = [item["value"]["provenance"].get("confirmed_scope") for item in trends.values()]
    bindings.append(source_context.get("current_scope"))
    for binding in bindings:
        if binding is not None and (not isinstance(binding, dict) or binding.get("schema") not in {
                "current-complete-original-scope/1", "current-complete-original-scope/2"}):
            raise ValueError("saved current scope binding schema is not enrolled")
    compact = [binding for binding in bindings if isinstance(binding, dict)
               and binding.get("schema") == "current-complete-original-scope/2"]
    if not compact:
        # Historical envelopes retain their original full-scene /1 contract.
        # Do not rewrite their declarations or their already enrolled bytes.
        return
    if len(compact) != len(bindings):
        raise ValueError("saved compact scope declarations are incomplete or mixed")
    expected = {"schema": "current-complete-original-scope/2", "fingerprint": scope["content_fingerprint"],
                "binding": scope["binding"], "admissions": scope["admissions"],
                "metric_scene_fingerprint": core.fingerprint_evidence_dependency(scope["metric_scene"])}
    for binding in compact:
        # A digest is useful only when it is recomputed from the full saved
        # source scene; IDs or a self-consistent replacement hash are insufficient.
        if binding != expected:
            raise ValueError("saved compact scope binding differs from complete retained scope")


def _row_indexes(address, row, scene_id, output_id):
    """Resolve pair and wall addresses and link scalar readings to their diagnostics."""
    kind, identity, channel = address
    mode = channel[-1] if channel.rsplit("_", 1)[-1] in publication.MODES else None
    wall_id = None
    pair = None
    if kind == "furniture_group_pair":
        pair = json.loads(identity)
        diagnostic = (kind, identity, "pair_diagnostics")
    elif channel.startswith("group_wall:"):
        wall_id, item = json.loads(channel.removeprefix("group_wall:"))
        mode = item if item in publication.MODES else None
        diagnostic = (kind, identity, publication.group_wall_channel(wall_id, "diagnostics"))
    elif kind == "furniture_group":
        diagnostic = (kind, identity, "node_diagnostics")
    else:
        diagnostic = address if channel.endswith("_diagnostics") else ("layout_scene", scene_id, "scene_diagnostics")
    if mode is not None and wall_id is None:
        numerical = row["provenance"]["numerical_receipt"]
        if (row["scale"] != core._json_value(publication._score_scale(mode))
                or row["observation"] != numerical["value"] or row["status"] != numerical["status"]):
            raise ValueError("saved scalar reading, scale and numerical receipt differ")
        value = row["observation"]
        if value is not None and (type(value) not in (int, float) or not 0 <= value <= 1
                                  or not numerical["bounds"][0] <= value <= numerical["bounds"][1]):
            raise ValueError("saved reading is outside its bounded numerical receipt")
    return mode, pair, wall_id, _row_id(output_id, diagnostic)


def _check_diagnostic_address(row, address, pair, wall_id):
    """Reject group, pair and wall diagnostics attached to different originals."""
    _, identity, channel = address
    if channel == "node_diagnostics" and row["observation"]["group_id"] != identity:
        raise ValueError("node diagnostic belongs to a different original group")
    if channel == "pair_diagnostics" and row["observation"]["group_ids"] != pair:
        raise ValueError("pair diagnostic belongs to different original groups")
    if wall_id is not None and channel == publication.group_wall_channel(wall_id, "diagnostics"):
        if (row["observation"]["group_id"], row["observation"]["wall_id"]) != (identity, wall_id):
            raise ValueError("wall diagnostic belongs to a different original group or wall")


def _views(manifest, receipt, contract, status, input_receipt):
    """Build lossless address/audit indexes from the already published observations."""
    raw = receipt["raw_output"]
    saved_facts = _source_facts(raw)
    envelopes, scene_id, scope_result_id, scope, groups, walls, _ = saved_facts
    rows, recipe = _bound_contract(manifest, receipt, contract, input_receipt, saved_facts)
    scope_id = scope["content_fingerprint"]
    if (scope["binding"]["scope_polygon"] != scope["polygon"] or scope["binding"]["domain"] != scope["domain"]
            or scope["binding"]["admitted_group_ids"] != scope["admitted_group_ids"]):
        raise ValueError("saved domain or admission binding differs")
    package_status = status["package_status"]
    cached = contract if status["cache_hit"] else None
    expected_cache_status = core._json_value(core.evaluate_evidence_package_freshness(
        cached_contract=cached, current_contract=contract))
    if (status["origin"] != manifest["origin"] or status["package_identity"] != manifest["package_identity"]
            or status["cache_status"] != expected_cache_status
            or package_status != {"freshness": "fresh", "recompute_required": False, "reasons": [],
                                  "affected_targets": [], "current_scope_fingerprint": scope_id,
                                  "authentication": "independent_current_owner_and_complete_fact_binding"}):
        raise ValueError("saved generation-time status is inconsistent")
    _require_polygon(scope["polygon"])
    selected_body = input_receipt["source_context"]["ifc_selected_body"] if manifest["origin"] == SOURCE_IFC else None
    plan_groups, audit_groups = _group_plan(scope, groups, selected_body)
    plan_walls = _wall_plan(walls, manifest["plane"], scope)
    output_id = raw["output_identity"]
    common = {"package_identity": contract["package_identity"], "output_identity": output_id,
              "payload_fingerprint": raw["payload_fingerprint"], "receipt_fingerprint": receipt["receipt_fingerprint"],
              "scope_fingerprint": scope_id, "domain_id": scope["domain"]["id"]}
    reference = {"result_identity": scope_result_id, "target_identity": scene_id, "channel": publication.SCOPE_CHANNEL}
    recipe_id = _row_id(output_id, ("layout_scene", scene_id, "scale_diagnostics"))
    audit = {"schema": "local-trend-audit/1", **common, "scope_source": reference,
             "groups": audit_groups, "walls": list(walls.values()), "selections": input_receipt["selections"]}
    plan = {"schema": "local-trend-plan/1", **common, "plane": manifest["plane"], "world": manifest["world"],
            "units": "m", "domain": scope["polygon"], "groups": plan_groups, "walls": plan_walls}
    table_rows = []
    for address, row in rows.items():
        mode, pair, wall_id, diagnostic = _row_indexes(address, row, scene_id, output_id)
        _check_diagnostic_address(row, address, pair, wall_id)
        table_rows.append({"row_id": _row_id(output_id, address), "mode": mode, "pair_group_ids": pair,
                           "wall_id": wall_id, "diagnostics_row_id": diagnostic,
                           "scope_source": reference, "recipe_row_id": recipe_id, **row})
    table = {"schema": "local-trend-long-results/1", **common, "scope_source": reference, "recipe": recipe,
             "recipe_row_id": recipe_id, "source": manifest["source"], "dependencies": contract["dependencies"],
             "source_envelopes": envelopes, "rows": table_rows}
    return table, audit, plan


def _publish_compact_saved(directory, manifest, receipt, contract, status, inputs, *, storage_root):
    """Publish prevalidated logical roles to /2, preserving their provenance labels."""
    directory = _checked_path(_absolute(directory))
    store = LocalTrendObjectStore(storage_root)
    if store.root not in (directory, directory.parent):
        raise ValueError("saved local trend storage must be in its own directory or its parent")
    if (directory == store.root and directory.is_dir() and
            {path.name for path in directory.iterdir()} <= {"cache.json", "objects"}):
        # An own-root cache can create the pool before its first publication.
        pass
    else:
        directory.mkdir(parents=True, exist_ok=False)
    manifest = {**manifest, "schema": SAVED_V2, "storage_root": "self" if store.root == directory else "parent",
                "artifacts": {name: store.write_document(value) for name, value in
                              zip(COMPACT_FILES, (receipt, contract, status, inputs), strict=True)}}
    # Publish the completion marker only once all authoritative roles exist.
    payload = _manifest_bytes(manifest)
    store.publish_manifest(directory / MANIFEST, payload)
    return artifact_identity(payload)["sha256"]


def save_local_trend(directory, result, *, scene_id, source, origin, storage_root=None):
    """Write a new saved delivery from a successful run, returning the manifest pin."""
    if origin not in {SOURCE_IFC, CONTROL} or result["raw_output"] is None:
        raise ValueError("a successful publication and explicit artifact origin are required")
    contract = core._json_value(result["contract"])
    raw_bytes = serialize_raw_output_bytes(cache_key=result["cache_key"], contract=contract,
                                           raw_output=result["raw_output"])
    receipt = strict_json(raw_bytes)
    inputs = result["current_inputs"]
    context = result["scope"].original_scene.context
    view = ENROLLED_VIEWS[1] if storage_root is None else ENROLLED_VIEWS[-1]
    manifest = {"schema": SAVED_V1, "origin": origin, "scene_id": scene_id, "source": source,
                "plane": context.analysis_plane.to_dict(), "world": core._json_value(context.world_coordinate_system),
                "scope_fingerprint": result["scope"].content_fingerprint, "view": _view_identity(view),
                "package_identity": contract["package_identity"], "receipt_fingerprint": receipt["receipt_fingerprint"],
                "output_identity": receipt["raw_output"]["output_identity"],
                "payload_fingerprint": receipt["raw_output"]["payload_fingerprint"]}
    status = {"schema": "local-trend-run-status/1", "origin": origin,
              "package_identity": result["cache_key"], "cache_hit": result["cache_hit"],
              "package_status": core._json_value(result["status"]), "cache_status": core._json_value(result["cache_status"])}
    inputs = {"schema": "local-trend-input-receipt/1", "query": core._json_value(inputs.trend_query),
              "source_context": core._json_value(inputs.source_identity),
              "selections": core._json_value(sorted(inputs.selected_analysis, key=lambda item: item.member_id))}
    if storage_root is not None:
        _views(manifest, receipt, contract, status, inputs)
        return _publish_compact_saved(directory, manifest, receipt, contract, status, inputs, storage_root=storage_root)
    table, audit, plan = _views(manifest, receipt, contract, status, inputs)
    artifacts = dict(zip(FILES, (raw_bytes, *(json_bytes(item) for item in (contract, status, inputs, table, audit, plan))),
                         strict=True))
    manifest["artifacts"] = {name: artifact_identity(payload) for name, payload in artifacts.items()}
    payload = _manifest_bytes(manifest)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    # A manifest is the completion marker. Partial writes cannot open as a bundle.
    for name, artifact in artifacts.items():
        (directory / name).write_bytes(artifact)
    (directory / MANIFEST).write_bytes(payload)
    return artifact_identity(payload)["sha256"]


def load_saved_local_trend(directory, *, manifest_sha256):
    """Open independently pinned saved outputs, without obtaining current authorization."""
    directory = Path(directory)
    manifest_path = _absolute(directory / MANIFEST)
    # The version is untrusted until after the bounded read and pin check.
    payload = _read_bytes(manifest_path, MAX_MANIFEST_BYTES)
    if artifact_identity(payload)["sha256"] != manifest_sha256:
        raise ValueError("saved manifest does not match its independently supplied SHA-256")
    try:
        manifest = strict_json(payload)
        compact = manifest["schema"] == SAVED_V2
        roles = COMPACT_FILES if compact else FILES
        required = {"schema", "origin", "scene_id", "source", "plane", "world", "scope_fingerprint",
                    "view", "package_identity", "receipt_fingerprint", "output_identity",
                    "payload_fingerprint", "artifacts"}
        # Enrollment describes a known saved publisher release. Rendering is
        # a later operation and records the exact bytes it actually uses.
        if (set(manifest) != (required | {"storage_root"} if compact else required)
                or manifest["schema"] not in {SAVED_V1, SAVED_V2} or manifest["origin"] not in {SOURCE_IFC, CONTROL}
                or type(manifest["artifacts"]) is not dict or set(manifest["artifacts"]) != set(roles)
                or not any(json_bytes(manifest["view"]) == json_bytes(_view_identity(enrollment))
                           for enrollment in ENROLLED_VIEWS)):
            raise ValueError("saved manifest schema, artifact roster or renderer differs")
        if compact:
            layout = manifest["storage_root"]
            if layout not in ("self", "parent"):
                raise ValueError("invalid saved local trend storage root")
            location = manifest_path.parent
            store = LocalTrendObjectStore(location if layout == "self" else location.parent)
            receipt, contract, status, inputs = (store.read_document(manifest["artifacts"][name]) for name in roles)
        else:
            decoded = {}
            for name in FILES:
                path = directory / name
                if path.resolve().parent != directory.resolve():
                    raise ValueError(f"saved artifact escapes its directory: {name}")
                artifact = path.read_bytes()
                if artifact_identity(artifact) != manifest["artifacts"][name]:
                    raise ValueError(f"saved artifact hash or size differs: {name}")
                decoded[name] = strict_json(artifact)
            receipt, contract, status, inputs, table, audit, plan = (decoded[name] for name in FILES)
        raw = receipt["raw_output"]
        if (set(receipt) != {"schema", "cache_key", "contract", "raw_output", "receipt_fingerprint"} or
                receipt["schema"] != "evidence-package-cache/v1" or
                receipt["receipt_fingerprint"] != core.fingerprint_evidence_dependency(
                    {key: value for key, value in receipt.items() if key != "receipt_fingerprint"}) or
                manifest["receipt_fingerprint"] != receipt["receipt_fingerprint"] or
                not raw.get("payload_fingerprint") or raw["payload_fingerprint"] != manifest["payload_fingerprint"] or
                raw["output_identity"] != manifest["output_identity"] or
                raw["package_id"] != publication.PACKAGE_ID or
                raw["output_function"] != publication.OUTPUT_FUNCTION_ID or
                raw["output_function_version"] != publication.OUTPUT_FUNCTION_VERSION or raw["dependencies"]):
            raise ValueError("saved raw receipt, payload identity or version differs")
        typed = core.deserialize_evidence_package_output(raw)
        if json_bytes(core.serialize_evidence_package_output(typed)) != json_bytes(raw):
            raise ValueError("saved typed raw payload does not round trip losslessly")
        if (set(status) != {"schema", "origin", "package_identity", "cache_hit", "package_status", "cache_status"}
                or status["schema"] != "local-trend-run-status/1" or type(status["cache_hit"]) is not bool
                or set(inputs) != {"schema", "query", "source_context", "selections"}
                or inputs["schema"] != "local-trend-input-receipt/1"):
            raise ValueError("saved status or input receipt schema differs")
        expected = _views(manifest, receipt, contract, status, inputs)
        if compact:
            table, audit, plan = expected
        elif any(json_bytes(actual) != json_bytes(derived) for actual, derived in zip((table, audit, plan), expected)):
            raise ValueError("saved long table, audit or plan differs from its bound raw facts")
    except (KeyError, IndexError, TypeError, AttributeError) as error:
        raise ValueError("malformed saved local-trend publication") from error
    return SavedLocalTrend(directory, manifest_sha256, manifest, typed, contract, status, table, audit, plan)
