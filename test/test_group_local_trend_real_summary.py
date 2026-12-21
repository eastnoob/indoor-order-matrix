"""Verify saved-score preservation and complete plan topology in summary sheets."""

from hashlib import sha256
from itertools import permutations
from types import SimpleNamespace
from xml.etree import ElementTree

import pytest
from shapely.geometry import Polygon, box, mapping

from ..features import group_local_trend_adaptation as kernel
from ..features import group_local_trend_evidence_package as package
from ..features.group_local_trend_wall_geometry import AnalyticCircleCarrier
from ..features.scene_contract import SourceObject
from ..scripts.design.group_level import group_local_trend_saved as saved
from ..scripts.design.group_level import render_group_local_trend_real_summary as summary
from .test_group_local_trend_adaptation import _group, _run, _wall
from .test_group_local_trend_ifc_delivery import _rich_control_owner, _save_control
from .test_confirmed_analysis_scope import _mesh


def _three_groups(order, angle, *, height=2., walls=()):
    """Wrap the analytical fixture's receipts in controlled plan and long-table rows."""
    facts = {key: _group(key, (x, 0.), angle if key == "c" else 0., height=height if key == "c" else 2.)
             for key, x in zip("abc", (0., 1., 3.))}
    result = _run(tuple(facts[key] for key in order), walls)
    rows, groups = [], []

    def add_readings(target, prefix, records):
        """Keep the independent mode receipts and explanations from the kernel."""
        for stream in summary.STREAMS:
            for mode in ("A", "B"):
                record = records[stream][mode]
                rows.append({"target": target, "channel": f"{prefix}{stream}_{mode}",
                             "observation": record["value"], "status": record["status"],
                             "explanation": "; ".join(record["reasons"]), "provenance": {"numerical_receipt": record}})

    add_readings({"kind": "layout_scene", "id": "room"}, "scene_", result["scene"])
    for node in result["nodes"]:
        key = node["group_id"]
        target = {"kind": "furniture_group", "id": key}
        add_readings(target, "", node)
        rows.append({"target": target, "channel": "node_diagnostics", "observation": node})
        # The schematic Body positions stay fixed when the third direction is lost.
        x, _ = facts[key].union_centroid
        dx, dy = (.18, .36) if key == "c" else (.36, .18)
        footprint = mapping(box(x - dx, -dy, x + dx, dy))
        groups.append({"group_id": key, "status": "admitted", "footprint": footprint,
                       "members": [{"member_id": key + "-member", "footprint": footprint}]})
    wall_plan = [{**wall.to_dict(), **wall.coverage} for wall in walls]
    return SimpleNamespace(manifest={"origin": saved.CONTROL, "source": {}, "output_identity": "controlled"},
        manifest_sha256=None, table={"rows": rows}, plan={"groups": groups, "walls": wall_plan, "plane": {"name": "XY"},
        "domain_id": "room", "scope_fingerprint": "fixture", "domain": mapping(box(-1., -1.4, 4., 1.4))},
        audit={"groups": [{"group_id": key, "numeric_source": {"overall_group_axis": fact.overall_group_axis,
               "axis_center": fact.union_centroid, "envelope_length_m": .72}} for key, fact in facts.items()]})


@pytest.mark.parametrize("order", permutations("abc"))
def test_missing_direction_changes_mean_and_preserves_affected_originals(order):
    """One missing direction removes a node and also limits both surviving nodes."""
    full = summary.summary_data(_three_groups(order, 90.))
    partial = summary.summary_data(_three_groups(order, None))
    scene = partial["scene"]["scene_combined_A"]
    assert full["scene"]["scene_combined_A"]["observation"] == pytest.approx(.350, abs=.0005)
    assert scene["observation"] == pytest.approx(1.) and scene["status"] == "partial"
    receipt = scene["provenance"]["numerical_receipt"]
    assert (receipt["observed_groups"], receipt["expected_groups"]) == (2, 3)
    assert set(receipt["partial_group_ids"]) == {"a", "b"}
    assert receipt["omitted_group_ids"] == ("c",)
    assert partial["nodes"]["c"]["combined_A"]["observation"] is None
    for key in ("a", "b"):
        assert partial["nodes"][key]["combined_A"]["status"] == "partial"
        coverage = partial["node_coverage"][key]["combined"]
        assert (coverage["observed_sources"], coverage["expected_sources"]) == (1, 2)
        assert coverage["omitted_sources"] == ({"kind": "group", "source_id": "c",
                                                "reason": "missing_overall_group_axis"},)
    assert partial["node_coverage"]["c"]["combined"]["observed_sources"] == 0


