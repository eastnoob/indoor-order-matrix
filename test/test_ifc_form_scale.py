"""Native Form facts, independent qualifications and rejected handoff controls."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from ..adapters.ifc_form_scale import prepare_form_scale_scene
from ..adapters.ifc_local_trend_geometry import read_ifc_member_analysis
from ..features.group_form_scale_scene_input import (
    GEOMETRY_FAILURE, form_scale_scene_inputs_from_retained_facts,
)
from .test_bonsai_confirmed_scope_owner import _owner
from .test_bonsai_live import capture
from .test_group_form_scale_ifc import fake_rep, native_family_occurrence


NAMESPACE = "a" * 64


def native_form_fixture():
    """Provide a confirmed original and real exact Analysis selection without Blender."""
    data = capture("space", "wall", "furniture").to_dict()
    data["identity"]["authored_groups"] = [{"id": "ifc-group:G", "source_id": "G",
        "member_refs": ["ifc-object:g3"], "group_role": "furniture_group", "provenance": {}}]
    owner, _, _ = _owner(data)
    scene = owner.revalidate_current_scope().metric_scene
    product = native_family_occurrence("g3", "source-type", "native-family")
    product.PredefinedType = "USERDEFINED"
    product.Name, product.ObjectType = "CHAIR_TABLE", "chair"
    product.Representation = SimpleNamespace(Representations=[fake_rep(11, "Analysis")])
    selection = read_ifc_member_analysis(product, member_id="ifc-object:g3", source_id="g3",
        substitute_id="ifc-object:g3:analysis:trend", length_scale=.001,
        world_transform=((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
    return scene, product, selection


def prepared_member(scene, product, selections, **options):
    """Read the consumer-visible member from the actual shared IFC adapter."""
    view, qualification = prepare_form_scale_scene(scene, products={"g3": product}, namespace=NAMESPACE,
        selected_analysis=selections, **options)
    _, members = form_scale_scene_inputs_from_retained_facts(view, geometry_qualification=qualification)
    return members["ifc-object:g3"], qualification["ifc-object:g3"]


def test_category_requires_standard_enum_or_revision_verified_map():
    """Neither misleading names nor ObjectType text can qualify a category."""
    scene, product, selection = native_form_fixture()
    unknown, _ = prepared_member(scene, product, (selection,))
    assert unknown.provenance["form_scale_category"]["status"] == "missing"
    assert unknown.provenance["form_scale_category"]["category_id"] is None
    with pytest.raises(ValueError, match="exact source IFC SHA-256"):
        prepared_member(scene, product, (selection,), category_mapping={
            "source_sha256": "b" * 64, "categories": {"native-family": "table"}})
    known, _ = prepared_member(scene, product, (selection,), category_mapping={
        "source_sha256": NAMESPACE, "categories": {"native-family": "table"}})
    assert known.provenance["form_scale_category"]["category_id"] == "table"
    product.PredefinedType = "CHAIR"
    conflict, _ = prepared_member(scene, product, (selection,), category_mapping={
        "source_sha256": NAMESPACE, "categories": {"native-family": "table"}})
    assert conflict.provenance["form_scale_category"]["status"] == "conflict"


def test_family_corroboration_includes_occurrences_outside_selected_scene():
    """An excluded occurrence still exposes a source-wide type/family conflict."""
    scene, product, selection = native_form_fixture()
    other = native_family_occurrence("outside", "source-type", "conflicting-family")
    view, qualification = prepare_form_scale_scene(scene, products={"g3": product, "outside": other},
        namespace=NAMESPACE, selected_analysis=(selection,))
    _, members = form_scale_scene_inputs_from_retained_facts(view, geometry_qualification=qualification)
    assert members["ifc-object:g3"].provenance["form_scale_family"]["status"] == "conflict"
    assert members["ifc-object:g3"].complete


def test_missing_native_analysis_differs_from_dropped_selected_handoff():
    """Source absence stays missing; losing observed Analysis remains an explicit failure."""
    scene, product, _ = native_form_fixture()
    dropped, dropped_receipt = prepared_member(scene, product, ())
    assert dropped_receipt["input_status"] == "handoff_missing"
    assert GEOMETRY_FAILURE in dropped.provenance
    product.Representation.Representations = []
    absent, absent_receipt = prepared_member(scene, product, ())
    assert absent_receipt["input_status"] == "missing_in_source"
    assert GEOMETRY_FAILURE not in absent.provenance


@pytest.mark.parametrize("tamper", ["selection", "mesh", "type"])
def test_selected_form_evidence_cannot_override_current_original_source(tamper):
    """Native representation and captured type conflicts cannot acquire Form authority."""
    scene, product, selection = native_form_fixture()
    if tamper == "selection":
        selection = replace(selection, selected_refs=("ifc-step:999",))
    elif tamper == "mesh":
        selection = replace(selection, meshes=(replace(selection.meshes[0], source_representation_id="ifc-step:999"),))
    else:
        scene = replace(scene, source_objects=tuple(replace(item, type_ref="ifc-type:wrong")
            if item.id == "ifc-object:g3" else item for item in scene.source_objects))
    with pytest.raises(ValueError, match="(representation|type)"):
        prepared_member(scene, product, (selection,))


def test_current_native_v7_restarts_warm_and_measures_distinct_sizes_of_one_model(tmp_path, monkeypatch):
    """A native current pair reuses exact receipts and never equates same-model sizes."""
    from ..scripts.design.group_level import run_group_local_trend_ifc as runner
    from ..features import group_form_scale_evidence_package as package
    from ..features import group_form_scale_v7 as v7
    from ..features.field_core import FieldQuery
    from ..features.group_form_scale import FormScaleRecipe

    data = capture("space", "wall", "furniture", "furniture").to_dict()
    data["identity"].update(external_dependencies={"linked_ifc": NAMESPACE}, authored_groups=[
        {"id": group_id, "source_id": group_id, "member_refs": [f"ifc-object:g{step}"],
         "group_role": "furniture_group", "provenance": {}}
        for group_id, step in (("A", 3), ("B", 4))])
    products = {}
    for step, scale in ((3, 1), (4, 2)):
        product = native_family_occurrence(f"g{step}", "one-model", "native-family")
        product.is_a = lambda: "IfcFurniture"
        product.PredefinedType = "CHAIR"
        rep = fake_rep(step + 10, "Analysis")
        rep.Items[0].Coordinates.CoordList = tuple(tuple(value * scale for value in point)
                                                  for point in rep.Items[0].Coordinates.CoordList)
        product.Representation = SimpleNamespace(Representations=[rep])
        products[step] = product
    native = SimpleNamespace(by_id=products.__getitem__,
        by_type=lambda kind: list(products.values()) if kind == "IfcProduct" else [])
    monkeypatch.setattr(runner.ifc_bonsai, "_native_length_unit", lambda _: ("mm", .001, True, {}))
    monkeypatch.setattr(runner.ifc_bonsai, "_native_group_records", lambda _: ())
    monkeypatch.setattr(runner.ifc_bonsai, "_native_world_transform", lambda *_: (
        ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)), None))

    def make_owner():
        """Recreate the current capture/session/source as a restarted application would."""
        owner, observed, _ = _owner(data)
        owner.analysis_source = runner._PinnedMetricSource(native, {"project_global_id": "project", "sha256": NAMESPACE})
        return owner, observed[0].context.analysis_plane

    owner, plane = make_owner()
    options = dict(version="7", up=(0., 0., 1.),
        recipe=FormScaleRecipe(8, 4, 0, 1e-10, 1e-9, 100, 1e-12),
        parameter_sources={spec.name: "test:explicit" for spec in package.PARAMETER_SCHEMA.specs},
        cache_path=tmp_path / "native-v7.json")
    cold = package.run_group_form_scale_package(current_owner=owner,
        query=FieldQuery(frame="world", plane=plane), **options)
    scores = {row.channel: row.observation for row in cold["raw_output"].outputs if row.target["id"] == '["A","B"]'}
    assert scores[v7.CATEGORY_CHANNEL] == 1.
    assert scores[v7.PAIRED_CHANNEL] == pytest.approx(.5)
    assert cold["model_currentness"] == "current" and not cold["cache_hit"]

    def forbidden(*args, **kwargs):
        """Warm/restart evidence must be verified without rerunning pair measurements."""
        raise AssertionError("valid current native v7 receipt was recomputed")

    monkeypatch.setattr(v7, "calculate_group_form_scale_v7", forbidden)
    for current_owner in (owner, make_owner()[0]):
        warm = package.run_group_form_scale_package(current_owner=current_owner,
            query=FieldQuery(frame="world", plane=plane.to_dict()), require_raw_cache_hit=True, **options)
        assert warm["cache_hit"] and warm["raw_output"] == cold["raw_output"]
    owner.analysis_source.form_scale_category_map = {
        "source_sha256": NAMESPACE, "categories": {"native-family": "table"}}
    with pytest.raises(ValueError, match="current raw cache hit"):
        package.run_group_form_scale_package(current_owner=owner,
            query=FieldQuery(frame="world", plane=plane), require_raw_cache_hit=True, **options)
