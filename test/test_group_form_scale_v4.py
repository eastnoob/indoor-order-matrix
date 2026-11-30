"""Contract controls for family-first Form + Scale v4 trial evidence."""

from dataclasses import replace
from itertools import permutations

import numpy as np
import pytest

from features import group_form_scale_evidence_package as package
from features.field_core import FieldResultStatus, serialize_evidence_package_output

from .test_group_form_scale import geometry, group, recipe
from .test_group_form_scale_evidence_package import PAIR, SOURCE, channel, qualified, run


def family_member(key, label, *, scope=None, scale=1, has_geometry=True):
    """Bind independent source-family facts to one optional Analysis substitute."""
    member = qualified(geometry(key, scale=scale))
    evidence = {
        "source_namespace": scope or SOURCE["sha256"],
        "family_id": label, "status": "qualified" if label else "missing",
        "method": "arithmetic-control: verified source mapping",
        "source_refs": [f"source:{key}"], "type_ref": member.type_ref,
    }
    return replace(
        member, meshes=member.meshes if has_geometry else (), complete=has_geometry,
        provenance={**member.provenance, "form_scale_family": evidence},
    )


def test_labels_only_can_confirm_family_composition_without_any_geometry(monkeypatch):
    """A trusted equal family does not require geometry or infer equal specifications."""
    def forbidden(*args, **kwargs):
        """Fail if the label path attempts to prepare geometry."""
        pytest.fail("label-only comparison entered numerical preparation")

    monkeypatch.setattr(package.kernel, "_selected_geometry", forbidden)
    members = {key: family_member(key, "CHAIR", has_geometry=False) for key in ("a", "b")}
    result = run(members=members, version="4", numeric_mode="labels")
    raw = result["raw_output"]
    assert raw.output_function_version == "4"
    proof = channel(result, "composition_comparison").observation
    assert proof["family_composition"]["conclusion"] == "same"
    assert proof["conclusion"] == "unknown"
    for name in ("group_member_form_similarity", "group_composition_similarity"):
        reading = channel(result, name)
        assert reading.observation is None and reading.status is FieldResultStatus.NOT_EVALUATED
        assert reading.scale.value_range == (0., 1.)


def test_auto_comparison_and_preselected_pairs_preserve_labels_and_dimensions():
    """Auto mode evaluates differing signatures and lets callers request an equal pair."""
    groups = (group("A", "a"), group("B", "b"), group("C", "c"))
    members = {"a": family_member("a", "CHAIR"),
               "b": family_member("b", "CHAIR", scale=2),
               "c": family_member("c", "TABLE")}
    auto = run(groups=groups, members=members, version="4", numeric_mode="auto")
    requested = run(groups=groups, members=members, version="4", numeric_mode="auto",
                    numeric_pairs=[("B", "A")])
    assert channel(auto, "group_member_form_similarity").status is FieldResultStatus.NOT_EVALUATED
    assert channel(auto, "group_composition_similarity", '["A","C"]').status is FieldResultStatus.COMPUTED
    assert channel(requested, "group_member_form_similarity").observation == pytest.approx(1)
    assert channel(requested, "group_composition_similarity").observation == pytest.approx(.5)
    assert channel(requested, "member_form_scale_relations").observation["relations"][0]["rH"]["value"] == 2
    assert auto["cache_key"] != requested["cache_key"]


def test_untrusted_family_can_trigger_geometry_without_becoming_a_family_match():
    """A label from another source cannot satisfy the first assignment objective."""
    members = {"a": family_member("a", "CHAIR"), "b": family_member("b", "CHAIR", scope="another-source")}
    result = run(members=members, version="4", numeric_mode="auto")
    proof = channel(result, "composition_comparison").observation
    assert proof["family_composition"]["conclusion"] == "unknown"
    assert proof["assignment"]["same_family_count"] == 0
    assert channel(result, "group_composition_similarity").observation == pytest.approx(1)


def test_conflicting_verified_group_declaration_triggers_numerical_check():
    """An admitted group declaration cannot silently override its actual members."""
    left = replace(group("A", "a"), provenance={"form_scale_family_signature": {
        "source_namespace": SOURCE["sha256"], "counts": {"TABLE": 1}, "source_ref": "verified-catalog:A",
    }})
    result = run(groups=(left, group("B", "b")),
                 members={key: family_member(key, "CHAIR") for key in ("a", "b")},
                 version="4", numeric_mode="auto")
    proof = channel(result, "composition_comparison").observation["family_composition"]
    assert proof["conclusion"] == "unknown" and proof["a"]["status"] == "conflict"
    assert channel(result, "group_composition_similarity").status is FieldResultStatus.COMPUTED


def test_requested_missing_data_keeps_original_member_rows_and_independent_states():
    """Requested missing evidence stays null while an unrequested pair is pending."""
    groups = (group("A", "a", "absent"), group("B", "b"), group("C", "c"))
    result = run(groups=groups, members={key: family_member(key, "CHAIR") for key in "abc"},
                 version="4", numeric_mode="full", pairs=[("A", "B"), ("A", "C")])
    assert channel(result, "group_member_form_similarity").status is FieldResultStatus.NOT_AVAILABLE
    # The unknown member cannot displace the verified same-family edge. It still
    # counts in the denominator, while the unrestricted shape transport is unavailable.
    assert channel(result, "group_composition_similarity").observation == pytest.approx(.5)
    rows = channel(result, "member_form_scale_relations").observation["relations"]
    assert len(rows) == 2 and rows[1]["member_a"] == "absent"
    assert rows[0]["cF"]["status"] == "computed"


