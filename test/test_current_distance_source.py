"""Current owner, shared occupancy reuse and exact distance-source handoff."""

from dataclasses import replace
import importlib

import pytest

from ..adapters import blender_analysis_result_wire as wire
from ..adapters.blender_analysis_capture import CanonicalCaptureInput
from ..features.analysis_requests import GridSampling
from ..features.cache_store import CacheStore
from ..features.group_distance_output_ports import run_group_distance_ports
from .test_analysis_requests import _object
from .test_bonsai_confirmed_scope_owner import _owner
from .test_bonsai_live import capture


def _current_owner():
    """Create a confirmed four-metre room with two independently authored groups."""
    data = capture("space", "furniture", "furniture").to_dict()
    for row, bounds in zip(data["records"], ((0, 0, 0, 4, 4, 3),
            (0, 0, 0, 1, 1, 1), (3, 3, 0, 4, 4, 1)), strict=True):
        row["mesh"] = _object(row["id"], bounds)[1].to_dict()
    data["identity"]["authored_groups"] = [
        {"id": "group:A", "source_id": "A", "member_refs": ["ifc-object:g2"],
         "group_role": "furniture_group", "provenance": {"method": "ifc4_group_assignment"}},
        {"id": "group:B", "source_id": "B", "member_refs": ["ifc-object:g3"],
         "group_role": "furniture_group", "provenance": {"method": "ifc4_group_assignment"}},
    ]
    return _owner(data)


def _source(tmp_path, *, store=None, **options):
    """Use the production provider with a separate authenticated occupancy cache."""
    module = importlib.import_module("..adapters.current_distance_source", __package__)
    return module.CurrentFreeSpaceDistanceSource(sampling=GridSampling((0, 0), 1, 4, 4),
        store=store or CacheStore(tmp_path / "distance"), cache_directory=tmp_path / "occupancy",
        **options)


def _forbid_occupancy(*args, **kwargs):
    """Catch numerical occupancy work after a validated shared cache hit."""
    pytest.fail("warm current distance source recomputed occupancy")


@pytest.mark.parametrize("model_sidecar", [False, True])
def test_normal_current_distance_ports_compute_path_and_reuse_shared_cache(tmp_path, monkeypatch, model_sidecar):
    """A normal current entry publishes exact path evidence and performs no warm occupancy work."""
    from ..features import analysis_requests

    owner, observed, _ = _current_owner()
    options = {"model_path": tmp_path / "native.ifc"} if model_sidecar else {}
    source = _source(tmp_path, **options)
    owner.distance_source = source
    first = run_group_distance_ports(current_owner=owner, store=source.store)
    output, = first["path_distance"].publication.raw_view.outputs
    assert output.status.value == "computed"
    # Each corner centroid has one metre of access; two diagonal grid edges
    # connect the free access cells without cutting occupied corners.
    assert output.observation["value"] == pytest.approx(2 + 2 * 2 ** 0.5)
    assert source.snapshot.freshness == "current"
    assert source.issued_request.domain == owner._scope.analysis_domain
    assert source.current_observation["verified"] is True
    saved = [(cell["status"], cell["value"], wire.plain(cell["source_refs"]),
              wire.plain(cell["support"]), cell["explanation"])
             for cell in source.bundle.free_space_samples["cells"]]
    monkeypatch.setattr(analysis_requests, "execute_analysis_request", _forbid_occupancy)
    restarted = _source(tmp_path, store=source.store, **options)
    owner.distance_source = restarted
    second = run_group_distance_ports(current_owner=owner, store=source.store)
    assert restarted.cache_hit is True
    assert second["path_distance"].publication.raw_view == first["path_distance"].publication.raw_view
    assert second["path_distance"].cache_hit is True
    assert second["path_distance"].publication.ref == first["path_distance"].publication.ref
    assert [(cell["status"], cell["value"], wire.plain(cell["source_refs"]),
             wire.plain(cell["support"]), cell["explanation"])
            for cell in restarted.bundle.free_space_samples["cells"]] == saved


