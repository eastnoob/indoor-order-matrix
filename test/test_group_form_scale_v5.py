"""Verify category gates and independently published Form + Scale scores."""

from dataclasses import replace
import json
from types import SimpleNamespace

import pytest

from .test_group_form_scale import group
from .test_group_form_scale_evidence_package import SOURCE, channel, run
from .test_group_form_scale_v4 import family_member
from features.field_core import serialize_evidence_package_output


def member(key, category, family=None, **geometry):
    """Attach a source-bound category separately from the qualified family."""
    item = family_member(key, family or category, **geometry)
    if category is None:
        return item
    return replace(item, provenance={**item.provenance, "form_scale_category": {
        "source_namespace": SOURCE["sha256"], "member_id": key, "category_id": category,
        "status": "qualified", "method": "fixture category", "source_refs": [key],
    }})


def test_count_proof_combines_competing_requirements_on_unknown_members():
    """Four confirmed categories cannot fit in two equal groups of three."""
    groups = (group("A", "a", "b", "u"), group("B", "c", "d", "v"))
    members = {key: member(key, category) for key, category in zip("abcd", ("chair", "table", "stool", "cabinet"))}
    result = run(groups=groups, members=members, version="5")
    evidence = channel(result, "composition_comparison").observation["category_composition"]
    assert evidence["conclusion"] == "different" and evidence["minimum_common_count"] == 4
    assert channel(result, "group_member_form_similarity").status.value == "not_evaluated"
    assert result["runtime"].get("geometry_preparations", 0) == 0


def test_unknown_category_requests_only_shared_types_and_publishes_original_coverage():
    """An unknown item adds no eligible edge and still counts in coverage."""
    groups = (group("A", "a", "b", "c"), group("B", "d", "e", "u"))
    members = {key: member(key, category) for key, category in zip("abcde", ("table", "chair", "chair", "table", "chair"))}
    result = run(groups=groups, members=members, version="5")
    form = channel(result, "group_member_form_difference")
    assert form.status.value == "partial" and form.observation is None
    detail = form.provenance["form"]
    assert detail["coverage"]["member_ids_a"] == ("a", "b", "c")
    assert detail["coverage"]["member_ids_b"] == ("d", "e")
    assert detail["coverage"]["original_member_count_a"] == detail["coverage"]["original_member_count_b"] == 3
    assert {row["category_id"] for row in detail["categories"] if row["status"] == "computed"} == {"chair", "table"}
    rows = channel(result, "member_form_scale_relations").observation["relations"]
    assert len(rows) == 9 and sum(row["cF"]["value"] is not None for row in rows) == 3
    assert all(row["category_relation"] == "same" for row in rows if row["cF"]["value"] is not None)
    assert channel(result, "group_composition_similarity").observation is None


def test_known_count_difference_still_has_independent_composition_score():
    """Matching chairs score while an unmatched table contributes no edge."""
    groups = (group("A", "a", "t"), group("B", "b"))
    members = {key: member(key, category) for key, category in (("a", "chair"), ("b", "chair"), ("t", "table"))}
    result = run(groups=groups, members=members, version="5", numeric_mode="full")
    assert channel(result, "group_composition_similarity").observation == pytest.approx(.5)
    assert channel(result, "group_member_form_similarity").status.value == "not_evaluated"
    assert result["runtime"].get("surface_integrations", 0) == 0


def with_extent_spec(item, variant):
    """Make an occurrence-owned qualification that explicitly covers extents."""
    fact = {**item.provenance["geometry_qualification"], "variant_qualified": True,
            "variant_ref": variant, "variant_covers_extents": True, "variant_evidence": "fixture specification"}
    return replace(item, variant_ref=variant, provenance={**item.provenance, "geometry_qualification": fact})


def test_unknown_extra_member_cannot_change_a_saturated_confirmed_composition():
    """A measured unit-weight same-family edge reaches both assignment bounds."""
    groups = (group("A", "a"), group("B", "b", "u"))
    members = {key: member(key, "chair") for key in "ab"}
    result = run(groups=groups, members=members, version="5")
    assert channel(result, "group_composition_similarity").observation == pytest.approx(.5)
    evidence = channel(result, "composition_comparison").observation["assignment"]
    assert evidence["unmatched_b"] == ("u",)
    assert channel(result, "group_member_form_similarity").status.value == "not_evaluated"
    members["b"] = member("b", "chair", family="other")
    unresolved = run(groups=groups, members=members, version="5")
    assert channel(unresolved, "group_composition_similarity").status.value == "not_available"


def test_extent_specification_is_bound_to_its_original_occurrence():
    """Copying extent evidence to another geometry-free occurrence cannot certify equality."""
    a, b = (with_extent_spec(member(key, "chair", has_geometry=False), "same") for key in "ab")
    certified = run(members={"a": a, "b": b}, version="5")
    assert channel(certified, "group_composition_similarity").observation == 1.
    copied = replace(b, provenance={**b.provenance, "geometry_qualification": a.provenance["geometry_qualification"]})
    result = run(members={"a": a, "b": copied}, version="5")
    assert channel(result, "group_composition_similarity").status.value == "not_available"


