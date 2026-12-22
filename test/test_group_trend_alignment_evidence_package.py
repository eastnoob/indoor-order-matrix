"""Exercise independent Trend publication and validated reuse on small confirmed scenes."""

from dataclasses import replace

import pytest

from ..features import analysis_substitute_discovery as discovery
from ..features import group_self_description as geometry
from ..features import group_trend_alignment_field as trend
from ..features import group_trend_alignment_evidence_package as package
from ..features.confirmed_analysis_scope import ConfirmedScopeError
from ..features.current_scope_entry import current_trend_sources
from ..features.evidence_package_storage import save_raw_output
from ..features.field_core import (
    EvidenceOutputProcessor, EvidencePackageChannelReference, FieldQuery, FieldResultStatus,
    read_evidence_package_channel,
)
from ..features.group_axis_potential_field import run_group_axis_potential_package
from .test_group_axis_current_owner import _owner
from .test_group_local_trend_evidence_package import _FixtureOwner, _api
from .test_group_trend_alignment_field import _regular_projection


def _forbidden(*args, **kwargs):
    """Detect geometry work or cache access when it must be skipped."""
    pytest.fail("unexpected calculation or storage operation")


def _reference(raw, channel):
    """Address one specific group and channel through the public package reader."""
    return EvidencePackageChannelReference(raw.package_id, raw.output_identity,
                                           channel.target["identity"], channel.channel)


@pytest.mark.parametrize("shape", ["rectangle", "square", "octagon", "missing_binding", "partial", "invalid"])
def test_disk_reuse_keeps_exact_regular_and_compact_results(shape, tmp_path, monkeypatch):
    """Read one saved publication in both modes without calculating even one direction."""
    owner = _owner()
    if shape in ("square", "octagon"):
        polygon = _regular_projection(4 if shape == "square" else 8, 13., 5.)
        patch = next(item for item in polygon.geometries if item.id == "analysis-left-mesh")
        owner.scene = replace(owner.scene, geometries=tuple(
            patch if item.id == patch.id else item for item in owner.scene.geometries))
    if shape in ("missing_binding", "partial", "invalid"):
        facts = {"OM_FunctionSubstitutes": "malformed"} if shape == "invalid" else {}
        owner.scene = replace(owner.scene, source_objects=tuple(
            replace(item, factual_properties=facts) if item.id == "left_table" else item
            for item in owner.scene.source_objects))
        if shape == "partial":
            owner.scene = replace(owner.scene, authored_groups=tuple(
                replace(item, member_refs=("left_table", "right_table")) if item.id == "group_left" else item
                for item in owner.scene.authored_groups))
    monkeypatch.setattr(geometry, "_group_relations", _forbidden)
    scope = owner.revalidate_current_scope()
    expected = current_trend_sources(scope)
    full = current_trend_sources(scope, compact_scope=False)
    compact = current_trend_sources(scope, compact_scope=True)
    owner.events.clear()
    monkeypatch.setattr(trend, "_last_description", None)
    options = dict(current_owner=owner, cache_directory=tmp_path)
    cold = package.run_group_trend_alignment_package(**options)
    assert owner.events == ["revalidate"]
    assert not cold["cache_hit"] and cold["cache_status"]["recompute_required"]
    assert cold["status"]["freshness"] == "fresh" and cold["processed_output"] is None
    assert cold["envelopes"] == expected
    raw = cold["raw_output"]
    assert len(raw.outputs) == 2 * len(expected) == 4
    for envelope in expected:
        for source in envelope.value["channels"]:
            output = read_evidence_package_channel(
                raw, EvidencePackageChannelReference(raw.package_id, raw.output_identity,
                                                     envelope.target["identity"], source.channel))
            assert output.observation == source.observation and output.status is source.status
            assert output.source_ids == source.source_ids and output.scale.units == source.units
            assert output.provenance["algorithm_version"] == envelope.provenance["algorithm_version"]
            assert output.derived_from[0].target_identity == envelope.target["identity"]
    assert expected[0].raw_status is {"missing_binding": FieldResultStatus.NOT_AVAILABLE,
                                      "partial": FieldResultStatus.PARTIAL,
                                      "invalid": FieldResultStatus.INVALID}.get(shape, FieldResultStatus.COMPUTED)
    # The process cache and the direction producer must both be unnecessary on a hit.
    monkeypatch.setattr(trend, "_last_description", None)
    monkeypatch.setattr(trend, "_trend_description", _forbidden)
    for mode, original in ((True, compact), (False, full)):
        warm = package.run_group_trend_alignment_package(**options, compact_scope=mode)
        assert warm["cache_hit"] and not warm["cache_status"]["recompute_required"]
        assert warm["envelopes"] == original and warm["raw_output"] == raw
        assert warm["cache_key"] == cold["cache_key"]
    assert owner.events == ["revalidate"] * 3
    receipt, = tmp_path.rglob("*.json")
    assert '"vertices"' not in receipt.read_text(encoding="utf-8")


