"""Exercise the isovist owner with confirmed capture and in-memory IFC evidence."""

from dataclasses import replace
from unittest.mock import Mock

import pytest

from ..adapters import blender_analysis_session as service
from ..adapters import free_space_evidence_package as occupancy_package
from ..adapters.blender_analysis_capture import CanonicalCaptureInput
from ..adapters.bonsai_confirmed_scope_owner import (
    BonsaiConfirmedScopeOwner, BonsaiScopeObservation, BonsaiScopeSession,
    IFCIsovistSource, ifc_model_digest,
)
from ..adapters.bonsai_live import StructuralContext, load_bonsai_capture
from ..adapters.ifc_bonsai import _native_group_records
from ..adapters.free_space_evidence_package import run_free_space_package
from ..adapters.free_space_isovist import free_space_scene
from ..features import analysis_requests as requests, isovist_cache
from ..features.analysis_requests import GridSampling
from ..features.current_scope_entry import revalidate_entry_owner
from ..features.evidence_package_parameters import ParameterSnapshot
from ..features.field_core import EvidencePackageOutput
from ..features.isovist_evidence_package import run_isovist_package
from ..features.isovist_scene import SceneCoverageDeclaration
from ..features.isovist_visibility import Visibility
from .test_analysis_requests import _object, _plane
from .test_blender_analysis_session import confirmation
from .test_bonsai_confirmed_scope_owner import _owner
from .test_isovist_scene import _mesh, create_entity, model


@pytest.fixture
def observed(model, request):
    """Capture a room, one admitted original, and an out-of-domain blocker."""
    project, = model.by_type("IfcProject")
    space = create_entity(model, ifc_class="IfcSpace")
    records = []
    products = [(space, 0), (create_entity(model, ifc_class="IfcFurniture"), 0),
                (create_entity(model, ifc_class="IfcFurniture"), 5)]
    if getattr(request, "param", None) == "floor":
        products.append((create_entity(model, ifc_class="IfcSlab"), 0))
    for product, x in products:
        if product.is_a("IfcFurniture"):
            group = create_entity(model, ifc_class="IfcGroup")
            group.ObjectType = "furniture_group"
            model.createIfcRelAssignsToGroup(RelatedObjects=[product], RelatingGroup=group)
            _mesh(model, product, float(x), representation="Analysis")
        size = 1 if product.is_a("IfcFurniture") else 3
        bounds = (x, 0, -0.2, 3, 3, 0) if product.is_a("IfcSlab") else (x, 0, 0, x + size, size, 3)
        _, mesh = _object(product.GlobalId, bounds)
        records.append(dict(id="ifc-object:" + product.GlobalId, global_id=product.GlobalId,
                            step_id=product.id(), project_global_id=project.GlobalId,
                            ifc_class=product.is_a(), binding_verified=True, status="extracted",
                            mesh=mesh.to_dict(), level_ref="storey", container_refs=["storey"]))
    capture = CanonicalCaptureInput(identity={
        "project_global_id": project.GlobalId, "ifc_source_identity": "fixture:" + project.GlobalId,
        "schema": model.schema, "isovist_model_sha256": ifc_model_digest(model),
        "authored_groups": [group.to_dict() for group in _native_group_records(model)]},
        records=records, diagnostics=(), observation={})
    context = StructuralContext.from_plane(_plane())
    live = load_bonsai_capture(capture, plane=context.analysis_plane)
    options = dict(context=context, domain_source_id=space.GlobalId, storey_ref="storey")
    preview = service.evaluate_domain_request(live.scene, prior=None, action=None, **options)
    active = service.evaluate_domain_request(live.scene, prior=preview, action=confirmation(preview), **options)
    coverage = SceneCoverageDeclaration(((-1, -1, -1), (6, 6, 6)), "complete fixture", ("construction",))
    source = IFCIsovistSource(model, GridSampling((0, 0), 1, 3, 3), floor_offset_m=0, coverage=coverage)
    current = [BonsaiScopeObservation(capture=capture, isovist=source, **options)]
    owner = BonsaiConfirmedScopeOwner(capture_current=lambda: current[0], session=BonsaiScopeSession(active))
    return owner, current


