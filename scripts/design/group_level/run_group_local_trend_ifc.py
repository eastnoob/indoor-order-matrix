"""Run the local-trend package only through the live owner of the pinned IFC."""

from __future__ import annotations

import argparse
from collections.abc import Mapping
from dataclasses import dataclass, replace
from hashlib import file_digest
from importlib import import_module
from math import isfinite
from pathlib import Path
from typing import Callable

from .group_local_trend_saved import SOURCE_IFC, body_mesh_digest, json_bytes, save_local_trend
from .verified_form_scale_categories import category_mapping_for_revision

if __package__.count(".") == 3:
    from ....adapters import ifc_bonsai
    from ....adapters.blender_analysis_capture import CanonicalCaptureInput, digest, freeze, plain
    from ....adapters.bonsai_confirmed_scope_owner import BonsaiConfirmedScopeOwner, BonsaiScopeObservation, BonsaiScopeSession
    from ....adapters.ifc_local_trend_geometry import read_ifc_member_analysis, read_ifc_wall_axis
    from ....adapters.ifc_form_scale import prepare_form_scale_scene
    from ....features._analysis_domain_handoff import _session
    from ....features.confirmed_analysis_scope import ConfirmedScopeError
    from ....features.downstream_trend_cache import INHERIT_TREND_CACHE
    from ....features.group_local_trend_evidence_package import run_group_local_trend_package
    from ....features.group_local_trend_storage import LocalTrendObjectStore, LocalTrendReceiptStore, _absolute
else:
    from adapters import ifc_bonsai
    from adapters.blender_analysis_capture import CanonicalCaptureInput, digest, freeze, plain
    from adapters.bonsai_confirmed_scope_owner import BonsaiConfirmedScopeOwner, BonsaiScopeObservation, BonsaiScopeSession
    from adapters.ifc_local_trend_geometry import read_ifc_member_analysis, read_ifc_wall_axis
    from adapters.ifc_form_scale import prepare_form_scale_scene
    from features._analysis_domain_handoff import _session
    from features.confirmed_analysis_scope import ConfirmedScopeError
    from features.downstream_trend_cache import INHERIT_TREND_CACHE
    from features.group_local_trend_evidence_package import run_group_local_trend_package
    from features.group_local_trend_storage import LocalTrendObjectStore, LocalTrendReceiptStore, _absolute


PINNED_SOURCE = Path("D:/PROJECTS/understandOtherPackage/order_analyzer/outputs/full-rhino-ifc-2026-09-23/"
                     "live-rhino-10500-furniture-groups.ifc")
PINNED_BYTES = 408618044
PINNED_SHA256 = "1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077"
PINNED_PROJECT = "2uGd6yom9GZe5$z7LfbGW0"


class CurrentIfcUnavailable(ValueError):
    """The application could not establish the required current IFC facts."""


class _ChangedIfcSource(CurrentIfcUnavailable):
    """A complete observation demonstrates drift from the registered source."""


@dataclass(frozen=True)
class QualifiedIfcObservation:
    """One application observation with selected Body proof alongside the reducer facts."""

    observation: BonsaiScopeObservation
    linked_path: Path
    selected_body: Mapping

    def __post_init__(self):
        """Detach Body proof without rewriting the canonical reducer capture."""
        object.__setattr__(self, "selected_body", freeze(self.selected_body))


def captured_body_digest(mesh):
    """Bind captured world vertices, triangles and transform with stable numeric types."""
    return body_mesh_digest(vertices=mesh["vertices"], triangles=mesh.get("triangle_indices", mesh.get("triangles")),
                            units=mesh["units"], world_transform=mesh.get("world_transform"),
                            blender_world_to_m=mesh.get("blender_world_to_m"),
                            transform_applied=mesh.get("transform_applied", mesh.get(
                                "local_to_world_provenance", {}).get("world_transform_applied")))