def test_current_inputs_invalidate_under_reused_scope_id(tmp_path, monkeypatch):
    """Changing any actual input invalidates a publication even with the same scope label."""
    scope = _owner().revalidate_current_scope()
    scene = scope.metric_scene
    query = FieldQuery(frame="world", plane=scene.context.analysis_plane)
    run = package._run_group_trend_for_scope
    original = run(scope, cache_directory=tmp_path)
    assert run(scope, query=replace(query, plane=query.plane.to_dict()), cache_directory=tmp_path)["cache_hit"]
    variants = [
        replace(scope, content_fingerprint="reconfirmed"),
        replace(scope, original_scene=replace(scope.original_scene, geometries=scope.original_scene.geometries[::-1])),
        replace(scope, metric_scene=replace(scene, geometries=tuple(
            replace(mesh, vertices=tuple((y, x, z) for x, y, z in mesh.vertices))
            if mesh.id == "analysis-left-mesh" else mesh for mesh in scene.geometries))),
        replace(scope, metric_scene=replace(scene, context=replace(
            scene.context, geometry_tolerance=scene.context.geometry_tolerance * 2))),
        replace(scope, metric_scene=replace(scene, source_objects=tuple(
            replace(obj, factual_properties={}) if obj.id == "left_table" else obj for obj in scene.source_objects))),
    ]
    for variant in variants:
        changed = run(variant, cache_directory=tmp_path)
        assert not changed["cache_hit"] and changed["cache_key"] != original["cache_key"]
        assert changed["envelopes"] == current_trend_sources(variant)
    revised = run(scope, query=replace(query, revision="next", tolerance=0.01), cache_directory=tmp_path)
    assert not revised["cache_hit"] and revised["cache_key"] != original["cache_key"]
    calls = []
    describe = trend.describe_group_trends

    def counted(scene):
        """Prove a policy change also invalidates in-memory geometry."""
        calls.append(scene)
        return describe(scene)

    monkeypatch.setattr(trend, "describe_group_trends", counted)
    monkeypatch.setattr(trend, "_LAYOUT_VERSION", "+layout-axis/new")
    upgraded = run(scope, cache_directory=tmp_path)
    assert not upgraded["cache_hit"] and upgraded["cache_key"] != original["cache_key"]
    assert calls == [scope.metric_scene]


