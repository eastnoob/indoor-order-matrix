"""R55 raw publication schema, direct lineage and calculation-free validation."""

from collections.abc import Mapping
from itertools import combinations
import json
from math import isfinite

from .field_core import (EvidenceChannelReference, EvidenceOutputChannel, EvidenceOutputScale,
                         EvidencePackageOutput, FieldResultStatus, _json_value)

PACKAGE_ID = "group-local-trend-adaptation"
PACKAGE_SCHEMA = "group-local-trend-adaptation-package/v1"
OUTPUT_FUNCTION_ID = "publish_original_group_local_trend"
OUTPUT_FUNCTION_VERSION = "original-group-local-trend-publication/1"
SCOPE_CHANNEL = "local_trend_scope_facts"
GROUP_CHANNEL = "local_trend_group_facts"
MODES = ("A", "B")
STREAMS = ("group", "wall", "combined", "core")
NODE_CHANNELS = tuple(f"{stream}_{mode}" for stream in STREAMS for mode in MODES) + ("node_diagnostics",)
SCENE_CHANNELS = tuple(f"scene_{stream}_{mode}" for stream in STREAMS for mode in MODES) + (
    "scope_diagnostics", "scale_diagnostics", "scene_diagnostics")


def group_wall_channel(wall_id, channel):
    """Address an original wall relation without introducing a wall model node."""
    return "group_wall:" + json.dumps([wall_id, channel], ensure_ascii=False, separators=(",", ":"))

def _wall_source_channel(wall_id):
    """Keep each wall proof individually addressable inside the scene source."""
    return "wall_fact:" + json.dumps(wall_id, ensure_ascii=False, separators=(",", ":"))

def _pair_id(ids):
    """Use the established unambiguous unordered original-group address."""
    return json.dumps(sorted(ids), ensure_ascii=False, separators=(",", ":"))

def _target(kind, identity):
    """Map publication addresses to existing model layers."""
    return {"kind": kind, "id": identity, "identity": identity}

def _lineages(sources, scene_id):
    """Index true input channels separately from the internal calculation graph."""
    axes, groups, walls, scope = {}, {}, {}, None
    for source in sources:
        for channel in source.channel_set:
            ref = EvidenceChannelReference.from_envelope(source, channel)
            if channel == "overall_group_axis":
                axes[source.target["id"]] = ref
            elif channel == GROUP_CHANNEL:
                groups[source.target["id"]] = ref
            elif channel == SCOPE_CHANNEL and source.target["id"] == scene_id:
                scope = ref
            elif channel.startswith("wall_fact:"):
                walls[json.loads(channel[len("wall_fact:"):])] = ref
    return axes, groups, walls, scope

def _score_scale(mode):
    """Give both bounded endpoints without assigning perceptual validity."""
    return EvidenceOutputScale(meaning=f"R55 {mode} directional adaptation reading",
        scale_id=f"local-trend-{mode}/1", units="dimensionless",
        normalization_method="R55 directional law; common-source denominator and equal-group scene mean where applicable",
        value_range=(0., 1.), endpoint_meanings=(
            ("perpendicular axes", "parallel axes") if mode == "A" else
            ("diagonal axes", "parallel or perpendicular axes")))

def _diagnostic_scale():
    """Keep numerical receipts and coverage outside the scalar score ruler."""
    return EvidenceOutputScale(meaning="Original-source diagnostics, coverage and conditional numerical receipts")

def _row(target, channel, observation, refs, sources, *, record=None, mode=None):
    """Publish a scalar or an audit record with explicit source and status."""
    status = FieldResultStatus.COMPUTED if record is None else FieldResultStatus(record["status"])
    source_refs = set(refs)
    ids = {identity for source in sources if any(ref.result_identity == source.cache_identity["identity"]
           for ref in source_refs) for identity in source.source_ids}
    return EvidenceOutputChannel(target, channel, observation, status,
        _diagnostic_scale() if mode is None else _score_scale(mode), tuple(source_refs), tuple(sorted(ids)),
        provenance={"algorithm_version": OUTPUT_FUNCTION_VERSION, "schema_version": PACKAGE_SCHEMA,
                    "semantic_kind": "derived_observation", "numerical_receipt": record,
                    "calculation_graph": "pair/group_wall -> original-group streams -> equal-group scene",
                    "current_source_authentication": "current_owner"},
        explanation="" if status is FieldResultStatus.COMPUTED else "; ".join(record.get("reasons", ())) or "Reading unavailable")

