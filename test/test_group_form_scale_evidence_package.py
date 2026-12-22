"""Publication controls for form/scale arithmetic, not real IFC acceptance."""

from dataclasses import replace
import json
import math

import pytest

from features import group_form_scale_evidence_package as package
from features.field_core import (
    EvidenceChannelReference, EvidencePackageChannelReference, EvidencePackageDependency,
    FieldQuery, FieldResultStatus, serialize_evidence_package_output,
)
from features.group_form_scale_scene_input import form_scale_scene_inputs_from_retained_facts
from features.scene_contract import AnalysisContext, AnalysisPlane, NeutralSceneV2, SourceObject, UncertaintyRecord
from .test_group_form_scale import geometry, group, recipe


PLANE = AnalysisPlane("control", (0, 0, 0), ((1, 0, 0), (0, 1, 0), (0, 0, 1)), "control-plane")
QUERY = FieldQuery(frame="control-world", plane=PLANE.to_dict(), revision="1")
SOURCE = {"id": "arithmetic-source", "sha256": "a" * 64, "bytes": 128}
PAIR = '["A","B"]'


def qualification(member):
    """Identify the exact Analysis substitute meshes whose world placement was already applied."""
    return dict(geometry_refs=[mesh.id for mesh in member.meshes],
                representation_refs=[mesh.source_representation_id for mesh in member.meshes],
                representation_identifier="Analysis", consumer="group_form_scale", substitute_kind="MassPatch",
                analysis_role="analysis_geometry_substitute", original_member_id=member.member_id,
                substitute_object_id=f"{member.member_id}:analysis", overlap_policy=package.kernel.OVERLAP_POLICY,
                complete=member.complete,
                coordinate_space="world", transform_applied=True, frame=QUERY.frame,
                source_refs=list(member.source_refs), method="arithmetic-control", version="1",
                geometry_error={"status": "unknown", "reason": "exact input control; no IFC error claim"})


def qualified(member):
    """Add explicit source-handoff qualification to a mathematical control."""
    return replace(member, variant_ref=None, provenance={
        "geometry_qualification": qualification(member),
        "source_object": {"id": member.member_id, "source_id": member.source_refs[0]}})


def run(*, groups=None, members=None, configured=None, parameter_sources=None, **kwargs):
    """Run a small explicit pair with every execution source declared."""
    groups = (group("A", "a"), group("B", "b")) if groups is None else groups
    members = {"a": qualified(geometry("a")), "b": qualified(geometry("b", scale=2))} if members is None else members
    sources = {spec.name: "test:explicit-control" for spec in package.PARAMETER_SCHEMA.specs}
    return package.run_group_form_scale_package_from_retained_facts(
        groups, members, up=(0., 0., 1.), recipe=configured or recipe(),
        parameter_sources=sources if parameter_sources is None else parameter_sources,
        query=kwargs.pop("query", QUERY), source_identity=kwargs.pop("source_identity", SOURCE),
        package_planes=(PLANE,), **kwargs)


def channel(result, name, target=PAIR):
    """Find one actual published channel by target and name."""
    return next(item for item in result["raw_output"].outputs
                if item.target["id"] == target and item.channel == name)


def test_typed_plane_and_mapping_plane_share_verified_warm_receipt(tmp_path, monkeypatch):
    """Typed query planes survive JSON readback without bypassing source checks."""
    cache = tmp_path / "typed-plane.json"
    cold = run(cache_path=cache, query=replace(QUERY, plane=PLANE))

    def forbidden(*args, **kwargs):
        """A verified representation-only change must reuse the saved computation."""
        raise AssertionError("warm readback unexpectedly recalculated Form")

    monkeypatch.setattr(package.kernel, "calculate_group_form_scale", forbidden)
    warm = run(cache_path=cache, query=QUERY, require_raw_cache_hit=True)
    assert warm["cache_hit"] is True
    assert warm["raw_output"] == cold["raw_output"]
    typed_warm = run(cache_path=cache, query=replace(QUERY, plane=PLANE), require_raw_cache_hit=True)
    assert typed_warm["cache_hit"] and typed_warm["raw_output"] == cold["raw_output"]
    with pytest.raises(ValueError, match="current raw cache hit"):
        run(cache_path=cache, query=QUERY, source_identity={**SOURCE, "sha256": "b" * 64},
            require_raw_cache_hit=True)


