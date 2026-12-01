"""Overlay saved Form + Scale facts on the complete source-substitute plan.

This design viewer reads an authenticated saved HTML payload and projected
source geometry. It computes no form, dimensions, transport, or distances.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys


# Resolve the same display adapter used by the result reader and static views.
SEMANTICS_HELPER = Path(__file__).resolve().with_name("form_scale_display_semantics.py")
if str(SEMANTICS_HELPER.parent) not in sys.path:
    sys.path.insert(0, str(SEMANTICS_HELPER.parent))
from form_scale_display_semantics import PAIRED_FURNITURE_SCRIPT, with_display_semantics


def _load(path):
    """Read strict JSON while rejecting nonfinite data in saved inputs."""
    return json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=_invalid_constant)


def _invalid_constant(value):
    """Prevent an invalid JSON number from being displayed as a real value."""
    raise ValueError(f"nonfinite JSON constant: {value}")


def _hash(path):
    """Bind the viewer to the exact saved input bytes without reading IFC."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_plan_geometry(published, geometry):
    """Bind the original group and member inventory, metre plane and source IFC."""
    if geometry.get("coordinate_units") != "m":
        raise ValueError("plan geometry must declare metre coordinates")
    groups = {group["id"]: group for group in published["groups"]}
    geometry_groups = {group["id"]: group for group in geometry["groups"]}
    if len(geometry_groups) != len(geometry["groups"]) or set(groups) != set(geometry_groups):
        raise ValueError("plan geometry must preserve every original group exactly once")
    member_groups = {member["id"]: group["id"] for group in groups.values()
                     for member in group["members"]}
    plan_members = {member["id"]: member for member in geometry["members"]}
    if len(plan_members) != len(geometry["members"]) or set(member_groups) != set(plan_members):
        raise ValueError("plan geometry must preserve every original member exactly once")
    for identity, group_id in member_groups.items():
        if plan_members[identity]["group_id"] != group_id:
            raise ValueError(f"plan member belongs to another original group: {identity}")
    # The geometry helper already projected source triangles. A second transform
    # would displace the real layout, so require its original plane to agree.
    plane = geometry.get("analysis_plane", {})
    if plane.get("origin") != published.get("origin") or plane.get("basis") != published.get("basis"):
        raise ValueError("saved facts and geometry do not share the same analysis plane")
    old_source = published.get("source_identity") or {}
    new_source = geometry.get("source_identity") or {}
    if not old_source.get("sha256") or old_source["sha256"] != new_source.get("sha256"):
        raise ValueError("saved facts and geometry do not share the source IFC identity")


def build_payload(view_dir, geometry_path):
    """Authenticate saved publications and bind every original member to its plan."""
    html_path = view_dir / "index.html"
    receipt_path = view_dir / "view_receipt.json"
    receipt = _load(receipt_path)
    if receipt.get("html_sha256") != _hash(html_path):
        raise ValueError("saved readable-view bytes do not match their receipt")
    match = re.search(r'<script id="published-data" type="application/json">(.*?)</script>',
                      html_path.read_text(encoding="utf-8"), re.DOTALL)
    if match is None:
        raise ValueError("saved published-data block is absent")
    published = with_display_semantics(json.loads(match.group(1), parse_constant=_invalid_constant))
    geometry = _load(geometry_path)
    validate_plan_geometry(published, geometry)
    # Samples and mesh arrays are unnecessary for this display. Keep all published
    # relation rows and the complete projected polygon boundaries instead.
    for group in published["groups"]:
        for member in group["members"]:
            member.pop("sampling", None)
    geometry = {**geometry, "members": [{key: value for key, value in member.items()
                                          if key != "meshes"}
                                         for member in geometry["members"]]}
    payload = {"schema": "group-form-scale-plan-view/v1", "published": published,
               "geometry": geometry,
               "inputs": [{"path": str(path), "sha256": _hash(path)} for path in
                          (html_path, receipt_path, geometry_path)]}
    json.dumps(payload, allow_nan=False)
    return payload


