"""Hand-calculated checks of area integration, separate from geometric ray tests."""

from dataclasses import replace
import json
from time import perf_counter
import tracemalloc

import numpy as np
import pytest
from shapely.geometry import box

from ..features.analysis_requests import GridSampling
from ..features.isovist_field import calculate_isovist_field, recompute_isovist_field, sight_relation
from ..features.isovist_inputs import IsovistCell, build_isovist_inputs
from ..features.scene_contract import AnalysisPlane


PLANE = AnalysisPlane("level", (0, 0, 0), ((1, 0, 0), (0, 1, 0), (0, 0, 1)))


class SightLines:
    """Model an opaque divider at x=3 and two groups sharing their front member."""

    def __init__(self, wall=3):
        """Collect actual geometry queries, excluding synthetic self contacts."""
        self.wall = wall
        self.pairs = []
        self.observers = []

    def segments(self, origins, ends):
        """Use exact x half-spaces as a geometric oracle."""
        assert origins.shape == ends.shape and origins.shape[1] == 3
        assert np.all(origins == origins[0]) and np.all(np.any(origins != ends, axis=1))
        self.pairs.extend((tuple(a), tuple(b)) for a, b in zip(origins, ends))
        return [dict(status="occluded", reason="wall", source_id="wall:1")
                if (a[0] < self.wall) != (b[0] < self.wall) else dict(status="visible", reason="clear")
                for a, b in zip(origins, ends)]

    def groups(self, eye_xyz, group_ids, *, samples_per_group):
        """The back member is hidden, while a small front face needs a denser search."""
        self.observers.append(tuple(eye_xyz))
        # The right half sees only the first 1/16 of the face. Exact edge contact is inconclusive.
        aperture = 1 if eye_xyz[0] < self.wall else 1 / 16
        record = dict(status="unknown", reason="sampling_exhausted")
        for i in range(samples_per_group):
            u = (i + 0.5) / samples_per_group
            if 0 < u < aperture:
                record = dict(status="visible", reason="interior", witness={"member": "front", "face": 7, "u": u})
                break
        return dict.fromkeys(group_ids, record)


def _strips(extra=False, floor=0):
    """Build a one-metre strip clipped to areas 1 and 3, optionally with a third cell."""
    cells = [IsovistCell("a", 0, 0, True, "conditional", 1, "substitute"),
             IsovistCell("b", 0, 1, True, "established", 3)]
    if extra:
        cells.append(IsovistCell("c", 0, 2, False, "conditional", 3, "occupied substitute"))
    return build_isovist_inputs(cells=cells, sampling=GridSampling((0, 0), 3, 1, len(cells)),
                                domain=box(2, 0, 3 * len(cells), 1), plane=PLANE,
                                group_ids=("chairs", "overlap"), floor_offset_m=floor,
                                observation_sampling_mode="free_component")


def test_area_weighted_targets_and_symmetric_readback():
    """One blocked pair gives 1/4 and 3/4, with only the left group contact known."""
    oracle = SightLines()
    field = calculate_isovist_field(_strips(extra=True), oracle)
    cells, groups, raw = field["cells"], field["groups"], field["relations"]
    assert set(cells) == {"a", "b"} and set(groups) == {"chairs", "overlap"}
    assert (cells["a"]["value"], cells["b"]["value"]) == (0.25, 0.75)
    assert len(oracle.pairs) == 1 and len(oracle.observers) == 2
    assert sight_relation(raw, 1, piece_index=0)["source_id"] == "wall:1"
    assert sight_relation(raw, 0, piece_index=0)["status"] == "visible"
    for key, item in groups.items():
        assert (item["A"], item["V"], item["U"]) == (4, 1, 3)
        assert (item["lower"], item["upper"], item["value"]) == (0.25, 1, None)
        assert item["conditions"] == cells["a"]["conditions"] == ["substitute", "occupied substitute"]
        assert sight_relation(raw, 0, group_id=key)["witness"]["member"] == "front"
        assert sight_relation(raw, 1, group_id=key)["reason"] == "sampling_exhausted"
    saved = json.loads(json.dumps(raw, allow_nan=False))
    assert recompute_isovist_field(saved) == field
    unblocked = calculate_isovist_field(_strips(), SightLines(wall=10))
    assert all(item["value"] == 1 for item in unblocked["cells"].values())