def _combined_sheet_text(control, directory):
    """Read the visible SVG labels, including the original Chinese glyphs."""
    with summary.plt.rc_context({"font.family": summary._font(), "axes.unicode_minus": False,
                                 "text.parse_math": False, "svg.fonttype": "none"}):
        summary._sheet(control, summary.summary_data(control), {}, "combined", directory, dpi=45)
    tree = ElementTree.parse(directory / "combined_AB.svg")
    return "\n".join(item.text or "" for item in tree.findall(".//{*}text"))


def test_summary_sheet_names_the_observed_subset_and_its_missing_references(tmp_path, monkeypatch):
    """The high partial mean must stay visibly tied to two limited observations."""
    control = _three_groups("abc", None)

    def forbidden(*args, **kwargs):
        """Read only the controlled receipts during display."""
        pytest.fail("The view must not score its input")

    monkeypatch.setattr(kernel, "calculate_local_trend_adaptation", forbidden)
    text = _combined_sheet_text(control, tmp_path)
    assert "可用组均值 1.000*" in text and "完整均值" not in text
    assert "有值 2/3 组" in text and "其中部分 2 组" in text and "缺失 1 组" in text
    assert text.count("1/2") == 2 and "0/2" in text
    assert text.count("缺失参照 G03（组对方向缺失）") == 2
    assert "无正权重" in text


def test_summary_sheet_keeps_zero_mass_observed(tmp_path):
    """A zero-weight third reference still belongs to the measured denominator count."""
    text = _combined_sheet_text(_three_groups("abc", 90., height=0.), tmp_path)
    assert "完整均值" in text and "有值 3/3 组" in text
    assert text.count("2/2") == 3 and text.count("零权重 G03") == 2
    assert "缺失参照" not in text


def test_summary_sheet_separates_other_limits_partial_sources_and_unknowns(tmp_path, monkeypatch):
    """A precision limit, a partial wall and an old absent receipt are different facts."""
    # Reuse the kernel's one-panel control. The circle center is still exact,
    # but two off-center nodes lack scores even though all references were seen.
    monkeypatch.setattr(kernel, "MAX_PANELS", 1)
    circle = AnalyticCircleCarrier((0., 0.), 2., 0., 0., "circle", periodic=True)
    control = _three_groups("abc", 90., walls=(_wall(circle, identity="北"),))
    for row in control.table["rows"]:
        if row["channel"] == "node_diagnostics" and row["target"]["id"] == "a":
            row["observation"]["combined"].pop("coverage")
    text = _combined_sheet_text(control, tmp_path)
    assert "有值 1/3 组，其中部分 0 组" in text and "缺失 2 组" in text
    assert "参照未知" in text and "部分参照 墙北（墙积分精度未达标）" in text
    assert "部分无值" in text and "其他原因" in text and "A/B 数值精度未达标" in text
    assert "缺失参照" not in text


def test_summary_cannot_write_from_wrong_independent_pin(tmp_path):
    """Pin rejection happens before any directory, geometry, font or output exists."""
    publication = tmp_path / "publication"
    _save_control(publication)
    output = tmp_path / "summary"
    with pytest.raises(ValueError, match="independently supplied"):
        summary.render_summary(publication, output, manifest_sha256="0" * 64)
    assert not output.exists()