def test_exact_channels_and_scalar_df_contract():
    """Keep original groups public and all member relationships nested in pairs."""
    result = run(groups=(group("B", "b"), group("A", "a", "shared")),
                 members={key: qualified(geometry(key, scale=scale)) for key, scale in
                          (("a", 1), ("shared", 1), ("b", 2))})
    raw = result["raw_output"]
    assert (raw.package_id, raw.output_function, raw.output_function_version) == (
        "group_form_scale", "describe_group_form_scale", "3")
    assert {item.channel for item in raw.outputs} == set(package.CHANNELS)
    assert len(raw.outputs) == 6
    assert {item.target["kind"] for item in raw.outputs} == {"furniture_group", "furniture_group_pair"}
    df = channel(result, "group_member_form_difference")
    assert isinstance(df.observation, float)
    assert df.observation == pytest.approx(0, abs=1e-12)
    assert df.scale.value_range == (0., math.sqrt(2))
    assert df.scale.endpoint_meanings
    assert df.scale.scale_id == "group-form-scale.member-form-emd/v2"
    assert df.provenance["representation_source"]["overlap_policy"] == package.kernel.OVERLAP_POLICY
    composition = channel(result, "composition_comparison")
    assert composition.scale.scale_id == "group-form-scale.composition-comparison/v3"
    assert composition.observation["schema"] == "group-form-scale-observations/v3"
    relations = channel(result, "member_form_scale_relations")
    assert len(relations.observation["relations"]) == 2
    assert all(row["rH"]["value"] == 2 for row in relations.observation["relations"])
    assert relations.scale.value_range is None
    assert all(isinstance(ref, EvidenceChannelReference) for item in raw.outputs for ref in item.derived_from)
    assert all(ref.channel == "form_scale_input" for item in raw.outputs for ref in item.derived_from)
    json.dumps(serialize_evidence_package_output(raw), allow_nan=False)


def test_missing_member_preserves_denominator_and_independent_dimensions():
    """Unknown Analysis substitute nulls full DF while preserving the full Cartesian explanation."""
    result = run(groups=(group("A", "a", "missing"), group("B", "b")))
    assert channel(result, "group_member_form_difference").observation is None
    rows = channel(result, "member_form_scale_relations").observation["relations"]
    assert len(rows) == 2
    missing = next(row for row in rows if row["member_a"] == "missing")
    assert missing["H_A"]["status"] == "not_available"
    assert missing["H_B"]["value"] == 6
    assert channel(result, "group_description", "A").observation["member_count"] == 2


def test_raw_cache_hit_skips_kernel_and_recipe_change_invalidates(tmp_path, monkeypatch):
    """Reuse requires exact current source and parameters before skipping numerical work."""
    cache = tmp_path / "raw.json"
    first = run(cache_path=cache)
    original = package.kernel.calculate_group_form_scale
    def forbidden(*args, **kwargs):
        """Make an accidental recomputation on warm hit observable."""
        raise AssertionError("kernel executed during cache hit")
    monkeypatch.setattr(package.kernel, "calculate_group_form_scale", forbidden)
    second = run(cache_path=cache)
    assert second["cache_hit"] and second["raw_output"] == first["raw_output"]
    monkeypatch.setattr(package.kernel, "calculate_group_form_scale", original)
    third = run(cache_path=cache, configured=recipe(sample_count=40))
    assert not third["cache_hit"] and third["cache_key"] != first["cache_key"]
    assert third["processed_output"] is None


def test_legacy_v2_raw_cache_cannot_supply_current_composition(tmp_path, monkeypatch):
    """The changed composition contract invalidates a genuine prior-version package receipt."""
    cache = tmp_path / "raw.json"
    with monkeypatch.context() as legacy:
        legacy.setattr(package, "OUTPUT_FUNCTION_VERSION", "2")
        legacy.setattr(package, "OBSERVATION_SCHEMA", "group-form-scale-observations/v2")
        prior = run(cache_path=cache)
    original = package.kernel.calculate_group_form_scale
    calls = []

    def counted(*args, **kwargs):
        """Record whether the current contract actually recomputes the prior receipt."""
        calls.append(True)
        return original(*args, **kwargs)

    monkeypatch.setattr(package.kernel, "calculate_group_form_scale", counted)
    current = run(cache_path=cache)
    assert not current["cache_hit"]
    assert len(calls) == 1
    assert current["cache_key"] != prior["cache_key"]
    assert current["raw_output"].output_identity != prior["raw_output"].output_identity
    assert current["raw_output"].output_function_version == "3"