def test_substitute_policy_change_invalidates_axis_references(tmp_path, monkeypatch):
    """An old pair reference must not read a new angle for the exact same two groups."""
    owner = _owner()
    # Both representations have two usable axes, so the same output addresses
    # exist under either rule. Only the alternate left rectangle turns sideways.
    scene = owner.scene
    objects = {item.id: item for item in scene.source_objects}
    left = next(item for item in scene.geometries if item.id == "analysis-left-mesh")
    horizontal = replace(left, id="alternate-left-mesh", vertices=tuple((y, x, z) for x, y, z in left.vertices))
    for side in ("left", "right"):
        table = objects[f"{side}_table"]
        binding, = table.factual_properties["OM_FunctionSubstitutes"]
        substitute = objects[binding["substitute_id"]]
        alternate = replace(substitute, id=f"alternate-{side}", provenance={"representation_identifier": "Alternate"},
                            geometry_refs=(horizontal.id,) if side == "left" else substitute.geometry_refs)
        objects[alternate.id] = alternate
        second = {**binding, "substitute_id": alternate.id, "representation_identifier": "Alternate",
                  "provenance": {**binding["provenance"], "representation_identifier": "Alternate"}}
        objects[table.id] = replace(table, factual_properties={"OM_FunctionSubstitutes": [binding, second]})
    owner.scene = replace(scene, source_objects=tuple(objects.values()), geometries=scene.geometries + (horizontal,))
    options = dict(current_owner=owner, cache_directory=tmp_path)
    original = run_group_axis_potential_package(**options)
    raw = original["raw_output"]
    reference = _reference(raw, next(row for row in raw.outputs if row.channel == "axis_angle_gap"))
    assert read_evidence_package_channel(raw, reference).observation["value"] == pytest.approx(30)

    # Keep the exact scene and version numbers, but disallow its Analysis bindings.
    registry = trend.load_substitute_registry()
    registry["contracts"]["trend_analysis"]["accepted_representation_identifier"] = "Alternate"
    monkeypatch.setattr(trend, "load_substitute_registry", lambda: registry)
    monkeypatch.setattr(discovery, "load_substitute_registry", lambda: registry)
    cold = package.run_group_trend_alignment_package(**options)
    changed = run_group_axis_potential_package(**options)
    assert not cold["cache_hit"] and not changed["cache_hit"]
    updated = changed["raw_output"]
    current = next(row for row in updated.outputs if row.channel == "axis_angle_gap")
    assert current.observation["value"] == pytest.approx(60)
    with pytest.raises(ValueError, match="output_identity"):
        read_evidence_package_channel(updated, reference)

    direct = run_group_axis_potential_package(current_owner=owner)
    monkeypatch.setattr(trend, "_trend_description", _forbidden)
    warm = package.run_group_trend_alignment_package(**options)
    reused = run_group_axis_potential_package(**options)
    assert warm["cache_hit"] and reused["cache_hit"]
    assert direct["raw_output"].output_identity == updated.output_identity == reused["raw_output"].output_identity
    assert read_evidence_package_channel(reused["raw_output"], _reference(updated, current)) == current


def test_valid_legacy_receipt_restores_current_recipe_without_recalculation(tmp_path, monkeypatch):
    """Keep a validated raw receipt intact and upgrade only its downstream group addresses."""
    owner = _owner()
    options = dict(current_owner=owner, cache_directory=tmp_path)
    build = trend._build_group_trend_alignment_intrinsic

    def legacy(scene, **kwargs):
        """Reproduce the original header while retaining the full package source recipe."""
        kwargs["recipe_fingerprint"] = "group-trend/1"
        return build(scene, **kwargs)

    with monkeypatch.context() as old:
        old.setattr(trend, "_build_group_trend_alignment_intrinsic", legacy)
        saved = package.run_group_trend_alignment_package(**options)
    expected = current_trend_sources(owner.revalidate_current_scope())
    monkeypatch.setattr(trend, "_trend_description", _forbidden)
    restored = package.run_group_trend_alignment_package(**options)
    assert restored["cache_hit"] and restored["raw_output"] == saved["raw_output"]
    assert restored["envelopes"] == expected
    assert all(item.cache_identity["recipe_fingerprint"] != "group-trend/1" for item in expected)


