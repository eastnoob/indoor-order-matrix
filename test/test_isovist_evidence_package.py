"""Check model-neutral isovist publication and preservation of unresolved evidence."""

from dataclasses import replace

import numpy as np
import pytest
from shapely.geometry import box

from ..features.analysis_requests import GridSampling
from ..features.field_core import (
    EvidenceChannelRecord,
    EvidenceChannelReference,
    EvidenceOutputChannel,
    EvidenceOutputScale,
    EvidencePackageOutput,
    FieldQuery,
    FieldResultEnvelope,
    FieldResultStatus,
    build_field_result_cache_identity,
)
from ..features.free_space_evidence_package import (
    OUTPUT_CHANNEL as FREE_SPACE_CHANNEL,
    OUTPUT_FUNCTION_ID as FREE_SPACE_FUNCTION,
    OUTPUT_FUNCTION_VERSION as FREE_SPACE_VERSION,
    PACKAGE_ID as FREE_SPACE_PACKAGE,
    SOURCE_CHANNEL as FREE_SPACE_SOURCE_CHANNEL,
)
from ..features.isovist_evidence_package import (
    OUTPUT_CHANNEL,
    SOURCE_CHANNEL,
    build_isovist_evidence_package,
    evaluate_isovist_evidence_package,
)
from ..features.isovist_inputs import IsovistCell, build_isovist_inputs
from ..features.isovist_scene import IsovistScene, Part, SceneCoverageDeclaration
from ..features.isovist_visibility import Visibility
from ..features.scene_contract import AnalysisPlane


def _inputs(cells, *, group_ids=(), floor_offset_m=0, result_ref=None):
    """Build exact plane-local observer samples with caller-owned neutral identities."""
    plane = AnalysisPlane("test-plane", (4, -2, 7), ((0, 1, 0), (-1, 0, 0), (0, 0, 1)))
    sampling = GridSampling((0, 0), 1, 1, len(cells))
    return build_isovist_inputs(
        cells=cells,
        sampling=sampling,
        domain=box(0, 0, len(cells), 1),
        plane=plane,
        group_ids=group_ids,
        floor_offset_m=floor_offset_m,
        scope_fingerprint="caller-supplied-scope",
        result_ref=result_ref,
        source_scope_identity="model-source:synthetic",
        world_frame_identity="world-frame:synthetic",
    )


def _upstream_free_space_output(inputs):
    """Construct a small typed free-space publication using arbitrary model identities."""
    result_ref = dict(inputs.result_ref)
    target = {"kind": "free_space_scope", "id": "source-scope", "identity": "source-scope"}
    query = FieldQuery(domain_id="source-scope", frame="world", plane=inputs.plane)
    declarations = ({"channel": FREE_SPACE_SOURCE_CHANNEL, "polarity": "descriptive"},)
    identity = build_field_result_cache_identity(
        target=target,
        query=query,
        channel_declarations=declarations,
        input_fingerprint="input-fingerprint",
        source_fingerprint="source-fingerprint",
        recipe_fingerprint="recipe-fingerprint",
        algorithm_version="free-space-test/1",
        schema_version="free-space-test/1",
    )
    source = FieldResultEnvelope(
        target=target,
        query=query,
        raw_status=FieldResultStatus.COMPUTED,
        channel_set=(FREE_SPACE_SOURCE_CHANNEL,),
        value={"channels": (EvidenceChannelRecord(
            channel=FREE_SPACE_SOURCE_CHANNEL,
            required=True,
            polarity="descriptive",
            observation={"fixture": "model-neutral"},
            provenance={"inherits_top_level": True},
        ),)},
        provenance={"algorithm_version": "free-space-test/1", "schema_version": "free-space-test/1"},
        cache_identity=identity,
    )
    reference = EvidenceChannelReference.from_envelope(source, FREE_SPACE_SOURCE_CHANNEL)
    scale = EvidenceOutputScale("Boolean free-space eligibility.", units="boolean")
    outputs = tuple(EvidenceOutputChannel(
        target={"kind": "free_space_cell", "id": cell.target_id, "identity": cell.target_id},
        channel=FREE_SPACE_CHANNEL,
        observation={
            "value": cell.value,
            "raw_status": cell.raw_status,
            "cell_locator": {"result_ref": result_ref, "row": cell.row, "column": cell.column,
                             "cell_index": cell.row * inputs.sampling.n_cols + cell.column},
        },
        status={"outside": FieldResultStatus.OUTSIDE, "unknown": FieldResultStatus.PARTIAL,
                "conditional": FieldResultStatus.PARTIAL}.get(cell.raw_status, FieldResultStatus.COMPUTED),
        explanation=cell.explanation or ("" if cell.raw_status == "established" else cell.raw_status),
        scale=scale,
        derived_from=(reference,),
    ) for cell in inputs.cells)
    return EvidencePackageOutput(
        package_id=FREE_SPACE_PACKAGE,
        output_function=FREE_SPACE_FUNCTION,
        output_function_version=FREE_SPACE_VERSION,
        source_envelopes=(source,),
        outputs=outputs,
    )


