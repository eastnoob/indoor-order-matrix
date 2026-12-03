"""Lightweight runner handoff controls; real IFC acceptance is recorded separately."""

from dataclasses import replace
import json
from types import SimpleNamespace

import pytest

from features.group_form_scale import FormScaleRecipe
from features.group_form_scale_scene_input import form_scale_scene_inputs_from_retained_facts
from features.scene_contract import AuthoredGroup
from features.scene_contract import UncertaintyRecord
from scripts.design.group_level import run_group_form_scale_ifc as runner


class ForbiddenBody:
    """Expose an original Body whose geometry must never be inspected by this runner."""

    RepresentationIdentifier = "Body"

    @property
    def Items(self):
        """Fail if the runner tries to inspect original Body source geometry."""
        raise AssertionError("original Body must never be read")


def arithmetic_mesh():
    """Provide an analytic rectangular surface independent of peer worker test APIs."""
    return SimpleNamespace(
        vertices=((0., 0., 0.), (4., 0., 0.), (4., 2., 0.), (0., 2., 0.),
                  (0., 0., 3.), (4., 0., 3.), (4., 2., 3.), (0., 2., 3.)),
        triangle_indices=((0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7),
                          (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5),
                          (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)))


def configured():
    """Provide every engineering control explicitly for a small arithmetic fixture."""
    return FormScaleRecipe(8, 4, 7, 1e-10, 1e-9, 1000, 1e-10, 1e-6)


def fake_rep(step, identifier):
    """Create a direct triangular source representation with an explicit identity context."""
    mesh = arithmetic_mesh()
    faces = [SimpleNamespace(CoordIndex=tuple(index + 1 for index in face),
                             InnerCoordIndices=None) for face in mesh.triangle_indices]
    part = SimpleNamespace(id=lambda: step * 100, is_a=lambda: "IfcPolygonalFaceSet",
                           Coordinates=SimpleNamespace(CoordList=tuple(tuple(value * 1000 for value in point)
                                                                       for point in mesh.vertices)),
                           Faces=faces, PnIndex=None)
    context = SimpleNamespace(WorldCoordinateSystem=SimpleNamespace(
        Location=SimpleNamespace(Coordinates=(0, 0, 0)),
        Axis=SimpleNamespace(DirectionRatios=(0, 0, 1)),
        RefDirection=SimpleNamespace(DirectionRatios=(1, 0, 0))), id=lambda: 8)
    return SimpleNamespace(id=lambda: step, RepresentationIdentifier=identifier,
                           RepresentationType="Tessellation", ContextOfItems=context, Items=[part])


def fake_source(monkeypatch, *, second_analysis_failure=False, missing_member=False):
    """Inject source metadata boundaries without loading the large real IFC."""
    reps = [fake_rep(11, "Analysis"), ForbiddenBody(), fake_rep(13, "Analysis")]
    product = SimpleNamespace(GlobalId="a", Name="not a function label",
                              Representation=SimpleNamespace(Representations=reps),
                              is_a=lambda: "IfcFurniture")
    groups = (AuthoredGroup("A", "source:A", ("ifc-object:a", "ifc-object:missing") if missing_member
                            else ("ifc-object:a",), group_role="furniture_group"),)
    source = SimpleNamespace(schema="IFC4", by_type=lambda kind: [product] if kind == "IfcProduct" else [])
    calls = []
    reader = runner.read_exact_analysis_part
    def extract(part, **kwargs):
        """Observe selected source parts while exercising the actual exact reader."""
        calls.append(int(kwargs["representation_ref"].split(":")[-1]))
        if second_analysis_failure and calls[-1] == 13:
            raise ValueError("test:unsupported source part")
        return reader(part, **kwargs)
    monkeypatch.setattr(runner, "_native_group_records", lambda _: groups)
    monkeypatch.setattr(runner, "_native_length_unit", lambda _: ("mm", .001, True, {"scale_to_metres": .001}))
    monkeypatch.setattr(runner, "_native_source_id", lambda item: item.GlobalId)
    monkeypatch.setattr(runner, "_native_container_type_facts", lambda _: ((), None, "ifc-type:real-ref"))
    monkeypatch.setattr(runner, "read_exact_analysis_part", extract)
    monkeypatch.setattr(runner, "_native_world_transform", lambda *_: (
        ((1, 0, 0, 100), (0, 1, 0, 200), (0, 0, 1, 300), (0, 0, 0, 1)), None))
    return source, calls


