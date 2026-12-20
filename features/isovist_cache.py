"""Bind current neutral isovist facts to reusable receipts and independently saved evidence."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
import hashlib
from math import fsum, isclose
from pathlib import Path

from . import evidence_package_storage as storage
from . import isovist_evidence_package as publisher
from .field_core import (
    EvidencePackageOutput,
    FieldResultStatus,
    build_evidence_package_contract,
    evaluate_evidence_package_freshness,
    fingerprint_evidence_dependency,
    serialize_evidence_package_output,
)
from .free_space_evidence_package import PACKAGE_ID as FREE_SPACE_PACKAGE
from .isovist_field import calculate_isovist_field, recompute_isovist_field, relation_context


@dataclass(frozen=True, slots=True)
class IsovistPackageRun:
    """Keep cache provenance separate from the immutable evidence publication."""

    raw_output: EvidencePackageOutput
    contract: Mapping
    cache_hit: bool


def _target_identity(kind, target_id):
    """Use the publisher's namespace even when a grid and group share an ID."""
    return publisher._output_target(kind, target_id)["identity"]


def _contract(input_manifest, scene_manifest, recipe, upstream_summary, dependency):
    """Bind the seven shared dependency roles before any visibility queries."""
    targets = [_target_identity("free_space_cell", cell["target_id"]) for cell in input_manifest["cells"]]
    targets.extend(_target_identity("furniture_group", key) for key in input_manifest["group_ids"])
    # Computation identity omits readings. Include the selected upstream evidence
    # so changes to a cell's condition or locator cannot retain a prior receipt.
    addresses = {(ref.target_identity, ref.channel) for ref in dependency.channels}
    selected = tuple(item for item in dependency.source_output.outputs
                     if (item.target["identity"], item.channel) in addresses)
    query = {key: input_manifest[key] for key in (
        "sampling", "floor_offset_m", "eye_height_m", "observation_sampling_mode")}
    actual = {
        "scene": {key: input_manifest.get(key) for key in (
            "scene_id", "scope_fingerprint", "source_scope_identity", "world_frame_identity", "group_ids")},
        "model": scene_manifest,
        "source": {"inputs": input_manifest, "upstream": upstream_summary, "selected": selected},
        "plane": input_manifest["plane"],
        "query": query,
        "recipe": {**recipe, "output_function": publisher.OUTPUT_FUNCTION_ID,
                   "output_function_version": publisher.OUTPUT_FUNCTION_VERSION},
        "channels": (publisher.SOURCE_CHANNEL, publisher.OUTPUT_CHANNEL),
    }
    return build_evidence_package_contract(
        package_id=publisher.PACKAGE_ID, package_schema=publisher.SCHEMA_VERSION,
        producer=publisher.OUTPUT_FUNCTION_ID, target_ids=targets,
        dependencies={key: fingerprint_evidence_dependency(value) for key, value in actual.items()},
        algorithm_version=publisher.ALGORITHM_VERSION, schema_version=publisher.SCHEMA_VERSION,
    )


def _restore_field(entry, inputs, samples_per_group):
    """Verify current row addresses and integrate every stored relation without casting rays."""
    try:
        source, = entry.raw_output.source_envelopes
        channel, = source.value["channels"]
        relations = channel.observation["relations"]
        expected = relation_context(inputs, samples_per_group)
        payload = {name: value for name, value in relations.items()
                   if name not in {"records", "pair_rows", "group_rows"}}
        if fingerprint_evidence_dependency(payload) != fingerprint_evidence_dependency(expected):
            raise ValueError("station or target metadata differs from current inputs")
        return recompute_isovist_field(relations)
    except (AttributeError, IndexError, KeyError, TypeError, ValueError, OverflowError) as error:
        raise ValueError("invalid isovist cache relations") from error


def run_cached_isovist(inputs, scene, visibility, *, free_space, samples_per_group=8,
                       cache_dir=None) -> IsovistPackageRun:
    """Validate the caller's current free-space output on every call, including warm reads."""
    publisher._validate_bundle(inputs, scene, visibility)
    if not isinstance(free_space, EvidencePackageOutput) or free_space.package_id != FREE_SPACE_PACKAGE:
        raise ValueError("expected a current free-space package output")
    dependency, upstream = publisher._upstream_dependency(inputs, free_space, "fresh")
    support = publisher._input_manifest(inputs)
    model = publisher._scene_manifest(scene)
    recipe = publisher._visibility_recipe(visibility, samples_per_group)
    contract = _contract(support, model, recipe, upstream, dependency)
    package = publisher.build_isovist_evidence_package()
    key = contract["package_identity"]
    path = None if cache_dir is None else Path(cache_dir) / package.package_id / f"{key}.json"
    entry = None
    if path is not None and path.exists():
        entry = storage.load_raw_entry(path, cache_key=key, contract=contract, package=package)
        if entry is None:
            raise ValueError("invalid isovist cache receipt")
        field = _restore_field(entry, inputs, samples_per_group)
    else:
        field = calculate_isovist_field(inputs, visibility, samples_per_group=samples_per_group)

    # Rebuild all targets, source metadata and lineage using the current publisher.
    # Comparing the complete result also detects altered summaries under valid JSON seals.
    source = publisher._source_envelope(
        inputs=inputs, input_manifest=support, scene_manifest=model, recipe=recipe,
        field_result=field, upstream_summary=upstream,
    )
    output = package.evaluate((source,), dependencies=(dependency,), package_planes=(inputs.plane,),
                              dependency_graph={package.package_id: (FREE_SPACE_PACKAGE,), FREE_SPACE_PACKAGE: ()})
    if entry is not None:
        digest = serialize_evidence_package_output(output)["payload_fingerprint"]
        if digest != entry.reuse_origin["origin_payload_fingerprint"]:
            raise ValueError("isovist cache differs from its reconstructed evidence")
    elif path is not None:
        storage.save_raw_output(path, cache_key=key, contract=contract, raw_output=output)
    return IsovistPackageRun(output, contract, entry is not None)


