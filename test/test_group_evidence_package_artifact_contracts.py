"""Focused checks for group evidence package artifact declarations."""

from __future__ import annotations

from dataclasses import replace
import json
from types import SimpleNamespace

import pytest

from ..features.field_core import FieldQuery, evaluate_evidence_package_freshness
from ..features.group_geometry_relation_field import build_group_geometry_relation_envelopes_from_retained_facts
from ..features.group_self_description import describe_group_relations
from ..scripts.design.group_level import render_group_geometry_relation_field_ifc as geometry_runner
from ..scripts.design.group_level import run_group_trend_alignment_field_ifc as trend_runner
from .test_trend_core_checkpoint_1a import _typed_scene


def _geometry_inputs(*, recipe="fixture", **parameters):
    """Use three real pair records so a mixed report can differ after its first pair."""
    scene = _typed_scene()
    extra = replace(scene.authored_groups[0], id="third")
    scene = replace(scene, authored_groups=(*scene.authored_groups, extra))
    envelopes = build_group_geometry_relation_envelopes_from_retained_facts(
        scene, query=FieldQuery(plane=scene.context.analysis_plane, frame="world"),
        input_fingerprint="input", source_fingerprint="source", recipe_fingerprint=recipe,
        algorithm_version="algo-v1", schema_version="schema-v1", **parameters,
    )
    return describe_group_relations(scene, **parameters), envelopes


def _geometry_contract(description, envelopes):
    """Read the package through its JSON representation as a later consumer would."""
    result = geometry_runner._package_contract(
        description, envelopes, {"group_selection_rule": "authored"}, {"name": "world-xy"}, "source",
    )
    return json.loads(json.dumps(result))


def test_geometry_contract_lists_overview_and_every_pair_artifact() -> None:
    """Geometry contracts enumerate all generated pair files and the overview."""
    contract = _geometry_contract(*_geometry_inputs())
    assert contract["artifacts"]["overview"] == "overview.svg"
    assert contract["artifacts"]["pair_json"] == ["pairs/0000.json", "pairs/0001.json", "pairs/0002.json"]
    assert contract["artifacts"]["pair_svg"] == ["pairs/0000.svg", "pairs/0001.svg", "pairs/0002.svg"]


def test_geometry_report_preserves_area_request_and_invalidates_other_recipes():
    """Equal settings can reuse a result while a new threshold always requires recomputation."""
    default = _geometry_contract(*_geometry_inputs())
    explicit = _geometry_contract(*_geometry_inputs(overlap_area_tolerance_m2=1e-6))
    assert default["package_identity"] == explicit["package_identity"]
    name = "overlap_area_tolerance_m2"
    for contract, source in ((default, "default"), (explicit, "request")):
        snapshot = contract["parameter_snapshot"]
        assert snapshot["parameter_sources"][name] == source
        assert snapshot["parameter_value_contracts"][name]["unit"] == "m2"
        assert snapshot["calculated_parameters"][name] == 1e-6
    for changed in ({"overlap_area_tolerance_m2": 2e-6}, {"recipe": "other"}):
        current = _geometry_contract(*_geometry_inputs(**changed))
        assert default["package_identity"] != current["package_identity"]
        status = evaluate_evidence_package_freshness(
            cached_contract=default, current_contract=current, artifacts_available=True)
        assert status["freshness"] == "stale" and status["recompute_required"]


def test_geometry_report_rejects_mixed_area_evidence():
    """Never label one threshold's member audit with a different calculation's settings."""
    description, records = _geometry_inputs()
    foreign, others = _geometry_inputs(overlap_area_tolerance_m2=0)
    with pytest.raises(ValueError, match="inconsistent"):
        _geometry_contract(foreign, records)
    with pytest.raises(ValueError, match="inconsistent"):
        _geometry_contract(description, (*records[:-1], others[-1]))
    description["group_relations"][-1]["tolerance"]["overlap_area_tolerance_m2"] = 0
    with pytest.raises(ValueError, match="inconsistent"):
        _geometry_contract(description, records)


def test_trend_contract_lists_each_visualization() -> None:
    """Trend contracts retain generated visualization paths as artifact references."""
    envelope = SimpleNamespace(
        target={"id": "group-1"},
        provenance={"algorithm_version": "algo-v1", "schema_version": "schema-v1"},
    )
    query = SimpleNamespace(plane="world-xy", revision="test")

    contract = trend_runner._package_contract(
        {"group_geometry": []},
        (envelope,),
        {"selection": "authored"},
        query,
        {"name": "world-xy"},
        "source-sha256",
        ["visualizations/group-1__layout.svg"],
    )

    assert contract["artifacts"]["visualizations"] == ["visualizations/group-1__layout.svg"]