def _outputs(scene_id, inputs, result, sources):
    """Publish every accepted kernel receipt while keeping direct source lineage."""
    axes, groups, walls, scope_ref = _lineages(sources, scene_id)
    all_facts = (scope_ref, *groups.values(), *walls.values())
    all_axes = tuple(axes.values())
    core_refs = (scope_ref, *walls.values(), *(axes.get(identity, groups[identity]) for identity in sorted(groups)))
    for pair in result["pairs"]:
        target = _target("furniture_group_pair", _pair_id(pair["group_ids"]))
        refs = tuple(axes.get(identity, groups[identity]) for identity in pair["group_ids"])
        for mode in MODES:
            record = pair["alignment"][mode]
            yield _row(target, "pair_" + mode, record["value"], refs, sources, record=record, mode=mode)
        yield _row(target, "pair_diagnostics", pair, (*all_facts, *refs), sources)
    wall_rows = {(row["group_id"], row["wall_id"]): row for row in result["group_walls"]}
    for identity in sorted(groups):
        target = _target("furniture_group", identity)
        for wall_id in sorted(walls):
            row = wall_rows.get((identity, wall_id))
            refs = (*all_facts, axes.get(identity, groups[identity]))
            for mode in MODES:
                # A wall row is a contribution, not a separately scored node.
                # Retain its two exact numerator/denominator streams verbatim.
                observation = {"weighted_numerator": row["contribution"]["numerators"][mode],
                    "weighted_denominator": row["contribution"]["denominator"],
                    "core_numerator": row["core"]["numerators"][mode],
                    "core_mass": row["core"]["source_mass"]} if row else {
                        "status": "not_available", "reason": "wall_excluded_from_numeric_scope"}
                record = row["contribution"]["numerators"][mode] if row else {
                    "status": "not_available", "reasons": ("wall_excluded_from_numeric_scope",)}
                yield _row(target, group_wall_channel(wall_id, mode), observation, refs, sources, record=record)
            yield _row(target, group_wall_channel(wall_id, "diagnostics"), row if row else {
                "group_id": identity, "wall_id": wall_id, "status": "excluded",
                "reason": "wall_excluded_from_numeric_scope"}, refs, sources)
    for node in result["nodes"]:
        target = _target("furniture_group", node["group_id"])
        for stream in STREAMS:
            # Weighted streams depend on whole-scope scale facts. A wall-only
            # node needs its target direction, while geometric core uses axes
            # and supported wall tangents without height or distance factors.
            refs = (core_refs if stream == "core" else
                    (*all_facts, axes.get(node["group_id"], groups[node["group_id"]]))
                    if stream == "wall" else (*all_facts, *all_axes))
            for mode in MODES:
                record = node[stream][mode]
                yield _row(target, f"{stream}_{mode}", record["value"], refs, sources, record=record, mode=mode)
        yield _row(target, "node_diagnostics", node, (*all_facts, *all_axes), sources)
    target = _target("layout_scene", scene_id)
    for stream in STREAMS:
        for mode in MODES:
            record = result["scene"][stream][mode]
            yield _row(target, f"scene_{stream}_{mode}", record["value"],
                       core_refs if stream == "core" else (*all_facts, *all_axes),
                       sources, record=record, mode=mode)
    yield _row(target, "scope_diagnostics", {**result["scope"],
        "dimensions": {"expected": ("form", "style", "trend"), "actual": ("trend",)},
        "original_wall_roster": tuple(fact.to_dict() for fact in sorted(inputs.walls, key=lambda item: item.wall_id))},
        all_facts, sources)
    yield _row(target, "scale_diagnostics", {key: result[key] for key in (
        "distance_scale", "height_scale", "length_scale", "numerical_policy", "recipe")},
        all_facts, sources)
    yield _row(target, "scene_diagnostics", result["scene"], (*all_facts, *all_axes), sources)


