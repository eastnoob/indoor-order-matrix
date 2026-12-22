"""Actual adapter derivation and monotone session behavior for current scopes."""

from dataclasses import replace

import pytest

from ..adapters import blender_analysis_session as service
from ..adapters.bonsai_confirmed_scope_owner import (BonsaiConfirmedScopeOwner, BonsaiScopeObservation,
                                                    BonsaiScopeSession)
from ..adapters.blender_analysis_capture import CanonicalCaptureInput, digest
from ..adapters.bonsai_live import StructuralContext, load_bonsai_capture
from ..features.confirmed_analysis_scope import ConfirmedScopeError
from ..features.current_scope_entry import revalidate_entry_owner
from ..features._analysis_domain_handoff import structural_source_facts
from .test_analysis_requests import _plane
from .test_blender_analysis_session import confirmation
from .test_bonsai_live import capture


def _owner(data=None):
    """Confirm an actual captured IfcSpace using existing executable derivation."""
    if data is None:
        data = capture("space", "wall", "furniture").to_dict()
    data["records"][0].update(ifc_class="IfcSpace", role="space", level_ref="ifc-object:storey-1",
                              container_refs=["ifc-object:storey-1"])
    context = StructuralContext.from_plane(_plane())
    capture_input = CanonicalCaptureInput(**data)
    live = load_bonsai_capture(capture_input, plane=context.analysis_plane)
    options = dict(context=context, domain_source_id="g1", storey_ref="ifc-object:storey-1")
    preview = service.evaluate_domain_request(live.scene, prior=None, action=None, **options)
    active = service.evaluate_domain_request(live.scene, prior=preview, action=confirmation(preview), **options)
    observed = [BonsaiScopeObservation(capture_input, context, "g1", "ifc-object:storey-1")]
    session = BonsaiScopeSession(active)
    owner = BonsaiConfirmedScopeOwner(capture_current=lambda: observed[0], session=session)
    return owner, observed, data


def test_real_owner_derives_exact_source_frame_request_and_persists_success(monkeypatch):
    """Current owner and existing domain UI use the same reducer preparation function."""
    owner, observed, data = _owner()
    import importlib
    module = importlib.import_module("..adapters.bonsai_confirmed_scope_owner", __package__)
    actual = module.prepare_confirmed_analysis_scope
    calls = []

    def checked(scene, **arguments):
        """Compare actual executable derivation against the owner handoff."""
        prepared = service.prepare_domain_revalidation_inputs(scene, context=observed[0].context,
            domain_source_id="g1", storey_ref="ifc-object:storey-1")
        assert arguments["current_source_revision"] == prepared["source_revision"]
        assert arguments["current_frame_id"] == observed[0].context.structural_frame_key
        assert arguments["frame_request"] == prepared["frame"]
        assert arguments["b2"] is None and arguments["b2_request"] is None
        assert arguments["domain_scene"] == prepared["scene"]
        calls.append(arguments)
        return actual(scene, **arguments)

    monkeypatch.setattr(module, "prepare_confirmed_analysis_scope", checked)
    result = owner.revalidate_current_scope()
    assert result.session_state == owner.session.session_state
    assert owner.session.active and len(calls) == 1
    assert result.original_scene.context.analysis_plane == observed[0].context.analysis_plane


def test_real_owner_persists_observed_rejection_and_refuses_restored_aba():
    """The old active transport cannot erase a changed-Body/domain event."""
    owner, observed, data = _owner()
    owner.revalidate_current_scope()
    original = observed[0]
    changed = CanonicalCaptureInput(**data).to_dict()
    changed["records"][0]["mesh"]["vertices"][0][0] -= .1
    observed[0] = replace(original, capture=CanonicalCaptureInput(**changed))
    with pytest.raises(ConfirmedScopeError):
        owner.revalidate_current_scope()
    assert owner.session.session_state["invalidated"] is True
    assert owner.session.confirmation_binding is None and owner.session.active is False
    observed[0] = original
    with pytest.raises(ConfirmedScopeError):
        owner.revalidate_current_scope()


def test_older_success_cannot_overwrite_newer_invalidated_state(monkeypatch):
    """Compare exact event state as well as revision before committing success."""
    owner, observed, data = _owner()
    original_capture = owner.capture_current

    def changed_session_during_capture():
        """Interleave a newer observed event without incrementing reducer revision."""
        observation = original_capture()
        token, transport, state = owner.session.snapshot()
        newer = {**state, "events": [*state["events"], {"action": {"kind": "input_invalidated"},
                 "status": "observed", "reason": "current_input_changed"}], "invalidated": True}
        owner.session.commit(token, newer, accepted=False)
        return observation

    monkeypatch.setattr(owner, "capture_current", changed_session_during_capture)
    with pytest.raises(ConfirmedScopeError, match="session_changed"):
        owner.revalidate_current_scope()
    assert owner.session.session_state["invalidated"] is True and not owner.session.active


