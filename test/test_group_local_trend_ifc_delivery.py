"""Exercise current IFC refusal, saved readback and output-only A/B handoff."""

from contextlib import contextmanager, nullcontext
from dataclasses import replace
from hashlib import sha256
from html import unescape
from math import cos, radians, sin
from pathlib import Path
import re
from types import SimpleNamespace
from xml.etree import ElementTree

import ifcopenshell
from ifcopenshell import guid
import pytest
from shapely.geometry import box, shape

from ..adapters.blender_analysis_capture import CanonicalCaptureInput
from ..adapters.blender_analysis_session import evaluate_domain_request
from ..adapters.bonsai_live import StructuralContext, load_bonsai_capture
from ..features._analysis_domain_handoff import _inferred_mesh, domain_handoff
from ..features import field_core as core
from ..features import group_local_trend_evidence_package as package
from ..features import group_local_trend_publication as publication
from ..features.group_local_trend_wall_geometry import AnalyticLineCarrier
from ..features.scene_contract import AuthoredGroup, SourceObject
from ..scripts.design.group_level import group_local_trend_saved as saved
from ..scripts.design.group_level import render_group_local_trend_preview as preview
from ..scripts.design.group_level import run_group_local_trend_ifc as runner
from .test_analysis_requests import _object, _plane
from .test_bonsai_live import capture
from .test_group_local_trend_adaptation import _wall
from .test_group_local_trend_evidence_package import _FixtureOwner
from .test_blender_analysis_session import confirmation
from .test_confirmed_analysis_scope import _mesh


SCENE = "controlled-scene"
CONTROL_SOURCE = {"id": "synthetic-current-owner-fixture", "sha256": None}
SVG_NS = {"svg": "http://www.w3.org/2000/svg"}


def _forbidden(*args, **kwargs):
    """Fail loudly if an offline reader reaches a current or numerical path."""
    pytest.fail("Unexpected current observation, IFC extraction, cache, or score computation")


def _control_owner(*, partial=False, empty=False):
    """Use the real package fixture with distinct A/B and a qualified wall."""
    owner = _FixtureOwner(package, empty=empty, partial=partial)

    def adjust(inputs):
        """Add a differently oriented source and a deliberately excluded original wall."""
        if empty:
            return inputs
        carrier = AnalyticLineCarrier((44., 10.), (52., 24.), "Axis:源")
        wall = _wall(carrier, identity='wall:北"')
        wall = replace(wall, source_refs=("Axis:源",), coverage={**wall.coverage,
            "scope_content_fingerprint": inputs.scope.content_fingerprint, "domain_ref": inputs.scope.analysis_domain.id,
            "analysis_plane": inputs.scope.original_scene.context.analysis_plane.to_dict()})
        excluded = replace(wall, wall_id="outside-wall", carriers=(), support_intervals=(),
            coverage={**wall.coverage, "scope_status": "excluded", "support_status": "not_available"},
            failures=({"reason": "outside_confirmed_domain"},))
        return replace(inputs, walls=(wall, excluded))

    owner.adjust = adjust
    return owner


def _rich_control_owner(*, distinct_pair=False):
    """Build a controlled domain with a hole, a multipart Body and excluded originals."""
    owner = _control_owner()
    scene = owner.scene
    plane = scene.context.analysis_plane
    domain = _inferred_mesh(box(0, 0, 120, 100).difference(box(59, 42, 72, 61)), plane,
                            "controlled-room", "fixture", "fixture")
    body = _inferred_mesh(box(17, 40, 46, 62).difference(box(26, 46, 36, 56)), plane,
                          "controlled-left", "fixture", "fixture")
    extra = _mesh("mesh_left_extra", 19., 66., 27., 72.)
    right = _mesh("mesh_right", 82., 46., 130., 60.)
    outside = _mesh("mesh_outside", 126., 30., 140., 39.)
    touch = _mesh("mesh_touch", 120., 65., 127., 73.)
    owner.scene = replace(scene, analysis_domain=replace(scene.analysis_domain, geometry_refs=(domain.id,)),
        geometries=tuple(mesh for mesh in scene.geometries if mesh.id not in {"mesh_left", "mesh_right"})
            + (domain, body, extra, right, outside, touch),
        source_objects=tuple(replace(item, geometry_refs=(body.id, extra.id)) if item.id == "left_table" else item
                             for item in scene.source_objects)
            + (SourceObject("outside_table", source_role="furniture", geometry_refs=(outside.id,)),
               SourceObject("boundary_table", source_role="furniture", geometry_refs=(touch.id,)),
               SourceObject("missing:原", source_role="furniture", geometry_refs=("missing_body",))),
        authored_groups=scene.authored_groups + (
            AuthoredGroup("outside", None, ("outside_table",), "furniture_group"),
            AuthoredGroup("boundary", None, ("boundary_table",), "furniture_group"),
            AuthoredGroup('group:"未解"', None, ("missing:原",), "furniture_group")))
    if distinct_pair:
        # Give the right original a different Analysis axis without moving its Body.
        c, s = cos(radians(30)), sin(radians(30))
        original = next(mesh for mesh in owner.scene.geometries if mesh.id == "analysis-right-mesh")
        tilted = replace(original, vertices=tuple((c*x - s*y, s*x + c*y, z) for x, y, z in original.vertices))
        owner.scene = replace(owner.scene, geometries=tuple(
            tilted if mesh.id == original.id else mesh for mesh in owner.scene.geometries))
        owner.selections = tuple(replace(item, meshes=(tilted,)) if item.member_id == "right_table" else item
                                 for item in owner.selections)
    scope = owner.scope_arguments
    parameters = dict(candidates=(), frame_request=scope["frame_request"], source_revision=scope["current_source_revision"],
                      frame_id=scope["current_frame_id"])
    initial = domain_handoff(owner.scene, session_state=None, action=None, expected_session_revision=None,
                             expected_source_revision=None, **parameters)
    active = domain_handoff(owner.scene, session_state=initial["session_state"], action=confirmation(initial),
                            expected_session_revision=0, expected_source_revision=scope["current_source_revision"], **parameters)
    scope.update(domain_session=active, current_session_state=active["session_state"])
    return owner


