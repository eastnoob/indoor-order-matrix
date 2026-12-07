"""Behavior regressions for ordinary wall Body use after direction extraction."""

from shapely.geometry import Polygon, box
from shapely.ops import unary_union
import pytest

from adapters.ifc_local_trend_geometry import prepare_wall_support_roster
from .test_group_local_trend_wall_geometry import _height_handoff_record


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
