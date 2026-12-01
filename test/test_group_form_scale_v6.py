"""Verify which original group-pair evidence contributes to the overall score."""

from dataclasses import replace
import json

import pytest

from features.field_core import serialize_evidence_package_output

from .test_group_form_scale import group
from .test_group_form_scale_evidence_package import SOURCE, channel, run
from .test_group_form_scale_v5 import member, with_extent_spec


OVERALL = "group_overall_similarity"
FORM = "group_member_form_similarity"
COMPOSITION = "group_composition_similarity"
POLICY = {"close": .03, "different": .15, "uncertainty": .002, "source": "arithmetic fixture"}


def test_decisive_counts_and_dimensions_publish_scores_without_form(tmp_path):
    """The two early evidence paths publish independent group-pair readings."""
    groups = (group("A", "a"), group("B", "b", "t"), group("C", "c"))
    members = {"a": member("a", "chair"), "b": member("b", "chair"),
               "t": member("t", "table"), "c": member("c", "chair", scale=2.)}
    options = dict(groups=groups, members=members, dimension_policy=POLICY, cache_path=tmp_path / "raw.json")
    prior = run(**options, version="5")
    result = run(**options, version="6")
    warm = run(**options, version="6")
    assert result["cache_key"] != prior["cache_key"] and not result["cache_hit"]
    assert warm["cache_hit"] and warm["raw_output"] == result["raw_output"]
    for target, basis in (('["A","B"]', "category_counts"), ('["A","C"]', "extents")):
        overall = channel(result, OVERALL, target)
        assert overall.target["kind"] == "furniture_group_pair"
        assert overall.scale.value_range == (0., 1.)
        assert overall.observation == pytest.approx(.5)
        assert overall.observation == channel(result, COMPOSITION, target).observation
        assert overall.provenance["overall_similarity"]["basis"] == basis
        assert channel(result, FORM, target).status.value == "not_evaluated"
    assert result["runtime"].get("surface_integrations", 0) == 0


@pytest.mark.parametrize("with_table", [False, True])
def test_shape_refines_the_score_by_its_original_member_mass(with_table):
    """A category with known equivalent extents leaves its shape contribution open."""
    a, b = member("a", "chair"), member("b", "chair")
    mesh = b.meshes[0]
    b = replace(b, meshes=(replace(mesh, triangle_indices=mesh.triangle_indices[4:]),))
    groups = (group("A", "a", "t"), group("B", "b", "s")) if with_table else (group("A", "a"), group("B", "b"))
    members = {"a": a, "b": b}
    if with_table:
        members.update({key: with_extent_spec(member(key, "table", has_geometry=False), "same-table") for key in "st"})
    result = run(groups=groups, members=members, dimension_policy=POLICY, version="6")
    geometry = channel(result, "group_member_form_difference")
    form = geometry.provenance["form"]["categories"][0]
    assert form["category_id"] == "chair" and form["value"] > 0
    overall = channel(result, OVERALL)
    evidence = overall.provenance["overall_similarity"]
    assert overall.observation == pytest.approx(channel(result, COMPOSITION).observation * (1 - form["value"] / (2 if with_table else 1)))
    assert evidence["basis"] == "composition_and_form" and evidence["used_form_categories"] == ("chair",)
    assert evidence["form_status"] == ("partial" if with_table else "computed")


def test_proven_category_difference_publishes_the_bound_when_composition_is_missing():
    """Count evidence still constrains the indicator when sizes are missing."""
    groups = (group("A", "a", "t"), group("B", "b"))
    members = {key: member(key, category, has_geometry=False)
               for key, category in (("a", "chair"), ("b", "chair"), ("t", "table"))}
    result = run(groups=groups, members=members, version="6")
    overall = channel(result, OVERALL)
    assert overall.observation is None and overall.status.value == "partial"
    assert overall.provenance["overall_similarity"]["upper_bound"] == .5
    assert overall.provenance["overall_similarity"]["basis"] == "category_count_bound"
    assert channel(result, FORM).status.value == "not_evaluated"


def test_default_and_labels_use_distinct_states():
    """A numerical baseline is usable while a labels-only run has no requested score."""
    members = {key: member(key, "chair") for key in "ab"}
    default = channel(run(members=members, version="6"), OVERALL)
    assert default.observation == 1 and default.provenance["overall_similarity"]["basis"] == "composition"
    assert default.provenance["overall_similarity"]["form_status"] == "not_evaluated"
    labels = channel(run(members=members, version="6", numeric_mode="labels"), OVERALL)
    assert labels.observation is None and labels.status.value == "not_evaluated"


def test_static_bound_label_stays_at_or_above_the_saved_bound():
    """Boundary rounding keeps the displayed inequality valid."""
    from scripts.design.group_level.form_scale_display_semantics import format_upper_bound

    assert format_upper_bound(1 / 3) == "0.334"
    assert format_upper_bound(.043) == "0.043"
    assert format_upper_bound(.043000000000000003) == "0.044"


def test_v6_readback_has_two_headline_scores_and_explicit_form_evidence(tmp_path):
    """The view receives the saved overall score and keeps pure shape in the details."""
    from scripts.design.group_level import view_group_form_scale_results as viewer

    groups = (group("A", "a", "t"), group("B", "b"))
    members = {key: member(key, category) for key, category in (("a", "chair"), ("b", "chair"), ("t", "table"))}
    result = run(groups=groups, members=members, version="6")
    inputs = {"raw_output.json": serialize_evidence_package_output(result["raw_output"]),
              "input_facts.json": {"groups": [g.to_dict() for g in groups]},
              "source_manifest.json": {"source_identity": SOURCE}, "report.json": {"calibration": "provisional"}}
    for name, item in inputs.items():
        (tmp_path / name).write_text(json.dumps(item), encoding="utf-8")
    pair = viewer.build_payload(tmp_path, tmp_path / "index.html")["pairs"][0]
    assert set(pair["scores"]) == {"overall", "composition"}
    assert pair["scores"]["overall"]["observation"] == pytest.approx(.5)
    assert pair["overall_details"]["basis"] == "category_counts"
    assert pair["form_evidence"]["status"] == "not_evaluated"
    # A saved point cannot also claim a bound that the views may present as evidence.
    raw = inputs["raw_output.json"]
    record = next(record for record in raw["outputs"] if record["channel"] == OVERALL)
    record["provenance"]["overall_similarity"]["upper_bound"] = .2
    (tmp_path / "raw_output.json").write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError, match="overall score evidence conflicts"):
        viewer.build_payload(tmp_path, tmp_path / "index.html")
