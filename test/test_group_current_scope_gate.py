"""Current entries must select complete originals before any producer or cache."""

from dataclasses import replace

import pytest

from ..features import group_trend_alignment_field as trend
from ..features.confirmed_analysis_scope import ConfirmedScopeError, prepare_confirmed_analysis_scope
from ..features.field_core import FieldQuery
from .test_confirmed_analysis_scope import _fixture
from .test_group_grid_alignment_package_contract import synthetic_frame_inputs


class FixtureOwner:
    """Exercise the feature port with the actual neutral reducer fixture."""

    def __init__(self):
        """Hold a separate current reducer state and old active transport."""
        self.scene, self.arguments = _fixture()
        self.calls = 0

    def revalidate_current_scope(self):
        """Persist observed invalidation before returning or rejecting."""
        self.calls += 1
        try:
            result = prepare_confirmed_analysis_scope(self.scene, **self.arguments)
        except ConfirmedScopeError as error:
            self.arguments["current_session_state"] = error.session_state
            raise
        self.arguments["current_session_state"] = result.session_state
        return result


def _options(owner):
    """Supply ordinary full-geometry query metadata, without consent in the query."""
    return dict(query=FieldQuery(frame="fixture", plane=owner.scene.context.analysis_plane),
                input_fingerprint="input", source_fingerprint="source", recipe_fingerprint="recipe",
                algorithm_version="test/1", schema_version="test/1")


@pytest.mark.parametrize("filters", [{"domain_id": "nonexistent"}, {"height_band": (80., 90.)}])
@pytest.mark.parametrize("current", [True, False])
def test_geometry_refuses_unimplemented_filters_before_audit(filters, current):
    """Full member-pair evidence cannot answer a domain or height slice."""
    from ..features import group_geometry_relation_field as geometry
    owner = FixtureOwner()
    options = _options(owner)
    options["query"] = replace(options["query"], **filters)
    with pytest.raises(ValueError, match="domain_id|height_band"):
        if current:
            geometry.build_group_geometry_relation_envelopes(owner.scene, current_owner=owner, **options)
        else:
            geometry.build_group_geometry_relation_envelopes_from_retained_facts(owner.scene, **options)


def test_current_geometry_overlap_area_override_changes_only_scoped_member_decision():
    """Bind a custom threshold to the original admitted pair even after current marking."""
    from ..features import group_geometry_relation_field as geometry
    from .test_confirmed_analysis_scope import _mesh

    owner = FixtureOwner()
    # The second group now overlaps member a by half a square metre and
    # remains separated from b. Both records must survive the scope handoff.
    owner.scene = replace(owner.scene, geometries=tuple(
        _mesh("touch-mesh", 9.5, 1., 10., 2.) if mesh.id == "touch-mesh" else mesh
        for mesh in owner.scene.geometries
    ))
    options = _options(owner)
    build = geometry.build_group_geometry_relation_envelopes
    default, = build(owner.scene, current_owner=owner, **options)
    changed, = build(owner.scene, current_owner=owner, **options, overlap_area_tolerance_m2=0.5)
    assert owner.calls == 2
    assert changed.provenance["model_currentness"] == "current"
    assert changed.cache_identity["recipe_fingerprint"] != default.cache_identity["recipe_fingerprint"]
    for envelope, expected in [(default, True), (changed, False)]:
        record = next(item for item in envelope.value["channels"] if item.channel == "positive_area_overlap")
        first, second = record.observation["member_pairs"]
        assert first["values"] == {"overlap": expected, "overlap_area": 0.5}
        assert first["source_refs"] == ("a-mesh", "touch-mesh")
        assert second["values"] == {"overlap": False, "overlap_area": 0.0}


