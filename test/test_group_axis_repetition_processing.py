"""Exercise direction repetition through actual Axis publications and cache receipts."""

from dataclasses import replace

import pytest

from ..features import group_axis_potential_field as axis
from ..features.field_core import FieldResultStatus as Status
from ..features.group_axis_repetition_processing import build_group_axis_repetition_processor
from ..features.group_field_hierarchy_processing import build_group_field_hierarchy_processor
from .test_group_axis_current_owner import _owner
from .test_group_field_hierarchy_processing import _sources


def _scene(*angles):
    """Give each synthetic rectangle a separate target, member and Trend result."""
    template, = _sources(0)
    sources = []
    for i, angle in enumerate(angles):
        group, member = f"g{i:02}", f"table{i}"
        target = dict(template.target, id=group, identity=group)
        bindings = ({"status": "accepted", "original_source_id": member},)
        record = axis._overall_record(template)
        value = dict(record.observation, member_bindings_audit=bindings,
                     descriptor=dict(record.observation["descriptor"], angle=angle))
        record = replace(record, observation=value, source_ids=(member,))
        sources.append(replace(template, target=target, source_ids=(member,),
                               channel_set=(record.channel,), value={"channels": (record,)},
                               provenance=dict(template.provenance, member_bindings_audit=bindings),
                               cache_identity=dict(template.cache_identity, identity=f"axis-{group}")))
    return tuple(sources)


def _package():
    """Enable just the repetition recipe on the ordinary producer."""
    return axis.build_group_axis_potential_package(output_processor=build_group_axis_repetition_processor())


def _read(raw):
    """Read one named channel for every original target from the supplied publication."""
    result = _package().process_output(raw, package_freshness="fresh")
    assert result.error_code is None, result.explanation
    rows = {(r.target["identity"], r.channel): r for r in result.outputs}
    assert len(rows) == len(raw.source_envelopes)
    return {s.target["id"]: rows[s.target["identity"], "axis_direction_repetition"] for s in raw.source_envelopes}


def _rows(sources):
    """Present keyed results in caller order to make expected votes easy to read."""
    rows = _read(_package().evaluate(sources))
    return [rows[s.target["id"]] for s in sources]


def test_repetition_counts_other_original_groups_once():
    """Ten horizontal axes and two vertical axes have different repetition sizes."""
    sources = _scene(*([0] * 10 + [90] * 2))
    raw = _package().evaluate(sources)
    rows = _read(raw)
    for i, source in enumerate(sources):
        row = rows[source.target["id"]]
        assert row.target == source.target and row.status is Status.COMPUTED
        assert row.observation == pytest.approx(9 / 11 if i < 10 else 1 / 11)
        assert row.provenance["denominator"] == row.provenance["known_count"] == 11
        assert row.provenance["coverage"] == 1 and row.scale.units == "dimensionless"
        assert all(r.output_identity == raw.output_identity and r.port == "raw" for r in row.derived_from)
        assert sum(r.channel == "axis_angle_gap" for r in row.derived_from) == 11


@pytest.mark.parametrize("angles,expected", [
    ((0, 0), 1), ((0, 30), 0.5), ((0, 90), 0), ((179, 1), 0.965100503297499),
    ((0, 89.999999), 1.5230871e-16),
])
def test_pair_contribution(angles, expected):
    """Preserve the positive projection near a quarter turn and exact zero at it."""
    for row in _rows(_sources(*angles)):
        assert row.observation == pytest.approx(expected, abs=0, rel=1e-7)


@pytest.mark.parametrize("angles,expected", [
    ((0, 0, 0, 90, 90, 90), 0.4000),
    ((0, 0, 60, 60, 120, 120), 0.3072),
    ((0, 30, 60, 90, 120, 150), 0.2536),
])
def test_six_group_layouts(angles, expected):
    """Separate three layouts whose mean squared cosine is identical."""
    for row in _rows(_scene(*angles)):
        assert row.observation == pytest.approx(expected, abs=0.00005)


def _descriptor(source, descriptor):
    """Replace one directional observation without altering the original group identity."""
    records = tuple(replace(r, observation=dict(r.observation, descriptor=descriptor))
                    if r.channel == "overall_group_axis" else r for r in source.value["channels"])
    return replace(source, value={"channels": records})


def test_positive_clarity_rotation_and_permutation_preserve_votes():
    """A zero-clarity peer still occupies a slot and may be a directional target."""
    sources = _sources(0, 0, 30, strengths=(1, 0, 0.001))
    expected = [0.25, 0.75, 0.25]
    rows = _rows(sources)
    assert [r.observation for r in rows] == pytest.approx(expected)
    assert rows[0].provenance["zero_clarity_peer_ids"] == (sources[1].target["id"],)
    assert not rows[1].provenance["zero_clarity_peer_ids"]
    rotated = _sources(160, 160, 10, strengths=(0.01, 0, 1))
    assert [r.observation for r in _rows(rotated[::-1])] == pytest.approx(expected[::-1])
    rows = _rows(_sources(0, 0, strengths=(0, 0)))
    assert all(r.observation == 0 and r.provenance["coverage"] == 1 for r in rows)


