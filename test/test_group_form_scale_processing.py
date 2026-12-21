"""Check both repetition fields against actual Form + Scale publications."""

from dataclasses import replace

import pytest

from features import group_form_scale_evidence_package as package
from features import group_form_scale_v7 as v7
from features.field_core import FieldResultStatus as Status
from features.group_form_scale_processing import build_group_form_scale_repetition_processor

from .test_group_form_scale import group
from .test_group_form_scale_evidence_package import PLANE, channel, run
from .test_group_form_scale_v5 import member
from .test_group_form_scale_v7 import _model, _qualified_model


CATEGORY = "category_count_repetition"
WHOLE = "whole_group_form_scale_repetition"


def _run(groups, members, **options):
    """Enable the new processor on the small qualified arithmetic fixtures."""
    return run(groups=groups, members=members, version="7",
               output_processor=build_group_form_scale_repetition_processor(), **options)


def _fields(result):
    """Look up one reading per original group and channel in the processed port."""
    output = result["processed_output"]
    assert output.error_code is None, output.explanation
    return {(row.target["identity"], row.channel): row for row in output.outputs}


@pytest.mark.parametrize("peers, expected", [
    ("B", (.2, .2)), ("C", (1., 1.)), ("D", (1., .4)), ("BD", (.6, .3)),
])
def test_table_and_chairs_count_coverage_once(peers, expected):
    """Distinguish an empty table, an identical set and a scaled complete set."""
    groups, members = [], {}
    for key in "A" + peers:
        ids = [key + str(i) for i in range(1 if key == "B" else 5)]
        groups.append(group(key, *ids))
        for index, item in enumerate(ids):
            category = "chair" if index else "table"
            # Uniform scaling leaves shape intact and gives a measured P of 0.4 for D.
            members[item] = _model(item, category, category, scale=.4 if key == "D" else 1.)
    result = _run(groups, members)
    fields = _fields(result)
    assert set(fields) == {(g.id, name) for g in groups for name in (CATEGORY, WHOLE)}
    for key in peers:
        pair = f'["A","{key}"]'
        assert channel(result, v7.CATEGORY_CHANNEL, pair).observation == (.2 if key == "B" else 1.)
        assert channel(result, v7.PAIRED_CHANNEL, pair).observation == pytest.approx(.4 if key == "D" else 1.)
    for name, value in zip((CATEGORY, WHOLE), expected):
        row = fields["A", name]
        assert row.target == channel(result, "group_description", "A").target
        assert row.observation == pytest.approx(value) and row.status is Status.COMPUTED
        assert row.scale.value_range == (0., 1.) and row.scale.units == "dimensionless"
        assert row.provenance["denominator"] == len(peers)
        assert all(ref.output_identity == result["raw_output"].output_identity for ref in row.derived_from)
    if "C" in peers:
        assert fields["A", WHOLE].provenance["pairs"][0]["assignment_unique"] is False


def test_no_common_category_uses_only_j_as_numeric_proof():
    """An unavailable P remains inspectable without becoming a numeric dependency."""
    result = _run((group("A", "a"), group("B", "b")),
                  {"a": member("a", "table"), "b": member("b", "chair")})
    paired = channel(result, v7.PAIRED_CHANNEL)
    assert paired.observation is None
    for row in _fields(result).values():
        assert row.status is Status.COMPUTED and row.observation == 0
        assert [ref.channel for ref in row.derived_from] == [v7.CATEGORY_CHANNEL]
        if row.channel == WHOLE:
            detail, = row.provenance["pairs"]
            assert detail["paired_state"] == "not_applicable"
            assert detail["paired_reason"] == paired.explanation
            assert detail["paired_locator"] == {"target_identity": paired.target["identity"],
                                                "channel": v7.PAIRED_CHANNEL}


@pytest.mark.parametrize("mode, bounds", [("auto", (1/3, 2/3)), ("labels", (0., 2/3))])
def test_missing_geometry_preserves_j_and_weights_p_bounds_once(mode, bounds):
    """One measured edge out of two and one extra item narrow different factors."""
    groups = group("A", "a", "c", "s"), group("B", "b", "d")
    members = {"a": member("a", "table"), "b": member("b", "table"),
               "c": member("c", "chair", has_geometry=False), "d": member("d", "chair"),
               "s": member("s", "stool")}
    result = _run(groups, members, numeric_mode=mode)
    fields = _fields(result)
    for key in "AB":
        category, whole = fields[key, CATEGORY], fields[key, WHOLE]
        assert category.observation == pytest.approx(2/3) and category.status is Status.COMPUTED
        assert whole.observation is None and whole.status is Status.PARTIAL
        assert (whole.provenance["lower_bound"], whole.provenance["upper_bound"]) == pytest.approx(bounds)
        assert {ref.channel for ref in whole.derived_from} == {v7.CATEGORY_CHANNEL, v7.PAIRED_CHANNEL}