def test_validation_error_without_new_reducer_state_preserves_current_session():
    """An incomplete capture cannot replace the authoritative reducer prior."""
    owner, observed, data = _owner()
    before = owner.session.snapshot()
    observed[0] = replace(observed[0], capture=replace(observed[0].capture, capture_complete=False))
    with pytest.raises(ValueError, match="complete"):
        owner.revalidate_current_scope()
    assert owner.session.snapshot() == before


def test_complete_capture_missing_selected_space_invalidates_before_restored_aba():
    """A complete observation of a vanished selected Space consumes the old consent."""
    owner, observed, _ = _owner()
    owner.revalidate_current_scope()
    initial = observed[0]
    changed = initial.capture.to_dict()
    changed["records"] = changed["records"][1:]
    observed[0] = replace(initial, capture=CanonicalCaptureInput(**changed))
    with pytest.raises(ValueError, match="selected IfcSpace"):
        owner.revalidate_current_scope()
    assert not owner.session.active and owner.session.confirmation_binding is None
    assert owner.session.session_state["invalidated"] is True
    observed[0] = initial
    with pytest.raises(ConfirmedScopeError):
        owner.revalidate_current_scope()


def test_missing_selected_space_invalidation_uses_full_prior_cas(monkeypatch):
    """An older missing-Space observation cannot overwrite newer UI confirmation."""
    owner, observed, _ = _owner()
    initial = observed[0]
    changed = initial.capture.to_dict()
    changed["records"] = changed["records"][1:]

    def interleaved():
        """Install a newer transport during an otherwise complete capture operation."""
        owner.session.install_domain_session(owner.session.domain_session)
        return replace(initial, capture=CanonicalCaptureInput(**changed))

    monkeypatch.setattr(owner, "capture_current", interleaved)
    with pytest.raises(ConfirmedScopeError, match="session_changed"):
        owner.revalidate_current_scope()
    assert owner.session.active and not owner.session.session_state["invalidated"]


@pytest.mark.parametrize("outcome", ["missing_space", "reducer_rejection", "success"])
@pytest.mark.parametrize("boundary", ["capture", "after_commit"])
def test_stale_same_owner_operation_preserves_newer_scope_and_preparation(outcome, boundary, monkeypatch):
    """A losing old operation cannot clear or overwrite newer prepared owner facts."""
    owner, observed, _ = _owner()
    original = observed[0]
    transport = owner.session.domain_session
    changed = original.capture.to_dict()
    if outcome == "missing_space":
        changed["records"] = changed["records"][1:]
    elif outcome == "reducer_rejection":
        changed["records"][0]["mesh"]["vertices"][0][0] -= .1
    stale = replace(original, capture=CanonicalCaptureInput(**changed))
    winner = []
    winner_facts = []

    def win():
        """Return a newer valid scope and retain its exact preparation objects."""
        owner.capture_current = lambda: original
        owner.session.install_domain_session(transport)
        winner.append(owner.revalidate_current_scope())
        winner_facts.append((owner._selections, owner._prepared, owner._observation))

    if boundary == "capture":
        def interleaved_capture():
            """Complete a newer operation while the old capture is still in flight."""
            win()
            return stale

        owner.capture_current = interleaved_capture
    else:
        owner.capture_current = lambda: stale
        commit = owner.session.commit
        first = [True]

        def interleaved_commit(*args, **kwargs):
            """Complete a newer operation after old CAS but before owner publication."""
            receipt = commit(*args, **kwargs)
            if first[0]:
                first[0] = False
                win()
            return receipt

        monkeypatch.setattr(owner.session, "commit", interleaved_commit)
    with pytest.raises(ConfirmedScopeError, match="session_changed"):
        owner.revalidate_current_scope()
    assert owner.session.active and not owner.session.session_state["invalidated"]
    assert owner.prepare_form_scale_qualification(winner[0]) == {}
    assert owner._scope is winner[0]
    for actual, expected in zip((owner._selections, owner._prepared, owner._observation), winner_facts[0]):
        assert actual is expected


