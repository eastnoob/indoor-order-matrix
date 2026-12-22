"""Behavior regressions for ordinary wall Body use after direction extraction."""

from shapely.geometry import Polygon, box
from shapely.ops import unary_union
import pytest

from adapters.ifc_local_trend_geometry import prepare_wall_support_roster
from .test_group_local_trend_wall_geometry import _height_handoff_record


def _measure_body(record):
    """Measure the supplied wall with no additional domain-ring contacts."""
    wall, = prepare_wall_support_roster((record,), domain=box(-1., -1., 11., 2.), domain_ref="room")
    return wall


@pytest.mark.parametrize("rise", (0., 5e-13))
def test_outline_filter_does_not_discard_contact_height_extrema(rise):
    """The footprint omits slivers while vertical and nearly vertical faces still supply height."""
    record = _height_handoff_record("native_axis", False)
    mesh = record["mesh"]
    # A projected area of exactly 1e-12 outside the Body does not meet the
    # strict plan cutoff. Its remote apex is not part of the measured contact.
    mesh["vertices"] += ((1., 0., 0.), (3., 0., 0.), (2., -1e-12, 100.),
                         (4., .5, 0.), (6., .5, 0.), (5., .5 + rise, 7.5))
    mesh["faces"] += ((8, 9, 10), (11, 12, 13))
    wall = _measure_body(record)
    assert wall.height_m == pytest.approx(7.5)
    assert wall.coverage["height_source_ref"] == "wall-body"
    assert wall.supported_length_m == 10.


@pytest.mark.parametrize("change", ("missing_face", "shift", "extra_face", "unverified_outline"))
def test_height_refuses_nonmatching_material_even_at_small_area_difference(change):
    """Strict footprint equality must survive the plan filter and canonicalization."""
    record = _height_handoff_record("native_axis", False)
    mesh = record["mesh"]
    if change == "missing_face":
        # Neither the upper nor lower face supplies the second half of the plan.
        mesh["faces"] = mesh["faces"][::2]
    elif change == "shift":
        record["body_projection"]["geometry"] = box(1e-15, 0., 10., 1.)
    elif change == "extra_face":
        mesh["vertices"] += ((1., 0., 0.), (3., 0., 0.), (2., -1.1e-12, 5.))
        mesh["faces"] += ((8, 9, 10),)
    else:
        # A caller cannot supply the all-positive-face outline instead of the
        # official filtered one, even if its extra area is under 1e-12 m^2.
        tip = ((1., 0.), (3., 0.), (2., -5e-13))
        mesh["vertices"] += tuple((*point, 0.) for point in tip)
        mesh["faces"] += ((8, 9, 10),)
        record["body_projection"]["geometry"] = box(0., 0., 10., 1.).union(Polygon(tip))
    wall = _measure_body(record)
    assert wall.height_m is None
    assert wall.coverage["height_status"] == "not_available"
    assert wall.coverage["support_status"] == "computed"


@pytest.mark.parametrize("counts", ((12,), (12, 1)))
def test_per_mesh_verification_cannot_omit_or_silently_skip_a_source(counts):
    """A missing partition or a source with no footprint cannot prove whole-wall height."""
    record = _height_handoff_record("native_axis", False)
    mesh = record["mesh"]
    # The second mesh collapses to a line. Treating both sources as one
    # footprint would let its unchecked apex contribute to the first wall.
    mesh["vertices"] += ((1., .5, 0.), (3., .5, 0.), (2., .5, 100.))
    mesh["faces"] += ((8, 9, 10),)
    mesh["body_face_counts"] = counts
    assert _measure_body(record).height_m is None


def test_independent_wall_projection_preserves_a_hole_and_rejects_its_fill():
    """A valid interior void is physical evidence, not a rounding discrepancy."""
    from .test_ifc_wall_surface_pca import _extruded

    ring = ((0., 0.), (10., 0.), (10., 1.), (0., 1.))
    hole = ((2., .25), (8., .25), (8., .75), (2., .75))
    vertices, faces = _extruded(ring, height=3., holes=(hole,))
    record = _height_handoff_record("native_axis", False)
    record["mesh"].update(vertices=vertices, faces=faces)
    record["body_projection"]["geometry"] = Polygon(ring, (hole,))
    assert _measure_body(record).height_m == 3.
    record["body_projection"]["geometry"] = Polygon(ring)
    assert _measure_body(record).height_m is None