def extract_fixture(source):
    """Select every fixture group in an explicit common frame with explicit up."""
    return runner.extract_scene(source, ifc_module=object(), group_limit=None, all_groups=True,
                                frame="fixture-world", up=(0., 0., 1.), up_source="test:explicit-up")


def test_exact_analysis_all_parts_without_body_fallback(monkeypatch):
    """All Analysis parts contribute; original Body geometry is never read."""
    source, calls = fake_source(monkeypatch)
    scene, qualification, facts = extract_fixture(source)
    groups, members = form_scale_scene_inputs_from_retained_facts(scene, geometry_qualification=qualification)
    assert calls == [11, 13]
    assert groups[0].group_role == "furniture_group"
    assert len(members["ifc-object:a"].meshes) == 2
    assert members["ifc-object:a"].complete
    assert facts["selected_group_ids"] == ["A"]
    assert members["ifc-object:a"].type_ref == "ifc-type:real-ref"
    assert members["ifc-object:a"].variant_ref is None
    original, substitute = {item.id: item for item in scene.source_objects}.values()
    assert original.id == "ifc-object:a" and original.geometry_refs == ()
    assert original.group_refs == ("A",) and original.type_ref == "ifc-type:real-ref"
    assert substitute.id == "ifc-object:a:analysis" and substitute.source_role == "analysis_substitute"
    assert substitute.geometry_refs == tuple(mesh.id for mesh in members[original.id].meshes)
    assert substitute.group_refs == ()
    assert substitute.factual_properties["OM_AnalysisRepresentation"]["OM_SourceGlobalId"] == "a"
    assert qualification[original.id]["original_member_id"] == original.id
    assert qualification[original.id]["substitute_object_id"] == substitute.id
    assert qualification[original.id]["consumer"] == "group_form_scale"
    assert qualification[original.id]["substitute_kind"] == "MassPatch"
    assert qualification[original.id]["analysis_role"] == "analysis_geometry_substitute"
    assert qualification[original.id]["representation_identifier"] == "Analysis"
    assert qualification[original.id]["overlap_policy"] == "source-surfaces-retain-overlap/v1"
    assert qualification[original.id]["version"] == "exact-analysis-source-triangles-world/v3"
    assert {original.id, "a", substitute.id, "ifc-step:11", "ifc-step:1100", "ifc-step:13", "ifc-step:1300"} <= set(qualification[original.id]["source_refs"])


def test_source_units_and_complete_placement_are_applied_once(monkeypatch):
    """Source millimetres are converted before applying the metre placement once."""
    source, _ = fake_source(monkeypatch)
    scene, qualification, _ = extract_fixture(source)
    _, members = form_scale_scene_inputs_from_retained_facts(scene, geometry_qualification=qualification)
    mesh = members["ifc-object:a"].meshes[0]
    expected = tuple((point[0] + 100, point[1] + 200, point[2] + 300)
                     for point in arithmetic_mesh().vertices)
    assert mesh.vertices == expected
    assert mesh.units == "m"
    assert scene.source_objects[0].world_transform[0][3] == 100
    assert qualification["ifc-object:a"]["coordinate_space"] == "world"