def test_summary_preserves_complete_body_and_published_values_without_scoring(tmp_path, monkeypatch):
    """Offline rendering retains crossing/hole geometry, exact values and exclusions."""
    publication = tmp_path / "publication"
    _, pin = _save_control(publication, owner=_rich_control_owner(distinct_pair=True))
    opened = saved.load_saved_local_trend(publication, manifest_sha256=pin)

    def forbidden(*args, **kwargs):
        """Any numerical-kernel access would violate the saved-view contract."""
        pytest.fail("Summary renderer called the metric kernel")

    monkeypatch.setattr(kernel, "calculate_local_trend_adaptation", forbidden)
    monkeypatch.setattr(package, "calculate_local_trend_adaptation", forbidden)
    output = tmp_path / "summary"
    manifest = summary.render_summary(publication, output, manifest_sha256=pin, dpi=45)
    data = saved.strict_json((output / "summary.json").read_bytes())
    assert manifest["origin"] == saved.CONTROL
    assert data["bounds_m"][2] > 140  # Full outside Body is visible, not clipped to 120 m domain.
    assert data["labels"]["group_left"] == "G03"
    assert data["group_admissions"]["boundary"] == "boundary_only"
    assert data["group_admissions"]['group:"未解"'] == "unresolved"
    assert len(data["member_ids"]) == 5
    for row in opened.table["rows"]:
        target, channel = row["target"], row["channel"]
        if channel == "node_diagnostics":
            assert data["node_coverage"][target["id"]] == {
                stream: row["observation"][stream]["coverage"] for stream in summary.STREAMS}
        if channel in data["scene"]:
            assert data["scene"][channel] == row
        if target["id"] in data["nodes"] and channel in data["nodes"][target["id"]]:
            assert data["nodes"][target["id"]][channel] == row
    assert data["nodes"]["group_left"]["combined_A"]["observation"] != data["nodes"]["group_left"]["combined_B"]["observation"]
    tree = ElementTree.parse(output / "combined_AB.svg")
    ids = [item.attrib["id"] for item in tree.iter() if "id" in item.attrib]
    for mode in ("A", "B"):
        assert ids.count(mode + ":member:left_table") == 1
        assert ids.count(mode + ":member:outside_table") == 1
        assert ids.count(mode + ":axis:group_left") == 1
    assert len(ids) == len(set(ids))
    assert "受控夹具 · 非实际模型" in (output / "combined_AB.svg").read_text(encoding="utf-8")
    assert set(manifest["artifacts"]) == {"index.html", "summary.json", *(
        f"{stream}_AB.{extension}" for stream in summary.STREAMS for extension in ("png", "svg"))}
    for filename, identity in manifest["artifacts"].items():
        payload = (output / filename).read_bytes()
        assert identity == {"bytes": len(payload), "sha256": sha256(payload).hexdigest()}


def test_summary_polygon_retains_opposite_hole_winding():
    """The compound path leaves a saved interior void empty under nonzero filling."""
    polygon = Polygon([(0, 0), (9, 0), (9, 7), (0, 7)], [[(2, 2), (6, 2), (6, 5), (2, 5)]])
    path = summary._polygon_patch(polygon).get_path()
    rings, current = [], []
    for point, code in zip(path.vertices, path.codes):
        if code == summary.PlotPath.MOVETO:
            current = []
        current.append(point)
        if code == summary.PlotPath.CLOSEPOLY:
            rings.append(current)
    signed_areas = [sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:])) / 2 for ring in rings]
    assert signed_areas == [63, -12]


def test_wall_body_display_does_not_require_or_invent_axis_evidence(monkeypatch):
    """Unproved walls remain drawable from original Body without being a carrier."""
    wall = _mesh("wall_body", 3., 5., 8., 5.3)
    source = SourceObject("wall-original", source_role="wall", geometry_refs=(wall.id,))
    fixture = SimpleNamespace(plan={"plane": {
        "name": "XY", "identity": "test", "revision": 1, "origin": [0., 0., 0.],
        "basis": [[1., 0., 0.], [0., 1., 0.], [0., 0., 1.]]}})
    monkeypatch.setattr(summary, "_scope_observation", lambda saved: {"original_scene": {
        "geometries": [wall.to_dict()], "source_objects": [source.to_dict()]}})
    projected = summary._wall_footprints(fixture)
    assert set(projected) == {"wall-original"}
    assert projected["wall-original"].bounds == (3., 5., 8., 5.3)
    assert projected["wall-original"].area == pytest.approx(1.5)
    assert not hasattr(fixture, "walls")