def test_same_scope_full_model_and_exact_free_space(observed):
    """Only the admitted group is a target, while both members can block sight."""
    owner, current = observed
    scope = revalidate_entry_owner(owner)
    observation = current.pop()  # A second capture in the preparation path would fail.
    inputs, scene, free = owner.prepare_isovist_inputs(scope)
    assert isinstance(free, EvidencePackageOutput)
    assert inputs.result_ref == free.source_envelopes[0].provenance["result_ref"]
    assert inputs.known_area_m2 == 8 and {piece.eye_xyz[2] for piece in inputs.pieces} == {1.5}
    assert inputs.scope_fingerprint == scope.content_fingerprint
    assert inputs.source_scope_identity == scene.source_scope_identity
    assert inputs.world_frame_identity == scene.world_frame_identity
    assert scene.coverage == observation.isovist.coverage
    admitted, = scope.admitted_group_ids
    assert inputs.group_ids == (admitted,)
    assert scene.groups == {admitted: (observation.capture.records[1]["id"],)}
    assert {part.source_id for part in scene.parts} == {row["id"] for row in observation.capture.records[1:]}
    assert inputs.observation_sampling_mode == "cell_center"


def test_free_component_mode_is_explicit_and_reuses_the_same_current_scope(observed):
    """The fallback changes the Free Space rule and eye support under the same owner."""
    owner, _ = observed
    scope = revalidate_entry_owner(owner)
    center, _, center_free = owner.prepare_isovist_inputs(scope)
    fallback, _, fallback_free = owner.prepare_isovist_inputs(
        scope, observation_sampling_mode="free_component")

    assert center.observation_sampling_mode == "cell_center"
    assert fallback.observation_sampling_mode == "free_component"
    assert fallback.result_ref != center.result_ref
    assert fallback_free != center_free


def test_isovist_owner_requires_current_bound_model():
    """A regular domain observation without a native source cannot establish coverage."""
    owner, _, _ = _owner()
    scope = revalidate_entry_owner(owner)
    with pytest.raises(ValueError, match="isovist source"):
        owner.prepare_isovist_inputs(scope)


@pytest.fixture
def computations(monkeypatch):
    """Count actual kernel executions, including those initiated by independent producers."""
    occupancy = Mock(wraps=requests.execute_analysis_request)
    visibility = Mock(wraps=isovist_cache.calculate_isovist_field)
    monkeypatch.setattr(requests, "execute_analysis_request", occupancy)
    monkeypatch.setattr(isovist_cache, "calculate_isovist_field", visibility)
    return lambda: (occupancy.call_count, visibility.call_count)


def test_public_entry_revalidates_and_replays_both_current_targets(
        observed, tmp_path, computations, monkeypatch):
    """Exercise the real reducer, IFC extraction and storage under a single scope owner."""
    from ..features.isovist_cache import read_saved_isovist, save_isovist_output

    owner, current = observed
    options = dict(scene_id="fixture", current_owner=owner, cache_dir=tmp_path / "cache")
    cold = run_isovist_package(**options)
    assert computations() == (1, 1)
    with monkeypatch.context() as patch:
        patch.setattr(Visibility, "_ensure_faces", Mock(side_effect=AssertionError("warm ray index")))
        warm = run_isovist_package(**options)
    assert computations() == (1, 1)
    disabled = run_isovist_package(**options, use_cache=False)
    assert computations() == (2, 2)
    fallback = run_isovist_package(**options, observation_sampling_mode="free_component")
    assert computations() == (3, 3)
    assert not cold.cache_hit and warm.cache_hit and not disabled.cache_hit
    assert not cold.free_space_cache_hit and warm.free_space_cache_hit and not disabled.free_space_cache_hit
    assert cold.cache_status["reasons"][0]["code"] == "package_missing"
    assert disabled.cache_status["reasons"][0]["code"] == "cache_disabled"
    assert warm.cache_status["reuse_origin"]["mode"] == "cache_hit"
    for result in (cold, warm, disabled):
        assert result.cache_status["recompute_required"] is not result.cache_hit
        assert result.cache_status["affected_targets"] == ([] if result.cache_hit else result.contract["target_ids"])
        assert result.status["freshness"] == "fresh" and not result.status["recompute_required"]
        assert result.status["affected_targets"] == []
    assert cold.raw_output == warm.raw_output == disabled.raw_output
    assert cold.contract == warm.contract == disabled.contract
    assert not fallback.cache_hit and not fallback.free_space_cache_hit
    assert fallback.inputs.observation_sampling_mode == "free_component"
    assert fallback.contract["package_identity"] != cold.contract["package_identity"]
    path = tmp_path / "raw.json"
    digest = save_isovist_output(path, cold)
    replay = read_saved_isovist(path, expected_sha256=digest, cached_contract=cold.contract,
        current=warm, cell_id=cold.inputs.pieces[0].target_id, group_id=cold.inputs.group_ids[0])
    assert {item.target["kind"] for item in replay.outputs} == {"furniture_group", "free_space_cell"}
    occupied, = (cell for cell in cold.inputs.cells if cell.value is False)
    excluded, = read_saved_isovist(path, expected_sha256=digest, cached_contract=cold.contract,
        current=warm, cell_id=occupied.target_id).outputs
    assert excluded.status.value == "not_evaluated"
    assert excluded.observation["eligibility"]["value"] is False and excluded.observation["value"] is None
    current[0].isovist.model.by_type("IfcFurniture")[0].Name = "edited"
    with pytest.raises(ValueError, match="native IFC"):
        run_isovist_package(**options)
    assert computations() == (3, 3)


