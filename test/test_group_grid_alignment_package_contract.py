"""Exercise the Frame entry contract without external IFC or PCA receipts."""

from dataclasses import replace
from collections import Counter
import hashlib
import json

import pytest

from ..features import group_grid_alignment_evidence_package as package_module
from ..features import group_self_description
from ..features.field_core import (
    EvidenceChannelRecord, FieldQuery, FieldResultEnvelope, FieldResultStatus,
    build_field_result_cache_identity, deserialize_evidence_package_output,
    serialize_evidence_package_output,
)
from ..features.group_distance import GroupProjection
from ..features.scene_contract import AnalysisPlane, AuthoredGrid, AuthoredGridAxis


@pytest.fixture
def synthetic_frame_inputs():
    """Declare a mathematical 10 m cell and one complete 1 m² original group."""
    plane = AnalysisPlane("mathematical-XY", (0, 0, 0), ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
    axes, declared = [], {"UAxes": [], "VAxes": [], "WAxes": []}
    for axis_id, family, points in (
        ("u0", "UAxes", ((0, 0, 0), (10, 0, 0))),
        ("u10", "UAxes", ((0, 10, 0), (10, 10, 0))),
        ("v0", "VAxes", ((0, 0, 0), (0, 10, 0))),
        ("v10", "VAxes", ((10, 0, 0), (10, 10, 0))),
    ):
        # The kernel's exact-polyline vocabulary is supplied as a mathematical
        # contract fixture, not claimed as an extraction from a real IFC file.
        provenance = {"curve_source_id": "curve:" + axis_id, "curve_type": "IfcPolyline",
                      "curve_extraction_method": "direct_ifc_polyline", "curve_coordinate_scale_to_m": 1,
                      "fixture": "synthetic_mathematical_facts_not_real_ifc"}
        axes.append(AuthoredGridAxis(axis_id, "source:" + axis_id, points, axis_id, family,
                                     provenance=provenance))
        declared[family].append({"axis_id": axis_id, "source_id": "source:" + axis_id,
                                 "list_identifier": family, "extraction_status": "computed", **provenance})
    grid = AuthoredGrid("grid", "source:grid", tuple(axis.id for axis in axes), provenance={
        "placement_reliable": True, "length_unit": "m", "declared_axes": declared})
    group = GroupProjection("group", ({"exterior": ((1, 1), (2, 1), (2, 2), (1, 2)), "holes": ()},),
                            ("member:a", "member:b"))
    query = FieldQuery(frame="mathematical-world-plan", plane=plane.to_dict(),
                       demand={"projection": "full_height_body_union"})
    target = {"kind": "furniture_group", "id": "group", "identity": "group"}
    identity = build_field_result_cache_identity(
        target=target, query=query, channel_declarations=({"channel": "overall_group_axis"},),
        input_fingerprint="same-original-source", source_fingerprint="same-original-source",
        recipe_fingerprint="already-computed-PCA", algorithm_version="fixture/1", schema_version="fixture/1")
    source = FieldResultEnvelope(
        target=target, query=query, raw_status=FieldResultStatus.COMPUTED,
        channel_set=("overall_group_axis",), value={"channels": (EvidenceChannelRecord(
            "overall_group_axis", True, "descriptive", observation={
                "descriptor": {"angle": 0, "strength": .75, "direction_status": "computed",
                               "basis": "existing_total_covariance", "center": (1.5, 1.5)},
                "member_bindings": tuple({"original_source_id": member, "status": "accepted"}
                                         for member in group.source_refs),
                "retained_audit": {"source": "original-PCA", "nested": (1, 2, 3)},
            }, provenance={"inherits_top_level": True}),)},
        source_ids=("group", *group.source_refs), cache_identity=identity,
        provenance={"algorithm_version": "fixture/1", "schema_version": "fixture/1"})
    return {"grid": grid, "axes": tuple(axes), "groups": (group,), "axis_envelopes": (source,),
            "query": query, "package_planes": (plane,),
            "source_identity": {"original_ifc": {"sha256": "same-original-source"}},
            "reference_provenance": {"selection": "explicit_mathematical_reference"},
            "body_provenance": {"estimand": "full_height_body_projection_union"},
            "group_completeness": {"group": True}}


def _with_observation(source, observation):
    """Replace only a typed source observation, retaining its original audit metadata."""
    record, = source.value["channels"]
    return replace(source, value={"channels": (replace(record, observation=observation),)})


def _forbidden_work(*args, **kwargs):
    """Detect forbidden work across rejection, cache-hit and PCA boundaries."""
    raise AssertionError("forbidden cache/kernel/save work or repeated PCA")


def test_current_grid_uses_trend_frame_by_default(synthetic_frame_inputs, tmp_path):
    """The diamond Analysis projection controls Grid direction despite a horizontal Body."""
    from .test_group_local_trend_evidence_package import _FixtureOwner, _api

    owner = _FixtureOwner(_api())
    axes = tuple(replace(axis, curve_points=tuple((x * 12, y * 12, z) for x, y, z in axis.curve_points))
                 for axis in synthetic_frame_inputs["axes"])
    # Keep the admitted Body, scope and authored grid fixed while turning the Analysis frame.
    diamond = ((30., 40., 0.), (40., 50., 0.), (30., 60., 0.), (20., 50., 0.))
    owner.scene = replace(owner.scene, authored_grids=(synthetic_frame_inputs["grid"],), authored_grid_axes=axes,
                          geometries=tuple(replace(mesh, vertices=diamond) if mesh.id == "analysis-left-mesh"
                                           else mesh for mesh in owner.scene.geometries))
    options = dict(current_owner=owner, query=FieldQuery(frame="world", plane=owner.scene.context.analysis_plane),
                   cache_path=tmp_path / "current-grid.json")
    cold = package_module.run_group_grid_alignment_package(**options)
    raw = cold["raw_output"]
    row = next(item for item in raw.outputs if item.target["id"] == "group_left"
               and item.channel == "direction_deviation")
    reference, = (ref for ref in row.derived_from if ref.channel == "overall_group_axis")
    source = next(item for item in raw.source_envelopes if item.cache_identity["identity"] == reference.result_identity)
    descriptor = next(item.observation["descriptor"] for item in source.value["channels"]
                      if item.channel == "overall_group_axis")
    assert source.provenance["model_currentness"] == "current"
    assert row.observation["axis"]["descriptor"] == descriptor
    assert row.observation["axis"]["period_degrees"] == 90
    assert row.observation["whole_group_mean_degrees"] == pytest.approx((45., 45.))
    warm = package_module.run_group_grid_alignment_package(**options)
    assert warm["cache_hit"] and warm["raw_output"] == raw


def test_grid_transforms_the_supplied_frame_without_selecting_a_long_axis(synthetic_frame_inputs, monkeypatch):
    """A 90-degree source basis turn must preserve an unordered orthogonal frame."""
    from ..features.group_grid_alignment_processing import build_group_grid_alignment_processor

    source, = synthetic_frame_inputs["axis_envelopes"]
    observation = source.value["channels"][0].observation
    descriptor = {**observation["descriptor"], "angle": 30., "strength": 0., "period_degrees": 90,
                  "basis": "whole_group_hull_edge_frame", "frame_coherence": 1.}
    source = _with_observation(source, {**observation, "descriptor": descriptor})
    plane = {**source.query.plane, "basis": ((0, 1, 0), (-1, 0, 0), (0, 0, 1))}
    source = replace(source, query=replace(source.query, plane=plane))
    monkeypatch.setattr(group_self_description, "_covariance_axis", _forbidden_work)
    result = package_module.run_group_grid_alignment_package_from_retained_facts(**{
        **synthetic_frame_inputs, "axis_envelopes": (source,),
        "output_processor": build_group_grid_alignment_processor(integration_max_triangles=16),
    })
    raw = next(row for row in result["raw_output"].outputs if row.channel == "direction_deviation")
    axis = raw.observation["axis"]
    assert axis["main_angle_degrees"] == pytest.approx(30.)
    assert axis["companion_angle_degrees"] == pytest.approx(120.)
    assert axis["period_degrees"] == 90 and axis["clarity"] == 0.
    assert "PCA" not in axis["companion_rule"]
    processed = next(row for row in result["processed_output"].outputs if row.channel == "paired_direction_deviation")
    assert processed.observation == pytest.approx(2. / 3.)
    assert "PCA" not in processed.provenance["reference"]["rule"]


@pytest.mark.parametrize("schema", ("member_bindings", "member_bindings_audit", "both"))
def test_original_and_current_binding_schemas_reuse_unchanged_pca(synthetic_frame_inputs, monkeypatch, schema):
    """Both real schema spellings retain the full source and original channel references."""
    inputs = synthetic_frame_inputs
    source, = inputs["axis_envelopes"]
    observation = dict(source.value["channels"][0].observation)
    if schema != "member_bindings":
        observation["member_bindings_audit"] = observation["member_bindings"]
    if schema == "member_bindings_audit":
        del observation["member_bindings"]
    source = _with_observation(source, observation)
    monkeypatch.setattr(group_self_description, "_covariance_axis", _forbidden_work)
    result = package_module.run_group_grid_alignment_package_from_retained_facts(**{**inputs, "axis_envelopes": (source,)})
    raw = result["raw_output"]
    assert result["processed_output"] is None
    assert len(raw.outputs) == 6
    assert {output.channel for output in raw.outputs} == {
        "grid_reference", "bay_overlap", "axis_position_u", "axis_position_v",
        "direction_coverage", "direction_deviation"}
    assert all(output.target == source.target for output in raw.outputs)
    saved = json.loads(json.dumps(serialize_evidence_package_output(raw), allow_nan=False))
    restored = deserialize_evidence_package_output(saved)
    assert restored == raw
    assert source in restored.source_envelopes
    for output in restored.outputs:
        assert output.provenance["processing_enabled"] is False
        if not output.channel.startswith("direction_"):
            continue
        refs = [ref for ref in output.derived_from if ref.channel == "overall_group_axis"]
        assert len(refs) == 1
        reference, = refs
        assert reference.result_identity == source.cache_identity["identity"]
        assert reference.target_identity == source.target["identity"]
        assert reference.channel == "overall_group_axis"
    deviation = next(output for output in raw.outputs if output.channel == "direction_deviation")
    assert deviation.observation["axis"]["main_angle_degrees"] == 0
    assert deviation.observation["axis"]["companion_angle_degrees"] == 90
    assert deviation.observation["axis"]["clarity"] == .75
    assert deviation.observation["whole_group_mean_degrees"] == (0, 0)


@pytest.mark.parametrize("field,value", (("domain_id", "cropped-domain"), ("height_band", (0, 1))))
@pytest.mark.parametrize("with_pca", (False, True))
def test_cropped_frame_queries_rejected_before_cache_or_kernel(synthetic_frame_inputs, monkeypatch, tmp_path,
                                                              field, value, with_pca):
    """A crop cannot inherit a full-Body denominator, including when PCA is absent."""
    inputs = synthetic_frame_inputs
    path = tmp_path / "must-not-be-created.json"
    monkeypatch.setattr(package_module, "load_raw_entry", _forbidden_work)
    monkeypatch.setattr(package_module.kernel, "calculate_group_grid_alignment", _forbidden_work)
    with pytest.raises(ValueError, match="full-height whole-group Body"):
        package_module.run_group_grid_alignment_package_from_retained_facts(**{
            **inputs, "query": replace(inputs["query"], **{field: value}),
            "axis_envelopes": inputs["axis_envelopes"] if with_pca else (),
        }, cache_path=path)
    assert not path.exists()


@pytest.mark.parametrize("fault", (
    "source", "input", "domain", "height", "frame", "target", "member", "unaccepted", "missing",
    "conflicting", "conflicting_null", "observation", "bindings_mapping", "binding_not_mapping",
))
def test_unregistered_pca_rejected_before_cache_or_kernel(synthetic_frame_inputs, monkeypatch, tmp_path, fault):
    """Matching group IDs never waive source, query, accepted membership or schema checks."""
    inputs = synthetic_frame_inputs
    source, = inputs["axis_envelopes"]
    observation = dict(source.value["channels"][0].observation)
    if fault in {"source", "input"}:
        source = replace(source, cache_identity={**source.cache_identity,
                         fault + "_fingerprint": "other-source"})
    elif fault in {"domain", "height", "frame"}:
        change = {"domain": {"domain_id": "crop"}, "height": {"height_band": (0, 1)},
                  "frame": {"frame": "other-frame"}}[fault]
        source = replace(source, query=replace(source.query, **change))
    elif fault == "target":
        source = replace(source, target={**source.target, "kind": "member"})
    else:
        bindings = observation["member_bindings"]
        if fault == "member":
            observation["member_bindings"] = bindings[:1]
        elif fault == "unaccepted":
            observation["member_bindings"] = ({**bindings[0], "status": "unaccepted"}, bindings[1])
        elif fault == "missing":
            del observation["member_bindings"]
        elif fault in {"conflicting", "conflicting_null"}:
            observation["member_bindings_audit"] = bindings[:1] if fault == "conflicting" else None
        elif fault == "observation":
            observation = "not-a-mapping"
        elif fault == "bindings_mapping":
            observation["member_bindings"] = bindings[0]
        elif fault == "binding_not_mapping":
            observation["member_bindings"] = ("not-a-mapping",)
        source = _with_observation(source, observation)
    path = tmp_path / "must-not-be-created.json"
    monkeypatch.setattr(package_module, "load_raw_entry", _forbidden_work)
    monkeypatch.setattr(package_module.kernel, "calculate_group_grid_alignment", _forbidden_work)
    with pytest.raises(ValueError):
        package_module.run_group_grid_alignment_package_from_retained_facts(**{**inputs, "axis_envelopes": (source,)}, cache_path=path)
    assert not path.exists()


def test_exact_selected_plane_gate_precedes_cache(synthetic_frame_inputs, monkeypatch, tmp_path):
    """A different plane revision cannot be reused as the selected numerical plane."""
    inputs = synthetic_frame_inputs
    plane, = inputs["package_planes"]
    monkeypatch.setattr(package_module, "load_raw_entry", _forbidden_work)
    monkeypatch.setattr(package_module.kernel, "calculate_group_grid_alignment", _forbidden_work)
    with pytest.raises(ValueError, match="selected analysis plane"):
        package_module.run_group_grid_alignment_package_from_retained_facts(**{
            **inputs, "query": replace(inputs["query"], plane=replace(plane, revision=2).to_dict()),
        }, cache_path=tmp_path / "must-not-be-created.json")


def test_absent_pca_preserves_all_independent_geometry_channels(synthetic_frame_inputs, monkeypatch):
    """Missing direction retains complete original-group geometry and all six addresses."""
    monkeypatch.setattr(group_self_description, "_covariance_axis", _forbidden_work)
    complete = package_module.run_group_grid_alignment_package_from_retained_facts(**synthetic_frame_inputs)["raw_output"]
    missing = package_module.run_group_grid_alignment_package_from_retained_facts(**{
        **synthetic_frame_inputs, "axis_envelopes": (),
    })["raw_output"]
    baseline = {output.channel: output for output in complete.outputs}
    assert len(missing.outputs) == 6
    for output in missing.outputs:
        if output.channel.startswith("direction_"):
            assert output.status is FieldResultStatus.NOT_AVAILABLE
            assert output.explanation
        else:
            assert output.observation == baseline[output.channel].observation
            assert output.status is FieldResultStatus.COMPUTED
    area = next(output for output in missing.outputs if output.channel == "bay_overlap")
    assert area.observation["group_area_m2"] == 1
    assert area.observation["coverage"] == 1


def _channels(raw, group_id="group"):
    """Index the original group's published channels without changing their records."""
    return {output.channel: output for output in raw.outputs if output.target["id"] == group_id}


def _axis_declaration(inputs, **changes):
    """Change one declared source fact while retaining all successful geometry."""
    grid = inputs["grid"]
    declared = {family: [dict(row) for row in rows]
                for family, rows in grid.provenance["declared_axes"].items()}
    declared["UAxes"][0].update(changes)
    return {**inputs, "grid": replace(grid, provenance={**grid.provenance, "declared_axes": declared})}


def test_identical_cache_hit_skips_kernel_and_save_with_distinct_status_receipts(
        synthetic_frame_inputs, monkeypatch, tmp_path):
    """An exact hit must preserve bytes and raw sources without recalculation or rewriting."""
    path = tmp_path / "raw-cache.json"
    source, = synthetic_frame_inputs["axis_envelopes"]
    first = package_module.run_group_grid_alignment_package_from_retained_facts(**synthetic_frame_inputs, cache_path=path)
    saved_bytes = path.read_bytes()
    saved_raw = serialize_evidence_package_output(first["raw_output"])
    monkeypatch.setattr(package_module.kernel, "calculate_group_grid_alignment", _forbidden_work)
    monkeypatch.setattr(package_module, "save_raw_output", _forbidden_work)
    second = package_module.run_group_grid_alignment_package_from_retained_facts(**synthetic_frame_inputs, cache_path=path)
    assert first["cache_hit"] is False and second["cache_hit"] is True
    assert first["cache_status"]["freshness"] == "unavailable"
    assert first["cache_status"]["recompute_required"] is True
    assert {item["code"] for item in first["cache_status"]["reasons"]} == {"package_missing"}
    assert first["cache_status"]["affected_targets"] == ["group"]
    assert second["cache_status"]["freshness"] == "fresh"
    assert second["cache_status"]["recompute_required"] is False
    assert second["cache_status"]["reasons"] == second["cache_status"]["affected_targets"] == []
    for result in (first, second):
        assert result["status"]["freshness"] == result["package_freshness"] == "fresh"
        assert result["status"]["recompute_required"] is False
        assert result["status"]["reasons"] == result["status"]["affected_targets"] == []
        assert result["processed_output"] is None
        assert source in result["raw_output"].source_envelopes
    assert second["raw_output"] == first["raw_output"]
    assert serialize_evidence_package_output(second["raw_output"]) == saved_raw
    assert path.read_bytes() == saved_bytes


@pytest.mark.parametrize("change", (
    "axis_failure", "axis_recovery", "curve_source", "curve_method", "placement", "body_complete",
    "body_coordinates", "pca_angle", "pca_clarity", "pca_center", "pca_method", "pca_status", "plane", "budget",
))
def test_actual_dependency_changes_cannot_reuse_or_relabel_cached_raw(synthetic_frame_inputs, tmp_path, change):
    """Consumed facts invalidate reuse even when the old source cache identity is unchanged."""
    inputs = synthetic_frame_inputs
    changed = inputs
    if change == "axis_failure":
        changed = _axis_declaration(inputs, extraction_status="not_available")
    elif change == "axis_recovery":
        inputs = _axis_declaration(inputs, extraction_status="not_available")
    elif change in {"curve_source", "curve_method"}:
        key, value = (("curve_source_id", "curve:replacement") if change == "curve_source" else
                      ("curve_extraction_method", "sampled_curve"))
        changed = _axis_declaration(inputs, **{key: value})
        axis, *rest = inputs["axes"]
        changed["axes"] = (replace(axis, provenance={**axis.provenance, key: value}), *rest)
    elif change == "placement":
        grid = inputs["grid"]
        changed = {**inputs, "grid": replace(grid, provenance={**grid.provenance, "placement_reliable": False})}
    elif change == "body_complete":
        changed = {**inputs, "group_completeness": {"group": False}}
    elif change == "body_coordinates":
        group, = inputs["groups"]
        changed = {**inputs, "groups": (replace(group, components=(
            {"exterior": ((1, 1), (3, 1), (3, 2), (1, 2)), "holes": ()},)),)}
    elif change.startswith("pca_"):
        key, value = {"pca_angle": ("angle", 30), "pca_clarity": ("strength", .5),
                      "pca_center": ("center", (1.25, 1.25)), "pca_method": ("basis", "retained_alternate_method"),
                      "pca_status": ("direction_status", "not_available")}[change]
        source, = inputs["axis_envelopes"]
        observation = source.value["channels"][0].observation
        source = _with_observation(source, {**observation, "descriptor": {**observation["descriptor"], key: value}})
        changed = {**inputs, "axis_envelopes": (source,)}
        assert source.cache_identity == inputs["axis_envelopes"][0].cache_identity
    elif change == "plane":
        plane = replace(inputs["package_planes"][0], revision=2)
        source, = inputs["axis_envelopes"]
        changed = {**inputs, "package_planes": (plane,), "query": replace(inputs["query"], plane=plane.to_dict()),
                   "axis_envelopes": (replace(source, query=replace(source.query, plane=plane.to_dict())),)}
    elif change == "budget":
        changed = {**inputs, "integration_max_triangles": 1}
    path = tmp_path / "raw-cache.json"
    baseline = package_module.run_group_grid_alignment_package_from_retained_facts(**inputs, cache_path=path)
    previous_bytes = path.read_bytes()
    result = package_module.run_group_grid_alignment_package_from_retained_facts(**changed, cache_path=path)
    assert result["cache_hit"] is False
    assert result["cache_key"] != baseline["cache_key"]
    # Publication identity omits reading bytes; payload identity must still bind changed retained facts.
    assert serialize_evidence_package_output(result["raw_output"])["payload_fingerprint"] != (
        serialize_evidence_package_output(baseline["raw_output"])["payload_fingerprint"])
    assert result["raw_output"] != baseline["raw_output"]
    assert path.read_bytes() != previous_bytes
    assert result["status"]["freshness"] == "fresh"
    assert result["cache_status"]["freshness"] == "unavailable"
    assert all(source in result["raw_output"].source_envelopes for source in changed["axis_envelopes"])
    readings = _channels(result["raw_output"])
    deviation = readings["direction_deviation"].observation
    if change in {"axis_failure", "curve_method", "placement"}:
        assert readings["bay_overlap"].observation["coverage"] is None
        assert deviation["whole_group_mean_degrees"] is None
    elif change == "axis_recovery":
        assert _channels(baseline["raw_output"])["direction_deviation"].observation["whole_group_mean_degrees"] is None
        assert deviation["whole_group_mean_degrees"] == (0, 0)
    elif change == "body_complete":
        assert readings["bay_overlap"].observation["group_area_m2"] is None
        assert deviation["covered_mean_degrees"] == (0, 0) and deviation["whole_group_mean_degrees"] is None
    elif change == "body_coordinates":
        assert readings["bay_overlap"].observation["group_area_m2"] == 2
    elif change == "pca_angle":
        assert deviation["whole_group_mean_degrees"] == pytest.approx((30, 30))
    elif change == "pca_clarity":
        assert deviation["axis"]["clarity"] == .5
        assert deviation["whole_group_mean_degrees"] == (0, 0)
    elif change in {"pca_center", "pca_method"}:
        assert deviation["axis"]["descriptor"][key] == value
    elif change == "pca_status":
        assert readings["direction_deviation"].status is FieldResultStatus.NOT_AVAILABLE
        assert deviation["whole_group_mean_degrees"] is None
        assert readings["bay_overlap"].observation["coverage"] == 1
    elif change == "plane":
        assert readings["bay_overlap"].provenance["analysis_plane"]["revision"] == 2
    elif change == "budget":
        assert deviation["triangle_budget"] == 1
    else:
        axis = readings["grid_reference"].observation["reference"]["axes"][0]
        assert axis["source_provenance"]["curve_source_id"] == "curve:replacement"


def test_original_group_addresses_sources_and_explanations_survive_saved_output(synthetic_frame_inputs, tmp_path):
    """Every supplied original group retains six unique outputs and complete source lineage."""
    group, = synthetic_frame_inputs["groups"]
    other = replace(group, group_id="group:without-pca", source_refs=("member:c",))
    inputs = {**synthetic_frame_inputs, "groups": (group, other),
              "group_completeness": {group.group_id: True, other.group_id: True}}
    result = package_module.run_group_grid_alignment_package_from_retained_facts(**inputs)
    raw = result["raw_output"]
    path = tmp_path / "raw.json"
    path.write_text(json.dumps(serialize_evidence_package_output(raw), allow_nan=False), encoding="utf-8")
    restored = deserialize_evidence_package_output(json.loads(path.read_text(encoding="utf-8")))
    assert restored == raw and result["processed_output"] is None
    expected = {(item.group_id, channel): 1 for item in inputs["groups"] for channel in package_module.kernel.CHANNELS}
    assert Counter((item.target["id"], item.channel) for item in restored.outputs) == expected
    assert synthetic_frame_inputs["axis_envelopes"][0] in restored.source_envelopes
    assert len(restored.source_envelopes) == 3
    for output in restored.outputs:
        assert output.target["kind"] == "furniture_group" and output.target["identity"] == output.target["id"]
        assert output.status is FieldResultStatus.COMPUTED or output.explanation
        assert output.provenance["processing_enabled"] is False
        for reference in output.derived_from:
            source, = (item for item in restored.source_envelopes
                       if item.cache_identity["identity"] == reference.result_identity)
            assert source.target["identity"] == reference.target_identity
            assert reference.channel in source.channel_set


def test_unpaired_u_keeps_known_area_and_computed_v(synthetic_frame_inputs):
    """An extra original U identity cannot erase the independent V pair or area."""
    inputs = synthetic_frame_inputs
    first, *rest = inputs["axes"]
    extra = replace(first, id="u-copy", source_id="source:u-copy",
                    provenance={**first.provenance, "curve_source_id": "curve:u-copy"})
    grid = inputs["grid"]
    declared = {family: list(rows) for family, rows in grid.provenance["declared_axes"].items()}
    declared["UAxes"].append({**declared["UAxes"][0], "axis_id": extra.id,
                             "source_id": extra.source_id, **extra.provenance})
    result = package_module.run_group_grid_alignment_package_from_retained_facts(**{
        **inputs, "axes": (first, *rest, extra), "grid": replace(grid, axis_refs=(*grid.axis_refs, extra.id),
            provenance={**grid.provenance, "declared_axes": declared})})
    channels = _channels(result["raw_output"])
    area, u, v = (channels[name] for name in ("bay_overlap", "axis_position_u", "axis_position_v"))
    assert area.status is FieldResultStatus.COMPUTED and area.observation["coverage"] == 1
    assert u.status is FieldResultStatus.PARTIAL and u.explanation and u.observation["coverage"] == 0
    u_reading = package_module.kernel.read_axis_position(u.observation["entries"][0], (1.5, 1.5))
    assert len(u_reading["distances"]) == 3 and u_reading["ratio"] is None
    assert v.status is FieldResultStatus.COMPUTED and v.observation["coverage"] == 1
    assert package_module.kernel.read_axis_position(v.observation["entries"][0], (1.5, 1.5))["ratio"] == .15
    assert channels["direction_deviation"].observation["whole_group_mean_degrees"] is None


@pytest.mark.parametrize("condition,coverage,covered_mean", (
    ("partial_body", None, (0, 0)), ("partial_coverage", .5, (0, 0)),
    ("known_zero", 0, None), ("unknown_reference", None, None),
))
def test_partial_and_unknown_domains_never_publish_a_whole_group_mean(
        synthetic_frame_inputs, condition, coverage, covered_mean):
    """Known zero, unknown, incomplete Body and partial physical support remain distinct."""
    inputs = synthetic_frame_inputs
    if condition == "partial_body":
        inputs = {**inputs, "group_completeness": {"group": False}}
    elif condition in {"partial_coverage", "known_zero"}:
        group, = inputs["groups"]
        left, right = (9, 11) if condition == "partial_coverage" else (11, 12)
        inputs = {**inputs, "groups": (replace(group, components=(
            {"exterior": ((left, 1), (right, 1), (right, 2), (left, 2)), "holes": ()},)),)}
    else:
        inputs = _axis_declaration(inputs, extraction_status="not_available")
    result = package_module.run_group_grid_alignment_package_from_retained_facts(**inputs)
    channels = _channels(result["raw_output"])
    area = channels["bay_overlap"].observation
    assert area["coverage"] == channels["direction_coverage"].observation["coverage"] == coverage
    deviation = channels["direction_deviation"]
    assert deviation.observation["whole_group_mean_degrees"] is None
    assert deviation.observation["covered_mean_degrees"] == covered_mean
    assert deviation.status is not FieldResultStatus.COMPUTED and deviation.explanation
    json.dumps(serialize_evidence_package_output(result["raw_output"]), allow_nan=False)


def test_budget_failure_preserves_complete_physical_coverage(synthetic_frame_inputs):
    """Failing the first complete numerical round leaves physical area and positions intact."""
    inputs = synthetic_frame_inputs
    # The two U axes genuinely differ in direction, so this closed cell needs quadrature.
    axes = tuple(replace(axis, curve_points=((0, 10, 0), (10, 8, 0))) if axis.id == "u10" else
                 replace(axis, curve_points=((10, 0, 0), (10, 8, 0))) if axis.id == "v10" else axis
                 for axis in inputs["axes"])
    small = package_module.run_group_grid_alignment_package_from_retained_facts(**{**inputs, "axes": axes}, integration_max_triangles=1)
    complete = package_module.run_group_grid_alignment_package_from_retained_facts(**{**inputs, "axes": axes}, integration_max_triangles=2)
    channels, baseline = _channels(small["raw_output"]), _channels(complete["raw_output"])
    for name in ("grid_reference", "bay_overlap", "axis_position_u", "axis_position_v", "direction_coverage"):
        assert channels[name].observation == baseline[name].observation
        assert channels[name].status is FieldResultStatus.COMPUTED
    assert channels["bay_overlap"].observation["coverage"] == 1
    assert channels["direction_coverage"].observation["coverage"] == 1
    deviation = channels["direction_deviation"]
    assert deviation.status is FieldResultStatus.NOT_AVAILABLE and deviation.explanation
    assert deviation.observation["evaluation_count"] == 0
    assert deviation.observation["covered_mean_degrees"] is deviation.observation["whole_group_mean_degrees"] is None
    assert baseline["direction_deviation"].status is FieldResultStatus.COMPUTED
    assert baseline["direction_deviation"].observation["evaluation_count"] == 2


@pytest.mark.parametrize("kind,point", (("open", (1.5, 1.5)), ("line", (1.5, 1)), ("point", (1, 1))))
def test_facts_only_and_zero_area_positions_survive_persistent_cache(
        synthetic_frame_inputs, tmp_path, monkeypatch, kind, point):
    """New position domains remain finite and queryable after actual cache save/load."""
    inputs = synthetic_frame_inputs
    if kind == "open":
        grid = inputs["grid"]
        declared = {family: tuple(row for row in rows if row["axis_id"] != "v10")
                    for family, rows in grid.provenance["declared_axes"].items()}
        inputs = {**inputs, "axes": tuple(axis for axis in inputs["axes"] if axis.id != "v10"),
                  "grid": replace(grid, axis_refs=tuple(ref for ref in grid.axis_refs if ref != "v10"),
                                  provenance={**grid.provenance, "declared_axes": declared})}
    else:
        group, = inputs["groups"]
        exterior = ((1, 1), (2, 1), (3, 1)) if kind == "line" else ((1, 1),) * 3
        inputs = {**inputs, "groups": (replace(group, components=({"exterior": exterior, "holes": ()},)),)}
    path = tmp_path / "raw-cache.json"
    first = package_module.run_group_grid_alignment_package_from_retained_facts(**inputs, cache_path=path)
    monkeypatch.setattr(package_module.kernel, "calculate_group_grid_alignment", _forbidden_work)
    monkeypatch.setattr(package_module, "save_raw_output", _forbidden_work)
    restored = package_module.run_group_grid_alignment_package_from_retained_facts(**inputs, cache_path=path)
    assert restored["cache_hit"] is True and restored["raw_output"] == first["raw_output"]
    assert restored["processed_output"] is None
    json.dumps(json.loads(path.read_bytes()), allow_nan=False)
    channels = _channels(restored["raw_output"])
    for name in ("axis_position_u", "axis_position_v"):
        entry, = channels[name].observation["entries"]
        reading = package_module.kernel.read_axis_position(entry, point)
        assert reading["ratio"] is None and reading["reason"]
        assert reading["distances"] and all(item["distance_m"] >= 0 for item in reading["distances"])
    assert channels["direction_deviation"].observation["whole_group_mean_degrees"] is None
    if kind != "open":
        assert channels["bay_overlap"].observation["group_area_m2"] == 0
        assert channels["bay_overlap"].observation["coverage"] is None


@pytest.mark.parametrize("state", ("fresh", "partial", "stale", "unavailable", "missing_sources", "mismatched_sources"))
def test_actual_grid_saved_readback_requires_independent_current_binding(
        synthetic_frame_inputs, tmp_path, monkeypatch, state):
    """The existing generic reader faithfully copies Grid channels only with current context."""
    from test.test_evidence_package_readback import _adapter

    adapter = _adapter()
    inputs = synthetic_frame_inputs
    if state == "partial":
        inputs = {**inputs, "group_completeness": {"group": False}}
    saved = package_module.run_group_grid_alignment_package_from_retained_facts(**inputs)
    data = json.dumps(serialize_evidence_package_output(saved["raw_output"]), allow_nan=False).encode()
    path = tmp_path / "grid-raw.json"
    path.write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    if state == "stale":
        monkeypatch.setattr(package_module, "OUTPUT_FUNCTION_VERSION", "task-E-independent-current-recipe")
    elif state == "mismatched_sources":
        source, = inputs["axis_envelopes"]
        observation = source.value["channels"][0].observation
        inputs = {**inputs, "axis_envelopes": (_with_observation(source, {
            **observation, "descriptor": {**observation["descriptor"], "angle": 30}}),)}
    current = package_module.run_group_grid_alignment_package_from_retained_facts(**inputs)
    # Pytest also imports features at top level; cross only JSON into the reader's type namespace.
    current_raw = adapter.deserialize_evidence_package_output(json.loads(json.dumps(
        serialize_evidence_package_output(current["raw_output"]), allow_nan=False)))
    original = adapter.load_saved_evidence_package(path, expected_sha256=digest)
    if state != "mismatched_sources":
        assert current_raw.source_envelopes == original.source_envelopes
    if state == "stale":
        assert current["contract"]["package_identity"] != saved["contract"]["package_identity"]
    arguments = {"expected_sha256": digest, "cached_contract": saved["contract"],
                 "current_contract": None if state == "unavailable" else current["contract"],
                 "current_source_envelopes": None if state == "missing_sources" else current_raw.source_envelopes,
                 "selections": tuple((output.target["identity"], output.channel) for output in original.outputs),
                 "dependency_graph": {adapter.PACKAGE_ID: (original.package_id,), original.package_id: ()}}
    if state == "mismatched_sources":
        # Equal contracts cannot unlock saved readings when independently rebuilt sources differ.
        arguments["current_contract"] = saved["contract"]
        with pytest.raises(ValueError, match="current source context"):
            adapter.consume_saved_evidence_package(path, **arguments)
        return
    result = adapter.consume_saved_evidence_package(path, **arguments)
    assert result.source_envelopes == original.source_envelopes
    assert len(result.outputs) == 6
    for output, source in zip(result.outputs, original.outputs):
        assert output.target == source.target and output.channel == source.channel
        assert output.scale == source.scale
        assert output.source_ids == source.source_ids
        reference, = output.derived_from
        assert (reference.package_id, reference.output_identity, reference.target_identity, reference.channel) == (
            original.package_id, original.output_identity, source.target["identity"], source.channel)
        if state in {"fresh", "partial"}:
            assert output.provenance == source.provenance
            assert (output.observation, output.status, output.explanation) == (
                source.observation, source.status, source.explanation)
        else:
            assert output.provenance == {
                **source.provenance,
                "saved_readback": {"source_status": source.status.value,
                                   "source_explanation": source.explanation},
            }
            assert output.observation is None and output.status.value == "not_available"
            assert output.explanation
    assert result.dependencies[0].package_freshness == (
        "fresh" if state in {"fresh", "partial"} else "stale" if state == "stale" else "unavailable")
    assert path.read_bytes() == data