def test_unknown_eligibility_suspends_both_components_without_losing_evidence():
    """The unresolved third cell is a denominator issue, independent of ray uncertainty."""
    data = _strips(extra=True)
    unknown = replace(data.cells[-1], value=None, raw_status="unknown", explanation="missing geometry")
    field = calculate_isovist_field(replace(data, cells=(*data.cells[:2], unknown)), SightLines())
    for item in (field["cells"]["a"], field["groups"]["chairs"]):
        assert item["known_area_m2"] == 4 and item["unknown_area_m2"] == 3 and item["V"] == 1
        assert item["A"] is item["lower"] is item["upper"] is item["value"] is None
    assert sight_relation(field["relations"], 0, group_id="chairs")["status"] == "visible"


def test_missing_floor_and_no_free_space_are_distinct():
    """Unlocated eyes keep all four square metres, including their unresolved self contacts."""
    oracle = SightLines()
    data = _strips(floor=None)
    field = calculate_isovist_field(data, oracle)
    for item in (field["cells"]["b"], field["groups"]["overlap"]):
        assert (item["A"], item["U"], item["lower"], item["upper"], item["value"]) == (4, 4, 0, 1, None)
    assert sight_relation(field["relations"], 0, piece_index=0)["reason"] == "floor_elevation_unknown"
    occupied = tuple(replace(cell, value=False, pieces=()) for cell in data.cells)
    empty = calculate_isovist_field(replace(data, cells=occupied), oracle)
    assert not empty["cells"] and not oracle.observers and not oracle.pairs
    for item in empty["groups"].values():
        assert item["A"] == 0 and item["lower"] is item["upper"] is item["value"] is None


def test_zero_eye_points_keep_numeric_compatibility_with_explicit_reason():
    """Empty observer support keeps the zero summary shape and names the missing observations."""
    data = _strips()
    occupied = tuple(replace(cell, value=False, pieces=()) for cell in data.cells)
    result = calculate_isovist_field(replace(data, cells=occupied), SightLines())
    assert not result["cells"]
    for item in result["groups"].values():
        assert (item["A"], item["V"], item["U"], item["lower"], item["upper"], item["value"]) == (
            0, 0, 0, None, None, None)
        assert item["reason"] == "no_eye_points"


def test_single_free_eye_can_have_zero_group_coverage():
    """A certified full blocker permits zero, with no need to trace a segment to self."""
    data = _strips()
    data = replace(data, cells=(data.cells[0], replace(data.cells[1], value=False, pieces=())))
    oracle = SightLines()

    def blocked(eye, group_ids, *, samples_per_group):
        """Provide a whole-target certificate independent of sampling misses."""
        return {key: dict(status="occluded", reason="full_face_cover", source_id="slab") for key in group_ids}

    oracle.groups = blocked
    field = calculate_isovist_field(data, oracle)
    assert not oracle.pairs and field["cells"]["a"]["value"] == 1
    assert field["groups"]["chairs"]["value"] == 0
    assert sight_relation(field["relations"], 0, group_id="chairs")["source_id"] == "slab"


