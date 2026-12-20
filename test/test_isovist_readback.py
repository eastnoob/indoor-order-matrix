"""Exercise isovist receipt reuse and independent consumption on small neutral scenes."""

from dataclasses import replace
import hashlib
import json

import numpy as np
import pytest
from shapely.geometry import box

from ..features import evidence_package_storage as storage
from ..features.analysis_requests import GridSampling
from ..features.field_core import (
    FieldResultStatus,
    evaluate_evidence_package_freshness,
    fingerprint_evidence_dependency,
    serialize_evidence_package_output,
)
from ..features.isovist_cache import read_saved_isovist, run_cached_isovist, save_isovist_output
from ..features.isovist_inputs import IsovistCell, build_isovist_inputs
from ..features.isovist_scene import IsovistScene, Part, SceneCoverageDeclaration
from ..features.isovist_visibility import Visibility
from ..features.scene_contract import AnalysisPlane
from .test_isovist_evidence_package import _upstream_free_space_output


def _bundle(*, height=1.5, floor=0, group=True, occupied=False,
            observation_sampling_mode="free_component"):
    """Clip two cells to unequal areas and reuse one identifier across both target kinds."""
    plane = AnalysisPlane("level", (0, 0, 0), ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
    domain = (box(0, 0, 6, 3) if observation_sampling_mode == "cell_center"
              else box(2, 0, 6, 1))
    first_area = 9 if observation_sampling_mode == "cell_center" else 1
    second_area = 9 if observation_sampling_mode == "cell_center" else 3
    inputs = build_isovist_inputs(
        cells=(IsovistCell("shared", 0, 0, not occupied, "established", first_area),
               IsovistCell("other", 0, 1, not occupied, "established", second_area)),
        sampling=GridSampling((0, 0), 3, 1, 2), domain=domain, plane=plane,
        group_ids=("shared",) if group else (), floor_offset_m=floor, eye_height_m=height,
        scope_fingerprint="neutral:domain", result_ref={"result_id": "neutral:free"},
        source_scope_identity="synthetic:source", world_frame_identity="synthetic:frame",
        observation_sampling_mode=observation_sampling_mode,
    )
    panel = np.array([[[3., -2., 0.], [3., 3., 0.], [3., 3., 3.]],
                      [[3., -2., 0.], [3., 3., 3.], [3., -2., 3.]]])
    scene = IsovistScene(
        parts=(Part("divider", "pane", panel, "glass", material_ids=("pattern",)),
               Part("chair", "back", panel - [2., 0., 0.], "opaque")),
        groups={"shared": ("chair",)} if group else {},
        source_scope_identity=inputs.source_scope_identity,
        world_frame_identity=inputs.world_frame_identity,
        coverage=SceneCoverageDeclaration(((0., -3., -1.), (7., 4., 4.)),
                                          "enumerated neutral surfaces", ("ledger",)),
    )
    return inputs, scene, _upstream_free_space_output(inputs)


def _run(bundle, cache_dir=None, *, samples=2, **visibility_options):
    """Build a fresh visibility index for each invocation, including warm reads."""
    inputs, scene, upstream = bundle
    return run_cached_isovist(inputs, scene, Visibility(scene, **visibility_options),
                              free_space=upstream, samples_per_group=samples, cache_dir=cache_dir)


def _outside_center_bundle():
    """Create a clipped center-mode domain with one auditable outside sample."""
    plane = AnalysisPlane("level", (0, 0, 0), ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
    sampling = GridSampling((0, 0), 3, 1, 2)
    inputs = build_isovist_inputs(
        cells=(
            IsovistCell("shared", 0, 0, True, "established", 9),
            IsovistCell("edge", 0, 1, None, "outside", 3.6),
        ),
        sampling=sampling, domain=box(0, 0, 4.2, 3), plane=plane,
        group_ids=("shared",), floor_offset_m=0, eye_height_m=1.5,
        scope_fingerprint="neutral:domain", result_ref={"result_id": "neutral:free"},
        source_scope_identity="synthetic:source", world_frame_identity="synthetic:frame",
        observation_sampling_mode="cell_center",
    )
    panel = np.array([[[3., -2., 0.], [3., 3., 0.], [3., 3., 3.]],
                      [[3., -2., 0.], [3., 3., 3.], [3., -2., 3.]]])
    scene = IsovistScene(
        parts=(Part("divider", "pane", panel, "glass", material_ids=("pattern",)),
               Part("chair", "back", panel - [2., 0., 0.], "opaque")),
        groups={"shared": ("chair",)},
        source_scope_identity=inputs.source_scope_identity,
        world_frame_identity=inputs.world_frame_identity,
        coverage=SceneCoverageDeclaration(((0., -3., -1.), (7., 4., 4.)),
                                          "enumerated neutral surfaces", ("ledger",)),
    )
    return inputs, scene, _upstream_free_space_output(inputs)


def test_matching_cell_ids_do_not_override_a_different_floor(tmp_path):
    """A matching result locator cannot supply occupancy from the wrong floor."""
    inputs, scene, _ = _bundle()
    other = replace(inputs, plane=replace(inputs.plane, origin=(0., 0., 100.)))
    with pytest.raises(ValueError, match="plane"):
        _run((inputs, scene, _upstream_free_space_output(other)), tmp_path)


def test_cold_warm_and_uncached_agree_without_warm_ray_queries(tmp_path, monkeypatch):
    """A warm lookup must work even when invoking either query would fail."""
    bundle = _bundle()
    cold, uncached = _run(bundle, tmp_path), _run(bundle)

    def fail_query(*args, **kwargs):
        """Detect accidental geometry replay during retrieval."""
        pytest.fail("cache hit issued a ray query")

    monkeypatch.setattr(Visibility, "segments", fail_query)
    monkeypatch.setattr(Visibility, "groups", fail_query)
    warm = _run(bundle, tmp_path)
    assert not cold.cache_hit and warm.cache_hit and not uncached.cache_hit
    assert cold.contract == warm.contract == uncached.contract
    assert cold.raw_output == warm.raw_output == uncached.raw_output
    assert {item["name"] for item in warm.contract["dependencies"]} == {
        "scene", "model", "source", "plane", "query", "recipe", "channels",
    }
    assert all(item.observation["value"] == 1 for item in warm.raw_output.outputs)


def test_cache_tracks_independent_geometry_policy_sampling_and_support_changes(tmp_path):
    """Vary one dependency per call while keeping the original identities available."""
    inputs, scene, upstream = bundle = _bundle()
    baseline = _run(bundle, tmp_path)
    pane, target = scene.parts
    changed = (
        _run((inputs, replace(scene, parts=(replace(pane, triangles=pane.triangles + [0.1, 0., 0.]),
                                             target)), upstream), tmp_path),
        _run((inputs, replace(scene, coverage=None), upstream), tmp_path),
        _run((inputs, replace(scene, groups={"shared": ()}), upstream), tmp_path),
        _run((inputs, replace(scene, openings={"hole": ("divider", ("chair",))}), upstream), tmp_path),
        _run((inputs, replace(scene, missing={"absent": "missing mesh"}), upstream), tmp_path),
        _run(_bundle(height=1.75), tmp_path), _run(_bundle(floor=0.125), tmp_path),
        _run(bundle, tmp_path, samples=4), _run(bundle, tmp_path, tolerance_m=1e-6),
        _run(bundle, tmp_path, glass_exceptions=("pattern",)),
    )
    assert len({run.contract["package_identity"] for run in changed}) == len(changed)
    for run in changed:
        assert not run.cache_hit
        status = evaluate_evidence_package_freshness(cached_contract=baseline.contract,
                                                     current_contract=run.contract)
        assert status["freshness"] == "stale" and status["recompute_required"]
    assert _run(bundle, tmp_path).cache_hit
    readings = {item.target["id"]: item.observation["value"] for item in changed[-1].raw_output.outputs
                if item.target["kind"] == "free_space_cell"}
    assert readings == {"shared": 0.25, "other": 0.75}


def test_prepared_parameters_retain_normalized_values_and_sources(tmp_path):
    """An explicitly prepared backend supplies normalized controls, independent of request order."""
    inputs, scene, upstream = _bundle(height=1.65, floor=None)
    controls = dict(free_space=upstream, cache_dir=tmp_path)
    first = run_cached_isovist(inputs, scene, Visibility(
        scene, glass_exceptions=("pattern", "other", "pattern"), tolerance_m=1e-6), **controls)
    warm = run_cached_isovist(inputs, scene, Visibility(
        scene, glass_exceptions={"other", "pattern"}, tolerance_m=1e-6), samples_per_group=8, **controls)
    assert warm.cache_hit and warm.raw_output == first.raw_output
    snapshot = first.contract["parameter_snapshot"]
    assert snapshot["effective_parameters"] == {
        "samples_per_group": 8, "tolerance_m": 1e-6, "glass_exceptions": ["other", "pattern"],
        "sampling": {"origin": [0., 0.], "spacing": 3., "n_rows": 1, "n_cols": 2},
        "observation_sampling_mode": "free_component", "eye_height_m": 1.65, "floor_offset_m": None}
    assert snapshot["parameter_sources"] == {
        "samples_per_group": "default", "tolerance_m": "visibility", "glass_exceptions": "visibility",
        "sampling": "prepared_inputs", "observation_sampling_mode": "prepared_inputs",
        "eye_height_m": "prepared_inputs", "floor_offset_m": "prepared_inputs"}
    assert warm.contract["parameter_snapshot"]["parameter_sources"]["samples_per_group"] == "request"
    assert warm.cache_status["reuse_origin"]["calculated_parameter_sources"] == snapshot["parameter_sources"]


def test_legacy_reuse_requires_complete_saved_parameters_without_rays_or_rewrite(tmp_path, monkeypatch):
    """Recover a nondefault calculation from old facts while leaving its source labels unknown."""
    bundle = _bundle(height=1.7)
    options = dict(samples=3, tolerance_m=1e-6, glass_exceptions=("pattern",))
    first = _run(bundle, **options)
    legacy = storage.legacy_candidate_contract(first.contract)
    key = legacy["package_identity"]
    path = tmp_path / "isovist" / f"{key}.json"
    storage.save_raw_output(path, cache_key=key, contract=legacy, raw_output=first.raw_output)
    original = path.read_bytes()

    def fail_query(*args, **kwargs):
        """A receipt lookup cannot ask the backend to build any ray index."""
        pytest.fail("legacy read issued ray queries")

    monkeypatch.setattr(Visibility, "_ensure_faces", fail_query)
    warm = _run(bundle, tmp_path, **options)
    assert warm.cache_hit and warm.raw_output == first.raw_output
    assert not warm.cache_status["recompute_required"] and warm.status["freshness"] == "fresh"
    origin = warm.cache_status["reuse_origin"]
    assert origin["mode"] == "adopted_legacy" and origin["origin_cache_key"] == key
    assert set(origin["calculated_parameter_sources"].values()) == {"unknown"}
    assert warm.cache_status["parameter_status"]["calculated_parameters"] == (
        first.contract["parameter_snapshot"]["effective_parameters"])
    assert path.read_bytes() == original and list(tmp_path.rglob("*.json")) == [path]

    # Even a missing default-valued fact cannot be supplied by today's schema.
    receipt = json.loads(original)
    raw = receipt["raw_output"]
    del raw["source_envelopes"][0]["value"]["channels"][0]["observation"]["input"]["floor_offset_m"]
    _reseal(path, receipt)
    with pytest.raises(ValueError, match="invalid isovist cache receipt") as failure:
        _run(bundle, tmp_path, **options)
    assert failure.value.cache_status["reasons"][0]["cached"] == key


def test_legacy_standalone_readback_still_binds_current_sources_and_settings(tmp_path):
    """An old contract matches only the same recipe, targets, scope and saved source context."""
    first = _run(_bundle())
    path = tmp_path / "raw.json"
    arguments = dict(expected_sha256=save_isovist_output(path, first), cell_id="shared",
                     cached_contract=storage.legacy_candidate_contract(first.contract))
    replay = read_saved_isovist(path, current=_run(_bundle()), **arguments)
    assert replay.dependencies[0].package_freshness == "fresh"
    assert replay.outputs[0].observation["value"] == 1
    changed = _run(_bundle(height=1.75))
    stale = read_saved_isovist(path, current=changed, **arguments)
    assert stale.dependencies[0].package_freshness == "stale" and stale.outputs[0].observation is None
    with pytest.raises(ValueError, match="source context"):
        read_saved_isovist(path, current=replace(changed, contract=first.contract), **arguments)


def test_cache_separates_center_and_free_component_sampling_modes(tmp_path):
    """The selected occupancy and observer-sampling rule is part of cache identity."""
    center_bundle = _bundle(observation_sampling_mode="cell_center", floor=0)
    component_bundle = _bundle(observation_sampling_mode="free_component", floor=0)
    center = _run(center_bundle, tmp_path)
    component = _run(component_bundle, tmp_path)
    center_warm = _run(center_bundle, tmp_path)
    component_warm = _run(component_bundle, tmp_path)

    assert not center.cache_hit and not component.cache_hit
    assert center.contract["package_identity"] != component.contract["package_identity"]
    assert center_warm.cache_hit and component_warm.cache_hit


def test_center_outside_cell_does_not_break_saved_readback_denominator(tmp_path):
    """A clipped outside center remains excluded from unknown-area normalization."""
    bundle = _outside_center_bundle()
    result = _run(bundle, tmp_path)
    path = tmp_path / "outside-isovist.json"
    digest = save_isovist_output(path, result)

    replay = read_saved_isovist(
        path, expected_sha256=digest, cached_contract=result.contract, current=result,
        cell_id="shared", group_id="shared",
    )

    outside = next(item for item in result.raw_output.outputs if item.target["id"] == "edge")
    assert outside.status is FieldResultStatus.NOT_EVALUATED
    assert outside.observation["eligibility"]["raw_status"] == "outside"
    assert bundle[0].unknown_area_m2 == 0
    assert all(item.observation["A"] == 9 for item in replay.outputs)


@pytest.mark.parametrize("state", ["occupied", "outside", "unknown"])
def test_saved_cell_without_observer_support_preserves_eligibility(tmp_path, state):
    """An excluded or unresolved sample has an auditable state and no visibility score."""
    if state == "outside":
        bundle = _outside_center_bundle()
        target = "edge"
    else:
        inputs, scene, upstream = _bundle(occupied=True)
        if state == "unknown":
            first, second = inputs.cells
            first = replace(first, raw_status="unknown", value=None, explanation="occupancy unresolved")
            inputs = replace(inputs, cells=(first, second))
            upstream = _upstream_free_space_output(inputs)
        bundle = inputs, scene, upstream
        target = "shared"
    run = _run(bundle)
    path = tmp_path / "raw.json"
    digest = save_isovist_output(path, run)
    args = dict(cached_contract=run.contract, current=_run(bundle), cell_id=target)
    item, = read_saved_isovist(path, expected_sha256=digest, **args).outputs
    expected_status = FieldResultStatus.AMBIGUOUS if state == "unknown" else FieldResultStatus.NOT_EVALUATED
    assert item.status is expected_status
    assert item.observation["eligibility"]["value"] is (None if state == "unknown" else False)
    assert item.observation["eligibility"]["raw_status"] == ("established" if state == "occupied" else state)
    assert item.observation["value"] is None and item.observation["reason"]
    assert not set(item.observation).intersection({"A", "V", "U", "lower", "upper", "pieces"})
    assert not any(piece.target_id == target for piece in bundle[0].pieces)

    # A resealed file cannot turn a zero observer weight into a zero visibility score.
    original = next(row for row in run.raw_output.outputs if row.target == item.target)
    for changed in ({"value": 0.0}, {"eligibility": None}):
        forged = replace(original, observation={**original.observation, **changed})
        rows = tuple(forged if row is original else row for row in run.raw_output.outputs)
        digest = save_isovist_output(path, replace(run, raw_output=replace(run.raw_output, outputs=rows)))
        with pytest.raises(ValueError, match="differs|inconsistent"):
            read_saved_isovist(path, expected_sha256=digest, **args)


def test_warm_lookup_rechecks_exact_upstream_observations_and_plane(tmp_path):
    """An unchanged upstream computation identity cannot authorize changed source values."""
    inputs, scene, upstream = bundle = _bundle()
    original = _run(bundle, tmp_path)
    first, second = upstream.outputs
    changed = replace(first, observation={**first.observation, "value": False})
    wrong = replace(upstream, outputs=(changed, second))
    assert wrong.output_identity == upstream.output_identity
    with pytest.raises(ValueError):
        _run((inputs, scene, wrong), tmp_path)

    # Changing the plane's revision alone must invalidate the selected context.
    revised = replace(inputs, plane=replace(inputs.plane, revision=inputs.plane.revision + 1))
    new = _run((revised, scene, _upstream_free_space_output(revised)), tmp_path)
    assert not new.cache_hit
    status = evaluate_evidence_package_freshness(cached_contract=original.contract,
                                                 current_contract=new.contract)
    assert "plane_changed" in {reason["code"] for reason in status["reasons"]}


def _reseal(path, receipt):
    """Recompute both generic checks so only the owner's semantic validation can reject edits."""
    raw = receipt["raw_output"]
    raw.pop("payload_fingerprint")
    raw["payload_fingerprint"] = fingerprint_evidence_dependency(raw)
    receipt.pop("receipt_fingerprint")
    receipt["receipt_fingerprint"] = fingerprint_evidence_dependency(receipt)
    path.write_text(json.dumps(receipt), encoding="utf-8")


@pytest.mark.parametrize("change", ["output", "summary", "station", "pair_rows", "group_rows", "snapshot"])
def test_cache_rejects_resealed_inconsistent_content(tmp_path, change):
    """Changing summaries or deleting pair/group relations defeats neither structural check."""
    bundle = _bundle()
    _run(bundle, tmp_path)
    path, = tmp_path.rglob("*.json")
    receipt = json.loads(path.read_bytes())
    raw = receipt["raw_output"]
    record = raw["source_envelopes"][0]["value"]["channels"][0]["observation"]
    if change == "output":
        raw["outputs"][0]["observation"]["value"] = 0.125
    elif change == "summary":
        record["field"]["groups"]["shared"]["V"] = 0.125
    elif change == "station":
        record["relations"]["pieces"][0]["eye_xyz"][0] += 1
    elif change == "snapshot":
        del receipt["contract"]["parameter_snapshot"]["parameter_sources"]["eye_height_m"]
    else:
        record["relations"][change][0].pop()
    _reseal(path, receipt)
    with pytest.raises(ValueError, match="cache") as failure:
        _run(bundle, tmp_path)
    decision = failure.value.cache_status
    assert decision["freshness"] == "unavailable" and decision["recompute_required"]
    assert decision["reasons"][0]["code"] == "package_invalid"
    assert decision["affected_targets"] == receipt["contract"]["target_ids"]


def test_saved_readback_binds_external_sha_current_sources_and_exact_targets(tmp_path):
    """A raw publication, separately pinned, supplies both an eye and a group."""
    bundle = _bundle()
    cold = _run(bundle, tmp_path / "cache", glass_exceptions=("pattern",))
    path = tmp_path / "publication.json"
    digest = save_isovist_output(path, cold)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    assert json.loads(path.read_bytes()) == serialize_evidence_package_output(cold.raw_output)
    args = dict(cached_contract=cold.contract, current=_run(bundle, glass_exceptions=("pattern",)),
                cell_id="shared", group_id="shared")
    selected = read_saved_isovist(path, expected_sha256=digest, **args)
    assert selected.package_id != cold.raw_output.package_id
    assert selected.dependencies[0].package_freshness == "fresh"
    assert {item.target["kind"] for item in selected.outputs} == {"free_space_cell", "furniture_group"}
    for item in selected.outputs:
        observed = item.observation
        assert (observed["A"], observed["V"], observed["U"]) == (4, 1, 0)
        assert observed["lower"] == observed["upper"] == observed["value"] == 0.25

    stale = read_saved_isovist(path, expected_sha256=digest, **{**args, "current": _run(bundle)})
    assert stale.dependencies[0].package_freshness == "stale"
    assert all(item.status is FieldResultStatus.NOT_AVAILABLE and item.observation is None
               for item in stale.outputs)
    with pytest.raises(ValueError, match="SHA-256"):
        read_saved_isovist(path, expected_sha256="0" * 64, **args)
    # Even a newly pinned publication must agree with its source and recomputed relations.
    raw = json.loads(path.read_bytes())
    raw["outputs"][-1]["observation"]["V"] = 0.
    raw.pop("payload_fingerprint")
    raw["payload_fingerprint"] = fingerprint_evidence_dependency(raw)
    path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError, match="mismatch|inconsistent|differs"):
        read_saved_isovist(path, expected_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), **args)