def test_current_trend_roundtrip_keeps_identity_and_rejects_foreign_scope():
    """A second consumer of an authenticated direction must see the same lineage."""
    from ..features.current_scope_entry import current_trend_sources, normalize_envelopes
    from .test_group_local_trend_evidence_package import _FixtureOwner, _api
    scope = _FixtureOwner(_api()).revalidate_current_scope()
    sources = current_trend_sources(scope)
    assert current_trend_sources(scope, normalize_envelopes(sources)) == sources
    other = replace(scope, content_fingerprint="reconfirmed-same-geometry")
    with pytest.raises(ValueError, match="scope"):
        current_trend_sources(other, sources)


def test_saved_trend_feeds_grid_axis_and_hierarchy_without_recomputing(
        synthetic_frame_inputs, tmp_path, monkeypatch):
    """Share one publication across consumers while still rejecting altered directions."""
    from ..features import group_axis_potential_field as potential
    from ..features import group_grid_alignment_evidence_package as grid
    from ..features.cache_store import CacheStore
    from ..features.group_axis_output_ports import run_group_axis_output_ports
    from ..features.group_trend_alignment_evidence_package import run_group_trend_alignment_package
    from .test_group_local_trend_evidence_package import _FixtureOwner, _api

    owner = _FixtureOwner(_api())
    owner.scene = replace(owner.scene, authored_grids=(synthetic_frame_inputs["grid"],),
                          authored_grid_axes=synthetic_frame_inputs["axes"])
    query = FieldQuery(frame="world", plane=owner.scene.context.analysis_plane)
    baseline = potential.run_group_axis_potential_package(current_owner=owner, scene_namespace="fixture")
    first = run_group_trend_alignment_package(current_owner=owner, cache_directory=tmp_path)
    sources = first["envelopes"]

    def forbidden(*args, **kwargs):
        """Catch a rebuild hidden behind an otherwise successful downstream call."""
        pytest.fail("consumer recomputed Trend instead of using the saved directions")

    monkeypatch.setattr(trend, "_last_description", None)
    monkeypatch.setattr(trend, "describe_group_trends", forbidden)
    grid_result = grid.run_group_grid_alignment_package(
        current_owner=owner, query=query, trend_cache_directory=tmp_path)
    assert any("overall_group_axis" in item.channel_set for item in grid_result["raw_output"].source_envelopes)
    axis = potential.run_group_axis_potential_package(
        sources, current_owner=owner, scene_namespace="fixture", cache_directory=tmp_path)
    assert axis["raw_output"] == baseline["raw_output"]
    assert any(row.channel == "axis_family_definition" for row in axis["raw_output"].outputs)
    ports = run_group_axis_output_ports(
        current_owner=owner, store=CacheStore(tmp_path / "ports"), trend_cache_directory=tmp_path,
        parameters=potential.build_group_axis_parameter_snapshot(distance_modulation_enabled=False))
    assert ports["axis_potential"].status == "fresh"
    assert owner.events.count("revalidate") == 5

    # A caller retaining all IDs can still change the actual measurement.
    record, layout = sources[0].value["channels"]
    changed = replace(record, observation={**record.observation, "descriptor": {"angle": 45.}})
    foreign = replace(sources[0], value={"channels": (changed, layout)})
    with pytest.raises(ValueError, match="scoped facts"):
        potential.run_group_axis_potential_package(
            (foreign, *sources[1:]), current_owner=owner, cache_directory=tmp_path)


def test_current_trend_constructs_only_complete_admitted_groups(monkeypatch):
    """Outside and boundary groups must never reach source construction."""
    owner = FixtureOwner()
    seen = []

    def capture(scene):
        """Observe the real input seam before a descriptor is built."""
        seen.append(scene)
        assert [group.id for group in scene.authored_groups] == ["crossing"]
        assert scene.authored_groups[0].member_refs == ("a", "b")
        assert {item.id for item in scene.source_objects} == {"a", "b", "proxy-a"}
        return {"status": "not_available"}

    monkeypatch.setattr(trend, "_last_description", None)
    monkeypatch.setattr(trend, "describe_group_trends", capture)
    assert trend.build_group_trend_alignment_envelopes(owner.scene, current_owner=owner, **_options(owner)) == ()
    assert owner.calls == 1 and len(seen) == 1


