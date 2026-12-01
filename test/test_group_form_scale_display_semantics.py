"""Keep display categories separate from original instances and saved quantities."""

from copy import deepcopy
from importlib import import_module, util
import re

import pytest


def semantics(payload):
    """Exercise the public helper while making its missing contract fail clearly."""
    name = "scripts.design.group_level.form_scale_display_semantics"
    assert util.find_spec(name) is not None, "the instance/type/composition display helper is missing"
    return import_module(name).with_display_semantics(payload)


def member(identity, type_ref, name="Chair", variant=None):
    """Create one saved member with an independently addressed numerical fact."""
    return {"id": identity, "type_ref": type_ref, "source_name": name,
            "variant_ref": variant, "H": {"value": .75, "status": "computed"}}


def payload():
    """Provide three group instances but only two nominal compositions."""
    return {"groups": [
        {"id": "group:b", "label": "G02", "members": [member("b2", "type:chair:b"), member("b1", "type:table", "Table")]},
        {"id": "group:a", "label": "G01", "members": [member("a2", "type:chair:a"), member("a1", "type:table", "Table")]},
        {"id": "group:c", "label": "G03", "members": [member("c2", "type:chair:a"), member("c1", "type:table", "Table")]},
    ], "pairs": [{"group_a": "group:a", "group_b": "group:b", "form": .3212331287209763,
                  "composition": {"conclusion": "unknown", "status": "partial"},
                  "spatial": {"value": None, "status": "not_available"},
                  "relations": {"ratio_direction": "B/A", "rows": [{"cF": .123, "rH": 2., "rL": .5, "rW": 1.}]}}]}


def test_instances_types_and_compositions_have_independent_identities():
    """Repeating the same composition must not create another type or composition."""
    result = semantics(payload())
    display = result["display_semantics"]
    assert display["counts"] == {"nominal_types": 3, "nominal_compositions": 2,
                                 "group_instances": 3, "member_instances": 6,
                                 "untyped_member_instances": 0, "groups_without_nominal_composition": 0,
                                 "unqualified_variant_members": 6}
    assert [(item["id"], item["type_ref"], item["member_count"]) for item in display["types"]] == [
        ("T01", "type:chair:a", 2), ("T02", "type:chair:b", 1), ("T03", "type:table", 3)]
    assert [(item["id"], item["group_ids"]) for item in display["compositions"]] == [
        ("C01", ["group:a", "group:c"]), ("C02", ["group:b"])]
    groups = {item["id"]: item for item in result["groups"]}
    assert groups["group:a"]["display"] == {
        "kind": "group_instance", "label": "实例 G01", "nominal_composition_id": "C01",
        "nominal_composition_label": "C01 · T01×1＋T03×1"}
    assert groups["group:a"]["members"][0]["display"] == {
        "kind": "member_instance", "label": "G01.2", "nominal_type_id": "T01",
        "nominal_type_label": "T01 · Chair"}


def test_display_decoration_deep_copies_and_preserves_all_saved_facts():
    """Adding category context must preserve numbers, statuses and canonical B/A."""
    original = payload()
    before = deepcopy(original)
    result = semantics(original)
    assert original == before
    assert result["pairs"] == before["pairs"] and result["pairs"] is not original["pairs"]
    result.pop("display_semantics")
    for group in result["groups"]:
        group.pop("display")
        for item in group["members"]:
            item.pop("display")
    assert result == before


def test_missing_type_keeps_member_and_group_classification_unknown():
    """A member name or group label cannot fill a missing authoritative type reference."""
    original = payload()
    original["groups"][1]["members"][0]["type_ref"] = None
    result = semantics(original)
    group = result["groups"][1]
    assert group["display"]["nominal_composition_id"] is None
    assert group["display"]["nominal_composition_label"] == "名义组合未知"
    assert group["members"][0]["display"]["nominal_type_label"] == "型号未知"
    assert result["display_semantics"]["counts"]["untyped_member_instances"] == 1
    assert result["display_semantics"]["counts"]["groups_without_nominal_composition"] == 1