@pytest.mark.parametrize("type_a,type_b,expected", [
    ("chair", "table", "different"),
    ("chair", "chair", "unknown"),
    (None, "table", "unknown"),
])
def test_published_composition_uses_complete_type_counts_without_variants(type_a, type_b, expected):
    """Publication preserves conservative missing facts while exposing proven type differences."""
    members = {"a": qualified(geometry("a", type_ref=type_a)),
               "b": qualified(geometry("b", type_ref=type_b, scale=2))}
    result = run(members=members)
    output = channel(result, "composition_comparison")
    assert output.observation["conclusion"] == expected
    assert output.status == (FieldResultStatus.COMPUTED if expected == "different" else FieldResultStatus.PARTIAL)
    assert channel(result, "group_member_form_difference").observation == pytest.approx(0, abs=1e-12)
    if expected == "different":
        assert output.observation["reason"] == "nominal type multiplicities differ"


def test_optional_standardized_port_preserves_raw_and_normalizes_only_form_values(tmp_path):
    """The processed port is opt-in, independently cached, and never fuses channels."""
    processor = package.build_group_form_scale_standardization_processor()
    result = run(output_processor=processor, cache_path=tmp_path / "raw.json")
    processed = result["processed_output"]
    assert processed is not None and processed.error_code is None
    assert result["processed_cache_hit"] is False
    raw_df = channel(result, "group_member_form_difference")
    normalized = next(item for item in processed.outputs
                      if item.channel == "standardized_group_member_form_difference")
    assert normalized.observation == pytest.approx(raw_df.observation / math.sqrt(2))
    assert normalized.scale.value_range == (0., 1.)
    assert normalized.scale.scale_id == "group-form-scale.member-form-emd-unit-interval/v1"
    relations = channel(result, "member_form_scale_relations")
    standardized_relations = next(item for item in processed.outputs
                                  if item.channel == "standardized_member_form_scale_relations")
    assert standardized_relations.observation["normalization"]["dimensions_and_ratios"] == (
        "preserved in native declared scales")
    for raw_row, std_row in zip(relations.observation["relations"],
                                standardized_relations.observation["relations"]):
        assert std_row["cF"]["value"] == raw_row["cF"]["value"]
        if raw_row["cF"]["status"] == "computed":
            assert std_row["cF_normalized"]["value"] == pytest.approx(
                raw_row["cF"]["value"] / math.sqrt(2))
        assert std_row["rH"] == raw_row["rH"]
        assert std_row["H_A"] == raw_row["H_A"]


def test_standardized_port_has_its_own_cache_identity_and_reuses_without_callback(tmp_path):
    """Changing the processor recipe identity isolates processed cache reuse from raw cache reuse."""
    processor = package.build_group_form_scale_standardization_processor()
    cache = tmp_path / "raw.json"
    first = run(output_processor=processor, cache_path=cache)
    second = run(output_processor=processor, cache_path=cache)
    assert second["cache_hit"] and second["processed_cache_hit"]
    assert second["processed_output"] == first["processed_output"]
    from dataclasses import replace
    def forbidden(*_args, **_kwargs):
        """Make an accidental callback on a processed cache hit observable."""
        raise AssertionError("processed callback executed")
    forbidden_processor = replace(processor, function=forbidden)
    third = run(output_processor=forbidden_processor, cache_path=cache)
    assert third["processed_cache_hit"]


def test_parameter_snapshot_contains_thirteen_actual_explicit_sources():
    """Expose numerical controls and actual source/method context with no hidden defaults."""
    result = run()
    snapshot = result["contract"]["parameter_snapshot"]
    assert len(snapshot["effective_parameters"]) == 13
    assert snapshot["config_schema_version"] == "group-form-scale-parameters/v2"
    assert "geometry_qualification" in snapshot["effective_parameters"]
    assert "body_qualification" not in snapshot["effective_parameters"]
    assert snapshot["effective_parameters"] == snapshot["calculated_parameters"]
    assert set(snapshot["parameter_sources"].values()) == {"test:explicit-control"}
    with pytest.raises((TypeError, ValueError), match="source"):
        run(parameter_sources={})