def test_stale_owner_rejects_before_source_and_observed_aba_stays_rejected(monkeypatch):
    """Restoring old input IDs cannot bypass the persisted invalidation event."""
    owner = FixtureOwner()

    def forbidden(*args, **kwargs):
        """Detect a producer call before current consent is checked."""
        pytest.fail("source construction happened before revalidation")

    monkeypatch.setattr(trend, "_trend_description", forbidden)
    owner.arguments["current_source_revision"] = "changed"
    with pytest.raises(ConfirmedScopeError):
        trend.build_group_trend_alignment_envelopes(owner.scene, current_owner=owner, **_options(owner))
    assert owner.arguments["current_session_state"]["invalidated"] is True
    owner.arguments["current_source_revision"] = "current-source"
    with pytest.raises(ConfirmedScopeError):
        trend.build_group_trend_alignment_envelopes(owner.scene, current_owner=owner, **_options(owner))


def test_current_trend_never_uses_an_unmatched_scene(monkeypatch):
    """A matching roster cannot authorize foreign source geometry."""
    owner = FixtureOwner()
    other = replace(owner.scene, geometries=owner.scene.geometries[:-1])
    with pytest.raises(ValueError, match="scene"):
        trend.build_group_trend_alignment_envelopes(other, current_owner=owner, **_options(owner))


def test_current_trend_requires_owner_instead_of_implicit_replay():
    """Omitting the owner cannot select the explicit historical API."""
    owner = FixtureOwner()
    with pytest.raises(TypeError, match="current_owner"):
        trend.build_group_trend_alignment_envelopes(owner.scene, **_options(owner))


@pytest.mark.parametrize("module,name", [
    ("group_axis_potential_field", "run_group_axis_potential_package"),
    ("group_axis_output_ports", "run_group_axis_output_ports"),
    ("group_distance_evidence_package", "run_group_distance_package"),
    ("group_distance_output_ports", "evaluate_euclidean_port"),
    ("group_distance_output_ports", "run_group_distance_ports"),
    ("group_distance_output_ports", "run_euclidean_processed_port"),
    ("group_form_scale_scene_input", "form_scale_scene_inputs"),
    ("group_form_scale_evidence_package", "run_group_form_scale_package"),
    ("group_grid_alignment_evidence_package", "run_group_grid_alignment_package"),
    ("scene_grid_relation_evidence_package", "run_scene_grid_relation_package"),
])
def test_every_current_entry_requires_owner_and_rejects_stale_before_inputs(module, name):
    """No public cache/port/source entry may implicitly replay on omitted consent."""
    from importlib import import_module
    api = import_module("..features." + module, __package__)
    entry = getattr(api, name)
    required = {"scene_id": "fixture"} if module == "scene_grid_relation_evidence_package" else {}
    with pytest.raises(TypeError, match="current_owner"):
        entry(**required)
    owner = FixtureOwner()
    owner.arguments["current_source_revision"] = "stale"
    with pytest.raises(ConfirmedScopeError):
        entry(current_owner=owner, **required)
    assert owner.calls == 1


def test_current_axis_revalidates_on_warm_and_scope_same_roster_changes_identity(tmp_path, monkeypatch):
    """Actual hierarchy aggregates bind scope content and revalidate before cache hits."""
    from ..features import group_axis_potential_field as potential
    from .test_group_local_trend_evidence_package import _FixtureOwner, _api
    owner = _FixtureOwner(_api())
    options = dict(current_owner=owner, analysis_context=owner.scene.context, cache_directory=tmp_path)
    first = potential.run_group_axis_potential_package(**options)
    assert first["model_currentness"] == "current"
    warm = potential.run_group_axis_potential_package(**options)
    assert warm["cache_hit"] and warm["raw_output"] == first["raw_output"]
    assert owner.events.count("revalidate") == 2
    original = owner.revalidate_current_scope

    def changed_scope():
        """Represent a new independently confirmed context with the same admitted roster."""
        scope = original()
        return replace(scope, binding={**scope.binding, "reconfirmed": "second"},
                       content_fingerprint=scope.content_fingerprint + "-second")

    monkeypatch.setattr(owner, "revalidate_current_scope", changed_scope)
    changed = potential.run_group_axis_potential_package(**options)
    assert not changed["cache_hit"] and changed["cache_key"] != first["cache_key"]
    owner.scope_arguments["current_source_revision"] = "stale"
    with pytest.raises(ConfirmedScopeError):
        potential.run_group_axis_potential_package(**options)