@pytest.mark.parametrize("boundary", ["after_commit", "after_return"])
def test_new_ui_prior_fences_previously_prepared_owner_scope(boundary, monkeypatch):
    """Installing a new UI prior supersedes owner facts even without a new capture."""
    owner, _, _ = _owner()
    transport = owner.session.domain_session
    if boundary == "after_commit":
        commit = owner.session.commit

        def install_after_commit(*args, **kwargs):
            """Install a newer prior in the gap before old owner state publication."""
            receipt = commit(*args, **kwargs)
            owner.session.install_domain_session(transport)
            return receipt

        monkeypatch.setattr(owner.session, "commit", install_after_commit)
        with pytest.raises(ConfirmedScopeError, match="session_changed"):
            owner.revalidate_current_scope()
        assert owner._scope is None and owner._prepared is None and owner._observation is None
    else:
        scope = owner.revalidate_current_scope()
        owner.session.install_domain_session(transport)
        with pytest.raises(ValueError, match="exact final"):
            owner.prepare_form_scale_qualification(scope)
    assert owner.session.active


@pytest.mark.parametrize("outcome", ["missing_space", "reducer_rejection"])
def test_committed_rejection_clears_all_owner_preparation_facts(outcome):
    """A winning invalidation drops its stale scope and all associated preparation."""
    owner, observed, _ = _owner()
    prior = owner.revalidate_current_scope()
    changed = observed[0].capture.to_dict()
    if outcome == "missing_space":
        changed["records"] = changed["records"][1:]
    else:
        changed["records"][0]["mesh"]["vertices"][0][0] -= .1
    observed[0] = replace(observed[0], capture=CanonicalCaptureInput(**changed))
    with pytest.raises(ConfirmedScopeError):
        owner.revalidate_current_scope()
    assert not owner.session.active
    assert owner._scope is None and owner._selections == ()
    assert owner._prepared is None and owner._observation is None
    with pytest.raises(ValueError, match="exact final"):
        owner.prepare_form_scale_qualification(prior)


def test_stateless_admission_refusal_preserves_reducer_confirmation_and_clean_recovery():
    """Duplicate authored groups refuse preparation without consuming domain consent."""
    owner, observed, _ = _owner()
    original = observed[0]
    first = owner.revalidate_current_scope()
    before = owner.session.snapshot()
    binding = owner.session.confirmation_binding
    changed = original.capture.to_dict()
    group = {"id": "ifc-group:G", "source_id": "G", "member_refs": ["ifc-object:g3"],
             "group_role": "furniture_group", "provenance": {}}
    changed["identity"]["authored_groups"] = [group, group.copy()]
    observed[0] = replace(original, capture=CanonicalCaptureInput(**changed))
    with pytest.raises(ConfirmedScopeError, match="ambiguous_original_group_identity") as refusal:
        owner.revalidate_current_scope()
    assert refusal.value.session_state is None
    after = owner.session.snapshot()
    assert after[1:] == before[1:]
    assert after[0] != before[0]
    assert owner.session.active and owner.session.confirmation_binding == binding
    assert owner._scope is None and owner._scope_token is None and owner._selections == ()
    assert owner._prepared is None and owner._observation is None
    with pytest.raises(ValueError, match="exact final"):
        owner.prepare_form_scale_qualification(first)
    observed[0] = original
    restored = owner.revalidate_current_scope()
    assert owner.session.active
    assert owner.session.confirmation_binding == restored.session_state["current_binding"] == binding
    assert owner.prepare_form_scale_qualification(restored) == {}


@pytest.mark.parametrize("newer", ["owner_success", "ui_prior"])
def test_stateless_admission_refusal_cannot_clear_newer_owner_preparation(newer):
    """A state-less old admission failure still needs the full prior cleanup guard."""
    owner, observed, _ = _owner()
    owner.revalidate_current_scope()
    original = observed[0]
    changed = original.capture.to_dict()
    group = {"id": "ifc-group:G", "source_id": "G", "member_refs": ["ifc-object:g3"],
             "group_role": "furniture_group", "provenance": {}}
    changed["identity"]["authored_groups"] = [group, group.copy()]
    winner = []
    facts = []
    session = []

    def interleave():
        """Install a newer same-owner result or UI prior before old admission fails."""
        owner.capture_current = lambda: original
        if newer == "owner_success":
            winner.append(owner.revalidate_current_scope())
        else:
            owner.session.install_domain_session(owner.session.domain_session)
        facts.append((owner._scope, owner._scope_token, owner._selections, owner._prepared, owner._observation))
        session.append((owner.session.snapshot(), owner.session.confirmation_binding))
        return replace(original, capture=CanonicalCaptureInput(**changed))

    owner.capture_current = interleave
    with pytest.raises(ConfirmedScopeError, match="session_changed"):
        owner.revalidate_current_scope()
    assert (owner.session.snapshot(), owner.session.confirmation_binding) == session[0]
    for actual, expected in zip((owner._scope, owner._scope_token, owner._selections,
                                 owner._prepared, owner._observation), facts[0]):
        assert actual is expected
    if winner:
        assert owner.prepare_form_scale_qualification(winner[0]) == {}


