"""Focused contracts for immutable local-trend wall geometry facts."""

import pytest

from adapters.ifc_local_trend_geometry import (
    prepare_wall_support_roster,
    prove_strict_prism_axis,
    read_ifc_curve_entity,
    read_ifc_wall_fact,
)
from features.group_local_trend_wall_geometry import (
    AnalyticCircleCarrier,
    AnalyticLineCarrier,
    SupportInterval,
    canonicalize_support_intervals,
    support_intervals_for_rings,
)


def test_line_and_circle_carriers_are_serializable_and_finite():
    """Supported analytic carriers expose metric lengths without IFC proxies."""
    line = AnalyticLineCarrier((0.0, 0.0), (3.0, 4.0), "axis-1")
    circle = AnalyticCircleCarrier((0.0, 0.0), 2.0, 0.0, 6.283185307179586, "axis-2", periodic=True)
    assert line.length == 5.0
    assert circle.length > 12.5
    assert line.point_at(2.5) == (1.5, 2.0)


def test_duplicate_subdivided_support_does_not_increase_budget():
    """Reversed and subdivided source intervals are merged on one carrier."""
    intervals = canonicalize_support_intervals(
        (
            SupportInterval("axis", 0.0, 2.0, ("wall",)),
            SupportInterval("axis", 2.0, 5.0, ("wall",)),
            SupportInterval("axis", 1.0, 4.0, ("wall",)),
        )
    )
    assert len(intervals) == 1
    assert intervals[0].length == 5.0


def test_reversed_support_is_normalized_and_offset_carriers_stay_distinct():
    """Reversal is normalized on one exact carrier while offset carriers remain separate."""
    intervals = canonicalize_support_intervals(
        (
            SupportInterval("axis-a", 4.0, 1.0, ("wall",)),
            SupportInterval("axis-b", 0.0, 5.0, ("wall",)),
        )
    )
    assert [(item.carrier_ref, item.start, item.end) for item in intervals] == [
        ("axis-a", 1.0, 4.0),
        ("axis-b", 0.0, 5.0),
    ]
    assert intervals[0].contact_kind == "positive_length_reversed_source"


def test_unsupported_square_or_complex_wall_remains_missing():
    """A mesh without a source proof does not receive a guessed direction."""
    fact = read_ifc_wall_fact({"wall_id": "wall-1", "source_refs": ["wall-1"], "mesh": {"vertices": []}})
    assert fact.status == "not_available"
    assert fact.carriers == ()
    assert fact.failures[0]["reason"] == "unsupported_wall_direction"


def test_wall_fact_detaches_and_freezes_nested_records():
    """Wall facts expose immutable carrier and interval tuples."""
    fact = read_ifc_wall_fact(
        {"wall_id": "wall", "axis": {"kind": "line", "start": (0.0, 0.0), "end": (1.0, 0.0)}, "support_intervals": [{"carrier_ref": "wall", "start": 0.0, "end": 1.0}]}
    )
    assert isinstance(fact.carriers, tuple)
    assert isinstance(fact.support_intervals, tuple)
    assert fact.to_dict()["carriers"][0]["source_ref"] == "wall"


def test_point_contact_does_not_create_wall_support_interval():
    """A ring touching the carrier at one point contributes no length."""
    carrier = AnalyticLineCarrier((0.0, 0.0), (4.0, 0.0), "axis")
    intervals = support_intervals_for_rings(
        carrier,
        ({"ring_ref": "point", "points": ((4.0, 0.0), (4.0, 2.0))},),
    )
    assert intervals == ()


def test_mesh_prism_proof_checks_all_face_covers():
    """A triangulated rectangular prism yields one derived long-edge axis."""
    vertices = (
        (0.0, 0.0, 0.0), (4.0, 0.0, 0.0), (4.0, 1.0, 0.0), (0.0, 1.0, 0.0),
        (0.0, 0.0, 3.0), (4.0, 0.0, 3.0), (4.0, 1.0, 3.0), (0.0, 1.0, 3.0),
    )
    faces = (
        (0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6),
        (0, 4, 5), (0, 5, 1), (1, 5, 6), (1, 6, 2),
        (2, 6, 7), (2, 7, 3), (3, 7, 4), (3, 4, 0),
    )
    axis = prove_strict_prism_axis(vertices, faces, source_ref="wall")
    assert axis is not None
    assert axis.length == 4.0



def test_declarative_prism_flags_without_mesh_are_unavailable():
    """Caller assertions cannot substitute for actual vertex and face evidence."""
    fact = read_ifc_wall_fact({"wall_id": "declared", "prism_proof": {"kind": "upright_rectangular_prism", "face_count": 6, "all_faces_covered": True, "non_square": True, "longitudinal_endpoints": ((0.0, 0.0), (4.0, 0.0))}})
    assert fact.status == "not_available"


def test_zero_area_extra_face_rejects_prism():
    """A zero-area extra mesh face is an unsupported proof artifact."""
    vertices = ((0.0, 0.0, 0.0), (4.0, 0.0, 0.0), (4.0, 1.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 3.0), (4.0, 0.0, 3.0), (4.0, 1.0, 3.0), (0.0, 1.0, 3.0))
    faces = ((0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6), (0, 4, 5), (0, 5, 1), (1, 5, 6), (1, 6, 2), (2, 6, 7), (2, 7, 3), (3, 7, 4), (3, 4, 0), (0, 0, 0))
    assert prove_strict_prism_axis(vertices, faces, source_ref="wall") is None


