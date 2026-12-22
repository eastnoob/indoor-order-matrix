"""Keep independent Grid reader revisions outside physical numerical addresses."""

from dataclasses import replace
from pathlib import Path
from types import ModuleType, SimpleNamespace
import importlib

import pytest

from ..adapters import blender_analysis_session as session
from ..adapters.blender_analysis_capture import CanonicalCaptureInput
from ..adapters import bonsai_live, ifc_bonsai
from ..adapters import free_space_evidence_package as free_space
from .test_analysis_requests import _object, _plane, _request, _scene
from .test_blender_analysis_session import _cache_payload
from .test_bonsai_grid_capture import _model
from .test_free_space_evidence_package import _document


def _shadow_implementations(tmp_path, monkeypatch):
    """Use real implementation bytes in a private root without editing repository files."""
    root = Path(session.__file__).resolve().parents[1]
    shadow = tmp_path / "implementation"
    reader = getattr(ifc_bonsai, "_grid_reading", ifc_bonsai)
    reader_path = Path(reader.__file__).relative_to(root)
    for relative in {*session.CONTENT_IMPLEMENTATIONS, reader_path.as_posix()}:
        target = shadow / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((root / relative).read_bytes())
    # The real key builder still opens and hashes complete files; only its
    # repository root moves so this regression can safely edit actual bytes.
    monkeypatch.setattr(session, "__file__", str(shadow / "adapters/blender_analysis_session.py"))
    return shadow, reader, reader_path


def _revise_grid_reader(shadow, reader, reader_path, monkeypatch):
    """Execute a genuine Grid-only implementation change with observable provenance."""
    path = shadow / reader_path
    source = path.read_text(encoding="utf-8")
    original = '"method": "ifc4_grid",'
    revised = '"method": "ifc4_grid_independent_reader_revision",'
    assert source.count(original) == 1
    path.write_text(source.replace(original, revised), encoding="utf-8")
    variant = ModuleType(reader.__name__)
    variant.__file__ = str(path)
    variant.__package__ = reader.__package__
    exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), variant.__dict__)
    if reader is ifc_bonsai:
        monkeypatch.setattr(ifc_bonsai, "_native_grid_records", variant._native_grid_records)
    else:
        monkeypatch.setattr(ifc_bonsai, "_grid_reading", variant)


def _current_support(payload, confirmation_id):
    """Issue support consent for the complete currently supplied capture."""
    captured = CanonicalCaptureInput(**payload["canonical_capture"])
    live = bonsai_live.load_bonsai_capture(captured, plane=_plane())
    source = live.scene.source_objects[0]
    support = bonsai_live.SupportBinding(source.id, "project", "IfcSlab", source.geometry_refs,
        bonsai_live.geometry_digest(live.scene, source), live.capture_fingerprint, confirmation_id)
    return session.wire.plain(support.__dict__)


@pytest.mark.parametrize("model_sidecar", [False, True])
@pytest.mark.parametrize("supported", [False, True])
def test_real_grid_reader_revision_reuses_occupancy_after_current_validation(
        tmp_path, monkeypatch, model_sidecar, supported):
    """Fresh Grid facts and support consent can reuse an unchanged physical calculation."""
    from .test_bonsai_live import capture

    shadow, reader, reader_path = _shadow_implementations(tmp_path, monkeypatch)
    payload = _cache_payload()
    if supported:
        payload["canonical_capture"] = capture("slab").to_dict()
    model, _, _ = _model()
    original_facts = ifc_bonsai.capture_native_grid_facts(model)
    payload["canonical_capture"]["identity"].update(original_facts)
    if supported:
        payload["support_binding"] = _current_support(payload, "first-consent")
    options = ({"model_path": tmp_path / "layout.blend"} if model_sidecar
               else {"cache_directory": tmp_path / "cache"})
    first = session._execute_workflow_payload(payload, **options)
    cache_files = {path: path.read_bytes() for path in tmp_path.rglob("*.json")
                   if path.name != "manifest.json"}
    _revise_grid_reader(shadow, reader, reader_path, monkeypatch)
    revised_facts = ifc_bonsai.capture_native_grid_facts(model)
    assert revised_facts != original_facts
    assert revised_facts["authored_grid_axes"] == original_facts["authored_grid_axes"]
    assert revised_facts["authored_grid_inventory"]["status"] == "complete"
    payload["canonical_capture"]["identity"].update(revised_facts)
    payload["job_binding"]["job_id"] = "current-reader-revision"
    if supported:
        payload["support_binding"] = _current_support(payload, "new-consent")

    def forbidden(*_args, **_kwargs):
        """Expose an unnecessary occupancy miss at the real numerical boundary."""
        pytest.fail("independent Grid reader revision repeated occupancy")

    monkeypatch.setattr(session.requests, "execute_analysis_request", forbidden)
    current = session._execute_workflow_payload(payload, **options)
    assert current["content_cache"]["hit"] is True
    assert current["content_cache"]["content_key"] == first["content_cache"]["content_key"]
    assert current["binding"]["canonical_full_fingerprint"] != first["binding"]["canonical_full_fingerprint"]
    assert current["binding"]["capture_digest"] != first["binding"]["capture_digest"]
    assert session.reconstruct_field_sample(current, row=0, column=0) == session.reconstruct_field_sample(
        first, row=0, column=0)
    assert all(path.read_bytes() == original for path, original in cache_files.items())