@pytest.mark.parametrize("boundary", ["capture", "after_commit"])
def test_newer_stateless_admission_refusal_fences_older_success(boundary, monkeypatch):
    """Only a fresh valid capture can prepare sources after a newer refusal."""
    owner, observed, _ = _owner()
    original = observed[0]
    prior_scope = revalidate_entry_owner(owner)
    _, transport, state = owner.session.snapshot()
    binding = owner.session.confirmation_binding
    changed = original.capture.to_dict()
    group = {"id": "ifc-group:G", "source_id": "G", "member_refs": ["ifc-object:g3"],
             "group_role": "furniture_group", "provenance": {}}
    changed["identity"]["authored_groups"] = [group, group.copy()]
    ambiguous = replace(original, capture=CanonicalCaptureInput(**changed))

    def refuse_newer_capture():
        """Keep the newer ambiguous capture current as the old operation resumes."""
        observed[0] = ambiguous
        with pytest.raises(ConfirmedScopeError, match="ambiguous_original_group_identity") as refusal:
            revalidate_entry_owner(owner)
        assert refusal.value.session_state is None

    if boundary == "capture":
        capture_current = owner.capture_current

        def interleaved_capture():
            """Save valid A before newer B is captured and refused."""
            captured = capture_current()
            monkeypatch.setattr(owner, "capture_current", capture_current)
            refuse_newer_capture()
            return captured

        monkeypatch.setattr(owner, "capture_current", interleaved_capture)
    else:
        commit = owner.session.commit

        def interleaved_commit(*args, **kwargs):
            """Refuse newer B after the old commit before it can publish owner facts."""
            fence = commit(*args, **kwargs)
            monkeypatch.setattr(owner.session, "commit", commit)
            refuse_newer_capture()
            return fence

        monkeypatch.setattr(owner.session, "commit", interleaved_commit)

    with pytest.raises(ConfirmedScopeError, match="^current_scope_session_changed_during_observation$"):
        revalidate_entry_owner(owner)
    assert observed[0] is ambiguous
    assert owner.session.snapshot()[1:] == (transport, state)
    assert owner.session.active and owner.session.confirmation_binding == binding
    assert (owner._scope, owner._scope_token, owner._selections, owner._prepared,
            owner._observation) == (None, None, (), None, None)
    with pytest.raises(ValueError, match="exact final"):
        owner.prepare_form_scale_qualification(prior_scope)

    observed[0] = original
    fresh_scope = revalidate_entry_owner(owner)
    assert fresh_scope is not prior_scope
    assert owner.prepare_form_scale_qualification(fresh_scope) == {}


def test_source_owned_exact_analysis_qualifies_form_scale_without_weakening_guard():
    """Adapter-installed exact Analysis carries typed original-owner/kind/role facts."""
    from ..features.group_form_scale_scene_input import form_scale_scene_inputs, OVERLAP_POLICY
    from ..features.group_local_trend_inputs import SelectedMemberAnalysis

    class ExactSource:
        """Own independently selected Analysis and matching Form+Scale qualification."""

        def read_current_member_analysis(self, scope):
            """Return exact metric-world Analysis geometry for the admitted original."""
            source = next(item for item in scope.metric_scene.source_objects if item.source_id == "g3")
            mesh = next(item for item in scope.metric_scene.geometries if item.id in source.geometry_refs)
            mesh = replace(mesh, id="exact-analysis:g3", source_representation_id="ifc-representation:Analysis",
                           local_to_world_provenance={"world_transform_applied": True})
            return (SelectedMemberAnalysis(source.id, "exact-analysis-target:g3", (mesh,), (), (),
                ("ifc-representation:Analysis",), True, "g3"),)

        def read_current_form_scale_qualification(self, scope):
            """Bind the independently selected target, source and representation exactly."""
            member = "ifc-object:g3"
            return {member: {"method": "independent-fixture", "version": "1", "frame": "world",
                "original_member_id": member, "substitute_object_id": "exact-analysis-target:g3",
                "representation_identifier": "Analysis", "consumer": "group_form_scale",
                "substitute_kind": "MassPatch", "analysis_role": "analysis_geometry_substitute",
                "overlap_policy": OVERLAP_POLICY, "coordinate_space": "world", "transform_applied": True,
                "complete": True, "geometry_error": {"status": "unknown"},
                "source_refs": (member, "ifc-representation:Analysis"),
                "geometry_refs": ("exact-analysis:g3",), "representation_refs": ("ifc-representation:Analysis",)}}
    owner, observed, data = _owner()
    data["identity"]["authored_groups"] = [{"id": "ifc-group:G", "source_id": "G",
        "member_refs": ["ifc-object:g3"], "group_role": "furniture_group", "provenance": {}}]
    observed[0] = replace(observed[0], capture=CanonicalCaptureInput(**data))
    owner.analysis_source = ExactSource()
    _, members = form_scale_scene_inputs(current_owner=owner)
    assert len(members["ifc-object:g3"].meshes) == 1
    assert members["ifc-object:g3"].provenance["qualification_reason"] is None