def _save_control(directory, *, owner=None, cache_path=None, require_raw_cache_hit=False):
    """Evaluate through the accepted owner API and write a controlled publication."""
    owner = _control_owner() if owner is None else owner
    result = package.run_group_local_trend_package(scene_id=SCENE, current_owner=owner,
        cache_path=cache_path, require_raw_cache_hit=require_raw_cache_hit)
    digest = saved.save_local_trend(directory, result, scene_id=SCENE, source=CONTROL_SOURCE, origin=saved.CONTROL)
    return result, digest


def _overwrite(directory, name, mutate):
    """Change one artifact and repin the outer bytes to exercise an inner join."""
    path = directory / name
    changed = saved.strict_json(path.read_bytes())
    mutate(changed)
    payload = saved.json_bytes(changed)
    path.write_bytes(payload)
    manifest_path = directory / saved.MANIFEST
    manifest = saved.strict_json(manifest_path.read_bytes())
    manifest["artifacts"][name] = saved.artifact_identity(payload)
    if name == "raw_receipt.json":
        manifest["receipt_fingerprint"] = changed["receipt_fingerprint"]
    manifest_bytes = saved.json_bytes(manifest)
    manifest_path.write_bytes(manifest_bytes)
    return sha256(manifest_bytes).hexdigest()


def test_ifc_path_bytes_and_project_are_checked_before_the_owner(tmp_path, monkeypatch):
    """Reject wrong path, wrong bytes and a wrong native project before a live call."""
    path = tmp_path / "pinned.ifc"
    path.write_bytes(b"IFC fixture")
    monkeypatch.setattr(runner, "PINNED_SOURCE", path)
    monkeypatch.setattr(runner, "PINNED_BYTES", path.stat().st_size)
    monkeypatch.setattr(runner, "PINNED_SHA256", "wrong-hash")
    monkeypatch.setattr(runner.ifc_bonsai, "_open_source", _forbidden)
    with pytest.raises(ValueError, match="pinned IFC path"):
        runner._open_pinned_ifc(tmp_path / "unregistered.ifc")
    with pytest.raises(ValueError, match="byte count or SHA-256"):
        runner._open_pinned_ifc(path)
    monkeypatch.setattr(runner, "PINNED_SHA256", sha256(path.read_bytes()).hexdigest())

    def wrong_project(path, backend):
        """Supply a native-shaped wrong project without parsing any geometry."""
        return SimpleNamespace(schema="IFC4", by_type=lambda kind: [SimpleNamespace(GlobalId="other")])

    monkeypatch.setattr(runner.ifc_bonsai, "_open_source", wrong_project)
    with pytest.raises(ValueError, match="registered IFC4 project"):
        runner._open_pinned_ifc(path)


def test_saved_domain_cannot_authorize_current_ifc(tmp_path, monkeypatch):
    """No provider gives explicit unavailability and writes no raw, cache or preview."""
    monkeypatch.setattr(runner, "_open_pinned_ifc", lambda path: (object(), CONTROL_SOURCE))
    monkeypatch.setattr(runner, "run_group_local_trend_package", _forbidden)
    output, cache = tmp_path / "result", tmp_path / "cache.json"
    response = runner.run_current_ifc(scene_id=SCENE, output=output, cache_path=cache)
    assert response["status"]["reasons"] == [{"reason": "current_bonsai_scope_provider_unavailable"}]
    assert response["raw_output"] is response["contract"] is response["manifest_sha256"] is None
    with pytest.raises(TypeError, match="historical transports"):
        runner.run_current_ifc(scene_id=SCENE, output=output, provider={"current": {"status": "active"}})
    assert not output.exists() and not cache.exists()


def test_stale_active_transport_refuses_before_metric_and_cache(tmp_path, monkeypatch):
    """The actual stale owner reducer path prevents warm cache reuse and persists refusal."""
    owner = _control_owner()
    cache = tmp_path / "raw.json"
    _save_control(tmp_path / "original", owner=owner, cache_path=cache)
    owner.scope_arguments["current_source_revision"] = "new-current-source"
    provider = runner.CurrentBonsaiIfcProvider(runner.BonsaiScopeSession(), nullcontext, _forbidden)
    monkeypatch.setattr(runner, "_open_pinned_ifc", lambda path: (object(), CONTROL_SOURCE))
    monkeypatch.setattr(runner, "_current_owner", lambda provider, native, source: owner)
    for module, name in ((owner, "prepare_local_trend_inputs"), (package, "load_raw_entry"),
                         (package, "calculate_local_trend_adaptation"), (runner, "save_local_trend")):
        monkeypatch.setattr(module, name, _forbidden)
    output = tmp_path / "stale"
    result = runner.run_current_ifc(scene_id=SCENE, output=output, provider=provider, cache_path=cache)
    assert result["status"]["freshness"] == "unavailable"
    assert owner.scope_arguments["current_session_state"]["invalidated"]
    assert not output.exists()


def test_native_analysis_reader_reads_only_admitted_original_members(monkeypatch):
    """Disjoint authored groups and repeated eligible members cannot expand native extraction."""
    source_pin = {"project_global_id": "project", "sha256": "pinned"}
    context = SimpleNamespace(world_coordinate_system={"project_global_id": "project",
        "external_dependencies": {"linked_ifc": "pinned"}})
    left = SimpleNamespace(id="ifc-object:left", source_id="left", source_class="IfcFurniture", provenance={"step_id": 42})
    right = SimpleNamespace(id="ifc-object:right", source_id="right", source_class="IfcFurniture", provenance={"step_id": 43})
    scene = SimpleNamespace(context=context, source_objects=(left, right), authored_groups=(
        SimpleNamespace(id="a", member_refs=(left.id,)), SimpleNamespace(id="b", member_refs=(right.id,)),
        SimpleNamespace(id="c", member_refs=(left.id,))))
    scope = SimpleNamespace(original_scene=scene, metric_scene=scene, admitted_group_ids=("a", "c"))
    calls = []

    def lookup(step):
        """Reject direct lookup of the excluded original."""
        assert step == 42
        return SimpleNamespace(GlobalId="left", is_a=lambda: "IfcFurniture")

    def extract(entity, **binding):
        """Capture the exact selected owner and once-converted placement handoff."""
        calls.append(binding)
        return "selected"

    monkeypatch.setattr(runner.ifc_bonsai, "_native_length_unit", lambda model: ("mm", .001, True, None))
    monkeypatch.setattr(runner.ifc_bonsai, "_native_world_transform", lambda entity, scale, source_id: ("world", None))
    monkeypatch.setattr(runner, "read_ifc_member_analysis", extract)
    adapter = runner._PinnedMetricSource(SimpleNamespace(by_id=lookup), source_pin)
    assert adapter.read_current_member_analysis(scope) == ("selected",)
    assert calls == [{"member_id": left.id, "substitute_id": f"{left.id}:exact-ifc-analysis:trend",
                      "source_id": "left", "length_scale": .001, "world_transform": "world", "placement_error": None}]


