"""Check scene relations against independent small Body geometries."""

from dataclasses import replace
from unittest.mock import patch

import pytest

from ..features import group_distance
from ..features import group_grid_alignment_evidence_package as grid_package
from ..features.scene_grid_relation import calculate_scene_grid_relation
from ..features.group_distance import GroupProjection
from ..features.field_core import _json_value
from .test_group_grid_alignment_package_contract import synthetic_frame_inputs


def _group(identity, x, y, width=1, height=1):
    """Make one explicit rectangle without deriving expected centroids in tests."""
    return GroupProjection(identity, ({"exterior": ((x, y), (x + width, y),
        (x + width, y + height), (x, y + height)), "holes": ()},), ("member:" + identity,))


def _run(inputs, groups, completeness=None):
    """Use the actual upstream producer, with direction intentionally absent."""
    completeness = completeness or {group.group_id: True for group in groups}
    arguments = {**inputs, "groups": groups, "group_completeness": completeness, "axis_envelopes": ()}
    upstream = grid_package.run_group_grid_alignment_package_from_retained_facts(**arguments)
    geometry = next(source for source in upstream["raw_output"].source_envelopes
                    if grid_package.SOURCE_CHANNEL in source.channel_set)
    context = {**_json_value(geometry.value["channels"][0].observation["context"]),
               "query": _json_value(inputs["query"])}
    relation = calculate_scene_grid_relation(groups, upstream["raw_output"], grid_context=context,
                                            group_completeness=completeness)
    return relation, upstream, context


def test_pair_count_order_sign_and_distant_same_bay(synthetic_frame_inputs):
    """One bay retains independent 3-4-5 centroid displacement and all pair identities."""
    groups = (_group("z", 4, 5), _group("a", 1, 1), _group("m", 8, 1))
    relation, _, _ = _run(synthetic_frame_inputs, groups)
    assert [node["group_id"] for node in relation["groups"]] == ["a", "m", "z"]
    assert [edge["group_ids"] for edge in relation["pairs"]] == [["a", "m"], ["a", "z"], ["m", "z"]]
    edge = relation["pairs"][1]
    assert edge["centroid_endpoints_xy"] == [[1.5, 1.5], [4.5, 5.5]]
    assert edge["delta_xy"] == [3, 4]
    assert edge["distance_m"] == 5
    assert edge["measurement_scope"] == {"centroid_anchor": True, "full_body_relation": False}
    assert all(node["grid_channels"]["bay_overlap"]["observation"]["entries"][0]["group_share"] == 1
               for node in relation["groups"])
    assert "path_distance" not in str(relation)


def test_centroid_audit_is_computed_once_per_original_group(synthetic_frame_inputs):
    """The same union must supply the node audit and every incident edge."""
    groups = (_group("a", 1, 1), _group("b", 4, 5), _group("c", 8, 1))
    with patch.object(group_distance, "_shape", wraps=group_distance._shape) as union:
        relation, _, _ = _run(synthetic_frame_inputs, groups)
    assert union.call_count == len(groups)
    audits = {node["group_id"]: node["centroid_anchor"]["audit"] for node in relation["groups"]}
    for edge in relation["pairs"]:
        assert edge["geometry_audit"] == {identity: audits[identity] for identity in edge["group_ids"]}


def test_holes_disconnected_and_cross_cell_keep_original_groups(synthetic_frame_inputs):
    """A ring centroid may lie in its hole; cross-cell pieces never become groups."""
    ring = GroupProjection("ring", ({"exterior": ((1, 1), (5, 1), (5, 5), (1, 5)),
        "holes": (((2, 2), (4, 2), (4, 4), (2, 4)),)},), ("ring:member",))
    cross = _group("cross", 9, 1, 2, 1)
    disconnected = replace(_group("disconnected", 1, 7), components=(
        *_group("first", 1, 7).components, *_group("second", 5, 7).components))
    relation, _, _ = _run(synthetic_frame_inputs, (ring, cross, disconnected))
    nodes = {node["group_id"]: node for node in relation["groups"]}
    assert len(nodes) == 3 and len(relation["pairs"]) == 3
    assert nodes["ring"]["centroid_anchor"]["audit"]["union_area"] == 12
    assert nodes["ring"]["centroid_anchor"]["centroid_xy"] == [3, 3]
    assert nodes["ring"]["centroid_anchor"]["audit"]["centroid_inside_union"] is False
    assert nodes["disconnected"]["centroid_anchor"]["audit"]["component_count"] == 2
    assert nodes["disconnected"]["centroid_anchor"]["centroid_xy"] == [3.5, 7.5]
    assert nodes["cross"]["grid_channels"]["bay_overlap"]["observation"]["entries"][0]["group_share"] == .5
    assert nodes["cross"]["body"]["components"] == _json_value(cross.components)


@pytest.mark.parametrize("mode", ("missing", "partial", "incomplete"))
def test_unavailable_endpoints_keep_null_edges_and_body(synthetic_frame_inputs, mode):
    """A partial Body cannot supply a whole-group centroid via available fragments."""
    group = _group("b", 5, 5)
    completeness = {"a": True, "b": mode != "incomplete"}
    if mode == "missing":
        group = replace(group, components=None, status="missing", explanation="missing original Body")
    elif mode == "partial":
        group = replace(group, status="partial", explanation="one member Body missing")
    relation, _, _ = _run(synthetic_frame_inputs, (_group("a", 1, 1), group), completeness)
    edge, = relation["pairs"]
    assert edge["group_ids"] == ["a", "b"]
    assert edge["distance_m"] is None and edge["delta_xy"] is None
    assert edge["centroid_endpoints_xy"][0] == [1.5, 1.5]
    assert edge["centroid_endpoints_xy"][1] is None
    assert edge["status"] == "not_available" and edge["reason"]
    assert relation["groups"][1]["body"] == _json_value(group)