def test_form_prepared_view_preserves_original_type_without_changing_trend_scope():
    """Form consumes its own same-snapshot view, leaving other consumers intact."""
    from ..features.group_form_scale_scene_input import form_scale_scene_inputs

    class FormSource:
        """Supply factual metadata in a view owned only by the Form consumer."""

        def read_current_member_analysis(self, scope):
            """Leave this fixture without a Trend Analysis selection."""
            return ()

        def read_current_form_scale_inputs(self, scope, *, selected_analysis):
            """Resolve the original type from the current native observation."""
            assert selected_analysis == ()
            scene = scope.metric_scene
            objects = tuple(replace(item, type_ref="ifc-type:source-type")
                            if item.id == "ifc-object:g3" else item for item in scene.source_objects)
            return replace(scene, source_objects=objects), {}

    owner, observed, data = _owner()
    data["identity"]["authored_groups"] = [{"id": "ifc-group:G", "source_id": "G",
        "member_refs": ["ifc-object:g3"], "group_role": "furniture_group", "provenance": {}}]
    observed[0] = replace(observed[0], capture=CanonicalCaptureInput(**data))
    owner.analysis_source = FormSource()
    _, members = form_scale_scene_inputs(current_owner=owner)
    assert members["ifc-object:g3"].type_ref == "ifc-type:source-type"
    original = next(item for item in owner._scope.metric_scene.source_objects if item.id == "ifc-object:g3")
    assert original.type_ref is None


def test_form_owner_detaches_cached_qualification_from_mutable_provider_result():
    """A later caller/provider mutation cannot rewrite an already qualified snapshot."""
    from types import SimpleNamespace
    owner, _, _ = _owner()
    qualification = {"ifc-object:g3": {"complete": True}}
    owner.analysis_source = SimpleNamespace(read_current_member_analysis=lambda scope: (),
        read_current_form_scale_qualification=lambda scope: qualification)
    scope = owner.revalidate_current_scope()
    retained = owner.prepare_form_scale_qualification(scope)
    qualification["ifc-object:g3"]["complete"] = False
    assert retained["ifc-object:g3"]["complete"] is True
    with pytest.raises(TypeError):
        retained["ifc-object:g3"]["complete"] = False


def test_obsolete_form_freeze_cannot_overwrite_newer_preparation(monkeypatch):
    """A real interleaving during freeze cannot publish an old view into a new scope."""
    import importlib
    from threading import Event, Thread, current_thread
    from types import SimpleNamespace

    data = capture("space", "wall", "furniture").to_dict()
    data["identity"]["authored_groups"] = [{
        "id": "ifc-group:G", "source_id": "G", "member_refs": ["ifc-object:g3"],
        "group_role": "furniture_group", "provenance": {}}]
    owner, _, _ = _owner(data)
    module = importlib.import_module("..adapters.bonsai_confirmed_scope_owner", __package__)
    version = ["old"]
    reads = []

    def facts(scope, *, selected_analysis):
        """Return distinguishable facts while retaining the exact source scope context."""
        reads.append(version[0])
        scene = scope.metric_scene
        objects = tuple(replace(item, type_ref=f"ifc-type:{version[0]}")
                        if item.id == "ifc-object:g3" else item for item in scene.source_objects)
        return replace(scene, source_objects=objects), {}

    owner.analysis_source = SimpleNamespace(read_current_member_analysis=lambda scope: (),
        read_current_form_scale_inputs=facts)
    old_scope = owner.revalidate_current_scope()
    reached, release = Event(), Event()
    saved_freeze, outcome = module.freeze, {}

    def paused_freeze(value):
        """Pause real detachment at the old publication gap, without changing its result."""
        if current_thread().name == "old-form-freeze":
            reached.set()
            assert release.wait(5), "new snapshot did not release the old preparation"
        return saved_freeze(value)

    def prepare_old():
        """Capture whether the obsolete operation was explicitly rejected."""
        try:
            outcome["returned"] = owner.prepare_form_scale_inputs(old_scope)
        except Exception as error:
            outcome["error"] = error

    monkeypatch.setattr(module, "freeze", paused_freeze)
    thread = Thread(target=prepare_old, name="old-form-freeze")
    thread.start()
    try:
        assert reached.wait(5), "old preparation did not reach freeze"
        version[0] = "new"
        new_scope = owner.revalidate_current_scope()
        new_inputs = owner.prepare_form_scale_inputs(new_scope)
    finally:
        release.set()
        thread.join(5)
    assert not thread.is_alive()
    current_inputs = owner.prepare_form_scale_inputs(new_scope)
    current_type = next(item.type_ref for item in current_inputs[0].source_objects
                        if item.id == "ifc-object:g3")
    assert current_type == "ifc-type:new"
    assert current_inputs is new_inputs and reads == ["old", "new"]
    assert isinstance(outcome.get("error"), ValueError)
    assert "exact final current scope" in str(outcome["error"])