def test_current_euclidean_contract_binds_scope_in_consumed_geometry():
    """The selected port cannot drop scope as an unrecognized source-identity key."""
    from ..features import group_distance_output_ports as ports
    from ..features import group_distance_evidence_package as distance
    from ..features.current_scope_entry import current_distance_bundle
    owner = FixtureOwner()
    scope = owner.revalidate_current_scope()
    bundle = current_distance_bundle(scope)
    parameters = distance.build_group_distance_parameter_snapshot(bundle)
    result = ports.evaluate_euclidean_port(current_owner=owner, parameters=parameters,
                                          analysis_context=owner.scene.context)
    second = replace(scope, binding={**scope.binding, "changed": True}, content_fingerprint="new-scope")
    other = current_distance_bundle(second)
    contract = ports.euclidean_port_contract(other, parameters=distance.build_group_distance_parameter_snapshot(other))
    assert result.contract.identity != contract.identity
    assert result.contract.input_fingerprints["geometry"] != contract.input_fingerprints["geometry"]


def test_axis_rejects_foreign_complete_content_before_upstream_store(monkeypatch):
    """A valid owner and same group IDs do not authenticate an altered descriptor."""
    from ..features import group_axis_output_ports as ports
    from ..features import group_axis_potential_field as potential
    from ..features.current_scope_entry import current_trend_sources
    from .test_group_local_trend_evidence_package import _FixtureOwner, _api
    owner = _FixtureOwner(_api())
    scope = owner.revalidate_current_scope()
    sources = list(current_trend_sources(scope))
    record = sources[0].value["channels"][0]
    record = replace(record, observation={**record.observation, "tampered": True})
    sources[0] = replace(sources[0], value={"channels": (record, *sources[0].value["channels"][1:])})

    def forbidden(*args, **kwargs):
        """Detect upstream store reads or pure-cache reads before source authentication."""
        pytest.fail("upstream/pure read preceded complete current source check")

    monkeypatch.setattr(ports, "bind_port_distance_modulation", forbidden)
    monkeypatch.setattr(ports, "_run_pure", forbidden)
    with pytest.raises(ValueError, match="scoped facts"):
        ports.run_group_axis_output_ports(sources, current_owner=owner, store=None,
            parameters=potential.build_group_axis_parameter_snapshot(distance_modulation_enabled=True),
            analysis_context=owner.scene.context)


def _grid_owner(inputs):
    """Install current authored Grid facts into the real admission fixture scene."""
    owner = FixtureOwner()
    owner.scene = replace(owner.scene, authored_grids=(inputs["grid"],), authored_grid_axes=inputs["axes"])
    owner.receipts = {}

    def record(scope, result):
        """Retain complete owning producer content independently of returned mappings."""
        from ..features.field_core import fingerprint_evidence_dependency, serialize_evidence_package_output
        owner.receipts[scope.content_fingerprint] = fingerprint_evidence_dependency(
            serialize_evidence_package_output(result["raw_output"]))

    def authenticate(scope, result, sources, contract):
        """Check the exact current producer payload before downstream consumption."""
        from ..features.field_core import fingerprint_evidence_dependency, serialize_evidence_package_output
        if owner.receipts.get(scope.content_fingerprint) != fingerprint_evidence_dependency(
                serialize_evidence_package_output(result["raw_output"])):
            raise ValueError("current owning producer content differs")

    owner.record_current_grid_publication = record
    owner.authenticate_current_grid_publication = authenticate
    return owner


