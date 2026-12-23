"""Verify explicit IFC proxy ownership and the selected physical inventory."""

import pytest

from ..adapters.ifc_bonsai import load_ifc_neutral_scene
from ..adapters.ifc_evidence_preflight import run_ifc_batch
from ..adapters.ifc_preflight_proxies import prepare_proxies
from ..features.evidence_geometry_selection import geometry_choice, prepare_geometry
from ..features.neutral_scene_views import analysis_scene_view
from .test_ifc_evidence_jobs import _confirm, _write_room
from .test_isovist_scene import (
    _property, add_mesh_representation, assign_representation, create_entity, model,
)


def _product(model, x, *, kind="IfcFurniture", mesh=True):
    """Give different products distinct footprints in a millimetre IFC model."""
    product = create_entity(model, ifc_class=kind)
    if mesh:
        body = next(item for item in model.by_type("IfcGeometricRepresentationSubContext")
                    if item.ContextIdentifier == "Body")
        rep = add_mesh_representation(model, context=body,
            vertices=[[(x, 0., 0.), (x + 1., 0., 0.), (x + 1., 1., 0.)]], faces=[[[0, 1, 2]]])
        assign_representation(model, product=product, representation=rep)
    return product


def _proxy(model, owners, *, mesh=True, role="analysis_geometry_substitute"):
    """Use the sidecar export vocabulary with an explicit scalar or list of owners."""
    proxy = _product(model, 5., kind="IfcBuildingElementProxy", mesh=mesh)
    for key, value in (("OM_ProxyKind", "MassPatch"), ("OM_AnalysisRole", role),
                       ("OM_Authoritative", "false"), ("OM_VisibilityPolicy", "analysis_only")):
        _property(model, proxy, "OM_AnalysisProxy", key, value)
    if isinstance(owners, str):
        _property(model, proxy, "OM_AnalysisProxy", "OM_SourceGlobalId", owners)
    elif owners:
        values = [model.create_entity("IfcLabel", key) for key in owners]
        prop = model.createIfcPropertyListValue(Name="OM_SourceGlobalId", ListValues=values)
        pset = proxy.IsDefinedBy[0].RelatingPropertyDefinition
        pset.HasProperties = (*pset.HasProperties, prop)
    return proxy


def _checked(model):
    """Exercise the production selection and actual Free Space inventory handoff."""
    original = load_ifc_neutral_scene(model, strict_representations=True)
    scene, diagnostics = prepare_proxies(model, original)
    prepared, checks = prepare_geometry(scene)
    return prepared, (*diagnostics, *checks)


def _id(product):
    """Use the neutral occurrence address, independent of user-facing labels."""
    return f"ifc-object:{product.GlobalId}"


def test_sidecar_uses_unique_export_tag_and_preserves_proxy_body(model):
    """A marked substitute occupies once while an ordinary building proxy stays physical."""
    owner = _product(model, 0.)
    owner.Tag = "original-chair"
    other = _product(model, 2., kind="IfcBuildingElementProxy")
    proxy = _proxy(model, owner.Tag)
    scene, rows = _checked(model)
    assert not any(row.level == "red" for row in rows)
    choice = geometry_choice(scene, _id(owner), "physical_occupancy")
    assert choice.selected_source == _id(proxy) and choice.representation == "GeneratedProxy"
    target = next(item for item in scene.source_objects if item.id == _id(proxy))
    assert target.provenance["native_representation_identifier"] == "Body"
    assert target.provenance["exact_selected_representation_refs"] == (
        f"ifc-step:{proxy.Representation.Representations[0].id()}",)
    records = analysis_scene_view(scene)["physical_occupancy"]
    assert sorted(row["id"] for row in records) == sorted((_id(proxy), _id(other)))


@pytest.mark.parametrize("fault", ["missing", "unresolved", "tag_collision", "conflict"])
def test_unknown_or_ambiguous_original_is_red(model, fault):
    """A later owner declaration cannot hide an earlier incompatible assignment."""
    first, second = _product(model, 0.), _product(model, 2.)
    if fault == "tag_collision":
        second.Tag = first.GlobalId
    value = {"missing": None, "unresolved": "unknown-owner"}.get(fault, first.GlobalId)
    proxy = _proxy(model, value)
    if fault == "conflict":
        _property(model, proxy, "OM_AnalysisProxy", "OM_SourceGlobalId", second.GlobalId)
    _, rows = _checked(model)
    assert any(row.level == "red" and _id(proxy) in row.objects for row in rows)


@pytest.mark.parametrize("fault", ["wrong_role", "ambiguous", "conflicting_kind"])
def test_bad_candidate_requires_verified_original(model, fault):
    """A bad or duplicate substitute is recoverable only through the real original."""
    owner = _product(model, 0.)
    proxy = _proxy(model, owner.GlobalId, role="body_geometry" if fault == "wrong_role"
                   else "physical_occupancy_substitute")
    if fault == "ambiguous":
        _proxy(model, owner.GlobalId)
    elif fault == "conflicting_kind":
        for kind in ("Body", "MassPatch"):
            _property(model, proxy, "OM_AnalysisProxy", "OM_ProxyKind", kind)
    scene, rows = _checked(model)
    assert not any(row.level == "red" for row in rows)
    assert any(row.level == "yellow" and row.selected == "Body" and _id(owner) in row.objects
               for row in rows)
    assert [r["id"] for r in analysis_scene_view(scene)["physical_occupancy"]] == [_id(owner)]


@pytest.mark.parametrize("fault,expected", [("none", "green"), ("proxy", "yellow"), ("both", "red")])
def test_one_shared_proxy_or_all_originals(model, fault, expected):
    """Check every owner when an explicitly shared substitute is unavailable."""
    owners = _product(model, 0.), _product(model, 2., mesh=fault != "both")
    proxy = _proxy(model, [obj.GlobalId for obj in owners], mesh=fault == "none",
                   role="physical_occupancy_substitute")
    scene, rows = _checked(model)
    keys = {_id(obj) for obj in owners}
    assert any(r.rule == "occupancy" and r.level == expected and set(r.objects) == keys for r in rows)
    if expected == "red":
        assert all(geometry_choice(scene, key, "physical_occupancy").selected_source is None for key in keys)
    else:
        records = analysis_scene_view(scene)["physical_occupancy"]
        assert sorted(r["id"] for r in records) == ([_id(proxy)] if fault == "none" else sorted(keys))


def test_selected_support_invalidates_mixed_shared_proxy(model, tmp_path):
    """The slab leaves occupancy while the chair must keep its qualified original footprint."""
    source = tmp_path / "mixed.ifc"
    _write_room(model, source)
    chair = model.by_type("IfcFurniture")[0]
    support, = model.by_type("IfcSlab")
    proxy = _proxy(model, [chair.GlobalId, support.GlobalId])
    model.write(str(source))
    batch = run_ifc_batch(source, intended_domain=_confirm(source),
                          cache_directory=tmp_path / "cache", spacing_m=1.)
    assert batch.status == "completed", batch.error
    row, = [r for r in batch.report.items if r.rule == "occupancy" and _id(chair) in r.objects]
    assert row.level == "yellow" and row.selected == "Body"
    inventory = {item["id"] for item in batch.outputs["free_space"][1].physical_occupancy}
    assert _id(chair) in inventory and {_id(proxy), _id(support)}.isdisjoint(inventory)