def test_form_cache_hit_cannot_return_a_newer_scopes_inputs():
    """A scope switch after releasing its fence cannot change the selected cache hit."""
    from threading import Event, Thread, current_thread, local
    from types import SimpleNamespace

    owner, _, _ = _owner()
    owner.analysis_source = SimpleNamespace(read_current_member_analysis=lambda scope: (),
        read_current_form_scale_inputs=lambda scope, **kwargs: (scope.metric_scene, {}))
    old_scope = owner.revalidate_current_scope()
    old_inputs = owner.prepare_form_scale_inputs(old_scope)
    released, resume = Event(), Event()
    held, underlying = local(), owner.session._lock
    outcome = {}

    class PausedOutermostRelease:
        """Keep real locking and pause an old reader only after its lock fully exits."""

        def __enter__(self):
            """Track reentrant depth while delegating actual exclusion to the session lock."""
            underlying.__enter__()
            held.depth = getattr(held, "depth", 0) + 1
            return self

        def __exit__(self, *arguments):
            """Let a new scope commit at the first boundary no longer protected by the lock."""
            held.depth -= 1
            result = underlying.__exit__(*arguments)
            if current_thread().name == "old-form-hit" and held.depth == 0 and not released.is_set():
                released.set()
                assert resume.wait(5), "new snapshot did not release the cached reader"
            return result

    def read_old():
        """Read the real cache branch with a controlled release boundary."""
        try:
            outcome["returned"] = owner.prepare_form_scale_inputs(old_scope)
        except Exception as error:
            outcome["error"] = error

    owner.session._lock = PausedOutermostRelease()
    thread = Thread(target=read_old, name="old-form-hit")
    thread.start()
    try:
        assert released.wait(5), "cached reader did not release its scope fence"
        new_scope = owner.revalidate_current_scope()
        new_inputs = owner.prepare_form_scale_inputs(new_scope)
    finally:
        resume.set()
        thread.join(5)
        owner.session._lock = underlying
    assert not thread.is_alive()
    assert "error" not in outcome
    assert outcome["returned"] is old_inputs
    assert outcome["returned"] is not new_inputs
    assert owner.prepare_form_scale_inputs(new_scope) is new_inputs