def _expected_scope_receipt(inputs):
    """Derive the scope audit from current owner facts without using publication output."""
    scope = inputs.scope
    admissions = {item.group_id: item for item in scope.group_admissions}
    groups = tuple(sorted(inputs.groups, key=lambda item: item.group_id))
    walls = tuple(sorted(inputs.walls, key=lambda item: item.wall_id))
    return {
        "content_fingerprint": scope.content_fingerprint,
        "domain_id": scope.analysis_domain.id,
        "complete": scope.complete,
        "status": scope.status,
        "admitted_group_ids": tuple(sorted(scope.admitted_group_ids)),
        "group_admissions": tuple({
            "group_id": item.group_id,
            "status": item.status,
            "member_ids": tuple(sorted(item.member_ids)),
            "reason": item.reason,
        } for item in (admissions[key] for key in sorted(admissions))),
        "group_facts": tuple({
            "group_id": item.group_id,
            "member_ids": item.member_ids,
            "source_ids": item.source_ids,
            "status": item.status,
            "geometry_complete": item.coverage.get("geometry_complete"),
            "mean_height_complete": item.coverage.get("mean_is_complete"),
            "usable_member_heights": item.coverage.get("usable_member_heights"),
            "direction_available": (item.overall_group_axis.get("direction_status") == "computed"
                and item.overall_group_axis.get("period_degrees", 180) == 180
                and type(item.overall_group_axis.get("angle")) in (int, float)
                and isfinite(item.overall_group_axis["angle"])),
            "failures": item.failures,
        } for item in groups),
        "walls": tuple({
            "wall_id": item.wall_id,
            "scope_status": item.coverage.get("scope_status"),
            "support_status": item.coverage.get("support_status"),
            "source_refs": item.source_refs,
            "failures": item.failures,
        } for item in walls),
    }


def _validate_scope_audit(observation, inputs):
    """Compare the published scope audit with independently current owner facts."""
    if not isinstance(observation, Mapping):
        raise ValueError("scope audit is not a mapping")
    expected = _expected_scope_receipt(inputs)
    actual = {key: observation.get(key) for key in expected}
    if set(observation) != {"dimensions", "original_wall_roster", *expected}:
        raise ValueError("scope audit fields differ from the fixed schema")
    if _json_value(actual) != _json_value(expected):
        raise ValueError("scope audit differs from independently current scope facts")
    dimensions = observation.get("dimensions")
    if dimensions != {"expected": ("form", "style", "trend"), "actual": ("trend",)}:
        raise ValueError("scope audit dimensions differ from current package declaration")
    expected_roster = tuple(item.to_dict() for item in sorted(inputs.walls, key=lambda item: item.wall_id))
    if _json_value(observation.get("original_wall_roster")) != _json_value(expected_roster):
        raise ValueError("scope audit wall roster differs from current wall facts")

def _expected_addresses(scene_id, inputs):
    """Enumerate the complete original roster without invoking a numerical kernel."""
    ids = sorted(fact.group_id for fact in inputs.groups)
    expected = {("furniture_group_pair", _pair_id(pair), name)
                for pair in combinations(ids, 2) for name in ("pair_A", "pair_B", "pair_diagnostics")}
    expected.update(("furniture_group", identity, name) for identity in ids for name in NODE_CHANNELS)
    expected.update(("furniture_group", identity, group_wall_channel(wall.wall_id, name))
                    for identity in ids for wall in inputs.walls for name in ("A", "B", "diagnostics"))
    expected.update(("layout_scene", scene_id, name) for name in SCENE_CHANNELS)
    return expected