def test_generic_capture_requires_explicit_selected_body_binding(monkeypatch):
    """The provider cannot use a generic evaluated mesh as complete pinned Body."""
    item = SimpleNamespace(id=lambda: 61)
    rep = SimpleNamespace(RepresentationIdentifier="Body", id=lambda: 60, Items=(item,))
    entity = SimpleNamespace(GlobalId="source", is_a=lambda: "IfcFurniture",
                             Representation=SimpleNamespace(Representations=(rep,)))
    mesh = {"vertices": [[0, 0, 0], [1, 0, 0], [0, 1, 0]], "triangles": [[0, 1, 2]],
            "units": "m", "transform_applied": True, "to_mesh_seconds": 2.}
    record = {"id": "ifc-object:source", "global_id": "source", "step_id": 7,
              "ifc_class": "IfcFurniture", "mesh": mesh, "status": "extracted"}
    capture = SimpleNamespace(records=[record])
    groups = [{"group_role": "furniture_group", "member_refs": [record["id"]]}]
    adapter = runner._PinnedMetricSource(SimpleNamespace(by_id=lambda step: entity), {})
    monkeypatch.setattr(adapter, "_length_scale", lambda: 1.)
    proof = {record["id"]: {"representations": [{"representation": "ifc-step:60", "items": ["ifc-step:61"]}],
                           "placement_world_m": runner.plain(runner.ifc_bonsai._native_world_transform(entity, 1., "source")[0]),
                           "mesh_digest": runner.captured_body_digest(mesh)}}
    with pytest.raises(runner.CurrentIfcUnavailable, match="complete_live_selected_body_unavailable"):
        adapter.verify_capture_body(capture, groups, {})
    mesh["to_mesh_seconds"] = 1.
    assert adapter.verify_capture_body(capture, groups, proof) == proof
    mesh["vertices"][0][0] = .5
    with pytest.raises(runner.CurrentIfcUnavailable, match="complete_live_selected_body_unavailable"):
        adapter.verify_capture_body(capture, groups, proof)


def test_guarded_provider_connects_actual_owner_and_preserves_missing_analysis(tmp_path, monkeypatch):
    """Exercise the runner through Task 5 against a controlled native-shaped model."""
    path = tmp_path / "control.ifc"
    pin = {"path": str(path.resolve()), "sha256": "a" * 64, "bytes": 10, "schema": "IFC4", "project_global_id": "project"}
    data = capture("space", "furniture").to_dict()
    data["records"][0].update(ifc_class="IfcSpace", role="space", level_ref="ifc-object:storey-1",
                              container_refs=["ifc-object:storey-1"])
    group = AuthoredGroup("ifc-group:g", "g", ("ifc-object:g2",), "furniture_group")
    data["identity"].update(authored_groups=[group.to_dict()], external_dependencies={"linked_ifc": pin["sha256"]})
    current = CanonicalCaptureInput(**data)
    context = StructuralContext.from_plane(_plane())
    neutral = load_bonsai_capture(current, plane=context.analysis_plane)
    arguments = dict(context=context, domain_source_id="g1", storey_ref="ifc-object:storey-1")
    initial = evaluate_domain_request(neutral.scene, prior=None, action=None, **arguments)
    active = evaluate_domain_request(neutral.scene, prior=initial, action=confirmation(initial), **arguments)
    session = runner.BonsaiScopeSession(active)
    observation = runner.BonsaiScopeObservation(current, context, "g1", "ifc-object:storey-1")
    body = SimpleNamespace(RepresentationIdentifier="Body", id=lambda: 60, Items=(SimpleNamespace(id=lambda: 61),))
    source = SimpleNamespace(GlobalId="g2", is_a=lambda: "IfcFurniture",
                             Representation=SimpleNamespace(Representations=(body,)))
    calls = []
    linked_path = [path]

    def original(step):
        """The measured occurrence must be the one admitted furniture member."""
        assert step == 2
        calls.append("occurrence")
        return source

    native = SimpleNamespace(by_id=original, by_type=lambda kind: [])
    placement, _ = runner.ifc_bonsai._native_world_transform(source, 1., "g2")
    proof = {"ifc-object:g2": {"representations": [{"representation": "ifc-step:60", "items": ["ifc-step:61"]}],
                              "placement_world_m": runner.plain(placement),
                              "mesh_digest": runner.captured_body_digest(current.records[1]["mesh"])}}

    @contextmanager
    def transaction():
        """Record the host transaction boundaries for the controlled application."""
        calls.append("guard-enter")
        yield
        calls.append("guard-exit")

    def observe(model):
        """Hand the owner canonical capture and independently bound Body evidence."""
        assert model is native and calls[-1] == "guard-enter"
        calls.append("observe")
        return runner.QualifiedIfcObservation(observation, linked_path[0], proof)

    monkeypatch.setattr(runner, "_open_pinned_ifc", lambda path: (native, pin))
    monkeypatch.setattr(runner.ifc_bonsai, "_native_group_records", lambda model: (group,))
    monkeypatch.setattr(runner.ifc_bonsai, "_native_length_unit", lambda model: ("m", 1., True, None))
    provider = runner.CurrentBonsaiIfcProvider(session, transaction, observe)
    directory = tmp_path / "guarded"
    result = runner.run_current_ifc(scene_id=SCENE, source=path, output=directory, provider=provider,
                                    trend_cache_directory=tmp_path / "directions")
    opened = saved.load_saved_local_trend(directory, manifest_sha256=result["manifest_sha256"])
    assert calls == ["guard-enter", "observe", "occurrence", "occurrence", "guard-exit"]
    assert opened.manifest["source"] == pin and session.active
    selection, = opened.audit["selections"]
    assert selection["member_id"] == "ifc-object:g2" and selection["complete"] is False and selection["failures"]
    assert result["current_inputs"].source_identity["ifc_selected_body"]["ifc-object:g2"]["mesh_digest"] == (
        proof["ifc-object:g2"]["mesh_digest"])
    # A fresh capture still validates the link and Body, even when the unavailable
    # direction itself comes from a saved publication with compact provenance.
    from ..features import group_trend_alignment_field as trend
    with monkeypatch.context() as warm:
        warm.setattr(trend, "_last_description", None)
        warm.setattr(trend, "_trend_description", _forbidden)
        again = runner.run_current_ifc(scene_id=SCENE, source=path, output=tmp_path / "again",
            provider=provider, trend_cache_directory=tmp_path / "directions")
    assert calls.count("observe") == 2
    assert again["current_inputs"].trend_envelopes == result["current_inputs"].trend_envelopes
    assert again["raw_output"] == result["raw_output"]
    linked_path[0] = tmp_path / "changed.ifc"
    refused = runner.run_current_ifc(scene_id=SCENE, source=path, output=tmp_path / "changed", provider=provider)
    assert refused["status"]["reasons"] == [{"reason": "live_ifc_locator_does_not_match_pinned_path"}]
    assert session.session_state["invalidated"] and not session.active
    linked_path[0] = path
    monkeypatch.setattr(runner._PinnedMetricSource, "read_current_member_analysis", _forbidden)
    monkeypatch.setattr(package, "load_raw_entry", _forbidden)
    restored = runner.run_current_ifc(scene_id=SCENE, source=path, output=tmp_path / "restored", provider=provider,
                                     cache_path=tmp_path / "previous.json")
    assert restored["raw_output"] is None and session.session_state["invalidated"] and not session.active