def test_circle_trim_requires_finite_angles_and_exposes_tangent():
    """A trimmed circle stays finite and its tangent follows source sense."""
    class Circle:
        Radius = 2.0
        Position = type("Position", (), {"Location": type("Location", (), {"Coordinates": (1.0, 2.0)})()})()
        def is_a(self):
            """Declare the represented IFC circle class."""
            return "IfcCircle"
    class Trimmed:
        BasisCurve = Circle()
        Trim1 = (0.0,)
        Trim2 = (1.5707963267948966,)
        SenseAgreement = False
        def is_a(self):
            """Declare the represented IFC trimmed curve class."""
            return "IfcTrimmedCurve"
    carriers = read_ifc_curve_entity(Trimmed(), source_ref="trim")
    assert len(carriers) == 1
    assert carriers[0].periodic is False
    assert carriers[0].tangent_at(0.0) == (0.0, -1.0)


def test_multicarrier_omitted_support_mapping_stays_unresolved():
    """An omitted carrier reference cannot silently choose the first segment."""
    fact = read_ifc_wall_fact({"wall_id": "multi", "axis": {"kind": "polyline", "points": ((0.0, 0.0), (1.0, 0.0), (2.0, 0.0))}, "support_intervals": ({"start": 0.0, "end": 1.0},)})
    assert fact.status == "partial"
    assert any(item["reason"] == "unresolved_support_carrier_mapping" for item in fact.failures)




def test_thick_wall_contact_and_low_wall_use_different_source_geometry():
    """Body area and structural cut identify walls even when the axis misses every ring."""
    from shapely.geometry import Polygon, box, mapping

    domain = Polygon(((0, 0), (10, 0), (10, 10), (0, 10)),
                     [((3, 3), (7, 3), (7, 4), (3, 4))])

    def wall(identity, start, end, body, cut=None):
        """Supply exact original Body and optional selected-contour physical section."""
        return {"wall_id": identity, "axis": {"kind": "line", "start": start, "end": end},
                "body_projection": {"source_ref": f"{identity}:Body", "geometry": mapping(body)},
                **({"physical_section": {"source_ref": f"{identity}:cut", "geometry": mapping(cut)}}
                   if cut is not None else {"cut_status": "below_or_outside_cut"})}

    records = (
        wall("outer", (-2, -.5), (12, -.5), box(-2, -1, 12, 0), box(-2, -1, 12, 0)),
        wall("hole", (3, 3.5), (7, 3.5), box(3, 3, 7, 4), box(3, 3, 7, 4)),
        wall("low", (1, 6), (2, 6), box(1, 5.9, 2, 6.1)),
        wall("irrelevant", (10, -.5), (13, -.5), box(10, -1, 13, 0), box(10, -1, 13, 0)),
    )
    facts = {fact.wall_id: fact for fact in prepare_wall_support_roster(records, domain=domain, domain_ref="selected")}
    assert facts["outer"].supported_length_m == 10.0
    assert facts["outer"].support_intervals[0].start == 2.0
    assert facts["hole"].supported_length_m == 4.0
    assert facts["hole"].support_intervals[0].ring_refs == ("selected:polygon-0:hole-0",)
    assert facts["low"].supported_length_m == 1.0
    assert facts["low"].support_intervals[0].source_refs == ("low:Body",)
    assert facts["irrelevant"].coverage["scope_status"] == "excluded"
    assert not facts["irrelevant"].support_intervals


def test_ifc_indexed_line_arc_and_rotated_cartesian_trim():
    """Native STEP indices and rotated placement produce exact analytic carriers."""
    from math import pi
    import ifcopenshell
    import pytest

    source = ifcopenshell.file(schema="IFC4")
    pool = source.createIfcCartesianPointList2D(((0., 0.), (1., 0.), (2., 1.), (3., 0.)))
    indexed = source.createIfcIndexedPolyCurve(pool, (source.createIfcLineIndex((1, 2)),
                                                     source.createIfcArcIndex((2, 3, 4))), False)
    line, arc = read_ifc_curve_entity(indexed, source_ref="indexed")
    assert line.point_at(line.length) == (1., 0.)
    assert arc.length == pytest.approx(pi)
    assert arc.point_at(arc.length / 2) == pytest.approx((2., 1.))
    center = source.createIfcCartesianPoint((2., 3.))
    basis = source.createIfcCircle(source.createIfcAxis2Placement2D(center, source.createIfcDirection((0., 1.))), 2.)
    first = source.createIfcCartesianPoint((2., 5.))
    last = source.createIfcCartesianPoint((0., 3.))
    trim = source.createIfcTrimmedCurve(basis, (first,), (last,), True, "CARTESIAN")
    arc, = read_ifc_curve_entity(trim, source_ref="trimmed")
    assert arc.length == pytest.approx(pi)
    assert arc.point_at(0.) == pytest.approx((2., 5.))
    assert arc.point_at(arc.length) == pytest.approx((0., 3.))


def test_original_wall_unions_different_ids_on_same_line_and_periodic_seam():
    """Split, reversed and overlapping same-line carriers cannot earn extra coverage."""
    from math import pi
    import pytest

    fact = read_ifc_wall_fact({"wall_id": "w", "axis": {"kind": "polyline", "points": ((0, 0), (3, 0), (1, 0), (5, 0))},
                              "support_intervals": tuple({"carrier_ref": f"w:segment-{index}", "start": 0., "end": length}
                                                         for index, length in enumerate((3., 2., 4.)))})
    assert fact.supported_length_m == 5.0
    assert len(fact.carriers) == 1
    circle = read_ifc_wall_fact({"wall_id": "round", "axis": {"kind": "circle", "center": (0., 0.), "radius": 1.,
                                "start_angle": 0., "end_angle": 2 * pi, "periodic": True},
                                "support_intervals": ({"carrier_ref": "round", "start": 2 * pi - .5, "end": 2 * pi + .5},)})
    assert circle.supported_length_m == pytest.approx(1.0)
    assert circle.envelope_length_m == pytest.approx(1.0)