@dataclass(frozen=True)
class CurrentBonsaiIfcProvider:
    """The application's current session, main-thread transaction and qualified capture.

    The host supplies its authoritative session and transaction guard. Its
    capture callback freshly proves live occurrence, placement, authored group
    and selected Body completeness against the passed pinned native model.
    Generic evaluated geometry cannot fulfill that contract. The callback must
    raise CurrentIfcUnavailable when its live observation cannot be qualified.

    The callback returns QualifiedIfcObservation, including the freshly read
    application's linked path. For each extracted original furniture or wall,
    selected_body maps the canonical object ID to ``representations`` (an
    ordered list of representation and item STEP references),
    ``placement_world_m`` (the native 4×4 metre matrix) and ``mesh_digest``
    (captured_body_digest of the captured mesh). The application owns live
    geometric parity. This entry checks those bindings against the exact
    pinned occurrences without altering the input to the confirmation reducer.
    """

    session: BonsaiScopeSession
    transaction: Callable
    read_qualified_capture: Callable

    def __post_init__(self):
        """Require an in-process owner capability, including its observation guard."""
        if (not isinstance(self.session, BonsaiScopeSession) or not callable(self.transaction)
                or not callable(self.read_qualified_capture)):
            raise TypeError("live transaction, qualified capture and authoritative BonsaiScopeSession are required")


def _source_pin(path):
    """Read and verify the authorized source path and exact bytes."""
    path = Path(path).resolve()
    if path != PINNED_SOURCE.resolve():
        raise ValueError("local trend current run requires the pinned IFC path")
    with path.open("rb") as stream:
        if path.stat().st_size != PINNED_BYTES or file_digest(stream, "sha256").hexdigest() != PINNED_SHA256:
            raise ValueError("pinned IFC byte count or SHA-256 differs")
    return {"path": str(path), "bytes": PINNED_BYTES, "sha256": PINNED_SHA256}


def _open_pinned_ifc(path):
    """Open the pin read-only and check the unique native project before geometry."""
    pin = _source_pin(path)
    native = ifc_bonsai._open_source(Path(pin["path"]), None)
    projects = tuple(native.by_type("IfcProject"))
    if ifc_bonsai._schema(native) != "IFC4" or len(projects) != 1 or projects[0].GlobalId != PINNED_PROJECT:
        raise ValueError("pinned IFC must contain its one registered IFC4 project")
    # Recheck after parsing so a source edit cannot silently change the opened model.
    _source_pin(Path(pin["path"]))
    return native, {**pin, "schema": "IFC4", "project_global_id": projects[0].GlobalId}


def _verify_live_identity(identity, source):
    """Bind actual capture and final scope world facts to the registered IFC."""
    if (identity.get("project_global_id") != source["project_global_id"]
            or identity.get("external_dependencies", {}).get("linked_ifc") != source["sha256"]):
        raise _ChangedIfcSource("live_capture_does_not_match_pinned_ifc")