def test_package_keeps_arbitrary_ids_model_neutral_lineage_and_unknown_geometry():
    """Equal cell and group IDs remain distinct while uncertain targets retain bounds."""
    target_id = "same caller ID / with punctuation"
    inputs = _inputs(
        (IsovistCell(target_id, 0, 0, True, "established", 1),),
        group_ids=(target_id,),
    )
    scene = IsovistScene(
        parts=(),
        groups={target_id: ("unresolved-source",)},
        missing={"unresolved-source": "geometry extraction unavailable"},
        source_scope_identity=inputs.source_scope_identity,
        world_frame_identity=inputs.world_frame_identity,
    )

    output = evaluate_isovist_evidence_package(inputs, scene, Visibility(scene))

    by_kind = {item.target["kind"]: item for item in output.outputs}
    free_cell = by_kind["free_space_cell"]
    group = by_kind["furniture_group"]
    assert free_cell.target["id"] == group.target["id"] == target_id
    assert free_cell.target["identity"] != group.target["identity"]
    assert free_cell.observation["value"] == pytest.approx(1)
    assert free_cell.status is FieldResultStatus.COMPUTED
    assert group.status is FieldResultStatus.PARTIAL
    assert group.observation["value"] is None
    assert group.observation["lower"] == 0
    assert group.observation["upper"] == 1
    assert output.dependencies == ()
    assert all(item.derived_from[0].channel == SOURCE_CHANNEL for item in output.outputs)
    relations = output.source_envelopes[0].value["channels"][0].observation
    assert relations["scene"]["missing"] == {"unresolved-source": "geometry extraction unavailable"}
    unknown, = [item for item in relations["relations"]["records"] if item["status"] == "unknown"]
    assert unknown["affecting_sources"] == ("unresolved-source",)
    assert unknown["missing_members"] == relations["scene"]["missing"]


def test_unread_member_without_a_ledger_cannot_create_a_clear_corridor():
    """A referenced but absent physical member can affect unrelated sight lines too."""
    inputs = _inputs((IsovistCell("a", 0, 0, True, "established", 1),
                      IsovistCell("b", 0, 1, True, "established", 1)), group_ids=("g",))
    scene = IsovistScene((), {"g": ("omitted-member",)},
                         source_scope_identity=inputs.source_scope_identity,
                         world_frame_identity=inputs.world_frame_identity,
                         coverage=SceneCoverageDeclaration(((-10.,)*3, (10.,)*3),
                                                           "complete inventory", ("test:source",)))
    output = evaluate_isovist_evidence_package(inputs, scene, Visibility(scene))
    assert "omitted-member" in output.source_envelopes[0].source_ids
    records = output.source_envelopes[0].value["channels"][0].observation["relations"]
    pair = records["records"][records["pair_rows"][0][1]]
    assert pair["status"] == "unknown"
    assert pair["affecting_sources"] == ("omitted-member",)