def test_same_pair_measured_extent_conflict_is_retained():
    """Measurements already required in this pair can contradict an equivalent spec."""
    policy = {"close": .03, "different": .15, "uncertainty": .002, "source": "arithmetic fixture"}
    groups = (group("A", "a", "b"), group("B", "c", "d"))
    members = {key: member(key, "chair", scale=scale) for key, scale in zip("abcd", (1., 1.5, 1.5, 1.))}
    for key in "ac":
        members[key] = with_extent_spec(members[key], "same")
    result = run(groups=groups, members=members, version="5", dimension_policy=policy)
    rows = channel(result, "member_form_scale_relations").observation["relations"]
    row = next(row for row in rows if (row["member_a"], row["member_b"]) == ("a", "c"))
    assert row["extent_conclusion"] == "conflict" and row["extent_weight"] is None
    assert row["rH"]["value"] == pytest.approx(1.5)


def test_size_policy_distinguishes_close_decisive_and_unavailable():
    """Only certified closeness can request shape for a category-complete pair."""
    policy = {"close": .03, "different": .15, "uncertainty": .002, "source": "arithmetic fixture"}
    groups = tuple(group(key.upper(), key) for key in "abcd")
    members = {key: member(key, "chair", scale=scale, has_geometry=key != "d")
               for key, scale in zip("abcd", (1., 1.01, 1.5, 1.))}
    result = run(groups=groups, members=members, version="5", dimension_policy=policy)
    shape = "group_member_form_similarity"
    assert channel(result, shape).status.value == "computed"
    assert channel(result, shape, '["A","C"]').status.value == "not_evaluated"
    assert channel(result, shape, '["A","D"]').status.value == "not_evaluated"
    assert channel(result, "group_composition_similarity").observation == pytest.approx(1 / 1.01)
    baseline = run(groups=groups, members=members, version="5")
    assert channel(baseline, shape).status.value == "not_evaluated"
    assert baseline["cache_key"] != result["cache_key"]


def test_ifc_category_requires_a_qualified_enum_or_source_mapping():
    """An IFC name or generic class cannot compete with a known category value."""
    from scripts.design.group_level import run_group_form_scale_ifc as runner

    observed = runner._native_category_facts(
        {"a": SimpleNamespace(PredefinedType="TABLE", ObjectType="chair", IsTypedBy=()),
         "b": SimpleNamespace(PredefinedType=None, ObjectType="chair", IsTypedBy=())},
        {"a": {"status": "missing", "source_refs": ["a"]},
         "b": {"status": "qualified", "family_id": "custom", "source_refs": ["b"]}},
        "revision", {"custom": "chair"})
    assert observed["a"]["category_id"] == "table"
    assert observed["b"]["category_id"] == "chair"
    without_mapping = runner._native_category_facts(
        {"b": SimpleNamespace(PredefinedType=None, ObjectType="chair", IsTypedBy=())}, {}, "other", {})
    assert without_mapping["b"]["category_id"] is None


def test_same_pair_dimension_publication_is_independent_of_other_selected_pairs():
    """A shared member measured by another pair cannot change a shape-only reading."""
    groups = (group("A", "a", "unknown"), group("B", "b", "t"), group("C", "c"))
    members = {key: member(key, "chair") for key in "abc"}
    members["t"] = member("t", "table")
    alone = run(groups=groups, members=members, version="5", pairs=[("A", "B")])
    wider = run(groups=groups, members=members, version="5")
    relation = "member_form_scale_relations"
    assert channel(alone, relation).observation == channel(wider, relation).observation


def test_another_admissible_same_family_pairing_can_leave_closeness_unresolved():
    """A close assignment and a different assignment do not prove closeness."""
    policy = {"close": .03, "different": .15, "uncertainty": .002, "source": "arithmetic fixture"}
    groups = (group("A", "a", "b"), group("B", "c", "d"))
    members = {key: member(key, "chair", scale=scale) for key, scale in zip("abcd", (1., 1.5, 1., 1.5))}
    result = run(groups=groups, members=members, version="5", dimension_policy=policy)
    evidence = channel(result, "composition_comparison").observation["assignment"]["categories"]["chair"]
    assert evidence["extent_conclusion"] == "unknown"
    assert channel(result, "group_member_form_similarity").status.value == "not_evaluated"
    assert channel(result, "group_composition_similarity").observation == pytest.approx(1.)


def test_partial_view_keeps_category_scores_and_original_member_denominators(tmp_path):
    """Read the partial channel as an empty scalar with separately visible scoped evidence."""
    from scripts.design.group_level import view_group_form_scale_results as viewer

    groups = (group("A", "a", "u"), group("B", "b", "c"))
    members = {key: member(key, category) for key, category in (("a", "chair"), ("b", "chair"), ("c", "table"))}
    result = run(groups=groups, members=members, version="5")
    inputs = {"raw_output.json": serialize_evidence_package_output(result["raw_output"]),
              "input_facts.json": {"groups": [g.to_dict() for g in groups]},
              "source_manifest.json": {"source_identity": SOURCE}, "report.json": {"calibration": "provisional"}}
    for name, item in inputs.items():
        (tmp_path / name).write_text(json.dumps(item), encoding="utf-8")
    pair = viewer.build_payload(tmp_path, tmp_path / "index.html")["pairs"][0]
    assert pair["scores"]["form"]["status"] == "partial"
    assert pair["scores"]["form"]["observation"] is None
    assert pair["form_details"]["categories"][0]["similarity"] == pytest.approx(1.)
    assert pair["form_details"]["coverage"]["original_member_count_b"] == 2
    raw = inputs["raw_output.json"]
    form_score = next(row for row in raw["outputs"] if row["channel"] == "group_member_form_similarity")
    form_score["scale"]["scale_id"] = viewer.SCORE_SCALES["4"]["group_member_form_similarity"]
    (tmp_path / "raw_output.json").write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError, match="malformed v5 score"):
        viewer.build_payload(tmp_path, tmp_path / "index.html")
