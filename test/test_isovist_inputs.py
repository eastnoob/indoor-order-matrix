"""Check observation area, original target identity and current free-space handoff."""

from dataclasses import replace
from math import ceil
from types import SimpleNamespace

import pytest
from shapely.geometry import MultiPolygon, Point, box, shape

from ..adapters import blender_analysis_result_wire as wire
from ..adapters.free_space_evidence_package import run_free_space_package
from ..adapters.free_space_isovist import (
    _isovist_scope_identities, free_space_scene, isovist_inputs_from_free_space,
)
from ..features.analysis_requests import AnalysisRequest, GridSampling
from ..features.confirmed_analysis_scope import prepare_confirmed_analysis_scope
from ..features.free_space_evidence_package import (
    build_free_space_evidence_package, build_free_space_source_envelope,
)
from ..features.isovist_inputs import IsovistCell, build_isovist_inputs
from ..features.package_analysis_context import PackageAnalysisContext
from ..features.scene_contract import AnalysisPlane
from .test_confirmed_analysis_scope import _fixture


def test_scope_binding_identities_follow_source_scope_and_world_frame_facts():
    """Distinct source scopes and coordinate frames cannot share an isovist binding."""
    scope = SimpleNamespace(content_fingerprint="source-scope-content-A")
    scene = SimpleNamespace(context=SimpleNamespace(
        world_coordinate_system={"frame": "world", "source": "model-A"},
        analysis_length_unit="m",
    ))

    first_scope, first_frame = _isovist_scope_identities(scope, scene)
    other_scope, same_frame = _isovist_scope_identities(
        SimpleNamespace(content_fingerprint="source-scope-content-B"), scene
    )
    same_scope, other_frame = _isovist_scope_identities(
        scope,
        SimpleNamespace(context=SimpleNamespace(
            world_coordinate_system={"frame": "world", "source": "model-B"},
            analysis_length_unit="m",
        )),
    )

    assert first_scope != other_scope
    assert first_frame == same_frame
    assert first_scope == same_scope
    assert first_frame != other_frame


@pytest.mark.parametrize("world,units", [({}, "m"), ({"frame": "world"}, "mm")])
def test_scope_binding_rejects_unqualified_world_frame(world, units):
    """Missing frame facts and unconverted coordinate units fail at the adapter edge."""
    scope = SimpleNamespace(content_fingerprint="source-scope-content-A")
    scene = SimpleNamespace(context=SimpleNamespace(
        world_coordinate_system=world,
        analysis_length_unit=units,
    ))

    with pytest.raises(ValueError, match="world-metre frame"):
        _isovist_scope_identities(scope, scene)


def test_split_cell_uses_strict_interiors_and_local_floor_above_rotated_plane():
    """A U-shaped footprint has two separated strips in the first cell."""
    plane = AnalysisPlane("level", (20, 10, 5), ((0, 1, 0), (-1, 0, 0), (0, 0, 1)))
    domain = box(0, 0, 4, 5).difference(box(0.5, -1, 3, 4))
    cells = (IsovistCell("left", 0, 0, True, "conditional", 6, "substitute"),
             IsovistCell("top", 1, 0, True, "established", 4))
    inputs = build_isovist_inputs(cells=cells, sampling=GridSampling((0, 0), 4, 2, 1),
                                  domain=domain, plane=plane, group_ids=("a", "b"), floor_offset_m=-1,
                                  observation_sampling_mode="free_component")
    assert inputs.known_area_m2 == 10 and inputs.unknown_area_m2 == 0
    assert inputs.conditions == ("substitute",)
    assert sorted(piece.area_m2 for piece in inputs.cells[0].pieces) == [2, 4]
    assert {piece.target_id for piece in inputs.cells[0].pieces} == {"left"}
    assert len({piece.piece_id for piece in inputs.pieces}) == 3
    for piece in inputs.pieces:
        assert piece.polygon.contains(Point(piece.xy)) and domain.contains(Point(piece.xy))
        x, y = piece.xy
        assert piece.eye_xyz == (20 - y, 10 + x, 5.5)


