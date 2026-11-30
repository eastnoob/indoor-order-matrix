"""Render published Form + Scale evidence as a standalone, read-only HTML view.

Only saved runner JSON is read. Projection and layout serve display; this module
does not sample surfaces, evaluate form, infer distance, or open the source IFC.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
from statistics import median
import sys


# Resolve the shared design-only semantics adapter for CLI and importlib callers.
SEMANTICS_HELPER = Path(__file__).resolve().with_name("form_scale_display_semantics.py")
if str(SEMANTICS_HELPER.parent) not in sys.path:
    sys.path.insert(0, str(SEMANTICS_HELPER.parent))
from form_scale_display_semantics import PAIRED_FURNITURE_SCRIPT, with_display_semantics


CHANNELS = (
    "group_description", "composition_comparison", "group_member_form_difference",
    "member_form_scale_relations", "spatial_context",
)
FILES = ("raw_output.json", "input_facts.json", "report.json", "source_manifest.json")
SCORE_CHANNELS = {"form": "group_member_form_similarity",
                  "composition": "group_composition_similarity"}
OVERALL_SCORE_CHANNELS = {"overall": "group_overall_similarity",
                          "composition": SCORE_CHANNELS["composition"]}
PAIRED_SCORE_CHANNELS = {"composition": "group_category_count_similarity",
                         "paired": "group_paired_furniture_similarity"}
SCORE_SCALES = {
    "7": {"group_category_count_similarity": "group-form-scale.category-count-jaccard/v1",
          "group_paired_furniture_similarity": "group-form-scale.paired-furniture-similarity-trial/v1"},
    "4": {"group_member_form_similarity": "group-form-scale.member-form-similarity-trial/v1",
          "group_composition_similarity": "group-form-scale.composition-similarity-trial/v1"},
    "5": {"group_member_form_similarity": "group-form-scale.category-form-similarity-trial/v1",
          "group_composition_similarity": "group-form-scale.category-composition-similarity-trial/v1"},
    "6": {"group_member_form_similarity": "group-form-scale.category-form-similarity-trial/v1",
          "group_composition_similarity": "group-form-scale.category-composition-similarity-trial/v1",
          "group_overall_similarity": "group-form-scale.overall-similarity-trial/v1"},
}
OVERALL_BASES = (None, "category_counts", "extents", "effective_specification",
                 "composition", "composition_and_form", "category_count_bound")


def _reject_constant(value):
    """Reject nonfinite JSON tokens rather than turning absent values into numbers."""
    raise ValueError(f"nonfinite JSON constant: {value}")


def _load(path):
    """Load only a saved evidence artifact, preserving null and status values."""
    return json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=_reject_constant)


def _hash(path):
    """Identify each input artifact without reading any external source geometry."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _quantity(value):
    """Keep published scalar facts and their states, reasons and source references."""
    if not isinstance(value, dict):
        return {"value": None, "status": "not_available", "reason": "published quantity is absent"}
    return {key: value.get(key) for key in ("value", "status", "reason", "scale_id", "source_refs")}


def _channel(record):
    """Retain a complete structured observation with its own publication status."""
    if record is None:
        return {"status": "not_available", "observation": None, "explanation": "channel is absent"}
    return {key: record.get(key) for key in ("status", "observation", "explanation", "scale")}


def _score(record, identity, name, version="4"):
    """Require a valid trial scalar or an explicit, value-free evidence state."""
    if record is None:
        raise ValueError(f"missing v{version} score {name}: {identity}")
    score = _channel(record)
    status, value = score["status"], score["observation"]
    numeric = (type(value) in (float, int) and 0 <= value <= 1 and math.isfinite(value))
    scale = score["scale"]
    partial_point = version == "6" and name == OVERALL_SCORE_CHANNELS["overall"] and status == "partial"
    if (not isinstance(scale, dict) or scale.get("value_range") != [0, 1]
            or scale.get("scale_id") != SCORE_SCALES[version][name]
            or status not in {"computed", "not_evaluated", "not_available", "invalid", "partial"}
            or (status == "computed" and not numeric)
            or (status != "computed" and value is not None and not (partial_point and numeric))):
        raise ValueError(f"malformed v{version} score {name}: {identity}")
    return score


def _overall_details(record, score, identity):
    """Check that the saved explanation supports the value or bound the views will display."""
    details = record.get("provenance", {}).get("overall_similarity")
    if not isinstance(details, dict) or details.get("basis") not in OVERALL_BASES:
        raise ValueError(f"missing or invalid overall score evidence: {identity}")
    bound = details.get("upper_bound")
    is_bound = details.get("basis") == "category_count_bound"
    if (details.get("value") != score["observation"] or details.get("status") != score["status"]
            or is_bound != (bound is not None)
            or (is_bound and (type(bound) not in (float, int) or not 0 <= bound <= 1
                              or score["status"] != "partial" or score["observation"] is not None))):
        raise ValueError(f"overall score evidence conflicts with its publication: {identity}")
    return details


def _paired_details(record, score, identity):
    """Read published applicability, coverage and bounds without creating a score in the view."""
    details = record.get("provenance", {}).get("paired_furniture_similarity")
    if (not isinstance(details, dict) or details.get("value") != score["observation"]
            or details.get("status") != score["status"]):
        raise ValueError(f"paired score evidence conflicts with its publication: {identity}")
    state = details.get("state")
    lower, upper = details.get("lower_bound"), details.get("upper_bound")
    expected_status = {"computed": "computed", "not_applicable": "not_available",
                       "category_unresolved": "not_available", "not_evaluated": "not_evaluated",
                       "bounded": "partial"}
    if (expected_status.get(state) != score["status"]
            or (state == "bounded" and (type(lower) not in (float, int) or type(upper) not in (float, int)
                                         or not 0 <= lower <= upper <= 1))
            or (state != "bounded" and (lower is not None or upper is not None))):
        raise ValueError(f"malformed paired similarity state or bounds: {identity}")
    return details


