"""Exercise native Grid facts across capture, transport, restoration and source audit."""

from dataclasses import replace
import json

import pytest

from ..adapters import blender_analysis_capture as capture
from ..adapters import bonsai_live, ifc_bonsai
from .test_analysis_requests import _plane
from .test_blender_analysis_capture import runtime, _consume_steps
from .test_bonsai_live import capture as fixture_capture


def _model():
    """Create a native millimetre Grid with a translated, reversed source axis."""
    import ifcopenshell

    model = ifcopenshell.file(schema="IFC4")
    unit = model.create_entity("IfcSIUnit", UnitType="LENGTHUNIT", Prefix="MILLI", Name="METRE")
    project = model.create_entity("IfcProject", GlobalId=ifcopenshell.guid.new(),
        UnitsInContext=model.create_entity("IfcUnitAssignment", Units=[unit]))
    grid = model.create_entity("IfcGrid", GlobalId=ifcopenshell.guid.new(), Name="Native Grid")
    point = model.create_entity("IfcCartesianPoint", Coordinates=(2000., 3000., 0.))
    placement = model.create_entity("IfcAxis2Placement3D", Location=point)
    grid.ObjectPlacement = model.create_entity("IfcLocalPlacement", RelativePlacement=placement)
    for family, endpoints in (("UAxes", ((0., 0.), (5000., 0.))),
                              ("VAxes", ((0., 0.), (0., 6000.)))):
        curve = model.create_entity("IfcPolyline", Points=[model.create_entity(
            "IfcCartesianPoint", Coordinates=coordinates) for coordinates in endpoints])
        setattr(grid, family, [model.create_entity("IfcGridAxis", AxisTag=family,
            AxisCurve=curve, SameSense=False)])
    return model, project, grid


def _facts():
    """Read the real source through the production facts-only IFC boundary."""
    model, _, _ = _model()
    return ifc_bonsai.capture_native_grid_facts(model)


def _captured(facts=None):
    """Attach detached native Grid facts to a valid evaluated furniture capture."""
    data = fixture_capture("furniture").to_dict()
    data["identity"].update(_facts() if facts is None else facts)
    return capture.CanonicalCaptureInput(**json.loads(json.dumps(data)))


def test_native_grid_facts_roundtrip_in_world_metres():
    """Grid placement, native units, declarations and SameSense survive live restoration."""
    captured = _captured()
    live = bonsai_live.load_bonsai_capture(captured, plane=_plane())
    grid, = live.scene.authored_grids
    assert len(live.scene.authored_grid_axes) == len(grid.axis_refs) == 2
    assert live.scene.authored_grid_axes[0].curve_points == ((7., 3., 0.), (2., 3., 0.))
    assert live.scene.authored_grid_axes[0].same_sense is False
    inventory = captured.identity["authored_grid_inventory"]
    assert inventory["status"] == "complete"
    assert inventory["source_unit"]["scale_to_metres"] == .001
    assert grid.provenance["placement_reliable"] is True


def test_native_grid_restore_accepts_frozen_transport_mappings():
    """The typed restoration boundary accepts the immutable canonical representation directly."""
    grids, axes = ifc_bonsai.restore_captured_grid_facts(_captured().identity)
    assert len(grids) == 1
    assert axes[0].curve_points == ((7., 3., 0.), (2., 3., 0.))