def test_damaged_or_crossed_receipts_trigger_recalculation(tmp_path, monkeypatch):
    """A well-formed publication for another model cannot be relabelled as current."""
    owner = _owner()
    options = dict(current_owner=owner, cache_directory=tmp_path)
    first = package.run_group_trend_alignment_package(**options)
    receipt, = tmp_path.rglob("*.json")
    other = package.run_group_trend_alignment_package(current_owner=_owner(symmetric=("analysis-left-mesh",)))
    assert first["cache_status"]["reasons"][0]["code"] == "package_missing"
    assert other["cache_status"]["reasons"][0]["code"] == "cache_disabled"
    assert first["contract"]["producer"] == "features.group_trend_alignment_evidence_package"
    foreign = other["raw_output"]
    save_raw_output(receipt, cache_key=first["cache_key"], contract=first["contract"], raw_output=foreign)
    monkeypatch.setattr(trend, "_last_description", None)
    rebuilt = package.run_group_trend_alignment_package(**options)
    assert not rebuilt["cache_hit"] and rebuilt["raw_output"] == first["raw_output"]
    assert rebuilt["cache_status"]["reasons"][0]["code"] == "package_invalid"
    # Valid source addresses alone cannot justify swapping in a foreign result.
    raw = first["raw_output"]
    crossed = replace(raw, outputs=tuple(replace(row, derived_from=current.derived_from)
                                         for row, current in zip(foreign.outputs, raw.outputs, strict=True)))
    save_raw_output(receipt, cache_key=first["cache_key"], contract=first["contract"], raw_output=crossed)
    assert not package.run_group_trend_alignment_package(**options)["cache_hit"]
    receipt.write_text('{"truncated":', encoding="utf-8")
    repaired = package.run_group_trend_alignment_package(**options)
    assert not repaired["cache_hit"] and repaired["envelopes"] == first["envelopes"]
    assert package.run_group_trend_alignment_package(**options)["cache_hit"]


def test_owner_and_query_refusals_precede_lookup(tmp_path, monkeypatch):
    """Revoked consent and unsupported filters cannot be bypassed with a warm file."""
    owner = _owner()
    options = dict(current_owner=owner, cache_directory=tmp_path)
    package.run_group_trend_alignment_package(**options)
    monkeypatch.setattr(package, "load_raw_entry", _forbidden)
    monkeypatch.setattr(trend, "_trend_description", _forbidden)
    plane = owner.scene.context.analysis_plane
    for query in (FieldQuery(plane=plane, domain_id="no-filter"),
                  FieldQuery(plane=plane, height_band=(1., 2.)),
                  FieldQuery(plane=replace(plane, origin=(0., 0., 1.)))):
        with pytest.raises(ValueError, match="plane|domain|height"):
            package.run_group_trend_alignment_package(**options, query=query)
    owner.scope_arguments["current_source_revision"] = "stale"
    with pytest.raises(ConfirmedScopeError):
        package.run_group_trend_alignment_package(**options)


def test_no_admitted_groups_cannot_publish_direction_or_claim_success(tmp_path):
    """The compatibility seam requires the empty tuple for a genuinely empty scene."""
    result = package.run_group_trend_alignment_package(
        current_owner=_FixtureOwner(_api(), empty=True), cache_directory=tmp_path)
    assert result["envelopes"] == () and result["raw_output"] is None
    assert result["status"]["freshness"] == "unavailable"
    assert not result["cache_hit"] and not list(tmp_path.rglob("*.json"))


def test_optional_processing_reuses_raw_across_recipes(tmp_path, monkeypatch):
    """A second processor version needs only a new processed receipt."""
    calls = []

    def process(raw, parameters):
        """Expose one explicitly addressed reading in the processed layer."""
        calls.append(raw.output_identity)
        output = raw.outputs[0]
        return (replace(output, channel="copy", derived_from=(_reference(raw, output),)),)

    options = dict(current_owner=_owner(), cache_directory=tmp_path)
    first = package.run_group_trend_alignment_package(**options)
    monkeypatch.setattr(trend, "_trend_description", _forbidden)
    for version, hit in (("1", False), ("1", True), ("2", False)):
        processor = EvidenceOutputProcessor("trend-copy", version, process)
        result = package.run_group_trend_alignment_package(**options, output_processor=processor)
        assert result["cache_hit"] and result["raw_output"] == first["raw_output"]
        assert result["processed_output"].error_code is None
        assert result["processed_cache_hit"] is hit
    assert calls == [first["raw_output"].output_identity] * 2