@pytest.mark.parametrize("fault", ["source", "plane", "confirmation", "grid"])
def test_current_source_refuses_mismatched_exact_publication(tmp_path, monkeypatch, fault):
    """Current observation and intent cannot authenticate different saved request or sample facts."""
    from ..adapters import free_space_evidence_package as producer

    owner, _, _ = _current_owner()
    source = _source(tmp_path)
    owner.distance_source = source
    source.run_distance_ports(current_owner=owner)
    original = producer.run_free_space_package

    def altered(*args, **kwargs):
        """Return real publication bytes with one inconsistent consumer-visible input."""
        result, scene = original(*args, **kwargs)
        raw = result["raw_output"]
        envelope, = raw.source_envelopes
        if fault == "source":
            scene = replace(scene, context=replace(scene.context,
                world_coordinate_system={"project_global_id": "different"}))
        else:
            document = wire.plain(envelope.value["channels"][0].observation["document"])
            key = {"plane": "plane_revision", "confirmation": "domain_session_revision"}.get(fault)
            if key is not None:
                document["identity"][key] += 1
            else:
                document["tables"]["lattice"]["spacing"] = 2
            document["digest"] = wire.document_digest(document)
            record = replace(envelope.value["channels"][0], observation={"document": document})
            envelope = replace(envelope, value={"channels": (record,)})
            result = {**result, "raw_output": replace(raw, source_envelopes=(envelope,))}
        return result, scene

    monkeypatch.setattr(producer, "run_free_space_package", altered)
    with pytest.raises((ValueError, TypeError, KeyError)):
        source.run_distance_ports(current_owner=owner)


def test_provider_refuses_capture_geometry_different_from_current_scope(tmp_path):
    """An observation with the same source IDs cannot replace current member geometry."""
    owner, observed, data = _current_owner()
    source = _source(tmp_path)
    scope = owner.revalidate_current_scope()
    data["records"][1]["mesh"] = _object("changed", (1, 1, 0, 2, 2, 1))[1].to_dict()
    changed = replace(observed[0], capture=CanonicalCaptureInput(**data))
    with pytest.raises(ValueError, match="capture.*scope"):
        source.prepare_current_distance_inputs(scope, changed)


def test_grid_only_changes_keep_shared_occupancy_cache_and_exact_values(tmp_path, monkeypatch):
    """Unused authored reference axes cannot trigger physical occupancy computation."""
    from ..adapters import free_space_evidence_package as producer
    from ..features import analysis_requests
    from ..features.scene_contract import AuthoredGrid, AuthoredGridAxis

    owner, _, _ = _current_owner()
    scope = owner.revalidate_current_scope()
    scene = replace(scope.original_scene, analysis_domain=scope.analysis_domain,
        geometries=scope.original_scene.geometries + tuple(mesh for mesh in scope.domain_geometries
            if mesh.id not in {item.id for item in scope.original_scene.geometries}))
    request = analysis_requests.AnalysisRequest("grid-cache", scene.context.analysis_plane,
        scope.analysis_domain, GridSampling((0, 0), 1, 4, 4), occupancy_mode="cell_center")
    first = producer.run_free_space_package(scene, request, cache_directory=tmp_path,
        model_path=tmp_path / "grid.ifc")
    changed = replace(scene, authored_grids=(AuthoredGrid("grid", "grid", ("axis",)),),
        authored_grid_axes=(AuthoredGridAxis("axis", "axis", ((0, 0, 0), (1, 1, 0)), "U", "1"),))
    monkeypatch.setattr(analysis_requests, "execute_analysis_request", _forbid_occupancy)
    second = producer.run_free_space_package(changed, request, cache_directory=tmp_path,
        model_path=tmp_path / "grid.ifc")
    assert second["cache_hit"] is True
    assert second["raw_output"] == first["raw_output"]


def _supported_b4_owner():
    """Confirm a real wall-derived domain whose issued source ID remains absent."""
    from ..adapters import blender_analysis_session as service
    from ..adapters.bonsai_confirmed_scope_owner import (BonsaiConfirmedScopeOwner,
        BonsaiScopeObservation, BonsaiScopeSession)
    from ..adapters.bonsai_live import StructuralContext, load_bonsai_capture
    from .test_analysis_requests import _plane
    from .test_blender_analysis_session import confirmation, selected_wall_scene, selected_wall_refs

    scene = selected_wall_scene(remote=False)
    meshes = {mesh.id: mesh for mesh in scene.geometries}
    rows = [{"id": item.id, "global_id": item.source_id, "step_id": index,
        "project_global_id": "project", "ifc_class": "IfcWall", "role": "wall",
        "properties": {}, "status": "extracted", "binding_verified": True,
        "level_ref": "ifc-object:S1", "container_refs": ["ifc-object:S1"],
        "mesh": meshes[item.geometry_refs[0]].to_dict()}
        for index, item in enumerate(scene.source_objects, 1)]
    floor = capture("slab").to_dict()["records"][0]
    floor.update(id="ifc-object:floor", global_id="floor", step_id=50,
        level_ref="ifc-object:S1", container_refs=["ifc-object:S1"],
        mesh=_object("floor", (0, 0, -.2, 4, 4, 0), role="slab")[1].to_dict())
    rows.append(floor)
    captured = CanonicalCaptureInput(identity={"project_global_id": "project",
        "ifc_source_identity": "source", "schema": "IFC4", "authored_groups": []}, records=rows,
        diagnostics=(), observation={"scene_token": "supported"})
    context = StructuralContext.from_plane(_plane(), storey_ref="ifc-object:S1",
        selected_wall_refs=selected_wall_refs())
    live = load_bonsai_capture(captured, plane=context.analysis_plane)
    preview = service.evaluate_domain_request(live.scene, context=context, prior=None, action=None)
    active = service.evaluate_domain_request(live.scene, context=context, prior=preview,
        action=confirmation(preview))
    observation = BonsaiScopeObservation(captured, context)
    owner = BonsaiConfirmedScopeOwner(capture_current=lambda: observation, session=BonsaiScopeSession(active))
    return owner