@pytest.mark.parametrize("fault", ["repeated_u_axis", "shared_u_v_axis"])
def test_invalid_native_grid_declarations_remain_auditable_without_blocking_physical_scene(fault):
    """Malformed native references stay unavailable without invalidating physical facts."""
    model, _, source_grid = _model()
    original_u = source_grid.UAxes[0]
    if fault == "repeated_u_axis":
        source_grid.UAxes = (original_u, original_u)
    else:
        source_grid.VAxes = (original_u,)
    facts = ifc_bonsai.capture_native_grid_facts(model)
    inventory = facts["authored_grid_inventory"]
    assert inventory["status"] == "failed"
    assert "duplicate identities" in inventory["error"]["failure_message"]
    assert facts["authored_grids"] == facts["authored_grid_axes"] == []
    rejected_grid, = inventory["rejected_facts"]["authored_grids"]
    rejected_axes = inventory["rejected_facts"]["authored_grid_axes"]
    assert len(rejected_axes) == (3 if fault == "repeated_u_axis" else 2)
    assert len({axis["id"] for axis in rejected_axes}) < len(rejected_axes)
    declarations = rejected_grid["provenance"]["declared_axes"]
    assert [row["source_id"] for row in declarations["UAxes"]] == [
        f"ifc-step:{original_u.id()}"] * (2 if fault == "repeated_u_axis" else 1)
    if fault == "shared_u_v_axis":
        assert declarations["VAxes"][0]["source_id"] == declarations["UAxes"][0]["source_id"]
    assert ifc_bonsai.capture_native_grid_facts(model) == facts
    live = bonsai_live.load_bonsai_capture(_captured(facts), plane=_plane())
    original = bonsai_live.load_bonsai_capture(fixture_capture("furniture"), plane=_plane())
    assert not live.scene.authored_grids and not live.scene.authored_grid_axes
    assert live.scene.source_objects == original.scene.source_objects
    assert live.scene.geometries == original.scene.geometries
    assert any(row.get("code") == "authored_grid_inventory_failed" for row in live.diagnostics)


def test_resealed_detached_duplicate_grid_facts_are_still_rejected():
    """A content receipt cannot turn duplicate detached identities into native failure evidence."""
    data = _captured().to_dict()
    data["identity"]["authored_grid_axes"].append(data["identity"]["authored_grid_axes"][0])
    data["identity"]["authored_grid_inventory"]["content_sha256"] = ifc_bonsai._grid_capture_digest(data["identity"])
    with pytest.raises(ValueError, match="duplicate identities"):
        bonsai_live.load_bonsai_capture(capture.CanonicalCaptureInput(**data), plane=_plane())


def test_valid_native_grid_handoff_matches_the_previous_complete_payload():
    """Self-validation must preserve every existing fact and receipt for normal native Grids."""
    model, _, grid = _model()
    grids, axes, uncertainties = ifc_bonsai._native_grid_records(model, .001, ifc_bonsai._load_ifcopenshell())
    expected = {"authored_grids": [item.to_dict() for item in grids],
        "authored_grid_axes": [item.to_dict() for item in axes],
        "authored_grid_inventory": {"version": "ifc-authored-grid-capture/1", "status": "complete",
            "declared_grid_source_ids": [grid.GlobalId], "source_unit": {
                "token": "mm", "scale_to_metres": .001, "declared": True,
                "metadata": {"ifc_class": "IfcSIUnit", "ifc_name": "METRE", "ifc_prefix": "MILLI",
                             "scale_to_metres": .001}},
            "uncertainties": [item.to_dict() for item in uncertainties]}}
    expected["authored_grid_inventory"]["content_sha256"] = ifc_bonsai._grid_capture_digest(expected)
    assert ifc_bonsai.capture_native_grid_facts(model) == expected


@pytest.mark.parametrize("fault", [None, "repeated_u_axis", "shared_u_v_axis"])
def test_begin_and_both_finalizers_carry_the_native_grid_facts(monkeypatch, fault):
    """Capture start and both finalizers must retain the same usable or failed native facts."""
    context, _, _ = runtime(monkeypatch)
    model, _, grid = _model()
    if fault == "repeated_u_axis":
        grid.UAxes = (grid.UAxes[0], grid.UAxes[0])
    elif fault == "shared_u_v_axis":
        grid.VAxes = (grid.UAxes[0],)
    native_reader = ifc_bonsai.capture_native_grid_facts
    facts = native_reader(model)
    # Only the native model handoff is substituted; every lifecycle read runs
    # the production extractor and restoration validator again.
    monkeypatch.setattr(ifc_bonsai, "capture_native_grid_facts", lambda _model: native_reader(model))
    job = capture.begin_analysis_capture(bpy_context=context, scene_token="grid")
    capture.capture_next_batch(job)
    sync = capture.finalize_capture(job)
    cooperative, _ = _consume_steps(capture.finalize_capture_steps(job))
    for captured in (sync, cooperative):
        for name in ifc_bonsai.GRID_CAPTURE_FIELDS:
            assert capture.plain(captured.identity[name]) == facts[name]
        restored = bonsai_live.load_bonsai_capture(captured, plane=_plane())
        assert len(restored.scene.authored_grid_axes) == (2 if fault is None else 0)


