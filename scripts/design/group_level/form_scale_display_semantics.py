"""Decorate saved facts with distinct instance, nominal-type and composition labels.

This display helper never classifies by geometry, names, DF, thresholds or an
instance ID. Complete authoritative type references define nominal categories;
effective-variant equality remains a separate published composition conclusion.
"""

from collections import Counter, defaultdict
from collections.abc import Mapping
import colorsys
from copy import deepcopy
import math


SCHEMA = "group-form-scale-display-semantics/v1"


def format_upper_bound(value, digits=3):
    """Round above the saved bound, even if scaling rounds to an exact integer."""
    scale = 10 ** digits
    units = math.ceil(value * scale)
    if units / scale < value:
        units += 1
    return f"{units / scale:.{digits}f}"


def _identity(value, kind):
    """Require a source identity rather than silently inventing a display endpoint."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{kind} identity must be a nonempty string")
    return value


def _reference(value, kind):
    """Retain exact nonempty references while representing absent identity as unknown."""
    if value is None or isinstance(value, str) and not value.strip():
        return None
    return _identity(value, kind)


def _categorical_color(index):
    """Generate category colors beyond a fixed short palette without truncating records."""
    # A golden-angle sequence distributes categories without imposing an ordered score.
    hue = (.07 + index * .6180339887498949) % 1
    rgb = colorsys.hls_to_rgb(hue, .55, .55)
    return "#" + "".join(f"{round(value * 255):02x}" for value in rgb)


def with_display_semantics(payload):
    """Deep-copy a publication and rebuild nominal display semantics from source refs.

    Duplicate group identities or repeated membership inside one group are invalid.
    A consistent original member shared by authored groups is counted once as an
    instance; conflicting saved facts for that same identity are rejected. Existing
    display decorations are ignored and rebuilt, leaving all numerical facts,
    original identities, statuses and canonical relation direction unchanged.
    """
    if not isinstance(payload, Mapping):
        raise TypeError("payload must be a mapping")
    result = deepcopy(dict(payload))
    groups = result.get("groups")
    if not isinstance(groups, (list, tuple)):
        raise ValueError("payload groups must be an explicit sequence")
    group_ids, unique_members, member_types, group_signatures = set(), {}, {}, {}
    type_members, type_names, composition_groups = defaultdict(set), defaultdict(set), defaultdict(list)
    for group in groups:
        if not isinstance(group, dict):
            raise ValueError("each group must retain its original identity record")
        group_id = _identity(group.get("id"), "group")
        if group_id in group_ids:
            raise ValueError("duplicate group identity")
        group_ids.add(group_id)
        members = group.get("members")
        if not isinstance(members, (list, tuple)):
            raise ValueError("group members must be an explicit sequence")
        local_ids, nominal = set(), []
        for member in members:
            if not isinstance(member, dict):
                raise ValueError("each member must retain its original identity record")
            member_id = _identity(member.get("id"), "member")
            if member_id in local_ids:
                raise ValueError("duplicate member identity inside one group")
            local_ids.add(member_id)
            # Shared membership is legal; conflicting instance facts must not overwrite.
            facts = {key: value for key, value in member.items() if key != "display"}
            if member_id in unique_members and unique_members[member_id] != facts:
                raise ValueError("conflicting facts for one original member identity")
            unique_members[member_id] = facts
            reference = _reference(member.get("type_ref"), "type")
            _reference(member.get("variant_ref"), "variant")
            member_types[member_id] = reference
            nominal.append(reference)
            if reference is not None:
                type_members[reference].add(member_id)
                name = member.get("source_name")
                if isinstance(name, str) and name.strip():
                    type_names[reference].add(name)
        # An incomplete type inventory cannot certify a whole nominal composition.
        signature = tuple(sorted(Counter(nominal).items())) if nominal and None not in nominal else None
        group_signatures[group_id] = signature
        if signature is not None:
            composition_groups[signature].append(group_id)

    types, type_lookup = [], {}
    for index, reference in enumerate(sorted(type_members)):
        identity = f"T{index + 1:02d}"
        source_names = sorted(type_names[reference])
        name = " / ".join(source_names) if source_names else "名称未提供"
        record = {"id": identity, "type_ref": reference, "name": name, "source_names": source_names,
                  "label": f"{identity} · {name}", "member_count": len(type_members[reference]),
                  "member_ids": sorted(type_members[reference]), "color": _categorical_color(index)}
        types.append(record)
        type_lookup[reference] = record
    compositions, composition_lookup = [], {}
    for index, signature in enumerate(sorted(composition_groups)):
        identity = f"C{index + 1:02d}"
        counts = [{"type_id": type_lookup[reference]["id"], "type_ref": reference, "count": count}
                  for reference, count in signature]
        text = "＋".join(f"{item['type_id']}×{item['count']}" for item in counts)
        record = {"id": identity, "label": f"{identity} · {text}", "type_counts": counts,
                  "group_count": len(composition_groups[signature]),
                  "group_ids": sorted(composition_groups[signature]), "color": _categorical_color(index)}
        compositions.append(record)
        composition_lookup[signature] = record

    for group in groups:
        label = group.get("label") if isinstance(group.get("label"), str) and group["label"].strip() else group["id"]
        composition = composition_lookup.get(group_signatures[group["id"]])
        group["display"] = {"kind": "group_instance", "label": f"实例 {label}",
                            "nominal_composition_id": composition["id"] if composition else None,
                            "nominal_composition_label": composition["label"] if composition else "名义组合未知"}
        # Stable member numbering affects display only, even if input arrays are reordered.
        numbers = {identity: index for index, identity in enumerate(sorted(item["id"] for item in group["members"]), 1)}
        for member in group["members"]:
            nominal_type = type_lookup.get(member_types[member["id"]])
            member["display"] = {"kind": "member_instance", "label": f"{label}.{numbers[member['id']]}",
                                 "nominal_type_id": nominal_type["id"] if nominal_type else None,
                                 "nominal_type_label": nominal_type["label"] if nominal_type else "型号未知"}
    result["display_semantics"] = {
        "schema": SCHEMA,
        "counts": {"nominal_types": len(types), "nominal_compositions": len(compositions),
                   "group_instances": len(groups), "member_instances": len(unique_members),
                   "untyped_member_instances": sum(value is None for value in member_types.values()),
                   "groups_without_nominal_composition": sum(value is None for value in group_signatures.values()),
                   "unqualified_variant_members": sum(_reference(member.get("variant_ref"), "variant") is None
                                                      for member in unique_members.values())},
        "types": types, "compositions": compositions,
    }
    return result


__all__ = ["with_display_semantics"]

PAIRED_FURNITURE_SCRIPT = r"""
/** Render a saved pair reading and identify the furniture behind the score. */
function pairedFurnitureDetails(pair, memberName) {
    const details=pair.paired_details, score=pair.scores.paired;
    const states={not_applicable:'不适用 · 没有可配对的同类家具',
                  category_unresolved:'类别或成员范围待核实',
                  not_evaluated:'待测量 · 需要几何证据'};
    const value=typeof score.observation==='number'?num(score.observation,4):
        states[details.state]||'分数未定 · 上限 '+Math.ceil(details.upper_bound*10000)/10000;
    const count=details.pair_count;
    const coverage=count===null?'已确认可配 '+details.known_pair_count+' 对':
        '覆盖件数 A '+count+'/'+details.original_count_a+' · B '+count+'/'+details.original_count_b;
    const basis={qualified_nominal_model:'已核实为同一型号',extents_and_form:'实测尺寸与形态',
                 geometry_bound:'缺少部分几何证据',geometry_not_requested:'待测量'};
    const names=row=>esc(memberName(row.member_a,'A'))+' ↔ '+esc(memberName(row.member_b,'B'));
    const worst=details.most_different;
    const lowest=worst&&worst.value<1?'<p>差异最大的一对 · '+names(worst)+' · '+num(worst.value,4)+'</p>':'';
    const rows=details.matches.map(row=>'<li>'+names(row)+' · '+esc(basis[row.basis])+
        (row.value===null?'':' · '+num(row.value,4))+'</li>').join('');
    const heading=details.matches_confirmed?'配对明细':'已知类别中的候选配对';
    return '<details class="paired-furniture"><summary>查看已配对家具相似度</summary><p><strong>'+
        esc(value)+'</strong><br>'+esc(coverage)+'</p>'+lowest+
        (rows?'<p>'+heading+'</p><ul>'+rows+'</ul>':'')+'</details>';
}
"""