@pytest.mark.parametrize("change", [
    {"frame": "different-frame"}, {"height_band": [0, 2]}, {"domain_id": "cropped"},
    {"plane": {**PLANE.to_dict(), "origin": [1, 0, 0]}},
])
def test_query_must_bind_full_geometry_and_exact_selected_frame(change):
    """Reject cropped or differently registered geometry instead of reinterpreting it."""
    with pytest.raises(ValueError):
        run(query=replace(QUERY, **change))


def test_unrelated_group_changes_cache_but_not_pair_geometry_source():
    """Full publication scope changes without manufacturing an intrinsic A/B dependency."""
    initial = run()
    expanded = run(groups=(group("A", "a"), group("B", "b"), group("C", "c")),
                   members={"a": qualified(geometry("a")), "b": qualified(geometry("b", scale=2)),
                            "c": qualified(geometry("c", scale=9))})
    assert initial["cache_key"] != expanded["cache_key"]
    for name in ("composition_comparison", "group_member_form_difference", "member_form_scale_relations"):
        a, b = channel(initial, name), channel(expanded, name)
        assert a.observation == b.observation
        assert a.derived_from == b.derived_from


def test_absent_distance_has_explicit_unavailable_context():
    """Absent references do not erase or reweight intrinsic form/scale readings."""
    result = run()
    spatial = channel(result, "spatial_context")
    assert spatial.status == FieldResultStatus.NOT_AVAILABLE
    assert spatial.observation["distances"] == ()
    assert channel(result, "group_member_form_difference").status == FieldResultStatus.COMPUTED


def distance_dependency(*, freshness="fresh", source_identity=SOURCE, source_refs=("source:a", "source:b")):
    """Use the actual existing distance producer on tiny arithmetic polygons."""
    from features.group_distance import (
        GridDescriptor, GroupDistanceInput, GroupProjection, calculate_group_pair_distances,
    )
    from features.group_distance_evidence_package import (
        build_group_distance_source_envelopes, build_group_distance_evidence_package,
    )
    projections = tuple(GroupProjection(identity, ({"exterior": [(x, 0), (x + 1, 0), (x + 1, 1), (x, 1)], "holes": []},),
                                        (source_ref,) if isinstance(source_ref, str) else tuple(source_ref)) for identity, x, source_ref in
                        (("A", 0, source_refs[0]), ("B", 3, source_refs[1])))
    bundle = GroupDistanceInput(source_identity, PLANE.to_dict(), None,
                                GridDescriptor("control-grid", QUERY.frame, (0, 0), 1., 1, 1),
                                projections, None, (), {}, QUERY,
                                {"frame": QUERY.frame, "plane": PLANE.to_dict()}, (0., 0.), {})
    result = calculate_group_pair_distances(bundle)
    output = build_group_distance_evidence_package().evaluate(
        build_group_distance_source_envelopes(result, bundle), package_planes=(PLANE,))
    refs = tuple(EvidencePackageChannelReference(output.package_id, output.output_identity,
                                                 item.target["identity"], item.channel) for item in output.outputs)
    return EvidencePackageDependency(output.package_id, output.output_identity, refs, output, freshness)


def test_fresh_distance_uses_actual_source_members_and_namespace_not_pair_id():
    """Accept current combined distance output through its original field lineage."""
    dependency = distance_dependency()
    result = run(spatial_context=(dependency,))
    spatial = channel(result, "spatial_context")
    assert spatial.status == FieldResultStatus.PARTIAL
    rows = spatial.observation["distances"]
    euclidean = next(row for row in rows if row["reference"]["channel"] == "euclidean_distance")
    assert euclidean["value"]["value"] == 3.
    assert euclidean["binding"]["accepted"]
    assert len([ref for ref in spatial.derived_from if isinstance(ref, EvidencePackageChannelReference)]) == 2
    assert dependency.channels[0].target_identity != PAIR
    assert all(isinstance(ref, EvidenceChannelReference) for name in CHANNELS_INTRINSIC
               for ref in channel(result, name).derived_from)


CHANNELS_INTRINSIC = ("composition_comparison", "group_member_form_difference", "member_form_scale_relations")


