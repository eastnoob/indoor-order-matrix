"""File preflight checks using real IFC products and handoff faults."""
import pytest
import json

from ..adapters.ifc_bonsai import load_ifc_neutral_scene
from .fixtures.ifc4_description_fixture import write_ifc4_description_fixture


def test_explicit_representation_required(tmp_path):
    """A single remaining Analysis mesh must never become the physical original."""
    ifc = pytest.importorskip("ifcopenshell")
    path = tmp_path / "scene.ifc"
    write_ifc4_description_fixture(path)
    model = ifc.open(str(path))
    chair = model.by_type("IfcFurniture")[0]
    chair.Tag = "author-id"
    rep = chair.Representation.Representations[0]
    rep.RepresentationIdentifier = "Analysis"
    chair.Representation.Representations = (rep,)
    scene = load_ifc_neutral_scene(model, strict_representations=True)
    members = {source.source_id: source for source in scene.source_objects}
    assert not members[chair.GlobalId].geometry_refs
    assert members[chair.GlobalId].provenance["tag"] == chair.Tag
    target = members[chair.GlobalId + ":analysis"]
    assert target.provenance["exact_selected_representation_refs"] == (f"ifc-step:{rep.id()}",)
    chair.Representation.Representations = (rep, rep)
    ambiguous = load_ifc_neutral_scene(model, strict_representations=True)
    assert not next(obj for obj in ambiguous.source_objects
                    if obj.source_id == chair.GlobalId + ":analysis").geometry_refs


def test_ifc_without_confirmed_area_still_checks_every_consumer(tmp_path):
    """Report missing axis, settings and scope together without invoking a package."""
    from ..adapters.ifc_evidence_preflight import inspect_ifc
    from ..features.evidence_preflight import REQUIRED
    from ..scripts.design.group_level.check_ifc_evidence import main

    ifc = pytest.importorskip("ifcopenshell")
    path = tmp_path / "scene.ifc"
    write_ifc4_description_fixture(path)
    model = ifc.open(str(path))
    for grid in model.by_type("IfcGrid"):
        model.remove(grid)
    model.write(str(path))
    snapshot = inspect_ifc(path, spacing_m=-1)
    report = snapshot.report
    assert report.complete and not report.can_run
    assert set(REQUIRED) <= {item.rule for item in report.items}
    assert {"scope", "grid_axes", "sampling"} <= {r.rule for r in report.items if r.level == "red"}
    assert snapshot.is_current()
    output = tmp_path / "report.json"
    assert main([str(path), "--json", str(output)]) == 1
    assert json.loads(output.read_text("utf8"))["can_run"] is False
    path.unlink()
    assert not snapshot.is_current()
    assert main([str(path), "--json", str(output)]) == 2
    assert not json.loads(output.read_text("utf8"))["complete"]


def test_wall_height_uncertainty_requires_real_contact_and_verified_original():
    """Only admitted contacts with physical support can carry an unknown local height."""
    from types import SimpleNamespace
    from ..adapters.ifc_evidence_preflight import _wall_rows

    def wall(name, scope, *, height=None, support="computed"):
        """Build a support fact with the actual adapter's exclusion and failure codes."""
        return SimpleNamespace(
            wall_id=name, status="not_evaluated" if scope == "excluded" else "partial" if height is None else "computed",
            coverage={"scope_status": scope, "support_status": support},
            failures=({"reason": "unproven_related_wall_height"},) if height is None else (),
            height_m=height, support_intervals=("contact",) if support == "computed" else ())

    walls = (wall("outside", "excluded"), wall("full", "admitted", height=4.5),
             wall("local_unknown", "admitted"), wall("no_body", "admitted"),
             wall("no_contact", "admitted", support="not_available"), wall("uncertain_scope", "unresolved"))
    rows = tuple(_wall_rows(walls, {w.wall_id for w in walls if w.wall_id != "no_body"}))
    levels = {obj: row.level for row in rows for obj in row.objects}
    assert levels == {"outside": "green", "full": "green", "local_unknown": "yellow",
                      "no_body": "red", "no_contact": "red", "uncertain_scope": "red"}
    assert next(r for r in rows if r.level == "yellow").remedy


def test_non_participating_form_input_does_not_suppress_physical_checks():
    """A furniture occurrence can be outside the metric roster yet still block sight."""
    from ..adapters.ifc_evidence_preflight import _scope_rows
    from ..features.evidence_preflight import CheckItem, REQUIRED

    rows = [CheckItem("categories", "red", "类别缺失", REQUIRED["categories"], ("a", "b")),
            CheckItem("trend_geometry", "red", "投影无效", REQUIRED["trend_geometry"], ("ifc-object:b",)),
            CheckItem("sight_geometry", "red", "未核实", REQUIRED["sight_geometry"], ("ifc-object:b",))]
    actual = list(_scope_rows(rows, {"ifc-object:a"}, {"ifc-object:a", "ifc-object:b"}))
    assert [(r.rule, r.objects) for r in actual if r.level == "red"] == [
        ("categories", ("a",)), ("sight_geometry", ("ifc-object:b",))]
    assert {r.rule for r in actual if r.selected == "excluded"} == {"categories", "trend_geometry"}
