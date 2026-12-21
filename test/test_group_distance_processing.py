"""Check the original-group field using only the independent centroid publication."""

from dataclasses import replace

import pytest

from features import group_distance_output_ports as ports
from features.field_core import FieldResultStatus as Status
from features.group_distance import GroupProjection
from features.group_distance_evidence_package import build_group_distance_evidence_package
from features.group_distance_processing import build_group_mean_distance_processor
from .test_evidence_package_output import _package_context
from .test_group_distance_output_ports import _bundle, _parameters


def _raw(*centres, shared=False):
    """Place unit squares around known centroids and publish actual Euclidean pairs."""
    groups = []
    for group, (x, y) in zip("abcdef", centres):
        ring = tuple((x + dx, y + dy) for dx, dy in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)))
        members = ("member:" + group,)
        if shared and group in ("a", "b"):
            members += ("shared-member",)
        groups.append(GroupProjection(group, ({"exterior": ring},), members))
    bundle = replace(_bundle(), groups=tuple(reversed(groups)))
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