class _PinnedMetricSource:
    """Read exact admitted Analysis and original wall axes from the checked native IFC."""

    def __init__(self, native, source, *, form_scale_category_map=None):
        """Hold the immutable opened model for this observation and metric run."""
        self.native, self.source = native, source
        # The designated runner owns its reviewed vocabulary; the generic IFC
        # adapter has no labels tied to any particular product or source model.
        self.form_scale_category_map = None if form_scale_category_map is None else freeze(form_scale_category_map)

    def _resolve(self, *, identity, guid, step, ifc_class):
        """Verify original occurrence addresses before using IFC representation data."""
        if type(step) is not int or step <= 0 or identity != f"ifc-object:{guid}":
            raise CurrentIfcUnavailable("live_occurrence_lacks_original_step_or_global_id")
        try:
            entity = self.native.by_id(step)
        except RuntimeError as error:
            raise CurrentIfcUnavailable("live_occurrence_absent_from_pinned_ifc") from error
        if getattr(entity, "GlobalId", None) != guid or entity.is_a() != ifc_class:
            raise CurrentIfcUnavailable("live_occurrence_does_not_match_pinned_ifc")
        return entity

    def _original(self, source):
        """Resolve a neutral original against its live IFC occurrence address."""
        return self._resolve(identity=source.id, guid=source.source_id, step=source.provenance.get("step_id"),
                             ifc_class=source.source_class)

    def _length_scale(self):
        """Require the actual IFC length unit before reading metre geometry."""
        _, scale, present, _ = ifc_bonsai._native_length_unit(self.native)
        if not present:
            raise CurrentIfcUnavailable("pinned_ifc_length_unit_unavailable")
        return scale

    def verify_capture_body(self, capture, groups, body_proofs):
        """Require the host's explicit complete Body evidence for every measured mesh."""
        group_members = {member for group in groups if group["group_role"] == "furniture_group"
                         for member in group["member_refs"]}
        scale = self._length_scale()
        verified = {}
        for row in capture.records:
            mesh = row.get("mesh")
            if row.get("status") != "extracted" or mesh is None:
                continue
            # Do not promote display roles to physical evidence. These are the
            # original classes the current scope and wall roster will consider.
            if row["id"] not in group_members and row["ifc_class"] not in {"IfcWall", "IfcWallStandardCase", "IfcWallElementedCase"}:
                continue
            entity = self._resolve(identity=row["id"], guid=row["global_id"], step=row["step_id"],
                                   ifc_class=row["ifc_class"])
            transform, failure = ifc_bonsai._native_world_transform(entity, scale, row["global_id"])
            reps = getattr(getattr(entity, "Representation", None), "Representations", ()) or ()
            selected = [{"representation": f"ifc-step:{rep.id()}",
                         "items": [f"ifc-step:{item.id()}" for item in rep.Items]}
                        for rep in reps if rep.RepresentationIdentifier == "Body"]
            proof = plain(body_proofs.get(row["id"]))
            if (not isinstance(proof, dict) or not selected or any(not rep["items"] for rep in selected)
                    or failure is not None or proof.get("representations") != selected
                    or proof.get("placement_world_m") != plain(transform)
                    or proof.get("mesh_digest") != captured_body_digest(mesh)):
                raise CurrentIfcUnavailable(f"complete_live_selected_body_unavailable: {row['id']}")
            verified[row["id"]] = {"representations": selected, "placement_world_m": plain(transform),
                                  "mesh_digest": proof["mesh_digest"]}
        if verified.keys() != body_proofs.keys():
            raise CurrentIfcUnavailable("selected_body_proof_has_no_original_capture_mesh")
        return verified

    def read_current_member_analysis(self, scope):
        """Extract only original members of the independently admitted groups."""
        _verify_live_identity(scope.original_scene.context.world_coordinate_system, self.source)
        scene = scope.metric_scene
        members = {member for group in scene.authored_groups if group.id in scope.admitted_group_ids
                   for member in group.member_refs}
        originals = {item.id: item for item in scene.source_objects}
        scale = self._length_scale()
        selections = []
        for member_id in sorted(members):
            original = originals[member_id]
            entity = self._original(original)
            transform, failure = ifc_bonsai._native_world_transform(entity, scale, original.source_id)
            selections.append(read_ifc_member_analysis(
                entity, member_id=member_id, substitute_id=f"{member_id}:exact-ifc-analysis:trend",
                source_id=original.source_id, length_scale=scale, world_transform=transform,
                placement_error=failure))
        return tuple(selections)

    def read_current_wall_directions(self, scope):
        """Read source axes after consent, preserving unsupported original wall evidence."""
        scene = scope.original_scene
        _verify_live_identity(scene.context.world_coordinate_system, self.source)
        scale = self._length_scale()
        unit = import_module("ifcopenshell.util.unit")
        angular_scale = unit.calculate_unit_scale(self.native, "PLANEANGLEUNIT")
        if not isfinite(angular_scale) or angular_scale <= 0:
            raise CurrentIfcUnavailable("pinned_ifc_plane_angle_unit_invalid")
        records = []
        for original in scene.source_objects:
            if original.source_role != "wall":
                continue
            entity = self._original(original)
            transform, failure = ifc_bonsai._native_world_transform(entity, scale, original.source_id)
            records.append(read_ifc_wall_axis(entity, wall_id=original.id, length_scale=scale,
                world_transform=transform, plane=scene.context.analysis_plane,
                placement_error=failure, angular_scale=angular_scale))
        return tuple(records)

    def read_current_form_scale_inputs(self, scope, *, selected_analysis):
        """Read native original facts under this capture and qualify a Form-only view."""
        _verify_live_identity(scope.original_scene.context.world_coordinate_system, self.source)
        scene = scope.metric_scene
        # Include the entire authored furniture scope before checking families;
        # filtering to admitted occurrences first could hide type conflicts.
        roster = {member.removeprefix("ifc-object:") for group in
                  ifc_bonsai._native_group_records(self.native) for member in group.member_refs}
        roster.update(item.source_id for item in scene.source_objects
                      if any(item.id in group.member_refs for group in scene.authored_groups))
        products = {ifc_bonsai._native_source_id(item): item for item in self.native.by_type("IfcProduct")
                    if ifc_bonsai._native_source_id(item) in roster}
        for original in scene.source_objects:
            if any(original.id in group.member_refs for group in scene.authored_groups):
                self._original(original)
        category_mapping = self.form_scale_category_map
        if category_mapping is None:
            category_mapping = {"source_sha256": self.source["sha256"], "categories":
                                category_mapping_for_revision(self.source["sha256"])}
        result = prepare_form_scale_scene(scene, products=products, namespace=self.source["sha256"],
            selected_analysis=selected_analysis, category_mapping=category_mapping)
        _verify_live_identity(scope.original_scene.context.world_coordinate_system, self.source)
        return result