def test_package_preserves_occupied_unknown_conditional_and_unlocated_states():
    """Eligibility, conditional evidence and missing eye positions never become zero scores."""
    cells = (
        IsovistCell("free", 0, 0, True, "established", 1),
        IsovistCell("occupied", 0, 1, False, "established", 1, source_ids=("source-A",)),
        IsovistCell("uncertain", 0, 2, None, "unknown", 1, "occupancy unresolved"),
        IsovistCell("conditional", 0, 3, True, "conditional", 1, "substitute evidence"),
    )
    inputs = _inputs(cells)
    scene = IsovistScene(
        (), {},
        source_scope_identity=inputs.source_scope_identity,
        world_frame_identity=inputs.world_frame_identity,
    )
    output = evaluate_isovist_evidence_package(inputs, scene, Visibility(scene))
    records = {item.target["id"]: item for item in output.outputs}
    assert records["occupied"].status is FieldResultStatus.NOT_EVALUATED
    assert records["occupied"].observation["value"] is None
    assert records["uncertain"].status is FieldResultStatus.AMBIGUOUS
    assert records["uncertain"].observation["value"] is None
    assert records["conditional"].status is FieldResultStatus.PARTIAL
    assert records["conditional"].observation["conditions"] == ("substitute evidence",)

    unlocated = _inputs((IsovistCell("unlocated", 0, 0, True, "established", 1),),
                        floor_offset_m=None)
    unlocated_scene = IsovistScene(
        (), {},
        source_scope_identity=unlocated.source_scope_identity,
        world_frame_identity=unlocated.world_frame_identity,
    )
    unlocated_output = evaluate_isovist_evidence_package(
        unlocated, unlocated_scene, Visibility(unlocated_scene)
    )
    unlocated_record = unlocated_output.outputs[0]
    assert unlocated_record.status is FieldResultStatus.PARTIAL
    assert unlocated_record.observation["lower"] == 0
    assert unlocated_record.observation["upper"] == 1
    relation = unlocated_output.source_envelopes[0].value["channels"][0].observation["relations"]["records"][0]
    assert relation == {"status": "unknown", "reason": "floor_elevation_unknown"}


def test_package_binds_optional_upstream_free_space_without_inventing_dependency():
    """A declared upstream cell is checked exactly; absent input creates no fake edge."""
    result_ref = {"kind": "analysis_run", "result_id": "run-X", "digest": "digest-X"}
    inputs = _inputs(
        (IsovistCell("cell-X", 0, 0, True, "established", 1),),
        result_ref=result_ref,
    )
    scene = IsovistScene(
        (), {},
        source_scope_identity=inputs.source_scope_identity,
        world_frame_identity=inputs.world_frame_identity,
    )
    unbound = evaluate_isovist_evidence_package(inputs, scene, Visibility(scene))
    source = unbound.source_envelopes[0].value["channels"][0].observation
    assert unbound.dependencies == ()
    assert source["upstream_dependency"] == {"state": "not_declared"}

    upstream = _upstream_free_space_output(inputs)
    bound = evaluate_isovist_evidence_package(
        inputs, scene, Visibility(scene), free_space_output=upstream,
    )
    assert len(bound.dependencies) == 1
    assert bound.dependencies[0].package_id == FREE_SPACE_PACKAGE
    assert bound.dependencies[0].package_freshness == "fresh"
    assert len(bound.dependencies[0].channels) == 1
    summary = bound.source_envelopes[0].value["channels"][0].observation["upstream_dependency"]
    assert summary["state"] == "bound"
    assert summary["channels"][0]["target_identity"] == "cell-X"

    mismatched = _inputs(
        (IsovistCell("cell-X", 0, 0, False, "established", 1),),
        result_ref=result_ref,
    )
    with pytest.raises(ValueError, match="does not match"):
        evaluate_isovist_evidence_package(
            mismatched, scene, Visibility(scene), free_space_output=upstream,
        )