def test_native_axis_sources_and_composite_items_keep_representation_failure():
    """Native representation extraction keeps its placement and rejects a partial Axis."""
    from types import SimpleNamespace
    import ifcopenshell
    from adapters.ifc_local_trend_geometry import read_ifc_wall_axis
    from .test_group_form_scale_ifc import fake_rep

    source = ifcopenshell.file(schema="IFC4")
    first, last = map(source.createIfcCartesianPoint, ((0., 0., 0.), (3., 0., 0.)))
    polyline = source.createIfcPolyline((first, last))
    segment = source.createIfcCompositeCurveSegment("DISCONTINUOUS", False, polyline)
    wrapped = source.createIfcCompositeCurve((segment,), False)
    context = fake_rep(21, "Axis").ContextOfItems
    axis = SimpleNamespace(RepresentationIdentifier="Axis", id=lambda: 42, Items=(wrapped,), ContextOfItems=context)
    entity = SimpleNamespace(Representation=SimpleNamespace(Representations=(axis,)))
    placement = ((0., -1., 0., 20.), (1., 0., 0., 5.), (0., 0., 1., 0.), (0., 0., 0., 1.))
    evidence = read_ifc_wall_axis(entity, wall_id="wall", length_scale=.5, world_transform=placement, plane=None)
    line, = evidence["axis"]
    assert line.start == (20., 6.5)
    assert line.end == (20., 5.)
    assert "ifc-step:42" in evidence["source_refs"]
    axis.Items += (first,)
    rejected = read_ifc_wall_axis(entity, wall_id="wall", length_scale=.5, world_transform=placement, plane=None)
    assert not rejected["axis"]
    assert "IfcCartesianPoint" in rejected["representation_failures"][0]["detail"]
    assert rejected["coverage"]["native_axis_parts"][0]["carriers"]


def test_strict_prism_mesh_rejects_square_and_retains_a_rotated_box():
    """A rotated true box reaches the proof without admitting square or internal face extras."""
    vertices = ((0., 0., 0.), (4., 0., 0.), (4., 1., 0.), (0., 1., 0.),
                (0., 0., 3.), (4., 0., 3.), (4., 1., 3.), (0., 1., 3.))
    faces = ((0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))
    rotated = tuple((3 * x - 4 * y, 4 * x + 3 * y, z) for x, y, z in vertices)
    assert prove_strict_prism_axis(rotated, faces, source_ref="wall").length == 20.0
    assert prove_strict_prism_axis(rotated, (*faces, (0, 1, 6)), source_ref="wall") is None
    square = tuple((x / 4, y, z) for x, y, z in vertices)
    assert prove_strict_prism_axis(square, faces, source_ref="wall") is None
    plane = _world_xy_plane()
    record = {"wall_id": "wall", "analysis_plane": plane,
              "mesh": {"vertices": vertices, "faces": faces, "source_ref": "wall-body", "units": "m", "analysis_plane": plane},
              "support_intervals": ({"carrier_ref": "wall-body", "full_carrier": True},)}
    fact = read_ifc_wall_fact(record)
    assert fact.height_m == 3.0
    assert fact.proof_identities == ("derived_prismatic_wall_longitudinal_axis",)
    assert fact.support_intervals[0].contact_kind == "full_finite_carrier"


def test_confirmed_body_and_selected_b4_source_are_bound_to_same_original_wall():
    """The source owner supplies actual Body and selected-cut geometry without enrolling connected aliases."""
    from dataclasses import replace
    from shapely.geometry import box, mapping
    from ..adapters.ifc_local_trend_geometry import prepare_confirmed_wall_support_roster
    from ..features.confirmed_analysis_scope import ConfirmedAnalysisScope
    from ..features.scene_contract import SourceObject
    from .test_confirmed_analysis_scope import _fixture, _mesh

    scene, _ = _fixture(empty=True)
    outer = _mesh("outer-body", -2, -1, 12, 0)
    point = _mesh("point-body", 10, -1, 13, 0)
    walls = (SourceObject("wall", source_role="wall", source_class="IfcWall", geometry_refs=(outer.id,)),
             SourceObject("extension", source_role="wall", source_class="IfcWall", geometry_refs=(point.id,)))
    domain = replace(scene.analysis_domain, selection_method="explicit_session_confirmation_of_inferred_candidate")
    scene = replace(scene, analysis_domain=domain, geometries=(*scene.geometries, outer, point),
                    source_objects=(*scene.source_objects, *walls))
    polygon = mapping(box(0, 0, 10, 10))
    scope = ConfirmedAnalysisScope(scene, scene, domain, (), polygon, (), (),
                                   {"candidate_version_id": "inferred:S4:fixture"}, {}, "fixture-scope", True, "computed")
    cuts = {"request": {"analysis_plane": scene.context.analysis_plane.to_dict()},
            "enclosure_contours": [{"id": "C4", "scope_ref": "S4", "geometry": {"geojson": polygon}}],
            "sources": [{"source_ref": wall.id, "kind": "wall", "section_qualified": True,
                         "source": wall.to_dict(), "physical_section": {"geojson": mapping(box(*bounds))}}
                        for wall, bounds in zip(walls, ((-2, -1, 12, 0), (10, -1, 13, 0)))]}
    native = {"wall_id": "wall", "axis": {"kind": "line", "start": (-2, -.5), "end": (12, -.5)}}
    facts = {fact.wall_id: fact for fact in prepare_confirmed_wall_support_roster(scope, source_directions=(native,), enclosure=cuts)}
    assert facts["wall"].coverage["contour_ref"] == "C4"
    assert facts["wall"].supported_length_m == 10.
    assert facts["wall"].support_intervals[0].source_refs == ("wall:B4:C4:physical-section", "wall:whole-height-body")
    assert facts["extension"].coverage["scope_status"] == "excluded"
    cuts["enclosure_contours"][0]["geometry"]["geojson"] = mapping(box(0, 0, 9, 10))
    changed = {fact.wall_id: fact for fact in prepare_confirmed_wall_support_roster(scope, source_directions=(native,), enclosure=cuts)}
    assert changed["wall"].coverage["scope_status"] == "admitted"
    assert changed["wall"].supported_length_m == 10.
    assert changed["wall"].support_intervals[0].source_refs == ("wall:whole-height-body",)