def test_independent_wall_projection_uses_the_plan_topology_retry(monkeypatch):
    """A failed face overlay must follow the same warned precision retry as the plan."""
    import shapely.ops
    from shapely.errors import GEOSException

    def fail_overlay(_faces):
        """Exercise the derived union retry without altering the source mesh."""
        raise GEOSException("TopologyException: controlled wall-face overlay")

    record = _height_handoff_record("native_axis", False)
    monkeypatch.setattr(shapely.ops, "unary_union", fail_overlay)
    with pytest.warns(RuntimeWarning, match="1e-12 plane-unit grid"):
        assert _measure_body(record).height_m == 4.5


def test_confirmed_multimesh_wall_preserves_the_actual_tilted_frame():
    """The official footprint and wall vertices must use the same unshifted plane coordinates."""
    from dataclasses import replace
    from shapely.geometry import mapping
    from ..adapters.ifc_local_trend_geometry import prepare_confirmed_wall_support_roster
    from ..features.confirmed_analysis_scope import ConfirmedAnalysisScope
    from ..features.scene_contract import AnalysisPlane, SourceObject
    from .test_confirmed_analysis_scope import _fixture, _mesh

    scene, _ = _fixture(empty=True)
    plane = AnalysisPlane("tilted", (2.9, 1.7, 1.), ((.6, .64, .48), (-.8, .48, .36), (0., -.6, .8)))
    lower = _mesh("lower", 1., 1., 3., 2.)
    upper = _mesh("upper", 5., 1., 7., 2.)
    upper = replace(upper, vertices=tuple((x, y, 4.5) for x, y, _ in upper.vertices))
    source = SourceObject("wall", source_role="wall", source_class="IfcWall", geometry_refs=(lower.id, upper.id))
    scene = replace(scene, context=replace(scene.context, analysis_plane=plane),
                    geometries=(*scene.geometries, lower, upper), source_objects=(*scene.source_objects, source))
    scope = ConfirmedAnalysisScope(scene, scene, scene.analysis_domain, (), mapping(box(-10., -10., 10., 10.)),
                                   (), (), {}, {}, "tilted-wall", True, "computed")
    direction = {"wall_id": source.id, "axis": {"kind": "line", "start": (-10., 0.), "end": (10., 0.)}}
    wall, = prepare_confirmed_wall_support_roster(scope, source_directions=(direction,))
    # The common up coordinate is -.6 * (y - 1.7) + .8 * (z - 1).
    assert wall.height_m == pytest.approx(.6 * (2. - 1.) + .8 * 4.5)
    assert wall.coverage["height_source_ref"] == "wall:body-mesh"


def test_rotated_native_axis_covers_exact_body_end_stations():
    """Normalization roundoff must not truncate an exactly bounded native wall."""
    body = Polygon(((0., 0.), (6., 8.), (2., 11.), (-4., 3.)))
    wall, = prepare_wall_support_roster(({
        "wall_id": "rotated",
        "axis": {"kind": "line", "start": (-2., 1.5), "end": (4., 9.5)},
        "body_projection": {"source_ref": "body", "geometry": body},
    },), domain=box(-10., -10., 20., 20.), domain_ref="room")
    assert wall.coverage["support_status"] == "computed"
    assert wall.supported_length_m == 10.


def test_concave_offset_body_contact_projects_without_axis_overlap():
    """A real offset wall surface supplies stations even when it is nonconvex."""
    body = Polygon(((0., 0.), (10., 0.), (10., 1.), (4., 1.), (4., .8), (0., 1.)))
    wall, = prepare_wall_support_roster(({
        "wall_id": "wall", "axis": {"kind": "line", "start": (0., -1.), "end": (10., -1.)},
        "body_projection": {"source_ref": "body", "geometry": body},
    },), domain=box(0., 0., 10., 10.), domain_ref="room")
    assert wall.coverage["support_status"] == "computed"
    assert wall.coverage["total_supported_length_m"] == 10.


