"""Check the original-group field using only the independent centroid publication."""

from dataclasses import replace
from itertools import combinations

import pytest

from features import group_distance_output_ports as ports
from features import group_distance_processing as processing
from features.field_core import FieldResultStatus as Status
from features.group_distance import GroupProjection
from features.group_distance_evidence_package import build_group_distance_evidence_package
from features.group_distance_processing import build_group_mean_distance_processor
from .test_evidence_package_output import _package_context
from .test_group_distance_output_ports import _bundle, _parameters


def _centroid_bundle(*centres, shared=False):
    """Place unit-square group projections around known centroids."""
    groups = []
    for group, (x, y) in zip("abcdef", centres):
        ring = tuple((x + dx, y + dy) for dx, dy in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)))
        members = ("member:" + group,)
        if shared and group in ("a", "b"):
            members += ("shared-member",)
        groups.append(GroupProjection(group, ({"exterior": ring},), members))
    return replace(_bundle(), groups=tuple(reversed(groups)))


def _raw(*centres, shared=False):
    """Publish actual Euclidean pairs for the known centroid fixture."""
    bundle = _centroid_bundle(*centres, shared=shared)
    return ports.evaluate_euclidean_port_from_retained_facts(
        bundle, parameters=_parameters(bundle), analysis_context=_package_context()).raw_view


def _process(raw, freshness="fresh"):
    """Use the package's freshness, receipt and raw lineage checks."""
    package = build_group_distance_evidence_package(output_processor=build_group_mean_distance_processor())
    return package.process_output(raw, package_freshness=freshness, analysis_context=_package_context())


def _groups(raw):
    """Read original target identities only from successful processed output."""
    result = _process(raw)
    assert result.error_code is None, result.explanation
    assert result.processor_id == "group_mean_euclidean_distance"
    assert result.processor_version == "group-mean-euclidean-distance/1"
    assert {row.channel for row in result.outputs} == {"mean_euclidean_distance_m"}
    return {row.target["identity"]: row for row in result.outputs}


def test_triangle_means_are_incident_only_and_independent_of_pair_order():
    """The 3-4-5 triangle distinguishes the three means and all three source sets."""
    raw = _raw((0, 0), (3, 0), (0, 4))
    groups = _groups(raw)
    assert {group: item.observation for group, item in groups.items()} == {"a": 3.5, "b": 4, "c": 4.5}
    for group, item in groups.items():
        assert item.target == {"kind": "furniture_group", "id": group, "identity": group}
        assert item.status is Status.COMPUTED and item.scale.units == "m"
        assert item.provenance["denominator"] == item.provenance["observed_count"] == 2
        assert {ref.target_identity for ref in item.derived_from} == {
            pair.target["identity"] for pair in raw.outputs if group in pair.observation["group_ids"]}
        assert all(ref.channel == "euclidean_distance" and ref.output_identity == raw.output_identity
                   for ref in item.derived_from)
    # Reversing endpoints and removing redundant nested geometry cannot change a mean.
    flipped = tuple(replace(row, observation={
        "group_ids": row.observation["group_ids"][::-1], "value": row.observation["value"],
        "units": "m", "raw_status": "computed"}) for row in reversed(raw.outputs))
    assert _groups(replace(raw, outputs=flipped)) == groups


def test_every_peer_counts_and_coincident_groups_are_distinct():
    """Keep the far peers and count real zero distances as measurements."""
    groups = _groups(_raw((0, 0), (1, 0), (11, 0), (-11, 0), (0, 11), (0, -11)))
    assert groups["a"].observation == 9 and groups["a"].provenance["denominator"] == 5
    coincident = _groups(_raw((0, 0), (0, 0)))
    assert [row.observation for row in coincident.values()] == [0, 0]


def test_shared_original_preserves_groups_and_discloses_dependence():
    """A common source member never merges its two registered groups."""
    groups = _groups(_raw((0, 0), (3, 0), (0, 4), shared=True))
    assert groups["a"].observation == 3.5 and groups["b"].observation == 4
    for group in ("a", "b"):
        assert groups[group].provenance["shared_member_ids"] == ("shared-member",)
        assert "not independent" in groups[group].explanation
    assert groups["c"].provenance["shared_member_ids"] == ()


def test_unavailable_pair_affects_only_its_endpoints():
    """A null measurement keeps its two raw references and both full denominators."""
    raw = _raw((0, 0), (3, 0), (0, 4))
    changed = tuple(replace(row, status=Status.NOT_AVAILABLE, explanation="Missing centroid.",
        observation={**row.observation, "value": None, "raw_status": "not_available"})
        if row.observation["group_ids"] == ("a", "b") else row for row in raw.outputs)
    groups = _groups(replace(raw, outputs=changed))
    assert groups["c"].observation == 4.5
    for group in ("a", "b"):
        row = groups[group]
        assert row.observation is None and row.status is Status.PARTIAL
        assert row.provenance["denominator"] == len(row.derived_from) == 2
        assert row.provenance["observed_count"] == 1


