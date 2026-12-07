"""Verify saved-score preservation and complete plan topology in summary sheets."""

from hashlib import sha256
from types import SimpleNamespace
from xml.etree import ElementTree

import pytest
from shapely.geometry import Polygon

from ..features import group_local_trend_adaptation as kernel
from ..features.scene_contract import SourceObject
from ..scripts.design.group_level import group_local_trend_saved as saved
from ..scripts.design.group_level import render_group_local_trend_real_summary as summary
from .test_group_local_trend_ifc_delivery import _rich_control_owner, _save_control
from .test_confirmed_analysis_scope import _mesh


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