HTML = r'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>家具形态与尺度 · 真实平面</title><style>
:root{color-scheme:light;--ink:#172b3e;--muted:#566b7b;--line:#d9e1e8;--blue:#245c96;--panel:#fff;--paper:#f3f6f8}
*{box-sizing:border-box}body{margin:0;color:var(--ink);background:var(--paper);font:14px/1.55 "Segoe UI","Microsoft YaHei",sans-serif}header{background:white;border-bottom:1px solid var(--line);padding:15px 22px}h1{margin:0;font-size:24px;font-weight:600}h2{font-size:17px;margin:0 0 9px}h3{font-size:14px;margin:13px 0 7px}p{margin:5px 0 10px}.muted,small{color:var(--muted)}.toolbar{display:flex;align-items:end;gap:16px;flex-wrap:wrap;padding-top:11px}label{display:grid;gap:3px;font-size:12px}select,button{font:inherit;color:var(--ink);border:1px solid #b9c7d4;background:#fff;border-radius:6px;padding:7px 9px}button{cursor:pointer}button:hover,button[aria-pressed=true]{background:#e8f0f8;border-color:#4876a6}.modes{display:flex;gap:5px;flex-wrap:wrap}.layout{display:grid;grid-template-columns:minmax(0,1fr) 365px;gap:0;min-height:calc(100vh - 160px)}.map-wrap{position:relative;padding:12px;min-width:0}.map{height:calc(100vh - 200px);min-height:520px;background:#fff;border:1px solid var(--line);border-radius:8px;overflow:hidden}.map svg{display:block;width:100%;height:100%;touch-action:none;cursor:grab}.map svg.dragging{cursor:grabbing}.map path.member{vector-effect:non-scaling-stroke;cursor:pointer;stroke-width:1.1;stroke:#536675;transition:fill .12s}.map path.member:hover,.map path.member:focus{stroke:#071f35;stroke-width:3;outline:none}.map path.reference{stroke:#245c96;stroke-width:2}.map path.target{stroke:#101f2f;stroke-width:2.2}.map path.row-a{stroke:#007b92;stroke-width:4}.map path.row-b{stroke:#b14781;stroke-width:4}.map text{pointer-events:none;paint-order:stroke;stroke:#fff;stroke-width:.075;stroke-linejoin:round;fill:#20374b}.map .group-label{font-weight:600}.map .value-label{fill:#34495b}.map .member-label{font-weight:500}.legend{position:static;margin-top:8px;background:#fff;border:1px solid #d7e1e9;border-radius:7px;padding:10px 12px;font-size:12px;max-width:none}.colorbar{height:9px;width:210px;background:linear-gradient(90deg,#edf5ff,#234d97);margin:5px 0 2px}.legend-range{display:flex;justify-content:space-between;width:210px}.swatch{display:inline-block;width:12px;height:12px;border:1px solid #788b9d;vertical-align:-2px;margin-right:4px}.swatch.ref{background:repeating-linear-gradient(45deg,#d9e9f7 0px,#d9e9f7 3px,#93b3d3 3px,#93b3d3 4px)}.map-note{font-size:12px;color:var(--muted);padding:7px 3px}.sidebar{background:white;border-left:1px solid var(--line);padding:18px;max-height:calc(100vh - 160px);overflow:auto}.section{padding:15px 0;border-bottom:1px solid var(--line)}.section:first-child{padding-top:0}.pill{display:inline-block;background:#eaf0f6;color:#3a5870;border-radius:4px;font-size:12px;padding:2px 7px}.big-value{font-size:29px;line-height:1.3;font-weight:600;margin:5px 0}.id,code{font:11px/1.6 Consolas,monospace;overflow-wrap:anywhere}.fact-grid{display:grid;grid-template-columns:1fr 1fr;gap:5px 12px;font-size:13px}.fact-grid strong{font-weight:600}.member-buttons{display:flex;gap:5px;flex-wrap:wrap}.member-buttons button{font-size:12px;padding:5px 7px}.full{width:100%}.relation-table{width:100%;border-collapse:collapse;font-size:12px}.relation-table td,.relation-table th{padding:5px 3px;border-bottom:1px solid #e3eaf0;text-align:right}.relation-table td:first-child,.relation-table th:first-child{text-align:left}.source-details{font-size:12px;padding:10px 0}.source-details pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:10px}.row-key{display:inline-flex;align-items:center;gap:4px;font-size:12px;margin-right:8px}.row-key i{display:inline-block;width:11px;height:11px}.a-key{border:3px solid #007b92;border-radius:50%}.b-key{border:3px solid #b14781}.floating-tools{position:absolute;right:25px;top:24px;display:flex;gap:5px}.floating-tools button{padding:6px 10px;box-shadow:0 1px 3px #d7e0e8}.no-data{color:#795b4b}summary{cursor:pointer}.hidden{display:none!important}@media(max-width:1000px){.layout{grid-template-columns:1fr}.sidebar{max-height:none;border-left:0;border-top:1px solid var(--line)}.map{height:68vh;min-height:450px}header{padding:12px}.toolbar{gap:10px}}
</style></head><body>
<header><h1>家具形态与尺度 · 真实平面</h1><p class="muted" id="scope"></p><div class="toolbar"><div><label>显示内容</label><div class="modes" id="modes"><button data-mode="nominal_composition" aria-pressed="true">名义数量组合</button><button data-mode="nominal_type" aria-pressed="false">名义型号</button><button data-mode="form" aria-pressed="false">实例间 DF</button><button data-mode="composition" aria-pressed="false">完整规格构成关系</button><button data-mode="paired" aria-pressed="false">已配对家具相似度</button><button data-mode="description" aria-pressed="false">摆放组实例</button><button data-mode="dimension" aria-pressed="false">成员实例尺寸</button></div></div><label>相似度 / 关系的参照摆放实例<select id="reference"></select></label><label id="dimensionControl" class="hidden">显示哪项原尺寸<select id="dimension"><option value="H">H · 高度（m）</option><option value="L">L · 水平长边（m）</option><option value="W">W · 水平短边（m）</option></select></label><label><span>成员编号</span><span><input id="memberLabels" type="checkbox" checked> 型号 / 尺寸模式显示逐件编号</span></label></div></header>
<main class="layout"><section class="map-wrap"><div class="map"><svg id="plan" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="全部原家具组与成员替身在原坐标中的平面轮廓"><defs><pattern id="referenceHatch" patternUnits="userSpaceOnUse" width="0.16" height="0.16" patternTransform="rotate(45)"><rect width=".16" height=".16" fill="#d9e9f7"/><path d="M 0 0 V .16" stroke="#93b3d3" stroke-width=".045"/></pattern><pattern id="missingHatch" patternUnits="userSpaceOnUse" width=".18" height=".18"><rect width=".18" height=".18" fill="#e7e8e9"/><path d="M 0 0 L .18 .18 M .18 0 L 0 .18" stroke="#b2b8bd" stroke-width=".02"/></pattern></defs><g id="members"></g><g id="labels"></g><g id="scaleBar"></g></svg></div><div class="floating-tools"><button id="zoomIn" aria-label="放大平面">＋</button><button id="zoomOut" aria-label="缩小平面">－</button><button id="reset">恢复全图</button></div><div class="legend" id="legend"></div><div class="map-note">轮廓保持原平面坐标和米制比例。点击家具查看；滚轮缩放，拖动空白处平移。轮廓来自完整 Analysis / MassPatch 替身投影，未画房间边界。</div></section>
<aside class="sidebar"><section class="section"><h2 id="selectedTitle">选中家具组</h2><div id="selectedFacts"></div></section><section class="section"><h2 id="pairTitle">与参照组的关系</h2><div id="pairFacts"></div></section><section class="section"><h2>成员形态—尺度详情</h2><p class="muted">在真实位置点击成员，或选择下方原成员关系行。全部已发布成员行保留。</p><label>所选原组对的成员行<select class="full" id="relation"></select></label><div id="relationFacts"></div></section><section class="section"><h2>所选摆放组的成员实例</h2><div id="memberList" class="member-buttons"></div><div id="memberFacts"></div></section><section class="section"><details><summary>下载保存的平面图</summary><p class="muted">两项主要指标图均以 G01 为参照；成员详情为 G01 / G02 第 1 条原成员行。</p><p>名义组合：<a href="nominal_composition_plan.png">PNG</a> · <a href="nominal_composition_plan.svg">SVG</a><br>名义型号：<a href="furniture_type_plan.png">PNG</a> · <a href="furniture_type_plan.svg">SVG</a><br>DF：<a href="df_plan.png">PNG</a> · <a href="df_plan.svg">SVG</a><br>构成：<a href="composition_plan.png">PNG</a> · <a href="composition_plan.svg">SVG</a><br>组描述：<a href="group_description_plan.png">PNG</a> · <a href="group_description_plan.svg">SVG</a><br>成员形态—尺度：<a href="member_form_scale_plan.png">PNG</a> · <a href="member_form_scale_plan.svg">SVG</a></p><p><a href="static_gallery.html">打开平面图总览</a></p></details></section><details class="source-details"><summary>来源、状态与显示约定</summary><div id="sourceFacts"></div></details></aside></main>
<script id="plan-data" type="application/json">__DATA__</script><script>
'use strict';
const data=JSON.parse(document.getElementById('plan-data').textContent),published=data.published,geometry=data.geometry;
const version=published.output_function_version, overall=version==='6', paired=version==='7';
const trial=['4','5','6','7'].includes(version), categoryFirst=['5','6','7'].includes(version);
const lead=paired?'composition':overall?'overall':'form';
const scoreNames=paired?{composition:'类别与件数相似度',paired:'已配对家具相似度'}:{[lead]:overall?'家具组综合相似度':'成员形态相似度',composition:'构成相似度'};
const groups=new Map(published.groups.map(g=>[g.id,g])),pairs=new Map(published.pairs.map(p=>[p.id,p]));
const shapeMembers=new Map(geometry.members.map(m=>[m.id,m])),memberOwners=new Map(published.groups.flatMap(g=>g.members.map(m=>[m.id,g.id])));
const semantics=published.display_semantics,nominalTypes=new Map(semantics.types.map(t=>[t.id,t])),nominalCompositions=new Map(semantics.compositions.map(c=>[c.id,c]));
const compositionColors={same:'#b7dcca',different:'#9fc9e4',unknown:'#fff1cc',unavailable:'#dfb6c7'};
const members=new Map(published.groups.flatMap(g=>g.members.map(m=>[m.id,{...m,label:m.display.label,group_id:g.id}])));
const $=id=>document.getElementById(id),svg=$('plan');
let mode=(overall||paired)?lead:'nominal_composition',reference=published.groups[0]?.id,target=published.groups[1]?.id||reference,selectedMember=null,selectedRow=null,view=null,drag=null;
const stateNames={computed:'已计算',partial:'部分可用',not_available:'不可用',not_evaluated:'未计算',unknown:'未知',invalid:'无效',ambiguous:'多解待定'};
/** Escape original labels and identifiers before inserting any HTML. */
function esc(value){return String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
/** Translate a saved status without creating availability that was not published. */
function state(value){return stateNames[value]||value||'未提供';}
/** Round display text only; exact published values remain in the embedded data. */
function num(value,digits=4){return typeof value==='number'&&Number.isFinite(value)?value.toFixed(digits):'—';}
/** Read only a computed, finite published scalar. */
function scalar(quantity){return quantity?.status==='computed'&&typeof quantity.value==='number'&&Number.isFinite(quantity.value)?quantity.value:null;}
/** Keep each unavailable quantity and its reason visible in the details. */
function quantity(q,unit=''){const value=scalar(q);return value===null?`<span class="no-data" title="${esc(q?.reason)}">${esc(state(q?.status))}</span>`:`<span title="${esc(String(value)+' · '+state(q.status))}">${num(value,6)}${unit?' '+esc(unit):''}</span>`;}
/** Label original groups consistently while retaining their full source identity. */
function groupLabel(id){const g=groups.get(id);return g?`${g.display.label} · ${g.display.nominal_composition_id||'名义组合未知'} · ${g.member_count??'—'} 件`:id;}
/** Locate a canonical saved pair; the current reference does not redefine A or B. */
function pairFor(a,b){return a===b?null:pairs.get(JSON.stringify([a,b].sort()));}
/** Format a score at display precision while retaining the saved state. */
function scoreText(score,digits=overall?9:6,details){
    if(typeof score?.observation==='number')return num(score.observation,digits);
    const bound=details?.upper_bound;
    if(typeof bound!=='number')return state(score?.status);
    // A rounded multiplication can land on an integer below the saved bound.
    const scale=10**digits, units=Math.ceil(bound*scale);
    return '≤ '+num((units+(units/scale<bound?1:0))/scale,digits);
}
/** Show a group signature only from the published original-member counts. */
function familyCounts(signature){return Object.entries(signature?.counts||{}).map(([key,count])=>`${key} × ${count}`).join('，')||'无已核实族';}
__PAIRED_FURNITURE_SCRIPT__
/** Show the headline and inspectable furniture evidence for the chosen pair. */
function trialPairFacts(pair){
    if(paired){
        const category=pair.composition.observation.category_composition;
        return `<p><strong>${scoreNames.composition} · ${esc(scoreText(pair.scores.composition))}</strong><br><strong>${scoreNames.paired} · ${esc(scoreText(pair.scores.paired,6,pair.paired_details))}</strong><br>A · ${esc(familyCounts(category.a).replace('族','类别'))}<br>B · ${esc(familyCounts(category.b).replace('族','类别'))}</p>`+
            pairedFurnitureDetails(pair,id=>members.get(id)?.display.label||id);
    }
    const c=pair.composition.observation,family=c?.family_composition,assignment=c?.assignment;
    const familyOutcome={same:'相同',different:'不同',unknown:'待核实'}[family?.conclusion]||'未提供';
    const details=pair.overall_details;
    const basisNames={category_counts:'类别件数已区分',extents:'尺寸已区分',effective_specification:'有效规格已核实',composition:'采用构成分',composition_and_form:'构成分经同类形态复核',category_count_bound:'类别件数给出的上限'};
    const scores=Object.entries(pair.scores).map(([key,q])=>`<p><strong>${scoreNames[key]} · ${esc(scoreText(q,overall?9:6,key==='overall'?details:null))}</strong>${key==='overall'&&details?.basis?'<br>'+esc(basisNames[details.basis]):''}${key==='overall'&&q.status==='partial'?' · '+esc(state(q.status)):''}${q.explanation?`<br><span class="muted">${esc(q.explanation)}</span>`:''}</p>`).join('');
    const category=c?.category_composition,shape=pair.form_details,coverage=shape.coverage;
    const outcome={same:'一致',different:'不同',unknown:'证据不足'}[category?.conclusion];
    const coverageFacts=categoryFirst&&shape.form_trigger?`<p>形态覆盖 · A ${coverage.member_ids_a.length}/${coverage.original_member_count_a} · B ${coverage.member_ids_b.length}/${coverage.original_member_count_b}</p>${shape.categories.map(q=>`<p>${esc(q.category_id)} · ${q.status==='computed'?num(q.similarity):esc(state(q.status))}</p>`).join('')}`:'';
    const review=overall?`<details><summary>查看形态证据 · ${esc(state(pair.form_evidence.status))}</summary>${pair.form_evidence.observation===null?'':`<p>成员形态相似度 ${num(pair.form_evidence.observation,9)}</p>`}${coverageFacts}${shape.reason?`<p>${esc(shape.reason)}</p>`:''}</details>`:coverageFacts;
    return `${scores}<p class="muted">固定 0–1 · 越高越相似 · 试算</p>${categoryFirst?`<p><strong>类别件数${outcome}</strong></p>${review}`:''}<p><strong>家具族构成${familyOutcome}</strong><br>A · ${esc(familyCounts(family?.a))}<br>B · ${esc(familyCounts(family?.b))}</p><p>有效规格构成 · ${esc(({same:'相同',different:'不同',unknown:'待核实'})[c?.conclusion]||state(pair.composition.status))}</p><details><summary>查看计数、配对与未配对成员</summary><pre class="id">${esc(JSON.stringify({category,family,assignment},null,2))}</pre></details><p class="muted">A = ${esc(groups.get(pair.group_a).display.label)}，B = ${esc(groups.get(pair.group_b).display.label)} · 空间距离 ${esc(state(pair.spatial.status))}</p>`;
}
/** Use one declared numerical ruler for colors, without thresholds or new scores. */
function color(value,maximum=Math.SQRT2){if(typeof value!=='number'||!Number.isFinite(value))return 'url(#missingHatch)';const t=Math.max(0,Math.min(1,value/maximum));return `rgb(${[237,245,255].map((v,i)=>Math.round(v+([35,77,151][i]-v)*t)).join(',')})`;}
/** Preserve polygon holes and all disconnected projected substitute components. */
function polygonPath(polygons){return polygons.map(p=>[p.exterior,...(p.holes||[])].map(r=>r.map((point,i)=>`${i?'L':'M'}${point[0]},${-point[1]}`).join(' ')+' Z').join(' ')).join(' ');}
/** Return the display center of a group's retained source-geometry bounds. */
function groupCenter(group){const shapes=group.members.map(m=>shapeMembers.get(m.id)).filter(Boolean),bounds=shapes.map(m=>m.plan_bounds);return [(Math.min(...bounds.map(b=>b[0]))+Math.max(...bounds.map(b=>b[2])))/2,-(Math.min(...bounds.map(b=>b[1]))+Math.max(...bounds.map(b=>b[3])))/2];}
/** Name nominal count equality independently of complete variant qualification. */
function nominalRelation(a,b){const ca=a?.display.nominal_composition_id,cb=b?.display.nominal_composition_id;return ca&&cb?(ca===cb?'名义型号数量组合相同':'名义型号数量组合不同'):'名义型号数量组合未知';}
/** Translate saved composition proof text while retaining its original JSON value. */
function compositionReason(reason){return ({'nominal type multiplicities differ':'已知型号数量构成不同','original member counts differ':'原组家具件数不同','complete type and effective-variant multiset':'已核实完整型号与有效规格的数量构成','one or more reliable type/effective-variant references are missing':'缺少部分可靠型号或有效规格依据'})[reason]||reason||'';}
/** Use the shared catalog color to identify one declared nominal type. */
function typeColor(member){return nominalTypes.get(member?.display.nominal_type_id)?.color||'#aeb8c2';}
/** Show original quantities and catalog identities at the actual placement positions. */
function labelFor(group){
    if(mode==='description')return [group.display.label,`${group.display.nominal_composition_id||'组合未知'} · ${group.member_count??'—'} 件`];
    if(mode==='nominal_composition'||mode==='nominal_type')return [group.display.label,group.display.nominal_composition_id||'名义组合未知'];
    if(group.id===reference)return [group.display.label,'参照'];
    const pair=pairFor(reference,group.id);
    if(trial){
        const score=pair?.scores[mode], details=mode==='overall'?pair?.overall_details:mode==='paired'?pair?.paired_details:null;
        const partial=mode==='overall'&&score?.status==='partial'&&typeof score.observation==='number';
        return [group.display.label,scoreText(score,3,details)+(partial?' *':'')];
    }
    if(mode==='composition'){const conclusion=pair?.composition.observation?.conclusion;return [group.display.label,({same:'完整构成相同',different:'完整构成不同',unknown:'完整构成未知'})[conclusion]||state(pair?.composition.status)];}
    return [group.display.label,pair?.form.status==='computed'?`DF ${num(pair.form.observation,3)}`:state(pair?.form.status)];
}
/** Keep categorical identity colors separate from continuous form or meter scales. */
function fillFor(member){
    const group=groups.get(member.group_id),fact=members.get(member.id);
    if(mode==='nominal_type')return typeColor(fact);
    if(mode==='nominal_composition')return nominalCompositions.get(group.display.nominal_composition_id)?.color||'url(#missingHatch)';
    if(mode==='dimension'){const key=$('dimension').value;return color(scalar(fact?.[key]),dimensionMaximum(key));}
    if(mode==='description')return '#d8e3ec';
    if(group.id===reference)return 'url(#referenceHatch)';
    const pair=pairFor(reference,group.id);
    if(trial)return color(pair?.scores[mode]?.observation,1);
    if(mode==='composition')return compositionColors[pair?.composition.observation?.conclusion]||compositionColors.unavailable;
    return pair?.form.status==='computed'?color(pair.form.observation):'url(#missingHatch)';
}
/** Derive only the meter-axis extent from every published member dimension. */
function dimensionMaximum(key){const values=[...members.values()].map(m=>scalar(m[key])).filter(v=>v!==null);return values.length?Math.max(...values)||1:1;}
/** Draw complete original outlines with separate instance, nominal and numerical layers. */
function drawPlan(){
    const row=selectedRow,unit=$('dimension').value,maxDimension=dimensionMaximum(unit);
    $('members').innerHTML=geometry.members.map(m=>{const group=groups.get(m.group_id),fact=members.get(m.id);const classes=['member',m.group_id===reference?'reference':'',m.group_id===target?'target':'',row?.member_a===m.id?'row-a':'',row?.member_b===m.id?'row-b':''].filter(Boolean).join(' ');return `<path class="${classes}" data-member="${esc(m.id)}" d="${polygonPath(m.polygons)}" fill="${fillFor(m)}" fill-rule="evenodd" tabindex="0" role="button" aria-label="${esc(fact.display.label+' · '+fact.display.nominal_type_label+' · '+groupLabel(group.id))}"><title>${esc(fact.display.label+' · '+fact.display.nominal_type_label+'\n成员实例 '+m.id+'\n'+group.display.nominal_composition_label+'\n'+labelFor(group).join(' · '))}</title></path>`;}).join('');
    const fullWidth=geometry.plan_bounds[2]-geometry.plan_bounds[0],font=Math.max(fullWidth/150,.11),memberMode=['dimension','nominal_type'].includes(mode);
    if(memberMode){
        $('labels').innerHTML=$('memberLabels').checked?geometry.members.map(m=>{const fact=members.get(m.id),value=scalar(fact[unit]),second=mode==='nominal_type'?(fact.display.nominal_type_id||'型号未知'):`${unit} ${value===null?'×':num(value,2)} m`;return `<text class="member-label" x="${m.plan_center[0]}" y="${-m.plan_center[1]}" text-anchor="middle" font-size="${font*.77}">${esc(fact.display.label)}<tspan x="${m.plan_center[0]}" dy="${font*.88}">${esc(second)}</tspan></text>`;}).join(''):'';
    }else{
        $('labels').innerHTML=published.groups.map(g=>{const [x,y]=groupCenter(g),lines=labelFor(g);return `<text class="group-label" x="${x}" y="${y}" text-anchor="middle" font-size="${font}">${esc(lines[0])}${lines[1]?`<tspan class="value-label" x="${x}" dy="${font*1.12}" font-size="${font*.88}">${esc(lines[1])}</tspan>`:''}</text>`;}).join('');
    }
    const ref='<div><span class="swatch ref"></span>参照摆放实例自身：没有自比较输出</div>';
    const missing=`<div><span class="swatch" style="background:#e7e8e9"></span>${trial?'未计算／不可用／无效在原组标签上显示':'缺失 / 不可用保留原状态'}</div>`;
    const formValues=published.pairs.filter(p=>p.form.status==='computed'&&typeof p.form.observation==='number').map(p=>p.form.observation);
    const actualRange=formValues.length?`${Math.min(...formValues).toPrecision(5)} ～ ${Math.max(...formValues).toPrecision(5)}`:'不可用';
    if(mode==='nominal_composition'){
        $('legend').innerHTML=`<strong>${semantics.counts.nominal_compositions} 种名义型号数量组合 C</strong>${semantics.compositions.map(c=>`<div><span class="swatch" style="background:${c.color}"></span>${esc(c.label)} · ${c.group_count} 个摆放组实例</div>`).join('')}<div>同一 C 在多个 G 实例中重复摆放；C 不等于完整规格相同。</div>`;
    }else if(mode==='nominal_type'){
        $('legend').innerHTML=`<strong>${semantics.counts.nominal_types} 种名义家具型号 T</strong>${semantics.types.map(t=>`<div><span class="swatch" style="background:${t.color}"></span>${esc(t.label)} · ${t.member_count} 个成员实例</div>`).join('')}<div>颜色仅表示原始 type_ref 身份；Gxx.n 为模型中的逐件实例。</div>`;
    }else if(trial&&Object.hasOwn(scoreNames,mode)){
        $('legend').innerHTML=`<strong>相对 ${esc(groups.get(reference).display.label)} 的${scoreNames[mode]}</strong><div class="colorbar"></div><div class="legend-range"><span>0</span><span>1</span></div><div>${paired?'固定 0–1':'试算 · 越深越相似'}</div>${mode==='overall'?'<div>* 分数仅含已证证据。≤ 表示只知道上限。</div>':''}${ref}${missing}`;
    }else if(mode==='form'){
        $('legend').innerHTML=`<strong>相对 ${esc(groups.get(reference).display.label)} 的实例间 DF</strong><div class="colorbar"></div><div class="legend-range"><span>0</span><span>√2 ≈ 1.414214</span></div><div>色条是理论量尺；全部 ${published.pairs.length} 对的实际范围 ${esc(actualRange)}</div><div>数值越大，替身形态差异越大；不按数值给型号分类。</div>${ref}${missing}`;
    }else if(mode==='composition'){
        $('legend').innerHTML=`<strong>相对 ${esc(groups.get(reference).display.label)} 的完整规格构成</strong><div><span class="swatch" style="background:${compositionColors.same}"></span>相同</div><div><span class="swatch" style="background:${compositionColors.different}"></span>不同</div><div><span class="swatch" style="background:${compositionColors.unknown}"></span>未知，不能解释为相同</div><div><span class="swatch" style="background:${compositionColors.unavailable}"></span>缺失 / 不可用</div><div>名义 C 组合相同与完整规格构成的可确认性分别保留。</div>${ref}`;
    }else if(mode==='description'){
        $('legend').innerHTML='<strong>摆放组实例 G</strong><div>G 是实际位置中的组实例，C 是该组的名义型号数量组合。</div><div>点击成员实例，查看原身份、T 型号与 H / L / W。</div>';
    }else{
        $('legend').innerHTML=`<strong>每个成员实例的 ${unit} · 米</strong><div class="colorbar"></div><div class="legend-range"><span>0 m</span><span>${num(maxDimension,3)} m</span></div><div>原尺寸直接显示；不合成为组分数或型号分类。</div>${missing}`;
    }
    updateScaleBar();updateLabelSizes();
}
/** Keep original-position labels readable at the actual screen scale after zooming. */
function updateLabelSizes(){
    if(!view)return;
    const rect=svg.getBoundingClientRect(),scale=Math.min(rect.width/view[2],rect.height/view[3]);
    if(!(scale>0))return;
    // SVG uses the smaller viewport scale under its default preserveAspectRatio.
    // Convert target screen pixels into source-plane units without moving labels.
    const groupSize=11/scale,valueSize=10/scale,memberSize=8.5/scale;
    for(const label of $('labels').querySelectorAll('.group-label')){
        label.setAttribute('style',`font-size:${groupSize}px;stroke-width:${3/scale}px`);
        const value=label.querySelector('tspan');
        if(value){value.setAttribute('font-size',valueSize);value.setAttribute('dy',groupSize*1.12);}
    }
    for(const label of $('labels').querySelectorAll('.member-label')){
        label.setAttribute('style',`font-size:${memberSize}px;stroke-width:${2.5/scale}px`);
        const value=label.querySelector('tspan');
        if(value)value.setAttribute('dy',memberSize*1.05);
    }
}
/** Expose member-instance identity, shared nominal type and independent dimensions. */
function renderMember(){
    const member=members.get(selectedMember);
    $('memberList').innerHTML=(groups.get(target)?.members||[]).map(m=>`<button data-member="${esc(m.id)}" aria-pressed="${m.id===selectedMember}"><span class="swatch" style="background:${typeColor(m)}"></span>${esc(m.display.label+' · '+(m.display.nominal_type_id||'型号未知'))}</button>`).join('');
    $('memberFacts').innerHTML=member?`<h3>成员实例 ${esc(member.display.label)}</h3><p><span class="swatch" style="background:${typeColor(member)}"></span><strong>${esc(member.display.nominal_type_label)}</strong></p><div class="id">${esc(member.id)}</div><p class="muted">原始名称：${esc(member.source_name||'未提供')}</p><div class="fact-grid"><span>H · 高度</span><strong>${quantity(member.H,'m')}</strong><span>L · 水平长边</span><strong>${quantity(member.L,'m')}</strong><span>W · 水平短边</span><strong>${quantity(member.W,'m')}</strong></div><p class="id">原型号 ID ${esc(member.type_ref||'未提供')}<br>有效规格 ${esc(member.variant_ref||'依据未提供；不推断相同')}</p>`:'<p class="muted">点击平面上的一件成员实例，查看其 T 型号、原始身份和尺寸。</p>';
}
/** Render every saved relation row for the current original group pair. */
function renderRelationOptions(preferredMember=null){const pair=pairFor(reference,target),rows=pair?.relations.rows||[];let index=rows.findIndex(r=>selectedRow&&r.member_a===selectedRow.member_a&&r.member_b===selectedRow.member_b);if(preferredMember){const found=rows.findIndex(r=>r.member_a===preferredMember||r.member_b===preferredMember);if(found>=0)index=found;}if(index<0&&rows.length)index=0;selectedRow=index>=0?rows[index]:null;$('relation').innerHTML=rows.map((r,i)=>`<option value="${i}">${esc(members.get(r.member_a)?.display.label+' ['+(members.get(r.member_a)?.display.nominal_type_id||'?')+'] ↔ '+members.get(r.member_b)?.display.label+' ['+(members.get(r.member_b)?.display.nominal_type_id||'?')+']'+' · cF '+num(scalar(r.cF),4))}</option>`).join('');$('relation').disabled=!rows.length;if(index>=0)$('relation').value=String(index);renderRelation();}
/** Keep canonical A/B dimensions and ratios intact when the user swaps references. */
function renderRelation(){const pair=pairFor(reference,target),row=selectedRow;if(!pair||!row){$('relationFacts').innerHTML='<p class="muted">参照组自身没有组对和成员关系输出。点击另一个原组查看。</p>';return;}const a=members.get(row.member_a),b=members.get(row.member_b);$('relationFacts').innerHTML=`<p><span class="row-key"><i class="a-key"></i>A ${esc(a.display.label+' · '+(a.display.nominal_type_id||'型号未知'))}</span><span class="row-key"><i class="b-key"></i>B ${esc(b.display.label+' · '+(b.display.nominal_type_id||'型号未知'))}</span></p><p class="muted">高亮是真实两端的所选成员行；不表示唯一对应或替换关系。A / B 保持已发布原组 ID 排序，与当前参照方向无关。</p><div class="fact-grid"><span>成员形态差异 cF</span><strong>${quantity(row.cF)}</strong></div><table class="relation-table"><thead><tr><th>量</th><th>A · m</th><th>B · m</th><th>B / A</th></tr></thead><tbody>${['H','L','W'].map(key=>`<tr><td>${key}</td><td>${quantity(row[key+'_A'])}</td><td>${quantity(row[key+'_B'])}</td><td>${quantity(row['r'+key])}</td></tr>`).join('')}</tbody></table><p class="muted">${pair.relations.rows.length} 条完整成员行全部可选，未按运输分摊筛行。</p><details><summary>所选行的原始身份与完整数值</summary><pre class="id">${esc(JSON.stringify(row,null,2))}</pre></details>`;}
/** Show nominal catalogs beside instance-level DF and qualified-composition facts. */
function renderSidebar(){
    const group=groups.get(target),ref=groups.get(reference),pair=pairFor(reference,target),family=nominalCompositions.get(group.display.nominal_composition_id);
    $('selectedTitle').textContent=`${group.display.label} · 摆放组实例`;
    $('selectedFacts').innerHTML=`<span class="pill">${group.member_count??'—'} 个成员实例 · ${esc(state(group.status))}</span><div class="id">${esc(group.id)}</div><h3>名义型号数量组合</h3><p><span class="swatch" style="background:${family?.color||'#aeb8c2'}"></span><strong>${esc(group.display.nominal_composition_label)}</strong></p><p class="muted">这类组合共有 ${family?.group_count??'—'} 个摆放实例；不是 ${family?.group_count??'—'} 种不同家具型号。</p><button id="makeReference" class="full">以 ${esc(group.display.label)} 为 ${trial?'相似度':'DF / 关系'}参照</button>`;
    $('pairTitle').textContent=`${ref.display.label} ↔ ${group.display.label}`;
    if(!pair){
        $('pairFacts').innerHTML='<p>同一摆放组实例没有自比较输出。</p>';
    }else if(trial){
        $('pairFacts').innerHTML=trialPairFacts(pair);
    }else{
        const c=pair.composition.observation,conclusion=({same:'相同',different:'不同',unknown:'未知'})[c?.conclusion]||state(pair.composition.status);
        $('pairFacts').innerHTML=`<p><strong>${esc(nominalRelation(ref,group))}</strong></p><div class="big-value">DF ${pair.form.status==='computed'?num(pair.form.observation,6):'—'}</div><p><span class="pill">${esc(state(pair.form.status))}</span> 连续理论量尺 0 ～ √2</p><p>完整规格构成：<strong>${esc(conclusion)}</strong> · ${esc(state(pair.composition.status))}</p><p class="muted">名义 C 组合与已有完整规格结论分别保留。${esc(compositionReason(c?.reason)||pair.composition.explanation||'')}</p><p class="id">canonical A = ${esc(groups.get(pair.group_a).display.label)}，B = ${esc(groups.get(pair.group_b).display.label)}</p><p class="muted">空间距离渠道：${esc(state(pair.spatial.status))}。本页不从图面生成距离、近邻或权重。</p>`;
    }
    renderMember();
}
/** Choose a real member, its original group and a compatible complete relation row. */
function chooseMember(identity){const group=memberOwners.get(identity);if(!group)return;selectedMember=identity;target=group;renderSidebar();renderRelationOptions(identity);drawPlan();}
/** Update a real reference while retaining an actual target whenever possible. */
function chooseReference(identity){if(!groups.has(identity))return;reference=identity;$('reference').value=identity;if(target===reference)target=published.groups.find(g=>g.id!==reference)?.id||reference;selectedMember=null;selectedRow=null;renderSidebar();renderRelationOptions();drawPlan();}
/** Keep the visible scene frame in original metre coordinates with an inverted SVG y axis. */
function setView(box){view=box;svg.setAttribute('viewBox',box.join(' '));updateScaleBar();updateLabelSizes();}
/** Restore the full complete-substitute plan with only display padding. */
function resetView(){const b=geometry.plan_bounds,w=b[2]-b[0],h=b[3]-b[1],pad=Math.max(w,h)*.055;setView([b[0]-pad,-b[3]-pad,w+pad*2,h+pad*2]);}
/** Draw a metre scale inside the current viewport without creating a distance output. */
function updateScaleBar(){if(!view)return;const [x,y,w,h]=view,length=w/8,textSize=w/115;const xx=x+w*.04,yy=y+h*.94;$('scaleBar').innerHTML=`<path d="M ${xx} ${yy} h ${length}" stroke="#253e54" stroke-width="${w/550}"/><text x="${xx}" y="${yy-textSize*.7}" font-size="${textSize}" stroke-width="${w/500}">${num(length,2)} m</text>`;}
/** Zoom around a chosen fraction of the current scene frame. */
function zoom(factor,fx=.5,fy=.5){if(!view)return;const [x,y,w,h]=view;setView([x+w*fx*(1-factor),y+h*fy*(1-factor),w*factor,h*factor]);}
/** Activate real plan members through pointer or keyboard events. */
function activateMember(event){if(event.type==='keydown'&&!['Enter',' '].includes(event.key))return;const element=event.target.closest('[data-member]');if(!element)return;event.preventDefault();chooseMember(element.dataset.member);}
/** Change only the visual channel while preserving all scene and publication data. */
function chooseMode(value){mode=value;for(const button of $('modes').querySelectorAll('button'))button.setAttribute('aria-pressed',String(button.dataset.mode===value));$('dimensionControl').classList.toggle('hidden',value!=='dimension');drawPlan();}
/** Expose each version's published scores and matching saved plan downloads. */
function setupTrial(){
    document.querySelector('header h1').textContent=paired?'家具组主要指标 · 原位平面':'家具组相似度 · 原位试算';
    const formButton=$('modes').querySelector('[data-mode="form"]');
    const pairedButton=$('modes').querySelector('[data-mode="paired"]');
    if(paired)formButton.remove(); else pairedButton.remove();
    if(overall)formButton.dataset.mode=lead;
    for(const [key,label] of Object.entries(scoreNames)){
        $(`modes`).querySelector(`[data-mode="${key}"]`).textContent=label;
    }
    if(paired){
        // Keep both final metrics before the supporting nominal catalogs.
        $('modes').prepend(...Object.keys(scoreNames).map(key=>$('modes').querySelector(`[data-mode="${key}"]`)));
    }
    const selector=$('reference');
    selector.previousSibling.textContent='选择参照摆放组';
    const downloads=document.querySelector('.sidebar details');
    downloads.querySelector('.muted').textContent=paired?'两项主要指标图均以 G01 为参照。':'两张试算图均以 G01 为参照。成员详情展示 G01 / G02 第 1 条原成员行。';
    const stems={df_plan:lead+'_similarity_plan',composition_plan:'composition_similarity_plan',paired_similarity_plan:'paired_similarity_plan'};
    for(const link of downloads.querySelectorAll('a[href]')){
        const [stem,extension]=link.getAttribute('href').split('.');
        if(stems[stem])link.setAttribute('href',`${stems[stem]}.${extension}`);
    }
    const paragraphs=downloads.querySelectorAll('p');
    if(paired){
        const figures=[['composition_similarity_plan',scoreNames.composition],['paired_similarity_plan',scoreNames.paired],['nominal_composition_plan','名义组合'],['furniture_type_plan','名义型号'],['group_description_plan','组描述'],['member_form_scale_plan','成员形态—尺度']];
        paragraphs[1].innerHTML=figures.map(([stem,label])=>`${label}：<a href="${stem}.png">PNG</a> · <a href="${stem}.svg">SVG</a>`).join('<br>');
        paragraphs[2].querySelector('a').textContent='打开平面图总览';
    }else{
        paragraphs[1].innerHTML=paragraphs[1].innerHTML.replace('DF：',scoreNames[lead]+'：').replace('构成：','构成相似度：');
    }
}
if(trial)setupTrial();else $('modes').querySelector('[data-mode="paired"]').remove();
$('scope').textContent=`${semantics.counts.nominal_types} 种名义型号 T · ${semantics.counts.nominal_compositions} 种型号数量组合 C · ${semantics.counts.group_instances} 个摆放组实例 G · ${semantics.counts.member_instances} 个成员实例 · 原坐标平面`;
$('reference').innerHTML=published.groups.map(g=>`<option value="${esc(g.id)}">${esc(groupLabel(g.id))}</option>`).join('');
$('reference').addEventListener('change',()=>chooseReference($('reference').value));
$('dimension').addEventListener('change',drawPlan);$('memberLabels').addEventListener('change',drawPlan);
$('modes').addEventListener('click',event=>{const button=event.target.closest('[data-mode]');if(button)chooseMode(button.dataset.mode);});
$('members').addEventListener('click',activateMember);$('members').addEventListener('keydown',activateMember);$('memberList').addEventListener('click',activateMember);
$('relation').addEventListener('change',()=>{selectedRow=pairFor(reference,target)?.relations.rows[Number($('relation').value)]||null;renderRelation();drawPlan();});
$('selectedFacts').addEventListener('click',event=>{if(event.target.id==='makeReference')chooseReference(target);});
$('zoomIn').addEventListener('click',()=>zoom(.8));$('zoomOut').addEventListener('click',()=>zoom(1.25));$('reset').addEventListener('click',resetView);
svg.addEventListener('wheel',event=>{event.preventDefault();const rect=svg.getBoundingClientRect();zoom(event.deltaY>0?1.12:1/1.12,(event.clientX-rect.left)/rect.width,(event.clientY-rect.top)/rect.height);},{passive:false});
svg.addEventListener('pointerdown',event=>{if(event.target.closest('[data-member]'))return;drag={x:event.clientX,y:event.clientY,box:[...view]};svg.setPointerCapture(event.pointerId);svg.classList.add('dragging');});
svg.addEventListener('pointermove',event=>{if(!drag)return;const rect=svg.getBoundingClientRect();setView([drag.box[0]-(event.clientX-drag.x)/rect.width*drag.box[2],drag.box[1]-(event.clientY-drag.y)/rect.height*drag.box[3],drag.box[2],drag.box[3]]);});
svg.addEventListener('pointerup',()=>{drag=null;svg.classList.remove('dragging');});svg.addEventListener('pointercancel',()=>{drag=null;svg.classList.remove('dragging');});
$('sourceFacts').innerHTML=`<p>图形是完整源替身三角面的水平投影并集，用于真实平面显示；内部孔与不连通部分保留。${trial?'两项相似度、cF 和 H / L / W 均读取已发布结果。形态使用保留重叠面和内部面的 Analysis / MassPatch 源表面进行面积积分。配方仍在校准。':'H / L / W 与 DF / cF 直接读取已发布结果。Analysis / MassPatch 替身的重叠面与内部面仍属于原数值采样表示。K / 角度配方未作建筑学标定。'}</p><p>T 是原始 type_ref 确定的名义型号，C 是型号整数数量组合，G 是模型中摆放组实例；Gxx.n 是逐件实例。型号和组合均来自来源身份与原成员计数。</p><p>每个参照组对全作用域显示已发布组对事实，无半径、近邻、阈值、衰减核或场强合成。当前空间渠道仍不可用。</p><pre>${esc(JSON.stringify({inputs:data.inputs,source_identity:published.source_identity,recipe:published.recipe,geometry_provenance:geometry.provenance,display_semantics:semantics},null,2))}</pre>`;
resetView();renderSidebar();renderRelationOptions();chooseMode(mode);
if(typeof ResizeObserver!=='undefined'){const labelObserver=new ResizeObserver(updateLabelSizes);labelObserver.observe(svg);}
</script></body></html>'''.replace('__PAIRED_FURNITURE_SCRIPT__', PAIRED_FURNITURE_SCRIPT)


def main(argv=None):
    """Generate a new standalone plan and provenance receipt from saved evidence."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--view-dir", type=Path, required=True)
    parser.add_argument("--geometry", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    view_dir, geometry_path = args.view_dir.resolve(), args.geometry.resolve()
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    html_path = output_dir / "index.html"
    if html_path.exists():
        raise FileExistsError("choose a new directory to preserve earlier plan artifacts")
    payload = build_payload(view_dir, geometry_path)
    serialized = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    serialized = serialized.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    html_path.write_text(HTML.replace("__DATA__", serialized), encoding="utf-8")
    script = HTML.split('<script id="plan-data" type="application/json">__DATA__</script><script>', 1)[1]
    script = script.split("</script>", 1)[0]
    (output_dir / "plan-script.js").write_text(script, encoding="utf-8")
    receipt = {"schema": "group-form-scale-plan-view-receipt/v1", "html": str(html_path),
               "html_sha256": _hash(html_path), "input_artifacts": payload["inputs"],
               "original_groups": len(payload["published"]["groups"]),
               "original_members": len(payload["geometry"]["members"]),
               "published_pairs": len(payload["published"]["pairs"]),
               "published_member_rows": sum(len(pair["relations"]["rows"])
                                            for pair in payload["published"]["pairs"]),
               "publication": {key: payload["published"][key] for key in
                               ("package_id", "output_function", "output_function_version",
                                "output_identity", "payload_fingerprint")},
               "composition_conclusions": dict(Counter(
                   pair["composition"].get("observation", {}).get("conclusion", "not_available")
                   if isinstance(pair["composition"].get("observation"), dict) else "not_available"
                   for pair in payload["published"]["pairs"])),
               "source_ifc_read": False, "metric_recomputation": False,
               "display_semantics": {"schema": payload["published"]["display_semantics"]["schema"],
                                     "counts": payload["published"]["display_semantics"]["counts"],
                                     "helper_path": str(SEMANTICS_HELPER),
                                     "helper_sha256": _hash(SEMANTICS_HELPER)},
               "position_policy": "original source-plane coordinates; SVG y inverted for display",
               "room_boundary_included": False}
    version = payload["published"]["output_function_version"]
    if version in {"4", "5", "6", "7"}:
        scores = {"6": ("overall", "composition"), "7": ("composition", "paired")}.get(
            version, ("form", "composition"))
        receipt.update(calibration=payload["published"]["calibration"],
                       numeric_mode=payload["published"]["numeric_mode"],
                       score_display_ranges={name: [0, 1] for name in scores})
    (output_dir / "plan_view_receipt.json").write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(receipt, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
