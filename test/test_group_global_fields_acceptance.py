"""Read four opt-in fields on the same three original groups through current package entries."""

from dataclasses import replace
from math import hypot

import pytest

from ..features import group_form_scale_evidence_package as form
from ..features.cache_store import CacheStore
from ..features.current_scope_entry import current_distance_bundle
from ..features.field_core import (
    EvidencePackageChannelReference, FieldQuery, FieldResultStatus, read_evidence_package_channel,
)
from ..features.group_axis_potential_field import run_group_axis_potential_package
from ..features.group_axis_repetition_processing import build_group_axis_repetition_processor
from ..features.group_distance_evidence_package import build_group_distance_parameter_snapshot
from ..features.group_distance_output_ports import euclidean_port_contract, run_euclidean_processed_port
from ..features.group_distance_processing import build_group_mean_distance_processor
from ..features.group_form_scale import FormScaleRecipe, MemberGeometry
from ..features.group_form_scale_processing import build_group_form_scale_repetition_processor
from ..features.output_port_cache import load_raw_port
from .test_group_axis_current_owner import _owner
from .test_group_form_scale_evidence_package import qualification


GROUPS = ("group_left", "group_middle", "group_right")


def _scene_owner():
    """Give the confirmed three-group fixture qualified categories and shared Analysis geometry."""
    owner = _owner(third=True)
    meshes = {mesh.id: mesh for mesh in owner.scene.geometries}
    objects = {obj.id: obj for obj in owner.scene.source_objects}
    qualifications = {}
    for position, category in (("left", "table"), ("middle", "table"), ("right", "chair")):
        member, substitute = f"{position}_table", f"analysis-{position}"
        mesh = meshes[f"{substitute}-mesh"]
        # A half-size copy gives J=1 and P=0.5, separating the two v7 readings.
        if position == "middle":
            mesh = replace(mesh, vertices=tuple((60 + (x - 60) / 2, 75 + (y - 75) / 2, z / 2)
                                                for x, y, z in mesh.vertices))
        meshes[mesh.id] = replace(mesh, source_representation_id=f"Analysis:{member}")
        original = objects[member]
        objects[member] = replace(original, factual_properties={
            **original.factual_properties, "form_scale_category": {
                "source_namespace": "fixture", "member_id": member, "category_id": category,
                "status": "qualified", "method": "fixture category", "source_refs": [member]}})
        objects[substitute] = replace(objects[substitute], factual_properties={
            "OM_AnalysisRepresentation": {"OM_SourceGlobalId": original.source_id, "OM_SubstituteKind": "MassPatch",
                                          "OM_AnalysisRole": "analysis_geometry_substitute"}})
        # Form + Scale must qualify each substitute independently of its Trend binding.
        selected = MemberGeometry(member, (meshes[mesh.id],), None, None, (member,), True, {})
        qualifications[member] = dict(qualification(selected), substitute_object_id=substitute, frame="world")
    owner.scene = replace(owner.scene, geometries=tuple(meshes.values()), source_objects=tuple(objects.values()))

    def namespace(scope):
        """Bind category assertions to the synthetic source."""
        return "fixture"

    def qualify(scope):
        """Offer the independent Analysis selections after scope confirmation."""
        return qualifications

    owner.prepare_form_scale_namespace = namespace
    owner.prepare_form_scale_qualification = qualify
    return owner


def _check_fields(raw, processed, expected):
    """Switch the selected group using only exact readback references into one publication."""
    assert processed.error_code is None, processed.explanation
    assert {(row.target["kind"], row.target["identity"], row.channel) for row in processed.outputs} == {
        ("furniture_group", group, channel) for group in GROUPS for channel in expected}
    # The same two peers can have identical contributions. Check their actual addresses too.
    pairs = {}
    for item in raw.outputs:
        if item.channel == "euclidean_distance":
            pairs[item.target["identity"]] = item.observation["group_ids"]
        elif item.channel in ("composition_comparison", "axis_angle_gap"):
            pairs[item.target["identity"]] = (item.observation["group_a"], item.observation["group_b"])
    for channel, values in expected.items():
        # Return to the first selection after reading a different subset of the scene.
        for index in (0, 2, 0, 1):
            ref = EvidencePackageChannelReference(raw.package_id, raw.output_identity, GROUPS[index], channel,
                                                  port="processed", processing_identity=processed.processing_identity)
            row = read_evidence_package_channel(raw, ref, processed_output=processed)
            assert row.target["id"] == GROUPS[index]
            assert row.status is FieldResultStatus.COMPUTED
            assert row.observation == pytest.approx(values[index])
            assert row.provenance["denominator"] == 2
            sources = [read_evidence_package_channel(raw, source) for source in row.derived_from]
            assert {item.target["identity"] for item in sources if item.target["kind"] == "furniture_group_pair"} == {
                pair_id for pair_id, members in pairs.items() if GROUPS[index] in members}


