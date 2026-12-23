"""Exercise raw IFC declarations and their independent scene handoff."""

from __future__ import annotations

from dataclasses import replace
import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from ..adapters import ifc_bonsai
from ..adapters.ifc_preflight_facts import inspect_ifc_facts
from ..adapters.ifc_form_facts import read_form_facts
from .fixtures.ifc4_description_fixture import write_ifc4_description_fixture

ifcopenshell = pytest.importorskip("ifcopenshell")


@pytest.fixture
def model(tmp_path):
    """Give the standard fixture explicit furniture groups and native categories."""
    path = tmp_path / "fixture.ifc"
    write_ifc4_description_fixture(path)
    source = ifcopenshell.open(str(path))
    source.by_type("IfcGroup")[0].ObjectType = "furniture_group"
    for product, category in zip(source.by_type("IfcFurniture"), ("CHAIR", "TABLE"), strict=True):
        linked = source.create_entity("IfcFurnitureType", GlobalId=ifcopenshell.guid.new(),
                                      PredefinedType=category)
        source.create_entity("IfcRelDefinesByType", GlobalId=ifcopenshell.guid.new(),
                             RelatingType=linked, RelatedObjects=[product])
    return source


def _check(model, **kwargs):
    """Inspect the read-only fixture without any revision-specific family map."""
    return inspect_ifc_facts(model, source_sha256="a" * 64, **kwargs)


def _scene(model):
    """Capture only declarations, without invoking any evidence algorithm."""
    grids, axes, _ = ifc_bonsai._native_grid_records(model, 0.001, ifcopenshell)
    return SimpleNamespace(authored_groups=ifc_bonsai._native_group_records(model),
                           authored_grids=grids, authored_grid_axes=axes)


def test_direct_source_and_scene_agree_with_unknown_wall(model):
    """A missing optional wall property preserves only local optical uncertainty."""
    rows = _check(model, scene=_scene(model))
    assert not [row for row in rows if row.level == "red"]
    wall = model.by_type("IfcWall")[0]
    assert any(row.rule == "wall_classification" and row.level == "yellow"
               and "unknown" in row.selected and wall.GlobalId in row.objects for row in rows)
    boundary = _check(model, wall_external={"ifc-object:" + wall.GlobalId: False})
    assert any(row.rule == "wall_classification" and row.level == "yellow"
               and "boundary_source" in row.selected for row in boundary)


def test_independent_red_items_keep_their_sources(model):
    """A broken reference cannot hide other independent source failures."""
    a, b = model.by_type("IfcFurniture")
    b.GlobalId = a.GlobalId
    model.by_type("IfcProject")[0].UnitsInContext = None
    model.by_type("IfcGroup")[0].ObjectType = "ordinary"
    model.by_type("IfcWall")[0].Representation = None
    rows = _check(model)
    assert {"identity", "units", "groups", "body_declarations", "grid_axes"} <= {
        row.rule for row in rows if row.level == "red"
    }
    assert any(a.GlobalId in row.objects for row in rows if row.rule == "identity")


def test_type_category_and_required_body_are_independent(model):
    """A type without an enum cannot supply the category by display name."""
    a, b = model.by_type("IfcFurniture")
    a.IsTypedBy[0].RelatingType.PredefinedType = "NOTDEFINED"
    a.Name = "Chair"
    model.remove(b.IsTypedBy[0])
    b.Representation = None
    rows = _check(model)
    for rule, guid in (("types", b.GlobalId), ("categories", a.GlobalId), ("body_declarations", b.GlobalId)):
        assert any(row.rule == rule and row.level == "red" and guid in row.objects for row in rows)


def test_corrupt_member_and_missing_grid(model):
    """A non-furniture target and a missing reference grid both block the batch."""
    wall = model.by_type("IfcWall")[0]
    model.by_type("IfcGroup")[0].IsGroupedBy[0].RelatedObjects = [wall]
    model.remove(model.by_type("IfcGrid")[0])
    rows = _check(model)
    assert {"groups", "grid_axes"} <= {row.rule for row in rows if row.level == "red"}
    assert any(wall.GlobalId in row.objects for row in rows if row.rule == "groups")


@pytest.mark.parametrize("fault", ["missing", "sense", "branch", "source", "points", "duplicate"])
def test_scene_axis_readback_locates_fault_on_handoff(model, fault):
    """Detect wrong identities, branch or coordinates even at equal cardinality."""
    scene = _scene(model)
    first, second = scene.authored_grid_axes
    scene.authored_grid_axes = {
        "missing": (second,),
        "sense": (replace(first, same_sense=False), second),
        "branch": (replace(first, list_identifier="VAxes"), second),
        "source": (replace(first, source_id=second.source_id), second),
        "points": (replace(first, curve_points=second.curve_points), second),
        "duplicate": (second, second),
    }[fault]
    rows = [row for row in _check(model, scene=scene) if row.rule == "grid_axes"]
    assert any(row.level == "green" and row.stage == "source" for row in rows)
    assert any(row.level == "red" and row.stage == "scene" and first.id in row.objects for row in rows)


def test_scene_group_same_size_wrong_member(model):
    """Member identity is checked at the handoff independently of grid facts."""
    scene = _scene(model)
    group, = scene.authored_groups
    scene.authored_groups = (replace(group, member_refs=(group.member_refs[0], "ifc-object:other")),)
    rows = _check(model, scene=scene)
    assert any(row.rule == "groups" and row.stage == "scene" and row.level == "red" for row in rows)


def test_real_ifc_inventory_and_revision_bound_fallback():
    """The designated source needs neither a room object nor guessed furniture semantics."""
    relative = Path("outputs/full-rhino-ifc-2026-09-23/live-rhino-10500-furniture-groups.ifc")
    source = next((root / relative for root in Path(__file__).resolve().parents
                   if (root / relative).is_file()), None)
    if source is None:
        pytest.skip("designated IFC is not installed")
    with source.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    model = ifcopenshell.open(str(source))
    assert not model.by_type("IfcSpace")
    rows = inspect_ifc_facts(model, source_sha256=digest)
    assert not [row for row in rows if row.level == "red"]
    for rule, count in (("wall_classification", 11), ("categories", 95)):
        objects = {ref for row in rows if row.rule == rule and row.level == "yellow" for ref in row.objects}
        assert len(objects) == count
    families, categories = read_form_facts(model, digest)
    assert len(families) == len(categories) == 95
    assert sum(row["category_id"] == "chair" for row in categories.values()) == 58
    assert sum(row["category_id"] == "table" for row in categories.values()) == 37
    assert any(row.rule == "categories" and row.level == "red" for row in _check(model))