def test_explicit_defaults_reuse_original_calculation_and_preserve_both_sources(observed, tmp_path, computations):
    """The same effective controls share a key even when the second caller specifies each one."""
    owner, _ = observed
    options = dict(scene_id="fixture", current_owner=owner, cache_dir=tmp_path)
    default = run_isovist_package(**options)
    controls = dict(samples_per_group=8, observation_sampling_mode="cell_center",
                    tolerance_m=1e-7, glass_exceptions=[])
    explicit = run_isovist_package(**options, **controls)
    assert explicit.cache_hit and computations() == (1, 1)
    assert explicit.contract["package_identity"] == default.contract["package_identity"]
    assert explicit.raw_output == default.raw_output
    first = ParameterSnapshot.from_json(default.contract["parameter_snapshot"])
    second = ParameterSnapshot.from_json(explicit.contract["parameter_snapshot"])
    assert first.parameter_fingerprint == second.parameter_fingerprint
    assert first.to_json()["calculated_parameters"] == {
        **controls, "sampling": {"origin": [0., 0.], "spacing": 1., "n_rows": 3, "n_cols": 3},
        "floor_offset_m": 0., "eye_height_m": 1.5}
    assert {first.parameter_sources[key] for key in controls} == {"default"}
    assert {second.parameter_sources[key] for key in controls} == {"request"}
    assert explicit.cache_status["reuse_origin"]["calculated_parameter_sources"] == first.parameter_sources


def test_independent_free_space_reused_across_target_budgets(observed, tmp_path, computations):
    """A separately published Free Space request can supply multiple visibility recipes."""
    owner, current = observed
    scope = revalidate_entry_owner(owner)
    scene = free_space_scene(scope)
    request = requests.AnalysisRequest("other-consumer", scene.context.analysis_plane,
        scope.analysis_domain, current[0].isovist.sampling, occupancy_mode="cell_center")
    previous = run_free_space_package(scene, request, cache_directory=tmp_path)
    assert computations() == (1, 0)
    options = dict(scene_id="another-label", current_owner=owner, cache_dir=tmp_path)
    first = run_isovist_package(**options)
    assert computations() == (1, 1)
    assert first.inputs.result_ref == previous["raw_output"].source_envelopes[0].provenance["result_ref"]
    refined = run_isovist_package(**options, samples_per_group=16)
    assert computations() == (1, 2)
    assert first.free_space_cache_hit and refined.free_space_cache_hit
    assert not first.cache_hit and not refined.cache_hit
    current[0] = replace(current[0], isovist=replace(
        current[0].isovist, sampling=GridSampling((0, 0), 1.5, 2, 2)))
    grid = run_isovist_package(**options)
    assert computations() == (2, 3)
    assert not grid.free_space_cache_hit and not grid.cache_hit