@pytest.mark.parametrize("change,expected", [
    ("unchanged", "fresh"), ("stale", "stale"), ("unavailable", "unavailable"),
    ("absent", "unavailable"), ("missing_cell", "unavailable"),
    ("publication", "stale"), ("value", "stale"), ("locator", "stale"),
    ("cell_index", "stale"), ("incomplete_locator", "unavailable"),
    ("status", "stale"), ("missing_observation", "unavailable"),
])
def test_template_checks_current_dependency_for_all_targets(change, expected):
    """A retained fresh relation cannot certify a later publication or missing cell."""
    inputs = _inputs((IsovistCell("a", 0, 0, True, "established", 1),
                      IsovistCell("b", 0, 1, False, "established", 1)),
                     group_ids=("g",), result_ref={"result_id": "free"})
    scene = IsovistScene((), {"g": ()}, source_scope_identity=inputs.source_scope_identity,
                         world_frame_identity=inputs.world_frame_identity)
    upstream = _upstream_free_space_output(inputs)
    retained = evaluate_isovist_evidence_package(inputs, scene, Visibility(scene), free_space_output=upstream)
    declared, = retained.dependencies
    current = replace(declared, source_output=upstream)
    if change in {"stale", "unavailable"}:
        current = replace(declared, package_freshness=change,
                          source_output=upstream if change == "stale" else None)
    elif change == "missing_cell":
        current = replace(current, channels=current.channels[:1])
    elif change == "publication":
        different = replace(upstream, output_function_version="replacement")
        identity = different.output_identity
        current = replace(declared, source_output=different, output_identity=identity,
                          channels=tuple(replace(ref, output_identity=identity) for ref in declared.channels))
    elif change in {"value", "locator", "cell_index", "incomplete_locator", "status", "missing_observation"}:
        # A computation identity excludes readings. Even changing only the occupied
        # cell affects the domain used for every other target's denominator.
        free, occupied = upstream.outputs
        data = occupied.observation
        if change == "value":
            occupied = replace(occupied, observation={**data, "value": True})
        elif change in {"locator", "cell_index", "incomplete_locator"}:
            locator = dict(data["cell_locator"])
            if change == "incomplete_locator":
                locator.pop("column")
            else:
                locator["row" if change == "locator" else "cell_index"] = 2
            occupied = replace(occupied, observation={**data, "cell_locator": locator})
        elif change == "status":
            occupied = replace(occupied, status=FieldResultStatus.INVALID, explanation="invalid cell")
        else:
            occupied = replace(occupied, observation=None)
        current = replace(current, source_output=replace(upstream, outputs=(free, occupied)))
    replay = build_isovist_evidence_package().evaluate(
        retained.source_envelopes, dependencies=() if change == "absent" else (current,))
    if expected == "fresh":
        assert replay == retained
        assert any(item.status is FieldResultStatus.COMPUTED for item in replay.outputs)
    else:
        assert len(replay.outputs) == 3
        for item in replay.outputs:
            assert item.status is FieldResultStatus.NOT_AVAILABLE
            assert item.observation is None
            assert expected in item.explanation
            assert item.provenance["upstream_freshness"] == expected


def test_clear_miss_needs_an_explicit_coverage_declaration():
    """A complete geometric miss is unknown until its scene query domain is certified."""
    inputs = _inputs((
        IsovistCell("left", 0, 0, True, "established", 1),
        IsovistCell("right", 0, 1, True, "established", 1),
    ))
    unverified = IsovistScene(
        (), {},
        source_scope_identity=inputs.source_scope_identity,
        world_frame_identity=inputs.world_frame_identity,
    )
    unknown = evaluate_isovist_evidence_package(inputs, unverified, Visibility(unverified))
    unknown_records = unknown.source_envelopes[0].value["channels"][0].observation["relations"]["records"]
    assert any(item["reason"] == "scene_coverage_unproven" for item in unknown_records)
    assert all(item.status is FieldResultStatus.PARTIAL for item in unknown.outputs)
    # Each cell contributes one self relation that is known visible; only the
    # cross-cell relation remains unresolved, so the lower bound is one half.
    assert all(item.observation["lower"] == pytest.approx(.5)
               and item.observation["upper"] == pytest.approx(1) for item in unknown.outputs)

    certified = IsovistScene(
        (), {},
        source_scope_identity=inputs.source_scope_identity,
        world_frame_identity=inputs.world_frame_identity,
        coverage=SceneCoverageDeclaration(
            bounds=((-2, -4, 0), (6, 2, 10)),
            completeness_basis="synthetic exhaustive source inventory",
            evidence_refs=("synthetic-scene-inventory",),
        ),
    )
    visible = evaluate_isovist_evidence_package(inputs, certified, Visibility(certified))
    assert all(item.status is FieldResultStatus.COMPUTED for item in visible.outputs)
    assert all(item.observation["value"] == pytest.approx(1) for item in visible.outputs)
    record = visible.source_envelopes[0].value["channels"][0].observation
    assert record["scene"]["coverage"]["evidence_refs"] == ("synthetic-scene-inventory",)


