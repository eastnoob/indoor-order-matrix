"""Read target-indexed distance fields from their exact raw and processed publications."""

from dataclasses import replace

import pytest

from features.evidence_field_reader import read_evidence_field
from features.field_core import FieldResultStatus, read_evidence_package_channel
from .test_group_distance_processing import _process, _raw


def test_mean_field_preserves_the_original_reading_and_all_incident_pairs():
    """Changing targets uses the original immutable readings, with no new processing step."""
    raw = _raw((0, 0), (3, 0), (0, 4))
    processed = _process(raw)
    field = read_evidence_field(raw, processed_output=processed, channel="mean_euclidean_distance_m",
                                target_kind="furniture_group", package_freshness="fresh")
    assert {key: value.channel.observation for key, value in field.items()} == {"a": 3.5, "b": 4, "c": 4.5}
    for key in ("a", "c", "b", "a"):
        item = field[key]
        assert item.channel is read_evidence_package_channel(raw, item.ref, processed_output=processed)
        peers = [read_evidence_package_channel(raw, ref) for ref in item.channel.derived_from]
        assert len(peers) == 2 and all(key in pair.observation["group_ids"] for pair in peers)
    with pytest.raises(TypeError):
        field["b"] = field["c"]


@pytest.mark.parametrize("freshness", ["stale", "unavailable"])
def test_no_usable_observations_from_an_outdated_field(freshness):
    """Stale results remain auditable without publishing the stored values as current."""
    raw = _raw((0, 0), (3, 0))
    field = read_evidence_field(raw, processed_output=_process(raw), channel="mean_euclidean_distance_m",
                                target_kind="furniture_group", package_freshness=freshness)
    assert len(field) == 2
    assert all(item.effective_status is FieldResultStatus.NOT_AVAILABLE and item.channel is None
               and item.audit_channel.observation is None for item in field.values())


def test_mismatched_or_unpublished_fields_never_fall_back_to_raw():
    """A matching computation ID cannot bind another raw value to the stored field."""
    raw = _raw((0, 0), (3, 0))
    processed = _process(raw)
    row, = raw.outputs
    changed = replace(raw, outputs=(replace(row, observation={**row.observation, "value": 12}),))
    assert changed.output_identity == raw.output_identity
    args = dict(channel="mean_euclidean_distance_m", target_kind="furniture_group", package_freshness="fresh")
    with pytest.raises(ValueError, match="exact raw"):
        read_evidence_field(changed, processed_output=processed, **args)
    with pytest.raises(ValueError):
        read_evidence_field(raw, **args)
    with pytest.raises(ValueError):
        read_evidence_field(raw, processed_output=_process(raw, "stale"), **args)
    with pytest.raises(ValueError):
        read_evidence_field(raw, processed_output=processed, **{**args, "target_kind": "furniture_group_pair"})