def test_curved_support_requires_a_source_bound_longitudinal_patch():
    """Keep verified finite arc containment separate from physical station correspondence."""
    from math import pi
    import pytest
    from shapely.geometry import box, mapping

    patch = mapping(box(-2.5, -2.5, 2.5, 2.5))
    record = {"wall_id": "curved", "cut_status": "below_or_outside_cut",
              "axis": {"kind": "circular_arc", "center": (0., 0.), "radius": 2.,
                       "start_angle": 0., "end_angle": pi / 2},
              "height_m": 2.0, "height_source_ref": "body:height:patch-a",
              "body_projection": {"source_ref": "curved:body", "geometry": patch},
              "support_witnesses": ({"source_ref": "curved:body", "source_mapping_ref": "swept:generating-arc",
                                     "physical_patch": {"source_ref": "patch-a", "geometry": patch},
                                     "carrier_ref": "curved", "full_carrier": True},)}
    domain = box(-3, -3, 3, 3)
    fact, = prepare_wall_support_roster((record,), domain=domain, domain_ref="domain")
    assert fact.status == "partial"
    assert fact.supported_length_m == 0.
    diagnostic, = fact.coverage["contacts"][0]["station_locus_diagnostics"]
    assert diagnostic["proof"] == "retained_circle_extent"
    assert diagnostic["analytic_interval"]["end"] == pytest.approx(pi)
    assert diagnostic["analytic_interval"]["source_refs"] == ("curved:body", "patch-a", "swept:generating-arc")
    assert fact.height_m is None
    witness = dict(record["support_witnesses"][0])
    witness.pop("source_mapping_ref")
    fact, = prepare_wall_support_roster(({**record, "support_witnesses": (witness,)},),
                                       domain=domain, domain_ref="domain")
    assert fact.status == "partial"
    assert fact.support_intervals == ()
    assert fact.carriers[0].tangent_at(0.0) == (0., 1.)


def test_trimmed_ifc_line_honors_source_parameters_and_orientation():
    """A finite reversed line uses the source vector magnitude and signed trim order."""
    import ifcopenshell

    source = ifcopenshell.file(schema="IFC4")
    origin = source.createIfcCartesianPoint((1., 2.))
    vector = source.createIfcVector(source.createIfcDirection((1., 0.)), 2.)
    line = source.createIfcLine(origin, vector)
    first = source.createIfcParameterValue(4.)
    last = source.createIfcParameterValue(1.)
    trimmed = source.createIfcTrimmedCurve(line, (first,), (last,), False, "PARAMETER")
    carrier, = read_ifc_curve_entity(trimmed, source_ref="trimmed-line", length_scale=.5)
    assert carrier.start == (4.5, 1.)
    assert carrier.end == (1.5, 1.)
    assert (carrier.parameter_start, carrier.parameter_end, carrier.parameter_sense) == (1., 4., -1)
    assert carrier.tangent_at(carrier.length) == (-1., 0.)


def test_same_direction_offset_segments_remain_distinct_wall_carriers():
    """Two physically distinct parallel branches of one source cannot be merged by angle."""
    axis = (AnalyticLineCarrier((0., 0.), (4., 0.), "a"), AnalyticLineCarrier((4., 1.), (0., 1.), "b"))
    fact = read_ifc_wall_fact({"wall_id": "w", "axis": axis,
        "support_intervals": ({"carrier_ref": "a", "full_carrier": True}, {"carrier_ref": "b", "full_carrier": True})})
    assert len(fact.carriers) == 2
    assert fact.supported_length_m == 8.
    assert fact.support_coverage == 1.


def test_short_axis_cannot_claim_complete_longitudinal_wall_contact():
    """Retain the proven stations and expose an uncovered section of the physical contact."""
    from math import nextafter

    from shapely.geometry import box

    record = {"wall_id": "short", "axis": {"kind": "line", "start": (2., -.5), "end": (8., -.5)},
              "height_m": 3., "body_projection": {"source_ref": "body", "geometry": box(0., -1., 10., 0.)},
              "physical_section": {"source_ref": "cut", "geometry": box(0., -1., 10., 0.)}}
    fact, = prepare_wall_support_roster((record,), domain=box(0., 0., 10., 10.), domain_ref="confirmed")
    assert fact.supported_length_m == 6.
    assert fact.status == "partial"
    assert fact.coverage["support_status"] == "partial"
    assert any(failure["reason"] == "partial_source_contact_mapping" for failure in fact.failures)
    end = nextafter(10., 0.)
    almost_full, = prepare_wall_support_roster(({**record, "axis": {"kind": "line", "start": (0., -.5), "end": (end, -.5)}},),
                                               domain=box(0., 0., 10., 10.), domain_ref="confirmed")
    assert almost_full.supported_length_m == end
    assert almost_full.coverage["support_status"] == "partial"


def _box_faces():
    """Return the six outward face covers of an eight-vertex rectangular Body."""
    return ((0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))


def _box_vertices(y, height):
    """Return a 10 m long upright Body occupying a given lateral strip."""
    return tuple((x, lateral, z) for z in (0., height)
                 for x, lateral in ((0., y), (10., y), (10., y + 1.), (0., y + 1.)))