@pytest.mark.parametrize("occupied", [True, False])
def test_readback_single_available_target_kind_preserves_unresolved_support(tmp_path, occupied):
    """Missing eye elevations and a domain without free cells have distinct bounds."""
    bundle = _bundle(group=occupied, occupied=occupied, floor=None)
    run = _run(bundle)
    path = tmp_path / "raw.json"
    digest = save_isovist_output(path, run)
    result = read_saved_isovist(path, expected_sha256=digest, cached_contract=run.contract,
                                current=_run(bundle), group_id="shared" if occupied else None,
                                cell_id=None if occupied else "shared")
    item, = result.outputs
    assert item.observation["value"] is None
    if occupied:
        assert item.status is FieldResultStatus.NOT_AVAILABLE
        assert item.observation["reason"] == "no_eye_points"
    else:
        assert item.status is FieldResultStatus.PARTIAL
        assert (item.observation["lower"], item.observation["upper"]) == (0, 1)


def test_saved_unknown_optics_reconstructs_intervals_from_relations(tmp_path):
    """Both interval lower bounds come from the one square metre on the target side."""
    inputs, scene, upstream = _bundle()
    pane, target = scene.parts
    scene = replace(scene, parts=(replace(pane, optics="unknown", reason="material conflict"), target))
    bundle = inputs, scene, upstream
    run = _run(bundle, tmp_path / "cache")
    path = tmp_path / "raw.json"
    digest = save_isovist_output(path, run)
    output = read_saved_isovist(path, expected_sha256=digest, cached_contract=run.contract,
                                current=_run(bundle), group_id="shared", cell_id="shared")
    for item in output.outputs:
        assert item.status is FieldResultStatus.PARTIAL
        obs = item.observation
        assert (obs["A"], obs["V"], obs["U"], obs["lower"], obs["upper"], obs["value"]) == (
            4, 1, 3, 0.25, 1, None)
