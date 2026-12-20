"""Save a model run, independently integrate two targets and summarize both supports."""

from collections import Counter
from math import fsum
from time import perf_counter

if __package__.startswith("scripts."):
    from features.field_core import _json_value
    from features.isovist_cache import read_saved_isovist, save_isovist_output
else:
    from ....features.field_core import _json_value
    from ....features.isovist_cache import read_saved_isovist, save_isovist_output
from scripts.design.group_level.isovist_maps import render_isovist_maps
from scripts.design.group_level.isovist_native_scope import _pin, write_json


def _distribution(values, *, area_weighted):
    """Summarize bounds over target areas for cells and over original IDs for groups."""
    items = [(v, v["area_m2"] if area_weighted else 1.) for v in values]
    measured = [(v, w) for v, w in items if v["lower"] is not None and v["upper"] is not None]
    total = fsum(w for _, w in measured)
    result = dict(targets=len(items), bounded=len(measured), bounded_weight=total,
                  weight_unit="m2" if area_weighted else "groups")
    if not total:
        return result
    for key in ("lower", "upper", "width", "U"):
        data = [(v["upper"] - v["lower"] if key == "width" else v[key], w) for v, w in measured]
        result[key] = dict(min=min(x for x, _ in data), max=max(x for x, _ in data),
                           mean=fsum(x * w for x, w in data) / total)
    result["saturated_share"] = fsum(w for v, w in measured if v["value"] == 1.) / total
    result["unresolved_share"] = fsum(w for v, w in measured if v["value"] is None) / total
    return result


def _peak_bytes():
    """Report a process high-water mark, including earlier cases in the same run."""
    try:
        import psutil
    except ImportError:
        return None
    return getattr(psutil.Process().memory_info(), "peak_wset", None)


def _status_summary(status):
    """Keep the decision and origin visible without duplicating the full target list."""
    summary = {name: status[name] for name in ("freshness", "recompute_required", "reasons")}
    summary["affected_target_count"] = len(status["affected_targets"])
    if origin := status.get("reuse_origin"):
        summary["reuse_origin"] = _json_value({key: origin[key] for key in (
            "mode", "origin_cache_key", "calculated_parameter_sources")})
    return summary


def publish(folder, result, spacing, budget, elapsed):
    """Keep raw output, current contract, area check and map locators independently readable."""
    start = perf_counter()
    inputs, scene, output = result.inputs, result.scene, result.raw_output
    raw = output.source_envelopes[0].value["channels"][0].observation
    field, relations = raw["field"], raw["relations"]
    path = folder / "isovist.json"
    digest = save_isovist_output(path, result)
    contract_path = folder / "contract.json"
    write_json(contract_path, _json_value(result.contract))
    # A deterministic selection is made from real output identities. A room
    # without groups or free cells still has an auditable status publication.
    cell = next(iter(field["cells"]), None)
    group = next(iter(field["groups"]), None)
    audit = dict(sha256=digest, cell_id=cell, group_id=group, selected=[])
    if cell is not None or group is not None:
        replay = read_saved_isovist(path, expected_sha256=digest, cached_contract=result.contract,
                                    current=result, cell_id=cell, group_id=group)
        audit["selected"] = [_json_value(item) for item in replay.outputs]
        audit["freshness"] = replay.dependencies[0].package_freshness
    else:
        audit["reason"] = "no_free_cell_or_group_target"
    replay_path = folder / "readback.json"
    write_json(replay_path, audit)
    maps = render_isovist_maps(folder, result.scope, inputs, scene, output)
    frequencies = {}
    for kind in ("pair_rows", "group_rows"):
        frequencies[kind] = dict(Counter(relations["records"][index]["status"]
                                         for row in relations[kind] for index in row))
    summary = dict(
        output_identity=output.output_identity, scope=inputs.scope_fingerprint, spacing_m=spacing,
        samples_per_group=budget, eye_height_m=inputs.eye_height_m, cache_hit=result.cache_hit,
        free_space_cache_hit=result.free_space_cache_hit, visibility_cache_hit=result.cache_hit,
        cache_status=_status_summary(result.cache_status), status=_status_summary(result.status),
        parameter_sources=result.contract["parameter_snapshot"]["parameter_sources"],
        scope_seconds=result.scope_seconds, free_space_seconds=result.free_space_seconds,
        scene_seconds=result.scene_seconds, visibility_seconds=result.visibility_seconds,
        area_semantics=("cell_center_representative_weight"
                        if inputs.observation_sampling_mode == "cell_center"
                        else "free_component_area"),
        observer_weight_m2=inputs.known_area_m2,
        free_area_m2=inputs.known_area_m2,
        free_area_semantics=("representative_cell_weight"
                             if inputs.observation_sampling_mode == "cell_center"
                             else "confirmed_free_component_area"),
        unknown_area_m2=inputs.unknown_area_m2,
        occupied_area_m2=fsum(c.area_m2 for c in inputs.cells if c.value is False),
        occupied_area_semantics=("representative_cell_weight"
                                 if inputs.observation_sampling_mode == "cell_center"
                                 else "confirmed_occupied_cell_area"),
        observer_pieces=len(inputs.pieces), cells_in_domain=len(inputs.cells),
        original_groups=len(result.scope.original_scene.authored_groups),
        original_members=len({m for g in result.scope.original_scene.authored_groups for m in g.member_refs}),
        admitted_members=len({m for members in scene.groups.values() for m in members}),
        parts=len(scene.parts), faces=sum(len(part.triangles) for part in scene.parts),
        optical_parts=dict(Counter(p.optics for p in scene.parts)),
        unknown_parts=dict(Counter(p.reason for p in scene.parts if p.optics == "unknown")),
        openings=len(scene.openings), missing=dict(scene.missing), excluded=dict(scene.excluded),
        model_coverage=_json_value(raw["scene"]["coverage"]), relation_counts=frequencies,
        statuses=dict(Counter(o.status.value for o in output.outputs)),
        cells=_distribution(field["cells"].values(), area_weighted=True),
        groups=_distribution(field["groups"].values(), area_weighted=False),
        artifacts=[_pin(p) for p in (path, contract_path, replay_path, *maps)],
        package_seconds=elapsed, publication_seconds=perf_counter() - start, process_peak_bytes=_peak_bytes(),
    )
    write_json(folder / "summary.json", summary)
    cache = summary["cache_status"]
    decision = cache["reuse_origin"]["mode"] if result.cache_hit else cache["reasons"][0]["code"]
    print("Published", folder, decision, summary["status"]["freshness"], summary["cells"], summary["groups"], flush=True)
    return summary
