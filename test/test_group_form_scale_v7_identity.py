"""Regression tests for v7's occurrence-bound effective-variant identity."""

from dataclasses import replace

import pytest

from features import group_form_scale_v4 as v4
from features import group_form_scale_v7 as v7
from .test_group_form_scale import group
from .test_group_form_scale_evidence_package import SOURCE, channel, run
from .test_group_form_scale_v7 import _model


def _with_extent_variant(item, variant):
    """Bind an explicit extent-covering variant qualification to one source occurrence."""
    fact = {**item.provenance["geometry_qualification"], "variant_qualified": True,
            "variant_ref": variant, "variant_covers_extents": True,
            "variant_evidence": "fixture specification", "source_namespace": SOURCE["sha256"]}
    return replace(item, variant_ref=variant,
                   provenance={**item.provenance, "geometry_qualification": fact})


def _paired(result, target='["A","B"]'):
    """Read one published paired-furniture evidence record."""
    return channel(result, v7.PAIRED_CHANNEL, target).provenance["paired_furniture_similarity"]


def _relations(result, target='["A","B"]'):
    """Read the canonical member-pair rows for one published group pair."""
    return channel(result, "member_form_scale_relations", target).observation["relations"]


def test_same_nominal_model_with_different_effective_variants_requires_geometry():
    """A shared model label cannot turn distinct effective variants into a unit score."""
    groups = (group("A", "a"), group("B", "b"))
    members = {
        "a": _with_extent_variant(_model("a", "chair", "chair-model", scale=1), "variant:small"),
        "b": _with_extent_variant(_model("b", "chair", "chair-model", scale=2), "variant:large"),
    }

    result = run(groups=groups, members=members, version="7")

    details = _paired(result)
    assert channel(result, v7.PAIRED_CHANNEL).observation < 1.
    assert details["matches"][0]["basis"] == "extents_and_form"
    assert details["matches"][0]["extent_similarity"] == pytest.approx(.5)
    assert result["runtime"]["dimension_measurements"] == 2
    assert result["runtime"]["form_comparisons"] == 1


def test_same_qualified_effective_variant_can_fallback_when_geometry_is_unavailable():
    """Both occurrence-bound qualifications support equality when neither member has geometry."""
    groups = (group("A", "a"), group("B", "b"))
    members = {
        key: _with_extent_variant(_model(key, "chair", "chair-model", has_geometry=False), "variant:one")
        for key in ("a", "b")
    }

    result = run(groups=groups, members=members, version="7")

    details = _paired(result)
    assert channel(result, v7.PAIRED_CHANNEL).observation == 1.
    assert details["matches"][0]["basis"] == "qualified_effective_variant"
    assert result["runtime"].get("geometry_preparations", 0) == 0


def test_measured_extent_conflict_reduces_a_matching_effective_variant_score():
    """Measured dimensions still contribute v4's symmetric size weight on identity edges."""
    groups = (group("A", "a"), group("B", "b"))
    members = {
        key: _with_extent_variant(_model(key, "chair", "chair-model", scale=scale), "variant:one")
        for key, scale in (("a", 1), ("b", 2))
    }

    result = run(groups=groups, members=members, version="7")

    relation = _relations(result)[0]
    expected_extent = v4._size_weight(relation)
    match = _paired(result)["matches"][0]
    assert relation["extent_conclusion"] == "measured"
    assert expected_extent == pytest.approx(.5)
    assert match["extent_similarity"] == pytest.approx(expected_extent)
    assert match["value"] == pytest.approx(expected_extent * (1. - match["form_distance"]))
    assert result["runtime"]["dimension_measurements"] == 2
    assert result["runtime"]["form_comparisons"] == 1
    assert channel(result, v7.PAIRED_CHANNEL).observation < 1.


def test_nominal_model_assignment_priority_survives_effective_variant_scoring():
    """Geometry cannot replace a maximum nominal-model assignment with a better-looking edge."""
    groups = (group("A", "a1", "a2"), group("B", "b1", "b2"))
    members = {
        "a1": _with_extent_variant(_model("a1", "chair", "model-M", scale=1), "variant:a"),
        "a2": _with_extent_variant(_model("a2", "chair", "model-N", scale=8), "variant:a"),
        "b1": _with_extent_variant(_model("b1", "chair", "model-M", scale=8), "variant:b"),
        "b2": _with_extent_variant(_model("b2", "chair", "model-Z", scale=1), "variant:b"),
    }

    result = run(groups=groups, members=members, version="7")

    selected = {(row["member_a"], row["member_b"]) for row in _paired(result)["matches"]}
    relations = {(row["member_a"], row["member_b"]): row for row in _relations(result)}
    assert selected == {("a1", "b1"), ("a2", "b2")}
    assert not relations[("a1", "b2")]["paired_eligible"]
    assert not relations[("a2", "b1")]["paired_eligible"]


