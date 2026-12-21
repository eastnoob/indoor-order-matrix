"""Exercise the actual Trend and Euclidean handoffs over small confirmed scenes."""

from dataclasses import replace
from math import cos, radians, sin

import pytest

from ..features import group_axis_potential_field as potential
from ..features import group_distance_evidence_package as distance
from ..features import group_distance_output_ports as distance_ports
from ..features.cache_store import CacheStore
from ..features.current_scope_entry import current_distance_bundle, current_trend_sources
from ..features.field_core import FieldResultStatus
from ..features.group_axis_output_ports import run_group_axis_output_ports
from ..features.group_field_hierarchy import build_axis_field_hierarchy
from .test_group_local_trend_evidence_package import _FixtureOwner, _api
from .test_trend_core_checkpoint_1a import _binding


def _owner(*, symmetric=(), third=False, right_angle=30):
    """Provide two distinct directions or replace selected Analysis shapes by regular octagons."""
    owner = _FixtureOwner(_api())
    if third:
        # The symmetric reciprocal needs a nonconstant distribution of pair distances.
        scene = owner.scene
        objects = {item.id: item for item in scene.source_objects}
        table = replace(objects["left_table"], id="middle_table", source_id="middle_table",
                        geometry_refs=("mesh_middle",), group_refs=("group_middle",),
                        factual_properties={"OM_FunctionSubstitutes": [_binding("analysis-middle")]})
        substitute = replace(objects["analysis-left"], id="analysis-middle", source_id="middle_table",
                             geometry_refs=("analysis-middle-mesh",))
        group = replace(scene.authored_groups[0], id="group_middle", source_id="group_middle",
                        member_refs=(table.id,))
        extra = tuple(replace(item, id=item.id.replace("left", "middle"),
                              vertices=tuple((x + 30, y + 25, z) for x, y, z in item.vertices))
                      for item in scene.geometries if item.id in ("mesh_left", "analysis-left-mesh"))
        owner.scene = replace(scene, geometries=scene.geometries + extra,
                              source_objects=scene.source_objects + (table, substitute),
                              authored_groups=scene.authored_groups + (group,))
    meshes = []
    for mesh in owner.scene.geometries:
        if mesh.id in symmetric:
            # Equal edge lengths in four undirected orientations cancel the orthogonal frame.
            cx, cy = (sum(point[i] for point in mesh.vertices) / len(mesh.vertices) for i in (0, 1))
            vertices = tuple((cx + 5 * cos(radians(a)), cy + 5 * sin(radians(a)), 0.0)
                             for a in range(0, 360, 45))
            mesh = replace(mesh, vertices=vertices, normals=((0., 0., 1.),) * 8,
                           triangle_indices=tuple((0, i, i + 1) for i in range(1, 7)))
        elif mesh.id == "analysis-right-mesh":
            # Use an exact quarter turn so the geometry itself introduces no rounding error.
            c, s = (0., 1.) if right_angle == 90 else (cos(radians(right_angle)), sin(radians(right_angle)))
            mesh = replace(mesh, vertices=tuple((c*x - s*y, s*x + c*y, z) for x, y, z in mesh.vertices))
        meshes.append(mesh)
    owner.scene = replace(owner.scene, geometries=tuple(meshes))
    return owner


@pytest.mark.parametrize("entry", ("package", "contract", "hierarchy"))
def test_mixed_query_planes_fail_even_with_explicit_context(entry):
    """A context chosen by the caller cannot override a conflicting second query."""
    owner = _owner()
    first, second = current_trend_sources(owner.revalidate_current_scope())
    other_plane = replace(second.query.plane, origin=(0.0, 0.0, 1.0))
    sources = (first, replace(second, query=replace(second.query, plane=other_plane)))
    with pytest.raises(ValueError, match="plane"):
        if entry == "package":
            potential.build_group_axis_potential_package().evaluate(sources, analysis_context=owner.scene.context)
        elif entry == "contract":
            potential.build_group_axis_potential_package_contract(sources)
        else:
            build_axis_field_hierarchy(sources, (), scene_namespace="fixture")