def test_finalization_refuses_axis_edit_even_with_unchanged_product_count(monkeypatch):
    """Axis endpoints are source facts, independently of product GUID inventories."""
    context, _, _ = runtime(monkeypatch)
    facts = _facts()
    monkeypatch.setattr(ifc_bonsai, "capture_native_grid_facts", lambda _model: facts)
    job = capture.begin_analysis_capture(bpy_context=context, scene_token="grid")
    capture.capture_next_batch(job)
    facts = json.loads(json.dumps(facts))
    facts["authored_grid_axes"][0]["curve_points"][0][0] += 1
    with pytest.raises(ValueError, match="[Gg]rid.*changed"):
        capture.finalize_capture(job)


def test_cooperative_finalize_rejects_identity_replacement_after_detach(monkeypatch):
    """A source receipt changed during a yield cannot authenticate already-frozen Grid facts."""
    context, _, _ = runtime(monkeypatch)
    facts = _facts()
    native_reader = ifc_bonsai.capture_native_grid_facts
    monkeypatch.setattr(ifc_bonsai, "capture_native_grid_facts", lambda _model: facts)
    job = capture.begin_analysis_capture(bpy_context=context, scene_token="grid")
    capture.capture_next_batch(job)
    native_freeze = capture.freeze_steps

    def replace_after_identity(value):
        """Simulate an owner replacing facts during a cooperative identity freeze."""
        detached = yield from native_freeze(value)
        if value is job.identity:
            nonlocal facts
            facts = native_reader(_model()[0])
            job.identity.update(facts)
        return detached

    monkeypatch.setattr(capture, "freeze_steps", replace_after_identity)
    with pytest.raises(ValueError, match="identity.*changed|Grid.*changed"):
        _consume_steps(capture.finalize_capture_steps(job))


@pytest.mark.parametrize("fault", ["axis", "unit", "missing_axis", "duplicate_axis"])
def test_tampered_grid_handoff_cannot_become_a_live_reference(fault):
    """A detached capture must authenticate the complete inventory before restoration."""
    data = _captured().to_dict()
    if fault == "axis":
        data["identity"]["authored_grid_axes"][0]["curve_points"][0][0] += 1
    elif fault == "unit":
        data["identity"]["authored_grid_inventory"]["source_unit"]["scale_to_metres"] = 1
    elif fault == "missing_axis":
        data["identity"]["authored_grid_axes"].pop()
    else:
        data["identity"]["authored_grid_axes"].append(data["identity"]["authored_grid_axes"][0])
    with pytest.raises(ValueError, match="[Gg]rid"):
        bonsai_live.load_bonsai_capture(capture.CanonicalCaptureInput(**data), plane=_plane())


def test_legacy_and_failed_inventory_are_distinct_from_an_observed_absence(monkeypatch):
    """Old captures and extraction failures cannot claim that IFC contains no Grid."""
    data = fixture_capture().to_dict()
    for name in ("authored_grids", "authored_grid_axes", "authored_grid_inventory"):
        data["identity"].pop(name)
    legacy = bonsai_live.load_bonsai_capture(capture.CanonicalCaptureInput(**data), plane=_plane())
    assert any(row.get("code") == "authored_grid_inventory_not_captured" for row in legacy.diagnostics)
    model, _, _ = _model()
    monkeypatch.setattr(ifc_bonsai, "_native_grid_records", lambda *args: (_ for _ in ()).throw(RuntimeError("reader failed")))
    facts = ifc_bonsai.capture_native_grid_facts(model)
    assert facts["authored_grid_inventory"]["status"] == "failed"
    failed = bonsai_live.load_bonsai_capture(_captured(facts), plane=_plane())
    assert not failed.scene.authored_grids
    assert any(row.get("code") == "authored_grid_inventory_failed" for row in failed.diagnostics)


