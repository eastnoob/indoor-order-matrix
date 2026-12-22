"""Arithmetic controls for the form/scale kernel, not furniture acceptance."""

from dataclasses import FrozenInstanceError, replace
import json
import math

import numpy as np
import pytest

from features.group_form_scale import (
    FormScaleRecipe,
    MemberGeometry,
    calculate_group_form_scale,
)
from features.scene_contract import AuthoredGroup, MeshGeometry3D


def test_furniture_dimension_default_is_adjustable_without_changing_solver_controls():
    """Architectural dimension ambiguity uses millimetres, independently of solver precision."""
    controls = dict(sample_count=8, yaw_steps=4, sampling_seed=0,
                    point_validation_tolerance=1e-10, transport_tolerance=1e-9,
                    transport_max_iterations=100, rectangle_area_relative_tolerance=1e-12)
    default = FormScaleRecipe(**controls)
    assert default.dimension_tolerance_m == .001
    assert replace(default, dimension_tolerance_m=1e-8).dimension_tolerance_m == 1e-8
    assert default.point_validation_tolerance == 1e-10
    assert default.rectangle_area_relative_tolerance == 1e-12


def recipe(**changes):
    """Supply explicit mathematical-control parameters without production defaults."""
    values = dict(sample_count=32, yaw_steps=8, sampling_seed=11,
                  point_validation_tolerance=1e-10, transport_tolerance=1e-9,
                  transport_max_iterations=200,
                  rectangle_area_relative_tolerance=1e-12, dimension_tolerance_m=1e-9)
    values.update(changes)
    return FormScaleRecipe(**values)