def _world_xy_plane():
    """Return a serialized common-up frame for the controlled source records."""
    from features.scene_contract import AnalysisPlane

    return AnalysisPlane("frame", (0., 0., 0.), ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.))).to_dict()


def _height_handoff_record(direction, numpy_coordinates):
    """Build a closed source Body with an analytic 4.5 m related height."""
    import numpy as np
    from shapely.geometry import box

    plane = _world_xy_plane()
    vertices = _box_vertices(0., 4.5)
    if numpy_coordinates:
        vertices = tuple(tuple(np.float64(value) for value in point) for point in vertices)
    faces = tuple(triangle for a, b, c, d in _box_faces() for triangle in ((a, b, c), (a, c, d)))
    record = {
        "wall_id": "height-wall", "cut_status": "below_or_outside_cut", "analysis_plane": plane,
        "body_projection": {"source_ref": "body", "geometry": box(0., 0., 10., 1.)},
        "mesh": {"vertices": vertices, "faces": faces, "source_ref": "wall-body",
                 "body_projection_ref": "body", "units": "m", "analysis_plane": plane},
        "coverage": {"scope_content_fingerprint": "height-fixture"},
    }
    if direction == "native_axis":
        record["axis"] = {"kind": "line", "start": (0., .5), "end": (10., .5)}
    return record


def _height_handoff_result(wall):
    """Exercise the public numerical kernel on the producer's exact wall fact."""
    from features.confirmed_analysis_scope import ConfirmedAnalysisScope, GroupScopeAdmission
    from features.group_local_trend_adaptation import calculate_local_trend_adaptation
    from features.group_local_trend_inputs import GroupLocalTrendFact
    from features.scene_contract import AnalysisDomain

    group = GroupLocalTrendFact(
        "height-group", ("height-member",), "computed", {"angle": 0., "direction_status": "computed"},
        (5., 1.5), (5., 1.5), 2., 2., 2., 2., 1.,
        {"scope_content_fingerprint": "height-fixture", "geometry_complete": True,
         "mean_is_complete": True, "centroid_source_ref": "group-body"},
    )
    scope = ConfirmedAnalysisScope(
        None, None, AnalysisDomain("height-room", (), None, "explicit"), (), {}, (group.group_id,),
        (GroupScopeAdmission(group.group_id, group.member_ids, "admitted", None),),
        {"admitted_group_ids": (group.group_id,)}, {}, "height-fixture", True, "computed",
    )
    return calculate_local_trend_adaptation(scope, (group,), (wall,)).to_dict()


@pytest.mark.parametrize("direction", ("native_axis", "strict_prism"))
@pytest.mark.parametrize("numpy_coordinates", (False, True))
def test_proved_wall_height_enters_the_public_kernel_budget(direction, numpy_coordinates):
    """Preserve proved related height across native and Body-prism direction handoffs."""
    from shapely.geometry import box

    wall, = prepare_wall_support_roster(
        (_height_handoff_record(direction, numpy_coordinates),),
        domain=box(-1., -1., 11., 2.), domain_ref="height-room",
    )
    assert wall.coverage["support_status"] == "computed"
    assert wall.coverage["height_status"] == "computed"
    assert wall.height_m == 4.5
    result = _height_handoff_result(wall)
    row, = result["group_walls"]
    assert row["budget"]["status"] == "computed", row["budget"]
    assert row["budget"]["value"] > 0
    assert row["contribution"]["denominator"]["value"] > 0
    assert result["height_scale"]["value"] == 3.25
    assert type(wall.height_m) is float
    for mode in ("A", "B"):
        reading = result["nodes"][0]["wall"][mode]
        assert reading["status"] == "computed"
        assert reading["value"] == pytest.approx(1., abs=2.e-6)
        assert reading["bounds"][0] <= 1. <= reading["bounds"][1]


@pytest.mark.parametrize("numpy_coordinates", (False, True))
def test_proved_prism_height_without_domain_uses_the_same_scalar_boundary(numpy_coordinates):
    """Normalize the alternate uniform-prism span before any numerical handoff."""
    from dataclasses import replace

    record = _height_handoff_record("strict_prism", numpy_coordinates)
    fact = read_ifc_wall_fact({**record, "support_intervals": ({"carrier_ref": "wall-body", "full_carrier": True},)})
    assert fact.height_m == 4.5
    assert fact.coverage["height_proof"] == "uniform_up_span_of_proved_prism_in_supplied_common_frame"
    # Bind the already proved intrinsic fact to the controlled kernel fixture.
    wall = replace(fact, coverage={**fact.coverage, "domain_ref": "height-room"})
    row, = _height_handoff_result(wall)["group_walls"]
    assert row["budget"]["status"] == "computed", row["budget"]
    assert row["budget"]["value"] > 0
    assert type(fact.height_m) is float


@pytest.mark.parametrize("invalid", (True, "4.5", float("nan"), float("inf")))
@pytest.mark.parametrize("with_domain", (False, True))
def test_height_scalar_normalization_does_not_repair_invalid_source_coordinates(invalid, with_domain):
    """Only proved geometry reaches normalization; malformed source scalars remain refused."""
    from shapely.geometry import box

    record = _height_handoff_record("native_axis" if with_domain else "strict_prism", False)
    vertices = list(record["mesh"]["vertices"])
    vertices[4] = (*vertices[4][:2], invalid)
    record["mesh"] = {**record["mesh"], "vertices": tuple(vertices)}
    if with_domain:
        fact, = prepare_wall_support_roster((record,), domain=box(-1., -1., 11., 2.), domain_ref="height-room")
    else:
        fact = read_ifc_wall_fact({**record, "support_intervals": ({"carrier_ref": "wall-body", "full_carrier": True},)})
    assert fact.height_m is None
    assert fact.coverage["height_status"] == "not_available"
    assert fact.coverage["height_proof"] is None