def test_replay_is_versioned_and_reuses_exact_numeric_inputs(tmp_path):
    """Certified geometry reuse preserves original references and warm raw bytes."""
    members = {key: family_member(key, "CHAIR") for key in "abc"}
    groups = (group("A", "a", "b"), group("B", "c"))
    cache = tmp_path / "raw.json"
    cold = run(groups=groups, members=members, version="4", numeric_mode="full", cache_path=cache)
    warm = run(groups=groups, members=members, version="4", numeric_mode="full",
               cache_path=cache, require_raw_cache_hit=True)
    assert cold["runtime"]["form_comparisons"] == 1
    assert cold["runtime"]["surface_integrations"] == 1
    assert warm["runtime"].get("form_comparisons", 0) == 0 and warm["cache_hit"]
    assert serialize_evidence_package_output(cold["raw_output"]) == serialize_evidence_package_output(warm["raw_output"])
    rows = channel(cold, "member_form_scale_relations").observation["relations"]
    assert rows[0]["cF"]["source_refs"] != rows[1]["cF"]["source_refs"]
    with pytest.raises(ValueError, match="raw cache hit"):
        run(groups=groups, members=members, cache_path=cache, require_raw_cache_hit=True)
    processor = package.build_group_form_scale_standardization_processor()
    with pytest.raises(ValueError, match="v3"):
        run(groups=groups, members=members, version="4", output_processor=processor)


def test_assignment_matches_exhaustive_lexicographic_objective():
    """A high geometry edge cannot outbid a verified family edge."""
    from features.group_form_scale_v4 import composition_assignment

    cases = (
        (("chair", "table"), ("chair", "table"), [[0, 1], [1, 0]]),
        (("chair", "chair", None), ("chair", "table"), [[.1, .9], [.85, .5], [1, 1]]),
        ((None, "table"), ("chair", "table", "table"), [[.2, .9, .1], [.9, .1, .2]]),
    )
    for left, right, costs in cases:
        values = np.asarray(costs)
        rows, cols, count = composition_assignment(values, left, right)
        if len(left) > len(right):
            candidates = ((rows, tuple(range(len(right)))) for rows in permutations(range(len(left)), len(right)))
        else:
            candidates = ((tuple(range(len(left))), cols) for cols in permutations(range(len(right)), len(left)))
        best = max((sum(left[i] is not None and left[i] == right[j] for i, j in zip(a, b)),
                    sum(values[i, j] for i, j in zip(a, b))) for a, b in candidates)
        assert count == best[0]
        assert values[rows, cols].sum() == pytest.approx(best[1])


def test_continuous_surface_distance_survives_order_and_non_grid_yaw():
    """Compare the same represented furniture after encoding and placement changes."""
    from features.group_form_scale_v4 import calculate_group_form_scale_v4

    a, b = geometry("a"), geometry("b", yaw=.317)
    b = replace(b, meshes=(replace(b.meshes[0], triangle_indices=b.meshes[0].triangle_indices[::-1]),))
    output = calculate_group_form_scale_v4(
        (group("A", "a"), group("B", "b")), {"a": a, "b": b},
        up=(0., 0., 1.), recipe=recipe(), source_namespace=SOURCE["sha256"], numeric_mode="full")
    pair = output["pairs"]['["A","B"]']
    assert pair["relations"][0]["cF"]["value"] < 1e-10
    assert pair["form_similarity"]["value"] == pytest.approx(1)


def test_missing_potential_same_family_edge_keeps_composition_unavailable():
    """An unmeasured edge that could change the best assignment blocks its score."""
    groups = (group("A", "a", "absent"), group("B", "b"))
    members = {key: family_member(key, "CHAIR") for key in ("a", "b")}
    members["absent"] = family_member("absent", "CHAIR", has_geometry=False)
    result = run(groups=groups, members=members, version="4", numeric_mode="full")
    score = channel(result, "group_composition_similarity")
    assert score.status is FieldResultStatus.NOT_AVAILABLE and score.observation is None


def test_reuse_requires_a_verified_local_rigid_transform():
    """Reuse across positions follows exact local geometry, not same family or a stale claim."""
    import math

    from features.group_form_scale_v4 import calculate_group_form_scale_v4

    a = geometry("a")
    local = np.asarray(a.meshes[0].vertices)
    angle = .317
    rigid = np.array([[math.cos(angle), -math.sin(angle), 0., 9.],
                      [math.sin(angle), math.cos(angle), 0., 4.],
                      [0., 0., 1., 2.], [0., 0., 0., 1.]])
    members = {}
    for member_id, transform, changed in (("a", np.eye(4), False), ("b", rigid, False),
                                           ("c", rigid, True)):
        original = geometry(member_id)
        world = local @ transform[:3, :3].T + transform[:3, 3]
        if changed:
            world[3, 2] += .4
        mesh = replace(original.meshes[0], vertices=tuple(map(tuple, world)), local_to_world_provenance={
            "world_transform_with_metre_translation": transform.tolist(),
            "form_scale_local_vertices_m": local.tolist()})
        members[member_id] = replace(original, meshes=(mesh,))
    runtime = {}
    result = calculate_group_form_scale_v4(
        (group("A", "a", "b"), group("B", "c")), members, up=(0., 0., 1.), recipe=recipe(),
        source_namespace=SOURCE["sha256"], numeric_mode="full", runtime=runtime)
    assert runtime["surface_integrations"] == 2
    assert runtime["dimension_measurements"] == 2
    assert runtime["form_comparisons"] == 1
    distances = [row["cF"]["value"] for row in result["pairs"][PAIR]["relations"]]
    assert distances[0] == distances[1] and distances[0] > 0