def _floor_binding(scope, observation):
    """Use an explicit floor selection and its current exact native source facts."""
    from ..adapters.blender_analysis_session import _support_binding_from_source
    return _support_binding_from_source(scope.original_scene, source_id="floor",
        storey_ref="ifc-object:S1", confirmation_id="explicit-selected-floor")


def test_support_changes_effective_request_once_and_warm_samples_stay_exact(tmp_path, monkeypatch):
    """A source-less issued domain gains only its independently validated support binding."""
    from ..features import analysis_requests

    owner = _supported_b4_owner()
    source = _source(tmp_path, support_binding=_floor_binding)
    owner.distance_source = source
    source.run_distance_ports(current_owner=owner)
    assert source.issued_request.domain.source_id is None
    assert source.effective_request.domain.source_id == "floor"
    assert "support_binding_audit" not in source.effective_request.domain.provenance
    assert source.snapshot.payload["binding"]["issued_request"] == wire.freeze(source.issued_request.to_dict())
    assert source.snapshot.payload["binding"]["support_binding"]["confirmation_id"] == "explicit-selected-floor"
    first_ref = source.free_space_ref
    samples = source.bundle.free_space_samples
    monkeypatch.setattr(analysis_requests, "execute_analysis_request", _forbid_occupancy)
    source.run_distance_ports(current_owner=owner)
    assert source.cache_hit is True
    assert source.free_space_ref == first_ref
    assert source.bundle.free_space_samples == samples


def test_stale_selected_floor_is_refused_before_shared_publication(tmp_path):
    """A stale permission cannot quietly turn into an unbound successful path source."""
    owner = _supported_b4_owner()
    scope = owner.revalidate_current_scope()
    binding = replace(_floor_binding(scope, owner._observation), geometry_digest="stale")
    source = _source(tmp_path, support_binding=binding)
    with pytest.raises(ValueError, match="support"):
        source.prepare_current_distance_inputs(scope, owner._observation)


def test_other_valid_shared_publication_cannot_replace_current_occupancy_scene(tmp_path, monkeypatch):
    """A separately valid producer result must still match independently derived current inputs."""
    from ..adapters import free_space_evidence_package as producer

    owner, _, _ = _current_owner()
    source = _source(tmp_path)
    owner.distance_source = source
    original = producer.run_free_space_package

    def another_valid_scene(scene, request, **options):
        """Move one obstacle while retaining valid source IDs, domain and package serialization."""
        target = next(item for item in scene.source_objects if item.source_id == "g2")
        moved = tuple(replace(mesh, vertices=tuple((x + 1, y + 1, z) for x, y, z in mesh.vertices))
            if mesh.id in target.geometry_refs else mesh for mesh in scene.geometries)
        return original(replace(scene, geometries=moved), request, **options)

    monkeypatch.setattr(producer, "run_free_space_package", another_valid_scene)
    with pytest.raises(ValueError, match="current|source"):
        source.run_distance_ports(current_owner=owner)


def test_explicit_request_tolerance_does_not_replace_domain_geometry_context(tmp_path):
    """Request tolerances and the producer's actual source context retain separate exact audits."""
    owner, _, _ = _current_owner()
    source = _source(tmp_path, geometry_tolerance=0.002, topology_tolerance=0.003)
    owner.distance_source = source
    result = source.run_distance_ports(current_owner=owner)
    output, = result["path_distance"].publication.raw_view.outputs
    assert output.observation["value"] == pytest.approx(2 + 2 * 2 ** 0.5)
    assert source.effective_request.geometry_tolerance == 0.002


def test_explicit_prior_capture_reference_cannot_substitute_current_source(tmp_path):
    """A valid old validator cannot authorize different current exact publication bytes."""
    owner, observed, _ = _current_owner()
    source = _source(tmp_path)
    owner.distance_source = source
    source.run_distance_ports(current_owner=owner)
    reference, validator = source.free_space_ref, source.free_space_validator
    observed[0] = replace(observed[0], capture=replace(observed[0].capture, capture_id="next-capture"))
    with pytest.raises(ValueError, match="current.*reference|reference.*current"):
        source.run_distance_ports(current_owner=owner, free_space_ref=reference,
                                  free_space_validator=validator)
