"""Keep the file preflight and Free Space aligned on physical IFC products."""

from ..adapters.ifc_evidence_preflight import inspect_ifc, run_ifc_batch
from .test_ifc_evidence_jobs import _check_room, _confirm, _write_room
from .test_isovist_scene import create_entity, model


def test_file_references_do_not_add_mass_or_hide_assembly_members(tmp_path, model):
    """Retain the two occupied chair cells and all 47 free observations."""
    source = tmp_path / "references.ifc"
    _write_room(model, source)
    references = [create_entity(model, ifc_class=kind) for kind in (
        "IfcAnnotation", "IfcVirtualElement", "IfcVoidingFeature", "IfcElementAssembly")]
    chair = model.by_type("IfcFurniture")[0]
    model.createIfcRelAggregates(RelatingObject=references[-1], RelatedObjects=[chair])

    # A virtual boundary with a Body covering the room would erase every free
    # cell if the actual producer treated its mesh as a second physical slab.
    virtual = create_entity(model, ifc_class="IfcVirtualElement")
    virtual.Representation = model.by_type("IfcSlab")[0].Representation
    references.append(virtual)
    model.write(str(source))
    result = run_ifc_batch(source, intended_domain=_confirm(source), cache_directory=tmp_path / "cache")
    _check_room(result, cached=False)
    owners = [ref for item in result.report.items if item.rule == "occupancy" for ref in item.objects]
    assert owners.count("ifc-object:" + chair.GlobalId) == 1
    assert set(owners).isdisjoint("ifc-object:" + item.GlobalId for item in references)


def test_missing_physical_bodies_still_block_file_occupancy(tmp_path, model):
    """Require physical children, ordinary proxies and unrepresented leaf assemblies."""
    source = tmp_path / "missing.ifc"
    _write_room(model, source)
    missing = [create_entity(model, ifc_class=kind, name="IfcVirtualElement") for kind in (
        "IfcBuildingElementProxy", "IfcProxy", "IfcElementAssembly", "IfcPlate")]
    assembly = create_entity(model, ifc_class="IfcElementAssembly")
    model.createIfcRelAggregates(RelatingObject=assembly, RelatedObjects=[missing[-1]])
    # A relationship containing only a virtual child supplies no physical evidence.
    empty = create_entity(model, ifc_class="IfcElementAssembly")
    virtual = create_entity(model, ifc_class="IfcVirtualElement")
    model.createIfcRelAggregates(RelatingObject=empty, RelatedObjects=[virtual])
    missing.append(empty)
    model.write(str(source))
    report = inspect_ifc(source, intended_domain=_confirm(source)).report
    assert not report.can_run
    failed = {ref for item in report.items if item.rule == "occupancy" and item.level == "red"
              for ref in item.objects}
    assert {"ifc-object:" + item.GlobalId for item in missing} == failed