def test_grid_reader_revision_preserves_free_space_document_reference(tmp_path, monkeypatch):
    """An independent reader change must not propagate a new upstream address to Path."""
    shadow, reader, reader_path = _shadow_implementations(tmp_path, monkeypatch)
    model, _, _ = _model()
    grids, axes = ifc_bonsai.restore_captured_grid_facts(ifc_bonsai.capture_native_grid_facts(model))
    scene = replace(_scene(_object("chair")), authored_grids=grids, authored_grid_axes=axes)
    request = _request(scene)
    first = free_space.run_free_space_package(scene, request, cache_directory=tmp_path / "cache")
    _revise_grid_reader(shadow, reader, reader_path, monkeypatch)
    grids, axes = ifc_bonsai.restore_captured_grid_facts(ifc_bonsai.capture_native_grid_facts(model))
    current_scene = replace(scene, authored_grids=grids, authored_grid_axes=axes)
    assert current_scene.to_dict() != scene.to_dict()

    def forbidden(*_args, **_kwargs):
        """A stable validated Free Space dependency cannot require occupancy work."""
        pytest.fail("independent Grid reader revision invalidated Free Space dependency")

    monkeypatch.setattr(session.requests, "execute_analysis_request", forbidden)
    current = free_space.run_free_space_package(current_scene, request, cache_directory=tmp_path / "cache")
    assert current["cache_hit"] is True
    assert current["cache_key"] == first["cache_key"]
    assert _document(current["raw_output"]) == _document(first["raw_output"])
    assert _document(current["raw_output"])["digest"] == _document(first["raw_output"])["digest"]


@pytest.mark.parametrize("change", ["physical_implementation", "cache_version", "backend_version", "model_hash"])
def test_related_implementation_and_version_changes_still_miss(tmp_path, monkeypatch, change):
    """Keep physical file bytes and explicit calculation versions in the exact key."""
    shadow, _, _ = _shadow_implementations(tmp_path, monkeypatch)
    payload = _cache_payload()
    first = session._execute_workflow_payload(payload, cache_directory=tmp_path / "cache")
    if change == "physical_implementation":
        path = shadow / "adapters/ifc_bonsai.py"
        source = path.read_text(encoding="utf-8")
        assert 'IFC_ADAPTER_VERSION = "ifc4-bonsai-adapter/0.1.0"' in source
        path.write_text(source.replace('IFC_ADAPTER_VERSION = "ifc4-bonsai-adapter/0.1.0"',
            'IFC_ADAPTER_VERSION = "ifc4-bonsai-adapter/physical-revision"'), encoding="utf-8")
    elif change == "cache_version":
        monkeypatch.setattr(session, "CONTENT_CACHE_VERSION", session.CONTENT_CACHE_VERSION + 1)
    elif change == "backend_version":
        versions = session.requests._backend_versions()
        versions["packages"]["numpy"] = "unreviewed-version"
        monkeypatch.setattr(session.requests, "_backend_versions", lambda: versions)
    else:
        payload["canonical_capture"]["identity"]["external_dependencies"] = {"linked_ifc": "changed-model-sha256"}

    def forbidden(*_args, **_kwargs):
        """Make a genuine numerical miss visible without spending time recomputing."""
        raise RuntimeError("related physical calculation miss")

    monkeypatch.setattr(session.requests, "execute_analysis_request", forbidden)
    with pytest.raises(RuntimeError, match="related physical calculation miss"):
        session._execute_workflow_payload(payload, cache_directory=tmp_path / "cache")
    assert first["content_cache"]["hit"] is False


