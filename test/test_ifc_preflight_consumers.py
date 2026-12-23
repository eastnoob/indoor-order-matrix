"""Exercise the same IFC selections through neutral inputs and production consumers."""

from dataclasses import replace

import numpy as np
import pytest

from .test_isovist_scene import _mesh, _property, create_entity, model
from .test_group_form_scale_evidence_package import QUERY, run
from adapters.ifc_bonsai import load_ifc_neutral_scene
from adapters.ifc_preflight_consumers import prepare_consumers
from features.evidence_geometry_selection import geometry_choice, prepare_geometry
from features.group_form_scale_scene_input import form_scale_scene_inputs_from_retained_facts
from features.isovist_scene import SceneCoverageDeclaration
from features.isovist_visibility import Visibility


def _member(model, x):
    """Declare a typed original chair in one original furniture group."""
    product = create_entity(model, ifc_class="IfcFurniture", predefined_type="CHAIR")
    kind = create_entity(model, ifc_class="IfcFurnitureType", predefined_type="CHAIR")
    model.createIfcRelDefinesByType(RelatedObjects=[product], RelatingType=kind)
    group = create_entity(model, ifc_class="IfcGroup")
    group.ObjectType = "furniture_group"
    model.createIfcRelAssignsToGroup(RelatedObjects=[product], RelatingGroup=group)
    if x is not None:
        _mesh(model, product, x)
    return product


@pytest.mark.parametrize("fault", ["missing", "owner", "duplicate", "damaged"])
def test_body_fallback_reaches_visibility_and_form(model, tmp_path, fault):
    """One rejected substitute changes only its own rays, dimensions and references."""
    chair, other = _member(model, 1.), _member(model, 5.)
    first, second = (f"ifc-object:{member.GlobalId}" for member in (chair, other))
    if fault != "missing":
        bad = _mesh(model, chair, 9., representation="Analysis")
        if fault == "owner":
            _property(model, chair, "OM_AnalysisRepresentation", "OM_SourceGlobalId", other.GlobalId)
        elif fault == "duplicate":
            _mesh(model, chair, 7., representation="Analysis")
        else:
            bad.Items[0].Coordinates.CoordList = [(9000., 0., 0.)] * 3
    good = _mesh(model, other, 3., representation="Analysis")
    good.Items[0].Coordinates.CoordList = [(3000., 0., 0.), (3000., 1000., 0.), (3000., 0., 4000.)]
    scene = load_ifc_neutral_scene(model)
    items, qualification, sight = prepare_consumers(model, scene, source_sha256="a" * 64)
    assert {(item.rule, item.level, item.selected) for item in items if first in item.objects} == {
        ("form_geometry", "yellow", "Body"), ("sight_geometry", "yellow", "Body")}
    assert {(item.rule, item.level, item.selected) for item in items if second in item.objects} == {
        ("form_geometry", "green", "Analysis"), ("sight_geometry", "green", "Analysis")}
    assert len(sight.parts) == 2 and not sight.missing
    assert {part.source_id: part.representation for part in sight.parts} == {first: "Body", second: "Analysis"}
    # Use one ray as a blocker check and a second target query on the very same face.
    coverage = SceneCoverageDeclaration(((-1., -1., -1.), (10., 10., 10.)), "synthetic inventory", ("source",))
    visibility = Visibility(replace(sight, source_scope_identity="scope", world_frame_identity="world", coverage=coverage))
    blocker, = visibility.segments([[0., .2, .5]], [[2., .2, .5]])
    group = next(key for key, refs in sight.groups.items() if first in refs)
    target = visibility.groups((0., .2, .5), [group])[group]
    assert blocker["blocker"] == target["witness"]
    assert target["point"][0] == pytest.approx(1.)

    groups, members = form_scale_scene_inputs_from_retained_facts(scene, geometry_qualification=qualification)
    assert all(member.complete for member in members.values())
    for part in sight.parts:
        member = members[part.source_id]
        mesh, = member.meshes
        assert member.provenance["source_measure"]["representation_identifier"] == part.representation
        np.testing.assert_equal(np.asarray(mesh.vertices)[np.asarray(mesh.triangle_indices)], part.triangles)
    options = dict(groups=groups, members=members, query=replace(QUERY, frame="world"),
                   version="7", cache_path=tmp_path / "form.json")
    cold = run(**options)
    rows = {row["member_id"]: row for output in cold["raw_output"].outputs if output.channel == "group_description"
            for row in output.observation["members"]}
    assert rows[first]["H"]["value"] == 2. and rows[second]["H"]["value"] == 4.
    assert rows[first]["category"]["category_id"] == "chair"
    assert rows[first]["type_ref"] == f"ifc-type:{chair.IsTypedBy[0].RelatingType.GlobalId}"
    assert run(**options, require_raw_cache_hit=True)["raw_output"] == cold["raw_output"]


