"""Check the two whole-scene fields through the ordinary axis package."""

from dataclasses import replace

import pytest

from ..features import group_axis_potential_field as axis
from ..features.field_core import FieldResultStatus as Status
from ..features.group_field_hierarchy_processing import build_group_field_hierarchy_processor
from ..features.current_scope_entry import current_trend_sources
from .test_group_axis_current_owner import _owner


def _sources(*angles, strengths=None):
    """Keep real group identities and plane facts while controlling the axes."""
    owner = _owner(third=len(angles) == 3)
    originals = current_trend_sources(owner.revalidate_current_scope())
    sources = []
    for i, angle in enumerate(angles):
        source = originals[i]
        records = []
        for record in source.value["channels"]:
            if record.channel == "overall_group_axis":
                descriptor = dict(record.observation["descriptor"], angle=angle,
                                  strength=strengths[i] if strengths else 1.0, period_degrees=180,
                                  direction_status="computed" if angle is not None else "undefined")
                record = replace(record, observation={**record.observation, "descriptor": descriptor})
            records.append(record)
        sources.append(replace(source, value={"channels": tuple(records)}))
    return tuple(sources)


def _process(sources, drop=None):
    """Remove a published row only when exercising incomplete evidence."""
    package = axis.build_group_axis_potential_package(
        scene_namespace="fixture", output_processor=build_group_field_hierarchy_processor())
    raw = package.evaluate(sources)
    if drop:
        victim = next(item for item in raw.outputs if drop(item))
        raw = replace(raw, outputs=tuple(item for item in raw.outputs if item is not victim))
    result = package.process_output(raw, package_freshness="fresh")
    assert result.error_code is None, result.explanation
    assert len(result.outputs) == 2 * len(sources)
    records = {(item.target["identity"], item.channel): item for item in result.outputs}
    return [(records[source.target["identity"], "mean_family_alignment"],
             records[source.target["identity"], "effective_family_count"]) for source in sources]


def test_overlapping_families_have_full_lifetimes_and_equal_votes_per_scale():
    """Two equal 45-degree intervals have three then two active families."""
    sources = _sources(0, 45, 90, strengths=(0.1, 0.0, 0.9))
    pairs = _process(sources)
    assert [a.observation for a, _ in pairs] == pytest.approx([5/8, 5/6, 5/8])
    assert [e.observation for _, e in pairs] == [2, 3, 2]
    for source, (alignment, count) in zip(sources, pairs, strict=True):
        assert alignment.target == count.target == source.target
        assert alignment.status is count.status is Status.COMPUTED
        assert sum(r.channel == "axis_field_support" for r in alignment.derived_from) == 3
        assert all(r.channel != "axis_field_support" for r in count.derived_from)
    rotated = _process(_sources(130, 175, 40)[::-1])
    assert [(a.observation, e.observation) for a, e in pairs] == [
        (a.observation, e.observation) for a, e in reversed(rotated)]


@pytest.mark.parametrize("angles,alignment,count", [
    ((10,), 1, 1),
    ((0, 0, 90), 0.5, 1),
    ((175, 25), 23/24, 1.8),
])
def test_scale_width_and_singleton_reference(angles, alignment, count):
    """Equal directions share one vote and undirected wrap preserves a 30-degree gap."""
    for a, e in _process(_sources(*angles)):
        assert a.observation == pytest.approx(alignment)
        assert e.observation == pytest.approx(count)


def test_excluded_direction_preserves_target_and_coverage():
    """No usable axis gives no scalar, and partial scope cannot become complete."""
    valid, excluded = _process(_sources(0, None))
    for item in valid:
        assert item.observation == 1 and item.status is Status.PARTIAL
    for item in excluded:
        assert item.status is Status.NOT_AVAILABLE and item.observation is None
        assert "undefined_axis" in item.explanation
    assert all(item.observation is None for pair in _process(_sources(None, None)) for item in pair)


def test_incomplete_alignment_is_local_but_a_missing_family_invalidates_both_fields():
    """A missing angle cell cannot erase the independently known family lifetimes."""
    sources = _sources(0, 30)
    first = sources[0].target["identity"]
    left, right = _process(sources, lambda item: item.channel == "axis_field_support"
                           and item.observation["target_group_id"] == first)
    assert left[0].observation is None and left[0].status is Status.NOT_AVAILABLE
    assert left[1].observation == right[1].observation == pytest.approx(1.8)
    assert right[0].observation == pytest.approx(23/24)
    broken = _process(sources, lambda item: item.channel == "axis_family_definition")
    assert all(item.observation is None for pair in broken for item in pair)