def test_translation_preserves_pair_vectors_changes_grid_facts(synthetic_frame_inputs):
    """Moving groups with Grid fixed changes registration without changing internal geometry."""
    original, _, _ = _run(synthetic_frame_inputs, (_group("a", 1, 1), _group("b", 4, 5)))
    translated, _, _ = _run(synthetic_frame_inputs, (_group("b", 6, 6), _group("a", 3, 2)))
    for name in ("delta_xy", "distance_m"):
        assert original["pairs"][0][name] == translated["pairs"][0][name]
    assert original["groups"][0]["grid_channels"]["axis_position_u"] != translated["groups"][0]["grid_channels"]["axis_position_u"]
    assert original["groups"][0]["grid_channels"]["direction_deviation"]["status"] == "not_available"
    assert original["groups"][0]["centroid_anchor"]["status"] == "computed"


def test_empty_and_singleton_are_truthful(synthetic_frame_inputs):
    """The pure kernel can describe empty scope without fabricating upstream envelopes."""
    one, _, context = _run(synthetic_frame_inputs, (_group("a", 1, 1),))
    assert one["pairs"] == []
    empty = calculate_scene_grid_relation((), None, grid_context=context, group_completeness={})
    assert empty["groups"] == empty["pairs"] == []
    assert empty["upstream_grid_output"] is None
    assert empty["domain_binding"]["status"] == "absent"


def test_deterministic_group_sorting(synthetic_frame_inputs):
    """Input ordering cannot change published source-bound identities or geometry."""
    groups = (_group("a", 1, 1), _group("b", 4, 5))
    forward, _, _ = _run(synthetic_frame_inputs, groups)
    reverse, _, _ = _run(synthetic_frame_inputs, groups[::-1])
    assert forward == reverse


def test_actual_two_cell_overlap_preserves_full_body_and_shares(synthetic_frame_inputs):
    """A two-cell Body keeps one identity and its original unrenormalized shares."""
    inputs = synthetic_frame_inputs
    original = next(axis for axis in inputs["axes"] if axis.id == "v0")
    provenance = {**original.provenance, "curve_source_id": "curve:v5"}
    middle = replace(original, id="v5", source_id="source:v5", branch_identifier="v5",
                     curve_points=((5, 0, 0), (5, 10, 0)), provenance=provenance)
    grid_provenance = _json_value(inputs["grid"].provenance)
    grid_provenance["declared_axes"]["VAxes"].append({
        "axis_id": "v5", "source_id": "source:v5", "list_identifier": "VAxes",
        "extraction_status": "computed", **provenance})
    inputs = {**inputs, "axes": (*inputs["axes"], middle),
              "grid": replace(inputs["grid"], axis_refs=(*inputs["grid"].axis_refs, "v5"), provenance=grid_provenance)}
    group = _group("cross", 4.5, 1, 2, 1)
    relation, upstream, _ = _run(inputs, (group,))
    node, = relation["groups"]
    overlap = node["grid_channels"]["bay_overlap"]["observation"]
    assert sorted(entry["group_share"] for entry in overlap["entries"]) == [.25, .75]
    assert overlap["group_area_m2"] == 2 and node["body"] == _json_value(group)
    assert {name: _json_value(output) for name, output in
            ((output.channel, output) for output in upstream["raw_output"].outputs)} == node["grid_channels"]
    assert len(node["grid_channel_refs"]) == 6


def test_joint_rotation_preserves_relationship_and_rotates_vector(synthetic_frame_inputs):
    """A joint 90-degree rotation preserves metres/shares and transforms vector components."""
    groups = (_group("a", 1, 1), _group("b", 4, 5))
    baseline, _, _ = _run(synthetic_frame_inputs, groups)
    rotated_groups = tuple(replace(group, components=tuple({
        "exterior": tuple((-point[1], point[0]) for point in component["exterior"]),
        "holes": tuple(tuple((-point[1], point[0]) for point in ring) for ring in component["holes"]),
    } for component in group.components)) for group in groups)
    inputs = {**synthetic_frame_inputs, "axes": tuple(replace(axis,
        curve_points=tuple((-point[1], point[0], point[2]) for point in axis.curve_points))
        for axis in synthetic_frame_inputs["axes"])}
    rotated, _, _ = _run(inputs, rotated_groups)
    assert rotated["pairs"][0]["delta_xy"] == [-4, 3]
    assert baseline["pairs"][0]["distance_m"] == rotated["pairs"][0]["distance_m"] == 5
    assert [node["grid_channels"]["bay_overlap"]["observation"]["entries"][0]["group_share"]
            for node in baseline["groups"]] == [node["grid_channels"]["bay_overlap"]["observation"]["entries"][0]["group_share"]
            for node in rotated["groups"]]


def test_invalid_body_retains_all_pair_addresses(synthetic_frame_inputs):
    """A malformed original Body retains its identity and invalid/null pair readings."""
    invalid = replace(_group("c", 7, 7), components=({"exterior": ((0, 0), (1, 1)), "holes": ()},))
    relation, _, _ = _run(synthetic_frame_inputs, (_group("b", 4, 5), invalid, _group("a", 1, 1)))
    assert len(relation["pairs"]) == 3
    assert [edge["status"] for edge in relation["pairs"]] == ["computed", "invalid", "invalid"]
    assert all(edge["distance_m"] is None and edge["delta_xy"] is None and edge["reason"]
               for edge in relation["pairs"][1:])