def test_current_grid_and_scene_warm_preserve_complete_body_and_one_snapshot(
        synthetic_frame_inputs, tmp_path, monkeypatch):
    """Use actual Grid/scene kernels and preserve independent current authentication."""
    from ..features import group_grid_alignment_evidence_package as grid
    from ..features import scene_grid_relation_evidence_package as scene
    owner = _grid_owner(synthetic_frame_inputs)
    options = dict(current_owner=owner, query=FieldQuery(frame="world", plane=owner.scene.context.analysis_plane),
                   cache_path=tmp_path / "grid.json")
    raw = grid.run_group_grid_alignment_package(**options)
    assert owner.calls == 1 and raw["model_currentness"] == "current"
    assert {output.target["id"] for output in raw["raw_output"].outputs} == {"crossing"}
    warm = grid.run_group_grid_alignment_package(**options)
    assert warm["cache_hit"] and warm["raw_output"] == raw["raw_output"] and owner.calls == 2
    current = scene.run_scene_grid_relation_package(raw, scene_id="fixture-scene", current_owner=owner,
        grid_options={"query": options["query"]}, cache_path=tmp_path / "scene.json")
    assert owner.calls == 3 and current["model_currentness"] == "current"

    def forbidden(*args, **kwargs):
        """Warm scene must not rerun the Grid numerical producer."""
        pytest.fail("warm scene reran the Grid kernel")

    monkeypatch.setattr(grid.kernel, "calculate_group_grid_alignment", forbidden)
    second = scene.run_scene_grid_relation_package(raw, scene_id="fixture-scene", current_owner=owner,
        grid_options={"query": options["query"]}, cache_path=tmp_path / "scene.json")
    assert owner.calls == 4 and second["cache_hit"]
    assert second["raw_output"] == current["raw_output"]
    row = raw["raw_output"].outputs[0]
    corrupted = {**raw, "raw_output": replace(raw["raw_output"], outputs=(
        replace(row, observation={**row.observation, "foreign": True}), *raw["raw_output"].outputs[1:]))}
    with pytest.raises(ValueError, match="owning producer"):
        scene.run_scene_grid_relation_package(corrupted, scene_id="fixture-scene", current_owner=owner,
                                             grid_options={"query": options["query"]})


def test_current_scene_internal_grid_uses_one_owner_observation(synthetic_frame_inputs):
    """Nested Grid preparation shares the outer validated operation snapshot."""
    from ..features import scene_grid_relation_evidence_package as scene
    owner = _grid_owner(synthetic_frame_inputs)
    result = scene.run_scene_grid_relation_package(scene_id="fixture", current_owner=owner)
    assert owner.calls == 1 and result["model_currentness"] == "current"


def test_current_form_scale_admits_body_before_analysis_and_rejects_foreign_members(tmp_path):
    """Missing Analysis remains unavailable while complete crossing originals survive."""
    from ..features import group_form_scale_evidence_package as package
    from ..features.group_form_scale_scene_input import form_scale_scene_inputs
    from ..features.group_form_scale import FormScaleRecipe
    owner = FixtureOwner()
    requests = []

    def qualification(scope):
        """Observe admitted member requests; missing evidence is not replaced by Body."""
        requests.append(tuple(group.member_refs for group in scope.metric_scene.authored_groups))
        return {}

    owner.prepare_form_scale_qualification = qualification
    groups, members = form_scale_scene_inputs(current_owner=owner)
    assert requests == [(("a", "b"),)]
    assert set(members) == {"a", "b"} and all(not member.meshes for member in members.values())
    recipe = FormScaleRecipe(4, 1, 0, 1e-8, 1e-8, 100, 1e-8, 1e-8)
    options = dict(current_owner=owner, up=(0., 0., 1.), recipe=recipe,
        parameter_sources={spec.name: "test:explicit" for spec in package.PARAMETER_SCHEMA.specs},
        query=FieldQuery(frame="world", plane=owner.scene.context.analysis_plane.to_dict()),
        cache_path=tmp_path / "form.json")
    cold = package.run_group_form_scale_package(**options)
    warm = package.run_group_form_scale_package(**options)
    assert warm["cache_hit"] and warm["raw_output"] == cold["raw_output"]
    assert owner.calls == 3
    foreign = {**members, "a": replace(members["a"], source_refs=("foreign",))}
    with pytest.raises(ValueError, match="members differ"):
        package.run_group_form_scale_package(groups, foreign, **options)