def test_whole_height_body_boundary_supplies_window_stations():
    """An empty cut does not erase window sill/header material in the full Body."""
    record = _height_handoff_record("native_axis", False)
    # The selected floor slice can have no material although the full-height
    # wall has real material; full Body boundary contact is the support source.
    record = {**record, "physical_section": {"source_ref": "cut", "geometry": Polygon()}}
    wall, = prepare_wall_support_roster((record,), domain=box(0., 1., 10., 5.), domain_ref="room")
    assert wall.coverage["scope_status"] == "admitted"
    assert wall.coverage["support_status"] == "computed"
    assert wall.supported_length_m == 10.
    assert wall.height_m == 4.5


def test_partial_axis_support_does_not_skip_related_body_height():
    """A genuinely short axis limits support but not an independent height measurement."""
    record = _height_handoff_record("native_axis", False)
    record["axis"] = {"kind": "line", "start": (2., .5), "end": (8., .5)}
    wall, = prepare_wall_support_roster((record,), domain=box(-1., -1., 11., 2.), domain_ref="room")
    assert wall.coverage["support_status"] == "partial"
    assert wall.height_m == 4.5


@pytest.mark.parametrize("axis", (None, {"kind": "not_supported"},
                                  {"kind": "line", "start": (0., 0.), "end": (0., 0.)}))
def test_available_body_fallback_is_not_blocked_by_absent_or_bad_axis(axis):
    """Axis availability chooses the direction source instead of excluding the wall."""
    record = _height_handoff_record("strict_prism", False)
    record["axis"] = axis
    record["representation_failures"] = ({"reason": "native_axis_curve_unavailable"},)
    record.pop("cut_status")
    wall, = prepare_wall_support_roster((record,), domain=box(-1., -1., 11., 2.), domain_ref="room")
    assert wall.carriers
    assert wall.coverage["support_status"] == "computed"
    assert wall.height_m == 4.5
    assert wall.coverage["direction_source_diagnostics"]


def test_native_axis_takes_priority_over_body_estimated_direction():
    """A usable authored axis remains the direction source instead of a Body estimate."""
    from adapters.ifc_local_trend_geometry import read_ifc_wall_fact

    record = _height_handoff_record("native_axis", False)
    record["axis"] = {"kind": "line", "start": (0., 0.), "end": (0., 10.)}
    wall = read_ifc_wall_fact(record)
    assert wall.proof_identities == ("native_ifc_axis",)
    assert wall.carriers[0].tangent == (0., 1.)


@pytest.mark.parametrize("change", ("frame", "units", "source"))
def test_body_height_still_requires_the_same_source_frame_and_units(change):
    """Relaxing shape qualification does not substitute an unrelated height source."""
    record = _height_handoff_record("native_axis", False)
    if change == "frame":
        record["mesh"]["analysis_plane"] = {**record["analysis_plane"], "origin": (0., 0., 3.)}
    elif change == "units":
        record["mesh"]["units"] = "mm"
    else:
        record["mesh"]["body_projection_ref"] = "unrelated-body"
    wall, = prepare_wall_support_roster((record,), domain=box(-1., -1., 11., 2.), domain_ref="room")
    assert wall.carriers and wall.coverage["support_status"] == "computed"
    assert wall.height_m is None


def test_projected_body_union_preserves_true_gaps_and_does_not_double_count():
    """Full-height gaps survive while overlapping station projections receive one measure."""
    body = unary_union((box(0., 0., 3., 1.), box(7., 0., 10., 1.), box(0., 2., 3., 3.)))
    wall, = prepare_wall_support_roster(({
        "wall_id": "wall", "axis": {"kind": "line", "start": (0., -1.), "end": (10., -1.)},
        "body_projection": {"source_ref": "body", "geometry": body},
        "cut_status": "below_or_outside_cut",
    },), domain=box(-1., -1., 11., 4.), domain_ref="room")
    assert wall.coverage["support_status"] == "computed"
    assert wall.supported_length_m == 6.
    assert wall.support_coverage == .6
    assert [(item.start, item.end) for item in wall.support_intervals] == [(0., 3.), (7., 10.)]