def geometry(member_id, *, vertices=None, triangles=None, scale=1., yaw=0.,
         rotation=None, units="m", complete=True, type_ref="type:control",
         variant_ref="variant:control"):
    """Build a labelled triangular arithmetic mesh with explicit source facts."""
    if vertices is None:
        vertices = [(0, 0, 0), (4, 0, 0), (4, 2, 0), (0, 2, 0),
                    (0, 0, 3), (4, 0, 3), (4, 2, 3), (0, 2, 3)]
        triangles = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7),
                     (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5),
                     (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    matrix = np.array([[math.cos(yaw), -math.sin(yaw), 0],
                       [math.sin(yaw), math.cos(yaw), 0], [0, 0, 1.]])
    if rotation is not None:
        matrix = np.asarray(rotation) @ matrix
    points = scale * np.asarray(vertices) @ matrix.T
    mesh = MeshGeometry3D(
        id=f"mesh:{member_id}", vertices=tuple(map(tuple, points)),
        triangle_indices=tuple(triangles), normals=(), is_manifold=None,
        is_closed=None, local_to_world_provenance={"frame": "control-world"},
        source_representation_id=f"geometry:{member_id}",
        tessellation_settings={"method": "exact arithmetic control"}, units=units)
    return MemberGeometry(member_id, (mesh,), type_ref, variant_ref,
                      (f"source:{member_id}",), complete,
                      {"frame": "control-world", "geometry_complete": complete})


def group(group_id, *members):
    """Create one original group without inferred membership."""
    return AuthoredGroup(group_id, f"source:{group_id}", tuple(members), "furniture")


def run_pair(a, b, *, configured=None, up=(0., 0., 1.)):
    """Compute two original singleton groups and return the canonical pair."""
    result = calculate_group_form_scale(
        (group("A", a.member_id), group("B", b.member_id)),
        {a.member_id: a, b.member_id: b}, up=up, recipe=configured or recipe())
    return result, result["pairs"]['["A","B"]']


@pytest.mark.parametrize("field,value", [
    ("sample_count", 1), ("sample_count", True), ("yaw_steps", 0),
    ("sampling_seed", None), ("point_validation_tolerance", -1),
    ("transport_tolerance", float("nan")), ("transport_tolerance", 0),
    ("transport_tolerance", 1e-12), ("transport_max_iterations", 0),
    ("rectangle_area_relative_tolerance", -1), ("dimension_tolerance_m", float("inf")),
])
def test_recipe_rejects_invalid_required_values(field, value):
    """Reject invalid execution controls before any numerical computation."""
    with pytest.raises((TypeError, ValueError)):
        recipe(**{field: value})


def test_recipe_has_no_defaults_and_is_immutable():
    """Require every recipe value and prevent mutation after identity binding."""
    with pytest.raises(TypeError):
        FormScaleRecipe()
    with pytest.raises(FrozenInstanceError):
        recipe().sample_count = 10


def test_same_representation_zero_replay_and_finite_json():
    """The same sampled representation has exact self-zero and stable replay."""
    member = geometry("x")
    result, pair = run_pair(member, member)
    assert pair["form"]["status"] == "computed"
    assert pair["form"]["value"] == 0
    assert pair["relations"][0]["cF"]["value"] == 0
    assert run_pair(member, member)[0] == result
    json.dumps(result, allow_nan=False)


def test_uniform_scale_preserves_form_and_scales_each_dimension():
    """Uniform scaling changes substitute extents but not normalized form."""
    result, pair = run_pair(geometry("x"), geometry("y", scale=3))
    assert pair["form"]["value"] == pytest.approx(0, abs=1e-12)
    row = pair["relations"][0]
    for key in ("rH", "rL", "rW"):
        assert row[key]["value"] == pytest.approx(3)
    desc = result["groups"]["A"]["members"][0]
    assert [desc[k]["value"] for k in ("H", "L", "W")] == pytest.approx([3, 4, 2])


def test_uniform_yaw_grid_alignment_and_error_disclosure():
    """Grid-aligned yaw has a zero minimum and exposes the continuous-grid bound."""
    _, pair = run_pair(geometry("x"), geometry("y", yaw=math.pi / 4))
    assert pair["form"]["value"] == pytest.approx(0, abs=1e-12)
    assert pair["form"]["diagnostics"]["yaw_discretization_bound"] == pytest.approx(
        2 * math.sin(math.pi / 16))


def test_up_is_explicit_and_not_world_z():
    """Measure and rotate around the declared building up vector."""
    rotation = [[1., 0, 0], [0, 0, -1.], [0, 1., 0]]
    result, pair = run_pair(geometry("x", rotation=rotation),
                            geometry("y", rotation=rotation, yaw=math.pi / 2),
                            up=(0., -1., 0.))
    assert pair["form"]["value"] == pytest.approx(0, abs=1e-12)
    assert result["groups"]["A"]["members"][0]["H"]["value"] == 3
    with pytest.raises(ValueError, match="up"):
        run_pair(geometry("x"), geometry("y"), up=(0., 0., 2.))


def test_three_to_one_mass_keeps_count_and_all_relations():
    """Equal original-member masses reproduce the explicit three-to-one formula."""
    members = {k: geometry(k, scale=index + 1) for index, k in enumerate("abcd")}
    result = calculate_group_form_scale(
        [group("A", "a", "b", "c"), group("B", "d")], members,
        up=(0, 0, 1), recipe=recipe())
    pair = result["pairs"]['["A","B"]']
    assert len(pair["relations"]) == 3
    assert pair["composition"]["count_a"] == 3
    assert pair["composition"]["count_b"] == 1
    assert pair["composition"]["conclusion"] == "different"
    assert pair["form"]["value"] == pytest.approx(
        sum(row["cF"]["value"] for row in pair["relations"]) / 3)
    assert np.asarray(pair["form"]["transport_plan"]).ravel() == pytest.approx([1/3]*3)
    assert pair["form"]["diagnostics"]["uniqueness"] == "not_assessed"


def test_missing_member_never_changes_denominator_or_erases_rows():
    """Unavailable form nulls full DF while retaining original mass and size facts."""
    result = calculate_group_form_scale(
        [group("A", "a", "missing"), group("B", "b")],
        {"a": geometry("a"), "b": geometry("b")}, up=(0, 0, 1), recipe=recipe())
    pair = result["pairs"]['["A","B"]']
    assert pair["form"]["value"] is None
    assert pair["form"]["status"] == "partial"
    assert pair["form"]["mass_a"] == [.5, .5]
    assert len(pair["relations"]) == 2
    assert pair["relations"][0]["rH"]["value"] == 1
    assert pair["relations"][1]["cF"]["status"] == "not_available"


def test_all_cartesian_size_rows_keep_ownership_and_canonical_orientation():
    """Crossed sizes cannot cancel in a mean or disappear behind optimal transport."""
    members = {k: geometry(k, scale=s, type_ref=t) for k, s, t in
               [("a", 1, "chair"), ("b", 3, "table"),
                ("c", 3, "chair"), ("d", 1, "table")]}
    result = calculate_group_form_scale(
        [group("B", "d", "c"), group("A", "b", "a")], members,
        up=(0, 0, 1), recipe=recipe(), pairs=[("B", "A")])
    rows = result["pairs"]['["A","B"]']["relations"]
    assert [(r["member_a"], r["member_b"]) for r in rows] == [
        ("a", "c"), ("a", "d"), ("b", "c"), ("b", "d")]
    assert [r["rH"]["value"] for r in rows] == pytest.approx([3, 1, 1, 1/3])
    assert all((r["group_a"], r["group_b"]) == ("A", "B") for r in rows)


def test_zero_height_is_valid_but_ratio_is_unavailable():
    """Planar positive-area selected geometry has measurable zero height without infinite ratios."""
    planar = dict(vertices=[(0, 0, 0), (4, 0, 0), (4, 2, 0), (0, 2, 0)],
                  triangles=[(0, 1, 2), (0, 2, 3)])
    _, pair = run_pair(geometry("a", **planar), geometry("b", **planar))
    row = pair["relations"][0]
    assert row["H_A"]["value"] == 0
    assert row["H_A"]["status"] == "computed"
    assert row["rH"]["status"] == "not_available"
    assert row["rL"]["value"] == 1


def test_rectangle_axis_ties_keep_equal_sides_computed():
    """A square's nonunique physical axes do not invalidate its sorted extents."""
    square = dict(vertices=[(0, 0, 0), (2, 0, 0), (2, 2, 0), (0, 2, 0)],
                  triangles=[(0, 1, 2), (0, 2, 3)])
    result, _ = run_pair(geometry("a", **square), geometry("b", **square))
    desc = result["groups"]["A"]["members"][0]
    assert desc["L"]["status"] == desc["W"]["status"] == "computed"
    assert desc["L"]["value"] == desc["W"]["value"] == 2
    assert desc["rectangle"]["axis_uniqueness"] == "not_unique"


def test_equal_area_rectangles_with_different_extents_remain_ambiguous():
    """The right triangle has equal-area boxes with different paired side lengths."""
    triangle = dict(vertices=[(0, 0, 0), (4, 0, 0), (0, 2, 0)], triangles=[(0, 1, 2)])
    result, pair = run_pair(geometry("a", **triangle), geometry("b", **triangle))
    desc = result["groups"]["A"]["members"][0]
    assert desc["L"]["status"] == desc["W"]["status"] == "ambiguous"
    assert desc["H"]["status"] == "computed"
    assert len(desc["rectangle"]["candidates"]) >= 2
    assert pair["relations"][0]["rL"]["status"] == "ambiguous"
    assert pair["form"]["status"] == "computed"


def test_dimensions_do_not_depend_on_sampling_or_unrelated_group():
    """Complete-selected geometry measurements ignore sampling K/seed and unrelated inventory."""
    a, b, far = geometry("a"), geometry("b", scale=2), geometry("far", scale=100)
    base, pair = run_pair(a, b)
    other, _ = run_pair(a, b, configured=recipe(sample_count=9, sampling_seed=71))
    for key in ("H", "L", "W"):
        assert base["groups"]["A"]["members"][0][key] == other["groups"]["A"]["members"][0][key]
    expanded = calculate_group_form_scale(
        [group("Z", "far"), group("B", "b"), group("A", "a")],
        {"a": a, "b": b, "far": far}, up=(0, 0, 1), recipe=recipe())
    assert expanded["pairs"]['["A","B"]'] == pair


def test_unknown_type_does_not_block_geometry_or_fake_composition():
    """Geometry remains measurable when reliable nominal identity is unknown."""
    _, pair = run_pair(geometry("a", type_ref=None), geometry("b", type_ref=None))
    assert pair["composition"]["conclusion"] == "unknown"
    assert pair["form"]["status"] == "computed"


def test_incomplete_geometry_cannot_publish_geometry_as_complete():
    """An explicit missing-part declaration blocks shape and whole-selected geometry extents."""
    _, pair = run_pair(geometry("a", complete=False), geometry("b"))
    row = pair["relations"][0]
    assert row["cF"]["value"] is None
    assert row["H_A"]["value"] is None
    assert row["H_B"]["status"] == "computed"


def test_unknown_units_keep_dimensionless_form_without_faking_metres():
    """Uniform custom-coordinate units support form but not SI dimensions."""
    _, pair = run_pair(geometry("a", units="custom"), geometry("b", units="custom"))
    assert pair["form"]["status"] == "computed"
    assert pair["relations"][0]["H_A"]["status"] == "not_available"


def test_known_unit_conversion_is_applied_once():
    """A millimetre mesh agrees with the corresponding metre mesh."""
    _, pair = run_pair(geometry("a"), geometry("b", units="mm", scale=1000))
    assert pair["relations"][0]["rH"]["value"] == 1
    assert pair["form"]["value"] == pytest.approx(0, abs=1e-12)


def test_empty_group_has_invalid_df():
    """Empty original groups remain described but cannot define balanced DF."""
    result = calculate_group_form_scale([group("A"), group("B", "b")],
                                        {"b": geometry("b")}, up=(0, 0, 1), recipe=recipe())
    assert result["pairs"]['["A","B"]']["form"]["status"] == "invalid"


def test_transport_controls_and_residuals_are_real(monkeypatch):
    """HiGHS receives the declared budget; returned feasibility is independently checked."""
    import features.group_form_scale as kernel
    actual = kernel.linprog
    observed = {}

    def capture(*args, **kwargs):
        """Observe actual backend controls while preserving its real solve."""
        observed.update(kwargs)
        return actual(*args, **kwargs)

    monkeypatch.setattr(kernel, "linprog", capture)
    _, pair = run_pair(geometry("a"), geometry("b"), configured=recipe(transport_max_iterations=37))
    assert observed["method"] == "highs"
    assert observed["options"]["maxiter"] == 37
    assert observed["options"]["primal_feasibility_tolerance"] == 1e-9
    assert pair["form"]["diagnostics"]["max_marginal_residual"] <= 1e-9


def test_nonoptimal_point_assignment_fails_validation(monkeypatch):
    """An invalid point-level incumbent cannot masquerade as a solved minimum."""
    import features.group_form_scale as kernel

    def duplicate_assignment(cost):
        """Return an impossible permutation to exercise backend-output validation."""
        return np.zeros(cost.shape[0], dtype=int), np.arange(cost.shape[0])

    monkeypatch.setattr(kernel, "linear_sum_assignment", duplicate_assignment)
    _, pair = run_pair(geometry("a"), geometry("b"))
    assert pair["form"]["value"] is None
    assert pair["relations"][0]["cF"]["status"] == "invalid"


def test_nonzero_three_to_one_is_mean_euclidean_not_sum_or_squared():
    """A nonzero three-to-one control fixes both point and group normalizations."""
    a, b, c, d = geometry("a"), geometry("b"), geometry("c"), geometry("d")
    b = replace(b, meshes=(replace(b.meshes[0], vertices=tuple(
        (x, y, z * 5) for x, y, z in b.meshes[0].vertices)),))
    c = replace(c, meshes=(replace(c.meshes[0], vertices=tuple(
        (x, y * 4, z) for x, y, z in c.meshes[0].vertices)),))
    result = calculate_group_form_scale([group("A", "a", "b", "c"), group("B", "d")],
                                        {k.member_id: k for k in (a, b, c, d)},
                                        up=(0, 0, 1), recipe=recipe(yaw_steps=1))
    pair = result["pairs"]['["A","B"]']
    from scipy.optimize import linear_sum_assignment
    from scipy.spatial.distance import cdist
    target = np.asarray(result["groups"]["B"]["members"][0]["sampling"]["normalized_points"])
    independent_costs = []
    for member in result["groups"]["A"]["members"]:
        points = np.asarray(member["sampling"]["normalized_points"])
        costs = cdist(points, target)
        rows, columns = linear_sum_assignment(costs)
        independent_costs.append(float(costs[rows, columns].sum() / len(points)))
    assert max(independent_costs) > .1
    assert [row["cF"]["value"] for row in pair["relations"]] == pytest.approx(independent_costs)
    assert pair["form"]["value"] == pytest.approx(sum(independent_costs) / 3)


def test_actual_highs_iteration_budget_can_stop_without_publishing_incumbent():
    """A real finite-budget LP stop leaves the scalar null instead of using an incumbent."""
    from features.group_form_scale import _balanced_transport
    costs = np.random.default_rng(19).random((12, 13))
    stopped = _balanced_transport(costs, recipe(transport_max_iterations=1))
    assert stopped["value"] is None
    assert stopped["status"] == "partial"
    assert stopped["diagnostics"]["solver_status"] == 1
    solved = _balanced_transport(costs, recipe(transport_max_iterations=500))
    assert solved["status"] == "computed"
    plan = np.asarray(solved["transport_plan"])
    assert plan.sum(axis=1) == pytest.approx(np.full(12, 1 / 12))
    assert plan.sum(axis=0) == pytest.approx(np.full(13, 1 / 13))
    assert solved["diagnostics"]["duality_gap"] <= 1e-9


def test_point_tolerance_validates_normalization_and_is_not_a_solver_budget():
    """The required point tolerance changes validation of floating normalization residuals."""
    result, pair = run_pair(geometry("a"), geometry("b"), configured=recipe(point_validation_tolerance=0))
    sample = result["groups"]["A"]["members"][0]["sampling"]
    assert sample["normalization_residual"] > 0
    assert pair["form"]["value"] is None
    assert pair["relations"][0]["cF"]["reason"] == "normalization residual exceeds point_validation_tolerance"
    assert run_pair(geometry("a"), geometry("b"))[1]["form"]["status"] == "computed"


def test_surface_sampling_is_area_uniform_and_keeps_open_surfaces():
    """Disconnected open triangles are weighted by area, rather than vertex count."""
    from features.group_form_scale import sample_member_surface
    triangles = geometry("a", vertices=[(0, 0, 0), (2, 0, 0), (0, 2, 0),
                                    (100, 0, 0), (101, 0, 0), (100, 1, 0)],
                     triangles=[(0, 1, 2), (3, 4, 5)])
    sampled = sample_member_surface(triangles, recipe=recipe(sample_count=4000))
    assert sampled["status"] == "computed"
    points = np.asarray(sampled["points"])
    # The deterministic control has areas 2 and .5; broad bounds test weighting.
    assert .77 < np.mean(points[:, 0] < 50) < .83
    normalized = np.asarray(sampled["normalized_points"])
    assert normalized.mean(axis=0) == pytest.approx([0, 0, 0], abs=1e-12)
    assert np.mean(np.sum(normalized**2, axis=1)) == pytest.approx(1.)


def test_missing_surface_part_blocks_form_but_retains_referenced_vertex_dimensions():
    """A vertex-only required part is never silently dropped from surface sampling."""
    a = geometry("a")
    vertex_only = replace(a.meshes[0], id="vertex-only-part", triangle_indices=())
    a = replace(a, meshes=(a.meshes[0], vertex_only))
    _, pair = run_pair(a, geometry("b"))
    assert pair["relations"][0]["cF"]["status"] == "invalid"
    assert pair["relations"][0]["H_A"]["status"] == "computed"


def test_degenerate_line_projection_can_keep_zero_width():
    """A vertical surface projects to a line with valid zero short-side extent."""
    vertical = dict(vertices=[(0, 0, 0), (4, 0, 0), (0, 0, 2)], triangles=[(0, 1, 2)])
    result, pair = run_pair(geometry("a", **vertical), geometry("b", **vertical))
    desc = result["groups"]["A"]["members"][0]
    assert desc["L"]["value"] == 4
    assert desc["W"]["value"] == 0
    assert desc["W"]["status"] == "computed"
    assert pair["relations"][0]["rW"]["status"] == "not_available"


def test_requested_scope_pairs_and_duplicate_members_are_validated():
    """Scope selection never silently invents groups or changes original masses."""
    with pytest.raises(ValueError, match="scoped"):
        calculate_group_form_scale([group("A", "a")], {"a": geometry("a")},
                                   up=(0, 0, 1), recipe=recipe(), pairs=[("A", "missing")])
    with pytest.raises(ValueError, match="repeats"):
        calculate_group_form_scale([group("A", "a", "a")], {"a": geometry("a")},
                                   up=(0, 0, 1), recipe=recipe())


def test_count_mismatch_proves_different_composition_with_unknown_models():
    """Known unequal original counts disprove identical composition independently of labels."""
    result = calculate_group_form_scale([group("A", "a", "missing"), group("B", "b")],
                                        {"a": geometry("a", type_ref=None), "b": geometry("b", type_ref=None)},
                                        up=(0, 0, 1), recipe=recipe())
    pair = result["pairs"]['["A","B"]']
    assert pair["composition"]["conclusion"] == "different"
    assert pair["composition"]["reason"] == "original member counts differ"
    missing = result["groups"]["A"]["members"][1]
    assert missing["source_refs"] == ["missing"]
    assert missing["H"]["source_refs"] == ["missing"]


@pytest.mark.parametrize("types_a,types_b,expected", [
    (("chair",), ("table",), "different"),
    (("chair", "chair", "table"), ("chair", "table", "table"), "different"),
    (("chair", "table"), ("table", "chair"), "unknown"),
    (("chair", None), ("table", "table"), "unknown"),
])
def test_nominal_type_multiplicities_with_missing_variants(types_a, types_b, expected):
    """Complete unequal type counts disprove equality before effective variants are known."""
    identities_a = tuple(f"a{i}" for i in range(len(types_a)))
    identities_b = tuple(f"b{i}" for i in range(len(types_b)))
    members = {identity: geometry(identity, type_ref=type_ref, variant_ref=None)
               for identity, type_ref in zip(identities_a + identities_b, types_a + types_b)}
    result = calculate_group_form_scale(
        (group("A", *identities_a), group("B", *identities_b)), members,
        up=(0, 0, 1), recipe=recipe())
    comparison = result["pairs"]['["A","B"]']["composition"]
    assert comparison["conclusion"] == expected
    if expected == "different":
        assert comparison["reason"] == "nominal type multiplicities differ"
    else:
        assert "missing" in comparison["reason"]


def test_nominal_type_change_leaves_all_geometric_pair_readings_exact():
    """A composition-only source change cannot alter DF, cF, extents, ratios or diagnostics."""
    a, b = geometry("a", variant_ref=None), geometry("b", variant_ref=None, scale=2)
    _, initial = run_pair(a, b)
    _, changed = run_pair(a, replace(b, type_ref="different-type"))
    assert initial["composition"]["conclusion"] == "unknown"
    assert changed["composition"]["conclusion"] == "different"
    assert initial["form"] == changed["form"]
    assert initial["relations"] == changed["relations"]


def test_nominal_identity_never_shortcuts_actual_form():
    """Same nominal metadata cannot force zero when effective geometric proportions differ."""
    a, b = geometry("a"), geometry("b")
    b = replace(b, meshes=(replace(b.meshes[0], vertices=tuple(
        (x, y, 10*z) for x, y, z in b.meshes[0].vertices)),))
    _, pair = run_pair(a, b)
    assert pair["composition"]["conclusion"] == "same"
    assert pair["form"]["value"] > .1
    assert pair["relations"][0]["cF"]["route"] == "computed_geometry"


def test_internal_surface_changes_sampling_measure_without_changing_substitute_extents():
    """A positive internal source face adds area and mass even with identical extents."""
    from features.group_form_scale import OVERLAP_POLICY, sample_member_surface

    a = geometry("a")
    internal = geometry("internal", vertices=[(1, .5, 1), (3, .5, 1), (1, 1.5, 1)],
                        triangles=[(0, 1, 2)]).meshes[0]
    b = replace(a, member_id="b", meshes=a.meshes + (internal,))
    configured = recipe(sample_count=256)
    sample_a = sample_member_surface(a, recipe=configured)
    sample_b = sample_member_surface(b, recipe=configured)
    assert sample_a["surface_area"] == pytest.approx(52.)
    assert sample_b["surface_area"] == pytest.approx(53.)
    assert sample_a["points"] != sample_b["points"]
    assert sample_a["fingerprint"] != sample_b["fingerprint"]
    assert sample_a["rms"] != sample_b["rms"]
    # The added face lies strictly inside; it is retained as source-surface mass,
    # rather than removed by an exterior-shell/solid-union interpretation.
    assert any(point[2] == 1. and 1 <= point[0] <= 3 and .5 <= point[1] <= 1.5
               for point in sample_b["points"])
    result, pair = run_pair(a, b, configured=configured)
    first, second = result["groups"]["A"]["members"][0], result["groups"]["B"]["members"][0]
    assert [first[dim]["value"] for dim in ("H", "L", "W")] == [
        second[dim]["value"] for dim in ("H", "L", "W")]
    assert pair["form"]["value"] > 0
    assert sample_b["overlap_policy"] == OVERLAP_POLICY == "source-surfaces-retain-overlap/v1"
    assert result["diagnostics"]["overlap_policy"] == OVERLAP_POLICY
    assert pair["form"]["diagnostics"]["overlap_policy"] == OVERLAP_POLICY
    assert pair["relations"][0]["cF"]["diagnostics"]["overlap_policy"] == OVERLAP_POLICY
    assert result["diagnostics"]["dimension_meaning"] == "selected Analysis substitute extents"


def test_substitute_extents_keep_vertices_retained_from_zero_source_faces():
    """Source-referenced extrema survive the reader removing zero-area sampling faces."""
    a = geometry("a")
    mesh = replace(a.meshes[0], vertices=a.meshes[0].vertices + ((999., 999., 999.),))
    # The source reader declares that the extra coordinate was referenced by a
    # removed exact-zero source face; the kernel must not repeat that filtering.
    b = replace(a, member_id="b", meshes=(mesh,), provenance={
        "vertex_inventory": "all source-face-referenced vertices",
        "removed_exact_zero_face_retained_vertices": [8],
    })
    result, pair = run_pair(a, b)
    assert pair["form"]["value"] == 0
    first, second = result["groups"]["A"]["members"][0], result["groups"]["B"]["members"][0]
    assert first["H"]["value"] == 3
    assert second["H"]["value"] == 999


def test_analysis_source_algorithm_and_measurement_identities_are_versioned():
    """The changed source measure cannot reuse previous form or dimension identities."""
    import features.group_form_scale as kernel

    assert kernel.SAMPLER == "analysis-source-triangle-area-uniform/v2"
    assert kernel.ALGORITHM == "analysis-source-surface-member-emd/v2"
    assert kernel.DIMENSION_METHOD == "analysis-substitute-up-min-area-extents/v2"
    result, pair = run_pair(geometry("a"), geometry("b"))
    member = result["groups"]["A"]["members"][0]
    assert pair["form"]["scale_id"] == "group-form-scale.member-form-emd/v2"
    assert member["H"]["scale_id"] == "group-form-scale.analysis-substitute-height/v2"
    assert member["L"]["scale_id"] == "group-form-scale.analysis-substitute-horizontal-extents/v2"
    assert member["s"]["scale_id"] == "group-form-scale.analysis-source-sample-rms-spread/v2"

