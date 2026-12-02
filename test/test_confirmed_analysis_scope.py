"""Behavioral admission and current-consent checks for model-level scope."""

from dataclasses import FrozenInstanceError, replace
from importlib import import_module

import pytest
from shapely.geometry import box, mapping, shape

from ..features._analysis_domain_handoff import domain_handoff
from ..features.field_core import _json_value
from ..features.scene_contract import (AnalysisContext, AnalysisDomain, AnalysisPlane, AuthoredGroup,
                                       MeshGeometry3D, NEUTRAL_SCENE_V2, NeutralSceneV2, SourceObject)


def _api():
    """Fail behaviorally until the requested scope-preparation API exists."""
    try:
        return import_module("..features.confirmed_analysis_scope", __package__)
    except ModuleNotFoundError as error:
        pytest.fail(f"Confirmed scope preparation is not implemented: {error}")


def _mesh(identity, left, bottom, right, top):
    """Create one exact world/metre footprint with no geometric approximation."""
    return MeshGeometry3D(identity, ((left, bottom, 0), (right, bottom, 0),
                                   (right, top, 0), (left, top, 0)),
                          ((0, 1, 2), (0, 2, 3)), (), False, False,
                          {"world_transform_applied": True}, None, {}, "m")


def _fixture(*, missing=False, empty=False, hole=False):
    """Make a crossing group, boundary contact, outside group and optional missing source."""
    meshes = (_mesh("room-mesh", 0, 0, 10, 10), _mesh("a-mesh", 9, 1, 11, 2),
              _mesh("b-mesh", 20, 1, 22, 2), _mesh("touch-mesh", 10, 3, 11, 4),
              _mesh("outside-mesh", 30, 3, 31, 4), _mesh("analysis-a", 9, 1, 11, 2))
    sources = (SourceObject("a", source_role="furniture", geometry_refs=("a-mesh",),
                            factual_properties={"OM_FunctionSubstitutes": [{"consumer": "trend", "substitute_id": "proxy-a"}]}),
               SourceObject("b", source_role="furniture", geometry_refs=("b-mesh",)),
               SourceObject("touch", source_role="furniture", geometry_refs=("touch-mesh",)),
               SourceObject("outside", source_role="furniture", geometry_refs=("outside-mesh",)),
               SourceObject("proxy-a", source_role="analysis_substitute", geometry_refs=("analysis-a",),
                            provenance={"representation_identifier": "Analysis"}))
    groups = (AuthoredGroup("crossing", None, ("a", "b"), "furniture_group"),
              AuthoredGroup("touching", None, ("touch",), "furniture_group"),
              AuthoredGroup("outside", None, ("outside",), "furniture_group"))
    if missing:
        sources += (SourceObject("missing", source_role="furniture", geometry_refs=("not-in-scene",)),)
        groups += (AuthoredGroup("uncertain", None, ("a", "missing"), "furniture_group"),)
    context = AnalysisContext(NEUTRAL_SCENE_V2, "synthetic", "scope-test/1", "m", "m",
                              {"project_global_id": "scope-fixture"}, (),
                              AnalysisPlane("xy", (0, 0, 0), ((1, 0, 0), (0, 1, 0), (0, 0, 1))),
                              1e-9, 1e-9, (), (), {"planar_geometry": True}, "ifc")
    scene = NeutralSceneV2(context=context,
                           analysis_domain=AnalysisDomain("room", ("room-mesh",), None, "explicit"),
                           geometries=meshes, source_objects=sources,
                           authored_groups=() if empty else groups)
    if hole:
        from ..features._analysis_domain_handoff import _inferred_mesh
        polygon = box(0, 0, 10, 10).difference(box(8, .5, 9.5, 2.5))
        domain_mesh = _inferred_mesh(polygon, context.analysis_plane, "holed", "fixture", "fixture")
        scene = replace(scene, analysis_domain=replace(scene.analysis_domain, geometry_refs=(domain_mesh.id,)),
                        geometries=(domain_mesh,) + scene.geometries[1:])
    frame = {"analysis_plane": scene.context.analysis_plane, "units": "m", "datum_m": 0., "cut_height_m": 1.5}
    arguments = dict(candidates=(), frame_request=frame, source_revision="current-source", frame_id="frame-1")
    preview = domain_handoff(scene, session_state=None, action=None, expected_session_revision=None,
                             expected_source_revision=None, **arguments)
    action = {"kind": "confirm", "candidate_version_id": "room", "action_id": "explicit-confirm",
              "actor": "fixture-user", "time": "2026-12-02T00:00:00Z", "reason": "selected room",
              "expected_candidate_identity": preview["candidates"][0]["identity"],
              "expected_session_revision": 0, "expected_source_revision": "current-source",
              "expected_plane_identity": "frame-1", "expected_request_identity": "frame-1"}
    active = domain_handoff(scene, session_state=preview["session_state"],
                            action=action, expected_session_revision=0,
                            expected_source_revision="current-source", **arguments)
    kwargs = dict(domain_session=active, current_session_state=active["session_state"],
                  current_source_revision="current-source", current_frame_id="frame-1", frame_request=frame)
    return scene, kwargs