def test_finite_prism_coordinates_cannot_publish_an_overflowed_height_span():
    """Withhold a derived nonfinite span even when each source elevation is finite."""
    record = _height_handoff_record("strict_prism", False)
    record["mesh"] = {**record["mesh"], "vertices": tuple(
        (x, y, 1.e308 if z else -1.e308) for x, y, z in record["mesh"]["vertices"]
    )}
    fact = read_ifc_wall_fact({**record, "support_intervals": ({"carrier_ref": "wall-body", "full_carrier": True},)})
    assert fact.carriers
    assert fact.height_m is None
    assert fact.coverage["height_status"] == "not_available"
    assert fact.coverage["height_proof"] is None


def test_height_scalar_policy_invalidates_a_legacy_numpy_height_cache(tmp_path):
    """A scalar normalization fix must not reuse an old canonically identical bad result."""
    from dataclasses import replace
    import numpy as np
    from shapely.geometry import box

    from .test_group_local_trend_evidence_package import _FixtureOwner, _api, _rows, _run

    produced, = prepare_wall_support_roster(
        (_height_handoff_record("native_axis", True),),
        domain=box(-1., -1., 11., 2.), domain_ref="height-room",
    )
    policy = produced.coverage.get("height_scalar_policy")
    api = _api()
    owner = _FixtureOwner(api)

    def legacy_height(inputs):
        """Reproduce the old producer's NumPy scalar without its new provenance policy."""
        wall, = inputs.walls
        return replace(inputs, walls=(replace(wall, height_m=np.float64(produced.height_m)),))

    def current_height(inputs):
        """Bind the normalized scalar and its actual producer policy in the current facts."""
        wall, = inputs.walls
        coverage = wall.coverage if policy is None else {**wall.coverage, "height_scalar_policy": policy}
        return replace(inputs, walls=(replace(wall, height_m=produced.height_m,
            coverage=coverage),))

    cache = tmp_path / "height-policy-cache.json"
    owner.adjust = legacy_height
    old = _run(api, owner, cache_path=cache)
    assert not old["cache_hit"]
    channel = api.group_wall_channel("north_wall", "diagnostics")
    old_rows = [row.observation for (_, _, key), row in _rows(old["raw_output"]).items() if key == channel]
    assert old_rows and all(row["budget"]["reasons"] == ("height:invalid",) for row in old_rows)
    owner.adjust = current_height
    current = _run(api, owner, cache_path=cache)
    assert current["cache_key"] != old["cache_key"]
    assert not current["cache_hit"]
    current_rows = [row.observation for (_, _, key), row in _rows(current["raw_output"]).items() if key == channel]
    assert current_rows and all(row["budget"]["value"] > 0 for row in current_rows)
    assert _run(api, owner, cache_path=cache)["cache_hit"]
    assert policy == "proved_finite_builtin_float/1"


def test_invalid_face_indices_do_not_qualify_a_wall_prism():
    """The scalar adapter must not repair fractional, Boolean or textual source indices."""
    for invalid in (.25, False, "0"):
        faces = _box_faces()
        bad_faces = ((invalid, *faces[0][1:]), *faces[1:])
        fact = read_ifc_wall_fact({"wall_id": "prism", "mesh": {"vertices": _box_vertices(0., 2.), "faces": bad_faces}})
        assert fact.carriers == (), repr(invalid)
        assert any(issue["reason"] == "unsupported_wall_direction" for issue in fact.failures)


def test_curved_patch_contact_does_not_prove_unrelated_or_unclipped_stations():
    """A labelled patch cannot transfer its full stations from a small domain contact."""
    from math import pi
    from shapely.geometry import box

    patch = box(0, 0, 10, 2)
    for center in ((100., 100.), (0., 0.)):
        fact, = prepare_wall_support_roster(({
            "wall_id": "curve", "cut_status": "below_or_outside_cut",
            "axis": {"kind": "circular_arc", "center": center, "radius": 1., "start_angle": 0., "end_angle": pi / 2},
            "body_projection": {"source_ref": "body", "geometry": patch},
            "height_m": 3., "height_source_ref": "height",
            "support_witnesses": ({"source_ref": "body", "source_mapping_ref": "opaque-unverified-ref",
                                   "physical_patch": {"source_ref": "patch", "geometry": patch},
                                   "carrier_ref": "curve", "full_carrier": True},),
        },), domain=box(0, 0, 1, 2), domain_ref="domain")
        assert fact.coverage["scope_status"] == "admitted"
        assert fact.coverage["contacts"][0]["physical_contacts"]
        assert fact.support_intervals == ()
        assert fact.coverage["support_status"] == "not_available"


def test_wall_height_excludes_laterally_unrelated_body_at_the_same_stations():
    """Only the actual domain-related Body may contribute height extrema."""
    from shapely.geometry import box
    from shapely.ops import unary_union

    body = unary_union((box(0, 0, 10, 1), box(0, 20, 10, 21)))
    faces = tuple(triangle for a, b, c, d in _box_faces() for triangle in ((a, b, c), (a, c, d)))
    plane = _world_xy_plane()
    record = {
        "wall_id": "w", "cut_status": "below_or_outside_cut",
        "analysis_plane": plane,
        "axis": {"kind": "line", "start": (0., .5), "end": (10., .5)},
        "body_projection": {"source_ref": "body", "geometry": body},
        "mesh": {"vertices": (*_box_vertices(0., 2.), *_box_vertices(20., 20.)),
                 "faces": (*faces, *(tuple(index + 8 for index in face) for face in faces)),
                 "source_ref": "wall-body", "body_projection_ref": "body", "units": "m", "analysis_plane": plane},
    }
    domain = box(-1, -1, 11, 2)
    fact, = prepare_wall_support_roster((record,), domain=domain, domain_ref="domain")
    assert fact.supported_length_m == 10.
    assert fact.height_m == 2.
    assert fact.coverage["height_proof"] == "common_up_on_mapped_physical_body"
    open_body = {**record["mesh"], "faces": record["mesh"]["faces"][1:]}
    incomplete, = prepare_wall_support_roster(({**record, "mesh": open_body},), domain=domain, domain_ref="domain")
    assert incomplete.height_m == 2.
    assert incomplete.coverage["height_measurement"] == "related_source_surface_up_span"
    assert incomplete.coverage["support_status"] == "computed"


