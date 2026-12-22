"""Read published group fields and trace their evidence across package boundaries."""

from dataclasses import replace

import pytest

from ..features import group_form_scale_evidence_package as form
from ..features.evidence_field_reader import read_evidence_field
from ..features.field_core import (
    EvidencePackageChannelReference, FieldQuery, FieldResultStatus as Status,
    read_evidence_package_channel,
)
from ..features.group_axis_potential_field import run_group_axis_potential_package
from ..features.group_axis_repetition_processing import build_group_axis_repetition_processor
from ..features.group_field_hierarchy_processing import build_group_field_hierarchy_processor
from ..features.group_form_scale import FormScaleRecipe
from ..features.group_form_scale_processing import build_group_form_scale_repetition_processor
from ..features.group_grid_alignment_evidence_package import run_group_grid_alignment_package
from ..features.group_grid_alignment_processing import build_group_grid_alignment_processor
from ..features.scene_grid_relation_evidence_package import run_scene_grid_relation_package_from_retained_facts
from .test_group_current_scope_gate import _grid_owner
from .test_group_global_fields_acceptance import GROUPS, _scene_owner
from .test_group_grid_alignment_package_contract import synthetic_frame_inputs
from .test_scene_grid_relation_evidence_package import _arguments, _two_group_inputs


def _group_field(result, channel):
    """Check each selected address against the existing single-channel reader."""
    raw, processed = result["raw_output"], result["processed_output"]
    field = read_evidence_field(raw, channel=channel, target_kind="furniture_group",
                                package_freshness="fresh", processed_output=processed)
    for group, reading in field.items():
        expected = EvidencePackageChannelReference(raw.package_id, raw.output_identity, group, channel,
            port="processed", processing_identity=processed.processing_identity)
        assert reading.ref == expected
        published = read_evidence_package_channel(raw, expected, processed_output=processed)
        assert reading.channel == published
        assert reading.channel_status is reading.effective_status is published.status
        assert all(read_evidence_package_channel(raw, ref).channel == ref.channel for ref in published.derived_from)
    return field


def test_axis_and_hierarchy_select_independent_fields_on_the_same_publication(tmp_path):
    """The namespace-bound axis package can serve either processor without mixing their sources."""
    options = dict(current_owner=_scene_owner(), scene_namespace="fixture", cache_directory=tmp_path)
    axis = run_group_axis_potential_package(**options, output_processor=build_group_axis_repetition_processor())
    hierarchy = run_group_axis_potential_package(**options, output_processor=build_group_field_hierarchy_processor())
    assert hierarchy["cache_hit"] and hierarchy["raw_output"] == axis["raw_output"]
    repetition = _group_field(axis, "axis_direction_repetition")
    alignment = _group_field(hierarchy, "mean_family_alignment")
    counts = _group_field(hierarchy, "effective_family_count")
    assert repetition.keys() == alignment.keys() == counts.keys() == set(GROUPS)
    assert [repetition[g].channel.observation for g in GROUPS] == pytest.approx((.75, .75, .5))
    for group in GROUPS:
        assert alignment[group].channel.observation == pytest.approx(23 / 24)
        assert counts[group].channel.observation == pytest.approx(1.8)
        assert repetition[group].ref.processing_identity != alignment[group].ref.processing_identity
        assert "axis_angle_gap" in {ref.channel for ref in repetition[group].channel.derived_from}
        assert "axis_field_support" in {ref.channel for ref in alignment[group].channel.derived_from}
        assert {ref.channel for ref in counts[group].channel.derived_from} == {
            "axis_family_scope_diagnostics", "axis_family_definition"}
    with pytest.raises(ValueError):
        _group_field(hierarchy, "axis_direction_repetition")


def test_form_scale_fields_keep_distinct_scores_and_pairing_evidence():
    """The same table count can contribute differently to category and whole-group repetition."""
    owner = _scene_owner()
    result = form.run_group_form_scale_package(
        current_owner=owner, version="7", up=(0., 0., 1.),
        recipe=FormScaleRecipe(4, 1, 0, 1e-8, 1e-8, 100, 1e-8, 1e-8),
        parameter_sources={spec.name: "test:explicit" for spec in form.PARAMETER_SCHEMA.specs},
        query=FieldQuery(frame="world", plane=owner.scene.context.analysis_plane.to_dict()),
        output_processor=build_group_form_scale_repetition_processor())
    categories = _group_field(result, "category_count_repetition")
    whole = _group_field(result, "whole_group_form_scale_repetition")
    assert categories.keys() == whole.keys() == set(GROUPS)
    assert [categories[g].channel.observation for g in GROUPS] == pytest.approx((.5, .5, 0))
    assert [whole[g].channel.observation for g in GROUPS] == pytest.approx((.25, .25, 0))
    assert {ref.channel for ref in categories["group_left"].channel.derived_from} == {
        "group_category_count_similarity"}
    assert "group_paired_furniture_similarity" in {ref.channel for ref in whole["group_left"].channel.derived_from}


def test_scene_grid_and_group_direction_share_the_exact_raw_evidence(synthetic_frame_inputs):
    """A scene keeps the original angle and coverage sources of each processed group reading."""
    inputs = _two_group_inputs(synthetic_frame_inputs)
    first, second = inputs["groups"]
    # Straddle the finite edge. Both deviations are zero, but only one applies to a whole group.
    second = replace(second, components=({"exterior": ((9, 5), (11, 5), (11, 6), (9, 6)), "holes": ()},))
    arguments = _arguments({**inputs, "groups": (first, second),
                            "output_processor": build_group_grid_alignment_processor(integration_max_triangles=16)})
    grid = arguments["grid_result"]
    deviation = _group_field(grid, "paired_direction_deviation")
    assert deviation.keys() == {"group", "second"}
    assert deviation["group"].effective_status is Status.COMPUTED
    assert deviation["second"].effective_status is Status.PARTIAL

    scene = run_scene_grid_relation_package_from_retained_facts(**arguments)["raw_output"]
    relation = read_evidence_field(scene, channel="scene_grid_relation", target_kind="layout_scene",
                                   package_freshness="fresh")["mathematical-scene"].channel
    nodes = {node["group_id"]: node for node in relation.observation["groups"]}
    assert nodes.keys() == deviation.keys()
    for group, reading in deviation.items():
        assert reading.channel.observation == 0
        assert {ref.channel for ref in reading.channel.derived_from} == {"direction_deviation", "direction_coverage"}
        for ref in reading.channel.derived_from:
            assert ref in relation.derived_from and ref.target_identity == group
            source = read_evidence_package_channel(grid["raw_output"], ref)
            assert nodes[group]["grid_channels"][ref.channel]["observation"] == source.observation
    with pytest.raises(ValueError):
        read_evidence_field(scene, channel="paired_direction_deviation", target_kind="furniture_group",
                            package_freshness="fresh")


def test_missing_current_direction_remains_an_addressable_group(synthetic_frame_inputs):
    """A group without a defined direction retains its explicit gap and source references."""
    owner = _grid_owner(synthetic_frame_inputs)
    grid = run_group_grid_alignment_package(
        current_owner=owner, query=FieldQuery(frame="world", plane=owner.scene.context.analysis_plane),
        output_processor=build_group_grid_alignment_processor(integration_max_triangles=16))
    reading = _group_field(grid, "paired_direction_deviation")["crossing"]
    assert reading.effective_status is Status.NOT_AVAILABLE
    assert reading.channel.observation is None and reading.channel.explanation
    assert {ref.channel for ref in reading.channel.derived_from} == {"direction_deviation", "direction_coverage"}