@pytest.mark.parametrize("descriptor,reason", [
    ({"angle": 20, "strength": 0, "period_degrees": 90, "direction_status": "computed"}, "orthogonal_frame_only"),
    ({"direction_status": "undefined"}, "undefined_axis"),
    ({"direction_status": "degenerate"}, "degenerate_axis"),
])
def test_only_confirmed_exclusions_reduce_the_denominator(descriptor, reason):
    """Excluded targets survive with their cause and do not consume a vote."""
    a, b, c = _sources(0, 30, 0)
    first, second, excluded = _rows((a, b, _descriptor(c, descriptor)))
    for row in (first, second):
        assert row.status is Status.COMPUTED and row.observation == pytest.approx(0.5)
        assert row.provenance["denominator"] == 1
    assert excluded.status is Status.NOT_AVAILABLE and excluded.observation is None
    assert excluded.explanation == reason
    alone, = _rows((a,))
    assert alone.status is Status.NOT_AVAILABLE and alone.observation is None
    assert alone.provenance["denominator"] == 0


@pytest.mark.parametrize("descriptor", [{}, {"direction_status": "computed", "angle": None, "strength": 1},
                                        {"direction_status": "not_available", "angle": 0, "strength": 1}])
def test_unknown_direction_keeps_the_peer_slot_and_bounds(descriptor):
    """A missing direction is neither a measured zero nor a confirmed exclusion."""
    a, b, c = _sources(0, 30, 0)
    first, second, missing = _rows((a, b, _descriptor(c, descriptor)))
    for row in (first, second):
        assert row.status is Status.PARTIAL and row.observation is None
        assert row.provenance["denominator"] == 2 and row.provenance["coverage"] == 0.5
        assert row.provenance["lower_bound"] == pytest.approx(0.25)
        assert row.provenance["upper_bound"] == pytest.approx(0.75)
    assert missing.status is Status.NOT_AVAILABLE and missing.observation is None
    assert missing.explanation == "unknown_axis_direction"


def _change(raw, item, **changes):
    """Change one raw record while preserving the other published evidence."""
    return replace(raw, outputs=tuple(replace(r, **changes) if r is item else r for r in raw.outputs))


@pytest.mark.parametrize("with_unknown", [False, True])
def test_missing_gap_keeps_a_known_zero_vote_only_towards_the_zero_clarity_peer(with_unknown):
    """A missing angle matters only in the direction that needs the other group's positive vote."""
    a, b, zero, unknown = _scene(0, 30, 0, 0)
    zero = _descriptor(zero, {"angle": 0, "strength": 0, "direction_status": "computed"})
    sources = (a, b, zero, _descriptor(unknown, {})) if with_unknown else (a, zero)
    raw = _package().evaluate(sources)
    gap = next(r for r in raw.outputs if r.channel == "axis_angle_gap"
               and (r.observation["group_a"], r.observation["group_b"]) == ("g00", "g02"))
    rows = _read(_change(raw, gap, observation=None, status=Status.NOT_AVAILABLE, explanation="missing gap"))
    first, reverse = rows["g00"], rows["g02"]
    assert first.provenance["known_count"] == (2 if with_unknown else 1)
    assert first.provenance["zero_clarity_peer_ids"] == ("g02",)
    assert all(ref.channel != "axis_angle_gap" or ref.target_identity != gap.target["identity"]
               for ref in first.derived_from)
    assert reverse.status is Status.PARTIAL and reverse.observation is None
    assert "g00" in reverse.provenance["missing_peer_ids"]
    if with_unknown:
        assert first.status is Status.PARTIAL and first.observation is None
        assert first.provenance["denominator"] == 3
        assert first.provenance["missing_peer_ids"] == ("g03",)
        assert first.provenance["lower_bound"] == pytest.approx(1 / 6)
        assert first.provenance["upper_bound"] == pytest.approx(1 / 2)
        assert rows["g03"].status is Status.NOT_AVAILABLE and rows["g03"].observation is None
    else:
        assert first.status is Status.COMPUTED and first.observation == 0.0
        assert first.provenance["coverage"] == 1 and not first.provenance["missing_peer_ids"]


def test_pair_order_is_irrelevant_and_missing_gap_is_local():
    """A missing measurement affects only its two endpoints, with the raw address intact."""
    sources = _sources(0, 30, 90)
    raw = _package().evaluate(sources)
    original = _read(raw)
    assert _read(_package().evaluate(sources[::-1])) == original
    gap = next(r for r in raw.outputs if r.channel == "axis_angle_gap")
    data = gap.observation
    swapped = dict(data, group_a=data["group_b"], group_b=data["group_a"],
                   endpoint_a=data["endpoint_b"], endpoint_b=data["endpoint_a"])
    assert _read(_change(raw, gap, observation=swapped)) == original
    partial = _read(_change(raw, gap, observation=None, status=Status.NOT_AVAILABLE, explanation="missing gap"))
    for group, row in partial.items():
        if group in (data["group_a"], data["group_b"]):
            assert row.status is Status.PARTIAL and row.observation is None
            assert row.provenance["coverage"] == 0.5
        else:
            assert row == original[group]