def test_current_confirmation_admits_complete_crossing_group_and_excludes_boundary():
    """Positive overlap must preserve an out-of-domain member; contact cannot enter metrics."""
    scene, kwargs = _fixture()
    scope = _api().prepare_confirmed_analysis_scope(scene, **kwargs)
    assert scope.admitted_group_ids == ("crossing",)
    assert scope.original_scene is scene
    assert scope.metric_scene.authored_groups == (scene.authored_groups[0],)
    assert {item.id for item in scope.metric_scene.source_objects} == {"a", "b", "proxy-a"}
    assert {item.id for item in scope.metric_scene.geometries} == {"a-mesh", "b-mesh", "analysis-a", "room-mesh"}
    assert scope.metric_scene.source_objects[1] is scene.source_objects[1]
    admissions = {item.group_id: item for item in scope.group_admissions}
    assert admissions["crossing"].intersection_area_m2 == 1.
    assert admissions["crossing"].footprint_area_m2 == 4.
    assert shape(admissions["crossing"].footprint).bounds == (9., 1., 22., 2.)
    assert admissions["touching"].status == "boundary_only"
    assert admissions["outside"].status == "outside"
    assert shape(scope.scope_polygon).equals(box(0, 0, 10, 10))
    assert scope.complete is True
    with pytest.raises((FrozenInstanceError, AttributeError)):
        scope.admitted_group_ids = ()
    with pytest.raises(TypeError):
        scope.binding["anything"] = "mutated"


@pytest.mark.parametrize("changed", ["source", "frame", "request", "geometry", "plane"])
def test_stale_current_facts_refuse_before_group_projection(changed, monkeypatch):
    """A cached active flag cannot survive independently observed context drift."""
    api = _api()
    scene, kwargs = _fixture()
    if changed == "source":
        kwargs["current_source_revision"] = "new-source"
    elif changed == "frame":
        kwargs["current_frame_id"] = "new-frame"
    elif changed == "request":
        kwargs["b2_request"] = kwargs["frame_request"] | {"new_policy": True}
    elif changed == "geometry":
        scene = replace(scene, geometries=(_mesh("room-mesh", 0, 0, 8, 10),) + scene.geometries[1:])
    else:
        scene = replace(scene, context=replace(scene.context, analysis_plane=replace(scene.context.analysis_plane, origin=(1, 0, 0))))
    def forbidden(*args, **options):
        """Detect admission work occurring before the current-domain gate."""
        pytest.fail("group inventory must not be constructed before current-domain validation")
    monkeypatch.setattr(api, "_build_authored_group_inventory", forbidden)
    with pytest.raises(api.ConfirmedScopeError):
        api.prepare_confirmed_analysis_scope(scene, **kwargs)


@pytest.mark.parametrize("kind", ["absent", "saved_active", "selected_only"])
def test_absent_or_saved_only_confirmation_never_authorizes(kind):
    """Only independently supplied reducer events can authorize a current model run."""
    api = _api()
    scene, kwargs = _fixture()
    if kind == "absent":
        kwargs["domain_session"] = None
    elif kind == "saved_active":
        kwargs["current_session_state"] = None
    else:
        kwargs["current_session_state"] = {"events": []}
    with pytest.raises(api.ConfirmedScopeError):
        api.prepare_confirmed_analysis_scope(scene, **kwargs)


def test_aba_does_not_resurrect_confirmation_after_observed_invalidation():
    """Restored source bytes need new consent after a reducer records input drift."""
    api = _api()
    scene, kwargs = _fixture()
    with pytest.raises(api.ConfirmedScopeError) as rejected:
        api.prepare_confirmed_analysis_scope(scene, **(kwargs | {"current_source_revision": "B"}))
    assert rejected.value.session_state["invalidated"] is True
    kwargs["current_session_state"] = rejected.value.session_state
    with pytest.raises(api.ConfirmedScopeError):
        api.prepare_confirmed_analysis_scope(scene, **kwargs)