def test_geometry_gate_preserves_deferred_group_aggregation_before_source(monkeypatch):
    """G2 uses scoped originals while its member-pair audit semantics stay intrinsic."""
    from ..features import group_geometry_relation_field as geometry
    owner = FixtureOwner()
    seen = []

    def observe(scene):
        """Intercept the existing descriptor before it can inspect an outside group."""
        seen.append(tuple(group.id for group in scene.authored_groups))
        return {"status": "not_available"}

    monkeypatch.setattr(geometry, "describe_group_relations", observe)
    assert geometry.build_group_geometry_relation_envelopes(owner.scene, current_owner=owner, **_options(owner)) == ()
    assert seen == [("crossing",)] and owner.calls == 1


def test_current_scene_refuses_changed_scope_and_historical_grid_before_authentication(
        synthetic_frame_inputs, monkeypatch):
    """A prior Grid payload cannot become current under a different confirmation."""
    from ..features import group_grid_alignment_evidence_package as grid
    from ..features import scene_grid_relation_evidence_package as scene
    owner = _grid_owner(synthetic_frame_inputs)
    query = FieldQuery(frame="world", plane=owner.scene.context.analysis_plane)
    result = grid.run_group_grid_alignment_package(current_owner=owner, query=query)

    def forbidden(*args, **kwargs):
        """Detect downstream source authentication/cache work before scope comparison."""
        pytest.fail("downstream authentication preceded scope comparison")

    monkeypatch.setattr(scene, "_authenticate", forbidden)
    with pytest.raises(ValueError, match="historical"):
        scene.run_scene_grid_relation_package({**result, "model_currentness": "historical"},
            scene_id="fixture", current_owner=owner, grid_options={"query": query})
    previous = owner.revalidate_current_scope

    def reconfirmed():
        """Keep the identical admitted roster while supplying a new confirmation binding."""
        scope = previous()
        return replace(scope, binding={**scope.binding, "reconfirmed": "new"},
                       content_fingerprint=scope.content_fingerprint + "-new")

    monkeypatch.setattr(owner, "revalidate_current_scope", reconfirmed)
    with pytest.raises(ValueError, match="confirmed scope"):
        scene.run_scene_grid_relation_package(result, scene_id="fixture", current_owner=owner,
                                             grid_options={"query": query})


def test_current_grid_rejects_changed_same_id_body_and_cropped_query_before_sources(
        synthetic_frame_inputs, monkeypatch):
    """Complete current Body content and the original full-query guards both remain mandatory."""
    from ..features import group_grid_alignment_evidence_package as grid
    from ..features.current_scope_entry import current_body_projections
    owner = _grid_owner(synthetic_frame_inputs)
    scope = owner.revalidate_current_scope()
    groups = current_body_projections(scope)
    foreign = (replace(groups[0], source_refs=("foreign-member",)),)
    query = FieldQuery(frame="world", plane=owner.scene.context.analysis_plane)
    with pytest.raises(ValueError, match="Body projections"):
        grid.run_group_grid_alignment_package(current_owner=owner, groups=foreign, query=query)
    with pytest.raises(ValueError, match="domain|cropped|unclipped|full"):
        grid.run_group_grid_alignment_package(current_owner=owner, query=replace(query, domain_id="crop"))