def validate_local_trend_publication(raw, *, scene_id, inputs, sources):
    """Apply the same lightweight structural/source checks on cold and warm paths.

    Checksums detect ordinary storage damage. This validator does not authenticate
    adversarial recomputation of every unkeyed hash or certify arbitrary scores.
    """
    if (not isinstance(raw, EvidencePackageOutput) or raw.package_id != PACKAGE_ID
            or raw.output_function != OUTPUT_FUNCTION_ID or raw.output_function_version != OUTPUT_FUNCTION_VERSION
            or raw.source_envelopes != tuple(sources) or raw.dependencies):
        raise ValueError("publication source payload or producer differs from current inputs")
    rows = {(row.target["kind"], row.target["id"], row.channel): row for row in raw.outputs}
    if len(rows) != len(raw.outputs) or rows.keys() != _expected_addresses(scene_id, inputs):
        raise ValueError("publication does not cover the exact original output roster")
    for (kind, identity, name), row in rows.items():
        if name == "node_diagnostics" and (set(row.observation) != {"group_id", *STREAMS}
                or row.observation["group_id"] != identity):
            raise ValueError("node diagnostic schema or original identity differs")
        if name == "pair_diagnostics" and (set(row.observation) != {"group_ids", "distance", "alignment", "endpoints"}
                or _pair_id(row.observation["group_ids"]) != identity):
            raise ValueError("pair diagnostic schema or original endpoints differ")
    for (_, identity, _), row in rows.items():
        if row.target["identity"] != identity or any(not isinstance(ref, EvidenceChannelReference) for ref in row.derived_from):
            raise ValueError("publication must use original addresses and direct actual-source lineage")
        record = row.provenance.get("numerical_receipt")
        if row.scale.value_range == (0., 1.):
            if (not isinstance(record, Mapping) or row.observation != record.get("value")
                    or row.status.value != record.get("status") or len(row.scale.endpoint_meanings or ()) != 2):
                raise ValueError("score and numerical receipt disagree")
            value = row.observation
            if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))
                                      or not isfinite(value) or not 0 <= value <= 1):
                raise ValueError("score must be a finite bounded value or unavailable")
            if row.status in {FieldResultStatus.NOT_AVAILABLE, FieldResultStatus.INVALID} and value is not None:
                raise ValueError("unavailable score cannot carry a numeric observation")
            bounds = record.get("bounds")
            if value is not None and (bounds is None or len(bounds) != 2 or not bounds[0] <= value <= bounds[1]):
                raise ValueError("score falls outside its numerical certificate")
    # Direct pair scalar lineage is local; global scales belong in diagnostics.
    axes, groups, _, _ = _lineages(sources, scene_id)
    for pair in combinations(sorted(groups), 2):
        refs = {axes.get(identity, groups[identity]) for identity in pair}
        for mode in MODES:
            if set(rows["furniture_group_pair", _pair_id(pair), "pair_" + mode].derived_from) != refs:
                raise ValueError("pair alignment must reference exactly its two actual group axes")
    # Rebuild declarations from the retained receipts, not the numerical kernel.
    # This catches omitted diagnostics, broken references and scalar/audit drift
    # identically on both paths without claiming to prove the receipt's math.
    scene_rows = {name: rows["layout_scene", scene_id, name] for name in SCENE_CHANNELS}
    _validate_scope_audit(scene_rows["scope_diagnostics"].observation, inputs)
    scope_receipt = {key: value for key, value in scene_rows["scope_diagnostics"].observation.items()
                     if key not in {"dimensions", "original_wall_roster"}}
    receipt = {"scope": scope_receipt, **scene_rows["scale_diagnostics"].observation,
        "scene": scene_rows["scene_diagnostics"].observation,
        "pairs": tuple(rows["furniture_group_pair", _pair_id(pair), "pair_diagnostics"].observation
                       for pair in combinations(sorted(groups), 2)),
        "nodes": tuple(rows["furniture_group", identity, "node_diagnostics"].observation for identity in sorted(groups)),
        "group_walls": tuple(row.observation for (kind, _, name), row in rows.items()
            if kind == "furniture_group" and name.startswith("group_wall:")
            and json.loads(name[len("group_wall:"):])[1] == "diagnostics"
            and row.observation.get("status") != "excluded")}
    expected_rows = tuple(sorted(_outputs(scene_id, inputs, receipt, sources),
                                 key=lambda item: (item.target["identity"], item.channel)))
    if raw.outputs != expected_rows:
        raise ValueError("publication declarations, lineage or diagnostic receipts disagree")
    return raw