def _current_owner(provider, native, source):
    """Connect the host capture/session to Task 5 with an admitted-only IFC reader."""
    metric_source = _PinnedMetricSource(native, source)
    receipt = {}

    def observe():
        """Refuse a noncurrent or differently linked capture before the scope gate."""
        current = provider.read_qualified_capture(native)
        if (not isinstance(current, QualifiedIfcObservation)
                or not isinstance(current.observation, BonsaiScopeObservation)
                or not isinstance(current.selected_body, Mapping)):
            raise CurrentIfcUnavailable("qualified_live_bonsai_scope_observation_required")
        observation = current.observation
        if not isinstance(observation.capture, CanonicalCaptureInput) or not observation.capture.capture_complete:
            raise CurrentIfcUnavailable("complete_qualified_live_bonsai_capture_required")
        if (observation.expected_capture_digest is not None
                and digest(observation.capture.to_dict()) != observation.expected_capture_digest):
            raise CurrentIfcUnavailable("live_capture_does_not_match_its_observed_digest")
        if Path(current.linked_path).resolve() != Path(source["path"]):
            raise _ChangedIfcSource("live_ifc_locator_does_not_match_pinned_path")
        identity = observation.capture.identity
        _verify_live_identity(identity, source)
        authored = {group.id: group.to_dict() for group in ifc_bonsai._native_group_records(native)}
        # Compare actual original IFC relations in addition to the linked disk
        # hash. In-memory group edits and the on-disk IFC can differ.
        live = plain(identity.get("authored_groups", ()))
        if len(authored) != len(live) or authored != {group["id"]: group for group in live}:
            raise _ChangedIfcSource("live_authored_groups_do_not_match_pinned_ifc")
        receipt["ifc_selected_body"] = metric_source.verify_capture_body(
            observation.capture, tuple(authored.values()), current.selected_body)
        receipt["pinned_ifc"] = source
        return observation

    owner = BonsaiConfirmedScopeOwner(capture_current=observe, session=provider.session, analysis_source=metric_source)
    return _ReadyOwner(owner, receipt)


class _ReadyOwner:
    """Reject a completely unqualified Body roster before fact construction or cache."""

    def __init__(self, owner, source_receipt):
        """Retain the authoritative owner for its current validation and preparation."""
        self.owner = owner
        self.source_receipt = source_receipt

    def revalidate_current_scope(self):
        """Keep a genuinely empty scope distinct from a fully unresolved Body scope."""
        scope = self.owner.revalidate_current_scope()
        if not scope.admitted_group_ids and any(item.status == "unresolved" for item in scope.group_admissions):
            raise CurrentIfcUnavailable("original_group_body_admission_unavailable")
        return scope

    def prepare_local_trend_inputs(self, scope, *, trend_cache_directory=None):
        """Pass the exact independently revalidated scope to the accepted owner."""
        preparation = {} if trend_cache_directory is None else {"trend_cache_directory": trend_cache_directory}
        inputs = self.owner.prepare_local_trend_inputs(scope, **preparation)
        return replace(inputs, source_identity={**inputs.source_identity, **self.source_receipt})


def _unavailable(scene_id, source, reason):
    """Report current refusal without producing a raw publication or view."""
    return {"scene_id": scene_id, "source": source, "manifest_sha256": None, "raw_output": None,
            "contract": None, "cache_hit": False, "status": {"freshness": "unavailable",
            "recompute_required": True, "reasons": [{"reason": reason}], "affected_targets": [scene_id]}}