@pytest.mark.parametrize("freshness", ["stale", "unavailable"])
def test_old_distance_is_audit_only_and_cannot_change_intrinsic_readings(freshness):
    """Keep reference/status audit while making obsolete numerical context unavailable."""
    baseline = run()
    result = run(spatial_context=(distance_dependency(freshness=freshness),))
    spatial = channel(result, "spatial_context")
    assert spatial.status == FieldResultStatus.NOT_AVAILABLE
    assert all(row["value"] is None and row["status"] == "not_available" for row in spatial.observation["distances"])
    assert all(isinstance(ref, EvidenceChannelReference) for ref in spatial.derived_from)
    for name in CHANNELS_INTRINSIC:
        assert channel(result, name).observation == channel(baseline, name).observation


@pytest.mark.parametrize("changes", [
    {"source_identity": {**SOURCE, "sha256": "b" * 64}},
    {"source_refs": ("wrong-member", "source:b")},
    {"source_identity": {"id": "arithmetic-source"}},
])
def test_fresh_target_names_do_not_prove_source_revision_or_members(changes):
    """Reject nominally fresh but differently registered distance sources."""
    result = run(spatial_context=(distance_dependency(**changes),))
    spatial = channel(result, "spatial_context")
    assert spatial.status == FieldResultStatus.NOT_AVAILABLE
    assert all(row["value"] is None for row in spatial.observation["distances"])
    assert all(not row["binding"]["accepted"] for row in spatial.observation["distances"])


def test_source_revision_change_invalidates_cached_readings(tmp_path):
    """Same display IDs from another document revision cannot reuse a raw receipt."""
    cache = tmp_path / "raw.json"
    first = run(cache_path=cache)
    second = run(cache_path=cache, source_identity={**SOURCE, "sha256": "b" * 64})
    assert not second["cache_hit"] and first["cache_key"] != second["cache_key"]


def test_missing_all_geometry_still_publishes_known_group_count():
    """Structured availability includes the known membership facts rather than erasing them."""
    result = run(members={})
    assert channel(result, "group_description", "A").status == FieldResultStatus.PARTIAL
    assert channel(result, "group_description", "A").observation["member_count"] == 1
    assert channel(result, "group_member_form_difference").observation is None


def test_meshless_unqualified_variant_cannot_claim_same_composition():
    """Nominal qualification is required even when geometry never enters its path."""
    members = {key: package.kernel.MemberGeometry(key, (), "chair", "same-spec", (f"source:{key}",), False, {})
               for key in ("a", "b")}
    with pytest.raises(ValueError, match="variant"):
        run(members=members)


def test_meshless_qualified_nominal_evidence_can_establish_composition():
    """Missing Analysis substitute must not erase independently qualified nominal composition facts."""
    members = {key: package.kernel.MemberGeometry(
        key, (), "chair", "same-spec", (f"source:{key}",), False,
        {"geometry_qualification": {"variant_ref": "same-spec", "variant_qualified": True,
                                "variant_evidence": {"source": f"ifc:type-spec:{key}"}}})
        for key in ("a", "b")}
    result = run(members=members)
    assert channel(result, "composition_comparison").status == FieldResultStatus.COMPUTED
    assert channel(result, "composition_comparison").observation["conclusion"] == "same"
    assert channel(result, "group_member_form_difference").observation is None


def test_distance_binds_original_member_ids_with_rich_geometry_source_refs():
    """Real Analysis substitute provenance may add GlobalId/STEP refs without adding original members."""
    members = {}
    for key in ("a", "b"):
        item = geometry(key)
        refs = (key, f"GlobalId:{key}", f"ifc-step:representation:{key}")
        item = replace(item, source_refs=refs)
        members[key] = replace(qualified(item), provenance={
            "geometry_qualification": qualification(item),
            "source_object": {"id": key, "source_id": f"GlobalId:{key}"}})
    result = run(members=members, spatial_context=(distance_dependency(source_refs=("a", "b")),))
    spatial = channel(result, "spatial_context")
    assert spatial.status == FieldResultStatus.PARTIAL
    assert all(row["binding"]["accepted"] for row in spatial.observation["distances"])