def test_wall_height_number_or_complete_body_label_do_not_prove_height():
    """Neither a caller's height scalar nor an unframed mesh marker proves related height."""
    record = {"wall_id": "w", "axis": {"kind": "line", "start": (0., .5), "end": (10., .5)},
              "support_intervals": ({"carrier_ref": "w", "full_carrier": True},), "height_m": 3.}
    for extra in ({}, {"height_source_ref": "opaque"}, {"mesh": {
        "vertices": _box_vertices(0., 2.), "faces": _box_faces(), "complete_source_body": True,
    }}):
        fact = read_ifc_wall_fact({**record, **extra})
        assert fact.height_m is None
        assert fact.coverage["height_status"] == "not_available"


def test_identical_very_short_finite_circle_support_preserves_binary_extent():
    """Duplicate genuine short arcs retain their source length and endpoint."""
    from features.group_local_trend_wall_geometry import canonicalize_wall_support

    for span in (1.e-16, 1.e-15):
        carriers = tuple(AnalyticCircleCarrier((0., 0.), 1., 0., span, ref) for ref in ("arc-a", "arc-b"))
        intervals = tuple(SupportInterval(item.source_ref, 0., item.length, (item.source_ref,)) for item in carriers)
        (axis,), (support,) = canonicalize_wall_support(carriers, intervals)
        assert axis.length == span
        assert support.length == span
        assert axis.point_at(axis.length) == carriers[0].point_at(carriers[0].length)
        assert support.source_refs == ("arc-a", "arc-b")


def test_short_subdivided_circle_crosses_seam_without_destroying_support():
    """Unite small positive spans across the seam without a period-sized subtraction."""
    from features.group_local_trend_wall_geometry import canonicalize_wall_support

    span = 1.e-16
    carriers = (AnalyticCircleCarrier((0., 0.), 1., -span, 0., "left"),
                AnalyticCircleCarrier((0., 0.), 1., 0., span, "right"))
    intervals = tuple(SupportInterval(item.source_ref, 0., item.length, (item.source_ref,)) for item in carriers)
    (axis,), (support,) = canonicalize_wall_support(carriers, intervals)
    assert axis.length == 2 * span
    assert (support.start, support.end) == (0., 2 * span)
    assert axis.start_angle == -span
    assert axis.end_angle == span


def test_periodic_circle_containment_only_proves_locus_inside_patch():
    """Containment preserves the curve diagnostic and leaves physical station coverage unresolved."""
    from shapely import from_wkt
    from shapely.geometry import box

    patch = box(-100, -100, 100, 100)
    fact, = prepare_wall_support_roster(({
        "wall_id": "curve", "cut_status": "below_or_outside_cut",
        "axis": (AnalyticCircleCarrier((0., 0.), 1., 0., 0., "circle", periodic=True),),
        "body_projection": {"source_ref": "body", "geometry": patch},
        "support_witnesses": ({"source_ref": "body", "source_mapping_ref": "opaque",
                               "physical_patch": {"source_ref": "patch", "geometry": patch},
                               "carrier_ref": "circle", "full_carrier": True},),
    },), domain=box(-101, -101, 101, 101), domain_ref="domain")
    assert fact.coverage["support_status"] == "not_available"
    assert fact.coverage["total_supported_length_m"] is None
    assert fact.support_intervals == ()
    assert fact.carriers[0].tangent_at(0.) == (0., 1.)
    contact, = fact.coverage["contacts"]
    physical_contact, = contact["physical_contacts"]
    assert from_wkt(physical_contact).equals(patch)
    assert contact["station_locus_diagnostics"][0]["proof"] == "retained_circle_extent"


def test_mixed_carriers_preserve_direct_line_contact_as_partial_support():
    """Measure the retained straight overlap even when the arc has no physical correspondence."""
    from shapely.geometry import box

    body = box(0, 0, 10, 1)
    domain = box(-1, -1, 11, 2)
    line = AnalyticLineCarrier((0., .5), (10., .5), "line")
    arc = AnalyticCircleCarrier((30., 30.), 1., 0., 1., "arc")
    witness = {"source_ref": "body", "source_mapping_ref": "declared-line-source",
               "physical_patch": {"source_ref": "same-body", "geometry": body},
               "carrier_ref": "line", "full_carrier": True}
    record = {"wall_id": "mixed", "cut_status": "below_or_outside_cut",
              "axis": (line, arc), "body_projection": {"source_ref": "body", "geometry": body}}

    # The overlap is independently observable with or without the supplied patch witness.
    for witnesses in ((witness,), ()):
        fact, = prepare_wall_support_roster(({**record, "support_witnesses": witnesses},),
                                          domain=domain, domain_ref="domain")
        assert fact.supported_length_m == 10.
        assert fact.coverage["support_status"] == "partial"
        assert fact.coverage["total_supported_length_m"] is None
        assert fact.envelope_length_m is None and fact.support_coverage is None
        support, = fact.coverage["original_support_intervals"]
        assert support["carrier_ref"] == "line"
        assert support["source_refs"] == ("body",)
        contact, = fact.coverage["contacts"]
        component, = contact["component_mappings"]
        assert component["mapping_status"] == "partial"
        assert component["source_support_intervals"] == (support,)
        assert tuple(item["proof"] for item in contact["station_locus_diagnostics"]) == (
            ("retained_line_segment",) if witnesses else ()
        )

    line_only, = prepare_wall_support_roster(({**record, "axis": (line,)},),
                                             domain=domain, domain_ref="domain")
    assert line_only.coverage["support_status"] == "computed"
    assert line_only.coverage["total_supported_length_m"] == 10.


