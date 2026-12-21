"""Check the two whole-scene fields through the ordinary axis package."""

from dataclasses import replace

import pytest

from ..features import group_axis_potential_field as axis
from ..features import group_field_hierarchy as hierarchy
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


def test_unknown_axis_blocks_complete_scene_and_stale_raw_is_not_processed():
    """Missing Trend evidence can affect every family, unlike a known geometric exclusion."""
    sources = _sources(0, 45, strengths=(1, -0.1))
    assert all(item.observation is None for pair in _process(sources) for item in pair)
    package = axis.build_group_axis_potential_package(
        scene_namespace="fixture", output_processor=build_group_field_hierarchy_processor())
    raw = package.evaluate(sources)
    result = package.process_output(raw, package_freshness="stale")
    assert result.error_code == "OUTPUT_SOURCE_NOT_FRESH" and not result.outputs


@pytest.mark.parametrize("descriptor", [
    {}, {"direction_status": "computed", "angle": None, "strength": 1},
    {"direction_status": "not_available", "angle": 30, "strength": 1},
    {"angle": 30, "strength": 1},
])
def test_missing_axis_evidence_is_not_a_confirmed_geometric_exclusion(descriptor):
    """A placeholder descriptor must not make the remaining group look fully aligned."""
    first, second = _sources(0, 30)
    records = tuple(replace(r, observation={**r.observation, "descriptor": descriptor})
                    if r.channel == "overall_group_axis" else r for r in second.value["channels"])
    pairs = _process((first, replace(second, value={"channels": records})))
    assert all(item.observation is None for pair in pairs for item in pair)
    # The missing source itself must not be reported as a known geometric degeneracy.
    assert all(item.explanation == "incomplete_direction_sources" for item in pairs[1])


@pytest.mark.parametrize("empty", [None, {}])
def test_unreadable_cell_keeps_its_address_without_erasing_other_fields(empty):
    """The typed target remains usable for lineage even if the observation is gone."""
    sources = _sources(0, 30)
    package = axis.build_group_axis_potential_package(
        scene_namespace="fixture", output_processor=build_group_field_hierarchy_processor())
    raw = package.evaluate(sources)
    cell = next(r for r in raw.outputs if r.channel == "axis_field_support"
                and not r.observation["self_reference"])
    missing = replace(cell, status=Status.NOT_AVAILABLE, observation=empty, explanation="missing test cell")
    raw = replace(raw, outputs=tuple(missing if row is cell else row for row in raw.outputs))
    result = package.process_output(raw, package_freshness="fresh")
    assert result.error_code is None, result.explanation
    assert len(result.outputs) == 4
    failure, = [item for item in result.outputs if item.observation is None]
    assert failure.channel == "mean_family_alignment"
    assert failure.target["identity"] == cell.observation["target_group_id"]
    assert cell.target["identity"] in {ref.target_identity for ref in failure.derived_from}


@pytest.mark.parametrize("cache_option", ["cache_directory", "temporary_cache_root"])
def test_current_owner_reuses_both_ports_without_rebuilding_hierarchy(tmp_path, monkeypatch, cache_option):
    """Enable the new recipe on a raw hit and then read its saved output exactly."""
    # The shared store and the directory receipt path have independent reuse logic.
    options = {"current_owner": _owner(), "scene_namespace": "fixture", cache_option: tmp_path}
    processor = build_group_field_hierarchy_processor()
    # Seed both old raw and processed receipts under the same namespace and sources.
    with monkeypatch.context() as prior:
        prior.setattr(axis, "OUTPUT_FUNCTION_VERSION", "axis-with-relations-v1")
        prior.setattr(axis, "HIERARCHY_OUTPUT_FUNCTION_VERSION", "axis-with-hierarchy-v2")
        prior.setattr(hierarchy, "OUTPUT_FUNCTION_VERSION", "axis-with-hierarchy-v2")
        old = axis.run_group_axis_potential_package(**options, output_processor=processor)
    original = axis.run_group_axis_potential_package(**options)
    assert not original["cache_hit"] and original["cache_key"] != old["cache_key"]
    assert original["raw_output"].output_function_version == "axis-with-hierarchy-v3"
    assert original["processed_output"].error_code == "OUTPUT_FUNCTION_NOT_CONFIGURED"

    def forbidden(*args, **kwargs):
        """A hit must never invoke its producer."""
        pytest.fail("recomputed a cached publication")

    monkeypatch.setattr(axis, "build_axis_field_hierarchy", forbidden)
    first = axis.run_group_axis_potential_package(**options, output_processor=processor)
    assert first["cache_hit"] and first["cache_key"] == original["cache_key"]
    processed = first["processed_output"]
    assert processed.error_code is None and len(processed.outputs) == 4
    assert processed.processing_identity != old["processed_output"].processing_identity
    assert {out.channel for out in processed.outputs} == {"mean_family_alignment", "effective_family_count"}
    assert all(out.status is Status.COMPUTED for out in processed.outputs)
    repeat = axis.run_group_axis_potential_package(**options, output_processor=replace(processor, function=forbidden))
    assert repeat["processed_output"] == processed
    changed = axis.run_group_axis_potential_package(**options, output_processor=replace(processor, version="next"))
    assert changed["cache_hit"] and changed["processed_output"].processing_identity != processed.processing_identity