@pytest.mark.parametrize("fault", ["omitted", "duplicate", "foreign", "self", "wrong-pair", "registration",
                                   "plane", "query-plane", "units", "scale", "status", "negative", "boolean"])
def test_invalid_raw_evidence_fails_without_partial_publication(fault):
    """A damaged scope or malformed reading cannot define a smaller valid field."""
    raw = _raw((0, 0), (3, 0), (0, 4))
    first, second, last = raw.outputs
    change = {
        "duplicate": {"group_ids": second.observation["group_ids"]}, "foreign": {"group_ids": ("a", "x")},
        "self": {"group_ids": ("a", "a")}, "units": {"units": "cm"}, "status": {"raw_status": "invalid"},
        "negative": {"value": -1}, "boolean": {"value": True},
    }
    if fault in change:
        first = replace(first, observation={**first.observation, **change[fault]})
    elif fault == "wrong-pair":
        first, second = replace(first, observation=second.observation), replace(second, observation=first.observation)
    elif fault == "registration":
        registration = {**first.provenance["geometry_registration"], "members": {"a": (), "b": ()}}
        first = replace(first, provenance={**first.provenance, "geometry_registration": registration})
    elif fault == "plane":
        first = replace(first, provenance={**first.provenance, "analysis_plane": {"identity": "other"}})
    elif fault == "query-plane":
        source, *others = raw.source_envelopes
        query = replace(source.query, plane={"identity": "other"})
        raw = replace(raw, source_envelopes=(replace(source, query=query), *others))
    elif fault == "scale":
        first = replace(first, scale=replace(first.scale, units="cm"))
    rows = (first, second) if fault == "omitted" else (first, second, last)
    result = _process(replace(raw, outputs=rows))
    assert result.error_code == "OUTPUT_PROCESSING_FAILED" and result.outputs == ()


def test_stale_distance_has_no_usable_output():
    """A cached raw identity still needs a fresh package declaration."""
    result = _process(_raw((0, 0), (1, 0)), freshness="stale")
    assert result.error_code == "OUTPUT_SOURCE_NOT_FRESH" and result.outputs == ()


def _synthetic_path_raw(readings):
    """Build a typed Distance path publication around declared metre readings."""
    groups = []
    for group, (x, y) in zip("abc", ((0, 0), (3, 0), (0, 4)), strict=True):
        ring = tuple((x + dx, y + dy) for dx, dy in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)))
        groups.append(GroupProjection(group, ({"exterior": ring},), ("member:" + group,)))
    bundle = replace(_bundle(), groups=tuple(groups))
    parameters = _parameters(bundle)
    contract = ports.distance_port_contracts(bundle, parameters=parameters)["path_distance"]
    registration = ports.geometry_registration(bundle)
    members = registration["members"]
    rows = []
    for group_ids, (raw_status, value) in zip(combinations(sorted(members), 2), readings, strict=True):
        reason = "" if raw_status == "computed" else f"synthetic {raw_status} route evidence"
        rows.append({
            "group_ids": group_ids,
            "centroid_free_space_hybrid": {
                "status": raw_status, "value": value, "units": "m", "reason": reason,
            },
            "geometry_audit": {
                group: {"status": "computed", "source_refs": members[group]} for group in group_ids
            },
            "lineage": {"group_source_refs": {group: members[group] for group in group_ids}},
        })
    return ports._selected_publication(bundle, parameters, contract, tuple(rows)).raw_view


def test_path_mean_processor_averages_every_registered_peer():
    """A complete route-distance triangle yields one metre-valued mean per group."""
    factory = getattr(processing, "build_group_mean_path_distance_processor", None)
    assert callable(factory), "Distance needs an explicit path-mean processor"
    raw = _synthetic_path_raw((("computed", 3.0), ("computed", 4.0), ("computed", 5.0)))
    package = build_group_distance_evidence_package(output_processor=factory())
    result = package.process_output(raw, package_freshness="fresh", analysis_context=_package_context())
    assert result.error_code is None, result.explanation
    assert result.processor_id == "group_mean_path_distance"
    assert result.processor_version == "group-mean-path-distance/1"
    assert {row.channel for row in result.outputs} == {"mean_path_distance_m"}
    groups = {row.target["identity"]: row for row in result.outputs}
    assert {group: row.observation for group, row in groups.items()} == {"a": 3.5, "b": 4.0, "c": 4.5}
    for group, row in groups.items():
        assert row.status is Status.COMPUTED and row.scale.units == "m"
        assert row.provenance["denominator"] == row.provenance["observed_count"] == 2
        assert {reference.channel for reference in row.derived_from} == {"path_distance"}
        assert {reference.output_identity for reference in row.derived_from} == {raw.output_identity}
        assert len(row.derived_from) == 2