def _synthetic_ifc_parts(model, context, identifier, mesh, *, placed=False, split=False):
    """Author direct IFC triangle parts from an independently defined world mesh."""
    if placed:
        # Invert the known +90-degree placement with metre translation (3, 4, 1).
        coordinates = [(1000 * (y - 4), 1000 * (3 - x), 1000 * (z - 1)) for x, y, z in mesh.vertices]
    else:
        coordinates = [tuple(1000 * component for component in point) for point in mesh.vertices]
    points = model.create_entity("IfcCartesianPointList3D", CoordList=coordinates)
    faces = [model.create_entity("IfcIndexedPolygonalFace", CoordIndex=[index + 1 for index in face])
             for face in mesh.triangle_indices]
    mesh_faces = (faces[:6], faces[6:]) if split else (faces,)
    items = [model.create_entity("IfcPolygonalFaceSet", Coordinates=points, Faces=part_faces, Closed=not split)
             for part_faces in mesh_faces]
    return model.create_entity("IfcShapeRepresentation", ContextOfItems=context,
                               RepresentationIdentifier=identifier, RepresentationType="Tessellation", Items=items)


def test_parsed_ifc_current_runner_publishes_all_admitted_world_analysis_parts(tmp_path, monkeypatch):
    """Publish and reopen exact native Analysis through the guarded public runner and owner."""
    model = ifcopenshell.file(schema="IFC4")
    origin = model.create_entity("IfcCartesianPoint", Coordinates=(0., 0., 0.))
    identity = model.create_entity("IfcAxis2Placement3D", Location=origin)
    rep_context = model.create_entity("IfcGeometricRepresentationContext", ContextType="Model",
                                      CoordinateSpaceDimension=3, Precision=1e-8, WorldCoordinateSystem=identity)
    length = model.create_entity("IfcSIUnit", UnitType="LENGTHUNIT", Prefix="MILLI", Name="METRE")
    angle = model.create_entity("IfcSIUnit", UnitType="PLANEANGLEUNIT", Name="RADIAN")
    units = model.create_entity("IfcUnitAssignment", Units=[length, angle])
    project = model.create_entity("IfcProject", GlobalId=guid.new(), UnitsInContext=units,
                                  RepresentationContexts=[rep_context])
    storey = model.create_entity("IfcBuildingStorey", GlobalId=guid.new())
    space = model.create_entity("IfcSpace", GlobalId=guid.new())
    model.create_entity("IfcRelAggregates", GlobalId=guid.new(), RelatingObject=storey, RelatedObjects=[space])

    translated = model.create_entity("IfcCartesianPoint", Coordinates=(3000., 4000., 1000.))
    turned = model.create_entity("IfcDirection", DirectionRatios=(0., 1., 0.))
    placement_axis = model.create_entity("IfcAxis2Placement3D", Location=translated, RefDirection=turned)
    placement = model.create_entity("IfcLocalPlacement", RelativePlacement=placement_axis)
    crossing = model.create_entity("IfcFurniture", GlobalId=guid.new(), ObjectPlacement=placement)
    outside = model.create_entity("IfcFurniture", GlobalId=guid.new(), ObjectPlacement=placement)
    expected_matrix = ((0., -1., 0., 3.), (1., 0., 0., 4.), (0., 0., 1., 1.), (0., 0., 0., 1.))

    data = capture("space", "furniture", "furniture").to_dict()
    models = (
        (space, "space", (0, 0, 0, 5, 5, 3), None),
        (crossing, "furniture", (4, 1, 0, 6, 2, 2), (4, 1, 0, 4.5, 2, 1)),
        (outside, "furniture", (7, 1, 0, 8, 2, 2), (7, 1, 0, 7.5, 2, 1)),
    )
    body_proofs = {}
    expected_parts = {}
    for record, (entity, role, body_bounds, analysis_bounds) in zip(data["records"], models, strict=True):
        _, body_mesh = _object(str(entity.id()), body_bounds, role=role)
        body = _synthetic_ifc_parts(model, rep_context, "Body", body_mesh, placed=analysis_bounds is not None)
        record_id = f"ifc-object:{entity.GlobalId}"
        record.update(id=record_id, global_id=entity.GlobalId, step_id=entity.id(), ifc_class=entity.is_a(),
                      project_global_id=project.GlobalId, mesh=body_mesh.to_dict())
        representations = [body]
        if analysis_bounds is None:
            storey_ref = f"ifc-object:{storey.GlobalId}"
            record.update(level_ref=storey_ref, container_refs=[storey_ref])
        else:
            # Give each member a separate narrower Analysis so Body fallback is observable.
            _, analysis_mesh = _object(f"analysis:{entity.id()}", analysis_bounds, role=role)
            analysis = _synthetic_ifc_parts(model, rep_context, "Analysis", analysis_mesh, placed=True, split=True)
            representations.append(analysis)
            expected_parts[entity.GlobalId] = (f"ifc-step:{analysis.id()}",
                tuple(f"ifc-step:{item.id()}" for item in analysis.Items), set(analysis_mesh.vertices))
            group = model.create_entity("IfcGroup", GlobalId=guid.new(), ObjectType="furniture_group")
            model.create_entity("IfcRelAssignsToGroup", GlobalId=guid.new(), RelatingGroup=group, RelatedObjects=[entity])
            body_proofs[record_id] = {
                "representations": [{"representation": f"ifc-step:{body.id()}",
                                     "items": [f"ifc-step:{item.id()}" for item in body.Items]}],
                "placement_world_m": runner.plain(expected_matrix),
                "mesh_digest": runner.captured_body_digest(record["mesh"]),
            }
        entity.Representation = model.create_entity("IfcProductDefinitionShape", Representations=representations)

    source = tmp_path / "millimetre-control.ifc"
    model.write(str(source))
    source_bytes = source.read_bytes()
    pin = sha256(source_bytes).hexdigest()
    monkeypatch.setattr(runner, "PINNED_SOURCE", source)
    monkeypatch.setattr(runner, "PINNED_BYTES", len(source_bytes))
    monkeypatch.setattr(runner, "PINNED_SHA256", pin)
    monkeypatch.setattr(runner, "PINNED_PROJECT", project.GlobalId)
    data["identity"].update(project_global_id=project.GlobalId, external_dependencies={"linked_ifc": pin},
                            authored_groups=[group.to_dict() for group in runner.ifc_bonsai._native_group_records(model)])
    current = CanonicalCaptureInput(**data)
    frame = StructuralContext.from_plane(_plane())
    scene = load_bonsai_capture(current, plane=frame.analysis_plane).scene
    arguments = dict(context=frame, domain_source_id=space.GlobalId, storey_ref=f"ifc-object:{storey.GlobalId}")
    initial = evaluate_domain_request(scene, prior=None, action=None, **arguments)
    active = evaluate_domain_request(scene, prior=initial, action=confirmation(initial), **arguments)
    assert active["current"]["status"] == "active"
    session = runner.BonsaiScopeSession(active)
    observation = runner.BonsaiScopeObservation(current, **arguments)
    provider = runner.CurrentBonsaiIfcProvider(session, nullcontext,
        lambda _: runner.QualifiedIfcObservation(observation, source, body_proofs))
    read_native = runner.read_ifc_member_analysis
    read_members = []

    def observe_native_read(entity, **binding):
        """Record the exact original roster while running the unmodified native reader."""
        read_members.append(entity.GlobalId)
        return read_native(entity, **binding)

    monkeypatch.setattr(runner, "read_ifc_member_analysis", observe_native_read)
    directory = tmp_path / "publication"
    result = runner.run_current_ifc(scene_id=SCENE, source=source, output=directory, provider=provider)
    opened = saved.load_saved_local_trend(directory, manifest_sha256=result["manifest_sha256"])
    assert source.read_bytes() == source_bytes and session.active
    assert read_members == [crossing.GlobalId]
    assert opened.manifest["source"]["sha256"] == pin
    saved_selection, = opened.audit["selections"]
    assert saved_selection["member_id"] == f"ifc-object:{crossing.GlobalId}"
    assert saved_selection["complete"] is True and not saved_selection["failures"]

    representation_ref, part_refs, expected_vertices = expected_parts[crossing.GlobalId]
    assert saved_selection["selected_refs"] == [representation_ref]
    assert tuple(part["source_part_ref"] for part in saved_selection["parts"]) == part_refs
    assert all(part["status"] == "extracted" for part in saved_selection["parts"])
    assert len(saved_selection["meshes"]) == len(part_refs) == 2
    world_vertices = set()
    for mesh in saved_selection["meshes"]:
        provenance = mesh["local_to_world_provenance"]
        assert mesh["units"] == "m" and mesh["source_representation_id"] == representation_ref
        assert provenance["world_transform_applied"] is True
        assert provenance["source_scale_to_metres"] == .001
        assert provenance["world_transform_with_metre_translation"] == runner.plain(expected_matrix)
        world_vertices.update(tuple(vertex) for vertex in mesh["vertices"])
    assert world_vertices == expected_vertices

    groups = {item["admission"]["status"]: item for item in opened.audit["groups"]}
    assert set(groups) == {"admitted", "outside"}
    assert shape(groups["admitted"]["admission"]["footprint"]).bounds == (4., 1., 6., 2.)
    assert shape(opened.plan["domain"]).bounds == (0., 0., 5., 5.)