def test_grid_reader_revision_requires_current_support_consent(tmp_path, monkeypatch):
    """A previous full-capture consent cannot authorize support after a reader revision."""
    from .test_bonsai_live import capture

    shadow, reader, reader_path = _shadow_implementations(tmp_path, monkeypatch)
    payload = _cache_payload()
    payload["canonical_capture"] = capture("slab").to_dict()
    model, _, _ = _model()
    payload["canonical_capture"]["identity"].update(ifc_bonsai.capture_native_grid_facts(model))
    payload["support_binding"] = _current_support(payload, "old-full-capture-consent")
    first = session._execute_workflow_payload(payload, cache_directory=tmp_path / "cache")
    assert session.reconstruct_field_sample(first, row=0, column=0).value is False
    _revise_grid_reader(shadow, reader, reader_path, monkeypatch)
    payload["canonical_capture"]["identity"].update(ifc_bonsai.capture_native_grid_facts(model))

    def forbidden(*_args, **_kwargs):
        """Expose the proper physical miss when the old support binding is refused."""
        raise RuntimeError("stale support consent requires physical calculation")

    monkeypatch.setattr(session.requests, "execute_analysis_request", forbidden)
    with pytest.raises(RuntimeError, match="stale support consent requires physical calculation"):
        session._execute_workflow_payload(payload, cache_directory=tmp_path / "cache")


def test_warm_occupancy_rejects_resealed_duplicate_grid_facts(tmp_path, monkeypatch):
    """A warm physical hit cannot hide malformed current Grid identities."""
    payload = _cache_payload()
    model, _, _ = _model()
    identity = payload["canonical_capture"]["identity"]
    identity.update(ifc_bonsai.capture_native_grid_facts(model))
    session._execute_workflow_payload(payload, cache_directory=tmp_path / "cache")
    identity["authored_grid_axes"].append(identity["authored_grid_axes"][0])
    identity["authored_grid_inventory"]["content_sha256"] = ifc_bonsai._grid_capture_digest(identity)

    def forbidden(*_args, **_kwargs):
        """Malformed current captures must fail before numerical calculation or reuse."""
        pytest.fail("malformed current Grid reached physical computation")

    monkeypatch.setattr(session.requests, "execute_analysis_request", forbidden)
    with pytest.raises(ValueError, match="duplicate identities"):
        session._execute_workflow_payload(payload, cache_directory=tmp_path / "cache")


def test_grid_reader_remains_observed_by_native_runtime(tmp_path, monkeypatch):
    """A reader outside numerical identity still belongs to current native provenance."""
    runtime = importlib.import_module("blender_addon.order_analyzer_ui.runtime")
    relative = "adapters/ifc_grid_reading.py"
    assert relative in runtime.RESOURCE_PATHS
    path = tmp_path / relative
    path.parent.mkdir(parents=True)
    path.write_text("original Grid implementation", encoding="utf-8")
    monkeypatch.setattr(runtime, "RESOURCE_PATHS", (relative,))
    monkeypatch.setattr(runtime, "_scene_file_token", lambda _context: "scene")
    monkeypatch.setattr(runtime, "_native_guard", lambda _job: {})
    job = SimpleNamespace(root=tmp_path, epoch=runtime.STATE.observation_epoch,
        runtime_session=runtime.STATE.runtime_session, context=object(), scene_file_token="scene",
        observation_before={"file_stats": runtime._file_stats(tmp_path), "native_guard": {}})
    monkeypatch.setattr(runtime.STATE, "job", job)
    runtime._check_job(job)
    path.write_text("changed Grid implementation bytes", encoding="utf-8")
    with pytest.raises(ValueError, match="implementation/config resources changed"):
        runtime._check_job(job)