def test_current_free_space_projection_seam_receives_only_complete_admitted_authored_rows(monkeypatch):
    """The exact sample handoff precedes projection, and outside rows never reach it."""
    from types import SimpleNamespace
    from ..adapters import free_space_distance as bridge
    from ..features.current_scope_entry import current_distance_bundle
    owner = FixtureOwner()
    scope = owner.revalidate_current_scope()
    bundle = current_distance_bundle(scope)
    bundle = replace(bundle, domain={"id": scope.analysis_domain.id,
        "confirmation_binding": scope.session_state["current_binding"]})
    snapshot = SimpleNamespace(payload={"binding": {"authored_groups": tuple(
        group.to_dict() for group in owner.scene.authored_groups)}})
    calls = []

    def handoff(*args):
        """Isolate this ordering seam; existing exact-sample tests own wire authentication."""
        calls.append("samples")
        return bundle

    def project(capture, authored, plane):
        """Assert complete original crossing members at the adapter projection boundary."""
        calls.append("projection")
        assert tuple(group["id"] for group in authored) == ("crossing",)
        assert tuple(authored[0]["member_refs"]) == ("a", "b")
        return bundle.groups

    monkeypatch.setattr(bridge, "_distance_sample_handoff", handoff)
    monkeypatch.setattr(bridge, "_group_projections", project)
    result = bridge.distance_input_from_current_free_space(snapshot, {"canonical_capture": {}}, scope=scope)
    assert calls == ["samples", "projection"] and result.groups == bundle.groups
    bundle = replace(bundle, domain={**bundle.domain, "id": "another-domain"})
    with pytest.raises(ValueError, match="domain/plane/confirmation"):
        bridge.distance_input_from_current_free_space(snapshot, {"canonical_capture": {}}, scope=scope)
    assert calls == ["samples", "projection", "samples"]


@pytest.mark.parametrize("fault", ["source", "frame", "plane", "domain", "height_band"])
def test_current_centroid_rejects_foreign_source_or_query_before_publication(fault, monkeypatch):
    """All consumed centroid registration facts must belong to this scope snapshot."""
    from ..features import group_distance_output_ports as ports
    from ..features.current_scope_entry import current_distance_bundle
    owner = FixtureOwner()
    bundle = current_distance_bundle(owner.revalidate_current_scope())
    if fault == "source":
        bundle = replace(bundle, source_identity={"id": "foreign"})
    else:
        changes = {"frame": "foreign", "plane": replace(owner.scene.context.analysis_plane, identity="foreign"),
                   "domain": "old-domain", "height_band": (1., 2.)}
        bundle = replace(bundle, query=replace(bundle.query, **{
            "domain_id" if fault == "domain" else fault: changes[fault]}))

    def forbidden(*args, **kwargs):
        """Reject foreign registration before reaching any numerical publication."""
        pytest.fail("foreign current centroid reached its producer")

    monkeypatch.setattr(ports, "evaluate_euclidean_port_from_retained_facts", forbidden)
    with pytest.raises(ValueError, match="current|scope|query|source"):
        ports.evaluate_euclidean_port(bundle, current_owner=owner)


@pytest.mark.parametrize("fault", ["query", "package_planes", "analysis_context"])
def test_current_form_scale_rejects_foreign_plane_before_analysis_preparation(fault):
    """A mutually matching caller plane/query cannot replace the confirmed plane."""
    from ..features import group_form_scale_evidence_package as package
    owner = FixtureOwner()

    def forbidden(scope):
        """Detect source-owned Analysis requests before authenticating the current plane."""
        pytest.fail("foreign plane reached Analysis preparation")

    owner.prepare_form_scale_qualification = forbidden
    plane = owner.scene.context.analysis_plane
    foreign = replace(plane, identity="foreign", origin=(10., 20., 30.))
    options = {"query": FieldQuery(frame="world", plane=plane.to_dict())}
    if fault == "query":
        options["query"] = replace(options["query"], plane=foreign.to_dict())
    elif fault == "package_planes":
        options.update(package_planes=(foreign,), query=replace(options["query"], plane=foreign.to_dict()))
    else:
        options["analysis_context"] = replace(owner.scene.context, analysis_plane=foreign)
    with pytest.raises(ValueError, match="plane"):
        package.run_group_form_scale_package(current_owner=owner, **options)