def test_saved_roundtrip_keeps_every_published_row_source_and_receipt(tmp_path):
    """Keep exact observation containers and distinguish native source and diagnostics joins."""
    result, pin = _save_control(tmp_path / "publication")
    opened = saved.load_saved_local_trend(tmp_path / "publication", manifest_sha256=pin)
    assert opened.manifest["view"] == {
        "version": "group-local-trend-preview/2",
        "implementation": {"bytes": 25287,
                           "sha256": "9dc19a7f5f92257461323e7b6c54ee130e7b10350097d94905ad1909158c6a1f"},
    }
    typed = core.serialize_evidence_package_output(result["raw_output"])
    assert core.serialize_evidence_package_output(opened.raw) == typed
    assert opened.contract == result["contract"]
    assert len(opened.table["rows"]) == 3 + 18 + 12 + 11
    assert len({row["row_id"] for row in opened.table["rows"]}) == len(typed["outputs"])
    assert [item["envelope"] for item in opened.table["source_envelopes"].values()] == typed["source_envelopes"]
    row_ids = {row["row_id"] for row in opened.table["rows"]}
    for table_row, raw_row in zip(opened.table["rows"], typed["outputs"], strict=True):
        assert {key: table_row[key] for key in raw_row} == raw_row
        assert {table_row["diagnostics_row_id"], table_row["recipe_row_id"]} <= row_ids
        for reference in table_row["derived_from"]:
            assert reference["channel"] in opened.table["source_envelopes"][reference["result_identity"]]["channels"]
    wall_row = next(row for row in opened.table["rows"] if row["wall_id"] == 'wall:北"' and row["mode"] == "A")
    assert set(wall_row["observation"]) == {"weighted_numerator", "weighted_denominator", "core_numerator", "core_mass"}
    assert opened.plan["walls"][0]["scope_status"] == "excluded"