def test_current_hierarchy_links_children_and_reports_completeness():
    """The immediate subfamilies and full profiles must agree with the published topology."""
    owner = _owner()
    result = potential.run_group_axis_potential_package(current_owner=owner, scene_namespace="fixture")
    outputs = result["raw_output"].outputs
    definitions = [item for item in outputs if item.channel == "axis_family_definition"]
    children = [item for item in definitions if item.observation["singleton_anchor"]]
    parent, = [item for item in definitions if item.observation["two_anchor"]]
    assert len(children) == 2
    assert set(parent.provenance["child_family_refs"]) == {child.target["id"] for child in children}
    for child in children:
        assert child.observation["parent_ids"] == (parent.target["id"],)
        assert not child.provenance["child_family_refs"]
    profiles = [item for item in outputs if item.channel == "axis_family_profile"]
    assert len(profiles) == 3
    for profile in profiles:
        assert profile.status is FieldResultStatus.COMPUTED
        assert not profile.explanation
        domains = profile.observation["domains"]
        assert domains["full_scope"]["status"] == "computed"
        assert domains["full_scope"]["known_count"] == domains["full_scope"]["expected_count"] == 2
        # The two-anchor parent has no non-anchor domain to measure.
        if profile.target == parent.target:
            assert domains["non_anchor"]["status"] == "not_available"
            assert domains["non_anchor"]["coverage"] is None
            assert domains["non_anchor"]["known_mean"] is None
        else:
            assert domains["non_anchor"]["coverage"] == 1.0


@pytest.mark.parametrize("angle,contributors,label", [(90.0, 1, "anchor_only"), (89.999999, 2, "computed")])
def test_current_axis_preserves_only_real_cross_support(angle, contributors, label):
    """Only an exact right angle removes the other rectangle from the positive contributors."""
    result = potential.run_group_axis_potential_package(current_owner=_owner(right_angle=angle))
    outputs = result["raw_output"].outputs
    gap, = [item.observation["value"] for item in outputs if item.channel == "axis_angle_gap"]
    similarity, = [item.observation["value"] for item in outputs if item.channel == "direction_similarity"]
    assert gap == pytest.approx(angle, abs=1e-10)
    cells = [item.observation for item in outputs if item.channel == "axis_field_support"
             and not item.observation["self_reference"]]
    views = [item.observation for item in outputs if item.channel == "soft_view_direction"]
    assert len(cells) == len(views) == 2
    for cell in cells:
        assert cell["status"] == "computed"
        assert cell["direction_alignment"] == similarity
        if angle == 90.0:
            assert gap == 90.0
            assert similarity == cell["axis_field_support"] == 0.0
        else:
            assert 0.0 < cell["axis_field_support"] <= similarity < 1e-15
    for view in views:
        assert view["positive_weight_count"] == contributors
        assert view["direction_status"] == label


def test_orthogonal_frame_cannot_supply_a_unique_axis():
    """A 90-degree frame is informative for Grid but has no preferred 180-degree axis."""
    owner = _owner()
    first, second = current_trend_sources(owner.revalidate_current_scope())
    channels = []
    for record in first.value["channels"]:
        if record.channel == "overall_group_axis":
            descriptor = dict(record.observation["descriptor"], angle=45., strength=0., period_degrees=90)
            record = replace(record, observation={**record.observation, "descriptor": descriptor})
        channels.append(record)
    frame = replace(first, value={"channels": tuple(channels)})
    result = potential.build_group_axis_potential_package(scene_namespace="fixture").evaluate((frame, second))
    outputs = {item.channel: item for item in result.outputs}
    excluded, = outputs["excluded_axis_diagnostics"].observation["excluded"]
    assert excluded["reason"] == "orthogonal_frame_only" and excluded["group_id"] == frame.target["id"]
    assert outputs["coverage"].observation["valid_axis_count"] == 1
    assert outputs["direction_similarity"].status is FieldResultStatus.NOT_AVAILABLE
    assert outputs["clarity_similarity"].status is FieldResultStatus.COMPUTED
    hierarchy = outputs["axis_family_scope_diagnostics"].observation
    assert hierarchy["admitted_anchor_ids"] == (second.target["id"],)
    assert hierarchy["excluded_anchors"][0]["reason"] == "orthogonal_frame_only"
    assert outputs["axis_family_profile"].status is FieldResultStatus.PARTIAL
    assert outputs["axis_family_profile"].explanation