@pytest.mark.parametrize(
    ("raw_status", "value"),
    [
        ("partial", 3.0),
        ("unknown", None),
        ("unreachable", None),
        ("invalid", None),
        ("outside", None),
        ("not_available", None),
    ],
)
def test_path_mean_keeps_fixed_peer_scope_when_a_route_is_incomplete(raw_status, value):
    """A non-computed route cannot become a smaller-denominator numeric mean."""
    factory = getattr(processing, "build_group_mean_path_distance_processor")
    raw = _synthetic_path_raw(((raw_status, value), ("computed", 4.0), ("computed", 5.0)))
    package = build_group_distance_evidence_package(output_processor=factory())
    result = package.process_output(raw, package_freshness="fresh", analysis_context=_package_context())
    assert result.error_code is None, result.explanation
    groups = {row.target["identity"]: row for row in result.outputs}
    assert groups["c"].observation == 4.5 and groups["c"].status is Status.COMPUTED
    expected_pair = next(row.target["identity"] for row in raw.outputs
                         if row.observation["raw_status"] == raw_status)
    for group in ("a", "b"):
        row = groups[group]
        assert row.status is Status.PARTIAL and row.observation is None
        assert row.provenance["denominator"] == 2
        assert row.provenance["observed_count"] == 1
        assert row.provenance["incomplete_pair_ids"] == (expected_pair,)
        assert expected_pair in row.explanation
        assert {reference.target_identity for reference in row.derived_from} == {
            pair.target["identity"] for pair in raw.outputs if group in pair.observation["group_ids"]}


def _relative(raw):
    """Exercise independent opt-in processors through the normal package handoff."""
    factory = (processing.build_group_relative_path_distance_processor
               if raw.outputs[0].channel == "path_distance" else processing.build_group_relative_distance_processor)
    package = build_group_distance_evidence_package(output_processor=factory())
    result = package.process_output(raw, package_freshness="fresh", analysis_context=_package_context())
    assert result.error_code is None, result.explanation
    return {row.target["id"]: row for row in result.outputs}


@pytest.mark.parametrize("port", ["euclidean_distance", "path_distance"])
def test_relative_distance_uses_median_of_group_means_and_complete_pair_lineage(port):
    """Two-, four- and six-metre pairs yield 3, 4, 5 before converting to relative readings."""
    raw = (_raw((0, 0), (2, 0), (-4, 0)) if port == "euclidean_distance" else
           _synthetic_path_raw((("computed", 2.), ("computed", 4.), ("computed", 6.))))
    rows = _relative(raw)
    assert {key: row.observation for key, row in rows.items()} == pytest.approx(
        {"a": 4 / 7, "b": .5, "c": 4 / 9})
    for key, row in rows.items():
        assert row.provenance["median_m"] == 4 and row.provenance["group_ids"] == ("a", "b", "c")
        assert row.provenance["mean_m"] == {"a": 3, "b": 4, "c": 5}[key]
        assert row.scale.value_range == (0, 1)
        assert {ref.target_identity for ref in row.derived_from} == {r.target["id"] for r in raw.outputs}
        assert all(ref.channel == port and ref.output_identity == raw.output_identity for ref in row.derived_from)


def test_moving_a_peer_can_change_the_common_ruler_while_own_mean_stays_fixed():
    """The ruler uses all group means, independently of the median over raw pairs."""
    old, moved = (_relative(_raw((0, 0), (x, 0), (4, 0), (9, 0)))["a"] for x in (1, -1))
    assert old.provenance["mean_m"] == moved.provenance["mean_m"] == 14 / 3
    assert old.provenance["median_m"] == pytest.approx(13 / 3)
    assert moved.provenance["median_m"] == 5
    assert old.observation == pytest.approx(13 / 27)
    assert moved.observation == pytest.approx(15 / 29)


@pytest.mark.parametrize("reason", ["no_peers", "incomplete_reference", "zero_scale"])
def test_undefined_relative_ruler_keeps_every_target_and_its_reason(reason):
    """A plausible partial route or an absent reference cannot become a zero score."""
    if reason == "incomplete_reference":
        raw = _synthetic_path_raw((("partial", 2.), ("computed", 4.), ("computed", 6.)))
    else:
        raw = _raw((0, 0)) if reason == "no_peers" else _raw((0, 0), (0, 0))
    rows = _relative(raw)
    assert len(rows) == {"no_peers": 1, "zero_scale": 2, "incomplete_reference": 3}[reason]
    assert all(row.observation is None and row.status is Status.NOT_AVAILABLE
               and row.provenance["reason"] == reason for row in rows.values())


def test_extreme_finite_path_means_and_ruler_remain_finite():
    """A finite sum divided by its count and a finite ratio must survive intermediate overflow."""
    raw = _synthetic_path_raw((("computed", 1.7e308),) * 3)
    assert all(row.observation == .5 and row.provenance["median_m"] == 1.7e308
               for row in _relative(raw).values())