@pytest.mark.parametrize("declared", ["a", "source:a", "ifc-step:representation:a"])
def test_distance_member_binding_cannot_hide_a_missing_original_member(declared):
    """Exact normalized membership is required, never an arbitrary source-ref subset."""
    a = replace(geometry("a"), source_refs=("a", "source:a", "ifc-step:representation:a"))
    result = run(groups=(group("A", "a", "missing"), group("B", "b")),
                 members={"a": qualified(a), "b": qualified(geometry("b"))},
                 spatial_context=(distance_dependency(source_refs=(declared, "b")),))
    spatial = channel(result, "spatial_context")
    assert spatial.status == FieldResultStatus.NOT_AVAILABLE
    assert all(not row["binding"]["accepted"] for row in spatial.observation["distances"])


def test_distance_geometry_reference_is_not_an_original_member_alias():
    """Presence in broad Analysis substitute source_refs does not qualify a representation as a member."""
    a = replace(geometry("a"), source_refs=("a", "ifc-step:representation:a"))
    result = run(members={"a": qualified(a), "b": qualified(geometry("b"))},
                 spatial_context=(distance_dependency(source_refs=("ifc-step:representation:a", "b")),))
    assert channel(result, "spatial_context").status == FieldResultStatus.NOT_AVAILABLE


@pytest.mark.parametrize("refs", [("a", "extra"), ("a", "source:a")])
def test_distance_member_identity_rejects_extra_or_duplicate_aliases(refs):
    """Neither additional identities nor two aliases for one member equal the declared group."""
    result = run(spatial_context=(distance_dependency(source_refs=(refs, "b")),))
    assert channel(result, "spatial_context").status == FieldResultStatus.NOT_AVAILABLE


def test_distance_accepts_complete_explicit_member_aliases():
    """Normalize a complete source-object alias list back to each original member once."""
    result = run(groups=(group("A", "a", "c"), group("B", "b")),
                 members={key: qualified(geometry(key)) for key in ("a", "b", "c")},
                 spatial_context=(distance_dependency(source_refs=(("source:a", "source:c"), "source:b")),))
    spatial = channel(result, "spatial_context")
    assert spatial.status == FieldResultStatus.PARTIAL
    assert all(row["binding"]["member_bindings"]["A"]["normalized_member_ids"] == ("a", "c")
               for row in spatial.observation["distances"])


def test_distance_rejects_ambiguous_source_object_alias():
    """One alias asserted by two original members cannot select either member silently."""
    members = {key: qualified(geometry(key)) for key in ("a", "b", "c")}
    for key in ("a", "c"):
        members[key] = replace(members[key], provenance={**members[key].provenance,
                               "source_object": {"id": key, "source_id": "shared-alias"}})
    result = run(groups=(group("A", "a", "c"), group("B", "b")), members=members,
                 spatial_context=(distance_dependency(source_refs=(("shared-alias", "c"), "b")),))
    assert channel(result, "spatial_context").status == FieldResultStatus.NOT_AVAILABLE


def scene_for(members, *, source_objects=None):
    """Assemble neutral scene handoff facts without source geometry extraction."""
    context = AnalysisContext("neutral-scene-v2", "control", "control/1", "mm", "m",
                              {"method": "ifc_placement_resolution"}, (), PLANE,
                              1e-6, 1e-6, (), (), {}, "ifc")
    objects = tuple(SourceObject(item.member_id, source_id=item.source_refs[0],
                                 source_role="furniture", source_class="IfcFurniture",
                                 geometry_refs=(),
                                 type_ref=item.type_ref, factual_properties={"Name": "same name"},
                                 uncertainties=(UncertaintyRecord(
                                     "missing_geometry", "Original identity; Analysis belongs to a separate owner",
                                     (item.member_id,), "control-handoff", "info"),))
                    for item in members)
    substitutes = tuple(SourceObject(
        f"{item.member_id}:analysis", source_id=f"{item.source_refs[0]}:analysis",
        source_role="analysis_substitute", source_class="IfcFurniture",
        geometry_refs=tuple(mesh.id for mesh in item.meshes),
        factual_properties={"OM_AnalysisRepresentation": {
            "OM_SourceGlobalId": item.source_refs[0], "OM_SubstituteKind": "MassPatch",
            "OM_AnalysisRole": "analysis_geometry_substitute"}}) for item in members)
    return NeutralSceneV2(context, source_objects=objects + substitutes if source_objects is None else source_objects,
                          geometries=tuple(mesh for item in members for mesh in item.meshes),
                          authored_groups=(replace(group("A", "a", "shared", "missing"), group_role="furniture_group"),
                                           group("B", "shared"),
                                           replace(group("ignored", "a"), group_role="room")))


