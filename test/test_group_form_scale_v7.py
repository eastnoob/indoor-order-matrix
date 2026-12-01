"""Check that category counts and matched furniture answer different questions."""

from dataclasses import replace
from itertools import product
import json

import pytest

from features import group_form_scale_v7 as v7
from features.field_core import serialize_evidence_package_output

from .test_group_form_scale import geometry, group
from .test_group_form_scale_evidence_package import SOURCE, channel, run
from .test_group_form_scale_v5 import member


def _model(key, category, label, **options):
    """Supply occurrence-bound model evidence whose source references include the type link."""
    item = member(key, category, family=label, **options)
    fact = {**item.provenance["form_scale_family"], "nominal_model_id": label,
            "type_ref": f"type:{label}", "source_refs": [key, f"type:{label}"]}
    return replace(item, type_ref=f"type:{label}", provenance={**item.provenance, "form_scale_family": fact})


def _table(key, supports):
    """Build real-sized table controls sharing their top, outside extents and floor."""
    parts = [((0, 0, .70), (2.40, 1.20, .75)), *supports]
    vertices, faces = [], []
    box_faces = ((0, 1, 3), (0, 3, 2), (4, 7, 5), (4, 6, 7),
                 (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6),
                 (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3))
    for lo, hi in parts:
        offset = len(vertices)
        vertices.extend(product(*zip(lo, hi)))
        faces.extend(tuple(offset + index for index in face) for face in box_faces)
    item = _model(key, "table", key)
    return replace(item, meshes=geometry(key, vertices=vertices, triangles=faces).meshes)


def _qualified_model(key, category, label, variant="variant:fixture"):
    """Build a geometry-free model fixture with explicit occurrence-bound variant evidence."""
    item = _model(key, category, label, has_geometry=False)
    fact = {**item.provenance["geometry_qualification"],
            "source_namespace": SOURCE["sha256"],
            "original_member_id": key,
            "variant_qualified": True,
            "variant_ref": variant,
            "variant_covers_extents": True,
            "variant_evidence": "fixture specification"}
    return replace(item, variant_ref=variant,
                   provenance={**item.provenance, "geometry_qualification": fact})


def _details(result, target='["A","B"]'):
    """Return the evidence bound to a published paired-furniture channel."""
    return channel(result, v7.PAIRED_CHANNEL, target).provenance["paired_furniture_similarity"]


def test_counts_penalize_extras_and_wrong_categories_but_paired_score_keeps_its_scope(tmp_path):
    """The two measures separate missing and incompatible extras from a replacement."""
    groups = (group("A", "t", "c", "d"), group("B", "u", "e"), group("C", "v", "f", "s"))
    members = {key: _qualified_model(key, category, category)
               for key, category in zip("tcduevfs", ("table", "chair", "chair", "table", "chair", "table", "chair", "stool"))}
    args = dict(groups=groups, members=members, cache_path=tmp_path / "raw.json")
    old = run(**args, version="6")
    result = run(**args, version="7")
    warm = run(**args, version="7")
    assert old["cache_key"] != result["cache_key"] and not result["cache_hit"] and warm["cache_hit"]
    assert warm["raw_output"] == result["raw_output"]
    assert channel(result, v7.CATEGORY_CHANNEL).observation == pytest.approx(2 / 3)
    assert channel(result, v7.CATEGORY_CHANNEL, '["A","C"]').observation == .5
    assert channel(result, v7.PAIRED_CHANNEL).observation == 1.
    details = _details(result)
    assert (details["pair_count"], details["coverage_a"], details["coverage_b"]) == (2, 2 / 3, 1.)
    assert details["score_confirmed"] and not details["assignment_unique"]
    assert not details["matches_confirmed"]
    assert details["unmatched_a"] is None and details["unmatched_b"] is None
    assert result["runtime"].get("geometry_preparations", 0) == 0


