"""Read published fields directly from small spatial and furniture evidence packages."""

import pytest

from ..adapters.free_space_evidence_package import run_free_space_package
from ..features import group_local_trend_evidence_package as local
from ..features.evidence_field_reader import read_evidence_field
from ..features.field_core import (
    EvidencePackageChannelReference, EvidencePackageResolvedDependency, FieldResultStatus as Status,
)
from ..features.group_trend_alignment_evidence_package import run_group_trend_alignment_package
from ..features.isovist_evidence_package import evaluate_isovist_evidence_package
from ..features.isovist_inputs import IsovistCell
from ..features.isovist_scene import IsovistScene
from ..features.isovist_visibility import Visibility
from .test_analysis_requests import _object, _request, _scene
from .test_group_axis_current_owner import _owner
from .test_group_local_trend_evidence_package import _FixtureOwner
from .test_isovist_evidence_package import _inputs


def _fresh(raw, channel, kind):
    """Require every field entry to address the original raw channel with its full lineage."""
    field = read_evidence_field(raw, channel=channel, target_kind=kind, package_freshness="fresh")
    expected = {row.target["identity"]: row for row in raw.outputs
                if row.channel == channel and row.target["kind"] == kind}
    assert set(field) == set(expected)
    for identity, row in expected.items():
        reading = field[identity]
        assert isinstance(reading, EvidencePackageResolvedDependency)
        assert reading.ref == EvidencePackageChannelReference(raw.package_id, raw.output_identity, identity, channel)
        assert reading.channel == reading.audit_channel == row
        assert reading.channel_status is reading.effective_status is row.status
    return field


def test_free_space_retains_occupied_and_free_cells():
    """A chair occupies the first cell, whose false free-space reading must remain addressable."""
    scene = _scene(_object("chair"))
    raw = run_free_space_package(scene, _request(scene))["raw_output"]
    field = _fresh(raw, "free_space", "free_space_cell")
    observations = [item.channel.observation for item in field.values()]
    by_index = {item["cell_locator"]["cell_index"]: item["value"] for item in observations}
    assert set(by_index) == set(range(16))
    assert by_index[0] is False and all(by_index[index] is True for index in range(1, 16))
    assert all(item.channel.derived_from[0].channel == "physical_occupancy" for item in field.values())
    with pytest.raises(ValueError):
        read_evidence_field(raw, channel="free_space", target_kind="furniture_group", package_freshness="fresh")


def test_isovist_reads_each_target_kind_even_when_caller_ids_coincide():
    """The same named sight channel measures a known cell and an unresolved group separately."""
    inputs = _inputs((IsovistCell("shared", 0, 0, True, "established", 1),), group_ids=("shared",))
    scene = IsovistScene(parts=(), groups={"shared": ("chair",)}, missing={"chair": "missing geometry"},
                         source_scope_identity=inputs.source_scope_identity,
                         world_frame_identity=inputs.world_frame_identity)
    raw = evaluate_isovist_evidence_package(inputs, scene, Visibility(scene))
    cells = _fresh(raw, "direct_sight_coverage", "free_space_cell")
    groups = _fresh(raw, "direct_sight_coverage", "furniture_group")
    assert set(cells).isdisjoint(groups)
    cell, = cells.values()
    group, = groups.values()
    assert cell.channel.target["id"] == group.channel.target["id"] == "shared"
    assert cell.effective_status is Status.COMPUTED and cell.channel.observation["value"] == 1
    assert group.effective_status is Status.PARTIAL
    observation = group.channel.observation
    assert observation["value"] is None and (observation["lower"], observation["upper"]) == (0, 1)


def test_local_trend_keeps_partial_zero_distinct_from_unavailable():
    """Missing Analysis evidence for one table limits the other table's wall and peer reading."""
    owner = _FixtureOwner(local, partial=True)
    raw = local.run_group_local_trend_package(scene_id="room", current_owner=owner)["raw_output"]
    field = _fresh(raw, "combined_A", "furniture_group")
    assert set(field) == {"group_left", "group_right"}
    left, right = field["group_left"], field["group_right"]
    assert left.effective_status is Status.PARTIAL and left.channel.observation == 0.0
    assert right.effective_status is Status.NOT_AVAILABLE and right.channel.observation is None
    assert {ref.target_identity for ref in left.channel.derived_from if ref.channel == "overall_group_axis"} == set(field)


def test_trend_alignment_keeps_axis_descriptors_and_hides_stale_observations():
    """Ordinary group axes carry directions while singleton layout axes remain undefined."""
    raw = run_group_trend_alignment_package(current_owner=_owner(right_angle=30))["raw_output"]
    axes = _fresh(raw, "overall_group_axis", "furniture_group")
    layout = _fresh(raw, "layout_axis", "furniture_group")
    assert {key: item.channel.observation["descriptor"]["angle"] for key, item in axes.items()} == pytest.approx(
        {"group_left": 90, "group_right": 120})
    assert set(axes) == set(layout)
    assert all(item.channel.observation["descriptor"]["angle"] is None for item in layout.values())

    # Freshness changes only the exposed readings, preserving address and audit lineage.
    stale = read_evidence_field(raw, channel="overall_group_axis", target_kind="furniture_group",
                                package_freshness="stale")
    assert set(stale) == set(axes)
    for key, item in stale.items():
        assert item.ref == axes[key].ref and item.channel_status is Status.COMPUTED
        assert item.effective_status is Status.NOT_AVAILABLE and item.channel is None
        assert item.audit_channel.observation is None
        assert item.audit_channel.derived_from == axes[key].channel.derived_from
    with pytest.raises(ValueError):
        read_evidence_field(raw, channel="member_axis", target_kind="furniture_group", package_freshness="fresh")
