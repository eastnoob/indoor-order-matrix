"""Check whole-group Trend directions and query scope on real typed Analysis inputs."""

from dataclasses import replace
from math import cos, radians, sin

import pytest

from ..features import group_trend_alignment_field as trend
from ..features.field_core import FieldQuery, FieldResultStatus
from .test_group_local_trend_evidence_package import _FixtureOwner, _api
from .test_trend_core_checkpoint_1a import _typed_scene


def _options(scene, **filters):
    """Build ordinary full-group metadata or one explicit unsupported request."""
    return dict(query=FieldQuery(frame="world", plane=scene.context.analysis_plane, **filters),
                input_fingerprint="fixture", source_fingerprint="fixture", recipe_fingerprint="fixture",
                algorithm_version="fixture/1", schema_version="fixture/1")


def test_trend_skips_member_pairs_and_reuses_only_matching_scene(monkeypatch):
    """The same directions feed multiple consumers without building the pair audit."""
    from ..features import group_self_description as description
    from ..features.current_scope_entry import current_trend_sources
    from ..features.field_core import _json_value
    owner = _FixtureOwner(_api())
    scope = owner.revalidate_current_scope()
    baseline = description.describe_group_relations(scope.metric_scene)
    calls = []
    original = description._group_geometry

    def counted(*args, **kwargs):
        """Count actual group computations independently of publication metadata."""
        calls.append(1)
        return original(*args, **kwargs)

    def forbidden(*args):
        """Trend does not publish member-pair observations."""
        pytest.fail("Trend built Geometry Relation member pairs")

    monkeypatch.setattr(description, "_group_relations", forbidden)
    monkeypatch.setattr(description, "_group_geometry", counted)
    monkeypatch.setattr(trend, "_last_description", None, raising=False)
    first = current_trend_sources(scope)
    assert current_trend_sources(owner.revalidate_current_scope(), first) == first
    assert len(calls) == len(first) == 2
    legacy_geometry = {item["target_id"]: item for item in baseline["group_geometry"]}
    for source in first:
        record, = (item for item in source.value["channels"] if item.channel == "overall_group_axis")
        actual = record.observation["descriptor"]
        expected = legacy_geometry[source.target["id"]]["trend_descriptors"]["overall_group_axis"]
        assert _json_value(actual) == _json_value(expected)
    changed = replace(scope.metric_scene, geometries=tuple(
        replace(mesh, vertices=tuple((y, x, z) for x, y, z in mesh.vertices))
        if mesh.id == "analysis-left-mesh" else mesh for mesh in scope.metric_scene.geometries))
    other = current_trend_sources(replace(scope, metric_scene=changed))
    assert other[0].value != first[0].value
    assert len(calls) == 4
    # Preserve the full legacy channel observations, source IDs and provenance.


@pytest.mark.parametrize("filters", [{"domain_id": "nonexistent"}, {"height_band": (100., 101.)}])
@pytest.mark.parametrize("current", [True, False])
def test_unsupported_scope_cannot_return_unrestricted_trend(filters, current):
    """Both entries reject crops even when the original groups have valid axes."""
    owner = _FixtureOwner(_api())
    with pytest.raises(ValueError, match="domain|height"):
        if current:
            trend.build_group_trend_alignment_envelopes(current_owner=owner, **_options(owner.scene, **filters))
        else:
            trend.build_group_trend_alignment_envelopes_from_retained_facts(
                owner.scene, **_options(owner.scene, **filters))


def _regular_projection(sides, turn, radius, center=(30., 50.)):
    """Triangulate a regular polygon with its first edge aligned to the requested frame."""
    scene = _typed_scene()
    angles = (radians(turn - 90. + (2 * i - 1) * 180. / sides) for i in range(sides))
    vertices = tuple((center[0] + radius * cos(a), center[1] + radius * sin(a), 0.) for a in angles)
    triangles = tuple((0, i, i + 1) for i in range(1, sides - 1))
    return replace(scene, geometries=tuple(
        replace(mesh, vertices=vertices, triangle_indices=triangles, normals=((0., 0., 1.),) * sides)
        if mesh.id == "analysis-left-mesh" else mesh for mesh in scene.geometries))


def _descriptors(scene):
    """Resolve the first group through the same typed envelope as downstream consumers."""
    source, *_ = trend.build_group_trend_alignment_envelopes_from_retained_facts(scene, **_options(scene))
    assert source.raw_status is FieldResultStatus.COMPUTED
    return {row.channel: row.observation["descriptor"] for row in source.value["channels"]}


def _centroid_pair(offset, turn, unit):
    """Place two equal Analysis patches symmetrically about the origin in either unit."""
    scene = _typed_scene(add_right_to_left_group=True)
    scale = {"m": 1., "mm": 1000.}[unit]
    context = replace(scene.context, source_length_unit=unit, analysis_length_unit=unit,
                      geometry_tolerance=1e-6 * scale, topology_tolerance=1e-6 * scale)
    meshes = []
    for mesh in scene.geometries:
        vertices = mesh.vertices
        if mesh.id.startswith("analysis-"):
            # Keep each patch large enough for reliable moments. Only the
            # distance between their centroids should test layout resolution.
            radius = -offset if mesh.id == "analysis-left-mesh" else offset
            dx, dy = radius * cos(radians(turn)), radius * sin(radians(turn))
            vertices = ((dx - .2, dy - .1, 0.), (dx + .2, dy - .1, 0.),
                        (dx + .2, dy + .1, 0.), (dx - .2, dy + .1, 0.))
        meshes.append(replace(mesh, units=unit, vertices=tuple(
            (x * scale, y * scale, z * scale) for x, y, z in vertices)))
    return replace(scene, context=context, geometries=tuple(meshes))