def test_equal_extent_real_size_tables_still_have_distinct_matched_scores():
    """A geometry comparison can discriminate different supports within one category."""
    def legs(width):
        """Place four legs inside the shared tabletop envelope."""
        return [((x, y, 0), (x + width, y + width, .70))
                for x, y in product((.12, 2.16), (.12, .96))]

    pedestals = [((x, .25, 0), (x + .28, .95, .70)) for x in (.45, 1.67)]
    groups = tuple(group(key.upper(), key) for key in "abc")
    members = {"a": _table("a", legs(.09)), "b": _table("b", legs(.105)), "c": _table("c", pedestals)}
    result = run(groups=groups, members=members, version="7")
    near, far = _details(result), _details(result, '["A","C"]')
    assert near["value"] > far["value"] and near["value"] < 1.
    for key, details in (("B", near), ("C", far)):
        target = json.dumps(["A", key], separators=(",", ":"))
        assert channel(result, v7.CATEGORY_CHANNEL, target).observation == 1.
        assert details["most_different"]["extent_similarity"] == pytest.approx(1.)
        assert details["value"] == pytest.approx(1. - details["most_different"]["form_distance"])


def test_generic_family_and_missing_evidence_never_supply_a_point():
    """An unresolved eligible edge stays in the paired denominator and can change assignment."""
    groups = (group("A", "a", "t"), group("B", "b", "u"))
    members = {"a": member("a", "chair", has_geometry=False), "b": member("b", "chair", has_geometry=False),
               "t": _model("t", "table", "table", has_geometry=False),
               "u": _model("u", "table", "table", has_geometry=False)}
    result = run(groups=groups, members=members, version="7")
    assert channel(result, v7.CATEGORY_CHANNEL).observation == 1.
    assert channel(result, v7.PAIRED_CHANNEL).observation is None
    details = _details(result)
    assert details["state"] == "bounded" and details["pair_count"] == 2
    assert (details["lower_bound"], details["upper_bound"]) == (0., 1.)
    assert not details["matches_confirmed"] and details["most_different"] is None


def test_unknown_category_keeps_known_pair_evidence_and_zero_overlap_is_not_applicable():
    """Distinguish unknown overlap from proven no overlap without cross-category geometry."""
    groups = (group("A", "a", "x"), group("B", "b"), group("C", "c"))
    members = {"a": _model("a", "chair", "model-a"), "b": _model("b", "chair", "model-b"),
               "c": _model("c", "table", "model-c"), "x": member("x", None)}
    unknown = run(groups=groups, members=members, pairs=[("A", "B")], version="7")
    assert channel(unknown, v7.CATEGORY_CHANNEL).observation is None
    details = _details(unknown)
    assert details["state"] == "category_unresolved" and details["pair_count"] is None
    assert details["known_pair_count"] == 1 and details["matches"][0]["basis"] == "extents_and_form"

    zero = run(groups=groups, members=members, pairs=[("B", "C")], version="7")
    target = '["B","C"]'
    assert channel(zero, v7.CATEGORY_CHANNEL, target).observation == 0.
    assert channel(zero, v7.PAIRED_CHANNEL, target).observation is None
    assert _details(zero, target)["state"] == "not_applicable"
    assert zero["runtime"].get("geometry_preparations", 0) == 0


def test_result_reader_keeps_both_saved_readings_and_applicability(tmp_path):
    """The reader can present the composition headline and open the saved pair evidence."""
    from scripts.design.group_level import view_group_form_scale_results as viewer

    groups = (group("A", "a"), group("B", "b"))
    members = {"a": _model("a", "chair", "chair"), "b": _model("b", "table", "table")}
    result = run(groups=groups, members=members, version="7")
    inputs = {"raw_output.json": serialize_evidence_package_output(result["raw_output"]),
              "input_facts.json": {"groups": [g.to_dict() for g in groups]},
              "source_manifest.json": {"source_identity": SOURCE}, "report.json": {"calibration": "provisional"}}
    for name, payload in inputs.items():
        (tmp_path / name).write_text(json.dumps(payload), encoding="utf-8")
    pair = viewer.build_payload(tmp_path, tmp_path / "index.html")["pairs"][0]
    assert pair["scores"]["composition"]["observation"] == 0.
    assert pair["scores"]["paired"]["observation"] is None
    assert pair["paired_details"]["state"] == "not_applicable"