def test_four_fields_share_original_targets_and_preserve_raw_publications(tmp_path):
    """Opt in after raw publication, then check the saved fields without recomputing them."""
    owner = _scene_owner()
    scope = owner.revalidate_current_scope()
    bundle = current_distance_bundle(scope)
    parameters = build_group_distance_parameter_snapshot(bundle)
    store = CacheStore(tmp_path / "distance")
    distance_args = dict(current_owner=owner, parameters=parameters, store=store)
    form_args = dict(current_owner=owner, version="7", up=(0., 0., 1.), cache_path=tmp_path / "v7.json",
                     recipe=FormScaleRecipe(4, 1, 0, 1e-8, 1e-8, 100, 1e-8, 1e-8),
                     parameter_sources={spec.name: "test:explicit" for spec in form.PARAMETER_SCHEMA.specs},
                     query=FieldQuery(frame="world", plane=scope.metric_scene.context.analysis_plane.to_dict()))
    axis_args = dict(current_owner=owner, cache_directory=tmp_path / "axis")

    # The independent Euclidean port returns a reference, while the combined entries carry raw data.
    disabled = run_euclidean_processed_port(**distance_args, processor=None).publication
    contract = euclidean_port_contract(bundle, parameters=parameters)
    distance = load_raw_port(store, contract, requested_parameters=parameters)
    assert disabled.raw_ref == distance.ref
    assert disabled.processed_output.error_code == "OUTPUT_FUNCTION_NOT_CONFIGURED"
    original_form = form.run_group_form_scale_package(**form_args)
    original_axis = run_group_axis_potential_package(**axis_args)
    assert original_form["processed_output"] is None
    assert original_axis["processed_output"].error_code == "OUTPUT_FUNCTION_NOT_CONFIGURED"
    assert sorted(row.observation["value"] for row in distance.raw_view.outputs) == pytest.approx(
        [hypot(30, 25), hypot(30, 25), 60])
    assert sorted(row.observation["value"] for row in original_axis["raw_output"].outputs
                  if row.channel == "axis_angle_gap") == pytest.approx([0, 30, 30])
    paired = [row.observation for row in original_form["raw_output"].outputs
              if row.channel == "group_paired_furniture_similarity"]
    assert paired.count(None) == 2
    assert [value for value in paired if value is not None] == pytest.approx([.5])

    def forbidden(*args):
        """Fail if warm readback invokes an already saved processing recipe."""
        pytest.fail("recomputed the saved field")

    mean = build_group_mean_distance_processor()
    run = run_euclidean_processed_port(**distance_args, processor=mean)
    assert run.publication.raw_ref == distance.ref
    warm = run_euclidean_processed_port(**distance_args, processor=replace(mean, function=forbidden))
    assert warm.cache_hit and warm.publication == run.publication
    side = hypot(30, 25)
    _check_fields(distance.raw_view, warm.publication.processed_output, {
        "mean_euclidean_distance_m": ((60 + side) / 2, side, (60 + side) / 2)})

    for entry, options, original, processor, expected in (
        (form.run_group_form_scale_package, form_args, original_form, build_group_form_scale_repetition_processor(),
         {"category_count_repetition": (.5, .5, 0.), "whole_group_form_scale_repetition": (.25, .25, 0.)}),
        (run_group_axis_potential_package, axis_args, original_axis, build_group_axis_repetition_processor(),
         {"axis_direction_repetition": (.75, .75, .5)}),
    ):
        result = entry(**options, output_processor=processor)
        assert result["cache_hit"] and result["raw_output"] == original["raw_output"]
        warm = entry(**options, output_processor=replace(processor, function=forbidden))
        assert warm["cache_hit"] and warm["processed_output"] == result["processed_output"]
        _check_fields(warm["raw_output"], warm["processed_output"], expected)