def test_scene_adapter_selects_qualified_geometry_and_preserves_missing_shared_members():
    """Do not apply source mm conversion or instance transform a second time."""
    a, shared = geometry("a"), geometry("shared")
    scene = scene_for((a, shared))
    groups, members = form_scale_scene_inputs_from_retained_facts(scene, geometry_qualification={
        "a": qualification(a), "shared": qualification(shared)})
    assert [item.id for item in groups] == ["A", "B"]
    assert groups[0].member_refs == ("a", "shared", "missing")
    assert members["a"].meshes[0].vertices == a.meshes[0].vertices
    assert members["a"].meshes[0].units == "m"
    assert members["a"].type_ref == a.type_ref
    assert members["a"].variant_ref is None
    assert not members["missing"].complete
    assert members["missing"].meshes == ()
    assert members["a"].provenance["scene_context"]["source_length_unit"] == "mm"
    assert members["a"].provenance["source_object"]["id"] == "a"
    assert members["a"].provenance["substitute_object"]["id"] == "a:analysis"
    assert members["a"].provenance["source_measure"]["overlap_policy"] == package.kernel.OVERLAP_POLICY


def test_scene_adapter_keeps_qualified_nominal_evidence_when_geometry_is_absent():
    """A failed Analysis substitute handoff does not erase independently qualified type/variant facts."""
    a, b = geometry("a"), geometry("b")
    scene = replace(scene_for((a, b)), geometries=(),
                    authored_groups=(group("A", "a"), group("B", "b")))
    nominal = {"variant_ref": "same-spec", "variant_qualified": True,
               "variant_evidence": {"source": "source:type-spec"}}
    groups, members = form_scale_scene_inputs_from_retained_facts(scene, geometry_qualification={"a": nominal, "b": nominal})
    assert all(not member.complete and not member.meshes and member.variant_ref == "same-spec"
               for member in members.values())
    result = run(groups=groups, members=members)
    assert channel(result, "composition_comparison").observation["conclusion"] == "same"
    assert channel(result, "group_member_form_difference").observation is None


@pytest.mark.parametrize("change", [
    {"representation_identifier": "Body"}, {"representation_refs": ["wrong"]},
    {"geometry_refs": ["missing"]}, {"transform_applied": False}, {"coordinate_space": "local"},
])
def test_scene_adapter_never_silently_falls_back_to_unqualified_geometry(change):
    """Keep an unqualified original member as an explicit missing denominator slot."""
    a = geometry("a")
    _, members = form_scale_scene_inputs_from_retained_facts(scene_for((a,)), geometry_qualification={
        "a": {**qualification(a), **change}})
    assert not members["a"].complete and members["a"].meshes == ()
    assert members["a"].provenance["qualification_reason"]


@pytest.mark.parametrize("change", [
    {"representation_identifier": "Body"}, {"consumer": "trend"},
    {"original_member_id": "someone-else"}, {"substitute_object_id": "a"},
    {"substitute_kind": "other"}, {"analysis_role": "trend_only"},
    {"overlap_policy": "solid-union-exterior"},
])
def test_direct_package_requires_its_own_analysis_substitute_qualification(change):
    """Original identity and source measure cannot be inferred from another usage label."""
    a = qualified(geometry("a"))
    a = replace(a, provenance={**a.provenance,
                              "geometry_qualification": {**a.provenance["geometry_qualification"], **change}})
    with pytest.raises(ValueError):
        run(members={"a": a, "b": qualified(geometry("b"))})