def test_grid_only_edits_change_full_identity_but_preserve_physical_projection():
    """New Grid metadata must invalidate Grid facts without widening occupancy dependencies."""
    first = _captured()
    model, _, grid = _model()
    grid.UAxes[0].AxisCurve.Points[1].Coordinates = (6000., 0.)
    changed = _captured(ifc_bonsai.capture_native_grid_facts(model))
    full = capture.capture_source_fingerprint
    numeric = capture.numeric_capture_source_fingerprint
    args = lambda item: (item.identity, item.records, item.diagnostics, item.observation)
    assert full(*args(first)) != full(*args(changed))
    assert numeric(*args(first)) == numeric(*args(changed))
    live = bonsai_live.load_bonsai_capture(first, plane=_plane())
    moved = bonsai_live.load_bonsai_capture(changed, plane=_plane())
    assert live.full_fingerprint != moved.full_fingerprint
    assert live.structural_fingerprint == moved.structural_fingerprint
    assert bonsai_live.numeric_source_facts(live.scene) == bonsai_live.numeric_source_facts(moved.scene)


def test_partial_axis_read_preserves_declaration_and_cause(monkeypatch):
    """A failed native curve remains declared instead of shrinking the source Grid."""
    model, _, source_grid = _model()
    failed_curve = source_grid.UAxes[0].AxisCurve.id()
    original = ifc_bonsai._native_curve_points

    def read(curve, scale, module):
        """Fail one real IFC curve while exercising the normal extraction for others."""
        return ((), {"failure_type": "read_failure"}) if curve.id() == failed_curve else original(curve, scale, module)

    monkeypatch.setattr(ifc_bonsai, "_native_curve_points", read)
    live = bonsai_live.load_bonsai_capture(_captured(ifc_bonsai.capture_native_grid_facts(model)), plane=_plane())
    grid, = live.scene.authored_grids
    assert len(live.scene.authored_grid_axes) == len(grid.axis_refs) == 1
    declaration, = grid.provenance["declared_axes"]["UAxes"]
    assert declaration["extraction_status"] == "not_available"
    assert declaration["failure_details"]["failure_type"] == "read_failure"
    assert any(row.get("code") == "unsupported_grid_axis_curve" for row in live.diagnostics)


def test_missing_units_do_not_publish_guessed_metre_grid():
    """A source with axes but no length unit stays explicitly unavailable."""
    model, project, _ = _model()
    project.UnitsInContext = None
    facts = ifc_bonsai.capture_native_grid_facts(model)
    assert facts["authored_grid_inventory"]["status"] == "failed"
    assert facts["authored_grid_inventory"]["declared_grid_source_ids"]
    assert facts["authored_grid_axes"] == facts["authored_grids"] == []
    assert "declared IFC length unit" in facts["authored_grid_inventory"]["error"]["failure_message"]


def _reopenable_capture(tmp_path, *, native_fault=None):
    """Write a complete native IFC and independently pin its detached capture."""
    from scripts.design.group_level import isovist_native_scope as native

    model, project, grid = _model()
    if native_fault == "repeated_u_axis":
        grid.UAxes = (grid.UAxes[0], grid.UAxes[0])
    elif native_fault == "shared_u_v_axis":
        grid.VAxes = (grid.UAxes[0],)
    source = tmp_path / "model.ifc"
    model.write(str(source))
    pinned = native._pin(source)
    data = {"identity": {"project_global_id": project.GlobalId, "ifc_source_identity": "source",
        "schema": "IFC4", "external_dependencies": {"linked_ifc": pinned["sha256"]},
        "authored_groups": [], **ifc_bonsai.capture_native_grid_facts(model)},
        "records": [{"id": "ifc-object:" + grid.GlobalId, "global_id": grid.GlobalId,
            "step_id": grid.id(), "ifc_class": "IfcGrid", "project_global_id": project.GlobalId,
            "binding_verified": True, "mesh": None, "status": "missing_geometry"}],
        "diagnostics": [], "observation": {"scene_token": "transaction"}, "capture_complete": True}
    capture_path = tmp_path / "capture.json"
    capture_path.write_text(json.dumps(data))
    receipt = tmp_path / "capture_receipt.json"
    receipt.write_text(json.dumps({"source": pinned, "binary": str(native.BINARY),
        "transaction": "transaction", "capture": native._pin(capture_path)}))
    return native, pinned, data, capture_path, receipt