def test_package_rejects_cross_scope_or_world_frame_scene_pairing():
    """Matching cell and group IDs cannot combine geometry from another scope or frame."""
    inputs = _inputs((IsovistCell("cell-X", 0, 0, True, "established", 1),))
    wrong_scope = IsovistScene(
        (), {},
        source_scope_identity="different-model-scope",
        world_frame_identity=inputs.world_frame_identity,
    )
    with pytest.raises(ValueError, match="different source-scope"):
        evaluate_isovist_evidence_package(inputs, wrong_scope, Visibility(wrong_scope))
    wrong_frame = IsovistScene(
        (), {},
        source_scope_identity=inputs.source_scope_identity,
        world_frame_identity="different-world-frame",
    )
    with pytest.raises(ValueError, match="different world-frame"):
        evaluate_isovist_evidence_package(inputs, wrong_frame, Visibility(wrong_frame))


def test_package_preserves_group_ray_failure_sources_from_a_neutral_scene():
    """The serialized target relation retains local uncertainty causes and source refs."""
    plane = AnalysisPlane(
        "neutral-world",
        (0., 0., 0.),
        ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.)),
    )
    inputs = build_isovist_inputs(
        cells=(IsovistCell("observer-cell", 0, 0, True, "established", 1.),),
        sampling=GridSampling((0, 0), 1, 1, 1),
        domain=box(0, 0, 1, 1),
        plane=plane,
        group_ids=("target-group",),
        floor_offset_m=0.,
        source_scope_identity="scope:neutral",
        world_frame_identity="frame:neutral",
    )
    blocker_triangles = np.array([
        [[2., -1., 0.], [2., 2., 0.], [2., 2., 3.]],
        [[2., -1., 0.], [2., 2., 3.], [2., -1., 3.]],
    ])
    target_triangles = blocker_triangles + [2., 0., 0.]
    scene = IsovistScene(
        parts=(
            Part("source-uncertain", "surface-1", blocker_triangles, "unknown", reason="material conflict"),
            Part("source-target", "surface-2", target_triangles, "opaque"),
        ),
        groups={"target-group": ("source-target",)},
        source_scope_identity=inputs.source_scope_identity,
        world_frame_identity=inputs.world_frame_identity,
        coverage=SceneCoverageDeclaration(
            bounds=((-1., -2., 0.), (5., 3., 4.)),
            completeness_basis="neutral test scene lists every target and blocker surface",
            evidence_refs=("inventory:neutral-test",),
        ),
    )

    output = evaluate_isovist_evidence_package(inputs, scene, Visibility(scene), samples_per_group=1)

    channel = output.source_envelopes[0].value["channels"][0].observation
    group_record = next(
        record for record in channel["relations"]["records"] if record.get("unknown_samples")
    )
    assert group_record["reasons"] == ("unknown_optics",)
    assert group_record["affecting_sources"] == ("source-uncertain",)
    assert group_record["unknown_samples"][0]["target"]["source_id"] == "source-target"


