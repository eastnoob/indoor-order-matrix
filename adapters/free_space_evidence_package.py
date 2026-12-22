"""Authenticate saved free-space inputs or compute them with bounded content-cache reuse."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
import hashlib
import hmac
from pathlib import Path
import os
import secrets
import tempfile

from . import blender_analysis_result_wire as wire
from . import blender_analysis_session as session
from .blender_analysis_session import serialize_analysis_result, _cached_run
from .bonsai_live import numeric_source_facts, _same_scene_value

if "." in (__package__ or ""):
    from ..features import analysis_requests as requests
    from ..features import free_space_evidence_package as package
    from ..features import scene_contract
    from ..features.field_core import (fingerprint_evidence_dependency, evaluate_evidence_package_freshness,
        serialize_evidence_processed_output, deserialize_evidence_processed_output, _freeze,
        _validate_evidence_package_contract)
    from ..features.evidence_package_parameters import compare_parameter_snapshots
    from ..features.cache_paths import CacheAddress, SidecarLocator, SourceBinding
    from ..features.cache_store import CacheStore
    from ..features.package_analysis_context import resolve_package_analysis_context
    from ..features.scene_contract import AnalysisContext
    from ..features.evidence_package_storage import (
        ProcessedCacheLookup, legacy_processed_cache_key, processed_cache_key,
        reconstruct_legacy_processed_snapshot, compare_receipt_parameters,
        legacy_candidate_contract,
        adopt_legacy_store_payload, load_bound_store_entry,
    )
else:
    from features import analysis_requests as requests
    from features import free_space_evidence_package as package
    from features import scene_contract
    from features.field_core import (fingerprint_evidence_dependency, evaluate_evidence_package_freshness,
        serialize_evidence_processed_output, deserialize_evidence_processed_output, _freeze,
        _validate_evidence_package_contract)
    from features.evidence_package_parameters import compare_parameter_snapshots
    from features.cache_paths import CacheAddress, SidecarLocator, SourceBinding
    from features.cache_store import CacheStore
    from features.package_analysis_context import resolve_package_analysis_context
    from features.scene_contract import AnalysisContext
    from features.evidence_package_storage import (
        ProcessedCacheLookup, legacy_processed_cache_key, processed_cache_key,
        reconstruct_legacy_processed_snapshot, compare_receipt_parameters,
        legacy_candidate_contract,
        adopt_legacy_store_payload, load_bound_store_entry,
    )


@dataclass(frozen=True, slots=True)
class AuthenticatedFreeSpaceLookup:
    """Return authenticated free-space bytes with immutable receipt provenance."""

    document: Mapping
    cached_contract: Mapping
    parameter_status: Mapping | None
    reuse_origin: Mapping

    def __post_init__(self):
        """Freeze the historical wire document and all receipt audit metadata."""
        object.__setattr__(self, "document", wire.freeze(self.document))
        object.__setattr__(self, "cached_contract", _freeze(self.cached_contract))
        object.__setattr__(self, "reuse_origin", _freeze(self.reuse_origin))
        if self.parameter_status is not None:
            object.__setattr__(self, "parameter_status", _freeze(self.parameter_status))

CACHE_SCHEMA = "free-space-evidence-cache/v1"


_IDENTITY_RECORD_CHILDREN = {
    scene_contract.NeutralSceneV2: ("context", "analysis_domain", "source_objects", "geometries",
        "materials", "surfaces", "authored_groups", "authored_grids", "authored_grid_axes",
        "authored_affordances", "openings", "uncertainties"),
    scene_contract.AnalysisContext: ("analysis_plane",),
    scene_contract.AnalysisDomain: ("uncertainties",),
    scene_contract.SourceObject: ("uncertainties",),
    scene_contract.MaterialFact: ("uncertainties",),
    scene_contract.SurfaceFact: ("uncertainties",),
    scene_contract.AuthoredAffordanceZone: ("uncertainties",),
    scene_contract.SourceOpening: ("uncertainties",),
    scene_contract.AnalysisPlane: (),
    scene_contract.MeshGeometry3D: (),
    scene_contract.UncertaintyRecord: (),
    scene_contract.AuthoredGroup: (),
    scene_contract.AuthoredGrid: (),
    scene_contract.AuthoredGridAxis: (),
    requests.AnalysisRequest: ("plane", "domain", "sampling", "geometry_query"),
    requests.GridSampling: (),
    requests.GeometryQuery: (),
}


def _builtin_identity_records(record):
    """Admit only known base constructors throughout the nested record topology."""
    if record is None:
        return True
    if type(record) is tuple:
        return all(_builtin_identity_records(item) for item in record)
    children = _IDENTITY_RECORD_CHILDREN.get(type(record))
    # Exact base constructors freeze their own JSON and numeric fields, but a
    # subclass may add mutable serialized state. Inspect only record handoffs;
    # do not repeat the complete equality traversal over dense mesh arrays.
    return children is not None and all(
        _builtin_identity_records(getattr(record, name)) for name in children)


class _FreeSpaceIdentityReuse:
    """Reuse exact immutable scene/request identities only within one owning call."""

    def __init__(self):
        """Keep a bounded set of validated frozen inputs, never external digests."""
        self._entries = ()

    def run_identity(self, scene, request):
        """Recheck all factual inputs and current versions before reusing an identity."""
        if not isinstance(scene, requests.NeutralSceneV2) or not isinstance(request, requests.AnalysisRequest):
            raise TypeError("identity reuse requires immutable scene and request records")
        if not (_builtin_identity_records(scene) and _builtin_identity_records(request)):
            return requests._run_identity(scene, request)
        versions = requests._backend_versions()
        for previous_scene, previous_request, result in self._entries:
            # Only the admitted base constructors guarantee frozen nested data.
            # Reusing those same instances needs no second dense-mesh traversal;
            # detached inputs still receive the complete typed comparison.
            if (_same_scene_value(result[2], versions)
                    and (previous_request is request or _same_scene_value(previous_request, request))
                    and (previous_scene is scene or _same_scene_value(previous_scene, scene))):
                # Registry rules can change independently of backend files.
                # Rebind the verified source fingerprint to current request
                # semantics instead of retaining an earlier request key.
                return result[0], requests._request_key(result[0], request, versions), wire.plain(result[2])
        fingerprint, key, actual_versions = requests._run_identity(scene, request)
        result = (fingerprint, key, wire.freeze(actual_versions))
        # The admitted base constructors freeze their data. Unsupported nested
        # record types bypass retention rather than gaining identity authority.
        self._entries = (*self._entries[-3:], (scene, request, result))
        return fingerprint, key, wire.plain(result[2])


def _run_identity(scene, request, reuse=None):
    """Use the bounded private identity owner, or perform the ordinary full check."""
    if reuse is None:
        return requests._run_identity(scene, request)
    if type(reuse) is not _FreeSpaceIdentityReuse:
        raise TypeError("an internal free-space identity owner is required")
    return reuse.run_identity(scene, request)


def _publication_cache_key(scene, request):
    """Preserve the original deterministic native publication identity independently of storage."""
    request_data = request.to_dict()
    del request_data["request_id"]
    return fingerprint_evidence_dependency({
        "scene": scene.to_dict(), "request": request_data,
        "executor_key": requests.semantic_cache_key(scene, request),
        "package": {"id": package.PACKAGE_ID, "schema": package.PACKAGE_SCHEMA,
                    "algorithm_version": package.ALGORITHM_VERSION,
                    "function": package.OUTPUT_FUNCTION_ID, "function_version": package.OUTPUT_FUNCTION_VERSION},
        "wire": {"schema": wire.SCHEMA_VERSION, "algorithm": wire.ALGORITHM_VERSION},
    })


def free_space_cache_key(scene, request):
    """Bind complete factual inputs and calculation versions without transient request ids."""
    if not isinstance(scene, requests.NeutralSceneV2) or not isinstance(request, requests.AnalysisRequest):
        raise TypeError("free-space computation requires NeutralSceneV2 and AnalysisRequest")
    # Plane name and revision describe publication state; geometry reuse binds
    # the stable plane identity and pose while normalizing those audit fields.
    calculation_plane = replace(request.plane, name="__calculation_plane__", revision=1)
    normalized_request = replace(request, plane=calculation_plane)
    normalized_scene = replace(scene, context=replace(scene.context,
        analysis_plane=calculation_plane))
    request_data = normalized_request.to_dict()
    del request_data["request_id"]
    # The legacy key also binds registry bytes and numerical backends, but omits
    # scope/uncertainty facts. Complete scene data closes that cache boundary.
    content_key, projected = session._content_cache_key_and_projection(
        normalized_scene, normalized_request, {}, None)
    return fingerprint_evidence_dependency({
        "scene": _numeric_scene_facts_from_projection(normalized_scene, projected), "request": request_data,
        "executor_key": content_key[0],
        "package": {"id": package.PACKAGE_ID, "schema": package.PACKAGE_SCHEMA,
                    "algorithm_version": package.ALGORITHM_VERSION,
                    "function": package.OUTPUT_FUNCTION_ID, "function_version": package.OUTPUT_FUNCTION_VERSION},
        "wire": {"schema": wire.SCHEMA_VERSION, "algorithm": wire.ALGORITHM_VERSION},
    })


def _legacy_free_space_cache_key(scene, request):
    """Reproduce the reviewed pre-parameter key from independently current full facts."""
    normalized_request = replace(request, plane=replace(request.plane, revision=1))
    normalized_scene = replace(scene, context=replace(scene.context,
        analysis_plane=replace(scene.context.analysis_plane, revision=1)))
    original = session._legacy_content_cache_key(normalized_scene, normalized_request, {}, None)
    if original is None:
        return None
    request_data = normalized_request.to_dict()
    del request_data["request_id"]
    return fingerprint_evidence_dependency({
        "scene": normalized_scene.to_dict(), "request": request_data,
        "executor_key": original[0],
        "package": {"id": package.PACKAGE_ID, "schema": package.PACKAGE_SCHEMA,
                    "algorithm_version": package.ALGORITHM_VERSION,
                    "function": package.OUTPUT_FUNCTION_ID, "function_version": package.OUTPUT_FUNCTION_VERSION},
        "wire": {"schema": wire.SCHEMA_VERSION, "algorithm": wire.ALGORITHM_VERSION},
    })


def _portable_source_facts(scene):
    """Return source facts with display-only model locators removed."""
    facts = _numeric_scene_facts(scene)
    context = dict(facts.get("context", {}))
    world = dict(context.get("world_coordinate_system", {}))
    for key in ("ifc_source_identity", "model_path", "source_path", "locator"):
        world.pop(key, None)
    context = {key: context[key] for key in (
        "source_schema", "source_length_unit", "analysis_length_unit", "input_mode"
    ) if key in context}
    context["world_coordinate_system"] = world
    facts["context"] = context
    return facts


def _numeric_scene_facts(scene):
    """Retain numerical facts while omitting unused cameras and authored reference grids."""
    return _numeric_scene_facts_from_projection(scene, numeric_source_facts(scene))


def _numeric_scene_facts_from_projection(scene, projected):
    """Compose the same complete scene facts without copying overridden mesh inventories."""
    # The numerical projection already serialized these large inventories.
    # Serialize only the remaining complete scene fields before composing them.
    facts = replace(scene, source_objects=(), geometries=(), openings=(), authored_groups=(),
                    authored_grids=(), authored_grid_axes=()).to_dict()
    facts["context"] = projected["context"]
    facts["source_objects"] = projected["sources"]
    facts["geometries"] = projected["geometries"]
    facts["openings"] = projected["openings"]
    facts["authored_groups"] = projected["authored_groups"]
    # Reference axes affect directional evidence, never physical occupancy.
    # They remain in the full current capture and its independent owner guards.
    facts.pop("authored_grids", None)
    facts.pop("authored_grid_axes", None)
    return facts


def _free_space_source_binding(scene, *, model_path, root):
    """Build a durable source binding while keeping the current locator diagnostic."""
    facts = _portable_source_facts(scene)
    fingerprint = fingerprint_evidence_dependency(facts)
    world = facts["context"]["world_coordinate_system"]
    project = world.get("project_global_id", "unknown-project")
    canonical = f"free-space:{project}:{fingerprint}"
    locator = str(Path(model_path).resolve()) if model_path is not None else str(Path(root).resolve())
    return SourceBinding(fingerprint, canonical, fingerprint,
                         world.get("external_dependencies", {}), locator)


def _canonical_free_space_scene(scene, binding):
    """Use the independently derived source identity for both computation and verification."""
    context = scene.context
    world = dict(context.world_coordinate_system)
    world["ifc_source_identity"] = binding.canonical_source_identity
    return replace(scene, context=replace(context, world_coordinate_system=world))


def _source_scene_for_document(scene, request, document, *, _identity_reuse=None):
    """Match exact current facts to original calculation order without rebinding evidence."""
    saved = document["tables"]["snapshot"]
    expected = (saved["source_fingerprint"], saved["semantic_key"])
    if _run_identity(scene, request, _identity_reuse)[:2] == expected:
        return scene
    # The former Distance handoff removed the confirmed domain meshes and
    # appended them in domain-ref order. Recreate only that documented ordering
    # from the complete current scene; the numerical key alone cannot admit it.
    domain = request.domain
    meshes = {mesh.id: mesh for mesh in scene.geometries}
    if (domain is not None and len(meshes) == len(scene.geometries)
            and set(domain.geometry_refs) <= meshes.keys()):
        historical = replace(scene,
            geometries=tuple(mesh for mesh in scene.geometries if mesh.id not in domain.geometry_refs)
            + tuple(meshes[reference] for reference in domain.geometry_refs))
        if _run_identity(historical, request, _identity_reuse)[:2] == expected:
            return historical
    raise ValueError("free-space calculation source differs from the complete current scene")


def _resolve_free_space_store(scene, *, cache_directory, model_path, temporary_cache_root):
    """Resolve a model-side store only when an explicit locator was supplied."""
    if model_path is None and temporary_cache_root is None:
        return None
    root = SidecarLocator(
        model_path=None if model_path is None else Path(model_path),
        explicit_directory=None if cache_directory is None else Path(cache_directory),
        temporary_root=None if temporary_cache_root is None else Path(temporary_cache_root),
    ).resolve()
    store = CacheStore(root)
    binding = _free_space_source_binding(scene, model_path=model_path, root=root)
    store.put_source_binding(binding)
    return store, binding


def evaluate_saved_free_space_package(snapshot, *, analysis_context=None, package_planes=None,
                                      allow_multiple_planes=False):
    """Adapt an already exact-opened authenticated snapshot and retain its freshness state."""
    if not isinstance(snapshot, wire.ReadOnlyResultSnapshot) or snapshot.ref.kind != "free_space_run":
        raise TypeError("an opened free-space ReadOnlyResultSnapshot is required")
    wire.validate_document(snapshot.payload)
    actual = wire.list_analysis_results([snapshot.payload])[0]
    if snapshot.ref != actual.ref or snapshot.metadata != actual:
        raise ValueError("snapshot reference or metadata differs from authenticated document")
    if snapshot.freshness not in {"historical", "current"}:
        raise ValueError("saved snapshot has unsupported freshness state")
    source = package.build_free_space_source_envelope(snapshot.payload, source_freshness=snapshot.freshness)
    context = resolve_package_analysis_context((source,), analysis_context=analysis_context,
                                              package_planes=package_planes,
                                              allow_multiple_planes=allow_multiple_planes)
    return package.build_free_space_evidence_package().evaluate((source,), analysis_context=context,
        allow_multiple_planes=allow_multiple_planes)


def _cache_secret(directory):
    """Create one cache-directory signing secret outside each mutable receipt."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / ".free_space_cache_key"
    if path.exists():
        return path.read_bytes()
    secret = secrets.token_bytes(32)
    descriptor, partial = tempfile.mkstemp(prefix=path.name + ".", suffix=".partial", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(secret)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            # Link publication creates the key once; a racing caller keeps the winner's bytes.
            os.link(partial, path)
        except FileExistsError:
            return path.read_bytes()
    finally:
        Path(partial).unlink(missing_ok=True)
    return secret


def _store_auth_secret(store):
    """Select or create the sidecar HMAC key through CacheStore's public seam."""
    return store.get_or_create_auth_key()


def _receipt_tag(receipt, secret):
    """Authenticate all receipt fields except the tag itself."""
    payload = {key: value for key, value in receipt.items() if key != "auth_tag"}
    return hmac.new(secret, wire.canonical_json(payload).encode("utf-8"), hashlib.sha256).hexdigest()


def _read_cache_entry(path, cache_key, secret, *, expected_parameter_snapshot=None,
                      legacy_adopter=None, accepted_cache_keys=None):
    """Authenticate and independently bind the saved contract to its document before reuse."""
    try:
        payload = Path(path).read_bytes()
    except OSError:
        return None
    return _read_cache_entry_bytes(
        payload, cache_key, secret,
        expected_parameter_snapshot=expected_parameter_snapshot,
        legacy_adopter=legacy_adopter,
        accepted_cache_keys=accepted_cache_keys,
    )


def _read_cache_entry_bytes(payload, cache_key, secret, *, expected_parameter_snapshot=None,
                            legacy_adopter=None, accepted_cache_keys=None):
    """Authenticate one immutable receipt payload without depending on its storage path."""
    try:
        receipt = wire.load_json(payload.decode("utf-8"))
        if not hmac.compare_digest(receipt.get("auth_tag", ""), _receipt_tag(receipt, secret)):
            return None
        # Older keys can require a full scene hash. Check the current key first
        # and only consume the optional historical candidates for a different key.
        if (receipt["schema"] != CACHE_SCHEMA
                or (receipt["cache_key"] != cache_key
                    and (accepted_cache_keys is None or receipt["cache_key"] not in accepted_cache_keys))
                or set(receipt) != {"schema", "cache_key", "publication_key", "document_digest",
                                   "document", "contract", "auth_tag"}):
            return None
        document = wire.validate_document(receipt["document"])
        if receipt.get("document_digest") != wire.document_digest(document):
            return None
        if document["result_id"] != "free-space:" + receipt.get("publication_key", cache_key):
            return None
        cached_contract = _validate_evidence_package_contract(receipt["contract"])
        request = document["tables"]["snapshot"]["request"]
        document_snapshot = package.build_free_space_parameter_snapshot(request)
        document_contract = package.build_free_space_package_contract(
            document, parameter_snapshot=document_snapshot)
        # A signed contract must still describe these signed document bytes.
        # Missing typed provenance does not excuse any nonparameter mismatch.
        saved_document_contract = (
            document_contract if "parameter_snapshot" in cached_contract
            else legacy_candidate_contract(document_contract))
        legacy_document_contract = (
            None if "parameter_snapshot" in cached_contract
            else package.build_legacy_free_space_package_contract(document))
        if evaluate_evidence_package_freshness(
                cached_contract=cached_contract,
                current_contract=saved_document_contract)["recompute_required"]:
            # Only the complete independently derived original contract can
            # bridge the pre-A identity projection; typed receipts stay strict.
            if (legacy_document_contract is None
                    or wire.canonical_json(receipt["contract"])
                    != wire.canonical_json(legacy_document_contract)):
                return None
        historical_contract = cached_contract
        origin = {
            "mode": "cache_hit",
            "origin_cache_key": receipt["cache_key"],
            "origin_contract": cached_contract,
            "origin_payload_fingerprint": receipt["document_digest"],
        }
        # Bare historical reads retain their API after document/contract binding;
        # the runner additionally requires independently current owner parameters.
        if expected_parameter_snapshot is None and legacy_adopter is None:
            return AuthenticatedFreeSpaceLookup(document, historical_contract, None, origin)
        snapshot = expected_parameter_snapshot or document_snapshot
        current = package.build_free_space_package_contract(document, parameter_snapshot=snapshot)
        status = compare_receipt_parameters(cached_contract, current)
        if status["recompute_required"]:
            if legacy_adopter is None:
                return None
            adopted = legacy_adopter(receipt, current)
            if adopted is None:
                return None
            historical_contract = _validate_evidence_package_contract(adopted)
            verified = compare_receipt_parameters(historical_contract, current)
            if verified["recompute_required"]:
                return None
            status = {**verified, "exact_match": False}
            origin = {**origin, "mode": "adopted_legacy",
                      "verification_mode": "owner_reconstructed_parameters"}
        return AuthenticatedFreeSpaceLookup(document, historical_contract, status, origin)
    except (OSError, UnicodeError, ValueError, TypeError, KeyError, IndexError):
        return None


def _read_cache(path, cache_key, secret):
    """Preserve the existing authenticated bare-document API."""
    entry = _read_cache_entry(path, cache_key, secret)
    return None if entry is None else wire.plain(entry.document)


def _write_cache(path, receipt):
    """Atomically replace the whole document/contract receipt while preserving prior final bytes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, partial = tempfile.mkstemp(prefix=path.name + ".", suffix=".partial", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(wire.canonical_json(receipt))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(partial, path)
    finally:
        Path(partial).unlink(missing_ok=True)


def _read_processed_cache_entry(path, *, raw_output, processor, secret,
                                legacy_path=None, legacy_processed_adopter=None):
    """Authenticate processed receipts before shared parameter-aware reuse."""
    try:
        payload = Path(path).read_bytes()
    except OSError:
        payload = None
    result = _read_processed_cache_entry_bytes(
        payload, raw_output=raw_output, processor=processor, secret=secret,
    ) if payload is not None else None
    if result is not None:
        return result
    if legacy_path is None or legacy_processed_adopter is None:
        return None
    try:
        receipt = wire.load_json(Path(legacy_path).read_text(encoding="utf-8"))
        if (set(receipt) != {"schema", "processing_identity", "processed_output", "auth_tag"}
                or receipt["schema"] != "free-space-processed-cache/v1"
                or not hmac.compare_digest(receipt["auth_tag"], _receipt_tag(receipt, secret))):
            return None
        saved = deserialize_evidence_processed_output(receipt["processed_output"], raw_output=raw_output)
        if (saved.error_code is not None or saved.parameter_snapshot is not None
                or saved.processor_id != processor.function_id
                or saved.processor_version != processor.version
                or receipt["processing_identity"] != saved.processing_identity):
            return None
        if saved.processing_identity != legacy_processed_cache_key(
                raw_output, processor, parameters=saved.parameters):
            return None
        snapshot = legacy_processed_adopter(saved, processor)
        if snapshot is None or processor.parameter_snapshot is None:
            return None
        from dataclasses import replace as _replace
        adopted = _replace(saved, parameter_snapshot=snapshot)
        status = compare_parameter_snapshots(snapshot, processor.parameter_snapshot)
        if status["recompute_required"]:
            return None
        return ProcessedCacheLookup(adopted, {**status, "exact_match": False}, {
            "mode": "adopted_legacy",
            "verification_mode": "owner_reconstructed_parameters",
            "origin_processing_identity": saved.processing_identity,
            "origin_payload_fingerprint": receipt["processed_output"].get("payload_fingerprint"),
        })
    except (OSError, UnicodeError, ValueError, TypeError, KeyError, IndexError):
        return None


def _read_processed_cache_entry_bytes(payload, *, raw_output, processor, secret):
    """Authenticate a processed receipt payload independently of its filesystem path."""
    def read_one(candidate):
        """Authenticate one envelope and require its declared identity to match the payload."""
        receipt = wire.load_json(candidate.decode("utf-8"))
        expected = processed_cache_key(raw_output, processor)
        if (set(receipt) != {"schema", "processing_identity", "processed_output", "auth_tag"}
                or receipt["schema"] != "free-space-processed-cache/v1"
                or not hmac.compare_digest(receipt["auth_tag"], _receipt_tag(receipt, secret))):
            return None
        output = deserialize_evidence_processed_output(receipt["processed_output"], raw_output=raw_output)
        if output.error_code is not None or output.processor_id != processor.function_id \
                or output.processor_version != processor.version:
            return None
        if (receipt["processing_identity"] != output.processing_identity
                or output.processing_identity != expected):
            return None
        if output.parameter_snapshot is not None and processor.parameter_snapshot is not None:
            status = compare_parameter_snapshots(output.parameter_snapshot, processor.parameter_snapshot)
        elif output.parameter_snapshot is None and processor.parameter_snapshot is None:
            status = None
        else:
            return None
        if status is not None and status["recompute_required"]:
            return None
        return ProcessedCacheLookup(output, status, {
            "mode": "cache_hit",
            "origin_processing_identity": output.processing_identity,
            "origin_payload_fingerprint": receipt["processed_output"].get("payload_fingerprint"),
        })

    if payload is None:
        return None
    try:
        return read_one(payload)
    except (OSError, UnicodeError, ValueError, TypeError, KeyError, IndexError):
        return None


def _read_processed_cache(path, *, raw_output, processor, secret):
    """Preserve the existing authenticated bare-output API."""
    entry = _read_processed_cache_entry(path, raw_output=raw_output, processor=processor, secret=secret)
    return None if entry is None else entry.processed_output


def _write_processed_cache(path, output, secret):
    """Use the same HMAC and atomic replacement boundary as authenticated raw free space."""
    if output.error_code is None:
        receipt = {"schema": "free-space-processed-cache/v1", "processing_identity": output.processing_identity,
                   "processed_output": serialize_evidence_processed_output(output)}
        receipt["auth_tag"] = _receipt_tag(receipt, secret)
        _write_cache(path, receipt)


def evaluate_free_space_package(scene, request, *, cache_directory=None, model_path=None,
                                temporary_cache_root=None, analysis_context=None, package_planes=None,
                                allow_multiple_planes=False):
    """Compute or reuse occupancy for supplied immutable facts, then project the one package channel."""
    return run_free_space_package(
        scene, request, cache_directory=cache_directory, model_path=model_path,
        temporary_cache_root=temporary_cache_root, analysis_context=analysis_context,
        package_planes=package_planes,
        allow_multiple_planes=allow_multiple_planes,
    )["raw_output"]


def _reconstruct_legacy_free_space_contract(receipt, current_contract):
    """Attest explicit historical parameters after independently verifying their contract."""
    try:
        old = _validate_evidence_package_contract(receipt["contract"])
        if "parameter_snapshot" in old:
            return None
        legacy_document_contract = package.build_legacy_free_space_package_contract(
            receipt["document"])
        request = receipt["document"]["tables"]["snapshot"]["request"]
        snapshot = package.build_free_space_parameter_snapshot(request)
        reconstructed = package.build_free_space_package_contract(
            receipt["document"], dependency_fingerprints=None,
            parameter_snapshot=snapshot,
        )
        # Authentication proves origin; independently derived dependencies and
        # versions prove that the historical contract actually binds this source.
        if evaluate_evidence_package_freshness(
                cached_contract=old,
                current_contract=legacy_candidate_contract(reconstructed))["recompute_required"]:
            if (wire.canonical_json(receipt["contract"])
                    != wire.canonical_json(legacy_document_contract)):
                return None
        if compare_receipt_parameters(reconstructed, current_contract)["recompute_required"]:
            return None
        return reconstructed
    except (KeyError, TypeError, ValueError):
        return None


def _run_free_space_package_legacy(scene, request, *, cache_directory=None, output_processor=None,
                                   analysis_context=None, allow_multiple_planes=False):
    """Own authenticated occupancy reuse, current publication and optional processed access."""
    cache_key = free_space_cache_key(scene, request)
    directory = None if cache_directory is None else Path(cache_directory)
    path = None if directory is None else directory / (cache_key + ".json")
    secret = None if directory is None else _cache_secret(directory)
    requested_snapshot = package.build_free_space_parameter_snapshot(request.to_dict())
    lookup = None if path is None else _read_cache_entry(
        path, cache_key, secret,
        expected_parameter_snapshot=requested_snapshot,
        legacy_adopter=_reconstruct_legacy_free_space_contract,
    )
    document = None if lookup is None else wire.plain(lookup.document)
    hit = lookup is not None
    publication_key = _publication_cache_key(scene, request) if document is None else document["result_id"].removeprefix("free-space:")
    publication_id = "free-space:" + publication_key
    stable_request = replace(request, request_id=publication_id)
    if document is None:
        # A deterministic synthetic publication id keeps random request/job ids
        # out of the materialized result and replay identity.
        run = requests.execute_analysis_request(scene, stable_request)
        document = serialize_analysis_result(run, job_id=publication_id,
            plane_uuid=request.plane.identity, plane_revision=request.plane.revision,
            domain_request_id="free-space-domain:" + publication_key, domain_session_revision=0)
        if path is not None:
            receipt = {"schema": CACHE_SCHEMA, "cache_key": cache_key, "publication_key": publication_key,
                "document_digest": wire.document_digest(document), "document": document,
                "contract": package.build_free_space_package_contract(
                    document, parameter_snapshot=requested_snapshot,
                )}
            receipt["auth_tag"] = _receipt_tag(receipt, secret)
            _write_cache(path, receipt)
    elif document["tables"]["snapshot"]["request"] != wire.plain(stable_request.to_dict()):
        # The authenticated original stays cached. Rebind publication-only plane
        # counters through the existing strict-query adapter without new geometry.
        origin = {"kind": document["kind"], "result_id": document["result_id"], "digest": document["digest"]}
        run = _cached_run(document, stable_request, requests._backend_versions())
        document = serialize_analysis_result(run, job_id=publication_id,
            plane_uuid=request.plane.identity, plane_revision=request.plane.revision,
            domain_request_id="free-space-domain:" + publication_key, domain_session_revision=0)
        document["content_cache"] = {"content_key": cache_key, "hit": True, "origin_result_ref": origin}
        document["tables"]["snapshot"]["provenance"]["calculation_origin_result_ref"] = origin
        document["digest"] = wire.document_digest(document)
        wire.validate_document(document)
    source = package.build_free_space_source_envelope(document, source_freshness="supplied_scene")
    producer = package.build_free_space_evidence_package(output_processor=output_processor)
    raw = producer.evaluate((source,), analysis_context=analysis_context,
                            allow_multiple_planes=allow_multiple_planes)
    contract = package.build_free_space_package_contract(
        document, parameter_snapshot=requested_snapshot,
    )
    cache_status = evaluate_evidence_package_freshness(
        cached_contract=None if lookup is None else lookup.cached_contract,
        current_contract=contract,
    )
    if lookup is not None:
        cache_status["parameter_status"] = dict(lookup.parameter_status)
        cache_status["reuse_origin"] = dict(lookup.reuse_origin)
    processed_path = (None if path is None or output_processor is None else
                      path.parent / ("processed-" + processed_cache_key(raw, output_processor) + ".json"))
    processed_legacy_path = None
    if processed_path is not None and output_processor is not None:
        old_key = legacy_processed_cache_key(raw, output_processor)
        if old_key != processed_cache_key(raw, output_processor):
            processed_legacy_path = processed_path.parent / ("processed-" + old_key + ".json")
    processed_lookup = None if processed_path is None else _read_processed_cache_entry(
        processed_path, raw_output=raw, processor=output_processor, secret=secret,
        legacy_path=processed_legacy_path,
        legacy_processed_adopter=reconstruct_legacy_processed_snapshot,
    )
    processed = None if processed_lookup is None else processed_lookup.processed_output
    if processed_lookup is None:
        processed = producer.process_output(raw, package_freshness="fresh", analysis_context=analysis_context,
                                             allow_multiple_planes=allow_multiple_planes)
        if processed_path is not None:
            _write_processed_cache(processed_path, processed, secret)
    if processed_lookup is not None:
        cache_status["processed_parameter_status"] = (
            None if processed_lookup.parameter_status is None else dict(processed_lookup.parameter_status))
        cache_status["processed_reuse_origin"] = dict(processed_lookup.reuse_origin)
    return {"raw_output": raw, "processed_output": processed, "contract": contract,
            "status": evaluate_evidence_package_freshness(cached_contract=contract, current_contract=contract),
            "cache_key": cache_key, "cache_hit": hit, "cache_status": cache_status}


def _run_free_space_package_store(scene, request, *, store, binding, output_processor=None,
                                  analysis_context=None, allow_multiple_planes=False,
                                  return_source_scene=False, _identity_reuse=None):
    """Run the authenticated package through one model-side CacheStore namespace."""
    # Both numerical projections strip ifc_source_identity, the only difference
    # between these scenes. One current key serves the sidecar and flat receipts.
    original_scene = scene
    scene = _canonical_free_space_scene(original_scene, binding)
    cache_key = free_space_cache_key(scene, request)
    requested_snapshot = package.build_free_space_parameter_snapshot(request.to_dict())
    secret = _store_auth_secret(store)
    auth_key_id = store.register_auth_key(secret)
    address = CacheAddress(binding.source_fingerprint, package.PACKAGE_ID, "combined", "raw", cache_key)
    validated_lookup = None

    def candidate_keys():
        """Derive the historical key only for migration or a flat-file search."""
        yield cache_key
        historical = _legacy_free_space_cache_key(original_scene, request)
        if historical is not None:
            yield historical

    def validate(payload, context):
        """Validate stored free-space receipt bytes with the store's auth domain."""
        nonlocal validated_lookup
        lookup = _read_cache_entry_bytes(
            payload, cache_key, context.auth_key,
            expected_parameter_snapshot=requested_snapshot,
            legacy_adopter=_reconstruct_legacy_free_space_contract,
            accepted_cache_keys=candidate_keys(),
        )
        if lookup is None:
            raise ValueError("stored free-space receipt is not current")
        saved_versions = lookup.document["backend_versions"]
        receipt_key = lookup.reuse_origin["origin_cache_key"]
        if (context.address.identity == address.identity
                and saved_versions != requests._backend_versions()):
            # Only the independently derived pre-parameter key can admit an old backend.
            if (receipt_key == cache_key
                    or requests.legacy_backend_compatibility(saved_versions) is None):
                raise ValueError("stored free-space implementation has no reviewed compatibility")
        validated_lookup = lookup

    with store.identity_lock(address):
        entry = None
        try:
            entry = load_bound_store_entry(
                store, address, validator=validate, profile=CACHE_SCHEMA,
            )
        except (OSError, ValueError, TypeError, KeyError):
            entry = None
        lookup = None
        legacy_payload = None
        adopted_legacy = False
        if entry is not None:
            # The Store validator selected this entry's original HMAC key domain.
            lookup = validated_lookup
        if entry is None:
            legacy_lookup = None
            legacy_secret_path = store.root / ".free_space_cache_key"
            legacy_secret = legacy_secret_path.read_bytes() if legacy_secret_path.exists() else secret
            candidates = [(candidate_key, store.root / (candidate_key + ".json"))
                          for candidate_key in sorted(candidate_keys())]
            for candidate_key, legacy_path in candidates:
                candidate = _read_cache_entry(
                    legacy_path, candidate_key, legacy_secret,
                    expected_parameter_snapshot=requested_snapshot,
                    legacy_adopter=_reconstruct_legacy_free_space_contract,
                )
                if candidate is not None:
                    saved_versions = candidate.document["backend_versions"]
                    if saved_versions != requests._backend_versions() and (
                            requests.legacy_backend_compatibility(saved_versions) is None):
                        continue
                    legacy_lookup = candidate
                    break
            if legacy_lookup is not None:
                legacy_payload = legacy_path.read_bytes()
                contract = package.build_free_space_package_contract(
                    legacy_lookup.document, parameter_snapshot=requested_snapshot,
                )
                entry = adopt_legacy_store_payload(
                    store, address, original_identity=legacy_lookup.reuse_origin["origin_cache_key"],
                    contract=contract, payload=legacy_payload, payload_format="json", validator=validate,
                    auth_key_id=store.register_auth_key(legacy_secret), profile=CACHE_SCHEMA,
                )
                lookup = legacy_lookup
                adopted_legacy = True
        document = None if lookup is None else wire.plain(lookup.document)
        hit = lookup is not None
        reuse = "legacy_adopted" if adopted_legacy else "exact_hit" if hit else "computed"
        if entry is not None and getattr(entry, "reuse_origin", "local") == "migrated":
            reuse = "migrated_reuse"
        if entry is not None and getattr(entry, "reuse_origin", "local") == "legacy_adopted":
            reuse = "legacy_adopted"
        if document is None:
            publication_key = _publication_cache_key(scene, request)
            publication_id = "free-space:" + publication_key
            stable_request = replace(request, request_id=publication_id)
            run = requests.execute_analysis_request(scene, stable_request)
            document = serialize_analysis_result(run, job_id=publication_id,
                plane_uuid=request.plane.identity, plane_revision=request.plane.revision,
                domain_request_id="free-space-domain:" + publication_key, domain_session_revision=0)
            contract = package.build_free_space_package_contract(
                document, parameter_snapshot=requested_snapshot,
            )
            receipt = {"schema": CACHE_SCHEMA, "cache_key": cache_key,
                "publication_key": publication_key,
                "document_digest": wire.document_digest(document), "document": document,
                "contract": contract}
            receipt["auth_tag"] = _receipt_tag(receipt, secret)
            payload = wire.canonical_json(receipt).encode("utf-8")
            store.put(address, contract=contract, payload=payload, payload_format="json",
                      validator=validate, auth_key_id=auth_key_id)
        elif document["tables"]["snapshot"]["request"] != wire.plain(
                replace(request, request_id=document["result_id"]).to_dict()):
            publication_key = document["result_id"].removeprefix("free-space:")
            stable_request = replace(request, request_id="free-space:" + publication_key)
            origin = {"kind": document["kind"], "result_id": document["result_id"],
                      "digest": document["digest"]}
            run = _cached_run(document, stable_request, requests._backend_versions())
            document = serialize_analysis_result(run, job_id="free-space:" + publication_key,
                plane_uuid=request.plane.identity, plane_revision=request.plane.revision,
                domain_request_id="free-space-domain:" + publication_key, domain_session_revision=0)
            document["content_cache"] = {"content_key": cache_key, "hit": True,
                                         "origin_result_ref": origin}
            document["tables"]["snapshot"]["provenance"]["calculation_origin_result_ref"] = origin
            document["digest"] = wire.document_digest(document)
            wire.validate_document(document)
        source = package.build_free_space_source_envelope(document, source_freshness="supplied_scene")
        producer = package.build_free_space_evidence_package(output_processor=output_processor)
        raw = producer.evaluate((source,), analysis_context=analysis_context,
                                allow_multiple_planes=allow_multiple_planes)
        contract = package.build_free_space_package_contract(document, parameter_snapshot=requested_snapshot)
        cache_status = evaluate_evidence_package_freshness(
            cached_contract=None if lookup is None else lookup.cached_contract,
            current_contract=contract,
        )
        if lookup is not None:
            cache_status["parameter_status"] = dict(lookup.parameter_status)
            cache_status["reuse_origin"] = dict(lookup.reuse_origin)
        processed = None
        processed_lookup = None
        processed_identity = None
        if output_processor is not None:
            processed_identity = processed_cache_key(raw, output_processor)
            processed_address = CacheAddress(binding.source_fingerprint, package.PACKAGE_ID,
                                              "combined", "processed", processed_identity)
            validated_processed_lookup = None

            def validate_processed(payload, context):
                """Validate stored processed bytes against the current raw output and recipe."""
                nonlocal validated_processed_lookup
                result = _read_processed_cache_entry_bytes(
                    payload, raw_output=raw, processor=output_processor,
                    secret=context.auth_key,
                )
                if result is None:
                    raise ValueError("stored processed receipt is not current")
                validated_processed_lookup = result

            with store.identity_lock(processed_address):
                try:
                    processed_entry = store.get(processed_address, validator=validate_processed)
                except (OSError, ValueError, TypeError, KeyError):
                    processed_entry = None
                if processed_entry is not None:
                    processed_lookup = validated_processed_lookup
                legacy_processed_path = store.root / ("processed-" + processed_identity + ".json")
                if processed_lookup is None and legacy_processed_path.exists():
                    processed_lookup = _read_processed_cache_entry_bytes(
                        legacy_processed_path.read_bytes(), raw_output=raw,
                        processor=output_processor, secret=secret,
                    )
                    if processed_lookup is not None and processed_lookup.processed_output.error_code is None:
                        receipt = {"schema": "free-space-processed-cache/v1",
                                   "processing_identity": processed_lookup.processed_output.processing_identity,
                                   "processed_output": serialize_evidence_processed_output(
                                       processed_lookup.processed_output)}
                        receipt["auth_tag"] = _receipt_tag(receipt, secret)
                        store.put(processed_address,
                                  contract={"processing_identity": processed_identity},
                                  payload=wire.canonical_json(receipt).encode("utf-8"),
                                  payload_format="json", validator=validate_processed,
                                  auth_key_id=auth_key_id)
                if processed_lookup is not None:
                    processed = processed_lookup.processed_output
                else:
                    processed = producer.process_output(raw, package_freshness="fresh", analysis_context=analysis_context,
                                                         allow_multiple_planes=allow_multiple_planes)
                    if processed.error_code is None:
                        receipt = {"schema": "free-space-processed-cache/v1",
                                   "processing_identity": processed.processing_identity,
                                   "processed_output": serialize_evidence_processed_output(processed)}
                        receipt["auth_tag"] = _receipt_tag(receipt, secret)
                        store.put(processed_address,
                                  contract={"processing_identity": processed.processing_identity},
                                  payload=wire.canonical_json(receipt).encode("utf-8"),
                                  payload_format="json", validator=validate_processed,
                                  auth_key_id=auth_key_id)
        if processed_lookup is not None:
            cache_status["processed_parameter_status"] = (
                None if processed_lookup.parameter_status is None else dict(processed_lookup.parameter_status))
            cache_status["processed_reuse_origin"] = dict(processed_lookup.reuse_origin)
        result = {"raw_output": raw, "processed_output": processed, "contract": contract,
                  "status": evaluate_evidence_package_freshness(cached_contract=contract, current_contract=contract),
                  "cache_key": cache_key, "cache_hit": hit, "cache_status": cache_status,
                  "cache_location": str(store.root), "cache_reuse": reuse,
                  "source_fingerprint": binding.source_fingerprint}
        if not return_source_scene:
            return result
        # Flat receipts may retain the original project identity after adoption.
        # Compare the authenticated source only to independently derived scenes.
        # The consumer still verifies the full request fingerprint and every cell.
        if lookup is not None:
            project = lookup.document["identity"]["project_source_identity"]
            if project == original_scene.context.world_coordinate_system:
                return result, _source_scene_for_document(original_scene, request, document,
                    _identity_reuse=_identity_reuse)
            if project != scene.context.world_coordinate_system:
                raise ValueError("free-space source differs from the current model")
        return result, _source_scene_for_document(scene, request, document, _identity_reuse=_identity_reuse)


def run_free_space_package(scene, request, *, cache_directory=None, output_processor=None,
                           model_path=None, temporary_cache_root=None, analysis_context=None,
                           package_planes=None, allow_multiple_planes=False, return_source_scene=False,
                           _identity_reuse=None):
    """Optionally pair the publication with its current, independently derived source scene."""
    if not isinstance(request, requests.AnalysisRequest):
        raise TypeError("free-space computation requires AnalysisRequest")
    # Selection is mandatory call metadata, and must be valid before any warm
    # lookup; an explicit unused selection never rewrites the actual request.
    # The request plane is a package override when a scene ancestor is supplied.
    if isinstance(analysis_context, AnalysisContext) and package_planes is None:
        package_planes = (request.plane,)
    if analysis_context is None and package_planes is None:
        package_planes = (request.plane,)
    context = resolve_package_analysis_context((), analysis_context=analysis_context,
        package_planes=package_planes, allow_multiple_planes=allow_multiple_planes)
    if model_path is None and temporary_cache_root is None:
        result = _run_free_space_package_legacy(
            scene, request, cache_directory=cache_directory, output_processor=output_processor,
            analysis_context=context, allow_multiple_planes=allow_multiple_planes,
        )
        if not return_source_scene:
            return result
        document = result["raw_output"].source_envelopes[0].value["channels"][0].observation["document"]
        return result, _source_scene_for_document(scene, request, document, _identity_reuse=_identity_reuse)
    store, binding = _resolve_free_space_store(
        scene, cache_directory=cache_directory, model_path=model_path,
        temporary_cache_root=temporary_cache_root,
    )
    return _run_free_space_package_store(
        scene, request, store=store, binding=binding, output_processor=output_processor,
        analysis_context=context, allow_multiple_planes=allow_multiple_planes,
        return_source_scene=return_source_scene,
        _identity_reuse=_identity_reuse,
    )