def test_renderer_uses_exact_saved_ab_without_current_owner_or_score(tmp_path, monkeypatch):
    """Distinct mode colors and tooltips come from the published combined node fields."""
    directory, output = tmp_path / "publication", tmp_path / "preview"
    _, pin = _save_control(directory)
    opened = saved.load_saved_local_trend(directory, manifest_sha256=pin)
    for module, name in ((package, "calculate_local_trend_adaptation"), (package, "run_group_local_trend_package"),
                         (package, "load_raw_entry"), (package, "save_raw_output"), (package.EvidencePackage, "evaluate"),
                         (runner.BonsaiConfirmedScopeOwner, "revalidate_current_scope"),
                         (runner.BonsaiConfirmedScopeOwner, "prepare_local_trend_inputs"),
                         (runner.ifc_bonsai, "_open_source")):
        monkeypatch.setattr(module, name, _forbidden)
    preview.render_preview(directory, output, manifest_sha256=pin)
    colors = []
    for mode in ("A", "B"):
        svg = ElementTree.parse(output / f"mode_{mode}.svg")
        group = svg.find('.//svg:g[@data-group="group_left"]', SVG_NS)
        member = group.find('svg:path[@data-member="left_table"]', SVG_NS)
        row = next(row for row in opened.table["rows"] if row["target"]["id"] == "group_left" and row["channel"] == f"combined_{mode}")
        assert member.attrib["fill"] == preview._color(row["observation"])
        assert f'{row["observation"]:.3f}' in member.find("svg:title", SVG_NS).text
        assert f'href="index.html#{preview._anchor(row)}"' in (output / f"mode_{mode}.svg").read_text(encoding="utf-8")
        colors.append(member.attrib["fill"])
    assert len(set(colors)) == 2
    html = (output / "index.html").read_text(encoding="utf-8")
    assert "Controlled fixture" in html and "outside_confirmed_domain" in html and pin in html


def test_complete_same_plane_drawings_keep_holes_parts_crossing_and_exclusions(tmp_path):
    """Keep native Body topology and use audit status independently of score color."""
    directory, output = tmp_path / "publication", tmp_path / "preview"
    _, pin = _save_control(directory, owner=_rich_control_owner())
    opened = saved.load_saved_local_trend(directory, manifest_sha256=pin)
    preview.render_preview(directory, output, manifest_sha256=pin)
    groups = {group["group_id"]: group for group in opened.plan["groups"]}
    assert len(shape(opened.plan["domain"]).interiors) == 1
    left = shape(groups["group_left"]["members"][0]["footprint"])
    assert len(left.geoms) == 2 and sum(len(item.interiors) for item in left.geoms) == 1
    assert shape(groups["group_right"]["members"][0]["footprint"]).bounds[2] == 130.
    assert shape(opened.plan["domain"]).bounds[2] == 120.
    assert groups["boundary"]["status"] == "boundary_only" and groups["outside"]["status"] == "outside"
    assert groups['group:"未解"']["members"][0]["footprint"] is None
    assert {row["target"]["id"] for row in opened.table["rows"] if row["target"]["kind"] == "furniture_group"} == {
        "group_left", "group_right"}
    svg = ElementTree.parse(output / "mode_A.svg")
    left_path = svg.find('.//svg:path[@data-member="left_table"]', SVG_NS)
    assert left_path.attrib["fill-rule"] == "evenodd" and left_path.attrib["d"].count("M ") == 3
    assert svg.find('.//svg:g[@data-group="group_left"]', SVG_NS).attrib["data-status"] == "partial"
    assert svg.find('.//svg:path[@data-member="missing:原"]', SVG_NS) is None
    assert "missing:原" in (output / "index.html").read_text(encoding="utf-8")