def test_current_path_preserves_exact_native_samples_and_scope_contract():
    """Scope belongs to publication identity without changing the native exact-sample source."""
    from ..features import group_distance as kernel
    from ..features import group_distance_output_ports as ports
    from ..features.group_distance_evidence_package import build_group_distance_parameter_snapshot
    from ..features.current_scope_entry import current_distance_bundle
    from ..features.field_core import _json_value
    scope = FixtureOwner().revalidate_current_scope()
    base = current_distance_bundle(scope)
    domain = {"id": scope.analysis_domain.id, "frame": "world", "components": ()}
    query = replace(base.query, domain_id=scope.analysis_domain.id)
    source = {"id": "current-native-source"}
    samples = {"kind": "exact_free_space_samples/1", "lattice": {
        "origin": base.grid.origin, "spacing": base.grid.spacing, "n_rows": 1, "n_cols": 1},
        "query": _json_value(query), "source_identity": source, "analysis_plane": base.analysis_plane,
        "domain": domain, "result_ref": {"kind": "free_space_run", "result_id": "controlled",
        "digest": "a" * 64}, "freshness": "current", "source_ids": ((),), "support_context": {},
        "cells": ({"cell_key": (0, 0), "status": "established", "value": False, "query_ref": "controlled:0:0",
            "source_refs": {"table": "free_space_result.source_ids", "index": 0},
            "support": None, "explanation": ""},)}
    native = replace(base, query=query, source_identity=source, domain=domain, free_space_samples=samples)

    class PathOwner:
        """Own a separately authenticated exact native handoff for this operation."""

        def prepare_distance_inputs(self, selected):
            """Preserve the authenticated native samples under the independently checked scope."""
            return native

    assert kernel._saved_samples_error(native) is None
    first = current_distance_bundle(scope, native, path=True, current_owner=PathOwner())
    assert kernel._saved_samples_error(first) is None
    assert first.source_identity == native.source_identity and first.free_space_samples == native.free_space_samples
    second = current_distance_bundle(replace(scope, content_fingerprint="reconfirmed"), path=True,
                                     current_owner=PathOwner())
    contracts = [ports.euclidean_port_contract(item, parameters=build_group_distance_parameter_snapshot(item))
                 for item in (first, second)]
    assert contracts[0].identity != contracts[1].identity


def test_real_native_projection_matches_current_body_union_for_overlapping_members():
    """Both real projection paths share complete union geometry without mocking comparison."""
    from ..adapters import free_space_distance as bridge
    from ..features.current_scope_entry import current_body_projections
    from ..features.field_core import fingerprint_evidence_dependency
    scope = FixtureOwner().revalidate_current_scope()
    scene = scope.metric_scene
    group = scene.authored_groups[0]
    members = [source for source in scene.source_objects if source.id in group.member_refs]
    meshes = {mesh.id: mesh for mesh in scene.geometries}
    first, second = (meshes[member.geometry_refs[0]] for member in members)
    overlap = replace(second, vertices=tuple((x + .1, y + .1, z) for x, y, z in first.vertices),
                      triangle_indices=first.triangle_indices)
    meshes[second.id] = overlap
    ids = {member.id: "ifc-object:" + member.id for member in members}
    group = replace(group, member_refs=tuple(ids[ref] for ref in group.member_refs))
    scene = replace(scene, source_objects=tuple(replace(source, id=ids.get(source.id, source.id))
        for source in scene.source_objects), geometries=tuple(meshes.values()), authored_groups=(group,))
    scope = replace(scope, metric_scene=scene)
    records = tuple({"id": ids[member.id], "global_id": member.id, "binding_verified": True,
        "project_global_id": "fixture", "status": "extracted", "mesh": meshes[member.geometry_refs[0]].to_dict()}
        for member in members)
    actual = bridge._group_projections({"identity": {"project_global_id": "fixture"}, "records": records},
                                       (group.to_dict(),), scene.context.analysis_plane)
    expected = current_body_projections(scope)
    assert fingerprint_evidence_dependency(actual) == fingerprint_evidence_dependency(expected)