def save_isovist_output(path, result: IsovistPackageRun) -> str:
    """Publish bare output atomically and return its byte digest for the external manifest."""
    storage.write_receipt(path, serialize_evidence_package_output(result.raw_output))
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _verify_reading(relations, item):
    """Compute one saved reading directly from observer areas and relation indices."""
    cells, pieces = relations["cells"], relations["pieces"]
    known = fsum(cell["area_m2"] for cell in cells if cell["value"] is True)
    unknown = fsum(cell["area_m2"] for cell in cells
                   if cell["value"] is None and cell["raw_status"] != "outside")
    denominator = None if unknown else known
    key = item.target["id"]
    if item.target["kind"] == "furniture_group":
        column = relations["group_ids"].index(key)
        targets = [(None, 1.0)]
    else:
        # A disconnected cell contributes in proportion to each target fragment's
        # area, independently of the area of the observer looking at it.
        targets = [(i, p["area_m2"]) for i, p in enumerate(pieces) if p["target_id"] == key]
        cell, = (cell for cell in cells if cell["target_id"] == key)
        if cell["value"] is not True:
            # No observer piece is expected for these cells. A false eligibility
            # denotes zero observer weight, never a measured visibility of zero.
            excluded = cell["value"] is False or cell["raw_status"] == "outside"
            status = FieldResultStatus.NOT_EVALUATED if excluded else FieldResultStatus.AMBIGUOUS
            observation = item.observation
            eligibility = observation.get("eligibility") if isinstance(observation, Mapping) else None
            if (targets or item.status is not status or not isinstance(eligibility, Mapping)
                    or "value" not in observation or observation["value"] is not None or not observation.get("reason")
                    or eligibility.get("raw_status") != cell["raw_status"] or "value" not in eligibility
                    or eligibility["value"] is not (False if excluded else None)):
                raise ValueError("saved isovist cell is inconsistent with its observer eligibility")
            return
        if not targets:
            raise ValueError("readback requires a free cell with observer support")
    target_area = fsum(area for _, area in targets)

    def contributions(status):
        """Read the upper triangle symmetrically and each group column exactly once."""
        for i, observer in enumerate(pieces):
            for j, weight in targets:
                if j is None:
                    code = relations["group_rows"][i][column]
                else:
                    code = relations["pair_rows"][min(i, j)][abs(i - j)]
                if relations["records"][code]["status"] == status:
                    yield observer["area_m2"] * (weight / target_area)

    visible, unresolved = (fsum(contributions(status)) for status in ("visible", "unknown"))
    lower = min(1., visible / denominator) if denominator else None
    upper = min(1., (visible + unresolved) / denominator) if denominator else None
    expected = {"A": denominator, "V": visible, "U": unresolved, "lower": lower,
                "upper": upper, "value": None if unresolved else lower}
    if not isinstance(item.observation, Mapping) or not expected.keys() <= item.observation.keys():
        raise ValueError("saved isovist observation is inconsistent with the area schema")
    for name, number in expected.items():
        value = item.observation[name]
        if value is None or number is None:
            valid = value is number
        else:
            valid = type(value) in (int, float) and isclose(value, number, rel_tol=1e-10)
        if not valid:
            raise ValueError(f"saved isovist {name} differs from its sight relations")


def read_saved_isovist(path, *, expected_sha256, cached_contract, current: IsovistPackageRun,
                       cell_id=None, group_id=None) -> EvidencePackageOutput:
    """Read exact selected targets against a separately run current package and verify their areas."""
    # Load the design consumer only for a replay, preserving the standalone feature entry.
    if __package__ == "features":
        from scripts.design.group_level import replay_evidence_package_readback as replay
    else:
        from ..scripts.design.group_level import replay_evidence_package_readback as replay

    targets = (("free_space_cell", cell_id), ("furniture_group", group_id))
    selections = tuple((_target_identity(kind, key), publisher.OUTPUT_CHANNEL)
                       for kind, key in targets if key is not None)
    status = evaluate_evidence_package_freshness(cached_contract=cached_contract,
                                                 current_contract=current.contract)
    # A changed scope cannot attest the old sources. The consumer retains its
    # audit reasons and withholds all observations in that case.
    fresh = status["freshness"] == "fresh"
    output = replay.consume_saved_evidence_package(
        path, expected_sha256=expected_sha256, cached_contract=cached_contract,
        current_contract=current.contract,
        current_source_envelopes=current.raw_output.source_envelopes if fresh else None,
        selections=selections,
        dependency_graph={replay.PACKAGE_ID: (publisher.PACKAGE_ID,),
                          publisher.PACKAGE_ID: (FREE_SPACE_PACKAGE,), FREE_SPACE_PACKAGE: ()},
    )
    if fresh:
        if output.dependencies[0].output_identity != current.raw_output.output_identity:
            raise ValueError("saved isovist identity differs from the current publication")
        relations = output.source_envelopes[0].value["channels"][0].observation["relations"]
        expected = {item.target["identity"]: item for item in current.raw_output.outputs}
        for item in output.outputs:
            original = expected[item.target["identity"]]
            _verify_reading(relations, item)
            # The consumer replaces local lineage with a cross-package reference.
            # All other selected channel facts must match the current publisher.
            if replace(item, derived_from=original.derived_from) != original:
                raise ValueError("saved isovist output differs from current evidence")
    return output