def test_preview_reaches_every_saved_address_on_the_original_plan(tmp_path):
    """Show each reading and receipt with the same complete original plan in both modes."""
    directory, output = tmp_path / "publication", tmp_path / "preview"
    _, pin = _save_control(directory, owner=_rich_control_owner(distinct_pair=True))
    opened = saved.load_saved_local_trend(directory, manifest_sha256=pin)
    rows = opened.table["rows"]
    pair = [row for row in rows if row["channel"] in {"pair_A", "pair_B"}]
    assert pair[0]["observation"] == pytest.approx(.75)
    assert pair[1]["observation"] == pytest.approx(.25)
    preview.render_preview(directory, output, manifest_sha256=pin, include_debug_payloads=True)
    html = (output / "index.html").read_text(encoding="utf-8")
    missing = [row["channel"] for row in rows if row["mode"] and f'href="#{preview._anchor(row)}"' not in html]
    assert not missing
    indexed = {
        anchor: saved.strict_json(unescape(payload).encode("utf-8"))
        for anchor, payload in re.findall(r'<pre id="(row-[0-9a-f]+)-payload">([^<]+)</pre>', html)
    }
    assert len(indexed) == len(rows) == 44
    for row in rows:
        anchor = preview._anchor(row)
        assert saved.json_bytes(indexed[anchor]) == saved.json_bytes(row)
        assert f'href="#{preview._anchor({"row_id": row["diagnostics_row_id"]})}"' in html
        assert f'href="#{preview._anchor({"row_id": row["recipe_row_id"]})}"' in html

    plans = [ElementTree.fromstring(item) for item in re.findall(r"<svg [^>]+>.*?</svg>", html, re.S)]
    view_box = ElementTree.parse(output / "mode_A.svg").getroot().attrib["viewBox"]
    common = next(plan for plan in plans if plan.get("data-geometry") == "original")
    outlines = common.find('.//svg:g[@id="relation-base"]', SVG_NS)
    domain = outlines.find('./svg:path[@data-domain]', SVG_NS)
    assert domain.get("d") == preview._polygon_path(opened.plan["domain"])
    assert domain.get("fill-rule") == "evenodd" and domain.get("d").count("M ") == 2
    for group in opened.plan["groups"]:
        for member in group["members"]:
            if member["footprint"] is not None:
                member_id = member["member_id"]
                path = outlines.find(f'.//svg:path[@data-member="{member_id}"]', SVG_NS)
                assert path.get("d") == preview._polygon_path(member["footprint"])

    for plan in plans:
        if plan is common:
            continue
        assert plan.get("viewBox") == view_box
        assert plan.get("data-plane") == opened.plan["plane"]["identity"] and plan.get("data-units") == "m"
    for mode in ("A", "B"):
        for stream in ("group", "wall", "combined", "core"):
            node_plan = next(plan for plan in plans if plan.get("data-view") == f"{stream}_{mode}")
            for row in (row for row in rows if row["channel"] == f"{stream}_{mode}"):
                group_id = row["target"]["id"]
                link = node_plan.find(f'.//svg:a[@href="#{preview._anchor(row)}"]', SVG_NS)
                assert link.find(f'./svg:g[@data-group="{group_id}"]', SVG_NS).get("data-status") == row["status"]
                assert {path.get("fill") for path in link.findall(".//svg:path", SVG_NS)} == {preview._color(row["observation"])}
            scene = next(row for row in rows if row["channel"] == f"scene_{stream}_{mode}")
            panel = html.split(f'data-view="{stream}_{mode}"', 1)[1].split("</details>", 1)[0]
            assert f'data-scene-row="{preview._anchor(scene)}"' in panel
            assert saved.json_bytes(scene["observation"]).decode().strip() in panel
            receipt = scene["provenance"]["numerical_receipt"]
            assert f'{receipt["observed_groups"]} of {receipt["expected_groups"]}' in panel

        for row in (row for row in rows if row["mode"] == mode and (row["pair_group_ids"] or row["wall_id"])):
            anchor = preview._anchor(row)
            plan = next(plan for plan in plans if plan.get("data-relation-row") == anchor)
            assert plan.find('./svg:use[@href="#relation-base"]', SVG_NS) is not None
            link = plan.find(f'./svg:a[@href="#{anchor}"]', SVG_NS)
            group_ids = row["pair_group_ids"] or [row["target"]["id"]]
            assert {item.get("data-original-group") for item in link if item.get("data-original-group")} == set(group_ids)
            for item in link:
                assert common.find(f'.//svg:g[@id="{item.get("href")[1:]}"]', SVG_NS) is not None
            if row["wall_id"] == 'wall:北"':
                assert row["status"] == "partial"
                assert set(row["observation"]) == {"weighted_numerator", "weighted_denominator", "core_numerator", "core_mass"}
                assert link.find("svg:use[@data-original-wall]", SVG_NS).get("data-original-wall") == row["wall_id"]
            elif row["wall_id"] == "outside-wall":
                assert link.find("svg:use[@data-original-wall]", SVG_NS) is None
                assert row["status"] == "not_available"
                assert "No proved support on this plan" in html and row["explanation"] in html


def test_saved_replay_policy_is_independent_of_installed_renderer_bytes(tmp_path, monkeypatch):
    """Replay enrolled provenance after a renderer-only change and reject unknown identities."""
    directory = tmp_path / "publication"
    _save_control(directory)
    path = directory / saved.MANIFEST
    manifest = saved.strict_json(path.read_bytes())
    legacy = {"version": "group-local-trend-preview/1", "implementation": {"bytes": 15432,
        "sha256": "b5dfffc2e505cfc7e0a62b8bff81306e5620464b5308fb76283cc3388f25dc7c"}}
    manifest["view"] = legacy
    payload = saved.json_bytes(manifest)
    path.write_bytes(payload)
    pin = sha256(payload).hexdigest()
    original = Path.read_bytes
    renderer_path = Path(preview.__file__)
    renderer_bytes = original(renderer_path)

    def changed_bytes(path):
        """Simulate a renderer-only source change at the identity read seam."""
        if path == renderer_path:
            return renderer_bytes + b"\n# renderer-only change\n"
        return original(path)

    with monkeypatch.context() as patched:
        patched.setattr(type(path), "read_bytes", changed_bytes)
        assert saved.load_saved_local_trend(directory, manifest_sha256=pin).manifest["view"] == legacy
    view = preview.render_preview(directory, tmp_path / "preview", manifest_sha256=pin)
    assert view["schema"] == view["renderer"]["version"] == "group-local-trend-preview/3"
    assert view["renderer"]["implementation"] == saved.artifact_identity(renderer_bytes)
    assert view["saved_view"] == legacy and view["saved_manifest_sha256"] == pin
    assert path.read_bytes() == payload

    for unknown in ({**legacy, "version": "group-local-trend-preview/999"},
                    {**legacy, "implementation": {**legacy["implementation"], "bytes": 15432.0}},
                    {**legacy, "implementation": {"bytes": 15432, "sha256": "0" * 64}}):
        unknown_payload = saved.json_bytes({**manifest, "view": unknown})
        path.write_bytes(unknown_payload)
        with pytest.raises(ValueError, match="renderer"):
            saved.load_saved_local_trend(directory, manifest_sha256=sha256(unknown_payload).hexdigest())