def test_invalid_rosters_pairs_and_planes_fail_without_partial_output():
    """The summary scope, pair address, source references and plane must agree."""
    owner = _owner(third=True)
    package = _package()
    raw = axis.run_group_axis_potential_package(current_owner=owner)["raw_output"]
    coverage = next(r for r in raw.outputs if r.channel == "coverage")
    gap, other, _ = [r for r in raw.outputs if r.channel == "axis_angle_gap"]
    data = gap.observation
    first, *rest = raw.source_envelopes
    plane = replace(owner.scene.context.analysis_plane, origin=(0, 0, 1))
    foreign = replace(first, query=replace(first.query, plane=plane))
    malformed = [
        replace(raw, source_envelopes=(foreign, *rest)),
        _change(raw, coverage, observation=dict(coverage.observation, total_group_count=2)),
        _change(raw, coverage, observation=dict(coverage.observation, coverage=0.0)),
        replace(raw, outputs=tuple(r for r in raw.outputs if r.channel != "excluded_axis_diagnostics")),
        replace(raw, outputs=tuple(r for r in raw.outputs if r is not gap)),
        _change(raw, gap, observation=dict(data, group_b="foreign")),
        _change(raw, gap, observation=dict(data, group_b=data["group_a"])),
        _change(raw, gap, observation=other.observation),
        _change(raw, gap, derived_from=other.derived_from),
    ]
    for broken in malformed:
        result = package.process_output(broken, package_freshness="fresh", analysis_context=owner.scene.context)
        assert result.error_code == "OUTPUT_PROCESSING_FAILED" and not result.outputs
    stale = package.process_output(raw, package_freshness="stale")
    assert stale.error_code == "OUTPUT_SOURCE_NOT_FRESH" and not stale.outputs


def test_shared_original_is_disclosed_on_both_affected_groups():
    """Two groups that include the same table cannot count as independent evidence."""
    a, b, c = _scene(0, 0, 0)
    shared = replace(b, value=a.value, provenance=a.provenance, source_ids=a.source_ids)
    first, second, third = _rows((a, shared, c))
    assert first.provenance["shared_members_by_peer"] == {"g01": ("table0",)}
    assert second.provenance["shared_members_by_peer"] == {"g00": ("table0",)}
    assert not third.provenance["shared_members_by_peer"]


@pytest.mark.parametrize("namespace", [None, "fixture"])
def test_current_cache_keeps_processing_separate_from_raw_and_other_recipes(tmp_path, monkeypatch, namespace):
    """Reuse a single raw scene across opt-in, failure, retry, recipe changes and warm reads."""
    options = dict(current_owner=_owner(), cache_directory=tmp_path, scene_namespace=namespace)
    initial = axis.run_group_axis_potential_package(**options)
    assert initial["processed_output"].error_code == "OUTPUT_FUNCTION_NOT_CONFIGURED"
    assert not any(r.channel == "axis_direction_repetition" for r in initial["raw_output"].outputs)

    def forbidden(*args, **kwargs):
        """Fail if a saved producer is invoked again."""
        pytest.fail("unexpected recalculation")

    def process(recipe):
        """Require an exact raw hit for each independently selected processor."""
        run = axis.run_group_axis_potential_package(**options, output_processor=recipe)
        assert run["cache_hit"] and run["cache_key"] == initial["cache_key"]
        return run["processed_output"]

    def interrupted(raw, parameters):
        """Simulate a processor that fails after emitting one otherwise usable row."""
        yield next(iter(processor.function(raw, parameters)))
        raise ValueError("interrupted")

    monkeypatch.setattr(axis, "aggregate_group_axis_potential_outputs", forbidden)
    monkeypatch.setattr(axis, "build_axis_field_hierarchy", forbidden)
    processor = build_group_axis_repetition_processor()
    failed = process(replace(processor, function=interrupted))
    assert failed.error_code == "OUTPUT_PROCESSING_FAILED" and not failed.outputs
    assert not list(tmp_path.glob("processed-*.json"))
    first = process(processor)
    assert first.error_code is None and len(first.outputs) == 2
    assert first.processor_id == "group_axis_repetition" and first.processor_version == "group-axis-repetition/1"
    assert all(row.observation == pytest.approx(0.5) for row in first.outputs)
    if namespace:
        hierarchy = build_group_field_hierarchy_processor()
        fields = process(hierarchy)
        assert fields.error_code is None and len(fields.outputs) == 4
        assert fields.processing_identity != first.processing_identity
    assert process(replace(processor, function=forbidden)) == first
    if namespace:
        assert process(replace(hierarchy, function=forbidden)) == fields
    changed = process(replace(processor, version="next"))
    assert changed.processing_identity != first.processing_identity and changed.outputs == first.outputs