def test_missing_complete_footprint_stays_unresolved_despite_known_overlap():
    """A known inside member cannot disguise absent geometry of another original member."""
    scene, kwargs = _fixture(missing=True)
    scope = _api().prepare_confirmed_analysis_scope(scene, **kwargs)
    uncertain = next(item for item in scope.group_admissions if item.group_id == "uncertain")
    assert uncertain.status == "unresolved"
    assert "missing" in uncertain.unresolved_member_ids
    assert uncertain.intersection_area_m2 is None
    assert scope.admitted_group_ids == ("crossing",)
    assert scope.complete is False
    assert scope.status == "partial"


def test_empty_roster_does_not_fabricate_metric_sources():
    """An empty scope has domain audit but no synthetic group or member source."""
    scene, kwargs = _fixture(empty=True)
    scope = _api().prepare_confirmed_analysis_scope(scene, **kwargs)
    assert scope.admitted_group_ids == ()
    assert scope.group_admissions == ()
    assert scope.metric_scene.source_objects == ()
    assert scope.metric_scene.authored_groups == ()
    assert scope.status == "not_available"
    assert scope.complete is True
    assert scope.analysis_domain.id == "room"


def test_changed_member_payload_invalidates_content_binding_and_order_does_not():
    """Scope identity must bind actual members and geometry, not just stable group IDs."""
    api = _api()
    scene, kwargs = _fixture()
    original = api.prepare_confirmed_analysis_scope(scene, **kwargs)
    changed = replace(scene, source_objects=(replace(scene.source_objects[0], type_ref="changed-type"),) + scene.source_objects[1:])
    assert api.prepare_confirmed_analysis_scope(changed, **kwargs).content_fingerprint != original.content_fingerprint
    reordered = replace(scene, source_objects=tuple(reversed(scene.source_objects)),
                        geometries=tuple(reversed(scene.geometries)), authored_groups=tuple(reversed(scene.authored_groups)))
    assert api.prepare_confirmed_analysis_scope(reordered, **kwargs).content_fingerprint == original.content_fingerprint


def test_tampered_saved_polygon_is_rejected_against_current_geometry():
    """Keeping the same output identities cannot hide a different persisted domain payload."""
    api = _api()
    scene, kwargs = _fixture()
    kwargs["domain_session"] = kwargs["domain_session"] | {"scope_polygon": mapping(box(0, 0, 9, 10))}
    with pytest.raises(api.ConfirmedScopeError):
        api.prepare_confirmed_analysis_scope(scene, **kwargs)


def test_member_reference_order_is_not_a_different_scope():
    """Input sorting cannot invent a new relation scope for the same original group."""
    api = _api()
    scene, kwargs = _fixture()
    original = api.prepare_confirmed_analysis_scope(scene, **kwargs)
    reversed_members = replace(scene, authored_groups=(replace(scene.authored_groups[0], member_refs=("b", "a")),)
                               + scene.authored_groups[1:])
    reordered = api.prepare_confirmed_analysis_scope(reversed_members, **kwargs)
    assert reordered.content_fingerprint == original.content_fingerprint


def test_exact_domain_holes_participate_in_scope_intersection():
    """The scope test must not fill a domain's interior holes or clip original members."""
    scene, kwargs = _fixture(hole=True)
    scope = _api().prepare_confirmed_analysis_scope(scene, **kwargs)
    crossing = next(item for item in scope.group_admissions if item.group_id == "crossing")
    assert crossing.intersection_area_m2 == .5
    assert crossing.footprint_area_m2 == 4.
    assert len(shape(scope.scope_polygon).interiors) == 1


def test_one_missing_geometry_ref_prevents_using_an_otherwise_inside_member():
    """A member with one present mesh is not complete when its second mesh is missing."""
    scene, kwargs = _fixture()
    scene = replace(scene, source_objects=(replace(scene.source_objects[0], geometry_refs=("a-mesh", "missing-part")),)
                    + scene.source_objects[1:])
    scope = _api().prepare_confirmed_analysis_scope(scene, **kwargs)
    assert scope.admitted_group_ids == ()
    assert scope.complete is False
    assert next(item for item in scope.group_admissions if item.group_id == "crossing").unresolved_member_ids == ("a",)