def test_unknown_category_keeps_full_denominator_and_shared_member_dependency():
    """A known shared entity is not an independent copy, and an unknown peer still counts."""
    groups = group("A", "t"), group("B", "t"), group("C", "x")
    result = _run(groups, {"t": _qualified_model("t", "table", "oak"), "x": member("x", None)})
    fields = _fields(result)
    for name in (CATEGORY, WHOLE):
        for key in "ABC":
            row = fields[key, name]
            assert row.observation is None and row.status is Status.PARTIAL
            info = row.provenance
            assert info["denominator"] == 2 and info["upper_bound"] == 1.
            assert info["lower_bound"] == (0. if key == "C" else .5)
            assert info["coverage"]["observed_pairs"] == (0 if key == "C" else 1)
        shared, missing = fields["A", name].provenance["pairs"]
        assert shared["peer_id"] == "B" and shared["shared_member_ids"] == ("t",)
        assert "independent" in shared["limitation"]
        assert missing["peer_id"] == "C" and missing["category_reason"]


def test_invalid_empty_union_is_local_and_distinct_from_unknown_or_zero():
    """Do not impute a score for two empty groups or suppress unrelated known zeros."""
    fields = _fields(_run((group("A"), group("B"), group("C", "c")), {"c": member("c", "chair")}))
    for name in (CATEGORY, WHOLE):
        for key in "AB":
            row = fields[key, name]
            assert row.observation is None and row.provenance["invalid_pairs"] == ('["A","B"]',)
            assert row.provenance["denominator"] == 2
        assert fields["C", name].observation == 0.


def test_lone_group_uses_its_own_description_without_a_fictitious_peer():
    """A one-group scene has a well-defined roster and no mean."""
    for row in _fields(_run((group("A", "a"),), {})).values():
        assert row.observation is None and row.status is Status.NOT_AVAILABLE
        assert row.provenance["denominator"] == 0
        assert [(ref.target_identity, ref.channel) for ref in row.derived_from] == [("A", "group_description")]


def test_complete_roster_and_endpoint_order_determine_both_fields():
    """An intentionally selected subset cannot silently shrink the comparison universe."""
    groups = tuple(group(key, key.lower()) for key in "ABC")
    members = {key: _qualified_model(key, kind, kind) for key, kind in zip("abc", ("desk", "desk", "bed"))}
    result = _run(groups, members)
    fields = _fields(result)
    reordered = _run(groups[::-1], members, pairs=[("C", "A"), ("B", "A"), ("C", "B")])
    assert _fields(reordered) == fields
    assert fields["B", WHOLE].observation == .5
    assert fields["C", WHOLE].observation == 0.
    assert {ref.target_identity for ref in fields["B", WHOLE].derived_from} == {'["A","B"]', '["B","C"]'}
    subset = _run(groups, members, pairs=[("B", "A")])["processed_output"]
    assert subset.error_code == "OUTPUT_PROCESSING_FAILED" and not subset.outputs


@pytest.mark.parametrize("damage", [
    "missing_group", "missing_p", "duplicate", "foreign", "self", "wrong_source", "wrong_members", "mixed_plane",
])
def test_inconsistent_publications_do_not_leave_partial_fields(damage):
    """A valid raw channel address alone cannot prove a complete and correctly linked roster."""
    groups = tuple(group(key, key.lower()) for key in "ABC")
    raw = run(groups=groups, members={}, version="7")["raw_output"]
    rows = list(raw.outputs)
    if damage == "mixed_plane":
        # An explicit package plane takes precedence during context resolution. The
        # actual source queries must still agree before the peers can be pooled.
        source, *rest = raw.source_envelopes
        plane = replace(PLANE, origin=(1., 0., 0.)).to_dict()
        changed = replace(source, query=replace(source.query, plane=plane))
        raw = replace(raw, source_envelopes=(changed, *rest))
    elif damage == "wrong_members":
        index = next(i for i, row in enumerate(rows) if row.channel == "group_description")
        row = rows[index]
        rows[index] = replace(row, observation={**row.observation, "member_ids": ["foreign"]})
    elif damage in ("missing_group", "missing_p"):
        name = "group_description" if damage == "missing_group" else v7.PAIRED_CHANNEL
        rows.remove(next(row for row in rows if row.channel == name))
    else:
        # Keep each raw address unique so the processor has to inspect the actual endpoint binding.
        name = v7.PAIRED_CHANNEL if damage == "wrong_source" else "composition_comparison"
        index = next(i for i, row in enumerate(rows) if row.channel == name)
        row = rows[index]
        if damage == "wrong_source":
            other = next(item for item in rows[index + 1:] if item.channel == name)
            rows[index] = replace(row, derived_from=other.derived_from)
        else:
            peer = {"duplicate": "C", "foreign": "Z", "self": "A"}[damage]
            rows[index] = replace(row, observation={**row.observation, "group_b": peer})
    processor = build_group_form_scale_repetition_processor()
    entry = package.build_group_form_scale_evidence_package(output_processor=processor, version="7")
    result = entry.process_output(replace(raw, outputs=tuple(rows)), package_freshness="fresh",
                                  package_planes=(PLANE,))
    assert result.error_code == "OUTPUT_PROCESSING_FAILED" and result.outputs == ()