def test_double_failure_is_red_and_never_fabricates_body(model):
    """An original identity alone cannot prove that either use can read geometry."""
    member = _member(model, None)
    key = "ifc-object:" + member.GlobalId
    items, qualification, sight = prepare_consumers(model, load_ifc_neutral_scene(model), source_sha256="a" * 64)
    assert {item.rule for item in items if item.level == "red" and key in item.objects} == {
        "form_geometry", "sight_geometry"}
    assert key not in qualification and key in sight.missing


def test_repaired_owner_restores_analysis_and_invalidates_form_cache(model, tmp_path):
    """An export Tag matching another occurrence's GlobalId cannot verify a substitute."""
    chair, other = _member(model, 1.), _member(model, 5.)
    first = f"ifc-object:{chair.GlobalId}"
    chair.Tag = other.GlobalId
    _property(model, chair, "OM_AnalysisRepresentation", "OM_SourceGlobalId", other.GlobalId)
    good = _mesh(model, chair, 2., representation="Analysis")
    good.Items[0].Coordinates.CoordList = [(2000., 0., 0.), (2000., 1000., 0.), (2000., 0., 4000.)]
    _mesh(model, other, 3., representation="Analysis")

    def publish(expected, level, x, height):
        """Use a fixed synthetic namespace so a selection change must invalidate the cache."""
        scene = load_ifc_neutral_scene(model)
        rows, facts, sight = prepare_consumers(model, scene, source_sha256="a" * 64)
        assert {(row.rule, row.level, row.selected) for row in rows if first in row.objects} == {
            ("form_geometry", level, expected), ("sight_geometry", level, expected)}
        part, = (p for p in sight.parts if p.source_id == first)
        assert part.representation == expected and np.all(part.triangles[:, :, 0] == x)
        groups, members = form_scale_scene_inputs_from_retained_facts(scene, geometry_qualification=facts)
        published = run(groups=groups, members=members, version="7", query=replace(QUERY, frame="world"),
                        cache_path=tmp_path / "form.json")
        assert not published["cache_hit"]
        member, = (row for output in published["raw_output"].outputs if output.channel == "group_description"
                   for row in output.observation["members"] if row["member_id"] == first)
        assert member["H"]["value"] == height
        return published["cache_key"]

    fallback = publish("Body", "yellow", 1., 2.)
    # Repair the declaration on the same occurrence and preserve its original geometry.
    chair.Tag = "verified-source"
    prop, = model.by_type("IfcPropertySingleValue")
    prop.NominalValue = model.create_entity("IfcLabel", chair.Tag)
    assert publish("Analysis", "green", 2., 4.) != fallback


@pytest.mark.parametrize("name,wrong,right", [
    ("OM_SourceGlobalId", "wrong-owner", "verified-tag"),
    ("OM_SubstituteKind", "Body", "MassPatch"),
    ("OM_AnalysisRole", "body_geometry", "analysis_geometry_substitute"),
])
def test_strict_reader_rejects_conflicting_native_analysis_claims(model, name, wrong, right):
    """A final correct value cannot erase an earlier conflicting occurrence claim."""
    chair = _member(model, None)
    chair.Tag = "verified-tag"
    key = "ifc-object:" + chair.GlobalId
    for name_rep in ("Body", "Analysis"):
        part = _mesh(model, chair, 1., representation=name_rep).Items[0]
        part.Coordinates.CoordList = [(0., 0., 0.), (2000., 0., 0.), (0., 1000., 1000.)]
    _property(model, chair, "OM_AnalysisRepresentation", name, wrong)
    _property(model, chair, "OM_AnalysisRepresentation", name, right)
    strict = load_ifc_neutral_scene(model, strict_representations=True)
    prepared, rows = prepare_geometry(strict)
    assert geometry_choice(prepared, key, "trend").representation == "Body"
    assert any(row.rule == "trend_geometry" and row.level == "yellow" for row in rows)
    rows, _, _ = prepare_consumers(model, strict, source_sha256="a" * 64)
    assert {(row.rule, row.level, row.selected) for row in rows if key in row.objects} == {
        ("form_geometry", "yellow", "Body"), ("sight_geometry", "yellow", "Body")}