def test_failed_part_and_missing_source_keep_original_members(monkeypatch):
    """A failed Analysis part never shrinks membership or advertises complete geometry."""
    source, calls = fake_source(monkeypatch, second_analysis_failure=True, missing_member=True)
    scene, qualification, facts = extract_fixture(source)
    groups, members = form_scale_scene_inputs_from_retained_facts(scene, geometry_qualification=qualification)
    assert calls == [11, 13]
    assert groups[0].member_refs == ("ifc-object:a", "ifc-object:missing")
    assert len(members) == 2 and not members["ifc-object:a"].complete
    assert len(members["ifc-object:a"].meshes) == 1
    assert members["ifc-object:a"].provenance.get("form_scale_geometry_failure")
    assert not members["ifc-object:missing"].complete
    assert "form_scale_geometry_failure" not in members["ifc-object:missing"].provenance
    assert facts["missing_original_member_ids"] == ["ifc-object:missing"]


def test_no_analysis_does_not_use_body(monkeypatch):
    """Missing Analysis remains unavailable even when the original Body exists."""
    source, calls = fake_source(monkeypatch)
    source.by_type("IfcProduct")[0].Representation.Representations[:] = [ForbiddenBody()]
    scene, qualification, _ = extract_fixture(source)
    _, members = form_scale_scene_inputs_from_retained_facts(scene, geometry_qualification=qualification)
    assert calls == []
    assert members["ifc-object:a"].meshes == ()
    assert not members["ifc-object:a"].complete
    assert "form_scale_geometry_failure" not in members["ifc-object:a"].provenance


def cli_arguments():
    """Supply the complete explicit recipe required by the public command."""
    return ["--group-limit", "2", "--sample-count", "8", "--yaw-steps", "4",
            "--sampling-seed", "7", "--point-validation-tolerance", "1e-10",
            "--transport-tolerance", "1e-9", "--transport-max-iterations", "1000",
            "--rectangle-area-relative-tolerance", "1e-10", "--dimension-tolerance-m", "1e-6",
            "--up", "0", "0", "1", "--up-source", "test:explicit-up", "--output-dir", "unused"]


@pytest.mark.parametrize("flag,width", [("--sample-count", 2), ("--yaw-steps", 2),
    ("--sampling-seed", 2), ("--point-validation-tolerance", 2), ("--transport-tolerance", 2),
    ("--transport-max-iterations", 2), ("--rectangle-area-relative-tolerance", 2),
    ("--dimension-tolerance-m", 2), ("--up", 4), ("--up-source", 2), ("--group-limit", 2)])
def test_cli_requires_recipe_up_and_explicit_scope(flag, width):
    """No hidden numerical or all-scene defaults may start a calculation."""
    arguments = cli_arguments()
    index = arguments.index(flag)
    del arguments[index:index + width]
    with pytest.raises(SystemExit):
        runner.build_parser().parse_args(arguments)


def test_small_scene_strict_json_and_cold_warm_kernel_skip(monkeypatch, tmp_path):
    """The executable replay path proves a warm raw receipt avoids numerical recomputation."""
    source, _ = fake_source(monkeypatch)
    scene, qualification, _ = extract_fixture(source)
    groups, members = form_scale_scene_inputs_from_retained_facts(scene, geometry_qualification=qualification)
    groups = (*groups, replace(groups[0], id="B", source_id="source:B"))
    facts = {"sha256": "a" * 64, "bytes": 123, "revision": "sha256:" + "a" * 64}
    result, replay = runner.run_package_replay(groups, members, recipe=configured(),
        up=(0., 0., 1.), up_source="test:explicit-up", scene=scene,
        frame="fixture-world", source_identity=facts, cache_path=tmp_path / "cache.json")
    assert replay["cold_cache_hit"] is False
    assert replay["cold_kernel_call_count"] == 1
    assert replay["warm_cache_hit"] is True
    assert replay["warm_kernel_call_count"] == 0
    assert replay["same_payload_fingerprint"] is True
    assert result["processed_output"] is None
    json.dumps(runner.serialize_evidence_package_output(result["raw_output"]), allow_nan=False)
    runner._write_json(tmp_path / "report.json", runner._coverage(result))
    assert json.loads((tmp_path / "report.json").read_text())["requested_member_rows"] == 1