def test_detached_contacts_at_the_same_stations_share_one_projected_length():
    """Project both related source components while counting overlapping stations once."""
    from shapely.geometry import box
    from shapely.ops import unary_union

    strips = (box(0, 0, 10, 1), box(0, 20, 10, 21))
    fact, = prepare_wall_support_roster(({
        "wall_id": "split", "cut_status": "below_or_outside_cut",
        "axis": {"kind": "line", "start": (0., .5), "end": (10., .5)},
        "body_projection": {"source_ref": "body", "geometry": unary_union(strips)},
    },), domain=box(-1, -1, 11, 22), domain_ref="domain")
    assert fact.coverage["support_status"] == "computed"
    assert fact.supported_length_m == 10.
    assert fact.coverage["total_supported_length_m"] == 10.
    assert fact.envelope_length_m == 10. and fact.support_coverage == 1.
    contact, = fact.coverage["contacts"]
    assert len(contact["physical_contacts"]) == 2
    assert all(piece["mapping_status"] == "computed" for piece in contact["component_mappings"])
    assert not any(issue["reason"] == "partial_source_contact_mapping" for issue in fact.failures)


def test_concave_body_projects_only_related_material_stations():
    """Nonconvex material supplies a projection without bridging longitudinal gaps."""
    from shapely.geometry import box
    from shapely.ops import unary_union

    body = unary_union((box(0, 0, 10, 1), box(0, 20, 10, 21), box(0, 1, 1, 20)))
    fact, = prepare_wall_support_roster(({
        "wall_id": "fork", "cut_status": "below_or_outside_cut",
        "axis": {"kind": "line", "start": (0., .5), "end": (10., .5)},
        "body_projection": {"source_ref": "body", "geometry": body},
    },), domain=box(2, -1, 11, 22), domain_ref="domain")
    assert fact.supported_length_m == 8.
    assert fact.coverage["support_status"] == "computed"
    assert all(piece["mapping_status"] == "computed"
               for piece in fact.coverage["contacts"][0]["component_mappings"])


def test_surface_height_retains_zero_span_but_rejects_duplicate_triangles():
    """Publish actual zero height as a degenerate fact while rejecting duplicated input faces."""
    from shapely.geometry import Polygon, box

    plane = _world_xy_plane()
    triangle = ((0., 0., 0.), (10., 0., 0.), (0., 1., 0.))
    projected_triangle = Polygon(tuple(point[:2] for point in triangle))
    solid_faces = tuple(face for a, b, c, d in _box_faces() for face in ((a, b, c), (a, c, d)))
    specimens = (
        (projected_triangle, (*triangle, *((x, y, 20.) for x, y, _ in triangle)),
         ((0, 1, 2), (0, 2, 1), (3, 4, 5), (3, 5, 4))),
        (projected_triangle, (*triangle, (1., .5, 0.)), ((0, 1, 2), (0, 1, 3), (1, 2, 3), (0, 2, 3))),
        (box(0, 0, 10, 1), _box_vertices(0., 2.), (*solid_faces, (2, 1, 0))),
    )
    for specimen, (projection, vertices, faces) in enumerate(specimens):
        fact, = prepare_wall_support_roster(({
            "wall_id": "wall", "cut_status": "below_or_outside_cut", "analysis_plane": plane,
            "axis": {"kind": "line", "start": (0., 0.), "end": (10., 0.)},
            "body_projection": {"source_ref": "body", "geometry": projection},
            "mesh": {"vertices": vertices, "faces": faces, "source_ref": "mesh",
                     "body_projection_ref": "body", "units": "m", "analysis_plane": plane},
        },), domain=box(-1, -1, 11, 2), domain_ref="domain")
        assert fact.height_m == (0. if specimen == 1 else None)
        assert fact.coverage["height_status"] == ("computed" if specimen == 1 else "not_available")
        assert fact.supported_length_m == 10.
        assert fact.coverage["support_status"] == "computed"


def test_unrepresentable_circle_span_preserves_other_circle_and_line_support():
    """Keep source-backed siblings and expose an unknown total for a collapsed span."""
    line = AnalyticLineCarrier((0., 0.), (1., 0.), "long")
    near = AnalyticCircleCarrier((0., 0.), 1., 0., .5, "arc-a")
    far = AnalyticCircleCarrier((0., 0.), 1., 1., 1.5, "arc-b")
    fact = read_ifc_wall_fact({
        "wall_id": "wall", "axis": (line, near, far),
        "support_intervals": ({"carrier_ref": "long", "full_carrier": True},
                              {"carrier_ref": "arc-a", "full_carrier": True},
                              {"carrier_ref": "arc-b", "start": 0., "end": 1.e-17}),
    })
    assert fact.supported_length_m == 1.5
    assert fact.coverage["support_status"] == "partial"
    assert fact.coverage["total_supported_length_m"] is None
    assert fact.envelope_length_m is None and fact.support_coverage is None
    assert {(interval.carrier_ref, interval.length) for interval in fact.support_intervals} == {
        ("long", 1.), ("arc-a", .5),
    }
    assert len(fact.coverage["original_carriers"]) == 3
    issue, = (issue for issue in fact.failures if issue["reason"] == "unrepresentable_canonical_wall_support")
    assert issue["support"]["carrier_ref"] == "arc-b"