@pytest.mark.parametrize("facts,role", [
    ({"OM_SourceGlobalId": "another-original", "OM_SubstituteKind": "MassPatch",
      "OM_AnalysisRole": "analysis_geometry_substitute"}, "analysis_substitute"),
    ({"OM_SourceGlobalId": "source:a", "OM_SubstituteKind": "other",
      "OM_AnalysisRole": "analysis_geometry_substitute"}, "analysis_substitute"),
    ({"OM_SourceGlobalId": "source:a", "OM_SubstituteKind": "MassPatch",
      "OM_AnalysisRole": "trend_only"}, "analysis_substitute"),
    ({"OM_SourceGlobalId": "source:a", "OM_SubstituteKind": "MassPatch",
      "OM_AnalysisRole": "analysis_geometry_substitute"}, "furniture"),
])
def test_scene_substitute_owner_and_om_facts_must_bind_original(facts, role):
    """A named proxy is unusable when its real owner facts contradict the original."""
    a = geometry("a")
    scene = scene_for((a,))
    objects = tuple(replace(item, source_role=role,
                            factual_properties={"OM_AnalysisRepresentation": facts})
                    if item.id == "a:analysis" else item for item in scene.source_objects)
    _, members = form_scale_scene_inputs_from_retained_facts(replace(scene, source_objects=objects),
                                         geometry_qualification={"a": qualification(a)})
    assert not members["a"].complete and not members["a"].meshes
    assert members["a"].provenance["qualification_reason"]


def test_missing_substitute_never_falls_back_to_available_original_geometry():
    """An original Body can remain present without becoming the substitute input."""
    a = geometry("a")
    scene = scene_for((a,))
    objects = tuple(replace(item, geometry_refs=tuple(mesh.id for mesh in a.meshes))
                    for item in scene.source_objects if item.id == "a")
    _, members = form_scale_scene_inputs_from_retained_facts(replace(scene, source_objects=objects),
                                         geometry_qualification={"a": qualification(a)})
    assert not members["a"].complete and members["a"].meshes == ()
    assert "substitute" in members["a"].provenance["qualification_reason"]


def test_scene_substitute_geometry_ownership_is_exact():
    """Dropping one declared proxy mesh cannot masquerade as a complete selected substitute."""
    a = geometry("a")
    extra = replace(a.meshes[0], id="mesh:extra")
    scene = scene_for((a,))
    objects = tuple(replace(item, geometry_refs=item.geometry_refs + (extra.id,))
                    if item.id == "a:analysis" else item for item in scene.source_objects)
    _, members = form_scale_scene_inputs_from_retained_facts(replace(scene, source_objects=objects,
                                                 geometries=scene.geometries + (extra,)),
                                         geometry_qualification={"a": qualification(a)})
    assert not members["a"].complete and not members["a"].meshes


def test_only_substitute_extents_are_measured_when_original_geometry_differs():
    """A much larger original representation cannot alter the Analysis range readout."""
    a, b = geometry("a"), geometry("b")
    original = geometry("original", scale=20).meshes[0]
    scene = scene_for((a, b))
    objects = tuple(replace(item, geometry_refs=(original.id,)) if item.id == "a" else item
                    for item in scene.source_objects)
    scene = replace(scene, source_objects=objects, geometries=scene.geometries + (original,),
                    authored_groups=(group("A", "a"), group("B", "b")))
    groups, members = form_scale_scene_inputs_from_retained_facts(scene, geometry_qualification={
        "a": qualification(a), "b": qualification(b)})
    result = run(groups=groups, members=members)
    a_description = channel(result, "group_description", "A")
    assert a_description.observation["members"][0]["H"]["value"] == 3
    assert a_description.scale.scale_id == "group-form-scale.group-description/v2"
    assert "substitute" in a_description.provenance["quantity_scales"][package.kernel.HEIGHT_SCALE]["meaning"]
    assert original.id not in members["a"].provenance["substitute_object"]["geometry_refs"]


def test_geometry_and_substitute_qualification_changes_invalidate_cache(tmp_path):
    """Both saved substitute geometry and its actual qualification are identity inputs."""
    path = tmp_path / "raw.json"
    first = run(cache_path=path)
    a = qualified(geometry("a"))
    a = replace(a, provenance={**a.provenance, "geometry_qualification": {
        **a.provenance["geometry_qualification"], "version": "new-qualified-source-version"}})
    second = run(cache_path=path, members={"a": a, "b": qualified(geometry("b", scale=2))})
    assert not second["cache_hit"] and first["cache_key"] != second["cache_key"]
    third = run(cache_path=path, members={"a": a, "b": qualified(geometry("b", scale=3))})
    assert not third["cache_hit"] and second["cache_key"] != third["cache_key"]