def test_current_owner_reuses_partial_publication_without_matching(tmp_path, monkeypatch):
    """Exercise current scope, raw and processed cache hits and a recipe-only change."""
    # Use the same package-qualified feature types as the confirmed capture adapter.
    from ..features import group_form_scale_evidence_package as current
    from ..features.field_core import FieldQuery
    from ..features.group_form_scale import FormScaleRecipe
    from ..features.group_form_scale_processing import build_group_form_scale_repetition_processor as build
    from .test_bonsai_confirmed_scope_owner import _owner, capture

    data = capture("space", "wall", "furniture", "furniture").to_dict()
    data["identity"].update(authored_groups=[], external_dependencies={"linked_ifc": "a" * 64})
    for row in data["records"][2:]:
        key = row["id"]
        data["identity"]["authored_groups"].append({
            "id": "group-" + key, "source_id": "group-" + row["global_id"],
            "member_refs": [key], "group_role": "furniture_group", "provenance": {}})
        row["properties"]["form_scale_category"] = {
            "source_namespace": "a" * 64, "member_id": key, "category_id": "chair",
            "status": "qualified", "method": "fixture category", "source_refs": [key]}
    owner, observed, _ = _owner(data)
    options = dict(current_owner=owner, up=(0., 0., 1.), cache_path=tmp_path / "raw.json",
                   query=FieldQuery(frame="world", plane=observed[0].context.analysis_plane.to_dict()),
                   recipe=FormScaleRecipe(4, 1, 0, 1e-8, 1e-8, 100, 1e-8, 1e-8),
                   parameter_sources={spec.name: "test:explicit" for spec in current.PARAMETER_SCHEMA.specs})
    processor = build()
    assert (processor.function_id, processor.version) == ("group_form_scale_repetition", "group-form-scale-repetition/1")
    old = current.run_group_form_scale_package(**options, version="6", output_processor=processor)
    assert old["processed_output"].error_code == "OUTPUT_PROCESSING_FAILED" and not old["processed_output"].outputs
    cold = current.run_group_form_scale_package(**options, version="7")
    assert cold["model_currentness"] == "current" and cold["processed_output"] is None and not cold["cache_hit"]

    def forbidden(*args, **kwargs):
        """Fail on any repeated solve, evaluation or cached callback."""
        pytest.fail("recomputed cached evidence")

    monkeypatch.setattr(current.v7, "calculate_group_form_scale_v7", forbidden)
    monkeypatch.setattr(current.v5, "_solve", forbidden)
    first = current.run_group_form_scale_package(**options, version="7", output_processor=processor)
    assert first["cache_hit"] and not first["processed_cache_hit"] and first["raw_output"] == cold["raw_output"]
    fields = _fields(first)
    assert len(fields) == 4
    for (_, name), row in fields.items():
        if name == CATEGORY:
            assert row.observation == 1.
        else:
            assert row.observation is None and row.status.value == "partial"
            assert (row.provenance["lower_bound"], row.provenance["upper_bound"]) == (0., 1.)
    cached_only = replace(processor, function=forbidden)
    warm = current.run_group_form_scale_package(**options, version="7", output_processor=cached_only)
    assert warm["cache_hit"] and warm["processed_cache_hit"] and warm["processed_output"] == first["processed_output"]
    changed = current.run_group_form_scale_package(**options, version="7",
                                                   output_processor=replace(processor, version="next"))
    assert changed["cache_hit"] and not changed["processed_cache_hit"] and _fields(changed) == fields
    entry = current.build_group_form_scale_evidence_package(version="7", output_processor=cached_only)
    stale = entry.process_output(cold["raw_output"], package_freshness="stale")
    assert stale.error_code == "OUTPUT_SOURCE_NOT_FRESH" and not stale.outputs