def test_pinned_native_form_handoff_reuses_exact_mesh_and_keeps_trend_exclusive(monkeypatch):
    """The real pinned source preserves type/category and grants Form independent qualification."""
    from types import SimpleNamespace
    from ..scripts.design.group_level import run_group_local_trend_ifc as runner
    from ..features.group_form_scale_scene_input import form_scale_scene_inputs
    from ..features.analysis_substitute_discovery import resolve_function_substitute
    from .test_group_form_scale_ifc import fake_rep, native_family_occurrence

    data = capture("space", "wall", "furniture").to_dict()
    group = {"id": "ifc-group:G", "source_id": "G", "member_refs": ["ifc-object:g3"],
             "group_role": "furniture_group", "provenance": {}}
    data["identity"].update(authored_groups=[group], external_dependencies={"linked_ifc": "a" * 64})
    owner, observed, data = _owner(data)
    product = native_family_occurrence("g3", "native-type", "Family-A")
    product.is_a = lambda: "IfcFurniture"
    product.PredefinedType = "CHAIR"
    product.Representation = SimpleNamespace(Representations=[fake_rep(11, "Analysis")])
    native = SimpleNamespace(by_id=lambda step: product if step == 3 else None,
                             by_type=lambda kind: [product] if kind == "IfcProduct" else [])
    monkeypatch.setattr(runner.ifc_bonsai, "_native_length_unit", lambda _: ("mm", .001, True, {}))
    monkeypatch.setattr(runner.ifc_bonsai, "_native_group_records", lambda _: ())
    monkeypatch.setattr(runner.ifc_bonsai, "_native_world_transform", lambda *_: (
        ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)), None))
    owner.analysis_source = runner._PinnedMetricSource(native, {"project_global_id": "project", "sha256": "a" * 64})
    _, members = form_scale_scene_inputs(current_owner=owner)
    member = members["ifc-object:g3"]
    assert member.type_ref == "ifc-type:native-type"
    assert member.provenance["form_scale_category"]["category_id"] == "chair"
    assert member.provenance["form_scale_family"]["nominal_model_id"] == "Family-A"
    assert member.complete and len(member.meshes) == 1
    selection = owner._selections[0]
    assert member.meshes[0] is selection.meshes[0]
    qualification = member.provenance["geometry_qualification"]
    assert qualification["consumer"] == "group_form_scale"
    assert qualification["substitute_object_id"] != selection.substitute_id
    trend = resolve_function_substitute(owner._scope.metric_scene, member.member_id, "trend")
    assert trend["status"] == "accepted" and trend["substitute_source_object_id"] == selection.substitute_id
    assert not any(item.id == qualification["substitute_object_id"] for item in owner._scope.metric_scene.source_objects)


def test_current_form_scale_v7_uses_independent_capture_namespace(tmp_path):
    """Only matching current source and member assertions qualify the category count."""
    from ..features import group_form_scale_evidence_package as package
    from ..features.field_core import FieldQuery
    from ..features.group_form_scale import FormScaleRecipe
    from ..features.group_form_scale_v7 import CATEGORY_CHANNEL

    data = capture("space", "wall", "furniture", "furniture").to_dict()
    data["identity"]["authored_groups"] = []
    for row in data["records"][2:]:
        key = row["id"]
        data["identity"]["authored_groups"].append({
            "id": "group-" + key, "source_id": "group-" + row["global_id"],
            "member_refs": [key], "group_role": "furniture_group", "provenance": {}})
        row["properties"]["form_scale_category"] = {
            "source_namespace": "a" * 64, "member_id": key, "category_id": "chair",
            "status": "qualified", "method": "fixture category", "source_refs": [key]}
    options = dict(version="7", up=(0., 0., 1.),
        recipe=FormScaleRecipe(4, 1, 0, 1e-8, 1e-8, 100, 1e-8, 1e-8),
        parameter_sources={spec.name: "test:explicit" for spec in package.PARAMETER_SCHEMA.specs},
        cache_path=tmp_path / "v7.json")

    def evaluate(**identity):
        """Confirm each capture before evaluation so identity changes respect the session fence."""
        owner, observed, _ = _owner({**data, "identity": {**data["identity"], **identity}})
        query = FieldQuery(frame="world", plane=observed[0].context.analysis_plane.to_dict())
        result = package.run_group_form_scale_package(current_owner=owner, query=query, **options)
        channel, = (row for row in result["raw_output"].outputs if row.channel == CATEGORY_CHANNEL)
        return result, channel.observation

    missing, score = evaluate()
    assert score is None
    linked = {"linked_ifc": "a" * 64}
    cold, score = evaluate(external_dependencies=linked)
    assert score == 1.0 and cold["model_currentness"] == "current"
    assert not cold["cache_hit"] and cold["cache_key"] != missing["cache_key"]
    warm, score = evaluate(external_dependencies=linked)
    assert warm["cache_hit"] and warm["raw_output"] == cold["raw_output"]
    foreign, score = evaluate(external_dependencies={"linked_ifc": "b" * 64})
    assert score is None and not foreign["cache_hit"]
    assert foreign["cache_key"] != cold["cache_key"]
    assert evaluate(sha256="a" * 64)[1] == 1.0
    assert evaluate(family_namespace="a" * 64)[1] == 1.0
    assert evaluate(sha256="a" * 64, external_dependencies=linked)[1] == 1.0
    assert evaluate(sha256="b" * 64, external_dependencies=linked)[1] is None
    assert evaluate(sha256="a" * 64, external_dependencies={"linked_ifc": "invalid"})[1] is None
    assert evaluate(sha256="a" * 64, external_dependencies={"linked_ifc": None})[1] is None
    assert evaluate(sha256=None, external_dependencies=linked)[1] is None
    assert evaluate(family_namespace=None, external_dependencies=linked)[1] is None