def build_payload(input_dir, output_path):
    """Collect all published groups, pairs and member rows without selecting winners."""
    loaded = {name: _load(input_dir / name) for name in FILES}
    raw, facts, report, manifest = (loaded[name] for name in FILES)
    version = raw.get("output_function_version")
    is_trial = version in SCORE_SCALES
    category_first = version in {"5", "6", "7"}
    is_v6 = version == "6"
    is_v7 = version == "7"
    score_channels = {"6": OVERALL_SCORE_CHANNELS, "7": PAIRED_SCORE_CHANNELS}.get(version, SCORE_CHANNELS)
    records = {}
    for record in raw.get("outputs", ()):
        target = record.get("target", {}).get("identity")
        key = (target, record.get("channel"))
        if key in records:
            raise ValueError(f"duplicate published target/channel: {key}")
        records[key] = record
    original = {item["id"]: item for item in facts.get("groups", ())}
    objects = {item["id"]: item for item in facts.get("source_objects", ())}
    descriptions = {target: record for (target, channel), record in records.items()
                    if channel == "group_description"}
    group_ids = sorted(set(original) | set(descriptions))
    groups = []
    for index, identity in enumerate(group_ids, 1):
        description = _channel(descriptions.get(identity))
        observation = description.get("observation") or {}
        published = {item["member_id"]: item for item in observation.get("members", ())}
        ids = sorted(set(original.get(identity, {}).get("member_refs", ()))
                     | set(observation.get("member_ids", ())) | set(published))
        members = []
        for member_id in ids:
            member = published.get(member_id, {})
            source = objects.get(member_id, {})
            sampling = member.get("sampling", {})
            members.append({"id": member_id,
                            "source_name": source.get("factual_properties", {}).get("source_name"),
                            "type_ref": member.get("type_ref", source.get("type_ref")),
                            "variant_ref": member.get("variant_ref"),
                            "H": _quantity(member.get("H")), "L": _quantity(member.get("L")),
                            "W": _quantity(member.get("W")),
                            "sampling": {key: sampling.get(key) for key in
                                         ("status", "reason", "points", "coordinate_units", "fingerprint")},
                            **({"family": member.get("family")} if is_trial else {}),
                            **({"category": member.get("category")} if category_first else {})})
        groups.append({"id": identity, "label": f"G{index:02d}",
                       "source_name": original.get(identity, {}).get("provenance", {}).get("source_name"),
                       "status": description["status"], "member_count": observation.get("member_count"),
                       "type_counts": observation.get("type_counts"), "members": members})
    pair_channels = set(CHANNELS[1:]) | (set(SCORE_SCALES[version]) if is_trial else set())
    pair_ids = sorted({target for (target, channel) in records if channel in pair_channels})
    pairs = []
    row_count = 0
    for identity in pair_ids:
        channels = {channel: _channel(records.get((identity, channel))) for channel in CHANNELS[1:]}
        # Preserve a requested pair even when its form or relation channel is absent.
        endpoint_facts = next((channel["observation"] for name, channel in channels.items()
                               if name != "group_member_form_difference"
                               and isinstance(channel.get("observation"), dict)
                               and channel["observation"].get("group_a")), {})
        if endpoint_facts:
            group_a, group_b = endpoint_facts["group_a"], endpoint_facts["group_b"]
        else:
            endpoints = json.loads(identity)
            group_a, group_b = endpoints
        relations = channels["member_form_scale_relations"].get("observation") or {}
        rows = []
        for row in relations.get("relations", ()):
            rows.append({"member_a": row.get("member_a"), "member_b": row.get("member_b"),
                         **({"family_relation": row.get("family_relation")} if is_trial else {}),
                         **({key: row.get(key) for key in ("category_a", "category_b", "category_relation",
                                                          "extent_conclusion", "extent_reason")} if category_first else {}),
                         **{key: _quantity(row.get(key)) for key in
                            ("cF", "H_A", "L_A", "W_A", "H_B", "L_B", "W_B", "rH", "rL", "rW")}})
        row_count += len(rows)
        form_record = records.get((identity, "group_member_form_difference"), {})
        form_provenance = form_record.get("provenance", {}).get("form", {})
        pairs.append({"id": identity, "group_a": group_a, "group_b": group_b,
                      "composition": channels["composition_comparison"],
                      "form": channels["group_member_form_difference"],
                      "form_details": {**{key: form_provenance.get(key) for key in
                                       ("mass_a", "mass_b", "member_ids_a", "member_ids_b",
                                        "coverage", "reason", "route", "transport_plan")},
                                       "uniqueness": form_provenance.get("diagnostics", {}).get("uniqueness"),
                                       **({key: form_provenance.get(key) for key in
                                           ("categories", "form_trigger", "requested_categories")} if category_first else {})},
                      "relations": {"status": channels["member_form_scale_relations"]["status"],
                                    "ratio_direction": relations.get("ratio_direction"), "rows": rows},
                      "spatial": channels["spatial_context"],
                      **({"scores": {key: _score(records.get((identity, name)), identity, name, version)
                                     for key, name in score_channels.items()}} if is_trial else {})})
        if is_v6:
            shape_name = SCORE_CHANNELS["form"]
            overall_name = score_channels["overall"]
            pairs[-1].update(
                form_evidence=_score(records.get((identity, shape_name)), identity, shape_name, version),
                overall_details=_overall_details(records[identity, overall_name], pairs[-1]["scores"]["overall"], identity),
            )
        if is_v7:
            paired_name = score_channels["paired"]
            pairs[-1]["paired_details"] = _paired_details(records[identity, paired_name],
                                                            pairs[-1]["scores"]["paired"], identity)
    files = []
    for name in FILES:
        path = input_dir / name
        files.append({"name": name, "path": str(path), "sha256": _hash(path),
                      "href": Path(os.path.relpath(path, output_path.parent)).as_posix()})
    payload = {"schema": "group-form-scale-readable-view/v1", "groups": groups, "pairs": pairs,
               "basis": facts.get("context", {}).get("analysis_plane", {}).get("basis"),
               "origin": facts.get("context", {}).get("analysis_plane", {}).get("origin"),
               "up": report.get("explicit_up"), "recipe": report.get("recipe"),
               "source_identity": manifest.get("source_identity"), "source_unchanged": report.get("source_unchanged"),
               "representation_identifier": report.get("representation_identifier"),
               "overlap_policy": report.get("overlap_policy"),
               "output_identity": raw.get("output_identity"), "payload_fingerprint": raw.get("payload_fingerprint"),
               "package_id": raw.get("package_id"), "output_function": raw.get("output_function"),
               "output_function_version": raw.get("output_function_version"),
               "channel_counts": dict(Counter(record.get("channel") for record in raw.get("outputs", ()))),
               "member_row_count": row_count, "files": files}
    if is_trial:
        payload.update(calibration=report.get("calibration"), numeric_mode=report.get("numeric_mode"))
    payload = with_display_semantics(payload)
    # Finite serialization validates nested sample points as well as headline values.
    json.dumps(payload, allow_nan=False)
    return payload