@pytest.mark.parametrize("observed", ["floor"], indirect=True)
@pytest.mark.parametrize("sidecar", [False, True])
def test_supported_child_reuses_only_its_own_verified_evidence(
        observed, tmp_path, computations, sidecar):
    """Independently prewarm the exact slab-qualified child and reopen under a fresh owner."""
    owner, current = observed
    scope = revalidate_entry_owner(owner)
    locator = {"model_path": tmp_path / "room.ifc"} if sidecar else {"cache_dir": tmp_path}
    options = dict(scene_id="room", current_owner=owner, **locator)
    unbound = run_isovist_package(**options)
    assert unbound.inputs.known_area_m2 == 0
    assert computations() == (1, 1)
    source = current[0].isovist
    slab_id = current[0].capture.records[-1]["global_id"]
    binding = service._support_binding_from_source(scope.original_scene, source_id=slab_id,
        storey_ref="storey", confirmation_id="approved")
    current[0] = replace(current[0], isovist=replace(source, support_binding=binding))
    request = requests.AnalysisRequest("independent", scope.original_scene.context.analysis_plane,
        scope.analysis_domain, source.sampling, occupancy_mode="cell_center")
    child, request = service._prepare_live_analysis(scope.original_scene, request=request,
        domain_geometries=scope.domain_geometries, support_binding=binding)
    prewarm = run_free_space_package(child, request, model_path=locator.get("model_path"),
                                     cache_directory=locator.get("cache_dir"))
    assert not prewarm["cache_hit"] and computations() == (2, 1)
    supported = run_isovist_package(**options)
    assert supported.free_space_cache_hit and not supported.cache_hit
    assert supported.inputs.result_ref == prewarm["raw_output"].source_envelopes[0].provenance["result_ref"]
    assert supported.inputs.known_area_m2 == 8
    assert computations() == (2, 2)

    # A new owner and session must not rely on the previous owner's in-memory snapshot.
    options["current_owner"] = BonsaiConfirmedScopeOwner(
        capture_current=owner.capture_current, session=BonsaiScopeSession(owner.session.domain_session))
    warm = run_isovist_package(**options)
    assert warm.free_space_cache_hit and warm.cache_hit and computations() == (2, 2)
    disabled = run_isovist_package(**options, use_cache=False)
    assert not disabled.free_space_cache_hit and not disabled.cache_hit and computations() == (3, 3)
    assert supported.raw_output == warm.raw_output == disabled.raw_output
    assert supported.contract == warm.contract == disabled.contract
    current[0] = replace(current[0], isovist=replace(
        source, support_binding=replace(binding, geometry_digest="changed")))
    with pytest.raises(ValueError, match="floor support"):
        run_isovist_package(**options)
    assert computations() == (3, 3)


def test_disabled_runs_create_no_cache_and_match_relocated_model(observed, tmp_path, computations):
    """Storage paths and hits must never become dependencies of identical model evidence."""
    owner, _ = observed
    options = dict(scene_id="room", current_owner=owner)
    plain = run_isovist_package(**options)
    flat = run_isovist_package(**options, cache_dir=tmp_path / "flat", use_cache=False)
    disabled = run_isovist_package(**options, model_path=tmp_path / "before.ifc", use_cache=False)
    assert not list(tmp_path.iterdir())
    assert plain.raw_output == flat.raw_output
    relocated = run_isovist_package(**options, model_path=tmp_path / "after.ifc")
    assert disabled.raw_output == relocated.raw_output
    assert disabled.contract == relocated.contract
    assert computations() == (4, 4)


def test_model_sidecar_adopts_authenticated_flat_publication(observed, tmp_path, computations):
    """An adopted receipt still carries its original verified source and cell locators."""
    owner, current = observed
    scope = revalidate_entry_owner(owner)
    scene = free_space_scene(scope)
    request = requests.AnalysisRequest("separate", scene.context.analysis_plane,
        scope.analysis_domain, current[0].isovist.sampling, occupancy_mode="cell_center")
    model_path = tmp_path / "layout.ifc"
    previous = run_free_space_package(scene, request,
        cache_directory=model_path.with_suffix(".order_analyzer"))
    options = dict(current_owner=owner, model_path=model_path, scene_id="layout")
    adopted = run_isovist_package(**options)
    warm = run_isovist_package(**options)
    assert computations() == (1, 1)
    assert adopted.free_space_cache_hit and warm.free_space_cache_hit and warm.cache_hit
    assert adopted.inputs.result_ref == previous["raw_output"].source_envelopes[0].provenance["result_ref"]
    assert adopted.raw_output == warm.raw_output


def test_current_sidecar_checks_one_numerical_key(observed, tmp_path, monkeypatch):
    """Verify locator independence and count scene hashes on an ordinary sidecar hit."""
    owner, current = observed
    scope = revalidate_entry_owner(owner)
    scene = free_space_scene(scope)
    request = requests.AnalysisRequest("separate", scene.context.analysis_plane,
        scope.analysis_domain, current[0].isovist.sampling, occupancy_mode="cell_center")
    model_path = tmp_path / "layout.ifc"
    previous, canonical = run_free_space_package(
        scene, request, model_path=model_path, return_source_scene=True)
    assert scene.context.world_coordinate_system != canonical.context.world_coordinate_system
    assert previous["cache_key"] == occupancy_package.free_space_cache_key(scene, request)
    assert previous["cache_key"] == occupancy_package.free_space_cache_key(canonical, request)
    numerical = Mock(wraps=occupancy_package.free_space_cache_key)
    historical = Mock(wraps=occupancy_package._legacy_free_space_cache_key)
    monkeypatch.setattr(occupancy_package, "free_space_cache_key", numerical)
    monkeypatch.setattr(occupancy_package, "_legacy_free_space_cache_key", historical)
    result = run_isovist_package(scene_id="layout", current_owner=owner, model_path=model_path)
    assert result.free_space_cache_hit
    assert (numerical.call_count, historical.call_count) == (1, 0)