@pytest.mark.parametrize("selected", [False, True])
def test_real_b4_owner_uses_base_revision_and_actual_local_reducer_scene(selected, monkeypatch):
    """Ordinary and selected-wall B4 share existing derivation rather than saved IDs."""
    from .test_blender_analysis_session import selected_wall_scene, selected_wall_refs
    native = selected_wall_scene(remote=selected)
    by_mesh = {mesh.id: mesh for mesh in native.geometries}
    records = []
    for index, source in enumerate(native.source_objects, 1):
        records.append({"id": source.id, "global_id": source.source_id, "step_id": index,
            "project_global_id": "project", "ifc_class": "IfcWall", "role": "wall",
            "properties": {}, "status": "extracted", "binding_verified": True,
            "level_ref": "ifc-object:S1", "container_refs": ["ifc-object:S1"],
            "mesh": by_mesh[source.geometry_refs[0]].to_dict()})
    capture_input = CanonicalCaptureInput(identity={"project_global_id": "project", "ifc_source_identity": "source",
        "schema": "IFC4"}, records=records, diagnostics=(), observation={"scene_token": "fixture"})
    context = StructuralContext.from_plane(_plane(), storey_ref="ifc-object:S1",
        selected_wall_refs=selected_wall_refs() if selected else ())
    live = load_bonsai_capture(capture_input, plane=context.analysis_plane)
    preview = service.evaluate_domain_request(live.scene, context=context, prior=None, action=None)
    active = service.evaluate_domain_request(live.scene, context=context, prior=preview, action=confirmation(preview))
    owner = BonsaiConfirmedScopeOwner(capture_current=lambda: BonsaiScopeObservation(capture_input, context),
                                      session=BonsaiScopeSession(active))
    scope = owner.revalidate_current_scope()
    prepared = owner._prepared
    assert prepared["source_revision"] == digest(structural_source_facts(prepared["base_scene"]))
    assert scope.binding["current_inputs"]["b2_request"] is not None
    assert prepared["frame_id"] == context.structural_frame_key
    if selected:
        assert prepared["selected_wall_scope"] is not None
        assert len(prepared["scene"].source_objects) < len(prepared["base_scene"].source_objects)
    assert scope.original_scene is live.scene or scope.original_scene == live.scene


def test_source_owned_exact_analysis_is_installed_before_final_scope_return():
    """Current fact preparation cannot extend scope after the owner has returned it."""
    from ..features.group_local_trend_inputs import SelectedMemberAnalysis
    owner, observed, data = _owner()
    data["identity"]["authored_groups"] = [{"id": "ifc-group:G", "source_id": "G",
        "member_refs": ["ifc-object:g3"], "group_role": "furniture_group", "provenance": {}}]
    observed[0] = replace(observed[0], capture=CanonicalCaptureInput(**data))

    class ExactSource:
        """Own explicit fixture Analysis facts independently of the prepared receipt."""

        def __init__(self):
            """Record admitted requests for the exact source handoff check."""
            self.calls = []

        def read_current_member_analysis(self, scope):
            """Return a separately owned world/metre Analysis mesh for admitted originals."""
            self.calls.append(scope.admitted_group_ids)
            source = next(item for item in scope.metric_scene.source_objects if item.id == "ifc-object:g3")
            mesh = next(mesh for mesh in scope.metric_scene.geometries if mesh.id in source.geometry_refs)
            mesh = replace(mesh, id="exact-analysis:g3", source_representation_id="ifc-representation:Analysis",
                           local_to_world_provenance={"world_transform_applied": True})
            return (SelectedMemberAnalysis(source.id, "exact-analysis-target:g3", (mesh,), (), (),
                                           ("ifc-representation:Analysis",), True, "g3"),)

        def read_current_wall_directions(self, scope):
            """Leave missing authored wall Axis evidence unavailable."""
            return ()

    exact = ExactSource()
    owner.analysis_source = exact
    scope = owner.revalidate_current_scope()
    assert exact.calls == [("ifc-group:G",)]
    assert "exact_trend_selection" in scope.binding
    assert any(item.id == "exact-analysis-target:g3" for item in scope.metric_scene.source_objects)
    assert all(item.id != "exact-analysis-target:g3" for item in scope.original_scene.source_objects)
    inputs = owner.prepare_local_trend_inputs(scope)
    assert inputs.scope is scope and exact.calls == [("ifc-group:G",)]
    assert inputs.groups[0].coverage["scope_content_fingerprint"] == scope.content_fingerprint
    with pytest.raises(ValueError, match="exact final"):
        owner.prepare_local_trend_inputs(replace(scope, content_fingerprint="foreign"))