HTML = r'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>家具组 · 形式与尺寸</title>
<style>
:root{color-scheme:light;--ink:#152333;--muted:#56687b;--line:#d8e1ea;--blue:#204e87;--paper:#f5f7fa}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.6 "Segoe UI","Microsoft YaHei",sans-serif}
main{max-width:1450px;margin:0 auto;padding:28px}h1{font-size:30px;margin:0 0 8px}h2{font-size:20px;margin:0 0 12px}h3{font-size:16px;margin:12px 0 6px}
p{margin:6px 0 12px}.muted,small{color:var(--muted)}.intro{max-width:950px}.card{background:white;border:1px solid var(--line);border-radius:12px;padding:20px;margin:18px 0}
.toolbar{display:flex;gap:14px;flex-wrap:wrap;align-items:end}.toolbar label{display:grid;gap:4px;font-size:13px}select{border:1px solid #bac8d7;border-radius:6px;padding:9px;background:white;color:var(--ink);max-width:100%}#pairSelect{min-width:300px;max-width:min(720px,90vw)}
.stats{display:flex;gap:28px;flex-wrap:wrap;padding:18px 0}.stat strong{display:block;font-size:26px;font-weight:600}.stat span{font-size:13px;color:var(--muted)}.pair-groups{display:grid;grid-template-columns:1fr 1fr;gap:18px}.group{min-width:0;border-top:3px solid #7c94b0;padding-top:12px}.plots{display:grid;grid-template-columns:1fr 1fr;gap:6px}.plots svg{width:100%;background:#fafcff;border:1px solid #e5ebf2;border-radius:6px}.legend{font-size:12px;line-height:1.8;overflow-wrap:anywhere}.pill{display:inline-block;background:#edf2f7;color:#42566d;padding:2px 8px;border-radius:4px;font-size:12px}.mono,code{font-family:Consolas,monospace;font-size:12px;overflow-wrap:anywhere}.table-wrap{overflow:auto}table{border-collapse:collapse;width:100%;font-size:13px}th,td{padding:10px 9px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}th{background:#f2f5f9;color:#4b6077;font-weight:600}td:first-child,th:first-child,td:nth-child(2),th:nth-child(2){text-align:left}tbody tr:hover{background:#f6f9fc}summary{cursor:pointer;font-weight:600}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px;background:#f7f9fc;padding:12px;border-radius:6px}a{color:#1c5e9e}#matrix{max-width:760px;margin:10px auto}#matrix svg{width:100%;height:auto}.key{height:10px;width:180px;background:linear-gradient(90deg,#eff6ff,#264b9f);border-radius:3px}.no-data{color:#7c554a}.foot{padding-bottom:30px}.row-label{display:block;font-size:11px;color:var(--muted);max-width:220px;overflow:hidden;text-overflow:ellipsis}
.matrix-grid{display:grid;grid-template-columns:1fr 1fr;gap:24px}.matrix-chart svg{width:100%;height:auto}.matrix-chart [role=button]:focus{outline:none;stroke:#111;stroke-width:2}.chart-scroll{overflow:auto}.chart-scroll svg{display:block;width:100%;min-width:1050px;height:auto}.chart-key{display:flex;gap:18px;flex-wrap:wrap;font-size:13px}.chart-key span{display:inline-flex;align-items:center;gap:5px}.swatch{display:inline-block;width:14px;height:14px;border:1px solid #7b8b9b}.overview-id{font-size:11px;white-space:normal;max-width:370px;overflow-wrap:anywhere}.jump-links{display:flex;gap:18px;flex-wrap:wrap;margin-top:16px}
@media(max-width:850px){main{padding:16px}.pair-groups,.matrix-grid{grid-template-columns:1fr}.card{padding:14px}h1{font-size:25px}.plots svg{min-height:210px}}
</style></head><body><main>
<header class="intro"><div class="muted">原家具组的证据输出 · Form + Scale</div><h1>看形式的延续与变化，也看具体尺寸</h1><p>两组里有哪些家具形式、形式差异有多少，以及每件的高度、水平长短范围如何相差。不同形式也可以有相近高度；相同形式也可以大小不同。</p></header>
<section class="card"><h2>这份结果测的是什么</h2><p>采样对象是已保存的 <strong>Analysis / MassPatch 替身</strong>。多个体块的重叠面、内部面仍按面积参与采样；这里呈现替身源表面的差异，尚未把它们合成并集外皮。H / L / W 也是替身范围。</p><p class="muted">DF / cF 越大，当前采样表示的形态差异越大。形态比较先消除平移与整体等比大小，再按声明角度网格比较水平转向；有限采样和角度预算会影响读数。尺寸另外保留。数值不自动判为“重复／不重复”，也不评价设计好坏。当前 K、角度预算与随机种子是未标定工程配方。</p><div id="scope" class="pill"></div></section>
<section class="card"><h2>型号、数量组合与摆放实例</h2><div id="semanticSummary"></div></section>
<nav class="jump-links" aria-label="结果图导航"><a href="#matrices">DF / 构成矩阵</a><a href="#groupOverview">全部摆放组实例</a><a href="#pairCard">组对几何</a><a href="#memberDetails">成员形态—尺度图</a></nav>
<section class="card"><div class="toolbar"><label>浏览差异读数<select id="sort"><option value="id">按原组编号</option><option value="asc">按 DF 从小到大</option><option value="desc">按 DF 从大到小</option></select></label><label>选择摆放组实例对<select id="pairSelect"></select></label></div><p class="muted">排序只改变浏览顺序。每个已发布组对和全部成员关系都保留；也可在下方矩阵点击单元格，或聚焦后按 Enter / 空格选择组对。</p></section>
<section class="card" id="matrices"><div class="matrix-grid"><article><h2>DF 关系矩阵</h2><p class="muted">组对形态差异，固定颜色量尺 0 ～ √2。轴上 G 编号是摆放组实例；对角线“—”表示未发布，灰色“×”表示无可用数值。</p><div class="key"></div><small>0 → √2（约 1.414214）</small><div id="matrix" class="matrix-chart"></div></article><article><h2>完整规格构成关系矩阵</h2><p class="muted">直接展示已发布的型号—有效规格构成结论；未知不是相同。轴上 G 编号是摆放组实例；对角线“—”未发布，缺失渠道为“×”。</p><div class="chart-key"><span><i class="swatch" style="background:#b7dcca"></i>S 相同</span><span><i class="swatch" style="background:#9fc9e4"></i>D 不同</span><span><i class="swatch" style="background:#fff1cc"></i>? 未知</span><span><i class="swatch" style="background:#dfb6c7"></i>× 不可用</span></div><div id="compositionMatrix" class="matrix-chart"></div><p class="muted" id="compositionCounts"></p></article></div></section>
<section class="card" id="groupOverview"><h2>组描述视图 · 全部摆放组实例</h2><p>左侧为原成员数量；H / L / W 三列分别画出每件成员已发布的替身范围（米），各列使用同一米制量尺。每个点代表一件，不合并为组平均值。完整身份、构成和逐件尺寸在下表。</p><div id="groupOverviewChart" class="chart-scroll"></div><details><summary>原组身份、构成与逐件尺寸完整表</summary><div id="groupOverviewTable" class="table-wrap"></div></details></section>
<section class="card" id="pairCard"><h2 id="pairTitle"></h2><div class="stats" id="stats"></div><p id="composition"></p><div class="muted" id="formReason"></div><details><summary>件数不同，DF 如何比较？查看已发布的成员质量分摊</summary><div id="transport"></div></details><div class="pair-groups" id="groupViews"></div><p class="muted">图中只画结果里已发布的世界坐标采样点。四幅图的米制比例相同；各组仅为排版平移，组内摆位保持原样。此处的分开展示不表达两组之间的距离。完整替身尺寸见表，采样图不能替代几何边界。</p></section>
<section class="card" id="memberDetails"><h2>成员形态—尺度详情图</h2><p>每行是一对原成员：cF 用固定 0 ～ √2 量尺；H / L / W 保留两端的米制范围；rH / rL / rW 是已发布的 B / A 倍比。三项尺寸分别比较，不相加成总分。</p><p class="muted">圆点为 A，方点为 B；两端尺寸标记沿用上方 T 型号身份色。倍比虚线 1 表示相等。灰色 × 表示该项不可用，精确数值和状态保留在图下。切换组对会更新所有行；成员关系不能读作唯一家具对应。</p><div id="rowCoverage" class="pill"></div><h3 id="memberChartTitle"></h3><div id="memberRelationChart" class="chart-scroll"></div><div class="table-wrap"><table><thead><tr><th>A 成员</th><th>B 成员</th><th>cF</th><th>A · H m</th><th>A · L m</th><th>A · W m</th><th>B · H m</th><th>B · L m</th><th>B · W m</th><th>H 倍比</th><th>L 倍比</th><th>W 倍比</th></tr></thead><tbody id="relations"></tbody></table></div></section>
<section class="card"><h2>这些关系的空间参照</h2><div id="spatial"></div><p class="muted">只读取这次已发布的距离和状态。图面位置与缺失距离不会在浏览器里重新计算为近邻关系。</p></section>
<section class="card foot"><details><summary>来源、配方与原始结果</summary><div id="metadata"></div></details></section>
</main><script id="published-data" type="application/json">__DATA__</script><script>
'use strict';
const data=JSON.parse(document.getElementById('published-data').textContent);
const version=data.output_function_version, overall=version==='6', paired=version==='7';
const trial=['4','5','6','7'].includes(version), categoryFirst=['5','6','7'].includes(version);
const lead=paired?'composition':overall?'overall':'form';
const scoreNames=paired?{composition:'类别与件数相似度'}:{[lead]:overall?'家具组综合相似度':'成员形态相似度',composition:'构成相似度'};
const groups=new Map(data.groups.map(g=>[g.id,g]));
const pairs=new Map(data.pairs.map(p=>[p.id,p]));
const semantics=data.display_semantics,nominalTypes=new Map(semantics.types.map(t=>[t.id,t])),typesByRef=new Map(semantics.types.map(t=>[t.type_ref,t])),nominalCompositions=new Map(semantics.compositions.map(c=>[c.id,c]));
const compositionColors={same:'#b7dcca',different:'#9fc9e4',unknown:'#fff1cc',unavailable:'#dfb6c7'};
const statusNames={computed:'已计算',partial:'部分可用',not_available:'不可用',not_evaluated:'未计算',unknown:'未知',invalid:'无效',ambiguous:'多解待定'};
const $=id=>document.getElementById(id);
/** Escape source labels before rendering HTML. */
function esc(value){return String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
/** Translate publication states without replacing their underlying meaning. */
function state(s){return statusNames[s]||s||'未提供';}
/** Format display precision while retaining exact values in embedded JSON. */
function num(value){return typeof value==='number'&&Number.isFinite(value)?value.toFixed(6):'—';}
/** Show the published quantity or its explicit unavailable state. */
function quantity(q){return `<span title="${esc((q?.status||'not_available')+' · '+(q?.reason||''))}">${q?.status==='computed'&&q.value!==null?num(q.value):esc(state(q?.status))}</span>`;}
/** Name the actual placement instance separately from its nominal composition. */
function groupLabel(id){const g=groups.get(id);return g?`${g.display.label} · ${g.display.nominal_composition_id||'名义组合未知'}`:id;}
/** Keep the original member instance code beside its shared nominal type label. */
function memberLabel(group,id){const m=group?.members.find(m=>m.id===id);return m?`${m.display.label} · ${m.display.nominal_type_label}`:id;}
/** Use the shared catalog color only to identify an explicitly known nominal type. */
function typeColor(member){return nominalTypes.get(member?.display.nominal_type_id)?.color||'#aeb8c2';}
/** Read a human label from the source-bound nominal type catalog. */
function nominalTypeLabel(typeRef){return typesByRef.get(typeRef)?.label||'型号未知';}
/** Describe exact nominal count equality independently of full variant qualification. */
function nominalRelation(a,b){const ca=a?.display.nominal_composition_id,cb=b?.display.nominal_composition_id;return ca&&cb?(ca===cb?'名义型号数量组合相同':'名义型号数量组合不同'):'名义型号数量组合未知';}
/** Expose the four distinct identity levels and their source-bound catalog aliases. */
function renderSemanticSummary(){const c=semantics.counts;$('semanticSummary').innerHTML=`<p><strong>${c.nominal_types} 种名义型号 T</strong> · <strong>${c.nominal_compositions} 种型号数量组合 C</strong> · <strong>${c.group_instances} 个摆放组实例 G</strong> · <strong>${c.member_instances} 个成员实例</strong></p><p class="muted">G 是在模型中的真实摆放实例，不是新的家具型号；同一 C 组合可在多个 G 中重复出现。型号、组合使用原始 type_ref 及整数数量识别，与 DF 数值或几何聚类无关。</p><h3>名义型号 · 稳定身份色</h3><div class="chart-key">${semantics.types.map(t=>`<span><i class="swatch" style="background:${t.color}"></i>${esc(t.label)} · ${t.member_count} 个成员实例</span>`).join('')}</div><h3>名义型号数量组合</h3>${semantics.compositions.map(c=>`<p><i class="swatch" style="background:${c.color}"></i><strong>${esc(c.label)}</strong> · ${c.group_count} 个摆放组实例</p>`).join('')}<p class="muted">${c.unqualified_variant_members} 个成员缺少已核实规格依据；名义组合相同不等于完整规格构成已确认相同。未提供型号的成员：${c.untyped_member_instances}；名义组合未知的组：${c.groups_without_nominal_composition}。</p>`;}
/** Use the declared theoretical range for one dataset-independent color scale. */
function color(value){if(typeof value!=='number'||!Number.isFinite(value))return '#dce2e9';const t=Math.min(1,Math.max(0,value/(trial?1:Math.SQRT2)));return `rgb(${[239,246,255].map((v,i)=>Math.round(v+([38,75,159][i]-v)*t)).join(',')})`;}
/** Read the selected published pair without recomputing evidence. */
function currentPair(){return pairs.get($('pairSelect').value);}
/** Read the headline used to sort pairs in this publication version. */
function leadReading(pair){return trial?pair.scores[lead]:pair.form;}
/** Display an explicitly published score or its saved state. */
function scoreText(score,details){
    if(typeof score.observation==='number')return score.observation.toFixed(overall?9:6);
    const bound=details?.upper_bound;
    if(typeof bound!=='number')return state(score.status);
    // A rounded multiplication can land on an integer below the saved bound.
    const scale=1e6, units=Math.ceil(bound*scale);
    return '≤ '+num((units+(units/scale<bound?1:0))/scale);
}
/** Format the verified counts from the original member signatures. */
function familyCounts(signature){return Object.entries(signature?.counts||{}).map(([key,count])=>`${key} × ${count}`).join('，')||'无已核实族';}
/** Read category and coverage decisions from the saved evidence. */
function categoryFacts(pair){
    const proof=pair.composition.observation.category_composition;
    const outcome={same:'一致',different:'不同',unknown:'证据不足'}[proof.conclusion];
    const counts=side=>Object.entries(side.counts).map(([key,count])=>`${key} × ${count}`).concat(side.unknown_members.length?`未知 × ${side.unknown_members.length}`:[]).join('，')||'无已核实类别';
    return `<strong>类别件数${outcome}</strong><br>A · ${esc(counts(proof.a))}<br>B · ${esc(counts(proof.b))}<br>`;
}
__PAIRED_FURNITURE_SCRIPT__
/** Present the published headline and its evidence for the selected original pair. */
function renderTrialPair(pair,ga,gb){
    if(paired){
        $('stats').innerHTML=`<div class="stat"><strong>${esc(scoreText(pair.scores.composition))}</strong><span>${scoreNames.composition}</span></div>`;
        $('composition').innerHTML=categoryFacts(pair);
        $('formReason').innerHTML=pairedFurnitureDetails(pair,(id,side)=>memberLabel(side==='A'?ga:gb,id));
        return;
    }
    const c=pair.composition.observation,family=c?.family_composition,assignment=c?.assignment;
    const details=pair.overall_details;
    const basisNames={category_counts:'类别件数已区分',extents:'尺寸已区分',effective_specification:'有效规格已核实',composition:'采用构成分',composition_and_form:'构成分经同类形态复核',category_count_bound:'类别件数给出的上限'};
    $('stats').innerHTML=Object.entries(pair.scores).map(([key,q])=>`<div class="stat"><strong>${esc(scoreText(q,key==='overall'?details:null))}</strong><span>${scoreNames[key]} · ${esc(key==='overall'&&details?.basis?basisNames[details.basis]:state(q.status))}${key==='overall'&&q.status==='partial'?' · '+esc(state(q.status)):''}${q.explanation?' · '+esc(q.explanation):''}</span></div>`).join('');
    const outcome={same:'相同',different:'不同',unknown:'待核实'}[family?.conclusion]||'未提供';
    $('composition').innerHTML=`${categoryFirst?categoryFacts(pair):''}<strong>家具族构成${outcome}</strong><br>A · ${esc(familyCounts(family?.a))}<br>B · ${esc(familyCounts(family?.b))}<br>有效规格构成 · ${esc(({same:'相同',different:'不同',unknown:'待核实'})[c?.conclusion]||state(pair.composition.status))}`;
    $('formReason').innerHTML=assignment?`已核实的同族配对上限 ${assignment.maximum_same_family_count} · 原件数 ${ga?.member_count??'—'} : ${gb?.member_count??'—'}<details><summary>查看族签名、配对与未配对成员</summary><pre>${esc(JSON.stringify({family,assignment},null,2))}</pre></details>`:'';
}
/** Switch the result headings and legends to the numerical v4 publication. */
function setupTrial(){
    document.querySelector('header h1').textContent='家具组相似度 · 试算';
    document.querySelector('header p').textContent=paired?'选择两个摆放组，查看类别与件数相似度及配对明细。':'选择两个摆放组，查看'+scoreNames[lead]+'和构成相似度。';
    const guide=$('scope').closest('section');
    guide.querySelector('h2').textContent=paired?'相似度怎么看':'这两个分数怎么看';
    const [first,second]=guide.querySelectorAll('p');
    first.textContent=paired?'矩阵比较两组各个家具类别的件数。选中组对后，可展开查看已配对家具的相似度。':overall?'综合分采用构成分。需要复核且得到同类形态结果时，按涉及的原家具件数扣减。类别件数足以区分但构成分缺证时，显示可证的分数上限。':categoryFirst?'先比较两组的类别件数。构成分在同类中优先配同族，再核对有效规格和实测尺寸。触发形态复核时，按同类发布形态结果及覆盖范围。':'形态分比较两组全部家具的外形和比例。构成分先尽量配对同族家具，再比较每对的形态和实测高、长、宽，并计入多出的件数。';
    second.textContent='两项各用固定 0–1 量尺，越高越相似。形态来自 Analysis / MassPatch 源表面。当前配方仍在校准。';
    document.querySelector('a[href="#matrices"]').textContent=paired?'类别与件数矩阵':'双指标矩阵';
    document.querySelector('a[href="#pairCard"]').textContent='组对证据';
    $('sort').previousSibling.textContent='组对排序';
    $('sort').options[1].text='按'+scoreNames[lead]+'从小到大';
    $('sort').options[2].text='按'+scoreNames[lead]+'从大到小';
    for(const [index,article] of [...$('matrices').querySelectorAll('article')].entries()){
        if(paired&&index===1){article.hidden=true;continue;}
        article.querySelector('h2').textContent=Object.values(scoreNames)[index];
        article.querySelector('p').textContent='固定量尺 0–1，越深越相似。— 未发布自比较，· 未计算，◐ 部分可用，× 不可用或无效。'+(overall&&index===0?' ≤ 仅有上限。':'');
    }
    $('matrices').querySelector('small').textContent='0 → 1';
    $('matrices').querySelector('.chart-key').outerHTML='<div class="key"></div><small>0 → 1</small>';
    $('transport').previousElementSibling.textContent='查看形态比较的成员分摊';
    if(paired){
        $('transport').closest('details').hidden=true;
        $('matrices').querySelector('.matrix-grid').style.gridTemplateColumns='minmax(0, 1fr)';
    }
    $('groupViews').nextElementSibling.hidden=true;
    $('memberDetails').querySelector('p').textContent='每行是一对原家具。cF 是 0–1 的成员形态差异。H / L / W 是两端的米制范围，rH / rL / rW 是 B / A 倍比。';
}
/** Sort browsing options while preserving every published pair. */
function rebuildOptions(selected){const order=$('sort').value;let items=[...data.pairs];if(order!=='id')items.sort((a,b)=>{const va=leadReading(a).observation,vb=leadReading(b).observation;const aok=typeof va==='number',bok=typeof vb==='number';if(!aok||!bok)return aok?-1:bok?1:a.id.localeCompare(b.id);return (order==='asc'?va-vb:vb-va)||a.id.localeCompare(b.id);});$('pairSelect').innerHTML=items.map(p=>`<option value="${esc(p.id)}">${esc(groupLabel(p.group_a))} ↔ ${esc(groupLabel(p.group_b))} · ${trial?scoreNames[lead]:'DF'} ${trial?scoreText(leadReading(p),p.overall_details):num(p.form.observation)}</option>`).join('');if(selected&&pairs.has(selected))$('pairSelect').value=selected;renderPair();}
/** Project coordinates only for display in the declared source basis. */
function dot(point,axis){return point.reduce((sum,x,i)=>sum+x*axis[i],0);}
/** Display saved world sample points; never substitute normalized shape points. */
function projected(g){const basis=data.basis,up=data.up;if(!Array.isArray(basis)||basis.length<2||!Array.isArray(up))return[];return g.members.map((m,i)=>({member:m,index:i,points:(m.sampling.status==='computed'&&m.sampling.coordinate_units==='m'&&Array.isArray(m.sampling.points)?m.sampling.points:[]).map(p=>[dot(p,basis[0]),dot(p,basis[1]),dot(p,up)])}));}
/** Find display framing from sample coordinates, not measured geometry extents. */
function bounds(members,a,b){const points=members.flatMap(m=>m.points);if(!points.length)return null;const av=points.map(p=>p[a]),bv=points.map(p=>p[b]);return [Math.min(...av),Math.max(...av),Math.min(...bv),Math.max(...bv)];}
/** Translate each panel for layout while preserving one shared metric scale. */
function plot(members,a,b,span,title){const box=bounds(members,a,b);if(!box)return `<svg viewBox="0 0 340 340" role="img" aria-label="${esc(title)}"><text x="170" y="165" text-anchor="middle" fill="#7c554a">没有合格的米制采样点</text></svg>`;const cx=(box[0]+box[1])/2,cy=(box[2]+box[3])/2,scale=260/span;let shapes=`<text x="18" y="25" fill="#56687b" font-size="13">${esc(title)}</text>`;for(const m of members){const c=typeColor(m.member);shapes+=m.points.map(p=>`<circle cx="${(170+(p[a]-cx)*scale).toFixed(3)}" cy="${(170-(p[b]-cy)*scale).toFixed(3)}" r="1.7" fill="${c}" fill-opacity=".72"/>`).join('');}const metres=span/4;shapes+=`<path d="M 24 310 h ${260/4}" stroke="#344b62" stroke-width="2"/><text x="24" y="329" fill="#56687b" font-size="11">${metres.toFixed(3)} m</text>`;return `<svg viewBox="0 0 340 340" role="img" aria-label="${esc(title)}；共同米制比例">${shapes}</svg>`;}
/** Keep unknown effective variants visible beside nominal type counts. */
function typeCounts(g){if(!Array.isArray(g.type_counts))return '型号构成未提供';return g.display.nominal_composition_label+'\n'+g.type_counts.map(x=>`${nominalTypeLabel(x.type_ref)}${x.variant_ref?' · '+x.variant_ref:' · 规格依据未提供'} × ${x.count}`).join('\n');}
/** Render group samples and the original published substitute dimensions. */
function groupView(g,side,members,span){if(!g)return '<p class="no-data">缺少原组描述</p>';const types=typeCounts(g);return `<article class="group"><h3>${side} · ${esc(groupLabel(g.id))} <span class="pill">${g.member_count??'数量未提供'} 件</span></h3><div class="mono">${esc(g.id)}</div>${trial?'':`<div class="plots">${plot(members,0,1,span,'平面：水平轴 1 / 2')}${plot(members,0,2,span,'侧面：水平轴 1 / 建筑竖直')}</div>`}<div class="legend">${g.members.map((m,i)=>`<div><span style="color:${typeColor(m)}">●</span> ${esc(memberLabel(g,m.id))}<br><span class="mono">${esc(m.id)}</span>${trial?` · 族 ${esc(m.family?.family_id||state(m.family?.status))}`:m.sampling.status!=='computed'?` · <span class="no-data">采样${esc(state(m.sampling.status))}：${esc(m.sampling.reason)}</span>`:''}</div>`).join('')}</div><details><summary>名义组合、型号计数与逐件尺寸</summary><pre>${esc(types)}</pre><div class="table-wrap"><table><thead><tr><th>成员</th><th>H m</th><th>L m</th><th>W m</th></tr></thead><tbody>${g.members.map(m=>`<tr><td>${esc(m.display.label)}</td><td>${quantity(m.H)}</td><td>${quantity(m.L)}</td><td>${quantity(m.W)}</td></tr>`).join('')}</tbody></table></div></details></article>`;}
/** Render supplied distance facts or their genuine missing state. */
function renderSpatial(pair){const channel=pair.spatial,ob=channel.observation;let html=`<p><span class="pill">${esc(state(channel.status))}</span></p>`;if(!ob){$('spatial').innerHTML=html+`<p>${esc(channel.explanation||'未发布空间参照。')}</p>`;return;}if(!ob.distances?.length){html+='<p>本次没有提供可用的距离输出，因此这里没有近邻、可达或周边权重读数。</p>';}else{html+='<div class="table-wrap"><table><thead><tr><th>距离引用</th><th>状态</th><th>已发布原值</th><th>单位</th></tr></thead><tbody>'+ob.distances.map(d=>`<tr><td class="mono">${esc(JSON.stringify(d.reference))}</td><td>${esc(state(d.status))}</td><td>${d.value===null?'—':esc(typeof d.value==='object'?JSON.stringify(d.value):String(d.value))}</td><td>${esc(d.scale?.units||'未提供')}</td></tr>`).join('')+'</tbody></table></div>';}html+=`<details><summary>原始空间参照与缺失原因</summary><pre>${esc(JSON.stringify(channel,null,2))}</pre></details>`;$('spatial').innerHTML=html;}
/** Explain the saved balanced transport plan without solving a new matching. */
function renderTransport(pair) {
    const details=pair.form_details, plan=details.transport_plan;
    if(categoryFirst){
        const coverage=details.coverage;
        if(!details.form_trigger){$('transport').textContent=overall?'形态'+state(pair.form_evidence.status)+(details.reason?' · '+details.reason:''):'形态未计算';return;}
        const categories=details.categories.map(q=>`<li>${esc(q.category_id)} · ${q.status==='computed'?num(q.similarity):esc(state(q.status))}</li>`).join('');
        $('transport').innerHTML=`<p>形态${overall?' · '+esc(state(pair.form_evidence.status))+(pair.form_evidence.observation===null?'':' · '+num(pair.form_evidence.observation)):''} · A ${coverage.member_ids_a.length}/${coverage.original_member_count_a} · B ${coverage.member_ids_b.length}/${coverage.original_member_count_b}</p>${categories?`<ul>${categories}</ul>`:''}<details><summary>查看类别、原成员与求解依据</summary><pre>${esc(JSON.stringify(details,null,2))}</pre></details>`;
        return;
    }
    const ga=groups.get(pair.group_a), gb=groups.get(pair.group_b);
    const idsA=details.member_ids_a||ga?.members.map(m=>m.id)||[];
    const idsB=details.member_ids_b||gb?.members.map(m=>m.id)||[];
    let html='<p>每组的总质量各为 1，组内每件原家具均分该组质量。形态比较覆盖两组全部成员。分摊表的行是 A 的原成员，列是 B 的原成员。</p>';
    html+='<p class="muted">一件的份额可以分摊到多件。它是形式构成的数值解释，不是“赢家”、替换概率或唯一的家具身份对应。</p>';
    const uniqueness=details.uniqueness==='not_assessed'?'未评估唯一性':details.uniqueness||'未提供唯一性结论';
    html+=`<p>本次分摊的唯一性：<span class="pill">${esc(uniqueness)}</span></p>`;
    if(!Array.isArray(plan)) {
        $('transport').innerHTML=html+'<p class="no-data">没有已发布的完整分摊表。</p>';
        return;
    }
    html+='<div class="table-wrap"><table><thead><tr><th>A 成员</th>';
    html+=idsB.map(id=>`<th title="${esc(id)}">${esc(memberLabel(gb,id))}</th>`).join('')+'<th>A 每件质量</th></tr></thead><tbody>';
    html+=idsA.map((id,i)=>`<tr><td title="${esc(id)}">${esc(memberLabel(ga,id))}</td>${idsB.map((_,j)=>`<td>${num(plan[i]?.[j])}</td>`).join('')}<td>${num(details.mass_a?.[i])}</td></tr>`).join('');
    html+=`<tr><th>B 每件质量</th>${idsB.map((_,j)=>`<td>${num(details.mass_b?.[j])}</td>`).join('')}<td>各组总质量 1</td></tr></tbody></table></div>`;
    html+=`<details><summary>精确质量与分摊原值</summary><pre>${esc(JSON.stringify(details,null,2))}</pre></details>`;
    $('transport').innerHTML=html;
}
/** Join five published channels for the selected original-group pair. */
function renderPair(){const p=currentPair();if(!p){$('pairTitle').textContent='没有已发布组对';return;}const ga=groups.get(p.group_a),gb=groups.get(p.group_b);$('pairTitle').textContent=`${groupLabel(p.group_a)} ↔ ${groupLabel(p.group_b)}：形式构成与尺寸关系`;if(trial){renderTrialPair(p,ga,gb);}else{$('stats').innerHTML=`<div class="stat"><strong>${num(p.form.observation)}</strong><span>组的成员形态构成差异 DF · ${esc(state(p.form.status))}</span></div><div class="stat"><strong>${ga?.member_count??'—'} : ${gb?.member_count??'—'}</strong><span>原成员件数 A : B · 每件质量分别均分</span></div><div class="stat"><strong>0 ～ √2</strong><span>DF / cF 的理论范围，非审美等级</span></div>`;const c=p.composition.observation;const reasonNames={'nominal type multiplicities differ':'已知型号数量构成不同','original member counts differ':'原组家具件数不同','complete type and effective-variant multiset':'已核实完整型号与有效规格的数量构成','one or more reliable type/effective-variant references are missing':'缺少部分可靠型号或有效规格依据'};const conclusion={same:'型号与有效规格构成相同',different:'构成不同',unknown:'构成关系未知'};$('composition').textContent=c?`${nominalRelation(ga,gb)}。完整规格构成：${conclusion[c.conclusion]||c.conclusion}。依据：${reasonNames[c.reason]||c.reason||'未提供'}；状态：${state(p.composition.status)}。`:`${nominalRelation(ga,gb)}。完整规格构成：${state(p.composition.status)}。${p.composition.explanation||''}`;$('formReason').textContent=p.form_details.reason||p.form.explanation||'DF 汇总两组全部成员的归一化形态差异；同一 DF 可以包含不同的局部成员关系，请结合下表阅读。';}const am=ga?projected(ga):[],bm=gb?projected(gb):[];const boxes=[bounds(am,0,1),bounds(am,0,2),bounds(bm,0,1),bounds(bm,0,2)].filter(Boolean);const span=boxes.length?Math.max(...boxes.flatMap(b=>[b[1]-b[0],b[3]-b[2]]))*1.12:1;const displaySpan=span>0?span:1;$('groupViews').innerHTML=groupView(ga,'A',am,displaySpan)+groupView(gb,'B',bm,displaySpan);const rows=p.relations.rows,expected=ga?.member_count!=null&&gb?.member_count!=null?ga.member_count*gb.member_count:null;$('rowCoverage').textContent=`完整成员关系：已发布 ${rows.length} 行${expected!==null?' / 原件数笛卡尔积 '+expected+' 行':''} · ${state(p.relations.status)}`;$('relations').innerHTML=rows.map(r=>`<tr><td title="${esc(r.member_a)}">${esc(memberLabel(ga,r.member_a))}<span class="row-label">${esc(r.member_a)}</span></td><td title="${esc(r.member_b)}">${esc(memberLabel(gb,r.member_b))}<span class="row-label">${esc(r.member_b)}</span></td>${['cF','H_A','L_A','W_A','H_B','L_B','W_B','rH','rL','rW'].map(k=>`<td>${quantity(r[k])}</td>`).join('')}</tr>`).join('');renderTransport(p);renderSpatial(p);renderMemberChart(p);}
/** Read a computed scalar without turning unavailable quantities into zero. */
function scalar(q){return q?.status==='computed'&&typeof q.value==='number'&&Number.isFinite(q.value)?q.value:null;}
/** Draw a visible display axis; its upper bound changes layout, never evidence. */
function chartAxis(x,y,width,maximum,label){let marks=`<text x="${x}" y="${y-29}" font-size="12" fill="#263e56">${esc(label)}</text><path d="M ${x} ${y} h ${width}" stroke="#9baaba"/>`;for(const t of [0,.5,1]){const xx=x+t*width;marks+=`<path d="M ${xx} ${y} v -4" stroke="#7d8fa1"/><text x="${xx}" y="${y-8}" text-anchor="${t===0?'start':t===1?'end':'middle'}" font-size="10" fill="#56687b">${(maximum*t).toFixed(maximum>10?1:2)}</text>`;}return marks;}
/** Switch to an actual published pair through pointer or keyboard activation. */
function selectMatrixPair(event){if(event.type==='keydown'&&!['Enter',' '].includes(event.key))return;const cell=event.target.closest('[data-pair]');if(!cell)return;event.preventDefault();$('pairSelect').value=cell.dataset.pair;renderPair();$('pairCard').scrollIntoView({behavior:'smooth'});}
/** Show full symmetric DF and categorical composition matrices without self values. */
function renderMatrix(){
    const n=data.groups.length,step=20,pad=52,size=n*step+pad+8;
    const counts={same:0,different:0,unknown:0,missing:0};
    for(const pair of data.pairs){const c=pair.composition.observation?.conclusion;counts[c in counts?c:'missing']++;}
    for(const kind of paired?[lead]:[lead,'composition']){
        let shapes='';
        for(let i=0;i<n;i++){
            const g=data.groups[i];
            shapes+=`<text x="${pad-6}" y="${pad+i*step+14}" text-anchor="end" font-size="10" fill="#56687b">${esc(g.label)}</text><text x="${pad+i*step+13}" y="${pad-7}" transform="rotate(-60 ${pad+i*step+13} ${pad-7})" font-size="10" fill="#56687b">${esc(g.label)}</text>`;
            for(let j=0;j<n;j++){
                const a=g.id,b=data.groups[j].id,p=i===j?null:pairs.get(JSON.stringify([a,b].sort()));
                let fill='#dce2e9',symbol=i===j?'—':'×',description='未发布',partialPoint=false;
                if(p&&trial){
                    const q=p.scores[kind];
                    if(typeof q.observation==='number'){
                        fill=color(q.observation);
                        partialPoint=q.status==='partial';
                        symbol=partialPoint?'◐':'';
                    }
                    else if(q.status==='not_evaluated')symbol='·';
                    else if(q.status==='partial')symbol=kind==='overall'&&p.overall_details.upper_bound!==null?'≤':'◐';
                    description=`${scoreNames[kind]} · ${scoreText(q,kind==='overall'?p.overall_details:null)} · ${state(q.status)}`;
                }else if(p&&kind==='form'){
                    const q=p.form;
                    if(q.status==='computed'&&typeof q.observation==='number'&&Number.isFinite(q.observation)){fill=color(q.observation);symbol='';}
                    description=`DF ${num(q.observation)} · ${state(q.status)}`;
                }else if(p){
                    const conclusion=p.composition.observation?.conclusion;
                    const styles={same:[compositionColors.same,'S','相同'],different:[compositionColors.different,'D','不同'],unknown:[compositionColors.unknown,'?','未知']};
                    if(styles[conclusion]){[fill,symbol,description]=styles[conclusion];}
                    else{fill=compositionColors.unavailable;description=state(p.composition.status);}
                    description+=` · ${state(p.composition.status)}`;
                }
                const x=pad+j*step,y=pad+i*step,label=`${g.label} ↔ ${data.groups[j].label} · ${description}`;
                const action=p?` data-pair="${esc(p.id)}" role="button" tabindex="0" aria-label="${esc(label)}" style="cursor:pointer"`:'';
                shapes+=`<g${action}><title>${esc(label)}</title><rect x="${x}" y="${y}" width="18" height="18" rx="1" fill="${fill}"/>${partialPoint?`<circle cx="${x+9}" cy="${y+9}" r="6.5" fill="white"/>`:''}${symbol?`<text x="${x+9}" y="${y+13}" text-anchor="middle" font-size="11" fill="#33475b">${symbol}</text>`:''}</g>`;
            }
        }
        const host=$(kind===lead?'matrix':'compositionMatrix');
        const label=trial?`全部已发布组对的${scoreNames[kind]}，固定量尺 0 到 1`:kind==='form'?'全部已发布组对的 DF，固定量尺 0 到根号二':'全部已发布组对的构成结论，S 相同、D 不同、问号未知';
        host.innerHTML=`<svg viewBox="0 0 ${size} ${size}" role="img" aria-label="${label}">${shapes}</svg>`;
        host.addEventListener('click',selectMatrixPair);host.addEventListener('keydown',selectMatrixPair);
    }
    $('compositionCounts').textContent=trial?`${data.pairs.length} 个组对 · 矩阵两侧显示相同的组对。`:`已发布 ${data.pairs.length} 组对：相同 ${counts.same}，不同 ${counts.different}，未知 ${counts.unknown}，缺失 ${counts.missing}。矩阵上下三角镜像同一组对，不重复计数。`;
}
/** Display all original groups and every member's saved dimension without averaging. */
function renderGroupOverview(){
    const row=32,top=62,height=top+data.groups.length*row+20,width=1160;
    const values=data.groups.flatMap(g=>g.members.flatMap(m=>['H','L','W'].map(k=>scalar(m[k])))).filter(v=>v!==null);
    const maxDimension=Math.max(1,...values)*1.08,maxCount=Math.max(1,...data.groups.map(g=>g.member_count??0));
    let shapes=chartAxis(100,top-12,130,maxCount,'原成员数');
    for(const [index,key] of ['H','L','W'].entries())shapes+=chartAxis(285+index*285,top-12,240,maxDimension,`${key} · 替身范围 (m)`);
    for(const [i,g] of data.groups.entries()){
        const y=top+i*row+14;
        shapes+=`<path d="M 0 ${y+15} h ${width}" stroke="#eef1f5"/><text x="6" y="${y+4}" font-size="12" fill="#263e56"><title>${esc(g.id+' · '+(g.source_name||''))}</title>${esc(g.display.label)}</text>`;
        if(typeof g.member_count==='number')shapes+=`<rect x="100" y="${y-6}" width="${g.member_count/maxCount*130}" height="12" fill="#6385ac"/><text x="${105+g.member_count/maxCount*130}" y="${y+4}" font-size="11" fill="#344b62">${g.member_count}</text>`;
        else shapes+=`<text x="100" y="${y+4}" fill="#7c554a">×</text>`;
        for(const [column,key] of ['H','L','W'].entries())for(const [mi,m] of g.members.entries()){
            const value=scalar(m[key]),x=285+column*285;
            // A small deterministic vertical offset exposes repeated members at equal dimensions.
            const yy=y+(mi-(g.members.length-1)/2)*Math.min(4,20/Math.max(1,g.members.length));
            shapes+=value===null?`<text x="${x+6+mi*9}" y="${yy+4}" fill="#7c554a"><title>${esc(memberLabel(g,m.id)+' · '+key+' · '+state(m[key]?.status))}</title>×</text>`:`<circle cx="${x+value/maxDimension*240}" cy="${yy}" r="3.3" fill="${typeColor(m)}"><title>${esc(memberLabel(g,m.id)+' · '+m.id+' · '+key+' = '+value+' m')}</title></circle>`;
        }
    }
    $('groupOverviewChart').innerHTML=`<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="全部 ${data.groups.length} 原家具组的数量与逐成员 H、L、W 米制范围">${shapes}</svg>`;
    $('groupOverviewTable').innerHTML='<table><thead><tr><th>原组 / 来源名</th><th>原成员 / 来源名</th><th>构成事实</th><th>H m</th><th>L m</th><th>W m</th></tr></thead><tbody>'+data.groups.flatMap(g=>g.members.map(m=>`<tr><td><strong>${esc(groupLabel(g.id))}</strong><div class="overview-id mono">${esc(g.id)}</div>${g.member_count??'—'} 件 · ${esc(state(g.status))}</td><td>${esc(memberLabel(g,m.id))}<div class="overview-id mono">${esc(m.id)}</div></td><td style="white-space:pre-wrap">${esc(typeCounts(g))}</td><td>${quantity(m.H)}</td><td>${quantity(m.L)}</td><td>${quantity(m.W)}</td></tr>`)).join('')+'</tbody></table>';
}
/** Plot each saved member-pair cF, endpoint dimensions and directed B/A ratios. */
function renderMemberChart(pair){
    const rows=pair.relations.rows,ga=groups.get(pair.group_a),gb=groups.get(pair.group_b);
    const top=72,row=40,width=1260,height=top+Math.max(rows.length,1)*row+20,left=170,step=155,plotWidth=128;
    const dimensions=rows.flatMap(r=>['H_A','L_A','W_A','H_B','L_B','W_B'].map(k=>scalar(r[k]))).filter(v=>v!==null);
    const ratios=rows.flatMap(r=>['rH','rL','rW'].map(k=>scalar(r[k]))).filter(v=>v!==null);
    const dimensionMax=Math.max(1,...dimensions)*1.08,ratioMax=Math.max(1,...ratios)*1.08;
    const cfMax=trial?1:Math.SQRT2;
    const columns=[['cF',cfMax],['H · m',dimensionMax],['L · m',dimensionMax],['W · m',dimensionMax],['rH · B/A',ratioMax],['rL · B/A',ratioMax],['rW · B/A',ratioMax]];
    let shapes=columns.map(([label,max],i)=>chartAxis(left+i*step,top-16,plotWidth,max,label)).join('');
    for(const i of [4,5,6]){const x=left+i*step+plotWidth/ratioMax;shapes+=`<path d="M ${x} ${top-10} V ${height-10}" stroke="#7b8796" stroke-dasharray="4 4"/><text x="${x}" y="${height-1}" text-anchor="middle" font-size="10" fill="#56687b">1</text>`;}
    for(const [i,r] of rows.entries()){
        const a=ga?.members.find(m=>m.id===r.member_a),b=gb?.members.find(m=>m.id===r.member_b);
        const y=top+i*row+12,labelA=`A ${a?.display.label||r.member_a} [${a?.display.nominal_type_id||'?'}]`,labelB=`B ${b?.display.label||r.member_b} [${b?.display.nominal_type_id||'?'}]`;
        shapes+=`<path d="M 0 ${y+20} h ${width}" stroke="#edf1f5"/><text x="4" y="${y-3}" font-size="11" fill="#344b62"><title>${esc(r.member_a+' ↔ '+r.member_b)}</title>${esc(labelA)}<tspan x="4" dy="14">${esc(labelB)}</tspan></text>`;
        const cf=scalar(r.cF);
        shapes+=cf===null?`<text x="${left+5}" y="${y+4}" fill="#7c554a">×</text>`:`<rect x="${left}" y="${y-6}" width="${cf/cfMax*plotWidth}" height="12" fill="#416da4"><title>${esc('cF = '+cf+' · '+r.cF.status)}</title></rect><text x="${left}" y="${y+17}" font-size="9" fill="#344b62">${num(cf)}</text>`;
        for(const [column,key] of ['H','L','W'].entries())for(const [side,member,dy] of [['A',a,-4],['B',b,5]]){
            const q=r[`${key}_${side}`],value=scalar(q),x=left+(column+1)*step;
            if(value===null){shapes+=`<text x="${x+5}" y="${y+dy+4}" font-size="12" fill="#7c554a"><title>${esc(side+' '+key+' · '+state(q?.status))}</title>×</text>`;continue;}
            const xx=x+value/dimensionMax*plotWidth,yy=y+dy,title=`<title>${esc(side+' '+member?.display.label+' · '+member?.display.nominal_type_label+' · '+key+' = '+value+' m')}</title>`,colorValue=typeColor(member);
            shapes+=side==='A'?`<circle cx="${xx}" cy="${yy}" r="3.5" fill="${colorValue}" stroke="#344b62" stroke-width=".5">${title}</circle>`:`<rect x="${xx-3.5}" y="${yy-3.5}" width="7" height="7" fill="${colorValue}" stroke="#344b62" stroke-width=".5">${title}</rect>`;
        }
        for(const [column,key] of ['rH','rL','rW'].entries()){
            const q=r[key],value=scalar(q),x=left+(column+4)*step;
            shapes+=value===null?`<text x="${x+5}" y="${y+4}" fill="#7c554a"><title>${esc(key+' · '+state(q?.status))}</title>×</text>`:`<circle cx="${x+value/ratioMax*plotWidth}" cy="${y}" r="3.5" fill="#546578"><title>${esc(key+' = '+value+' · B/A')}</title></circle><text x="${x}" y="${y+17}" font-size="9" fill="#344b62">${num(value)}</text>`;
        }
    }
    if(!rows.length)shapes+=`<text x="20" y="${top+20}" fill="#7c554a">没有已发布成员关系行 · ${esc(state(pair.relations.status))}</text>`;
    $('memberChartTitle').textContent=`${groupLabel(pair.group_a)} ↔ ${groupLabel(pair.group_b)} · ${rows.length} 行`;
    $('memberRelationChart').innerHTML=`<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="所选组对的全部 ${rows.length} 条成员关系：cF、两端 H L W 和 B/A 倍比">${shapes}</svg>`;
}
/** Expose source identity, recipe and artifact links for traceability. */
function renderMetadata(){const source=data.source_identity||{};$('metadata').innerHTML=`<p>当前页面仅呈现保存的结果，没有重新计算形态、尺寸或距离。</p><p class="mono">package ${esc(data.package_id)} · ${esc(data.output_function)} / ${esc(data.output_function_version)}<br>output identity ${esc(data.output_identity)}<br>payload fingerprint ${esc(data.payload_fingerprint)}<br>IFC SHA256 ${esc(source.sha256)}<br>IFC ${esc(source.path)}<br>源文件未变：${esc(String(data.source_unchanged))}<br>替身策略 ${esc(data.overlap_policy)}</p><h3>本次工程配方</h3><pre>${esc(JSON.stringify(data.recipe,null,2))}</pre><h3>输入文件</h3><ul>${data.files.map(f=>`<li><a href="${esc(f.href)}">${esc(f.name)}</a><div class="mono">${esc(f.path)}<br>SHA256 ${esc(f.sha256)}</div></li>`).join('')}</ul><h3>已发布渠道数量</h3><pre>${esc(JSON.stringify(data.channel_counts,null,2))}</pre>`;}
$('scope').textContent=`${semantics.counts.nominal_types} 种名义型号 · ${semantics.counts.nominal_compositions} 种型号数量组合 · ${semantics.counts.group_instances} 个摆放组实例 · ${semantics.counts.member_instances} 个成员实例 · ${data.pairs.length} 个实例对 / ${data.member_row_count} 行成员关系`;
if(trial)setupTrial();
$('sort').addEventListener('change',()=>rebuildOptions($('pairSelect').value));$('pairSelect').addEventListener('change',renderPair);rebuildOptions();renderMatrix();renderGroupOverview();renderMetadata();renderSemanticSummary();
</script></body></html>'''.replace('__PAIRED_FURNITURE_SCRIPT__', PAIRED_FURNITURE_SCRIPT)


def main(argv=None):
    """Write a self-contained browser view and a small real-artifact coverage receipt."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    input_dir, output_dir = args.input_dir.resolve(), args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "index.html"
    if output_path.exists():
        raise FileExistsError("choose a new output directory to preserve the earlier view")
    payload = build_payload(input_dir, output_path)
    # Closing tags inside names cannot terminate the data block; content remains JSON.
    serialized = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    serialized = serialized.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    output_path.write_text(HTML.replace("__DATA__", serialized), encoding="utf-8")
    source_raw = _load(input_dir / "raw_output.json")
    source_rows = sum(len((record.get("observation") or {}).get("relations", ()))
                      for record in source_raw.get("outputs", ()) if record.get("channel") == CHANNELS[3])
    if source_rows != payload["member_row_count"]:
        raise AssertionError("the view lost published member rows")
    group_by_id = {group["id"]: group for group in payload["groups"]}
    coverage = [{"pair_id": pair["id"], "published_rows": len(pair["relations"]["rows"]),
                 "expected_member_product": (group_by_id[pair["group_a"]]["member_count"]
                                             * group_by_id[pair["group_b"]]["member_count"])
                 if (pair["group_a"] in group_by_id and pair["group_b"] in group_by_id
                     and group_by_id[pair["group_a"]]["member_count"] is not None
                     and group_by_id[pair["group_b"]]["member_count"] is not None) else None}
                for pair in payload["pairs"]]
    values = [pair["form"]["observation"] for pair in payload["pairs"]
              if pair["form"]["status"] == "computed" and isinstance(pair["form"]["observation"], (float, int))]
    receipt = {"schema": "group-form-scale-view-receipt/v1", "input_directory": str(input_dir),
               "html": str(output_path), "html_sha256": _hash(output_path),
               "original_groups": len(payload["groups"]), "published_pairs": len(payload["pairs"]),
               "published_member_rows": source_rows, "embedded_member_rows": payload["member_row_count"],
               "embedded_sample_points": sum(len(member["sampling"].get("points") or ())
                                             for group in payload["groups"] for member in group["members"]),
               "channel_counts": payload["channel_counts"], "finite_json": True,
               "all_pair_row_products_match": all(row["expected_member_product"] == row["published_rows"]
                                                   for row in coverage),
               "pair_row_coverage": coverage,
               "state_histogram": {channel: dict(Counter(record.get("status") for record in source_raw["outputs"]
                                                           if record.get("channel") == channel))
                                   for channel in payload["channel_counts"]},
               "DF_published_value_diagnostics": {"count": len(values), "minimum": min(values) if values else None,
                                                   "maximum": max(values) if values else None,
                                                   "median": median(values) if values else None},
               "publication": {key: payload[key] for key in
                               ("package_id", "output_function", "output_function_version",
                                "output_identity", "payload_fingerprint")},
               "composition_conclusions": dict(Counter(
                   pair["composition"].get("observation", {}).get("conclusion", "not_available")
                   if isinstance(pair["composition"].get("observation"), dict) else "not_available"
                   for pair in payload["pairs"])),
               "metric_recomputation": False, "source_ifc_read": False,
               "display_semantics": {"schema": payload["display_semantics"]["schema"],
                                     "counts": payload["display_semantics"]["counts"],
                                     "helper_path": str(SEMANTICS_HELPER),
                                     "helper_sha256": _hash(SEMANTICS_HELPER)},
               "input_artifacts": payload["files"]}
    if payload["output_function_version"] in SCORE_SCALES:
        receipt.update(calibration=payload["calibration"], numeric_mode=payload["numeric_mode"],
                       score_display_ranges={name: [0, 1] for name in (
                           {"6": OVERALL_SCORE_CHANNELS, "7": PAIRED_SCORE_CHANNELS}.get(
                               payload["output_function_version"], SCORE_CHANNELS))})
    (output_dir / "view_receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({key: receipt[key] for key in ("html", "html_sha256", "original_groups", "published_pairs", "embedded_member_rows", "embedded_sample_points")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