def _invalidate_changed_source(session, token, state):
    """Persist the reducer's existing observed-input invalidation using exact-prior CAS."""
    if state is not None and state.get("current_version_id") is not None and not state["invalidated"]:
        state = _session({"events": [*plain(state["events"]), {
            "action": {"kind": "input_invalidated", "candidate_version_id": state["current_version_id"]},
            "status": "observed", "reason": "current_input_changed"}]})
    session.commit(token, state, accepted=False)


def run_current_ifc(*, scene_id, output, source=PINNED_SOURCE, provider=None, cache_path=None,
                    require_raw_cache_hit=False, compact_storage_root=None, use_raw_cache=True,
                    trend_cache_directory=INHERIT_TREND_CACHE):
    """Run only within a guarded current Bonsai transaction, publishing an immutable bundle."""
    if not isinstance(scene_id, str) or not scene_id.strip():
        raise ValueError("scene_id must explicitly identify the layout_scene")
    if provider is not None and not isinstance(provider, CurrentBonsaiIfcProvider):
        raise TypeError("saved-only scopes and historical transports cannot supply the live provider")
    if cache_path is not None and (compact_storage_root is not None or not use_raw_cache):
        raise ValueError("legacy cache path is incompatible with compact storage or uncached execution")
    if compact_storage_root is not None:
        destination = _absolute(output)
        if _absolute(compact_storage_root) not in (destination, destination.parent):
            raise ValueError("compact local trend storage must be the output directory or its parent")
        if (trend_cache_directory is INHERIT_TREND_CACHE
                and _absolute(compact_storage_root) == destination):
            # Own-root publication admits only its compact cache pointer and object
            # pool before the manifest; a Trend subdirectory would break that contract.
            trend_cache_directory = None
    if cache_path is not None:
        cache = Path(cache_path).resolve()
        if (cache.suffix.lower() != ".json" or cache == PINNED_SOURCE.resolve()
                or (cache.exists() and cache.samefile(PINNED_SOURCE))):
            raise ValueError("the cache must be a JSON file separate from the pinned IFC")
    if Path(output).exists():
        raise FileExistsError(output)
    try:
        native, identity = _open_pinned_ifc(source)
    except ifc_bonsai.IfcDependencyUnavailable:
        return _unavailable(scene_id, _source_pin(source), "pinned_ifc_reader_unavailable")
    if provider is None:
        return _unavailable(scene_id, identity, "current_bonsai_scope_provider_unavailable")
    try:
        # The host guard keeps capture/configuration and publication in the actual
        # application transaction. The runner cannot reconstruct it from receipts.
        with provider.transaction():
            token, _, state = provider.session.snapshot()
            owner = _current_owner(provider, native, identity)
            receipt_store = (LocalTrendReceiptStore(LocalTrendObjectStore(compact_storage_root))
                             if compact_storage_root is not None and use_raw_cache else None)
            try:
                result = run_group_local_trend_package(scene_id=scene_id, current_owner=owner,
                    trend_cache_directory=trend_cache_directory if use_raw_cache else None,
                    cache_path=cache_path, require_raw_cache_hit=require_raw_cache_hit, receipt_store=receipt_store)
            except _ChangedIfcSource:
                # A verified different live link cannot reuse the previous
                # consent after the original source is restored.
                _invalidate_changed_source(provider.session, token, state)
                raise
            if result["raw_output"] is None:
                return _unavailable(scene_id, identity, result["status"]["reasons"][0]["reason"])
            pin = save_local_trend(output, result, scene_id=scene_id, source=identity, origin=SOURCE_IFC,
                                   storage_root=compact_storage_root)
    except (ConfirmedScopeError, CurrentIfcUnavailable) as error:
        return _unavailable(scene_id, identity, str(error))
    return {**result, "scene_id": scene_id, "source": identity, "manifest_sha256": pin}


def main(argv=None):
    """Verify the pinned source and explicitly report missing headless authority."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--scene-id", required=True)
    parser.add_argument("--source", type=Path, default=PINNED_SOURCE)
    args = parser.parse_args(argv)
    result = run_current_ifc(scene_id=args.scene_id, output=args.output, source=args.source)
    print(json_bytes({key: result[key] for key in ("scene_id", "source", "status", "manifest_sha256")}).decode(), end="")
    return 2 if result["raw_output"] is None else 0


if __name__ == "__main__":
    raise SystemExit(main())