def test_plot_draws_separate_substitute_owner_and_labels_proxy_extents(monkeypatch, tmp_path):
    """Empty original geometry cannot hide the selected substitute in the sample overlay."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot  # noqa: F401
    from matplotlib.axes import Axes

    source, _ = fake_source(monkeypatch)
    scene, qualification, _ = extract_fixture(source)
    groups, members = form_scale_scene_inputs_from_retained_facts(scene, geometry_qualification=qualification)
    identity = {"sha256": "a" * 64, "bytes": 123, "revision": "sha256:" + "a" * 64}
    result, _ = runner.run_package_replay(groups, members, recipe=configured(),
        up=(0., 0., 1.), up_source="test:explicit-up", scene=scene,
        frame="fixture-world", source_identity=identity, cache_path=tmp_path / "cache.json")
    observed = []
    original_scatter = Axes.scatter
    def observe_scatter(self, x, y, **kwargs):
        """Observe plotted vertex/sample coverage without treating a fixture as real evidence."""
        observed.append(len(x))
        return original_scatter(self, x, y, **kwargs)
    monkeypatch.setattr(Axes, "scatter", observe_scatter)
    view = runner._plot(scene, result, recipe=configured(), source_identity=identity, path=tmp_path / "control.png")
    substitute_vertex_count = sum(len(mesh.vertices) for mesh in members["ifc-object:a"].meshes)
    assert observed.count(substitute_vertex_count) == 2
    assert view["analysis_layer"].startswith("all extracted world/metre Analysis substitute")
    assert view["dimension_scope"].startswith("complete selected Analysis substitute extents")
    assert view["dimension_table"][0][1] == "ifc-object:a"
    assert len(view["dimension_table"]) == 1 and (tmp_path / "control.png").is_file()


def test_report_writer_rejects_nonfinite_values(tmp_path):
    """A failed numerical quantity cannot silently become nonstandard JSON evidence."""
    with pytest.raises(ValueError, match="Out of range float values"):
        runner._write_json(tmp_path / "invalid.json", {"measurement": float("nan")})


def test_exact_source_surface_accounts_for_every_positive_face_and_dimension_vertex():
    """Keep a tiny positive surface, alias exact duplicates, and preserve zero-face extrema."""
    part = fake_rep(11, "Analysis").Items[0]
    part.Coordinates.CoordList = ((0., 0., 0.), (1., 0., 0.), (0., 1., 0.),
                                 (0., 0., 8.), (0., 0., 99.), (1e-12, 0., 0.), (0., 1e-12, 0.))
    part.Faces = [SimpleNamespace(CoordIndex=indices, InnerCoordIndices=None)
                  for indices in ((1, 2, 3), (3, 2, 1), (1, 1, 4), (1, 6, 7))]
    identity = ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))
    mesh, audit = runner.read_exact_analysis_part(part, source_id="original", representation_ref="ifc-step:11",
                                             length_scale=1., world_transform=identity)
    assert len(mesh.triangle_indices) == 2
    assert max(point[2] for point in mesh.vertices) == 8
    assert len(mesh.vertices) == 6
    assert audit["source_face_count"] == 4
    assert audit["exact_zero_face_numbers"] == [3]
    assert audit["exact_duplicate_aliases"] == {"2": 1}
    assert audit["source_positive_face_instance_count"] == 3
    assert audit["retained_triangle_count"] == 2
    assert audit["unreferenced_coordinate_numbers"] == [5]
    assert audit["overlap_policy"] == "source-surfaces-retain-overlap/v1"
    assert mesh.tessellation_settings["representation_identifier"] == "Analysis"
    assert mesh.tessellation_settings["overlap_policy"] == audit["overlap_policy"]


def test_positive_internal_overlap_remains_in_substitute_source_surface():
    """An internal coplanar triangle stays in the source area measure without a union."""
    part = fake_rep(11, "Analysis").Items[0]
    part.Coordinates.CoordList = ((0., 0., 0.), (2., 0., 0.), (0., 2., 0.),
                                 (.25, .25, 0.), (1.25, .25, 0.), (.25, 1.25, 0.))
    part.Faces = [SimpleNamespace(CoordIndex=indices, InnerCoordIndices=None) for indices in ((1, 2, 3), (4, 5, 6))]
    identity = ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))
    mesh, audit = runner.read_exact_analysis_part(part, source_id="original", representation_ref="ifc-step:11",
                                                 length_scale=1., world_transform=identity)
    assert mesh.triangle_indices == ((0, 1, 2), (3, 4, 5))
    assert audit["retained_triangle_count"] == audit["source_positive_face_instance_count"] == 2
    assert audit["exact_duplicate_aliases"] == {} and audit["exact_zero_face_numbers"] == []


@pytest.mark.parametrize("unsupported", ["nontriangle", "holes", "PnIndex", "mapped"])
def test_unsupported_source_never_falls_back_to_native(monkeypatch, unsupported):
    """A source outside the bounded reader remains an incomplete original member."""
    source, _ = fake_source(monkeypatch)
    rep = source.by_type("IfcProduct")[0].Representation.Representations[0]
    part = rep.Items[0]
    if unsupported == "nontriangle":
        part.Faces[0].CoordIndex = (1, 2, 3, 4)
    elif unsupported == "holes":
        part.Faces[0].InnerCoordIndices = ((1, 2, 3),)
    elif unsupported == "PnIndex":
        part.PnIndex = (1, 2, 3)
    else:
        part.is_a = lambda: "IfcMappedItem"
    scene, qualification, _ = extract_fixture(source)
    _, members = form_scale_scene_inputs_from_retained_facts(scene, geometry_qualification=qualification)
    assert not members["ifc-object:a"].complete


def test_multiple_parts_in_one_analysis_preserve_every_part(monkeypatch):
    """A complete representation can contain several independently audited source parts."""
    source, _ = fake_source(monkeypatch)
    representations = source.by_type("IfcProduct")[0].Representation.Representations
    representations[:] = [representations[0]]
    representations[0].Items.append(fake_rep(14, "Analysis").Items[0])
    scene, qualification, facts = extract_fixture(source)
    _, members = form_scale_scene_inputs_from_retained_facts(scene, geometry_qualification=qualification)
    assert members["ifc-object:a"].complete
    assert len(members["ifc-object:a"].meshes) == 2
    assert facts["member_extraction"]["ifc-object:a"]["selected_analysis_count"] == 1
    assert facts["member_extraction"]["ifc-object:a"]["extracted_part_count"] == 2


def test_source_basis_rotation_is_applied_before_metre_translation(monkeypatch):
    """A nonidentity product basis rotates source metres before its metre translation."""
    source, _ = fake_source(monkeypatch)
    monkeypatch.setattr(runner, "_native_world_transform", lambda *_: (
        ((0, -1, 0, 100), (1, 0, 0, 200), (0, 0, 1, 300), (0, 0, 0, 1)), None))
    scene, qualification, _ = extract_fixture(source)
    _, members = form_scale_scene_inputs_from_retained_facts(scene, geometry_qualification=qualification)
    assert members["ifc-object:a"].meshes[0].vertices == tuple(
        (-point[1] + 100, point[0] + 200, point[2] + 300) for point in arithmetic_mesh().vertices)


@pytest.mark.parametrize("failure", ["placement", "context"])
def test_unqualified_placement_or_context_never_becomes_complete(monkeypatch, failure):
    """An unresolved placement or unsupported WCS cannot use an identity geometry fallback."""
    source, _ = fake_source(monkeypatch)
    if failure == "placement":
        error = UncertaintyRecord("invalid_ifc_placement", "test placement failure", ("a",), "test", "warning")
        monkeypatch.setattr(runner, "_native_world_transform", lambda *_: (
            ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)), error))
    else:
        for rep in source.by_type("IfcProduct")[0].Representation.Representations:
            if rep.RepresentationIdentifier != "Analysis":
                continue
            rep.ContextOfItems.WorldCoordinateSystem.Location.Coordinates = (10, 0, 0)
    scene, qualification, _ = extract_fixture(source)
    _, members = form_scale_scene_inputs_from_retained_facts(scene, geometry_qualification=qualification)
    assert not members["ifc-object:a"].complete
    assert members["ifc-object:a"].meshes == ()


def test_positive_surface_lost_by_world_rounding_is_explicitly_incomplete():
    """Finite placement arithmetic cannot silently qualify a collapsed positive source triangle."""
    part = fake_rep(11, "Analysis").Items[0]
    part.Coordinates.CoordList = ((0., 0., 0.), (1., 0., 0.), (0., 1., 0.))
    part.Faces = [SimpleNamespace(CoordIndex=(1, 2, 3), InnerCoordIndices=None)]
    transform = ((1, 0, 0, 1e16), (0, 1, 0, 1e16), (0, 0, 1, 0), (0, 0, 0, 1))
    with pytest.raises(ValueError, match="positive source triangle became numerically degenerate"):
        runner.read_exact_analysis_part(part, source_id="original", representation_ref="ifc-step:11",
                                    length_scale=1., world_transform=transform)


def native_family_occurrence(key, type_id, *labels):
    """Provide explicit IFC property definition and optional occurrence-type references."""
    relating_type = SimpleNamespace(GlobalId=type_id) if type_id is not None else None
    relations = [SimpleNamespace(RelatingType=relating_type)] if relating_type is not None else []
    props = [SimpleNamespace(Name="TypeFamilyId", NominalValue=SimpleNamespace(wrappedValue=label),
                             id=lambda: 100 + i) for i, label in enumerate(labels)]
    pset = SimpleNamespace(Name="OM_Layout", is_a=lambda: "IfcPropertySet", id=lambda: 51, HasProperties=props)
    return SimpleNamespace(GlobalId=key, IsTypedBy=relations,
                           IsDefinedBy=[SimpleNamespace(RelatingPropertyDefinition=pset)])


def test_native_family_mapping_uses_qualified_refs_and_quarantines_conflicts():
    """A source with conflicting labels neither identifies nor merges those families."""
    members = [
        native_family_occurrence("a", "chair", "CozyChair"),
        native_family_occurrence("b", "chair"),
        native_family_occurrence("c", None, "CozyChair"),
        native_family_occurrence("d", "bad", "WrongOne"),
        native_family_occurrence("e", "bad", "WrongTwo"),
        native_family_occurrence("f", "table", "CoffeeTable"),
        native_family_occurrence("g", None, "Unverified"),
        native_family_occurrence("h", None, "WrongOne"),
    ]
    facts = runner._native_family_facts({e.GlobalId: e for e in members}, "source-revision")
    assert {facts[key]["family_id"] for key in ("a", "b", "c")} == {"CozyChair"}
    assert facts["f"]["family_id"] == "CoffeeTable"
    assert facts["d"]["status"] == facts["e"]["status"] == facts["h"]["status"] == "conflict"
    assert facts["g"]["status"] == "missing"


def test_native_labels_mode_keeps_family_without_reading_analysis(monkeypatch):
    """The IFC entry still emits group/member identity and never opens Analysis faces."""
    source, calls = fake_source(monkeypatch)
    product = source.by_type("IfcProduct")[0]
    facts = native_family_occurrence("a", "real-ref", "CozyChair")
    product.IsTypedBy, product.IsDefinedBy = facts.IsTypedBy, facts.IsDefinedBy
    scene, qualification, extraction = runner.extract_scene(
        source, ifc_module=object(), group_limit=None, all_groups=True, frame="fixture-world", up=(0., 0., 1.),
        up_source="test:up", family_namespace="source-revision", numeric_mode="labels")
    groups, members = form_scale_scene_inputs_from_retained_facts(scene, geometry_qualification=qualification)
    assert calls == [] and not scene.geometries and len(groups) == 1
    assert members["ifc-object:a"].provenance["form_scale_family"]["family_id"] == "CozyChair"
    assert extraction["member_extraction"]["ifc-object:a"]["status"] == "not_evaluated"