def test_type_identity_uses_refs_while_names_remain_display_aliases():
    """Same-name distinct types remain distinct and renamed occurrences share their type."""
    original = payload()
    original["groups"][2]["members"][0]["source_name"] = "Alternate chair name"
    result = semantics(original)["display_semantics"]
    assert result["counts"]["nominal_types"] == 3
    assert result["types"][0]["source_names"] == ["Alternate chair name", "Chair"]
    assert result["types"][0]["member_ids"] == ["a2", "c2"]
    assert result["types"][1]["source_names"] == ["Chair"]


def test_order_and_instance_id_changes_do_not_create_nominal_categories():
    """Category keys come from complete type/count facts rather than instance identity."""
    original = payload()
    reordered = deepcopy(original)
    reordered["groups"].reverse()
    for group in reordered["groups"]:
        group["members"].reverse()
    assert semantics(reordered)["display_semantics"] == semantics(original)["display_semantics"]
    original["groups"][0]["id"] = "renamed:group"
    original["groups"][0]["members"][0]["id"] = "renamed:member"
    result = semantics(original)["display_semantics"]
    assert result["counts"]["nominal_types"] == 3 and result["counts"]["nominal_compositions"] == 2
    assert [item["type_ref"] for item in result["types"]] == ["type:chair:a", "type:chair:b", "type:table"]


def test_existing_display_fields_are_rebuilt_from_source_facts():
    """A stale decorated payload cannot override authoritative nominal identities."""
    original = payload()
    expected = semantics(original)
    original["display_semantics"] = {"counts": {"nominal_types": 999}}
    original["groups"][0]["display"] = {"nominal_composition_id": "wrong"}
    original["groups"][0]["members"][0]["display"] = {"nominal_type_id": "wrong"}
    assert semantics(original) == expected
    assert original["display_semantics"]["counts"]["nominal_types"] == 999


@pytest.mark.parametrize("scope", ["group", "within_group", "conflicting_shared_member"])
def test_duplicate_or_conflicting_identity_facts_are_rejected(scope):
    """Ambiguous identity cannot silently overwrite a different instance or source fact."""
    original = payload()
    if scope == "group":
        original["groups"][1]["id"] = original["groups"][0]["id"]
    elif scope == "within_group":
        original["groups"][0]["members"].append(deepcopy(original["groups"][0]["members"][0]))
    else:
        original["groups"][1]["members"][0]["id"] = original["groups"][0]["members"][0]["id"]
    with pytest.raises(ValueError, match="identity|conflict|duplicate"):
        semantics(original)


def test_consistent_shared_original_member_counts_once_without_merging_groups():
    """One shared source instance may belong to multiple authored groups without duplication."""
    original = payload()
    original["groups"][2]["members"][1] = deepcopy(original["groups"][1]["members"][1])
    result = semantics(original)["display_semantics"]
    assert result["counts"]["group_instances"] == 3
    assert result["counts"]["member_instances"] == 5
    assert result["types"][2]["member_count"] == 2


def test_categorical_palette_handles_more_than_a_short_fixed_color_list():
    """A larger type inventory must remain complete rather than being truncated by zip."""
    original = {"groups": [{"id": f"g:{index:03d}", "label": f"G{index + 1:02d}",
                             "members": [member(f"m:{index:03d}", f"t:{index:03d}")]}
                            for index in range(80)], "pairs": []}
    display = semantics(original)["display_semantics"]
    assert display["counts"]["nominal_types"] == display["counts"]["nominal_compositions"] == 80
    for key in ("types", "compositions"):
        colors = [item["color"] for item in display[key]]
        assert len(set(colors)) == 80
        assert all(re.fullmatch(r"#[0-9a-f]{6}", color) for color in colors)


def test_empty_scope_does_not_invent_categories():
    """No source instances produce no nominal categories or placeholder furniture."""
    display = semantics({"groups": [], "pairs": []})["display_semantics"]
    assert not display["types"] and not display["compositions"]
    assert set(display["counts"].values()) == {0}