@pytest.mark.parametrize("turn", [0., 90., 137.])
@pytest.mark.parametrize("offset, defined", [(0., False), (.99e-6, False), (1.01e-6, True), (2e-4, True)])
def test_layout_axis_resolves_the_same_centroid_spread_in_metres_and_millimetres(offset, turn, defined):
    """The RMS centroid offset crosses the same one-micrometre threshold in both units."""
    axes = [_descriptors(_centroid_pair(offset, turn, unit))["layout_axis"] for unit in ("m", "mm")]
    assert axes[0]["direction_status"] == axes[1]["direction_status"]
    for axis in axes:
        if defined:
            assert axis["direction_status"] == "computed"
            assert axis["angle"] == pytest.approx(turn, abs=1e-8)
            assert axis["strength"] == pytest.approx(1.)
        else:
            assert axis["direction_status"] == "undefined"
            assert axis["angle"] is None and axis["strength"] is None


@pytest.mark.parametrize("turn", [0., 45., 117.])
@pytest.mark.parametrize("radius", [.01, 10., 1.e6])
def test_square_turns_with_projection_independent_of_size(turn, radius):
    """An orthogonal frame can be clear even when no single major axis dominates."""
    descriptors = _descriptors(_regular_projection(4, turn, radius))
    axis = descriptors["overall_group_axis"]
    assert axis["direction_status"] == "computed"
    assert axis["period_degrees"] == 90
    assert axis["angle"] == pytest.approx(turn % 90., abs=1e-8)
    assert axis["strength"] == 0.
    assert axis["frame_coherence"] == pytest.approx(1.)
    assert descriptors["layout_axis"]["direction_status"] == "undefined"


@pytest.mark.parametrize("sides", [6, 8, 64])
def test_no_direction_for_rotationally_balanced_projection(sides):
    """Higher rotational symmetry has no distinguished orthogonal frame."""
    axis = _descriptors(_regular_projection(sides, 13., 1.e4))["overall_group_axis"]
    assert axis["direction_status"] == "undefined"
    assert axis["angle"] is None and axis["strength"] is None


def test_new_moments_and_frame_invalidate_old_trend_recipe():
    """Local coordinates also affect long-axis results on far-translated geometry."""
    scene = _typed_scene()
    square = _regular_projection(4, 0., 10.)
    build = trend.build_group_trend_alignment_envelopes_from_retained_facts
    rectangle, sibling = build(scene, **_options(scene))
    frame, unchanged = build(square, **_options(square))
    assert unchanged.cache_identity == sibling.cache_identity
    assert rectangle.cache_identity["algorithm_version"] != "fixture/1"
    assert rectangle.cache_identity["algorithm_version"] == rectangle.provenance["algorithm_version"]
    assert frame.cache_identity["identity"] != rectangle.cache_identity["identity"]
    assert frame.cache_identity["algorithm_version"] == frame.provenance["algorithm_version"]
    assert frame == build(square, **_options(square))[0]


@pytest.mark.parametrize("frame", [False, True])
def test_layout_axis_invalidates_legacy_versions_once_per_handoff(frame):
    """Both the old and the new published version must round-trip to the same fresh identity."""
    scene = _regular_projection(4, 0., 10.) if frame else _typed_scene()
    build = trend.build_group_trend_alignment_envelopes_from_retained_facts
    envelope = build(scene, **_options(scene))[0]
    legacy = "fixture/1+local-moments/1" + ("+whole-group-frame/1" if frame else "")
    version = envelope.cache_identity["algorithm_version"]
    assert version != legacy
    assert version == envelope.provenance["algorithm_version"]
    for incoming in (legacy, version):
        replay = build(scene, **(_options(scene) | {"algorithm_version": incoming}))[0]
        assert replay.cache_identity == envelope.cache_identity


def test_multimember_arrangement_defines_frame_independently_of_member_axes():
    """Two adjacent rectangles form a square with a separate vertical layout axis."""
    scene = _typed_scene(add_right_to_left_group=True)
    meshes = []
    for mesh in scene.geometries:
        if mesh.id.startswith("analysis-"):
            bottom = 0. if mesh.id == "analysis-left-mesh" else 1.
            mesh = replace(mesh, vertices=((0., bottom, 0.), (2., bottom, 0.),
                                          (2., bottom + 1., 0.), (0., bottom + 1., 0.)))
        meshes.append(mesh)
    descriptors = _descriptors(replace(scene, geometries=tuple(meshes)))
    assert descriptors["overall_group_axis"]["angle"] == pytest.approx(0.)
    assert descriptors["overall_group_axis"]["strength"] == 0.
    assert descriptors["layout_axis"]["angle"] == pytest.approx(90.)