@pytest.mark.parametrize("known", [True, False])
def test_zero_and_unavailable_have_different_fill_and_keep_original_members(tmp_path, known):
    """Keep real zero on scale while an unavailable admitted group remains hatched."""
    owner = _control_owner()
    owner.scene = replace(owner.scene, authored_groups=owner.scene.authored_groups[:1])
    owner.selections = owner.selections[:1]

    def choose_wall(inputs):
        """Use one perpendicular wall for a valid zero, or no sources for unavailable."""
        carrier = AnalyticLineCarrier((25., 30.), (44., 30.), "perpendicular-wall-axis")
        wall = _wall(carrier)
        wall = replace(wall, coverage={**wall.coverage, "scope_content_fingerprint": inputs.scope.content_fingerprint,
                                      "domain_ref": inputs.scope.analysis_domain.id})
        return replace(inputs, walls=(wall,) if known else ())

    owner.adjust = choose_wall
    directory, output = tmp_path / "publication", tmp_path / "preview"
    _, pin = _save_control(directory, owner=owner)
    preview.render_preview(directory, output, manifest_sha256=pin)
    opened = saved.load_saved_local_trend(directory, manifest_sha256=pin)
    row = next(row for row in opened.table["rows"] if row["channel"] == "combined_A")
    assert row["observation"] == (0. if known else None)
    svg = ElementTree.parse(output / "mode_A.svg")
    member = svg.find('.//svg:path[@data-member="left_table"]', SVG_NS)
    assert member.attrib["fill"] == (preview._color(0.) if known else "url(#unavailable-A)")
    scene = next(row for row in opened.table["rows"] if row["channel"] == "scene_combined_A")
    assert scene["observation"] == row["observation"]
    html = (output / "index.html").read_text(encoding="utf-8")
    card = html.split(f'data-scene-row="{preview._anchor(scene)}"', 1)[1].split("</details>", 1)[0]
    assert ("<strong>0.0</strong>" if known else "<strong>Unavailable</strong>") in card
    assert ("1 of 1 original groups observed" if known else "0 of 1 original groups observed") in card


@pytest.mark.parametrize("change, message", [
    ("missing_fingerprint", "raw receipt"),
    ("wrong_producer", "raw receipt"),
    ("status", "generation-time status"),
    ("geometry_id", "differs from its bound raw facts"),
    ("geometry_footprint", "differs from its bound raw facts"),
    ("table_value", "differs from its bound raw facts"),
    ("duplicate_key", "duplicate keys"),
    ("nonfinite", "nonfinite"),
])
def test_saved_reader_refuses_byte_pinned_cross_artifact_drift(tmp_path, change, message):
    """An outer byte pin must still pass exact inner structure and receipt joins."""
    directory = tmp_path / "publication"
    _, initial_pin = _save_control(directory)
    if change in {"missing_fingerprint", "wrong_producer"}:
        def alter(receipt):
            """Preserve receipt checksum while breaking mandatory payload identity or version."""
            raw = receipt["raw_output"]
            if change == "missing_fingerprint":
                raw.pop("payload_fingerprint")
            else:
                raw["output_function"] = "foreign_producer"
            receipt["receipt_fingerprint"] = core.fingerprint_evidence_dependency(
                {key: value for key, value in receipt.items() if key != "receipt_fingerprint"})
        pin = _overwrite(directory, "raw_receipt.json", alter)
    elif change == "status":
        pin = _overwrite(directory, "status.json", lambda item: item["package_status"].update(freshness="stale"))
    elif change == "geometry_id":
        pin = _overwrite(directory, "plan_geometry.json",
                         lambda item: item["groups"][0]["members"][0].update(member_id="foreign"))
    elif change == "geometry_footprint":
        pin = _overwrite(directory, "plan_geometry.json",
                         lambda item: item["groups"][0]["members"][0].update(footprint=None))
    elif change == "table_value":
        pin = _overwrite(directory, "long_results.json", lambda item: item["rows"][0].update(observation=None))
    else:
        path = directory / "status.json"
        value = b'{"duplicate":1,"duplicate":2}' if change == "duplicate_key" else b'{"bad":1e999}'
        path.write_bytes(value)
        manifest_path = directory / saved.MANIFEST
        manifest = saved.strict_json(manifest_path.read_bytes())
        manifest["artifacts"]["status.json"] = saved.artifact_identity(value)
        manifest_bytes = saved.json_bytes(manifest)
        manifest_path.write_bytes(manifest_bytes)
        pin = sha256(manifest_bytes).hexdigest()
    with pytest.raises(ValueError, match="independently supplied"):
        saved.load_saved_local_trend(directory, manifest_sha256=initial_pin)
    with pytest.raises(ValueError, match=message):
        saved.load_saved_local_trend(directory, manifest_sha256=pin)


def test_empty_scope_delivers_audit_without_inventing_group_rows(tmp_path):
    """A real scope audit source can yield an empty admitted roster."""
    directory = tmp_path / "empty"
    _, pin = _save_control(directory, owner=_control_owner(empty=True))
    opened = saved.load_saved_local_trend(directory, manifest_sha256=pin)
    assert {row["target"]["kind"] for row in opened.table["rows"]} == {"layout_scene"}
    assert len(opened.table["rows"]) == len(publication.SCENE_CHANNELS)
    assert opened.plan["groups"] == [] and shape(opened.plan["domain"]).area > 0
    preview.render_preview(directory, tmp_path / "preview", manifest_sha256=pin)
    html = (tmp_path / "preview/index.html").read_text(encoding="utf-8")
    assert html.count("0 of 0 original groups observed") == 8
    assert "No published original group pairs" in html and "No published original group–wall contributions" in html
    with pytest.raises(TypeError, match="manifest_sha256"):
        saved.load_saved_local_trend(directory)
    with pytest.raises(ValueError, match="independently supplied"):
        saved.load_saved_local_trend(directory, manifest_sha256=None)


def test_cold_and_warm_saved_publications_agree_without_warm_math(tmp_path, monkeypatch):
    """A required warm hit revalidates facts and saves only a new retained delivery."""
    owner = _control_owner()
    cache = tmp_path / "cache.json"
    cold, cold_pin = _save_control(tmp_path / "cold", owner=owner, cache_path=cache)
    monkeypatch.setattr(package, "calculate_local_trend_adaptation", _forbidden)
    monkeypatch.setattr(package, "save_raw_output", _forbidden)
    warm, warm_pin = _save_control(tmp_path / "warm", owner=owner, cache_path=cache, require_raw_cache_hit=True)
    assert not cold["cache_hit"] and warm["cache_hit"] and cold_pin != warm_pin
    assert owner.events == ["revalidate", "prepare", "revalidate", "prepare"]
    for name in {"raw_receipt.json", "contract.json", "input_receipt.json", "long_results.json", "audit.json", "plan_geometry.json"}:
        assert (tmp_path / "cold" / name).read_bytes() == (tmp_path / "warm" / name).read_bytes()