def _modulation_options(owner, tmp_path):
    """Build an independently current Euclidean publication and the matching registration."""
    scope = owner.revalidate_current_scope()
    bundle = current_distance_bundle(scope)
    parameters = distance.build_group_distance_parameter_snapshot(bundle)
    raw = distance_ports.evaluate_euclidean_port(current_owner=owner, parameters=parameters)
    store = CacheStore(tmp_path)
    processor = distance.build_euclidean_symmetric_reciprocal_proximity_processor(
        expected_target_ids=raw.contract.target_ids)
    processed = distance_ports.run_euclidean_processed_port(
        current_owner=owner, parameters=parameters, processor=processor, store=store)
    assert processed.publication.processed_output.error_code is None
    # The confirmed roster declares the expected members independently of the Trend audit.
    members = {group.id: group.member_refs for group in scope.metric_scene.authored_groups}
    fingerprint = current_trend_sources(scope)[0].cache_identity["input_fingerprint"]
    plane = scope.metric_scene.context.analysis_plane.to_dict()
    compatibility = dict(group_ids=tuple(members), axis_member_refs=members, distance_member_refs=members,
                         axis_source_sha256=fingerprint, original_source_sha256=fingerprint,
                         axis_plane=plane, distance_plane=plane, in_plane_origin_delta_m=(0., 0.))
    return dict(current_owner=owner, store=store, compatibility=compatibility,
                parameters=potential.build_group_axis_parameter_snapshot(distance_modulation_enabled=True),
                distance_raw=raw, distance_processed=processed.publication, distance_processor=processor,
                requested_distance_parameters=parameters, current_distance_contract=raw.contract,
                dependency_graph={potential.PACKAGE_ID: (distance.PACKAGE_ID,), distance.PACKAGE_ID: ()})


def test_current_modulation_accepts_rebuilt_members_and_rejects_drift(tmp_path):
    """A matching current handoff works cold and warm while foreign member or scope facts fail."""
    options = _modulation_options(_owner(third=True), tmp_path)
    cold = run_group_axis_output_ports(**options)
    warm = run_group_axis_output_ports(**options)
    modulated = cold["distance_modulated_axis_support"]
    assert modulated.cache_status["model_currentness"] == "current"
    assert modulated.status == "fresh" and not modulated.cache_hit
    assert warm["distance_modulated_axis_support"].cache_hit
    assert modulated.publication == warm["distance_modulated_axis_support"].publication
    cells = {item.target["id"]: item.observation for item in cold["axis_potential"].publication.raw_view.outputs
             if item.channel == "axis_field_support"}
    assert len(cells) == len(modulated.publication.raw_view.outputs) == 9
    pairs = {item.target["id"]: frozenset(item.observation["group_ids"])
             for item in options["distance_raw"].raw_view.outputs}
    proximity = {pairs[item.target["id"]]: item.observation
                 for item in options["distance_processed"].processed_output.outputs}
    for item in modulated.publication.raw_view.outputs:
        cell = cells[item.target["id"]]
        if cell["self_reference"]:
            assert item.observation is None and item.explanation == "distance_self_not_applicable"
        else:
            assert item.status is FieldResultStatus.COMPUTED
            pair = frozenset((cell["anchor_group_id"], cell["target_group_id"]))
            assert item.observation == pytest.approx(cell["axis_field_support"] * proximity[pair])
    facts = options["compatibility"]
    for change in ({"axis_member_refs": {**facts["axis_member_refs"], "group_left": ("foreign",)}},
                   {"axis_member_refs": {**facts["axis_member_refs"], "foreign": ("foreign",)}},
                   {"group_ids": ("group_left",)}, {"axis_source_sha256": "foreign", "original_source_sha256": "foreign"}):
        with pytest.raises(ValueError, match="member refs|group scope|axis source identity"):
            run_group_axis_output_ports(**{**options, "compatibility": {**facts, **change}})


@pytest.mark.parametrize("symmetric", [("analysis-left-mesh", "analysis-middle-mesh"),
                                       ("analysis-left-mesh", "analysis-middle-mesh", "analysis-right-mesh")])
def test_current_modulation_excludes_undefined_axes_without_inventing_cells(tmp_path, symmetric):
    """Only admitted anchors supply rows, and a fully undefined scope carries one diagnostic."""
    options = _modulation_options(_owner(third=True, symmetric=symmetric), tmp_path)
    result = run_group_axis_output_ports(**options)
    pure = result["axis_potential"].publication.raw_view.outputs
    excluded = next(item.observation["excluded"] for item in pure if item.channel == "excluded_axis_diagnostics")
    assert len(excluded) == len(symmetric)
    assert all(item["reason"] == "undefined_axis" and item["angle"] is None for item in excluded)
    cells = [item.observation for item in pure if item.channel == "axis_field_support"]
    modulated = result["distance_modulated_axis_support"].publication.raw_view.outputs
    assert all(item.status is FieldResultStatus.NOT_AVAILABLE and item.observation is None for item in modulated)
    if len(symmetric) == 2:
        assert len(cells) == len(modulated) == 3
        assert {cell["anchor_group_id"] for cell in cells} == {"group_right"}
        assert {item.explanation for item in modulated} == {"distance_self_not_applicable", "undefined_axis"}
    else:
        assert not cells and len(modulated) == 1
        assert modulated[0].target == potential.AGGREGATE_TARGET
        assert "no usable" in modulated[0].explanation.lower()
