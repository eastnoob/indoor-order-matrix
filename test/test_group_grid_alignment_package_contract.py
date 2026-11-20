"""Exercise the Frame entry contract without external IFC or PCA receipts."""

from dataclasses import replace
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
    """Detect rejected inputs crossing the cache, kernel or PCA boundary."""
    raise AssertionError("rejected input reached cache/kernel or repeated PCA")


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
    result = package_module.run_group_grid_alignment_package(**{**inputs, "axis_envelopes": (source,)})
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
        package_module.run_group_grid_alignment_package(**{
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
        package_module.run_group_grid_alignment_package(**{**inputs, "axis_envelopes": (source,)}, cache_path=path)
    assert not path.exists()


def test_exact_selected_plane_gate_precedes_cache(synthetic_frame_inputs, monkeypatch, tmp_path):
    """A different plane revision cannot be reused as the selected numerical plane."""
    inputs = synthetic_frame_inputs
    plane, = inputs["package_planes"]
    monkeypatch.setattr(package_module, "load_raw_entry", _forbidden_work)
    monkeypatch.setattr(package_module.kernel, "calculate_group_grid_alignment", _forbidden_work)
    with pytest.raises(ValueError, match="selected analysis plane"):
        package_module.run_group_grid_alignment_package(**{
            **inputs, "query": replace(inputs["query"], plane=replace(plane, revision=2).to_dict()),
        }, cache_path=tmp_path / "must-not-be-created.json")


def test_absent_pca_preserves_all_independent_geometry_channels(synthetic_frame_inputs, monkeypatch):
    """Missing direction retains complete original-group geometry and all six addresses."""
    monkeypatch.setattr(group_self_description, "_covariance_axis", _forbidden_work)
    complete = package_module.run_group_grid_alignment_package(**synthetic_frame_inputs)["raw_output"]
    missing = package_module.run_group_grid_alignment_package(**{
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