def test_cell_center_mode_keeps_one_eye_for_a_disconnected_cell_support():
    """One cell-center sample represents all clipped area in its lattice cell."""
    plane = AnalysisPlane("xy", (0, 0, 0), ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
    domain = box(0.4, 0.4, 0.6, 0.6).union(box(0.8, 0.8, 1.0, 0.9))
    inputs = build_isovist_inputs(
        cells=(IsovistCell("cell", 0, 0, True, "established", domain.area),),
        sampling=GridSampling((0, 0), 1, 1, 1), domain=domain, plane=plane,
        group_ids=(), floor_offset_m=0, observation_sampling_mode="cell_center")

    assert inputs.observation_sampling_mode == "cell_center"
    assert len(inputs.pieces) == 1
    assert inputs.pieces[0].area_m2 == pytest.approx(domain.area)
    assert inputs.pieces[0].xy == (0.5, 0.5)
    assert inputs.pieces[0].eye_xyz == (0.5, 0.5, 1.5)


def test_cell_center_mode_does_not_move_an_outside_center_to_a_boundary_sliver():
    """An out-of-domain center remains unobserved while its cell stays auditable."""
    plane = AnalysisPlane("xy", (0, 0, 0), ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
    domain = box(0.6, 0.0, 1.0, 0.5)
    inputs = build_isovist_inputs(
        cells=(IsovistCell("edge", 0, 0, None, "outside", domain.area),),
        sampling=GridSampling((0, 0), 1, 1, 1), domain=domain, plane=plane,
        group_ids=(), floor_offset_m=0, observation_sampling_mode="cell_center")

    assert len(inputs.cells) == 1
    assert inputs.cells[0].area_m2 == pytest.approx(domain.area)
    assert inputs.cells[0].pieces == ()
    assert inputs.known_area_m2 == 0
    assert inputs.unknown_area_m2 == 0


def test_rotated_model_plane_keeps_local_eye_height_and_area():
    """A rigidly rotated model uses the same local lattice and eye-height rule."""
    from math import sqrt

    root = sqrt(0.5)
    plane = AnalysisPlane("tilted-level", (10, 20, 30),
                          ((root, 0, -root), (0, 1, 0), (root, 0, root)))
    inputs = build_isovist_inputs(
        cells=(IsovistCell("rotated", 0, 0, True, "established", 1),),
        sampling=GridSampling((0, 0), 1, 1, 1), domain=box(0, 0, 1, 1),
        plane=plane, group_ids=(), floor_offset_m=2, eye_height_m=1.5)
    assert inputs.known_area_m2 == 1
    assert inputs.pieces[0].eye_xyz == pytest.approx((10 + 4 * root, 20.5, 30 + 3 * root))


def test_failed_interior_witness_keeps_known_area(monkeypatch):
    """A fallback on the boundary must never become a valid eye or delete a free sliver."""
    from ..features import isovist_inputs

    monkeypatch.setattr(isovist_inputs, "point_on_surface", lambda polygon: Point(0, 0))
    plane = AnalysisPlane("xy", (0, 0, 0), ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
    data = build_isovist_inputs(cells=(IsovistCell("edge", 0, 0, True, "established", 1e-8),),
        sampling=GridSampling((0, 0), 1, 1, 1), domain=box(0, 0, 1e-8, 1),
        plane=plane, group_ids=(), floor_offset_m=0, observation_sampling_mode="free_component")
    assert data.known_area_m2 == 1e-8 and data.unknown_area_m2 == 0
    assert data.pieces[0].eye_xyz is None and data.pieces[0].reason == "interior_point_unavailable"


@pytest.fixture(scope="module")
def current():
    """Use the production scope reducer and raw package with overlapping originals."""
    scene, kwargs = _fixture()
    shared = replace(scene.authored_groups[0], id="overlap")
    scene = replace(scene, authored_groups=scene.authored_groups + (shared,))
    scope = prepare_confirmed_analysis_scope(scene, **kwargs)
    request = AnalysisRequest("current", scene.context.analysis_plane, scope.analysis_domain,
                              GridSampling((0, 0), 5, 2, 3), occupancy_mode="free_component")
    return scope, request, run_free_space_package(scene, request)


def test_real_package_preserves_cell_and_group_addresses_and_empty_floor_evidence(current):
    """Only the free cells supply area, even when the floor is unresolved."""
    scope, request, run = current
    assert free_space_scene(scope) == scope.original_scene
    data = isovist_inputs_from_free_space(scope, run, request=request)
    assert data.group_ids == ("crossing", "overlap")
    assert data.known_area_m2 == 75 and data.unknown_area_m2 == 0
    assert len(data.cells) == 4 and len(data.pieces) == 3
    assert all(piece.eye_xyz is None and piece.reason for piece in data.pieces)
    occupied = next(cell for cell in data.cells if (cell.row, cell.column) == (0, 1))
    assert occupied.weight == 0 and occupied.pieces == ()
    raw = run["raw_output"]
    sample = raw.outputs[0]
    document = raw.source_envelopes[0].value["channels"][0].observation["document"]
    exact = wire.decode_cell(document, row=0, column=0)
    assert data.cells[0].area_m2 == exact["support"]["domain_intersection_area"]
    assert data.cells[0].value is not exact["value"] and data.cells[0].raw_status == exact["status"]
    assert data.cells[0].target_id == sample.target["identity"]
    assert data.result_ref == sample.observation["cell_locator"]["result_ref"]
    assert data.cells[0].source_ids == sample.source_ids
    known = isovist_inputs_from_free_space(scope, raw, request=request, floor_offset_m=0)
    assert known.pieces[0].eye_xyz == (2.5, 2.5, 1.5)


def test_real_handoff_accepts_fractional_center_grid_without_midpoint_drift(current):
    """The public Free Space to Isovist handoff shares the producer's decimal center."""
    scope, original_request, _ = current
    _, _, xmax, ymax = shape(scope.scope_polygon).bounds
    sampling = GridSampling((0, 0), 2.1, ceil(ymax / 2.1) + 1, ceil(xmax / 2.1) + 1)
    request = replace(original_request, sampling=sampling, occupancy_mode="cell_center")
    run = run_free_space_package(free_space_scene(scope), request)

    inputs = isovist_inputs_from_free_space(scope, run, request=request)

    assert inputs.observation_sampling_mode == "cell_center"
    assert inputs.cells


def test_free_space_handoff_binds_inputs_to_stable_scope_and_world_frame(current):
    """Publisher inputs carry identities derived from the same verified free-space scope."""
    scope, request, run = current
    expected_scope, expected_frame = _isovist_scope_identities(scope, free_space_scene(scope))

    inputs = isovist_inputs_from_free_space(scope, run, request=request)

    assert inputs.source_scope_identity == expected_scope
    assert inputs.world_frame_identity == expected_frame


def _republish(raw, request, edit):
    """Reproject edited source facts so a valid digest alone cannot pass the checks."""
    document = wire.plain(raw.source_envelopes[0].value["channels"][0].observation["document"])
    edit(document)
    document["digest"] = wire.document_digest(document)
    source = build_free_space_source_envelope(document, source_freshness="supplied_scene")
    return build_free_space_evidence_package().evaluate((source,), package_planes=(request.plane,))


def test_partial_channel_keeps_conditional_boolean_and_unresolved_area_separate(current):
    """The raw status distinguishes conditional free, conditional occupied and unknown."""
    scope, request, run = current

    def edit(document):
        """Apply statuses to the first two in-domain cells and a third uncertain one."""
        cells = document["cells"]
        cells[0]["status"] = cells[1]["status"] = "conditional"
        cells[3].update(status="unknown", value=None)

    raw = _republish(run["raw_output"], request, edit)
    data = isovist_inputs_from_free_space(scope, raw, request=request, floor_offset_m=0)
    assert [cell.weight for cell in data.cells] == [1, 0, None, 1]
    assert data.known_area_m2 == 50 and data.unknown_area_m2 == 25
    assert data.conditions == tuple(item.explanation for item in raw.outputs[:2])


@pytest.mark.parametrize("change", ["normal", "level", "units", "support", "area", "source", "binding", "sample"])
def test_explicit_plane_cannot_override_conflicting_retained_facts(current, change):
    """Detect internally valid publications that disagree with the current request."""
    scope, request, run = current

    def edit(document):
        """Change one fact while retaining complete wire tables and channel lineage."""
        tables = document["tables"]
        plane = wire.resolve_value(document, document["cells"][0]["query_ref"])["plane"]
        if change == "normal":
            plane["normal"] = [0, 0, -1]
        elif change == "level":
            plane["origin"][2] += 3
        elif change == "units":
            plane["units"] = "mm"
        elif change == "support":
            tables["sample_support"]["target"] = [1, 0]
        elif change == "area":
            tables["sample_support"]["domain_intersection_area"] = 17
        elif change == "source":
            tables["snapshot"]["source_fingerprint"] = document["identity"]["request_source_fingerprint"] = "other"
        elif change == "sample":
            tables["sample_provenance"]["project_source_identity"] = len(tables["values"])
            tables["values"].append({"project_global_id": "another"})
        else:
            document["binding"]["confirmation_binding"] = {"candidate_version_id": "other"}

    raw = _republish(run["raw_output"], request, edit)
    with pytest.raises(ValueError):
        isovist_inputs_from_free_space(scope, raw, request=request,
                                       analysis_context=PackageAnalysisContext((request.plane,)))


def test_missing_query_plane_requires_matching_current_request(current):
    """A plane-free lower-level query still has independently checked request evidence."""
    scope, request, run = current

    def edit(document):
        """Remove plane extensions from both exact-cell query and support."""
        wire.resolve_value(document, document["cells"][0]["query_ref"])["plane"] = None
        document["tables"]["sample_support"]["plane"] = None

    raw = _republish(run["raw_output"], request, edit)
    assert isovist_inputs_from_free_space(scope, raw, request=request).plane == request.plane
    with pytest.raises(ValueError):
        isovist_inputs_from_free_space(scope, raw, request=replace(request, plane=replace(request.plane, revision=3)))


@pytest.mark.parametrize("change", ["context", "domain", "grid", "scene", "locator", "value", "stale"])
def test_rejects_wrong_current_or_projected_inputs(current, change):
    """Reject stale scopes, publication edits and mismatched independent caller facts."""
    scope, request, run = current
    raw = run["raw_output"]
    context = scope.original_scene.context
    if change == "context":
        context = PackageAnalysisContext((replace(request.plane, origin=(0, 0, 2)),))
    elif change == "domain":
        request = replace(request, domain=replace(request.domain, id="other"))
    elif change == "grid":
        request = replace(request, sampling=replace(request.sampling, origin=(1, 0)))
    elif change == "scene":
        raw = run_free_space_package(scope.metric_scene, request)["raw_output"]
    elif change == "stale":
        raw = {**run, "status": {**run["status"], "freshness": "stale"}}
    else:
        first = raw.outputs[0]
        update = ({"cell_locator": raw.outputs[1].observation["cell_locator"]}
                  if change == "locator" else {"value": False})
        changed = replace(first, observation={**first.observation, **update})
        raw = replace(raw, outputs=(changed, *raw.outputs[1:]))
    with pytest.raises(ValueError):
        isovist_inputs_from_free_space(scope, raw, request=request, analysis_context=context)


def test_positive_island_beyond_grid_is_not_an_area_roundoff():
    """Even a tiny disjoint room must be covered by a lattice cell."""
    domain = MultiPolygon([box(0, 0, 1, 1), box(2, 0, 2.000005, .000005)])
    plane = AnalysisPlane("xy", (0, 0, 0), ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
    with pytest.raises(ValueError, match="cover"):
        build_isovist_inputs(cells=(IsovistCell("cell", 0, 0, True, "established", 1),),
            sampling=GridSampling((0, 0), 1, 1, 1), domain=domain, plane=plane, group_ids=())