def test_no_coverage_or_floor_evidence_is_preserved(observed):
    """Capture completeness alone cannot supply either datum or ray coverage."""
    owner, current = observed
    current[0] = replace(current[0], isovist=replace(current[0].isovist, coverage=None, floor_offset_m=None))
    inputs, scene, _ = owner.prepare_isovist_inputs(revalidate_entry_owner(owner))
    assert scene.coverage is None
    assert inputs.pieces and all(piece.eye_xyz is None and piece.reason for piece in inputs.pieces)


@pytest.mark.parametrize("observed", ["floor"], indirect=True)
def test_only_validated_support_is_excluded_upstream(observed):
    """An explicit support decision belongs in the free-space source's own domain."""
    owner, current = observed
    scope = revalidate_entry_owner(owner)
    unbound, _, _ = owner.prepare_isovist_inputs(scope)
    assert unbound.known_area_m2 == 0
    slab_id = current[0].capture.records[-1]["global_id"]
    binding = service._support_binding_from_source(scope.original_scene, source_id=slab_id,
        storey_ref="storey", confirmation_id="fixture-floor-confirmed")
    current[0] = replace(current[0], isovist=replace(current[0].isovist, support_binding=binding))
    scoped, _, free = owner.prepare_isovist_inputs(revalidate_entry_owner(owner))
    assert scoped.known_area_m2 == 8
    document = free.source_envelopes[0].value["channels"][0].observation["document"]
    domain = document["tables"]["snapshot"]["request"]["domain"]
    assert domain["provenance"]["support_binding_audit"]["source_id"] == slab_id
    assert sum(output.observation["value"] for output in free.outputs) == 8
    stale = replace(binding, geometry_digest="changed")
    current[0] = replace(current[0], isovist=replace(current[0].isovist, support_binding=stale))
    with pytest.raises(ValueError, match="floor support"):
        owner.prepare_isovist_inputs(revalidate_entry_owner(owner))


@pytest.mark.parametrize("change", ["native", "session"])
def test_raced_preparation_is_discarded(observed, change, monkeypatch):
    """Detect a model edit or a concurrent domain event inside native extraction."""
    from ..adapters import isovist_owner
    owner, _ = observed
    original = isovist_owner.build_isovist_scene

    def interleaved(model, *args, **kwargs):
        """Advance either independent authority before returning the scene."""
        scene = original(model, *args, **kwargs)
        if change == "native":
            model.by_type("IfcFurniture")[0].Name = "changed during extraction"
        else:
            owner.session.install_domain_session(owner.session.domain_session)
        return scene

    monkeypatch.setattr(isovist_owner, "build_isovist_scene", interleaved)
    with pytest.raises(ValueError, match="native IFC|exact final current scope"):
        owner.prepare_isovist_inputs(revalidate_entry_owner(owner))


@pytest.mark.parametrize("change", ["digest", "inventory", "groups", "native", "session", "copy"])
def test_disagreeing_physical_evidence_or_stale_scope_fails(observed, change):
    """Neither a matching project GUID nor a retained scope grants currency."""
    owner, current = observed
    capture = current[0].capture.to_dict()
    if change == "digest":
        del capture["identity"]["isovist_model_sha256"]
    elif change == "inventory":
        capture["records"][-1]["step_id"] += 1000
    elif change == "groups":
        capture["identity"]["authored_groups"].pop()
    current[0] = replace(current[0], capture=CanonicalCaptureInput(**capture))
    scope = revalidate_entry_owner(owner)
    if change == "native":
        current[0].isovist.model.by_type("IfcFurniture")[0].Name = "changed after capture"
    elif change == "session":
        owner.session.install_domain_session(owner.session.domain_session)
    elif change == "copy":
        scope = replace(scope)
    with pytest.raises(ValueError, match="native IFC|exact final current scope"):
        owner.prepare_isovist_inputs(scope)