@pytest.mark.parametrize("changed", ["domain_geometry", "saved_polygon"])
def test_observed_payload_mismatch_remains_invalidated_after_payload_restoration(changed):
    """Detected geometry or transport drift must survive persisted-state A-B-A restoration."""
    api = _api()
    scene, kwargs = _fixture()
    changed_scene, changed_kwargs = scene, dict(kwargs)
    if changed == "domain_geometry":
        changed_scene = replace(scene, geometries=(_mesh("room-mesh", 0, 0, 8, 10),) + scene.geometries[1:])
    else:
        changed_kwargs["domain_session"] = kwargs["domain_session"] | {"scope_polygon": mapping(box(0, 0, 9, 10))}
    with pytest.raises(api.ConfirmedScopeError, match="domain_session_payload_not_current") as rejected:
        api.prepare_confirmed_analysis_scope(changed_scene, **changed_kwargs)
    state = rejected.value.session_state
    assert state["invalidated"] is True
    assert state["revision"] == kwargs["current_session_state"]["revision"]
    assert kwargs["current_session_state"]["invalidated"] is False
    with pytest.raises(api.ConfirmedScopeError) as restored:
        api.prepare_confirmed_analysis_scope(scene, **(kwargs | {"current_session_state": state}))
    assert restored.value.session_state == state
    assert len(state["events"]) == len(kwargs["current_session_state"]["events"]) + 1


def test_explicit_new_confirmation_recovers_after_observed_geometry_drift():
    """Only a fresh reducer confirmation may recover the invalidated original domain."""
    api = _api()
    scene, kwargs = _fixture()
    changed = replace(scene, geometries=(_mesh("room-mesh", 0, 0, 8, 10),) + scene.geometries[1:])
    with pytest.raises(api.ConfirmedScopeError) as rejected:
        api.prepare_confirmed_analysis_scope(changed, **kwargs)
    state = rejected.value.session_state
    action = dict(kwargs["domain_session"]["session_state"]["events"][0]["action"])
    action.update(action_id="fresh-explicit-confirm", expected_session_revision=state["revision"])
    confirmed = domain_handoff(scene, candidates=(), session_state=_json_value(state), action=action,
        expected_session_revision=state["revision"], expected_source_revision="current-source",
        source_revision="current-source", frame_id="frame-1", frame_request=kwargs["frame_request"])
    assert confirmed["attempt"]["status"] == "accepted"
    assert confirmed["session_revision"] == state["revision"] + 1
    scope = api.prepare_confirmed_analysis_scope(scene, **(kwargs | {
        "domain_session": confirmed, "current_session_state": confirmed["session_state"]}))
    assert scope.status == "computed"
    assert scope.session_state["invalidated"] is False


@pytest.mark.parametrize("changed", ["frame_request", "domain_context"])
def test_scope_fingerprint_binds_actual_current_inputs_despite_opaque_id_reuse(changed):
    """Reused caller IDs cannot collapse distinct actual request or domain-context payloads."""
    api = _api()
    scene, kwargs = _fixture()
    baseline = api.prepare_confirmed_analysis_scope(scene, **kwargs)
    if changed == "frame_request":
        kwargs["frame_request"] = kwargs["frame_request"] | {"cut_height_m": 2.5}
    else:
        kwargs["domain_scene"] = replace(scene, context=replace(scene.context, geometry_tolerance=2e-9))
    observed = api.prepare_confirmed_analysis_scope(scene, **kwargs)
    assert observed.content_fingerprint != baseline.content_fingerprint


def test_current_input_binding_preserves_normalized_b2_request_and_domain_context():
    """Published scope binding exposes detached actual inputs for downstream freshness checks."""
    api = _api()
    scene, kwargs = _fixture()
    request = kwargs["frame_request"] | {"policy": {"labels": ["explicit"]}}
    preview = domain_handoff(scene, candidates=(), session_state=None, action=None,
        expected_session_revision=None, expected_source_revision=None, source_revision="current-source",
        frame_id="frame-1", frame_request=kwargs["frame_request"], b2_request=request)
    action = dict(kwargs["domain_session"]["session_state"]["events"][0]["action"])
    action["expected_request_identity"] = preview["provenance"]["request_id"]
    confirmed = domain_handoff(scene, candidates=(), session_state=preview["session_state"], action=action,
        expected_session_revision=0, expected_source_revision="current-source", source_revision="current-source",
        frame_id="frame-1", frame_request=kwargs["frame_request"], b2_request=request)
    scope = api.prepare_confirmed_analysis_scope(scene, **(kwargs | {"b2_request": request,
        "domain_session": confirmed, "current_session_state": confirmed["session_state"]}))
    inputs = scope.binding["current_inputs"]
    assert inputs["frame_request"]["analysis_plane"]["identity"] == "xy"
    assert inputs["b2_request"]["policy"]["labels"] == ("explicit",)
    assert inputs["domain_context"]["geometry_tolerance"] == 1e-9
    request["policy"]["labels"].append("later-change")
    assert inputs["b2_request"]["policy"]["labels"] == ("explicit",)