def test_exact_score_does_not_claim_a_unique_member_assignment_when_edges_tie():
    """An exact scalar can retain candidate rows when several member matchings are equal."""
    groups = (group("A", "a1", "a2"), group("B", "b1", "b2"))
    members = {
        key: _with_extent_variant(_model(key, "chair", "model-M", has_geometry=False), "variant:one")
        for key in ("a1", "a2", "b1", "b2")
    }

    result = run(groups=groups, members=members, version="7")

    details = _paired(result)
    assert channel(result, v7.PAIRED_CHANNEL).observation == 1.
    assert details["score_confirmed"] is True
    assert details["assignment_unique"] is False
    assert details["matches_confirmed"] is False
    assert details["unmatched_a"] is None and details["unmatched_b"] is None
    assert details["most_different"] is None


@pytest.mark.parametrize("invalid_kind", ["missing", "mismatched", "copied", "missing_namespace", "wrong_namespace"])
def test_nominal_identity_without_valid_occurrence_qualification_cannot_fallback(invalid_kind):
    """Missing, stale, or copied variant evidence cannot certify a geometry-free pair."""
    groups = (group("A", "a"), group("B", "b"))
    a = _with_extent_variant(_model("a", "chair", "chair-model", has_geometry=False), "variant:one")
    b = _with_extent_variant(_model("b", "chair", "chair-model", has_geometry=False), "variant:one")
    if invalid_kind == "missing":
        b = _model("b", "chair", "chair-model", has_geometry=False)
    elif invalid_kind == "mismatched":
        # Keep the declared variant internally consistent so input validation reaches
        # v7's stricter occurrence-binding check instead of rejecting the fixture.
        fact = {**b.provenance["geometry_qualification"], "original_member_id": "a"}
        b = replace(b, provenance={**b.provenance, "geometry_qualification": fact})
    elif invalid_kind == "missing_namespace":
        fact = {key: value for key, value in b.provenance["geometry_qualification"].items()
                if key != "source_namespace"}
        b = replace(b, provenance={**b.provenance, "geometry_qualification": fact})
    elif invalid_kind == "wrong_namespace":
        fact = {**b.provenance["geometry_qualification"], "source_namespace": "wrong-source"}
        b = replace(b, provenance={**b.provenance, "geometry_qualification": fact})
    else:
        b = replace(b, provenance={**b.provenance,
                                   "geometry_qualification": a.provenance["geometry_qualification"]})

    result = run(groups=groups, members={"a": a, "b": b}, version="7")

    details = _paired(result)
    assert channel(result, v7.PAIRED_CHANNEL).observation is None
    assert details["state"] == "bounded"
    assert details["matches"][0]["value"] is None
    assert details["matches"][0]["basis"] == "geometry_bound"


def test_other_pair_preparation_does_not_change_pair_local_eligibility_or_reading():
    """Preparing a shared member for A-C cannot admit A's model-priority-excluded A-B edge."""
    groups = (group("A", "a", "ax"), group("B", "b"), group("C", "c"))
    members = {
        "a": _with_extent_variant(_model("a", "chair", "model-M", scale=2), "variant:one"),
        "ax": _with_extent_variant(_model("ax", "chair", "model-N", scale=1), "variant:one"),
        "b": _with_extent_variant(_model("b", "chair", "model-N", scale=1), "variant:one"),
        "c": _with_extent_variant(_model("c", "chair", "model-Z", scale=3), "variant:one"),
    }
    alone = run(groups=groups, members=members, pairs=[("A", "B")], version="7")
    wider = run(groups=groups, members=members, pairs=[("A", "B"), ("A", "C")], version="7")

    alone_ab = _paired(alone)
    wider_ab = _paired(wider)
    alone_edge = next(row for row in _relations(alone) if (row["member_a"], row["member_b"]) == ("a", "b"))
    wider_edge = next(row for row in _relations(wider) if (row["member_a"], row["member_b"]) == ("a", "b"))
    assert alone_ab == wider_ab
    assert alone_edge["paired_eligible"] is False
    assert wider_edge["paired_eligible"] is False
    assert alone_edge["paired_similarity"] == wider_edge["paired_similarity"] is None
    assert wider["runtime"]["geometry_preparations"] > alone["runtime"]["geometry_preparations"]