@pytest.mark.parametrize("fault", ["repeated_u_axis", "shared_u_v_axis"])
def test_reopened_malformed_native_grid_retains_the_same_failed_audit(tmp_path, fault):
    """An independently reopened malformed source must agree with its failed Grid capture."""
    native, source, data, _, receipt_path = _reopenable_capture(tmp_path, native_fault=fault)
    receipt_sha = native._pin(receipt_path)["sha256"]
    _, captured, _ = native._current_capture(source, receipt_path, receipt_sha)
    for name in ifc_bonsai.GRID_CAPTURE_FIELDS:
        assert capture.plain(captured.identity[name]) == data["identity"][name]
    # The runner imports its standalone adapter namespace; cross this test's
    # package namespace through the same detached wire used by its valid case.
    restored = bonsai_live.load_bonsai_capture(capture.CanonicalCaptureInput(**captured.to_dict()), plane=_plane())
    assert not restored.scene.authored_grids and not restored.scene.authored_grid_axes
    diagnostic, = (row for row in restored.diagnostics if row.get("code") == "authored_grid_inventory_failed")
    assert diagnostic["details"]["status"] == "failed"
    assert "duplicate identities" in diagnostic["details"]["error"]["failure_message"]


@pytest.mark.parametrize("fault", [None, "edited_axis", "missing_axis", "legacy"])
def test_reopened_source_checks_grid_facts_beyond_product_inventory(tmp_path, fault):
    """Even a resealed transport must agree with the independently reopened native source."""
    native, source, data, capture_path, receipt_path = _reopenable_capture(tmp_path)
    if fault == "edited_axis":
        data["identity"]["authored_grid_axes"][0]["curve_points"][0][0] += 1
    elif fault == "missing_axis":
        data["identity"]["authored_grid_axes"].pop()
    elif fault == "legacy":
        for name in ifc_bonsai.GRID_CAPTURE_FIELDS:
            data["identity"].pop(name)
    if fault is not None:
        if fault != "legacy":
            data["identity"]["authored_grid_inventory"]["content_sha256"] = ifc_bonsai._grid_capture_digest(data["identity"])
        capture_path.write_text(json.dumps(data))
        receipt = json.loads(receipt_path.read_text())
        receipt["capture"] = native._pin(capture_path)
        receipt_path.write_text(json.dumps(receipt))
    receipt_sha = native._pin(receipt_path)["sha256"]
    if fault is not None:
        with pytest.raises(ValueError, match="Grid.*current IFC.*recapture"):
            native._current_capture(source, receipt_path, receipt_sha)
        return
    _, captured, _ = native._current_capture(source, receipt_path, receipt_sha)
    restored = bonsai_live.load_bonsai_capture(capture.CanonicalCaptureInput(**captured.to_dict()), plane=_plane())
    assert len(restored.scene.authored_grids) == 1
    assert len(restored.scene.authored_grid_axes) == 2


def test_restored_grid_uses_current_entry_selection_and_plane_guards():
    """One observed Grid is automatic, several need selection and a mismatched plane is refused."""
    from ..features.current_scope_entry import current_grid_arguments
    from ..features.field_core import FieldQuery
    from .test_group_local_trend_evidence_package import _FixtureOwner, _api

    live = bonsai_live.load_bonsai_capture(_captured(), plane=_plane())
    owner = _FixtureOwner(_api())
    owner.scene = replace(owner.scene, authored_grids=live.scene.authored_grids,
                          authored_grid_axes=live.scene.authored_grid_axes)
    scope = owner.revalidate_current_scope()
    query = FieldQuery(frame="current", plane=scope.metric_scene.context.analysis_plane)
    arguments = current_grid_arguments(scope, query=query, axis_envelopes=())
    assert arguments["grid"] == live.scene.authored_grids[0]
    assert arguments["axes"] == live.scene.authored_grid_axes
    with pytest.raises(ValueError, match="plane"):
        current_grid_arguments(scope, query=replace(query, plane=_plane()), axis_envelopes=())
    second = replace(live.scene.authored_grids[0], id="other-grid", source_id="other-source")
    owner.scene = replace(owner.scene, authored_grids=(*live.scene.authored_grids, second))
    multiple = owner.revalidate_current_scope()
    with pytest.raises(ValueError, match="explicit selection"):
        current_grid_arguments(multiple, query=query, axis_envelopes=())
    assert current_grid_arguments(multiple, query=query, grid=second, axis_envelopes=())["grid"] == second