def test_published_field_values_are_invariant_to_common_rigid_world_transform():
    """Moving the complete scene and observer plane preserves every reported measure."""
    plane = AnalysisPlane(
        "neutral-world",
        (0., 0., 0.),
        ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.)),
    )
    inputs = build_isovist_inputs(
        cells=(
            IsovistCell("cell-left", 0, 0, True, "established", 1.),
            IsovistCell("cell-right", 0, 1, True, "established", 1.),
        ),
        sampling=GridSampling((0, 0), 1, 1, 2),
        domain=box(0, 0, 2, 1),
        plane=plane,
        group_ids=("target-group",),
        floor_offset_m=0.,
        source_scope_identity="scope:neutral",
        world_frame_identity="frame:original",
    )
    blocker = Part(
        "source-blocker",
        "surface-blocker",
        np.array([
            [[1., -2., 0.], [1., 3., 0.], [1., 3., 3.]],
            [[1., -2., 0.], [1., 3., 3.], [1., -2., 3.]],
        ]),
        "opaque",
    )
    target = Part(
        "source-target",
        "surface-target",
        np.array([
            [[4., -2., 0.], [4., 3., 0.], [4., 3., 3.]],
            [[4., -2., 0.], [4., 3., 3.], [4., -2., 3.]],
        ]),
        "opaque",
    )
    bounds = ((-1., -3., 0.), (5., 4., 4.))
    scene = IsovistScene(
        parts=(blocker, target),
        groups={"target-group": ("source-target",)},
        source_scope_identity=inputs.source_scope_identity,
        world_frame_identity=inputs.world_frame_identity,
        coverage=SceneCoverageDeclaration(
            bounds=bounds,
            completeness_basis="neutral test scene lists every target and blocker surface",
            evidence_refs=("inventory:neutral-test",),
        ),
    )
    original = evaluate_isovist_evidence_package(
        inputs, scene, Visibility(scene), samples_per_group=1,
    )

    ax, ay, az = np.deg2rad((29., 37., 19.))
    rotate_x = np.array([
        [1., 0., 0.],
        [0., np.cos(ax), -np.sin(ax)],
        [0., np.sin(ax), np.cos(ax)],
    ])
    rotate_y = np.array([
        [np.cos(ay), 0., np.sin(ay)],
        [0., 1., 0.],
        [-np.sin(ay), 0., np.cos(ay)],
    ])
    rotate_z = np.array([
        [np.cos(az), -np.sin(az), 0.],
        [np.sin(az), np.cos(az), 0.],
        [0., 0., 1.],
    ])
    rotation = rotate_z @ rotate_y @ rotate_x
    translation = np.array([12., -8., 4.])
    transformed_plane = AnalysisPlane(
        plane.name,
        tuple(rotation @ np.asarray(plane.origin) + translation),
        tuple(tuple(rotation @ np.asarray(axis)) for axis in plane.basis),
        identity=plane.identity,
    )
    transformed_cells = tuple(
        replace(
            cell,
            pieces=tuple(replace(
                piece,
                eye_xyz=tuple(rotation @ np.asarray(piece.eye_xyz) + translation),
            ) for piece in cell.pieces),
        )
        for cell in inputs.cells
    )
    transformed_inputs = replace(
        inputs,
        cells=transformed_cells,
        plane=transformed_plane,
        world_frame_identity="frame:transformed",
    )
    transformed_parts = tuple(replace(
        part,
        triangles=part.triangles @ rotation.T + translation,
    ) for part in scene.parts)
    corners = np.array([
        [x, y, z]
        for x in (bounds[0][0], bounds[1][0])
        for y in (bounds[0][1], bounds[1][1])
        for z in (bounds[0][2], bounds[1][2])
    ])
    transformed_corners = corners @ rotation.T + translation
    transformed_coverage = SceneCoverageDeclaration(
        bounds=(tuple(transformed_corners.min(axis=0)), tuple(transformed_corners.max(axis=0))),
        completeness_basis="same exhaustive inventory under a common rigid transform",
        evidence_refs=("inventory:neutral-test",),
    )
    transformed_scene = replace(
        scene,
        parts=transformed_parts,
        coverage=transformed_coverage,
        world_frame_identity=transformed_inputs.world_frame_identity,
    )
    transformed = evaluate_isovist_evidence_package(
        transformed_inputs, transformed_scene, Visibility(transformed_scene), samples_per_group=1,
    )

    def readings(output):
        """Compare the numeric and status contract while ignoring coordinate-bound provenance."""
        return tuple(
            (
                item.target["kind"],
                item.target["id"],
                item.status,
                tuple((key, item.observation.get(key)) for key in ("A", "V", "U", "lower", "upper", "value")),
            )
            for item in output.outputs
        )

    assert readings(transformed) == readings(original), repr(
        transformed.source_envelopes[0].value["channels"][0].observation["relations"]["records"]
    )