def test_disconnected_target_uses_both_fragment_areas_for_both_bounds():
    """Two strips of 5 and 15 m² meet a 5 m² upper bridge in another cell."""
    data = build_isovist_inputs(
        cells=[IsovistCell("base", 0, 0, True, "established", 20),
               IsovistCell("bridge", 1, 0, True, "established", 5)],
        sampling=GridSampling((0, 0), 5, 2, 1), plane=PLANE, group_ids=(), floor_offset_m=0,
        domain=box(0, 0, 5, 6).difference(box(1, -1, 2, 5)),
        observation_sampling_mode="free_component")

    def segments(origins, ends):
        """Only the lateral contact is unresolved, and both strips face a solid barrier above."""
        return [dict(status="unknown", reason="edge") if end[1] < 5 else dict(status="occluded", reason="wall")
                for end in ends]

    oracle = SightLines()
    oracle.segments = segments
    result = calculate_isovist_field(data, oracle)
    base = result["cells"]["base"]
    assert [p["lower"] for p in base["pieces"].values()] == [0.2, 0.6]
    assert (base["V"], base["U"], base["lower"], base["upper"]) == (12.5, 7.5, 0.5, 0.8)
    assert result["cells"]["bridge"]["value"] == 0.2
    assert not result["groups"]


def test_one_unlocated_station_keeps_the_other_self_contact_and_group_witness():
    """An invalid endpoint affects only incident pairs, including its own diagonal."""
    data = _strips()
    bad = replace(data.pieces[1], eye_xyz=None, reason="interior_point_unavailable", xy=None)
    data = replace(data, cells=(data.cells[0], replace(data.cells[1], pieces=(bad,))))
    oracle = SightLines()
    result = calculate_isovist_field(data, oracle)
    assert not oracle.pairs and len(oracle.observers) == 1
    assert (result["cells"]["a"]["V"], result["cells"]["a"]["U"]) == (1, 3)
    assert result["cells"]["b"]["U"] == 4 and result["groups"]["chairs"]["U"] == 3
    assert sight_relation(result["relations"], 1, piece_index=0)["reason"] == bad.reason
    assert "reason" not in result["cells"]["a"]


def test_saved_relation_needs_complete_rows_and_valid_record_references():
    """A missing pair or a negative record index cannot silently change the summaries."""
    raw = calculate_isovist_field(_strips(), SightLines())["relations"]
    raw["group_rows"][0][0] = -1
    with pytest.raises(ValueError, match="record index"):
        recompute_isovist_field(raw)
    raw["pair_rows"][0].pop()
    with pytest.raises(ValueError, match="incomplete"):
        recompute_isovist_field(raw)


def test_affordance_metadata_cannot_reweight_the_boolean_observation_measure():
    """Keep the same physical support with unrelated upstream affordance weights."""
    data = _strips()
    baseline = calculate_isovist_field(data, SightLines())
    changed = replace(data, result_ref={"affordance_weights": [0.01, 0.5]})
    run = calculate_isovist_field(changed, SightLines())
    for key in ("cells", "groups"):
        assert run[key] == baseline[key]
    assert run["relations"]["pair_rows"] == baseline["relations"]["pair_rows"]


@pytest.mark.parametrize("spacing,budget", [(1, 8), (0.5, 8), (0.25, 8), (0.25, 16)])
def test_refine_observers_separately_from_group_sampling(spacing, budget):
    """Keep the 4 m² square and divider fixed while changing one numerical control at a time."""
    side = int(2 / spacing)
    data = build_isovist_inputs(
        cells=[IsovistCell(f"{r},{c}", r, c, True, "established", spacing**2)
               for r in range(side) for c in range(side)],
        sampling=GridSampling((0, 0), spacing, side, side), plane=PLANE,
        group_ids=("chairs",), floor_offset_m=0, domain=box(0, 0, 2, 2))
    oracle = SightLines(wall=1)
    tracemalloc.start()
    try:
        start = perf_counter()
        result = calculate_isovist_field(data, oracle, samples_per_group=budget)
        elapsed = perf_counter() - start
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    count = side**2
    assert len(oracle.pairs) == len(set(oracle.pairs)) == count * (count - 1) // 2
    assert all(c["value"] == 0.5 and c["A"] == 4 for c in result["cells"].values())
    group = result["groups"]["chairs"]
    bounds = (group["lower"], group["upper"], group["U"])
    assert bounds == ((0.5, 1, 2) if budget == 8 else (1, 1, 0))
    print(f"{spacing=} {budget=} {count=} {bounds=} {elapsed=:.6f}s peak_python_bytes={peak}")
