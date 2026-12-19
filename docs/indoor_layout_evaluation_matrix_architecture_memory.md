# Indoor Layout Matrix Architecture Memory

[BIM 标注笔记](superpowers/specs/2026-12-18-bim-ifc-minimal-tags-design.md)集中维护 IFC 原生表达和既有 OM 的使用范围。每项事实只维护一次。

**[Isovist 通用原则 §30](project/isovist_3d_visibility_research_note_20261208.md#isovist-defaults)。** 先确认基本事实，常规情况免填，例外只改变对应部分。区分可省略的属性和影响结论的关键证据。规则已进入隔离 `.6f` 候选实现；核心算法面向任意可归一化来源，IFC 只是当前适配器和验证样例。缺失范围仅在身份、坐标系、放置和变换后坐标均可验证时局部化。隔离工作区已实现 `run_isovist_package`、同源缓存与回读。两类目标均保存已见和未决面积，分别核查通用算法与指定 IFC。见[实测与复跑](project/evidence/isovist-ifc-20261215.md)。

**[家具几何 §31](project/isovist_3d_visibility_research_note_20261208.md#isovist-group-substitutes) 与 [首版决定 §32](project/isovist_3d_visibility_research_note_20261208.md#isovist-computation)。** 家具组作为目标与遮挡物共用成员三维 `Analysis` 替身。每件只入场一次。默认离地眼高 1.5 m，边缘自由格按域内面积计。[§33](project/isovist_3d_visibility_research_note_20261208.md#isovist-library-review) 优先复核现成库。pysovist 网格查询使用 Open3D，两者不能互作独立验证。当前采用 trimesh 双精度三角面查询，整组不可见需要严格在前的组外挡面覆盖证明。

**2026-12-17 可选 IFC 外墙排除规则（隔离 `.6f` IFC 适配器已实现，已接入视域包）。**若 `IsExternal=TRUE` 或现有边界来源可靠地确认墙属于外部边界，则按本项目提案将其排除出 blocker 集合；属性不强制，缺失时只用边界来源绑定，不猜测。此规则可能让射线忽略真实不透明外墙，属于显式计算约定，不是 IFC 的透光语义。见[研究笔记 §27](project/isovist_3d_visibility_research_note_20261208.md#isovist-optional-external-wall-exclusion-20261217)。
**视域遮挡设计。** 通过 [§28](project/isovist_3d_visibility_research_note_20261208.md#isovist-ifc-component-ray-tracing-20261217) 的有限三维线段识别交点。普通玻璃默认放行，分析侧清单排除妨碍直视的玻璃，不需要透射率。真实框架与实体按交点遮挡，无法区分框和玻璃时保留未知。真实模型中缺失的墙分类与未拆分的窗框玻璃仍可能使联系未决。
**2026-12-17 `A`–`C` 端墙判例：**对未被外墙规则排除的 blocker，明确可直视的玻璃命中后继续查询；低墙按有限视线的实际高度交点判断。用户提出的外墙排除优先于这些物理命中规则，见[§24、§27](project/isovist_3d_visibility_research_note_20261208.md#isovist-optional-external-wall-exclusion-20261217)。
**2026-12-17 视域边界澄清。**[§23、§25、§27](project/isovist_3d_visibility_research_note_20261208.md#isovist-optional-external-wall-exclusion-20261217)：分析域轮廓和虚拟补线不是 blocker；隔离 `.6f` IFC 适配器已实现用户提出的外墙排除选择，允许路径出域再入域。输出须注明外墙排除约定。指定 IFC 只验证该模型。主目录集成与用户审阅另计。

**视域站位设计。** 按 [§21](project/isovist_3d_visibility_research_note_20261208.md#isovist-free-value-input-20261215) 仅使用基础自由空间，默认不受可供区影响。预留的上游权重接口仅在用户明确要求时启用。[§22](project/isovist_3d_visibility_research_note_20261208.md#isovist-ifc-occlusion-20261215) 记录指定模型的门窗与吧台探查。

**2026-12-15 两分量定义和站位规则已获用户确认（未实施）：**[§18 直接视线联系覆盖率](project/isovist_3d_visibility_research_note_20261208.md#isovist-unified-contact-field-20261215) 对空间眼点和原家具组共用观察域 O、面积分母及 0–1 解释。家具组只需存在可见部分，不累加表面积。按[§20 用户决定](project/isovist_3d_visibility_research_note_20261208.md#isovist-freespace-eligibility-20261215)，O 就是确认域内全部 `freespace`，不再要求人体净空、支撑或入口可达性筛选。自由格合法，当前权重 1；占用格非法，权重严格为 0；未知保留。家具组目标可见性独立于站位资格。其余光学及验证问题见[§19](project/isovist_3d_visibility_research_note_20261208.md#isovist-accepted-definition-next-20261215)。下方早期候选按历史阅读。

**2026-12-15 视域变量用途审查（当前建议）：**用户质疑可见实体表面积的用途。回读 `.6f` 原任务及前包边界后，建议本包描述各站位的视觉可达性：可见空间及实体可见关系，为后续视觉关系评价提供条件。撤回下方“体积＋表面积”默认两分量及体积作为最终主变量的优先推荐；体积仍是合法视域大小读数，总表面积未建立顶层用途。合格站位及观察者×目标结构保留；两个载体不推出两个标量。下游消费与最终单值映射仍需设计，不自动改变 `.6e` 或增加融合票。详见[笔记 §17](project/isovist_3d_visibility_research_note_20261208.md#isovist-purpose-review-20261215)；未实施、未确认最终量尺。下方同日条目保留为探索历史。

**2026-12-15 视域离散载体候选：**主场建议落在合格楼地面观察单元，两个候选分量为可见空间体积与可见真实表面面积；后者按实体/类别保留明细，可回读到家具组投影。家具组投影不是人眼采样域，二维自由空间布尔值不自动证明可站立。详见[笔记 §16](project/isovist_3d_visibility_research_note_20261208.md#isovist-support-components-20261215)；本轮建议未确认为最终量尺，未实施。

**2026-12-15 视域定义审查修正：**将有效眼点的可见集合及其几何测量明确为主干；带身份首命中可复用。用户“所见全部加总”可由可见表面片到眼点的棱锥体积累加表达，建议标准可见体积作基准标量场，并保留语义/几何分解。此前“整体组织/一致性”属于额外推断，本轮撤回作为默认目标的建议；角占比加权对象属性不自动属于标准 isovist 综合分。详见[笔记 §15](project/isovist_3d_visibility_research_note_20261208.md#isovist-semantic-review-20261215)。仍为设计建议，未实施或验收。

**2026-12-15 视域场需求与研究入口：**用户要求最终是一个空间场，提出从“人站在该点所见全部的加总”理解局部结果，并要求复用成熟 isovist 方法。当前理解与候选设计集中维护在[研究笔记 §14](project/isovist_3d_visibility_research_note_20261208.md#visible-scene-field-design-20261215)：以合格站位为场域，保留带实体身份、方向和深度的可见整体，再定义有含义的积分/标量投影；全表面视觉角占比直接求和会退化为常数。结构化可见记录是建议，最终量尺尚未确认；当前不把既有组节点分数直接解释成人在该站位感到的秩序。`.6f` 设计讨论已继续，实施与验收仍未开始。

**2026-12-08 接收核验索引：**完整调用链、`current_owner`／retained 调用说明、G0–G4 技术范围、基线缓存限制与保留结果绝对地址见[本地接收记录](project/evidence/local-trend-owner-acceptance-20261208.md)。主目录已本地接收，339 项合同回归及主目录保留 Body 重算通过；G5、`.6e` 与用户正式验收保持开放。

**2026-12-08 local reception completed for the bounded code scope.** Main received the complete frozen source closure `7e7466ab` through reviewed reception tree `62d47da9`, preserving owner history and 25 unrelated dirty files; eight shared documents were intentionally merged. Final repairs `aa503295` passed independent SPEC/QUALITY review, 56 tests and two actual worker-run controlled-boundary checks. Main's 339 regressions and separate retained Body probe pass. Current entries require `current_owner`; retained facts never restore current authority. Native receipts now bind loaded-module paths and source hashes and reject runtime source edits. Four exact baseline cache/profile failures remain deferred and explicitly named in the [acceptance record](project/evidence/local-trend-owner-acceptance-20261208.md). Final commit/receipt identities are external to avoid self-reference. G0–G4 remain bounded to tested code/contracts; G5, fresh native latest-algorithm acceptance and whole `.6e` remain open. Stage 2 stays skipped, .6d deferred, .6f and Stage 3 unstarted, and Grid final position paused.

**2026-12-07 wall corrections are part of the formal evidence-package algorithm.**
The IFC adapter, current owner, package and numerical kernel consume the same
direction/support/height facts; full wall facts and versioned policies bind cache
identity. Three new cross-layer regressions cover no-Axis window/concave Body
contribution, warm reuse and policy-only invalidation; 133 affected tests pass.
This adds assurance rather than a production algorithm change. Main integration
remains separate, and fixture-owner checks are not fresh native-host acceptance.
See the [persistence record](project/evidence/local-trend-wall-package-persistence-20261207.md).

**2026-12-07 Body contribution correction has passed code and retained-model checks.**
The IFC adapter projects actual domain-related Body contact onto a single straight
wall direction, including full-height boundary material, without global convexity
or direct axis/material-overlap qualification. Related surface up span is measured
in the original common XY frame, independently of support completeness. Successful
Body fallback retains unavailable Axis as diagnostics; explicit geometry policy
invalidates old inputs. Native curves/mixed directions and h/U/C/P remain unchanged.
Native finite bounds use exact input-coordinate dot products before operation-level
roundoff protection, avoiding rotated-axis false absence without accepting genuinely
short native axes. Root passed 61 geometry checks and 158 affected tests; independent
135 tests and behavior probes passed, with SPEC PASS / QUALITY Approved. The retained
Body replay preserves 37 groups, 95 members and the original 8 admitted / 3 excluded
walls. All eight admitted walls have complete support measurements and 4.5 m height; all 296
group-wall relations have positive budgets and denominators. Combined A/B become
0.6492832534959965 / 0.5184297540321795; 1491 independent arithmetic checks passed.
No fresh native capture or domain confirmation occurred and run07 is unchanged.
See the [follow-up plan](superpowers/plans/2026-12-07-wall-body-contribution-followup.md)
and [replay receipt](<D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/local-trend-adaptation-jj-20261203/outputs/design/group_local_trend_ifc/body-support-20261207/replay-receipt.json>).

**2026-12-05 follow-up: run07 does not establish complete wall influence.**
The user's marked plan exposed two adapter limitations: boundary-window Body
material above/below the B4 cut is not mapped to support, and exact global
convexity gates discard valid offset contacts and nonconvex closed-wall height.
Both marked walls have directions but no numerical wall budget. The displayed
A score measures weighted parallelism over all group pairs, not overall layout
quality or a continuous spatial potential. See the bounded [plan diagnosis](project/evidence/group-local-trend-run07-20261205/plan-diagnosis.md).
The user explicitly authorized a remote backup followed by old-output deletion;
this supersedes the historical physical-output retention instructions below.
Run07 and focused acceptance receipts were backed up at JJ `aec079fd8062` on
GitHub before cleanup. The immutable run07 is not rewritten by this follow-up.
Cleanup completed for ten superseded directories (4,369 files / 6,215,875,080
logical bytes). All 2,127 retained run07 per-file hashes and both external source
pins matched afterward; the exact receipt is in the follow-up evidence directory.

**Run07 final closeout: storage and height fix accepted; corrected run07 delivered:**
Storage JJ `5ee45277cfb1eafa09092aec6196a33eb9072e1d` and the two-file height fix
JJ `42555821ea9a75179b72493d7f44c054f6117e0a` retain the strict kernel/formulas.
Proved heights become finite nonnegative builtin floats after proof selection;
`height_scalar_policy=proved_finite_builtin_float/1` invalidates legacy bad caches.
Storage's 340-test and height's 134-test affected suites overlap and are reported
separately. Run07 completed the fresh native cold/warm/independent-no-cache calls
and host postcheck in 5163.566617 seconds, with cache false/true/false and identical
nonstatus documents. Its 198 runtime files retain one accepted adapter delta and
197 unchanged files, the original source/domain and the authorized portable Blender.
Independent audits passed 2006 scene checks per phase, 8444 saved arithmetic plus
502 geometry checks, and wall r3's 9694 checks / 296 rows / 431262 panels / 8 PCA
checks. All 11 walls have direction (3 strict, 8 full-3D PCA); 8 are admitted,
3 excluded, 3 have complete support and 1 complete height. The eligible 4.5 m wall
now supplies positive budgets in 37 distinct groups; only 37/296 wall rows are
budgeted, and all 37 groups and the scene readings remain partial. Wall A/B are
0.6747709715391865 / 0.46375519142927296; combined A/B are
0.7160497986297278 / 0.5312542869619893.
The full immutable run07 delivery is 121,237,287 bytes / 2,127 files, a
96.76933556196433% reduction from run05's 3,752,704,415 bytes (about 3.75 GB to
121.24 MB). Summary and default lean details completed sequentially; root and an
independent reviewer inspected all four scored PNGs, and actual static bindings
passed. Worker lifetime peak working set is 14,492,573,696 bytes; Blender's is
13,242,945,536 bytes. The maximum observed tree sum is 18,440,589,312 bytes under
30-second sampling, not a true lifetime maximum; individual lifetime peaks are
not summed. Memory remains unresolved. Independent final report/metadata closure
passed within its recorded scope; the exact receipt is pinned in the run07 closing
evidence. Browser/perceptual acceptance, main integration, push and cleanup remain
outside this delivery. Preserve the run06 defect-bearing history.

**Run06 closing discovery; numerical completeness not accepted:** The complete
compact delivery measures120,587,149 bytes/2,127files,96.78666% below historical
run05. All three actual native calls and host postcheck completed; saved arithmetic,
wall integral and PCA checks passed within their recorded scopes. A separately
pinned successful-return observer nevertheless exposed a real producer defect:
the complete-support/height wall has proved4.5m height retained as numpy.float64,
which the kernel's strict builtin numeric check rejects as height:invalid.
The existing auditor recomputes budgets only when published and cannot establish
absence correctness. Preserve run06 and all pass/failure receipts; do not claim
full wall-budget correctness. Normalize proved finite height at the adapter
boundary, add real-path RED/GREEN and independent false-absence controls, then
use a separate corrected run. Do not relax kernel/current-authority gates or
promote retained geometry replay to a fresh native transaction. Measured native
peak14,442,868,736bytes remains an unresolved memory limit.

**Task10 storage code and retained acceptance, 2026-12-04 Europe/Berlin:**
Frozen r2's 11 product paths passed independent SPEC PASS / QUALITY Approved,
79 scoped checks/four probes and root's 340 affected tests. The fixed strict
reader preserves the full run05 semantics, complete capture and all four actual
current-renderer PNGs. Saved `/2`, package-specific cache and capture share
2,098 immutable objects /58,690,297 bytes; derived long tables are not stored
again, and default detail HTML is lean (20,953,993 vs128,959,457 bytes).
Actual converted package is105,676,749 bytes vs3,752,704,415 historical bytes;
120,144,883 full-run equivalent is an estimate with uncopied native metadata.
The interrupted warm process remains interrupted; separate recovered evidence
joins the completed strict-cold proof to complete physical descriptors, without
claiming a fresh kernel call. Final retained receipt SHA-256 is
`fde35519d90928d46e704dd406ec91d895e560f440d7c347c0a02f618c6c6b35`.
Full compact semantic verification peaked9.31GB RSS, compact rendering9.35GB;
memory remains an open limitation. Root accepted exactly the 11 frozen paths in
JJ `5ee45277cfb1eafa09092aec6196a33eb9072e1d` with committed-byte readback,
froze 198 runtime files and source/intent, and launched sole native run06.
Fresh confirmation, three actual calls and the host postcheck have completed in
run06. Independent numerical auditing and new scored-plan acceptance remain in
progress. Existing source/PCA/math/current-source guards and historical artifacts
stay preserved.

**3D wall-direction fallback, 2026-12-04 Europe/Berlin:** User authorized keeping
strict prism direction and adding a fast full-Body alternative. The accepted
adapter now falls back to analytic triangle-surface area-weighted 3D covariance,
the smallest eigenvector as thickness normal and common-up cross normal as plan
direction. Estimates retain their distinct kind, source, covariance/eigenvalues
and qualification diagnostics; invalid/ambiguous meshes refuse explicitly.
Support, related height and domain qualification stay independent. The summary
no longer conflates absent direction, incomplete support and excluded walls.
Actual retained-source replay yields 11/11 directions (3 strict + 8 estimated),
including all 8 admitted walls; support complete 3/8, height complete 1/8. The
actual 37-group plan/3D sheet is under
`outputs/design/group_local_trend_ifc/real-model-20261204/wall-direction-3d-20261204/`.
Root and independent reviewer inspected the PNG. Independent 125 tests and
analytic/retained-source/SVG/3D probes passed, SPEC PASS / QUALITY Approved.
JJ `e6b8032bce1dd7c3605382a53ad208584c29b098` accepts exactly 9 frozen paths;
`task-9-accepted.json` records readback in the existing implementation directory.
This is retained real geometry replay, not a new native/current capture. Old
scores, run05, source IFC and main remain unchanged; no integration/push/cleanup.

**Final actual-model delivery, 2026-12-04 Europe/Berlin (supersedes earlier
dated stage status below):** `live-run-05` completed cold, warm and independent
no-cache publications in 1733.234, 1701.5 and 1571.813 seconds. All three output,
payload and scope identities agree exactly; cache hits are false/true/false.
The portable-Blender host accepted its postcheck of 106 complete Bodies, native
representations/items/coordinates/placements, original group membership, product
inventory and camera. The source IFC was not written. Freshly revalidated intent
is the authorized right hall and left passage, 207.24092382549588 m², no holes.
The four official Chinese summary A/B plans now exist for group, wall, combined
and equal-weight direction consistency. They consume the independently pinned
run05 saved publication and retain 37 original groups, 95 group members and 11
original walls. Root inspected all four official PNGs and displayed the combined
plan inline to the user. The summary manifest SHA-256 is
`7eb32840e5994e51b1e6dc741d3e0bba71448c3f1eb648134580fbd3fb91a704`.
Detail SVGs and offline HTML are complete. The independent saved audit passed
8,444 elementary and 502 geometry checks. Three-run/full-B4-plane, native
postcheck, complete-capture identity and fresh-confirmation/historical-intent
joins also passed. Final independent verdict is SPEC PASS / QUALITY Approved.
JJ commit `2411016e545859ccbdaaeedf0bbea5faf9f6d7ff` accepts exactly nineteen
frozen operational paths; root before/after audits preserve historical artifacts,
source IFC and main identity. Actual plans, readings and their user explanation
are in `outputs/design/group_local_trend_ifc/real-model-20261204/live-run-05/`.
Combined/group A=0.7183677719170264 and B=0.5353956967843368; core
A=0.7044862602657535 and B=0.5217400461455. All 37 groups have readings but
remain partial; wall is unavailable because no positive common denominator
exists. A endpoints are perpendicular=0/parallel=1; B endpoints are 45-degree
oblique=0/parallel-or-perpendicular=1. These are directional metrics, not overall
layout-quality scores. This is bounded standalone technical acceptance.
Persistent production UI, browser interaction and perceptual/user acceptance
remain open. Main integration and remote push were not performed, and no
whole-suite green claim follows. Earlier dated failures remain historical.

**Actual model continuation, 2026-12-04 04:13 Europe/Berlin:** run04 completed
the numerical kernel and wrote its 480,813,126-byte cache, then failed saved-plan
construction on the actual derived prismatic line carrier. The saved-only typed
geometry normalization preserves raw/audit proof labels and rejects malformed or
unknown carriers. The frozen nineteen-path runtime04 candidate passed independent
SPEC PASS / QUALITY Approved, 97 affected checks and the actual eleven-wall replay.
Root launched the sole fresh live-run-05 after the retained export released large
objects. Its current domain, three-publication parity, native postcheck and actual
saved views remain pending. Separately pinned actual run04 preview data carries
false whole-run/native/current-authority flags and cannot replace those gates.
The fresh domain check subsequently passed, and run05 cold computation and all
seven saved roles completed at 04:48 Berlin, manifest pin
`b28e5e024e8f2433dea9bb2256f369f4ca7126d5c8e68eaaa73ca58268010941`.
Warm and independent rerun parity and host postcheck are still pending. The four
explicitly retained run04 previews passed independent Body/score/label/color/metre
aspect checks and were shown inline; all available scores stay partial, and the
wall scene values remain unavailable.

**Actual-model standalone host candidate, 2026-12-04 (run03 publication failed):**
Run03 exited1 at approximately02:56 Berlin before any cold manifest or valid
score. Full geometry fact preparation and current fact authentication returned;
strict source-envelope JSON validation rejected a Python-only value. A replay of
the same 11 captured walls, actual IFC placements and confirmed B4 sections finds
wall #143854 observation.height_m as numpy.float64(4.5). Actual tuple placements
disprove the initial matrix attribution. The package source boundary now performs
the existing canonical JSON encode/decode before the unchanged strict reader;
canonical bytes and fingerprints match. The exited process did not save its
in-memory sources, so this is same-source production replay, not direct capture
of its first offending source. All failed artifacts are preserved.
Its approximately50minute prepublication preparation also establishes material
repeated complete-projection cost. A separate candidate will assess explicit
per-invocation exact-input-bound pure projection reuse in geometry_views, with
default algorithm and all source/geometry/scope/Analysis guards unchanged.
Cold/warm/no-cache contexts stay separate and retry diagnostics preserve current
warning semantics. The cumulative 18-path candidate and snapshots are frozen;
independent implementation review passes SPEC PASS / QUALITY Approved with291
checks and preserved30historical artifacts/two strict saved pins. The sole fresh
live-run-04 exited1 after the numerical kernel and cache write: saved _wall_plan
did not recognize the proved prismatic line's provenance kind. The narrow repair
normalizes the recognized geometry kind only in the plan, preserving raw/audit
proof labels and typed validation. Test actual wall records through saved/views
before another run. No cold manifest or host acceptance; actual delivery remains
open and failed cache/logs are retained.
Run02 passed native complete-Body capture and fresh intended-domain confirmation,
but repeated full-scene per-group provenance implied at least 20.57 GB of saved
geometry against 16.84 GB free. Root stopped only the owned worker and retained
the failed run. The opt-in compact local-trend repair's exact 15 frozen paths
passed independent 165 tests and SPEC PASS / QUALITY Approved. Root launched
one fresh `live-run-03` at 02:01 Europe/Berlin on 2026-12-04; fresh intended-domain
confirmation passes, but strict publication failed before scores. Host postcheck
and scored-plan acceptance remain open. The authoritative scope source retains complete
scenes and all currentness, geometry and numerical checks. Implementation review
does not attest actual runtime or scores.
The new design runner owns one synchronous portable-Blender/Bonsai transaction
and a private Pixi worker. It installs complete direct-source Body triangles in
the temporary scene, proves every original triangle and bounded binary32 world
conversion, and rereads source/groups/camera/native placement/item/mesh facts
before host acceptance. Fresh source and full plane geometry must match the
already authorized corrected hall/passage intent; a new reducer confirmation
uses the existing request-specific 10 mm² residual policy, not saved authority.
Cold/warm/no-cache publications must agree. The new summary renderer consumes
independently pinned saved values and complete Body plans. This is a standalone
operational entry, not persistent production UI registration. Source IFC and
accepted provider/kernel/reader rules remain unchanged. Actual runtime and visual
acceptance are pending; see the Task 8 evidence/ledger for current receipts.

**Task6 native output locally accepted, 2026-12-03:** JJ commit
`1c9644edc022c95bcbe338dcb341f67dbca0b372` adds the pinned IFC
runner and strict independently pinned saved reader. The initial Task 6
delivery had 178 passing checks and 13 controlled artifacts. Its parsed native
IFC probe exposed missing explicit world-transform provenance for exact
world-metre Analysis meshes. Producer-only R1 passed independent SPEC/QUALITY,
the unchanged native probe and 224 affected tests, with independent authored-face
world-coordinate readback. The millimetre/nonidentity placement regression keeps
all selected Analysis parts and the whole crossing original. The full
4,351-test regression exited before the shared reader was edited; all69
accepted path hashes matched immediately after exit. Its actual result is
4,264 passed, 58 skipped, 19 failed and10 setup errors. Eight failing nodes
reproduce historical/exact-parent outcomes;21 checks stop on missing inputs.
The Task 7 delivery fix exposes saved A/B group-pair readings and original-wall
contributions alongside the complete metre plan. Group, wall, combined and core
nodes and scene coverage have independent saved views. The reader accepts
enrolled `/1` and `/2` provenance with independent publication pins. Each new
preview carries the saved provenance and actual renderer bytes separately.
The final six-module run passed 157 tests, and controlled static inspection
matched the original pin and all 13 historical artifacts. See the
[implementation evidence](project/evidence/group-local-trend-adaptation-implementation.md#task-7-final-delivery-fix-and-bounded-evidence-2026-12-03)
for the exact findings, final fix and scoped independent acceptance receipt.
Production current provider/session registration, actual Body/wall/domain replay,
browser interaction, actual visuals and perceptual acceptance remain open.
The bounded exact Task4-parent controls reproduce all four designated
cache migration/distance concurrency failures; detailed full-suite classification
and the zero-test/exit5 OCTA smoke are retained in the implementation evidence.

**Shared current-scope gate locally accepted, 2026-12-03:** Task5 commit
`15c4646e6d607c42fd34a53ca1e380114d8a79f4` binds 56 independently reviewed paths.
The initial five source/Space/Analysis/native/plane findings and subsequent owner
interleavings were repaired without discarding their failing probes. Final R4
SPEC PASS / QUALITY Pass: 233 tests plus reverse-order, R1 CAS and R2 admission
probes passed. Stateless admission refusal advances observation epoch while
preserving reducer/active/binding; stale captures cannot republish, and fresh
valid capture recovers. Root reread every committed byte against tested snapshots
before moving the task-local accepted bookmark. Production live wiring and real
current IFC/domain/visual/perceptual acceptance remain open.

**Shared current-scope gate map, 2026-12-03 (locally accepted):** actual
Task5 bytes now include `features/current_scope_entry.py`, required-owner current
entries and explicitly non-current retained routes for the earlier packages.
`prepare_domain_revalidation_inputs` shares existing adapter derivation;
`adapters/bonsai_confirmed_scope_owner.py` owns observation/session/final-scope
preparation. Optional distance `publication_scope` binds publication separately
from native source/query/sample identity, and Body projections preserve complete
per-member parts. Actual capture, persistent UI-session and IFC providers remain
application wiring gaps. Task 6 has a locally accepted native runner and pinned
saved readback. Root alone writes versions. Earlier dated candidate notes below
record their original checkpoints.

**Local-adaptation publication locally accepted, 2026-12-03:** isolated JJ commit
`1a77cfd214eb444aa67ba881e97fba2c3fc84575` adds package publication and its shared
cold/warm validator. Current owner revalidation and fact comparison precede
source/cache access; raw retains original pair/node/scene A/B, group/wall/combined/
core, full numerical receipts and expected form/style/trend versus actual trend.
Processed remains unconfigured. An independently reproduced scope-audit binding
defect was repaired; final independent 43 tests and a public-API refusal/rebuild/
zero-work warm probe pass, SPEC PASS / QUALITY Approved. Initial shared coverage
is 162 plus the original child control's one pass through a documented same-source
namespace bootstrap. Root reread exactly three committed byte streams against
the tested snapshots and advanced only the task-local accepted bookmark. Task5
now implements the real owner/prior-entry gate; Task6 current IFC/domain and visual
acceptance remain pending. Main is not integrated; Stage2 remains skipped/unfinished.

**Local-adaptation publication boundary in progress, 2026-12-03:** Tasks 1–3
remain locally accepted; Task 4 is an unaccepted working candidate. Its required
owner port first returns the independently revalidated final
`ConfirmedAnalysisScope`, then prepares local-trend inputs bound to exactly that
scope. Any admitted-only exact Analysis installation/replay stays inside the
adapter owner before scope return; package features do not duplicate it or let
the preparation bundle extend consent. The planned publication binds complete
current facts and revalidates before every cache lookup. Ordinary unkeyed cache
checksums do not attest arbitrarily rehashed scores. Prior-package retrofit and
real current-domain/visual acceptance are still pending. Root alone writes local
JJ checkpoints after freeze and independent acceptance; main is not integrated.

**Local-adaptation numerical kernel locally accepted, 2026-12-03:** isolated
own-JJ commit `ae027b4db7cb7e8c399c642a08d284bebc4d95b4` adds
`group_local_trend_adaptation` and focused Decimal/wall numerical helpers.
`calculate_local_trend_adaptation(scope, groups, walls, *, euclidean_pairs=None)`
returns immutable pair/group-wall/node/scene A/B readings, scales, coverage and
outward error receipts. `local_trend_adaptation_recipe()` binds its fixed numerical
policy before cache access. One independently found known-zero aggregation defect
was repaired; final focused 25 tests and the independent mathematical probe pass,
SPEC PASS / QUALITY Approved. Initial wider candidate coverage is 231 passed and
one historical skip with a documented read-only fixture locator adaptation.
Arithmetic bounds are conditional on supplied geometry facts, not physical or
perceptual validation. Package publication/current-entry retrofit and actual
current-domain IFC/visual acceptance remain unfinished; main is not integrated.

**Local-adaptation facts locally accepted, 2026-12-03:** isolated own-JJ commit
`dcc7aad409c7d0852f656ef70ccf818719d363eb` adds complete original-group facts,
immutable line/circle wall carriers and conservative physical support preparation.
`group_local_trend_inputs` uses Body union centroid, authenticated overall axis,
complete-member own-height mean and U/E/C. `ifc_local_trend_geometry` owns IFC
identity/Analysis/axis/source mapping; the shared exact Analysis reader now lives
in `adapters/ifc_analysis_geometry.py` and is reused by the existing Form + Scale
runner. Known partial wall support is not a complete original-wall budget.
Unproved curved correspondence or related physical height remains unavailable.
Independent SPEC PASS / QUALITY Approved, 139 tests passed and one historical IFC
smoke-fixture skip. Scoring/publication/entry retrofit and actual current-domain
IFC/visual acceptance remain unfinished; this workline is not integrated into main.

**Local-adaptation implementation workline, 2026-12-03 (partial):** the isolated
workline has locally accepted `features/confirmed_analysis_scope.py`, commit
`46994497a8aa3096e850e41df470df9c24653246`. It revalidates current domain consent,
preserves observed-payload invalidation, and admits complete original groups by
positive-area Body-footprint intersection before later source construction.
Its receipt is a snapshot, not independent currentness authority; callers must
derive current identities and retain success/error session state. Geometry,
scoring, package publication and prior-entry retrofit remain unfinished.
[Implementation evidence](project/evidence/group-local-trend-adaptation-implementation.md)
records exact scope and limitations. The design-only entries below describe
the prior design baseline; Stage 2 remains skipped/unfinished.

The active task workline now uses its own non-colocated JJ repository at
`.worktrees/local-trend-adaptation-jj-20261203`, preserving accepted Task 1 ancestry
and original Git-fallback evidence. Main's default change was not snapshotted or
rewritten. Geometry facts and the numerical kernel were subsequently accepted at
`dcc7aad4` and `ae027b4d`. The task-local accepted bookmark stays
on independently verified commits. The implementation evidence owns the exact
recovery reason, transfer hashes and remaining verification gates.

**Local-adaptation R55 original design baseline, 2026-12-02:** the
[complete proposal](superpowers/specs/2026-12-02-group-local-trend-adaptation-design.md)
supersedes conflicting R49–R54 algorithm candidates. It specifies original-group
A/B node fields, fixed four-factor influence, one budget per original wall and
length-measure distance integration. Current implementation and verification are
recorded above.
B4 subtracts structural mass from the domain; wall admission must therefore include
true structural support along every boundary ring, including interior wall holes.
Existing wall_source_refs can describe a whole connected supporting component,
not just the selected contour's generating walls. Actual-source attribution and
wall Axis/support registration still need qualified production evidence.
Stage 2 remains skipped and unfinished. `.6d` remains deferred, with `.6f` and
Stage 3 unstarted.

**Confirmed-region execution requirement, 2026-12-02 (required, retrofit pending):**
the user requires model-level package analysis eligibility and query locations
to stay within the explicitly selected, currently valid analysis domain and asks to assess/progress a common
entry gate for prior packages. The remembered wall-enclosure feature is existing
B4: a confirmed inferred candidate can become `AnalysisDomain` without creating
an IFC entity; native `IfcSpace` creation/adoption is a separate supported route.
A saved Region or old candidate name does not restore a current confirmation.
Free-space/path already enforce domain constraints, but trend, axis potential,
Form + Scale, Grid and standalone Euclidean entry points do not yet share this
gate. Validate current source/plane/domain bindings before model-level computation
and current-cache reuse/publication; do not fall back to whole-scene execution.
Scope admission must preserve complete original groups and their measurements;
R29 confirms that a group with positive-area crossing may be admitted while its
complete contracted geometry is measured; R30 confirms that zero-area boundary
contact is retained for audit only and excluded from numeric field inputs. Do not set
`FieldQuery.domain_id` blindly: Form + Scale and Grid currently protect unclipped
geometry/PCA queries. The gate belongs in model preparation/business entries,
not `field_core`; enclosure generation/confirmation remains a prerequisite.
Local-adaptation wall references retain the confirmed D21 union of interior walls
and generating enclosure walls, without enlarging the evaluated domain. Rebuild
scope-dependent aggregates/processors; reuse intrinsic facts only under their
true dependencies and revalidate the current publication scope. The
[master G0–G5 checklist](superpowers/plans/2026-10-26-group-attribution-evidence-field-implementation.md#confirmed-region-scope-gate-20261202)
and [retrofit draft](superpowers/plans/2026-12-02-confirmed-analysis-domain-scope-gate.md)
record the work. No runtime retrofit is implemented by this note; `.6e` scoring,
Stage 2/3, arrangement, view-obstruction and Grid final-position status do not change.

**Stage 2 skip / package queue update, 2026-12-01:** the user keeps Stage 2
skipped and unfinished. Completed Stage 2 subitems and evidence remain intact;
unfinished items stay unchecked and do not automatically start Stage 3. The user
also explicitly defers whole-space arrangement contract `2B.6` and implementation
`2B.6d`: keep both unchecked, remove them as necessary conditions for Stage 2
completion, and do not mark them complete or delete their history. New checklist
candidates `.6e` local trend adaptation and `.6f` view-obstruction are retained
as design-and-completion tasks, also unchecked. The user separately authorizes
a new child chat to discuss `.6e` design first while Stage 2 stays skipped;
this does not resume `.6d` or start either new package's implementation.
The [maintained priority and gates](superpowers/plans/2026-10-26-group-attribution-evidence-field-implementation.md#stage2-current-priority-20261201)
supersede earlier ordering suggestions. Grid final position remains paused;
existing Form + Scale acceptance/calibration limitations remain open.

**Form + Scale locally integrated, 2026-12-01:** main now includes the verified
source workline and prior owner-receipt history. All 107 delivered files, actual
v3 IFC data and new static maps independently pass SPEC / QUALITY inspection;
the original 14-module regression passes **343 tests in main**. All 27 incoming
runtime/test/renderer files match the source after checkout normalization, with
no algorithm, default, dependency or shared-export change. Explicit output v7 /
algorithm v3 remains distinct. The [owner acceptance and maintained checklist](project/evidence/group-form-scale-owner-acceptance-2026-12-01.md)
own exact receipts, rollback and final local identities. Artifacts stay in the
retained source workspace. The user accepted both current output v7 / algorithm
v3 published-metric static maps on 2026-12-01. Browser interaction and physical
calibration remain open; `.6c` stays open. Earlier entries below are dated pre-integration history.

**Current v7 / algorithm v3 real replay, 2026-12-01.** The candidate workline reopened the authenticated 408618044-byte IFC and prepared all 95 members' Analysis geometry. New output preserves 37 groups / 666 pairs / 4386 original member rows. Cold and warm payloads agree, warm kernel calls are zero, and the no-reuse exhaustive comparison agrees. Both saved main metrics now have new complete-plan PNG/SVGs, an interactive page and matrices under `outputs/design/group_form_scale_view/category-paired-v7-algorithm-v3-20261201-*`. Fixed 0–1 scales and accepted plan geometry/layout are reused. Root viewed both static maps; browser file access was blocked, so interaction remains unverified. Historical v1 images and their user acceptance are preserved separately. [Current replay evidence](project/evidence/group-form-scale-implementation-v1.md#v7-algorithm-v3-real-replay-20261201). Independent verification/final checkpoint are maintained there; owner integration, broader furniture/variant calibration and `.6c` remain open.

**User-approved visual delivery returned to owner, 2026-12-01.** The user accepted the two main metric visualizations and authorized returning this work to the originating owner chat, `评估 StageA-D 下一步` (`01a17389-9f50-7700-a8d7-c2e0ad7b3d09`). A fresh focused regression passes 196 tests. The [handoff](project/evidence/group-form-scale-owner-handoff-2026-12-01.md) identifies actual workspace bytes, saved artifacts, the pending v3 real-IFC replay, and the unverified automated browser interaction. This records visual acceptance and handoff authorization; owner integration remains a separate step.

**v7 two-main-metric visualization, 2026-11-30.** Category/count similarity and paired-furniture similarity both have complete original-plan PNG/SVG maps and the first two interactive mode buttons. The static gallery leads with these maps; both matrix exports use the same fixed 0–1 scales. These design renderers read authenticated saved output without recomputing metrics. Delivery is `outputs/design/group_form_scale_view/category-paired-v7-20261130-main-view/`, with matrices in `category-paired-v7-20261130-main-matrices/`. The saved real scene is interface v7 / algorithm v1, not current algorithm v3. Static maps were visually inspected and exact saved readings checked; automated browser interaction remains unverified because local file/preview access failed. [Evidence](project/evidence/group-form-scale-implementation-v1.md#category-count-and-paired-furniture-v7)

**Form + Scale category-count and paired-furniture v7, 2026-11-30.** The opt-in v7 output separates multiset Jaccard over authenticated category counts from the average quality of one-to-one same-category furniture matches. The category channel penalizes missing or extra members; the paired channel compares only matched members and preserves coverage and missing-evidence bounds. Nominal-model identity remains assignment priority. Direct unit similarity requires equal occurrence-bound `type_ref` and `variant_ref` plus qualified source evidence that the variant covers extents. Numeric requests measure usable geometry even for these identity-qualified edges, allowing H/L/W or surface-form disagreement to reduce the continuous edge score; unavailable geometry leaves the evidence-backed unit score, while non-equivalent missing geometry remains bounded. Exact scalar scores now distinguish from unique member assignments: ambiguous equal optima remain candidate rows. The real IFC sample contains no qualified effective-variant refs, so its 37 groups, 95 members and 666 pairs cannot validate this identity rule; its only real cross-model comparison is one chair substitution. Algorithm v3 invalidates v1/v2 cache receipts. The earlier saved real-scene artifacts are historical algorithm v1 output. The 2026-12-01 current replay above now supplies the fresh IFC geometry required by v3 on previously shortcut edges. Cross-model calibration remains open. [Implementation and replay](project/evidence/group-form-scale-implementation-v1.md#category-count-and-paired-furniture-v7)

**Form + Scale overall similarity, 2026-11-30.** The opt-in v6 output reuses the v5 evidence gates. Decisive counts or extents can publish the composition value directly as an overall score without requesting form work. Completed category form distances refine that value by their share of original members. Proven count difference can instead supply an upper bound when composition lacks a point value. The two main views show overall and composition similarity on the saved real footprints. Each pair retains its scoring basis, scoped form evidence and valid bound. V6 has a separate publication and cache identity, and formal calibration remains open. [Design](superpowers/specs/2026-11-30-group-form-scale-overall-similarity-design.md) · [Implementation and replay](project/evidence/group-form-scale-implementation-v1.md#overall-similarity-v6-trial)

**Form + Scale category priority, 2026-11-30.** The opt-in v5 trial uses source-bound furniture categories to count original members before it requests shape. Composition uses category-restricted, family-priority assignment, qualified specifications or measured extents, and the larger original member count. Unresolved category counts send shared confirmed categories to shape review. Confirmed equal counts require positive extent closeness under an explicit sourced trial policy, and confirmed count differences end the shape path. Shape is calculated by category and needs full original-member coverage for a group-pair score. The two 0–1 channels carry independent states, and the published views show category scores and coverage on the original footprints. Real-furniture calibration remains open. [Implementation and replay](project/evidence/group-form-scale-implementation-v1.md#category-first-v5-trial)

**Form + Scale family priority, 2026-11-30.** The opt-in v4 trial binds IFC family evidence to the source and original occurrence. It checks complete family-count signatures before geometry. Labels mode skips Analysis surface reads, auto requests scores for different or unresolved signatures plus explicit pairs, and full requests every selected pair. The package publishes independent member-form and composition similarities on fixed 0–1 scales. The dedicated displays read the saved scores and states on the original furniture footprints. The default v3 path remains available. Formal calibration needs more real furniture with qualified Analysis representations. [Implementation plan](superpowers/plans/2026-11-24-group-form-scale-implementation.md#label-priority-execution) · [Replay evidence](project/evidence/group-form-scale-implementation-v1.md#family-first-v4-trial)

**Real-furniture shape audit, 2026-11-30.** The two group-pair scores are member-form similarity and composition similarity. The original plan footprints locate the scores for a selected real reference group. The design probe `scripts/design/group_level/probe_group_form_scale_surface_moments.py` integrated centered surface moments on the saved Analysis meshes and aligned them with continuous yaw. Two identical replays covered all 666 pairs across 37 groups. Same-surface controls on six actual items and G01/G02 verified numerical stability. This source has three nominal models and no qualified specification references. Production adoption still requires validating the form ranking, display scale and effect of form on composition with a broader set of real furniture. [Audit note](project/group-form-scale-real-furniture-shape-audit.md)

**Form + Scale type/instance correction, 2026-11-25 (verified delivery):** user
authorizes a code correction across all affected views. G01--G37 index original
placement-group instances, never discovered furniture classes. Saved evidence
has three nominal type references, three exact type/count compositions, 37 group
instances and 95 member instances. A shared design-only display catalog owns
T/type and C/nominal-composition codes, counts and categorical identity colors;
all four renderers consume it. Unknown type remains unknown and absent effective
variants cannot become a published composition `same`. Numerical DF/cF/dimension
colors remain separate rulers. Keep source/group/member IDs, all pair/member
rows and prior artifacts. The production audit additionally finds a false
`unknown` when complete nominal type multiplicities already differ. Correct
that proof of difference without inferring equality from absent variants;
version package output/observation/composition scale to v3 and replay saved
source envelopes into new artifacts. The geometric algorithm and scales stay
unchanged; require exact old/new DF, cF, dimension and ratio comparisons.
The existing plan/ledger owns the code audit, new actual-plan views and
independent acceptance. Fresh all-group output, saved-source replay and renderer
audit pass with 37 groups, 95 members, 666 pairs and 4386 rows. Composition is
434 `different` / 232 `unknown`; old geometric readings and canonical B/A are
exact. Root viewed the result reader, real-plane viewer and static gallery.
Artifacts and receipts are under `outputs/design/group_form_scale_ifc/real37-20261125-*`,
`outputs/design/group_form_scale_view/real37-20261125-*` and
`outputs/design/group_form_scale_acceptance/semantics-20261125/`. This does not
resume Grid position or implement a new field/metric.

**Model-plan correction delivered, 2026-11-24:** the user requires results
directly over the actual model plan. The four previous statistical chart types
were technically delivered but did not satisfy this target. Continue the same
Form + Scale design workline with authenticated Analysis footprints in one
world/metre plane; display saved DF/composition for an explicit original-group
reference and show member dimensions/relations at their true locations. New
design-only geometry/view/plot scripts and `real37-20261124-plan/` artifacts
belong outside the package. Do not average pair values into a new group score,
invent distance/thresholds, or resume Grid position. Preserve prior artifacts;
source identity, geometry projection and values independently pass SPEC/QUALITY
with 31 protected paths unchanged. The cache supplies 36,744 world vertices and
39,744 triangles; 95 exact projected footprints retain 70 holes, coordinate and
area deltas both zero. Root viewed all four static overlays and the live plan,
including four modes, reference/member-row changes and zoom/reset. The map legend
stays outside furniture; screen labels remain readable during zoom. The existing
implementation ledger owns exact receipts and local checkpoint. This furniture
Analysis plan does not add unsaved walls or claim architectural/user acceptance.

**Form + Scale visual-delivery correction, 2026-11-24 (verified delivery):** the old
standalone reader contains a collapsed DF matrix and selected-pair sample plots,
but composition is text and member dimensions are tables. Continue the existing
design-only workline with four visible result-chart types and independent
PNG/SVG files. No package channel, metric, IFC read or distance inference is
added. The actual source/sample PNG exists but is not those result charts.
Preserve unknown composition and unpublished self-pairs; independent data and
visual checks remain separate from user/architectural acceptance.
The four static PNG/SVG types and gallery are delivered in
`outputs/design/group_form_scale_view/real37-20261124-figures-v2/`; the all-pair
interactive view is `real37-20261124-visible-v2/` beside it. Independent
SPEC/QUALITY PASS checks all saved facts, chart values and 12 protected files.
Root actually viewed the rendered matrices/group overview/member chart and
switched to G01/G04's complete nine rows. Earlier browser-failure entries retain
their history; the new page is now visually checked. No user acceptance is inferred.

**Form + Scale field-goal correction, 2026-11-24:** the user rejects an
interaction/viewer-centered design: the intended result is an evidence field.
[Research note §10](project/group-form-scale-context-research-note.md#10-按场目标重写的设计提案2026-11-24)
proposes actual-group-anchored, full-scope multichannel fields, using pairwise
observations as inputs rather than one-to-one group assignment. Form difference
and identity-bound member dimensions remain explicit alongside raw Euclidean
metres. The user explicitly requires no artificially set thresholds. The proposed
length-scale/kernel is withdrawn; no radius, top-K, similarity cutoff or distance
weight is selected. The field structure remains an unapproved design proposal,
not a scalar support score or implemented field. Numerical tolerances concern
computational validity only, never architectural classification. Section 9's
viewer-first recommendation is withdrawn; its semantic-port/source/plane findings
remain relevant. No real distance adoption occurred; all 666 spatial outputs
remain unavailable and `.6c` stays open.

**Form + Scale output/cache contract audit, 2026-11-24:**
[Research note §10.6](project/group-form-scale-context-research-note.md#106-正式输出及证据包缓存落点规范核对2026-11-24)
proposes an additive core raw reference-field channel, retaining all five existing
raw channels. Raw already permits package-derived structured results; the earlier
chat suggestion to require optional processed is withdrawn. Each real anchor
group publishes its complete field column. Final semantic-output/CacheStore
binding is designed, not implemented: current FormScale uses ordinary explicit
cache_path raw receipts and returns processed_output=None. No new field/cache
wiring or current distance proof has been implemented.

**Form + Scale source correction, 2026-11-24:** user explicitly requires sampling
the existing Analysis/MassPatch substitute, never original Body. The
[v2 source contract](superpowers/specs/2026-11-24-group-form-scale-output-numerical-contract.md)
supersedes the Body source choice in the accepted first implementation below.
Correction is independently accepted in the existing task workspace: original groups/member
identity retained; area-weighted saved proxy surfaces retain overlap/internal faces;
H/L/W mean complete substitute extents. This is not union-boundary or detailed
Body similarity. No Boolean framework/shared adapter change. Old Body evidence
is historical. New Analysis source/qualification/cache/real-run acceptance passes:
122 focused tests, independent frozen-code SPEC/QUALITY and complete five-member
source arrays/640 sample points; see the [acceptance record](project/evidence/group-form-scale-proxy-independent-acceptance.md).
Recipe calibration, overlap sensitivity and full-scene architectural validation remain open.

**Form + Scale actual delivery continuation, 2026-11-24:** user authorizes the
next experiments but emphasizes tests are not the final package. Fourteen bounded
real-source sampling/yaw recipes are recorded; K128 remains an explicit exploratory
recipe, not a calibrated default. Existing runner publishes all37/95 members/
666pairs/4386rows, with fresh kernel-free cache replay and unchanged IFC.
New design-only `probe_group_form_scale_sampling.py` and
`view_group_form_scale_results.py` reuse existing computation/saved outputs;
no production algorithm/shared model change. Standalone real37 HTML retains
all rows, fixed scale, substitute samples/dimensions and transport explanation.
Data/JS checks pass; browser visual review stopped at an unverifiable URL and
remains incomplete. All666 spatial contexts remain unavailable. See the same
[execution ledger](project/evidence/group-form-scale-implementation-v1.md).
Calibration/architectural acceptance and other-package pauses remain unchanged.

**Historical Body implementation separately authorized, 2026-11-24:** user requested readiness
self-check and first implementation, superseding older package-deferral entries.
The [execution ledger](project/evidence/group-form-scale-implementation-v1.md)
records independently accepted pure Body/member-form math, source-bound five-channel
raw publication and the designated-source runner (Tasks 1–3 SPEC/QUALITY PASS;
102 focused and 186 shared regression tests passed). The first native-mesh run
failed positive-face coverage; its direct-source replacement independently matches
all vertices and retained triangles in the tested two groups/five members.
The shared adapter is unchanged. Calibration and full-scene architectural acceptance remain open. Original
groups remain public units; no quality/winner, arrangement or Grid-position work
is authorized by this continuation.

**Owner-accepted local integration, 2026-11-23:** full Grid source history and the
position-pause decision are now in the main workspace. Independent SPEC PASS /
QUALITY PASS and owner acceptance are recorded in the [integration gates and rollback record](project/evidence/grid-owner-integration-2026-11-23.md).
Direction D remains complete; final position stays paused. Original D and
position artifacts remain in their retained sibling workspaces, not main.
Package defaults remain raw-only and scene position remains opt-in; the older
Grid IFC design runner still explicitly produces its descriptive B and D.

**User-directed pause, 2026-11-23:** Grid rotation/direction D is complete.
The position metric is not finalized: pause position design, implementation and
visualization iteration, and defer it beyond the final step of the
[master checklist](superpowers/plans/2026-10-26-group-attribution-evidence-field-implementation.md#当前-checklist-之外的远期规划2026-11-23).
It does not block other current tasks and must not resume automatically.
Keep existing candidate code, technical tests and real37 artifacts as research
history. Current v2 measures observed contextual recurrence discrepancy under
declared Grid registrations; it does not establish architectural coordination
or independence. Earlier technical passes do not finalize position semantics.
No implementation, artifact or D changes accompany this status update.

**Current user-directed correction, 2026-11-22:** v1's technical passes do
not establish broad architectural coordination: its integer-only reference
misses the actual left column's .125-bay rhythm. Keep package/raw/atlas/D
structure; add only fixed half/quarter/eighth axial steps supported by a third
distinct original root, with matching kernel/radius/taper resolution. Retain
whole-bay branch and package-owned fixed0--1 minimum. Versions become/2;
cache authenticates all new scale/third-root facts. No inferred per-pair
fractions, color tuning, dependency/source/PCA/Body/model-export changes or
single-bay applicability expansion. Owning design and existing execution
ledger's subbay-production brief specify implementation and fresh real37 view.
Correction implementation and strict real37 replay now pass: seven frozen
files independently SPEC/QUALITY PASS,79focused/77independent tests,
1,950scalar fact checks, root277affected regression. Original37groups/
95members/666rawpairs remain; raw hit/hit and processing miss/hit, fixed0--1
range.007639--.254463. Only G06/G20/G27/G11 choose h=.125; other33 unchanged.
Source-bound reconstruction,32protected paths and21v1artifacts pass;
source/raw/D bytes remain. Root directly viewed the complete-Body PNG in
`outputs/design/scene_grid_relation_ifc/run_20261122_rooted_gaussian_v2/`.
Final saved delivery/docs review and local jj are separately recorded in the
existing ledger. Fixed dyadic axial scope, unchanged single-bay admission and
no D calibration remain explicit. Earlier v1 completion is technical
formula/source history; user visual acceptance of v2 remains separate.

**Historical v1 production continuation, 2026-11-22:** the rooted Gaussian
successor is integrated as explicit `rooted-gaussian` within existing
pure-computation / package-processing / runner boundaries. The complete
rectangle already required by the original atlas supplies fixed supported
nonzero spans with `2abs(tx)<=W,2abs(ty)<=H`; no hard home bay or furniture-led
candidate inventory. This addresses the independent three-bay fragment-zero
finding without the general-cell-union support-penalty research extension.
Cached Gaussian facts are cheap and recomputed for authentication; a warm hit
skips processing callbacks/producers/writes, not all numerical comparison.
Seven frozen files independently pass SPEC/QUALITY with60focused tests and
package-path A09 controls; root affected regression258pass. Independent support
review adds23kernel tests/5,220exact checks. Strict real37 replay exits0:
37computed/95members/666pairs, fixed0--1 range.046758--.563131, raw hit/hit,
processed miss/hit.32protected paths and21old artifacts verified; D PNG/SVG/
processed JSON unchanged. Root viewed new position PNG. Delivery:
`outputs/design/scene_grid_relation_ifc/run_20261122_rooted_gaussian_v1/`.
Existing owning design/ledger record final delivery review and local checkpoint;
no full-suite, fixed-external-ideal or user visual acceptance claim.

**Existing-algorithm research, 2026-11-22:** Prefer the [owning rooted Gaussian
candidate](project/group-grid-spatial-association-design.md#existing-algorithm-route-and-executed-rooted-gaussian-probe--2026-11-22)
as the concrete next comparison family. Author-owned MIT GMMReg Python code and
the primary paper were verified; reuse Gaussian self/cross sums with installed
NumPy/SciPy, preserving fixed Grid registration rather than importing free
registration. The standalone research probe passes ten assertions and computes
saved37 anchors on fixed experimental scales; crossing max change5.2373e-9,
actual37 range.046758--.563131. No production integration/new IFC/new image is
claimed; nearest observed common-view recurrence, parameter sensitivity and
remaining independent acceptance are explicit. Do not restart hard home-bay or
Body-area scoring, or mistake this probe for package/visual completion.

**Conditional repair validation, 2026-11-21:** Direct complete-Body area fractions
as scored position-transport masses are rejected. Exact two-group resize and
rotation-only controls preserve all centroids/pair vectors; rotation changes
source/target masses from [1,0]/[0,1] to [7/8,0]/[1/8,1], makes equal-total matching
infeasible and changes normalized W1 from zero to 2/9. Root and an independent
reviewer reproduce the control. See the [owning gate](project/group-grid-spatial-association-design.md#conditional-implementation-gate--2026-11-21).
This rejects the proposed direct-mass handoff under A09, not all fixed Grid
translations or rooted formulations. Body support remains raw evidence; a
replacement must preserve the centroid-position channel's shape/direction policy.
No rooted production score, IFC producer or new image was run; source/D unchanged.

**Latest semantic decision, 2026-11-21:** The current peer-bay position algorithm
fails the original target's sufficiency gate. Executed controls show identical
per-group values for ABAB versus AABB bay order and a stationary group's .3 jump
under a 2e-9-unit crossing of another centroid. Exact-axis null handling does not
repair the unequal one-sided limits. See the [owning decision](project/group-grid-spatial-association-design.md#semantic-sufficiency-decision--2026-11-21).
The recurrence research target remains; this particular single-bay/context
construction needs redesign. Earlier technical passes concern their frozen
formula and lineage, not completion of the architectural position target.
No production code, source, direction output or retained image changed in this audit.

**Practical implementation, 2026-11-21:** User rejected the expanding
research scope. The [main design's observed-peer increment](project/group-grid-spatial-association-design.md#practical-observed-peer-increment--2026-11-21)
compares actual bay contexts with rooted full-source injections, rather than
learning a universal complete scene. Pure comparison, package-owned /2 processing
and the existing runner stay separate; distinct peer identities/explicit selection
preserve legacy defaults. This bounded method declares unequal-count subset
compatibility, nulls at ambiguous contexts/no peers, and continuity only within
fixed context inventories. It does not claim the old global-continuity gate passed.
The code is implemented: pure49 tests plus independent tiny/actual37 complete
injection oracles agree exactly; final affected package/legacy/runner179 tests
pass and independent repaired package/runner62 pass. A real-axis binary64 defect
found during review was fixed through package-owned authenticated physical-cell
admission, preserving original atlas coordinates and recording separate bounded
solver coordinates. Its policy participates in processed identity; raw remains
unchanged. Final v2 strict replay and source/artifact verification pass: 37 computed /
95 members, raw hit/hit, processed miss/hit, range .046552266120504775--.2594487368697289,
unchanged raw identity and D, with all 32 protected paths intact. Delivery is
`outputs/design/scene_grid_relation_ifc/run_20261121_observed_peer_v2/`.
Independent whole-scope SPEC / QUALITY review passes for this bounded increment;
reviewed bytes and local checkpoint are recorded in the execution ledger.
Earlier "no replacement selected" statements below describe the
historical complete-reference route; they do not erase this restricted opt-in
implementation or declare the original global semantic gate passed.

**Grid status entry, 2026-11-21:** Read the [current status note](project/grid-position-current-status.md)
for the old compression/attribution issues, current research candidate and open
G0 gate. The new definition/counterexamples do not grant algorithm or production
acceptance.

**Current repair design, 2026-11-21:** Work/requirements R1–R8 are recorded in
the [maintained synthesis](project/evidence/per-group-position-scalar-grill-2026-11-21.md).
The [existing main design](project/group-grid-spatial-association-design.md#semantic-preserving-repair-design-draft--2026-11-21)
now records an executed 43-case rooted-layout falsification experiment,
superseding completion Shapley's first-experiment priority. The standalone
`scripts/design/group_level/probe_grid_position_rooted_reference.py` compares
SciPy assignment with exact complete injections and solves a bounded two-phase
1D reference family by exact vertices. Computation passes while 1/N registration,
long-path reversal and all-equal readings remain; continuous phase fitting also
gives six .1 values for the local duplicate. Do not promote this candidate as
the per-group repair or tune the output to manufacture contrast. Frozen-N0
minimum-capacity references can hide differences in spare occurrences, so they
are not authenticated actual37 complete recurrence references. Fractional
intensity does not supply co-occurrence. G0 remains open and no production
replacement is selected. Pure solver, package processing/cache and runner stay separate;
production source, actual37 artifacts, output scale and D are unchanged.

**Latest algorithm audit, 2026-11-21:** Individual positional-deviation semantics
are **NOT CLEARED; normalization-only revision is ON HOLD**. Root and two
independent numerical reviewers reproduce a strict-interior/all-distinct
three-bay witness: only one group moves farther from every fixed group's global
and bay-local L1 position, J rises, but its raw attribution falls
1.178870 to 1.088344 (v1 output 0.541046 to 0.521152). Even its local cost falls;
neither removing the shared term nor an increasing output conversion repairs
this reversal. This is coherent balanced cost allocation, not a solver defect
or proof of architectural worsening. The technical PASS below retains its
formula/lineage scope, not semantic acceptance for each group's departure.
See the [semantic audit and exact fixture](project/evidence/grid-position-algorithm-semantic-audit-2026-11-21.md).
Fresh solver/atlas regression: 105 passed; source/artifacts/D unchanged. Revisit
reference fitting and individual attribution before choosing any new normalizer;
no production replacement is accepted. The earlier compression diagnosis remains valid.

**User semantic-retention directive, 2026-11-21:** preserve each original
group's contextual position/layout recurrence relative to the real finite Grid
and a declared applicable reference, alongside intergroup organization and
independent D. See the [semantic lock and controls](project/evidence/per-group-position-scalar-grill-2026-11-21.md).
The [location-constraint increment candidate](project/evidence/grid-position-location-constraint-repair-design-2026-11-21.md)
F minus B_i has bounded mathematical/tiny-control support, but currently
establishes constraint sensitivity, not preservation of that construct.
Its recommendation for implementation is withdrawn; keep it research-only.
Do not reset the zero meaning or discard semantic gates to fit a formula.
Old v1 semantic hold stays; production source, actual37 and images are unchanged.

**Production continuation, 2026-11-21:** The exact2**20 public-objective
handoff has now passed the full independent original/reversed actual37 gate:
SPEC PASS / QUALITY PASS,135actualLP per order, fresh independent gaps
1.37952e-11/1.37561e-11, restored-ID maximum raw difference3.89466e-13.
Root authenticated final receipts and releases the prepared pure-solver,
package-owned processing/lifecycle and runner increments. Output is one
`centroid_recurrence_discrepancy` scalar-or-null per original group, processing
only `e/(1+e)`, fixed dimensionless0--1; it is contextual fitted centroid
recurrence, not axis proximity or quality. See [production acceptance record](project/evidence/grid-centroid-recurrence-production-2026-11-21.md)
for the accepted code/cache slices and actual retained delivery.
The extracted pure solver is now independently SPEC/QUALITY PASS:105solver/atlas
tests plus65independent original-matrix/QP/cold-LP/dual/resource checks. Corrected
processor/lifecycle is also independently SPEC/QUALITY PASS:178focused,
148adjacent/7historical receipt skips and50independent null/cache/lineage checks.
Runner v2 is independently SPEC/QUALITY PASS (19 tests plus 68 independent
checks), accepted at `a5d3d922`. Actual production delivered 37 computed groups,
95 members, nine axes and all ten bays/four empty bays with 134 LP calls,
corrected gap 1.3791634501103545e-11. Saved-only recovery passed after the
original harness's final receipt serialization failed; it preserves the original
exit 1 and unknown final harness status, all artifacts and protected inputs.
Delivery is `outputs/design/scene_grid_relation_ifc/run_20261121_centroid_recurrence_v1/`:
fixed 0--1 position map and byte-identical accepted D view. Independent saved
artifact and technical PNG/SVG inspection pass; user visual acceptance is separate.
The following research/numerical-in-progress status descriptions retain earlier
checkpoint history; they do not override this current production record.

**Current continuation, 2026-11-21:** Research checkpoint `e1d3cd3c` is accepted.
The dependent pure atlas is independently SPEC/QUALITY PASS (69 focused tests,
39 independent checks, actual37/95/9axes/10cells/4empty and canonical delta0).
It validates actual world3D curves/plane/offset, source-local finite topology
and own Body/member/centroid-audit binding; it neither computes a score nor
recomputes upstream geometry. See [atlas acceptance](project/evidence/grid-position-atlas-acceptance-2026-11-21.md).
Exact-input warm v2 now reached all1482 atoms but terminated NUMERICAL_STALL:
144LP/174.7107s, fresh corrected gap4.7063863917e-10>1e-10, primal6.66e-16.
The earlier environment replay and bridge failures remain preserved. Next is a
separate exact2**20 public objective-unit handoff addressing the diagnosed dual
precision floor; every returned bound remains in original units, under unchanged
600s/1000LP/gap/feasibility gates. No full-scene numeric pass, production output
or new final view exists. Accepted raw/PCA/IFC/D remain unchanged; following
entries preserve earlier evidence checkpoints.

**2026-11-21 finite-reference contract and numerical gates:** The descriptive comparison object is now frozen for research: indexed unit centroid masses versus one fractional motif measure copied into every fixed actual bay, with L1 costs, closed-boundary multiplicity and the unique balanced cost profile `J=sum(l_i^2)+r^2/N`, `e_i=l_i+r/N`. This is self-fitted centroid recurrence, not full-Body placement, physical displacement, authored intent or a claim that every bay should be occupied. The first numerical method remains TIME_CAP/unresolved; a separately frozen compact Wolfe/profile method passed all 18 tiny controls and independent SPEC PASS / QUALITY PASS (110 LP calls; maximum fresh gap `4.982680934517703e-13`, measured primal residual `2.220446049250313e-16`). Its binary64/feasibility qualifications remain. Independent actual-chart replay covers all 37 groups/95 members/nine axes/ten cells, retaining four empty cells, using a source-local continuous 00--11 piecewise-affine chart and explicit ordinal-bay-fraction L1 ruler. The 549,822-variable cold real numerical preflight terminated **TIME_CAP / NUMERICAL_UNRESOLVED** after 39 LP calls, 604.7546 seconds at the call boundary and 605.7788 seconds including exit authentication; final fresh corrected gap `0.007663634516 > 1e-10`, measured primal residual `2.22e-16`, and `all_source_bytes_unchanged=true`. Root authenticated/froze the terminal evidence. This is an unresolved numerical/resource gate, not model-semantic rejection; the independent 18-tiny/chart passes remain valid within their scope. The frozen real limits remain 1,000 calls/600 seconds per solve. A separately frozen public persistent highspy 1.16.0 same-model numerical experiment passed independent SPEC/QUALITY preflight and root freeze and is now running, preserving the cold result and all original numerical/full-scene acceptance requirements; no speedup or warm pass is claimed. See the [durable reference-contract receipt](project/evidence/grid-position-reference-contract-2026-11-21.json) and [maintained synthesis](project/evidence/per-group-position-scalar-grill-2026-11-21.md). Production processing, output conversion, lifecycle and the final position/direction views remain separate gates; accepted raw/IFC/PCA/Grid and independent D are unchanged. Visual omitted for this prose/numerical-status update; exact receipts and source topology were checked.

**2026-11-21 earlier bounded recurrence experiment — retained rejection history:** Both earlier frozen six-group candidates are executed and rejected. Capacity matching plus exact Shapley is continuous only with fixed contexts: a supported internal crossing changes per-group limits from `[0,4,0,2,0,2]` to `[0,307/3,295/3,298/3,41,59] m²`. Continuous overlapping Gaussian contexts instead give positive phase/edge discrepancy when all actual bays still identically repeat `{3.5,9.5}` after a coherent +1.5 m shift; all complete Bodies remain inside their original bays. Three-agent grill and root replay agree; the second probe was independently rerun. See the [durable experiment receipt](project/evidence/grid-position-recurrence-experiment-2026-11-21.json) and maintained synthesis. The later finite-reference contract above does not rescue or relabel those failures. Production remains unresolved, with no universal impossibility claim; do not repeat completed source searches, tune away these witnesses or ship all-null output as completion. No production source, output conversion, dependency, IFC/raw/PCA/Grid, D or view changes follow from those failed mechanisms.

**2026-11-21 upstream position-reference audit:** Native IFC metadata, exporter/adapter lineage and bounded saved references have now been independently audited; root replayed the metadata probe and authenticated eleven retained inputs. Exact group/member binding is 37/95. No applicable authored expected position or independent saved layout correspondence was found in that corpus. Source-family labels exist, but all FunctionalRole values are chair, including 37 TABLE labels. Current export code chooses bounds-min origins; historical build identity is unverified, and native poses are actual observations rather than authenticated authored anchors. Direct IFC and canonical-capture metadata preservation differ. `placement_rule_profile` is prose-only and must not be presented as an existing package output. See the [durable receipt](project/evidence/grid-upstream-reference-audit-2026-11-21.json) and maintained synthesis. Do not repeat the completed upstream search as a future gate. Equal-count/closed/congruent patches and exact physical displacement were pilot choices, not user requirements. Next test descriptive finite-Grid-conditioned recurrence with continuous per-group contextual attribution; consistent arbitrary phase or a consistently repeated collapsed motif is not automatically inferior under recurrence semantics. No production estimator, schema, source or view change follows from this audit.

**2026-11-21 pairwise feasibility follow-up:** Three independent architecture, algorithm and output reviews distinguish geometry representation from a score. Complete equal-weight signed-vector squared matching over equal-cardinality bijections has the same argmin as linear squared-position assignment; QAP is not the default. N−1 edges reconstruct centroid geometry but a star fitting loss can change the optimum. A two-group continuous nonnegative allocation of total matching cost exists, so do not claim all continuous per-group outputs are impossible; it is not each group's displacement. Fixed-temperature expected soft costs can reverse perfect/collapsed-layout ordering. See the maintained synthesis below for formulas, executed witnesses, real-reference gates and Pixi environment limits. No production metric or dependency change follows from these controls.

The actual retained-raw audit enumerated all 1023 nonempty subsets of ten cells: 48 preserve complete occupied Bodies, zero disjoint translation-congruent reference pairs preserving the cell partition. Do not repeat this as an untested proposal or claim this scene supplies such references. Its next upstream audit is completed above; absence under either bounded policy does not prove every descriptive position construct impossible.

**2026-11-21 per-group position follow-up:** The user requires one continuous position scalar-or-null for every original furniture group on a common declared ruler, with D independent. This supersedes the older future scene-only scalar restriction, not the accepted raw scene container. Three independent reviews and cross-examination retain cross-bay Grid-relative recurrence as research, without freezing a formula: overlap confounds size/shape/direction, nearest modes miss layout cardinality, and hard assignment may break per-group continuity. A known-correspondence synthetic displacement control passed; it does not solve real IFC matching or full-Body placement. Correct the old blanket gate: an independent room/domain is needed for opportunity/independence/significance claims, not every deterministic descriptive discrepancy. See [the maintained synthesis and next gates](project/evidence/per-group-position-scalar-grill-2026-11-21.md). Production code, accepted D and delivered views are unchanged; no new position scalar is implemented.

**2026-11-21 Scene Grid relation:** The separate raw-only `layout_scene/scene_grid_relation` kernel and package adapter are independently accepted at `4a30284a03c2` on jj bookmark `codex/grid-scene-position`, in workspace `D:/PROJECTS/understandOtherPackage/order_analyzer_grid_scene_position_20261121`. They retain complete Bodies, nested current Grid/PCA evidence and canonical signed centroid-anchor pairs, with shared raw identity/cache/freshness and explicit current handoff validation. Task 1 independent acceptance: 157 passed / seven historical fixture skips, SPEC PASS / QUALITY PASS. The pure kernel handles empty scope; adapter requires a real nonempty upstream Grid publication. The separate runner/position view now passes Task 2 SPEC PASS / QUALITY PASS, 86 independent tests without skips and actual no-recompute strict Grid/scene cache hits. Delivery `outputs/design/scene_grid_relation_ifc/run_20261121_scene_relations/` verifies 37 groups/95 members/nine axes/ten cells/666 computed pairs; old raw/PCA/IFC/code and direction bytes are unchanged. Technical visual inspection passed; user visual acceptance remains pending. No new position score or scene direction scalar is defined. Use [the frozen scene design](project/group-grid-spatial-association-design.md), [execution plan](superpowers/plans/2026-11-20-grid-scene-relation-final-plan.md) and [acceptance record](project/evidence/scene-grid-relation-implementation-2026-11-21.md).

**2026-11-20 B/D increment — implemented and independently accepted:** The design-note
section 26 processor is independently accepted at `ef2301e7` (60 focused tests
plus retained-raw replay), and opt-in package lifecycle wiring at `b4472484b9f1`
(682 independent tests/four probes; separately 26 historical-runner passes).
The existing IFC runner now strictly replays copied raw receipt bytes in a NEW
directory, requiring current sources/contract on both calls and preserving
default raw-only package callers. Processing budget defaults to 4096 independently
of raw. Selected delivery:
`outputs/design/group_grid_alignment_ifc/run_20261120_two_channel_budget16384/`.
It contains 37 targets / 74 processed slots and two separate full-scene fixed-0–1
B/D maps with all original group labels, Body holes and finite source axes.
B has 31 whole/computed, four covered/partial numeric and two invalid/null records;
covered scope reflects failed strict geometry proof, not proven furniture outside.
D has 37 whole/computed records while retaining 15 raw approximate groups.
The 4096/16384 and optional 65536 probes keep one unchanged raw identity/byte hash
and distinct processing identities; differences are diagnostics, not error bounds.
Implementer verification passed 165 focused tests, including disconnected-Body
SVG ID uniqueness; independent final Task 3 review is complete with SPEC PASS and QUALITY PASS, including the 32-test SVG delta review. Follow the
`2026-11-20-grid-two-channel-processing` execution plan, preserving existing
raw/PCA/IFC and default raw-only callers. This does not add calibrated support
or cross-package fusion. Root remains the sole jj writer.

**2026-11-20 Grid execution update:** Task A independently accepted (23 tests):
both PCA member-binding spellings retain original sources; conflicts reject;
Frame domain/height crops reject before cache/kernel. Remaining package/geometry
work follows the existing Grid implementation/reuse plan, not a new framework.
Task B independently accepted (47 tests): Grid runner separates full container
authentication/audit from actual numerical dependencies, retaining trusted original
source, members, full-height Body and coordinate-registration gates before reuse.
Task C independently accepted (45 tests plus independent coordinate/domain probes):
algorithm `/3` retains trusted named-axis facts in unestablished domains without
adding paired coverage. Frame-local point/line Bodies retain exact geometry and
distances while area ratios and direction means remain null. Untrusted coordinates
retain original identities/reasons without metre readings; shared distance parsing
is unchanged. GEOS robust overlay may snap internally on failure, so strict exact
topology/no-internal-snapping is not certified.
Task D independently accepted (71 tests plus separate trapezoid/ring/budget
probes): finite straight skew/nonparallel cells, source lineage, holed-domain area
and complete-round integration are covered mathematically. Equivalent domain/ring
serialization is canonicalized before CDT and triangle coordinates before recipe
identity; 32 equivalent variants agree. This is not real nonorthogonal IFC coverage.
Task E independently accepted (199 package/shared/kernel tests, no skips): existing
composition needs no production change. Exact hits skip kernel/save; actual consumed
facts invalidate; retained sources and six independent states survive persistence;
generic readback requires independently current sources and contract for numerical use.
Final runtime F (2026-11-20): independent 237 tests passed, no skips. New cold
`run_20261120_contract_acceptance` confirms 37 groups/9 axes/10 cells/222 outputs/
74 sources, repeat cache hit with identical raw, 74 original PCA references,
all 37 CSV rows and 8 artifact hashes/bytes. IFC and original workspace bytes are
unchanged. Both new images were technically inspected; no new user approval is
inferred. The finite-straight package scope is implemented; general `.6b` remains open.

**Current priority (2026-11-20):** Grid only; Form + Scale is independent and deferred.
Slice `.6b.3` is complete: the Grid package now exposes the existing lifecycle
status handoff, reusing shared freshness functions without a new scoring rule,
geometry kernel or UI. Its designated-IFC lifecycle replay is recorded in the
maintained Grid design note; overall `.6b` remains open for broader grid cases.

## Frame business target — user clarification 2026-11-18

**Current implementation (2026-11-20):** `features/group_grid_alignment.py`
computes finite-source cells and independent whole-group area, U/V position and
paired-direction readings. `features/group_grid_alignment_evidence_package.py`
publishes six descriptive raw channels through the existing context/contract/cache;
processing stays off by default. Its optional `output_processor` uses shared
processed persistence/freshness; strict `require_raw_cache_hit=True` rejects
missing/current-source-incompatible receipts before evaluation/save/processing.
`features/group_grid_alignment_processing.py` publishes independent scalar/null
B/D records and their exact raw addresses. The existing IFC runner exports both
publications, exact CSV rows and two processed maps beside legacy raw visuals.
It rejects mismatched PCA source/member/query facts before
cache lookup and retains the original PCA envelope. Algorithm `/3` retains `/2` coverage
from admitted original-cell unions, avoiding repeated-clip numerical slivers without
an epsilon. Positive-area unadmitted cells remain partial, with no complete maximum.
The following paragraphs retain design history; current execution/checklist evidence
is maintained in [the design note](project/group-grid-alignment-design-note.md).
The v2 designated-IFC run verified 37 groups / 9 axes / 10 cells / 222 outputs /
74 sources, all six channels computed; cold calculation then identical cache hit,
unchanged IFC. Core checks: 4 passed; package checks: 6 plus 1 new regression passed.
22 groups used direct area weights and 15 approximate triangle rounds (budget 4096).
User accepted the displayed designated-IFC v2 overview/focus plots on 2026-11-19.
Curved/materially nonorthogonal grids, automatic multi-Grid choice and live UI remain
unvalidated; overall `.6b` is not closed. `.6b.2` is the executed working baseline,
with no new approval gate or universal algorithm-validation claim.

The next Frame package means whole furniture group alignment to the IFC's
explicit structural grid/net; do not assume orthogonality. The existing furniture
group remains the smallest analysis and output subject.
Cell intersections and locations are group-bound evidence, not new groups or
independent analysis/scoring subjects; the same whole-group directions apply.
Direction observations refer to actual IFC axis curves. Inferring interior directions from bay boundaries
belongs to a separate user design and is outside current Frame work. Existing `group_frame`
and its 4θ semantics remain historical code, not the new package's approved
algorithm. The designated IFC's 1 Grid / 9 axes were read through the existing
adapter and visualized without changing the source. The [clarification and
readback](project/evidence/group-frame-package-preflight-v1.md#current-business-target--user-clarification-2026-11-18)
records the original readback. The [maintained design note](project/group-grid-alignment-design-note.md)
retains direction and position coordination independently, IFC4 placement semantics,
and the current model's 10 derived bays. The designated-IFC v2 visuals are accepted for the displayed overview/focus scope; broader `.6b` limitations remain. Historical-file cleanup inventory is a
separate chat and does not authorize deleting retained inputs/evidence.

The 2026-11-18 follow-up rejects single-main-axis proximity as complete
direction matching. Main and auxiliary directions stay coupled across all
observed locations; the source stores the main angle/clarity, and its perpendicular
companion is recovered from that same PCA pair, without another PCA. The maintained note records
accepted local rules for established two-U/two-V cells: both sides participate,
cross-cell pieces keep local references, original-axis identity avoids segment
votes, and per-family relative-distance weights combine angular deviations.
Both U/V correspondences and raw gaps remain. The discussed first-release rule uses the
complete Body union and area means of explicit local whole-pair deviations:
weighted main-to-U/V gaps a/b give A=(a,90-b), B=(b,90-a), so local components
are min(a,b) and 90-max(a,b). This openly refines the earlier ban on local
selection, retains both candidates and correspondence changes, and avoids
misreading local U/V relabeling as physical deviation. Complete geometry and
reliable full area coverage are required for whole-group means; otherwise only
covered means and coverage are published. General cell completeness and numerical
integration remain open; universal cross-cell pointwise continuity is not claimed.
Follow-up discussion confirmed area-weighted deviation and separate bay-position
ratios; checklist 2.6 records design discussion complete. Section 11 bounds the
first release to reliable finite-straight two-U/two-V cells, retains raw facts and
coverage states elsewhere, and separates acceptance obligations from unexecuted
numerical/IFC checks. Items 2.5/2.7 and overall direction closure remain open;
item 3 position design can proceed without implementing Frame first.
The user further requires quantities to express relationships only: no invented
thresholds or automatic quality/support/assignment conversion. Section 12 proposes
per-cell original finite-axis distance pairs and their existing ratio, retaining
occupied-area distributions and spatial relations. The user accepted the distinct
purposes of bay shares (distribution among cells) and axis distances (placement
within cells); section 12.4 records this without freezing the numerical/output
details or completing item 3. Position validity is independent of direction validity; equal distances
do not establish centering, and different reference pairs do not share one signed
group average. Checklist item 5 is reframed as dimensional/dimensionless expression;
items 3/5 retain concrete candidates pending contract closure; item 4's near-term
temporary design is confirmed, with implementation and far-future work separate.
Section 12.5 proposes the minimal position readout: complete group/grid overview,
per-cell area shares and spatially bound U/V distance readings. Geometry, validity
and rules retain reconstructible relationships; CDF curves are an optional derived
view rather than a first-release requirement. The user accepted this two-level
view and reiterated the group boundary; numerical/interface details remain open.
Section 12.6 records explicit reconfirmation of the two position observations.
Section 13 was corrected by the user: use the Grid applicable to the whole group's
actual location; one established applicable Grid is the reference, not all model
Grids by default. Genuine cross-grid or simultaneous applicability stays distinct
from unknown reference identity. Unestablished-cell remainder is not automatically
classified as outside versus missing data; explicit finite-reference evidence is
needed for an outside statement. Retain known reasons, with no nearest-axis fallback.
SourceObject containment facts exist, but AuthoredGrid does not directly certify
level applicability. Read-only inspection found no native grid-placement binding;
PackageAnalysisContext selects planes, not Grids. On 2026-11-19 the user accepted
the designated IFC's unique Grid as this analysis's comparison reference. This
supersedes the earlier section 13.1 gate requiring an additional local applicability
declaration: no IfcGridPlacement or per-group binding is required for the geometric
comparison. Record the analysis choice without claiming native placement/ownership.
Section 13.2 retains groups/known facts and skips only readings lacking a reliable
local reference; known zero coverage and reliable partial readings remain distinct.
No runtime per-group selection or general multi-Grid chooser is introduced.
A dedicated near-term checklist records authorization; no Frame producer exists yet.
A separate far-future checklist plans fully automatic multi-Grid applicability,
without human selection or invented thresholds; it does not block the near-term
release. This temporary policy requires later redesign, not an assumption that
Grids must always be far apart. Section 14 proposes retaining
area/share, finite-axis metres/distance ratio and mean angular deviations with
their own validity/coverage, without another score. Its expression details await
contract closure; item 4's near-term design is accepted, with 4.1 recording
implementation authorization rather than implementation completion.
No new extraction or interface change was made in this documentation update.
Sections 15/16 now propose a concrete execution/publication route: geometry areas
are separate from sampling, constant local directional gaps use direct area
weights, and varying gaps use deterministic triangle-centroid quadrature with
midpoint refinement. Only complete-domain rounds yield approximate means; retain
budget, termination and refinement differences without claiming strict error or
convergence. Numerical work limits do not change physical coverage. Publish
independently status-bearing descriptive raw readings for the original group,
with processing off by default and existing dependency/freshness checks; a missing
direction cannot erase valid area/position facts. These remain design candidates,
with no new package, numerical run or completed acceptance.
The 2026-11-19 checklist audit separates business discussion, engineering-contract
closure and execution. All five business topics have been discussed; item 1 and
item 4's near-term design are confirmed. Remaining design work is the executable
source/cell-admission contract and consolidated numerical publication, independent
reading/status and dependency contracts, not unrun tests or another score formula.
Dangling-axis influence follows the candidate cell and provable affected scope,
not only contact with the furniture footprint; isolated contact is recorded
without automatically invalidating a cell. No new implementation follows.
Section 17 now supplies the user-requested temporary cell-admission design:
reconcile the source-declared U/V/W inventory including failed axes, require exact
finite-line/transform provenance, retain atomic faces and every boundary ring,
and assess internal residual axes against the whole candidate cell. Proven
external tails or isolated contact do not invalidate it; unlocated uncertainty
keeps the relevant Grid admission unknown. Area, per-family position and paired
direction have independent prerequisites. Completeness is relative to declared
source facts, not proof that the real building has no unmodelled axes. The adapter
now retains the complete declared U/V/W inventory, read failures, curve extraction
provenance and placement reliability in existing provenance; successful axis_refs
keep their prior meaning. Old snapshots lack these additions, and finite-cell
admission still needs implementation. This is another workaround, not a universal architectural closure
rule. A separate far-future G1–G5 checklist studies automatic reference relations
for open regions/local axes and verifiable topology/source completeness, without
human selection, invented axes or thresholds; it does not block the near-term
release. Section 17 remains a reviewed candidate pending overall design closure.
Section 18 now consolidates sections 14–17 against the existing evidence-package
structure: original-group independent reference/area/U/V-position/direction-coverage/
paired-deviation raw channels, field units and existing statuses, with processing off.
Numerical approximation is method metadata, independent of physical coverage;
actual source/domain/recipe/budget facts enter existing reuse contracts. Whole-group
means require complete G and true c=1; single-axis facts and unknown coverage remain
explicit. Code audit confirms the potential retains `overall_group_axis` in
`source_envelopes`, with angle/strength/status/basis/center but no explicit auxiliary
angle. Frame reuses the same current typed source via `EvidenceChannelReference`;
its companion is (M+90) mod 180, without new strength or PCA. This belongs to the
potential's raw output through source_envelopes, not a separate derived output
channel or the processed port. Frame can directly reuse that complete raw result;
potential activation and another PCA are unnecessary.
The user requested recording this port clarification and continuing. Section 19
now records a complete near-term design draft and independent static review with
no material formula/publication gap. Existing confirmed decisions, whole-contract
user freeze and implementation acceptance remain separate; unchecked discussion
items must not be read as missing designs. Minimal handoff: validate actual inputs/
applicability and adapter provenance, build finite references/local relations, reuse
the raw PCA source and publish through existing package/cache, then targeted and
designated-IFC validation. The current unique Grid is now the confirmed comparison
reference; absent native binding does not block this analysis. Local source/cell
admission and coverage still determine which readings can be published.
No code, new IFC extraction, execution plan freeze or implementation acceptance.
No implementation, actual whole-group score, complete spatial potential claim,
or new IFC acceptance follows from this design progress.
Actual-input audit completed 2026-11-19 (note section 20): unchanged IFC and nine
exact finite straight axes, matching 37-group/95-member PCA sources, authenticated
Body projections and compatible XY were verified. No native Grid binding/declaration
was found; that audit fact remains, but the user-confirmed comparison choice removes
the former blocking premise. Source persistence is now implemented in
`adapters/ifc_bonsai.py:_native_grid_records` (note section 21); two designated-IFC
tests cover declaration/coordinate roundtrip and a real-axis read failure, with
unchanged source hash. Old snapshots are not upgraded; curved-axis and placement-
failure acceptance are not claimed. Next build finite references/local relations,
use that Grid in the real Frame producer, and retain local-source/coverage unknowns.
Frame implementation and designated-IFC v2 visual acceptance are complete for the
recorded scope; broader cases remain open. This choice is
not a universal single-Grid IFC rule.

Section 22 records the implemented finite-reference/local-relation path. GEOS
finite intersections share crossing coordinates; split edges inherit original-axis
IDs and polygonize reuses those labelled nodes. This uses IEEE coordinates, not
Fraction/rational arithmetic. No application-level snapping, extension or geometric
threshold is added; GEOS robust overlay may snap internally on numerical failure.
The IFC runner is `scripts/design/group_level/run_group_grid_alignment_ifc.py`;
v2 user visual acceptance is recorded above; general curved/multi-Grid cases remain open.

## AnalysisContext ancestor and package plane selection — locally verified 2026-11-18

Every evidence-package evaluation/processing entry resolves a nonempty frozen
`PackageAnalysisContext` before package work. Scene `AnalysisContext` owns exactly
one required `analysis_plane`, the default plane for that scene. Each call gets a
per-call snapshot: omission inherits the scene default, while explicit
`package_planes` replaces it and never appends to it. Multiple planes require
both package capability and explicit caller permission; invalid or conflicting
inputs fail before producer, processor, storage, or cache work.

Selection alone does not make a plane a numerical dependency. Packages that ignore
the snapshot preserve output/cache identities and bytes and do not trigger
projection, grid, or model extraction. A plane-using package declares its own
plane identity/revision dependency in package-owned output, contract, parameters,
or an explicit dependency before cache lookup. The migrated free-space,
group-axis, group-distance, output-port, and lifecycle callers forward the same
frozen snapshot through nested calls. The unique complete source-query inference
path remains only for migration compatibility.

The core increment is now integrated into the default workspace. The
[owner acceptance record](project/evidence/analysis-context-ancestor-owner-acceptance-2026-11-18.md)
records 1,028 fresh selected passes, a separate 215-pass root-path smoke,
independent review, exact source/preservation checks, and the repaired strict
original-to-current cache compatibility bridge. The earlier 830-pass/two-skip
delivery evidence remains historical. Existing native settings/catalog helpers
are retained; their connection to the new ancestor path, `.blend` restart and
native lifecycle acceptance remain deferred. Whole-repository green status is
unverified. Local recovery is `codex/analysis-context-ancestor-owner-before`;
no remote push or workspace cleanup was performed.

## Evidence-package development boundary — user clarification 2026-11-17

Use the maintained [structure guide](project/evidence/evidence-package-structure.md)
and [minimal authoring template](superpowers/specs/2026-10-30-evidence-package-minimal-standard.md).
A logical package composes functions/modules; `EvidencePackage` is the shared
publication/processing template, not a required superclass or model/cache/UI
manager. Callers supply facts for a declared scope with necessary context.
`exposed` is the future UI adjustment-panel label, not an override prohibition
or permission boundary; retain valid programmatic overrides and value validation.
Do not add a parallel `hyperparameter` field. Keep semantic outputs distinct from
raw/processed layers. This records development boundaries only; existing opt-in
C APIs, combined APIs and deferred intermediate runtime remain unchanged.

## Owner-root A/B/C integration — verified 2026-11-17

The owner root now contains the accepted A/B/C source through merge
`fae03b2a2a7fb92cc3bea68587af0e65d7c054b8`, preserving the historical owner
`e54867c2`, all four owner-only files and the existing hierarchy/namespace/combined
API behavior. The [integration plan](superpowers/plans/2026-11-17-abc-owner-integration.md)
records independent **84/84 PASS**, root-path **23/23 PASS**, five CLI smoke
checks and **SPEC PASS / QUALITY APPROVED**. The local
`codex/abc-owner-integration-accepted` bookmark names the completed delivery;
this integration has not been pushed.

Actual root executable/configuration bytes and all 30 legacy compatibility hashes
match the tested source. The root NumPy build differs from the old B/C environment;
six targeted numerical checks passed without altering either environment. Historical
A/B/C receipts retain their original scopes. Fresh native Blender/visual acceptance,
B3 and the existing distance visual gates are not claimed by this integration.

## Independent output ports — Plan C locally verified 2026-11-17

C implementation is locally accepted at
`4edfdb504f48f88612375471f5e9bcc68dcc45ae` in
`D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/parameter-cache-c-implementation`,
above accepted B handoff `1085b5be3d7602e8a43935b5596dd656e7ee567c`.
The [C handoff](superpowers/handoffs/2026-11-15-plan-c-complete.md) records the
accepted task revisions, APIs, dependencies, evidence and limits. B's authorized
push is complete. C was also pushed; the remote C tip checked on 2026-11-17 is `3f9e6c45`. Owner-root integration has a separate verification record; cleanup is not part of this delivery.

Tasks 1–6 are complete and accepted; Task 7 is accepted **design only**.
Opt-in semantic APIs separate Euclidean/path and pure-axis/modulation results,
bind processing to selected bytes, and reuse B storage/lifecycle/migration.
Changing route policy or sampling reuses Euclidean raw/processed results;
toggling modulation reuses pure-axis; restoring old parameters restores old
versions. Exact deletion affects true descendants, and mixed native/legacy/
semantic migration preserves refs and bytes without numerical producers.
Historical combined APIs, formulas and original payloads remain compatible.

Final numerical acceptance covers **620 distinct required nodes** as an explicit
**619 original PASS + one corrected-node PASS** union, with 621 testcase
executions across the two runs. Task 5/Task 6/original Task 8 subsets are
70/211/600 PASS. Receipt:
`D:/temp/oa-pytest-c/final-repair-20261117/independent/verified-union.json`.
All 723 frozen paths, 41 fixtures and 23 sealed original evidence files matched;
implementation review is **SPEC PASS / QUALITY APPROVED**. Root rechecked the
723 actual hashes before the explicit three-path completion commit; its tree
matches candidate `c4917bc7340cb7c21276e9a43448b1f62e66cb13` exactly.

Preserve both failed candidates and receipts: Task 5 diagnostic
`85d48527d918aac507f704015005127929963c5a` (54 PASS/eight missing-fixture setup
failures), then `0b1789dbbb923595c8b8a763653cfd63e3f32ca6` (619 PASS/one
over-broad test sentinel failure). The retained fixture was copied byte-for-byte
from B; Shapely path-version and warm-hit graph-admission repairs passed the
fourteen-file run. The final correction changes only the failing test function:
it permits one guarded legacy `output_processor=None` facade call, asserts
empty `OUTPUT_FUNCTION_NOT_CONFIGURED`, and retains every producer/ref/byte
assertion. The original failed run stays failed; the union is not a second full
620-node execution. Final documentation changes require no repeated numerics.

Intermediate runtime remains deferred; no stage backend, automatic decorator
or intermediate test suite was introduced. The ignored task ledger is recovery
history; the accepted handoff and actual code are current feature authority.

## Model-side cache — Plan B locally verified 2026-11-16

Final B implementation: `3b160264c80dbba631fbe90ab02dca48bc348e0d`, descending from
accepted A handoff `488d0d4e439a7c6674d2973f3ddbaa9b34fa2fe8`. The
[accepted B handoff](superpowers/handoffs/2026-11-15-plan-b-accepted.md) records
786/786 required tests (807.82 seconds), 712 unchanged frozen files,
SPEC PASS / QUALITY APPROVED and exact evidence. All four pre-A families survive
P→Q→index rebuild→R with original bytes/keys/refs. Historical adoption, migration
and destination reads make zero producer calls; post-A version fixtures are
calculated before migration as test setup.

Saved model caches/run artifacts now live beside the model; explicit directory
overrides and caller-owned unsaved roots remain supported. Source namespaces
exclude request parameter versions. CacheStore owns immutable publication,
identity locks, authentication domains, catalog recovery, exact deletion and
validated migration; package validators retain numerical admission. Closed run
logs/settings/bound checkpoints copy without overwriting destination profiles;
active runs and scratch remain source-local. Historical compatibility is limited
to the reviewed original/current hashes and unchanged numerical dependencies.

C Task 1 has completed the fresh review of these accepted A/B artifacts; current
C execution is recorded above. B itself does not implement semantic output
splitting or reusable intermediate stages. Accepted B was subsequently pushed by
explicit user authorization. No owner integration, workspace/cache deletion,
live Blender launch or large model geometry recomputation occurred. The accepted
bookmark names the separate handoff commit, whose ID is recorded externally.

## Package parameter implementation — locally verified 2026-11-16

Plan A's final implementation is `92ff7d521415c95d505c2e35eca60781e09b7f96`; the
[accepted handoff](superpowers/handoffs/2026-11-15-plan-a-accepted.md) records
533/533 required tests, 315 unchanged frozen file hashes, independent
SPEC PASS / QUALITY APPROVED and exact evidence. Owner snapshots and raw/
processed origins remain immutable; historical adoption requires independent
current context. Checkpoints now revalidate current route graph/access/
arithmetic/exact geometry before suppressing search and retain rejected bytes.
B must begin from the separate full accepted A handoff ID, preserving all four
pre-A fixture families. B storage migration is now locally verified above; C
output separation is now locally accepted as recorded above.
No push, owner integration, workspace/cache deletion or live model recomputation.


## Parameter/cache planning — user direction 2026-11-15

The user approved the [master design](superpowers/specs/2026-11-15-parameter-owned-sidecar-cache-design.md)
and continuous planning through A, B and C. The user subsequently authorized continuous subagent-driven implementation
through A, B and C with complete acceptance at each gate. Keep package-owned typed parameters, immutable
upstream refs, identity by computation-affecting effective values, and all
default cache/run files beside the model. Copy verified existing caches rather
than recomputing when only the storage locator changes. Preserve authentication,
old payloads/ResultRefs and numerical version checks during explicit adoption.

Follow the [planning delivery record](superpowers/handoffs/2026-11-15-parameter-cache-planning-delivery.md):
A owns snapshots/receipts and a checkpoint safety prerequisite; B owns sidecar,
migration and lifecycle; C begins with a fresh Superpowers/Grill on actually
accepted A/B implementations and may become a repair plan. Intermediate runtime
support remains deferred by default. Root is sole jj writer; preserve owner and
other worklines. Unaccepted experimental implementation drafts are isolated and
must not be treated as the accepted A base. No push, merge or owner integration.
The 2026-11-16 audit adds mandatory node/outcome and byte-freeze evidence,
real-calculation/runner/restart tests and nonvacuous C dependency checks. Use
the handoff's common acceptance/jj runbook: explicit task filesets, full accepted
stage IDs, no Git HEAD scripts or global undo, and preserve failed candidates.

## Package-owned lifecycle — user approval 2026-11-12

The user authorized the discussion chat to write the lifecycle plan and develop
it with Superpowers. Work is isolated from `b8a66a65` in jj workspace/bookmark
`evidence-package-lifecycle` / `codex/evidence-package-lifecycle`; that chat alone
writes its history, retaining the original distance bookmark/workspace.
A complete package owns its entry, algorithms, raw/processed artifacts, cache
policy and storage adapter; the frozen `EvidencePackage` remains the shared
publication/validation/processing template. Compose functions, preserving
adapter layering and all existing formulas/defaults/raw JSON. Separate content
identity from current freshness, preserve original calculation provenance on
restoration reuse, and require a current processing recipe for processed reuse.
The three `run_*_package` entries own reuse/recompute and return separate raw and
processed outputs, current publication `status` and precomputation `cache_status`.
Small feature-owned JSON storage functions serve the pure packages; the
free-space adapter retains authenticated storage and separates legacy publication
identity from normalized content identity. Potential input cache identity and
returned output-target contract identity are separate. Processed v1 persistence
and explicit port/recipe references preserve raw v1 wire bytes. Saved processed
use requires independent current sources/contracts and current recipe context.
The [lifecycle plan](superpowers/plans/2026-11-12-evidence-package-lifecycle.md)
owns tasks and independent acceptance. Implementation is locally verified:
SPEC PASS / QUALITY PASS, 353 combined tests passed with one unchanged hierarchy
test excluded and separately covered by the independent 46-pass retained run.
Accepted local checkpoints and original-workline preservation are recorded there.

## Evidence-package two-port rule — user decision 2026-11-12

The user now authorizes implementing the later symmetric-endpoint reciprocal
trial: `.01+.98*(b-d)/(b-a)*(m+a)/(m+d)`, with complete-scope min/max/median.
Its observed endpoints are .99/.01, not 1/0; scope changes require reprocessing.
Continue the existing workline and [maintained checklist](project/group-distance-decay-development-note.md#对称反比例输出实现与模型测试2026-11-12).
This is an opt-in processed-port experiment, not a raw/cache/default change.
The implementation and actual IFC trial independently pass 173 tests plus all
666 pair/identity/lineage and 312 historical-file checks. SPEC PASS / QUALITY
Approved; actual PNGs checked. The maintained note owns acceptance receipts;
user visual judgment, potential integration and cross-scene calibration remain separate.

Keep input/calculation/raw cache and the required legacy publication callback.
Keep a separate processed port, default `output_processor=None`:
`OUTPUT_FUNCTION_NOT_CONFIGURED` has no channels/value; no implicit identity
or raw fallback. Processor failures and nonfresh sources have distinct empty
errors. Bind processing identity to raw content plus function/version/parameters,
without changing raw identity or JSON v1. No normalization/size/0.6 default is
selected. The explicit pure-distance [trial](project/group-distance-decay-development-note.md#optional-processed-port-pure-distance-trial2026-11-12)
uses the user-confirmed working rule `m/(m+d)`, with one complete-scope median:
zero is an infinite-distance limit, not a forced observed endpoint. Scope changes
may change old pair values. Reuse the existing implementation/artifacts; formula
confirmation is separate from user visual acceptance. Verification is tracked
there, with no potential integration or cross-scene calibration claim.
The later user-requested linear comparison uses `.01+.99*(d_max-d)/(d_max-d_min)`
in a separate explicit processor/run. Preserve reciprocal history/defaults;
the trial note owns its checklist, scope sensitivity and independent acceptance.
See the authoritative [structure](project/evidence/evidence-package-structure.md)
and [execution checklist](superpowers/plans/2026-11-12-evidence-package-optional-processing.md).
The earlier optional-processing/trial workline owns its acceptance and jj history
on `group-distance-decay`; the lifecycle workline above is isolated from it.

## Verified agent workflow — user decision 2026-11-04

For multi-step engineering work, use the project [verified-agent-workflow skill](../skills/verified-agent-workflow/SKILL.md): Spec Kit requirement/plan/task consistency and final gap assessment; Superpowers task implementation; a different agent actually runs acceptance checks; explicit specification/quality review; repairs and re-verification before the designated version writer makes the accepted local jj commit. Reuse existing artifacts and decisions, proceed autonomously within authorized scope, and retain durable evidence for resumption. Every branch/workline and task carries its workspace/base/change/candidate/accepted-commit identity; jj management is foundational throughout, not only at final delivery. Preserve unrelated dirty work and the existing push/merge boundaries below.

Visuals are conditional evidence: generate and show them only when needed to establish correctness that numbers/tests/source checks cannot adequately confirm, such as uncertain real-scene positioning or projection/domain alignment. Each brief records `required / omitted / reuse` and the correctness reason. Cache/serialization/hash checks normally need direct evidence, not pictures; reuse verified geometry views when dependencies are unchanged. Visual delivery does not create a per-step approval gate. Wait only for explicitly requested approval or a genuinely unresolved user interpretation; never infer user acceptance. Keep technical verification, local commits and pending user review distinct.

## Evidence-package saved readback rollout — 2026-11-10 / locally verified candidate

Continue the existing isolated `evidence-package-structure-e86` candidate and
[integration plan](superpowers/plans/2026-11-09-evidence-package-integration-cleanup.md).
Fixed known-v1 envelope/output JSON readers reuse validated types and reject
unknown schemas/structural fields; no arbitrary object loading. Validate saved
output identity and optional `payload_fingerprint`. Empty dependencies stay
out of the computation hash to preserve actual historical publication IDs.
Computation identity excludes reading/status bytes; the full canonical payload
fingerprint, pinned file SHA and freshly compared contract freshness answer
different questions. Never treat an old identity or saved fresh receipt as
value integrity or live currentness.

Channel algorithm/input tracing uses existing provenance, package function and
version scoped by channel, `derived_from`, cache-identity fingerprints and
explicit dependencies. Geometry/trend source channels inherit their envelope
algorithm/schema metadata. The distinct faithful readback consumer selects
complete package/output/target/channel addresses and must consume two different
targets of the same distance channel; the retained replay consumes two distinct
distance targets together. Its explicit graph covers referenced
nodes and actual current/typed-upstream declarations before execution. The
no-graph legacy API remains compatible without a global-cycle guarantee.
Independent `current_source_envelopes` must match `target`, `query`,
`channel_set`, `cache_identity`, `raw_status`, `value`, `support` and `source_ids`
before numeric use; contract package-ID equality is insufficient. Missing
current context yields unavailable; input/query/plane mismatch is rejected.
Outer `source_freshness`/visualization provenance is audit-only and excluded
from this input signature. The P1 repair is implemented and independently
reviewed; the retained replay report records zero errors.
Fresh reads preserve observation/status/scale; stale/unavailable reads have no
observation. The existing potential's independent pure-axis outputs remain
unchanged by unused optional stale dependencies.

Keep camera-plane free-space/distance separate from the retained world-plane
potential/trend/geometry. Per-package saved readback is distinct from
distance-to-potential business integration, which is not implemented. Reuse
retained real IFC artifacts and existing visualizations. Core checkpoint
`51b8c6e7` covers the earlier core subset; this candidate adds the saved-readback
implementation and retained replay evidence. Freshness remains limited to
pinned retained inputs, and live scene currentness was not observed. Root is
sole JJ writer; preserve mainline, original reference
bookmark, unrelated dirty work and the existing free-space bookmark conflict.
No merge or push is authorized.

Potential roundtrip preserves its saved 4,112 outputs and 37 sources. Reexecute
the original pinned producer `envelopes.json` order for exact historical
`per_group` audit ordering; runtime source storage sorts by cache identity and
does not encode producer callback order. No formula/version change is needed.

## Eight-neighbor distance technically accepted — 2026-11-04

The user authorized `.18.8b` in the same `free-space-distance-bridge` workspace,
base `86be9692`, change `ssttwnxz`, initial revision `9a2c4d90`; root remains
sole version writer. V2 adds corner-safe eight-neighbor route edges while
retaining four-neighbor shared-edge accesses, group-union centroids and offsets.
Both orthogonal guard cells are required support and exact domain coverage
remains mandatory. Explicit support-occurrence ranking preserves compositional
predecessor recovery; distinct support determines status. Model/schema are
`group-distance/2` / `group-distance/v2`, with edge support
`eight-neighbor-two-flank-occurrences/1`; historical v1 remains readable.
The actual twin-kernel run completed in fresh `run_v4_eight_neighbor/`, reusing
authenticated v3 input bytes and the same exact free-space ResultRef without
geometry projection or occupancy regeneration. Both graphs have 13,800 nodes,
51,293 edges and 36 source runs; all 666 routes are computed. Selected routes
contain 34,714 nodes/34,048 edges, including 14,983 diagonals and 29,966 guard
occurrences. Replay matches normalized SHA-256
`7c22b7bdde46ee9b01a16fb9e32adbc910cb268f8b400ec9f5fc592a75ed60c9`.
All pair identities, Euclidean readings and centroid audits match v3; 587 hybrid
readings improve and 79 equal. The fixed/max pair falls from 22.235303085205956 m
to 16.981729510513542 m. The complete current candidate preview is v4's
`preview/index.html`, with 666 locators and CSV; v3 remains unchanged and accepted
historical baseline. Independent numerical and native reopen verification pass;
final specification review is PASS and quality is Approved, with no findings.
Technical `.18.8b` is complete; root records the accepted local commit separately.
User visual gates `.18.10` and `.18.C4` remain open.
Continue the existing plan and evidence ledger.

## Directional clearance continuation — 2026-11-04

The bridge workline now carries an owner-approved opt-in design for shortest
routes under directional clearances `L>=0.225 m`, `R>=0.225 m`, and same-position
`L+R>=0.55 m`. It retains the accepted v4 lattice and exact domain coverage,
uses authenticated retained projected physical polygons plus the domain boundary
for first-hit side distances, and expands only the constrained branch to
`(cell,incoming_heading)` states. Segment checks cover the full positive-length
edge; turn checks bind the continuous normal rotation to the next positive move;
there is no zero-cost turn or isotropic erosion. Directional access candidates,
side/turn support refs, uncertainty statuses and limiting L/R/total witnesses
remain in the new versioned output. `clearance_policy=None` keeps v4 behavior
and v1/v2 readers unchanged. The design and execution checklist are in
`superpowers/specs/2026-11-04-group-distance-clearance-design.md` and
`superpowers/plans/2026-11-04-group-distance-clearance-implementation.md`.
Technical verification and same-S3 visual review remain pending until the
implementation candidate is independently checked.

Final review on 2026-11-05 rejected the initial real-run candidate after finding
missing source-access headings and unknown endpoint-only seeds admitted as
observed. The corrected kernel retains all four cardinal access states at every
eligible center, applies the ordinary center value/status gate to source seeds,
and retains the complete turn check for every positive move. Independent fixed
probes and affected tests pass; the corrected real twin run and visual acceptance
remain pending. Preserve the stopped candidate and both review verdicts in
`outputs/design/group_distance_ifc/verification_clearance_20261105/`; the new
freeze is `candidate_frozen_access_fix.json`, kernel SHA-256 `5288bb146a725edf93e0158d10b975936b29be0d548978ed6dd40e1ac540e2bf`.

## Accepted four-neighbor finite-band baseline — 2026-11-04

The `.18.8a` continuation lives in jj workspace `free-space-distance-bridge`
(`D:/PROJECTS/understandOtherPackage/order_analyzer_free_space_distance_bridge`),
base `bb46ac5d`, change `mlkkrmsp`; root is the sole version writer. The current
baseline numeric package is `outputs/design/group_distance_ifc/run_v3_finite_band_result/`.
It consumes exact free-space ResultRef `fe3243c13b3f45daac8744efc46f3962`, digest
`a22de58adc39c241ccb514afd52f2c1b7bbf4819f7ffb93d6a125aac92f4c120`, using the
accepted 1.6 m plane and selected slab datum. Its saved read is explicitly
historical; no new occupancy calculation or live-currentness claim is made.
All 24,442 saved sample values/statuses remain exact. Both graphs have 13,800 nodes,
26,301 edges and 36 source-batched searches. All 37 groups and 666 pairs are
retained; all 666 hybrid distances and routes are computed. The implementer
checked 48,734 selected nodes, 48,068 edges, endpoint offsets, lineage and arithmetic;
same-bundle replay matches normalized digest
`2a09ed17756b9472f31373df686d7c0abec3455901de58bdcc7139f0000a11b7`.
Independent final specification review is PASS and code quality is Approved;
all 12 frozen code/test hashes match. Actual numerical, HTML and portable-Blender
checks pass. Technical `.18.8`/`.18.8a` acceptance is complete for jj change
`mlkkrmsp`; root reports the accepted local commit identity in the delivery message.

The accepted baseline HTML/CSV preview is `run_v3_finite_band_result/preview/`.
Known-empty source lists and support context are shared; full sample authority
remains accessible through exact result/cell locators. HTML includes only the
recorded fields its viewer uses, while complete numerical evidence stays intact.
The older v1 S4 outside-only and v2 whole-height all-unreachable packages below
are historical evidence. They are not current distance inputs. User visual gates
`.18.10` and `.18.C4` remain pending and are the remaining parent `.18` gates.
Continue the existing distance checklist and
[execution ledger](project/evidence/group-distance-ifc-v1.md), without starting a
new metric, potential formula or workflow feature.

## Verified free-space prerequisite execution — 2026-11-04

The user authorized continued development in the existing `free-space-cache` jj
workspace. Apply [verified-agent-workflow](../skills/verified-agent-workflow/SKILL.md)
and its [checklist](superpowers/plans/2026-11-04-free-space-prerequisite-checklist.md).
Independent verification and explicit specification/quality verdicts precede each
accepted local jj commit; root is the sole version writer. Generate visuals only
for unresolved spatial correctness questions and reuse unchanged verified views.
Do not require a picture or human approval at every task transition. Preserve
the main and distance workspaces and the original IFC. Current evidence belongs
in [the delivery ledger](project/evidence/free-space-prerequisite-2026-11-04.md).

Tasks 1–4 are locally accepted in this workline. Native Task 5 exposed repeated
shared-metadata traversal; accepted correction `a19bfc85` preserves complete
wire/sample semantics and strict normalized-data validation. Independent final
affected regression passed 866 tests with one existing skip. New native resource
preflight is accepted. The first actual finite-band result, identical-input
cache hit, independent fresh-process generation sentinel, necessary alignment
view and Task 6 exact-result consumer have passed in their recorded scope.
Changed-grid miss and restored-grid hit now independently pass: exactly two
content keys, restored first lattice/origin and all cell values/statuses equal.
Final whole-scope specification/quality review is PASS with no product gaps;
accepted local delivery commit is `9ff90182` (change `qurnkros`, parent
`a19bfc85`). Tasks 0–6 are complete in this isolated workspace. The original
long job was cancelled and is historical evidence only. The next change only
records acceptance and checklist completion; no push, merge or distance run.
Use [the exact-result reading guide](free_space_result_reading.md) for downstream
identity, native observation, cache-origin and complete sample handling.

In this isolated workspace, recovered camera/request/session/UI files exist.
Historical main-tree absence statements below do not describe this checkout.

## Free-space height and scope clarification — 2026-11-03

The user defines the current planar free-space query as projection of physical
mass above the floor surface and below the selected analysis-plane height.
The plane supplies the upper bound as well as projection coordinates; a section
at that exact height is a separate retained interface, unused for this task.
Projected analysis-domain intersection defines participating objects, including
boundary-touching objects. Object participation and positive-area cell occupancy
are distinct; merely touching an edge does not itself occupy a whole cell.
Floor material remains physical mass: lack of positive overlap above its upper
surface, rather than a class-wide exemption, explains absence from this query.

At the 2026-11-03 audit, the recovered workflow already exposed `ground_to_analysis_plane_band`, mapped
by `_make_analysis_request` to `GeometryQuery("finite_height_band")`, but its
lower bound was hard-coded world Z=0 rather than the selected slab surface.
`plan_projection` clips height bands, `execute_analysis_request` carries their
qualified geometry into `FreeSpaceField`, and `resolve_slab_datum` separately
reads a verified horizontal upper surface. A unified inclusive domain/object
selection handoff was not implemented. Tasks 2 and 3 now independently accept
the verified slab-datum wiring and inclusive participation audit in this
workspace (`e02d899b`, `3faec84f`); the following distance-run comparison remains
historical. The corrected S3 distance run still uses
`whole_height_planar_mass_patch` with no height band and does not implement the
user's clarified query. Earlier support-binding investigation describes existing
behavior only, not the required fix. Eleven existing focused checks passed under
Pixi in 5.55s; no new IFC map, code change, or user visual acceptance is claimed.

## Current domain intent correction — 2026-11-03

The user corrected the selected analysis domain using the attached red outline:
**right furniture hall plus left connecting passage**. The prior narrow S4 selection
and its `group_distance_ifc/run_v1/` 666-hybrid-outside result are historical wrong-
selection evidence. Preserve the P3 execution/confirmation artifacts, but mark that
selection superseded; it is no longer the intended current domain. Worker/reviewer audits identify existing source-wall candidate S3 (207.24092382549588 m²;
37/37 groups intersect), recorded in `domain_correction_inspection/candidate_report.json`
and `s3_candidate_intent_comparison.png`. The original request refused diagonal-wall
A22's `3.4968646007715876 mm²` residual. Under the owner's explicit existing
`aperture_residual_tolerance_m2=1e-5` (10 mm²) request policy, preparation was
provisional with unchanged area and zero-hole shell; fresh confirmation is now accepted/active. A22 retains
`above_area_budget=true`, `significant_residual=false`, `scenario_closed=false`;
the separate 1 mm² opening budget is unchanged. See the
[existing policy](project/evidence/d6-inner-space-residual-tolerance.md).
No default/schema/geometry repair or closure override is introduced. The changed
request has new manifest/result bindings frozen under
`outputs/design/group_distance_ifc/domain_correction_inspection/confirmed_domain_manifest.json`
and `confirmed_domain_result.json`; the accepted/active revision 1 records the
explicit `user-red-outline-s3-20261103` selection action and preserves the old refusal.
`.18.C2–.18.C3` are complete within confirmation/execution scope. The actual
`outputs/design/group_distance_ifc/run_v2_corrected_domain/` has 37 centroids
inside, 666 Euclidean computed and 666 hybrid unreachable/null/zero routes.
The corrected 343-record occupancy retains the slab; all 21,064 interior samples
are occupied and 3,378 grid samples are outside, leaving zero graph nodes/edges.
Combined kernel/delivery checks passed 19 tests before the metadata-only occupancy-count correction; focused post-correction delivery checks passed 6 tests in 17.71s. Independent artifact review verified 12 runner/preview hashes, all 666 locators, the SVG viewer and S3 PNGs. The full preview is `run_v2_corrected_domain/preview/index.html`; user review
`.18.C4/.18.10`, useful real-route validation `.18.8` and parent `.18` remain open. Inferred S3
floor support is not qualified for occupancy exclusion; no slab exclusion or
height-policy change is authorized. The observed unreachable result follows the
unchanged whole-height occupancy policy.
Continue distance checklist `.18.C1–.18.C4` for identification,
freezing, cached rerun and preview/user review. Do not invent a candidate identity
or fabricate geometry from furniture bounds; occupancy policy is not changed by
this domain correction.

## Camera and selected-wall domain prerequisite — 2026-11-02

All analysis domains use an explicitly selected wall enclosure projected onto the selected native camera AnalysisPlane. The approved 10500 IFC now has a confirmed S4 wall domain in the retained 2026-11-02 run artifacts; the confirmed manifest/result binding and pinned source hash were rechecked in the isolated distance workspace. The Spec008 camera/capture/session/UI closure is recovered and hash-recorded in the isolated `order_analyzer_group_distance` workspace, preserving newer group/evidence contracts; native source bytes remain authoritative. Existing B4 support is WORLD SI geometry including holes, reprojected by AnalysisRequest onto the camera plane; do not transform twice. No slab/canvas/furniture-bounds fallback, no new enclosure algorithm, no new IfcSpace requirement. Distance implementation now exists in the isolated workspace, with historical superseded-S4 output of 666 hybrid outside observations and no selected routes; useful route validation and user visual acceptance remain open under `.18`. See the [prerequisite plan](superpowers/plans/2026-11-02-wall-domain-camera-prerequisite.md).

**Owner integration — 2026-11-17:** The cumulative A/B/C source includes the recovered request, camera, live-capture, session, Space-authoring and addon dependency closure. The [integration plan](superpowers/plans/2026-11-17-abc-owner-integration.md) records verification and owner-root promotion separately. Earlier ABSENT/PENDING descriptions refer to the original root deployment; historical native acceptance remains bound to its recorded workspace and bytes. This integration does not claim fresh native Blender acceptance. Native identity, height, shell/holes and recovery requirements below remain binding.

## Spec008 workflow completion — planned boundary

The 2026-10-19 [Spec008 design](../specs/008-analyzer-workflow-completion/plan.md) completes the camera → Space → free-space workflow, with the original root implementation then pending; fresh native acceptance of the integrated source is not claimed. Four user decisions are fixed: explicit traceable authored storey height or manual height, never adjacent elevation subtraction; selected slab's horizontal upper surface; two thin native Plane/Space composition bindings; actual Bonsai drawing-camera creation or existing-camera adoption. Native identity/geometry remain authoritative, unsupported tilt is never flattened, and base elevation/B4 cut/extrusion height are separate. B4 exact shell and holes must reach a native void-capable profile/extrusion after explicit confirmation; seed-only native re-inference and exterior-only polygon helpers do not satisfy the design. Furniture eligibility never deletes physical occupancy.

The original pre-integration root lacked the workflow dependency closure; the cumulative A/B/C source now contains it. Sibling delivery `4b332704` is an inspected integration source, not proof of main-tree availability or a clean snapshot of all current bytes; sibling workflow007 has an unresolved request conflict. The owner integration verifies that recovered closure in a task-owned jj workspace while preserving existing work and version-writer boundaries. Native transaction failure recovery, loaded-byte proof and disposable save/reopen validation remain implementation gates. See the [current architecture map](software-architecture.md#spec008-analyzer-workflow-completion--design--implementation-pending); B3 stays OPEN.

## Spec004 Blender analysis workflow — APPROVED / IMPLEMENTATION IN PROGRESS

[Spec004](../specs/004-blender-analysis-workflow/spec.md) / [plan](../specs/004-blender-analysis-workflow/plan.md) were approved by the user on 2026-10-15 and are **APPROVED / IMPLEMENTATION IN PROGRESS**. They propose a lightweight Blender addon over canonical capture, independent structural B4 context and Pixi analysis/display fragments. Request/plane/live-capture dependencies from Spec003 **were absent from the original root** and are included in the cumulative integration source; existing B4/domain handoff does not satisfy them. T0 requires isolated verification of Git checkpoint `23d24a3` and its approved dependency/import closure while preserving dirty history; missing Spec003 documents remain Git references. Production implementation and acceptance are not claimed here. Existing historical memory below is preserved.

Scope is the unified Analysis workbench, a station toward long-term delivery: one `N → Analysis` panel, independently collapsible Domain and Free-space sections, complete independently usable B4 capabilities plus new free-space. Preserve B4 tolerance/closed-aperture assumptions, outline/holes/area/labels/counts, selection/explicit confirmation, current/attempt/refusal/stale and significant aperture diagnostics in the original service payload. B4 retains its reducer/service and free-space retains AnalysisRequest/Field; future operations join the same UI/service incrementally using existing operation vocabulary and shared capture/identity/confirmed-domain/result access. No new framework/DSL/job-result registry; substitute registry stays substitute selection. Planned read-only metadata list/exact immutable ResultRef open/sample read handles live and restored embedded documents identically, with version/source/domain/plane/query/freshness checks, no stale-as-current or mesh-derived truth, and preserved unknown/conditional/provenance. Headless consumer tests define this seam; no real downstream consumer or future analysis is implemented. B3 OPEN.

This is the durable boundary for the indoor layout evaluation work.

## jj-first Version and Workspace Management

User decision, clarified 2026-10-15: **prefer Jujutsu (`jj`) for all future project version and workspace management**, including delegated work and remote pushes. Git remains an allowed fallback when jj is unavailable or cannot perform the required operation; do not let the tool preference block authorized work.

- Prefer jj for changes/checkpoints, bookmarks, history, integration and recovery. Prefer **`jj workspace`** over Git worktrees or app/skill tools that create managed Git worktrees for isolated or parallel working copies and their lifecycle.
- Use **`jj git push`** for remote pushes when available; Git may remain jj's storage or remote backend. Historical Git commit hashes remain valid references and do not require rewriting history.
- Check the installed jj help before choosing commands. If jj is unavailable or cannot perform the required operation, use the necessary Git command or Git worktree fallback and briefly record the concrete reason. Keep working-copy and history state consistent when switching tools; a fallback within authorized scope does not itself require another permission request.
- Use `jj --ignore-working-copy` for read-only inspection so that inspection does not snapshot unrelated working-copy changes. Preserve existing dirty work and isolate task changes before any authorized checkpoint. Existing version-specialist ownership and push/merge authorization boundaries continue to apply.
- This rule supersedes both older Git-first plans and absolute Git bans. Pixi remains the development environment manager.

## Boundary Rule

SVG is a neutral BIM proxy/base map. SVG does not define the evaluation matrix.

The SVG fixture is only a compact way to provide objective layout records while the BIM/Rhino adapter is not live yet. It may carry geometry, roles, ids, grouping keys, authored affordance geometry, material and surface facts, openings, entries, column axes, and adapter references, but those attributes are input data only.

## Reading Rule

Read this memory first when adding layout abstractions or changing inference/evaluation boundaries.
Then read [`docs/software-architecture.md`](software-architecture.md). It is the canonical project map for operation contracts, substitute selection, layer ownership, implementation placement, and architecture-sensitive verification. Any code or documentation change that crosses a shared analysis boundary must update that map before implementation and keep it consistent with this memory.
Any project work must use the software architecture map to decide what to write, how to write it, and where to place it. If the map is missing a layer or no longer matches code, tests, fixtures, configuration, or exports, inspect those actual artifacts and update the map first. Architecture and implementation changes are maintained together; an older diagram is not evidence that current code follows it.
Read `docs/room_analysis_model_development_standard.md` when adding a model layer or metric.
Read `docs/room_analysis_model_interface.md` only when changing the exported `room_analysis_model` shape.
Read `docs/superpowers/specs/2026-07-22-local-reference-field-research-note.md` before implementing local reference, boundary cue, surface cue, or subject-cue relation features.
The historical July reference is absent in the inspected 2026-12-03 checkout.
For the authorized `.6e` workline, use the available
[R55 design](superpowers/specs/2026-12-02-group-local-trend-adaptation-design.md),
its implementation plan and actual source/test inspection; record this missing
historical prerequisite rather than manufacturing its content.
Use `docs/indoor_layout_evaluation_matrix_task_status.md` as a history ledger only when auditing old decisions; do not load it by default for ordinary feature work.

## Layer Contract

1. `features/scene_loader.py` converts SVG into a Neutral Scene.
2. `features/scene_inference.py` converts the Neutral Scene into inference evidence.
3. `features/scene_evaluator.py` computes Evaluation Matrix rows from the Neutral Scene and inference evidence.

In contract shorthand, the matrix consumes neutral scene plus inference evidence. Input adapters do not define matrix behavior.

## Neutral Scene

Neutral Scene records are objective inputs: source objects, authored functional
geometry, entries, openings, column axes, geometry, materials, surfaces,
metadata, provenance, and uncertainty. Region, path, and boundary records may
also appear as explicitly authored hints or as clearly marked inference output.
Perceptual weights are not Neutral Scene facts. A BIM adapter should produce
this contract without changing matrix definitions.

## BIM Persistence Rule

Bonsai/Blender is the primary authoring, inspection, and visualization center
for the first BIM adapter. IFC is the durable factual source; the Neutral Scene
is the interoperability contract; `order_analyzer` owns description and
inference.

Use native IFC semantics when they exist: `IfcGrid`/`IfcGridAxis` for authored
grids, `IfcGroup` for authored furniture groups, `IfcCovering` for installed
floor coverings, `IfcSurfaceFeature` for authored surface fields, and
`IfcSpatialZone` with explicit geometry for authored affordance zones. Project
property sets use an `OM_` prefix, never the reserved standardized `Pset_`
prefix.

`MassPatch`, `SurfacePatch`, inferred activity regions, paths, boundary
evidence, graphs, fields, and heatmaps are analyzer-derived records. Do not
write them into the factual IFC by default. Compact analysis snapshots may be
exported only through an explicit command with source ids, algorithm version,
schema version, analysis plane, tolerances, and timestamp.

The current Bonsai project is IFC4. IFC4X3-only relationships must be guarded
by schema checks. Read
`docs/superpowers/specs/2026-08-16-ifc-bonsai-object-mapping-research.md` before
implementing or changing the BIM adapter.
The approved pipeline design is
`docs/superpowers/specs/2026-08-16-ifc4-bim-description-pipeline-design.md`.

The pipeline has explicit `ifc`, `blender_geometry`, `hybrid`, and `svg` input
modes. Ordinary Blender meshes enter only through explicit selection or an
explicit IFC/helper link; they are never silently classified as BIM objects.
The acceptance target is a code-generated disposable three-dimensional scene
with required description and room-model JSON artifacts, not the currently open
Blender toy scene.

## Input Priority

User-authored semantic attributes are the primary input. More precisely, user-authored factual attributes drive description: roles, ids, groups,
optional region hints, authored affordance geometry, materials, surfaces,
openings, column axes, and adapter references. Perceptual weights and final
boundary strength are not neutral-scene facts.

bbox, rect-cell, or geometric fallback algorithms are secondary. They may create computational stand-ins only when explicit semantic attributes are missing or insufficient for an operation. These stand-ins exist to make the matrix computable; they must not override user-authored semantic intent.

Production inference must not invent affordance geometry from a furniture kind. An explicitly separated fixture helper may generate affordance geometry for tests, but the saved result then enters through the same authored-input contract as BIM or SVG data.

## Inference / Evidence Layer

Inference / Evidence Layer consumes authored affordance zones and owns their task-specific projections, furniture affordance extents, inferred region candidates, inferred regions, inferred region gap paths, and inferred gap-path graph evidence. Region and path definitions belong here, not in the SVG file.

The planar inference hierarchy is physical plan projection + affordance-zone projection -> furniture affordance extent -> activity region candidate -> inter-region gap path. The physical and affordance sources remain 3D or height-aware facts; their 2D projections are temporary records tied to an explicit analysis plane. A furniture affordance extent is the union envelope of one physical projection plus its own relevant affordance projections. An activity region candidate is a group of furniture affordance extents. An inferred gap path is remaining free space between activity region candidates, evaluated against a configured body or route width rather than guessed from SVG graphics.

The legacy planar shorthand is object footprint -> furniture affordance extent -> activity region candidate -> inter-region gap path. In Neutral Scene v2,
`object footprint` means a derived `MassPatch` plan projection. The required width read from scene settings remains an explicit demand parameter; BIM input
may supply the same value through `AnalysisContext`.

Activity groups are first-class inference evidence between individual furniture extents and activity region candidates. A group affordance extent is a union envelope of member furniture affordance extents. Pairwise overlaps/intersections are relation evidence, not the definition of the group extent.

An authored IFC `IfcGroup` with `ObjectType = furniture_group` is a factual
FurnitureGroup membership declaration. It is created only from the explicit
Rhino `OM.Role = furniture_group` marker on an outer Block container and has
no product geometry of its own. It is distinct from inferred activity groups,
activity regions, paths, trends, and evaluation values. Block Definition User
Text supplies reusable defaults and Block Instance User Text overrides them;
names, layers, proximity, geometry, and ordinary Rhino groups never infer this
relationship.

Spatial networks use one shared evidence schema for different scopes. `region_internal` networks describe relationships inside one activity group, while `inter_region` networks describe gap-path connectivity between activity region candidates.

Boundary semantics are derived evidence from measured geometry, surface facts, openings, permeability observations, and spatial relations. They keep physical continuity, walk permeability, visual permeability, and Gestalt continuity separate and do not collapse them into a boundary weight or grouping strength.

Neutral planar consumers keep physical occupancy distinct from channel-specific
blocking. `physical_occupancy` contains source records with factual mass geometry
regardless of furniture, wall, partition, railing, or unknown product role. The
selected analysis-domain support geometry and conceptual path, region, entry,
opening, surface, and grid records are excluded from occupancy. `walk_blockers`
and `visibility_blockers` remain height-band/channel observations, while the
legacy `physical_blockers` field retains its boundary-only compatibility
meaning.

Physical volume contributes to interior occupancy and downstream free-space
analysis independently of furniture eligibility. This includes counters, plants,
and other non-furniture sources. A qualified, source-bound substitute may stand
for represented originals once; their raw facts remain, but their mass and
uncertainty must not be counted again. Missing or failed substitute geometry
keeps the affected source unknown, never known free. Excluding a source from
furniture, group, trend, orientation, or affordance analysis does not remove its
physical obstacle. Selected-domain boundary members follow the separate exact
membership exclusion rule below.

The shared operation registry is `scripts/design/group_level/trend_substitute_registry.json`,
loaded by `features/substitute_contract.py`. `resolve_source_representation` in
`features/analysis_substitute_discovery.py` executes its consumer, input,
representation, fallback, and exact coverage policies. `free_space` consumes
`physical_occupancy`; the trend compatibility wrapper uses the same resolver.
`_resolved_physical_occupancy` in `features/neutral_scene_views.py` accounts for
original sources independently of projection success and selects each approved
`MassPatch` once. `GeneratedProxy` describes provenance, not a new geometry kind.
The default shared query is whole-height planar projection. The B3 shared
enrollment route is now implemented for an explicit world-XY query at `z=1.6 m`
through `physical_occupancy_section`, `features/section_views.py`, and the
isolated `run_b3_shared_occupancy_enrollment.py` runner. It uses the same
physical `MassPatch` representative as the default query; a second query-specific
binding for the same consumer is ambiguous and must be rejected. Missing required
geometry prevents dependent free-space scores/topology from being certified,
while known occupied evidence remains. Arbitrary tilted planes, general
height-bands, live adapter promotion, complete occupancy, and complete clearance
remain open. See the current software architecture and
`docs/project/b3-shared-occupancy-enrollment-plan.md` for implementation scope,
validation, and remaining limits.

For a selected analysis domain, `provenance.boundary_member_source_ids` may
declare exact component membership. A token must uniquely identify one
`SourceObject.id` or `SourceObject.source_id`; unmatched, duplicated, or ambiguous
tokens exclude nothing and remain diagnostic. Occupancy inventory uses raw
source identities, so missing projected geometry does not erase an exact boundary
membership. Projected channel consumers still retain an `unprojected` diagnostic
when they have no record for that member. Qualified B2
semantic contour contribution refs may populate this provenance for the one
selected inferred scope. `SourceOpening.host_refs`, source class, name, geometry
overlap, and proximity never establish membership. Resolved members remain in
raw source, uncertainty, and channel evidence, but are omitted from interior
physical occupancy and interior blocker selections. This scope rule does not
assert physical absence, walking permeability, optical transparency, or
complete channel availability. Legacy `physical_blockers` keeps its existing
compatibility meaning.
Doors, windows, and similar infill confirmed as selected-domain boundary
members count as the closed analysis boundary for interior occupancy and
uncertainty selection; the component class never supplies that confirmation.
Serialized field consumers may use the same exact-identity resolver with a
scope- and source-bound human membership declaration, preserving original
source records and qualification errors.

Subject-interface relation scope is explicit in `AnalysisContext`.
`subject_interface_max_distance` defines the production query range;
`subject_interface_all_pairs` is an explicit validation mode. Member-owned
interfaces are outside the relation universe rather than being reported as
range-excluded `not_evaluated` pairs.

An analysis canvas or source-file extent is never a substitute for an analysis
domain. When the Neutral Scene lacks an explicit analysis domain, negative
space and all dependent topology graphs are `not_available`; adapters must not
serialize them as computed zero-node graphs. This unavailable status propagates
through evidence geometry and route-topology handoffs.

Column-grid field evidence is an additive continuous layer over the explicit axis/branch/bay scaffold. It summarizes local support, clarity, and strength at deterministic region probes, and it must not replace bay-based local profiles or force orthogonal snapping.

Current axis-only group-potential architecture (2026-10-29): the independent
`group-axis-potential` package consumes only each furniture group's
`overall_group_axis`, applies the reviewed clarity-weighted doubled-angle
operator, and emits additive direction, coherence, resultant-strength,
coverage, and exclusion diagnostics while preserving the trend envelopes.
`layout_axis` and member channels remain audit/source data. The user-confirmed
pairwise axis-similarity and clarity-compatibility channels are active additive
outputs of the same package. The retained full-scope IFC replay covers 37
groups, 666 unordered pairs, and 2,664 pair-channel outputs; it does not create
a combined score or use pair readings as extra votes in the global resultant.
Keep the compact group evidence index current as the lookup entry; the
implementation plan is the live checklist and the potential/trend note owns
detailed rationale. See
[`docs/software-architecture.md`](software-architecture.md),
[`project/group-evidence-design-index.md`](project/group-evidence-design-index.md),
and the verified replay record under
`outputs/design/group_axis_potential_ifc/run_20261029T010230Z/`.

The shared minimum evidence-package standard is recorded in
[`docs/superpowers/specs/2026-10-30-evidence-package-minimal-standard.md`](superpowers/specs/2026-10-30-evidence-package-minimal-standard.md).
It reuses `FieldResultEnvelope`, `EvidencePackage`, `EvidencePackageOutput`,
and the package freshness/status protocol. A package must declare its producer,
function identity, source channels, deterministic target set,
query/scope/plane, dependency fingerprints, output semantics, normalization,
visualization manifest, and invalidation behavior. The shared core checks
structure and lineage; package formulas remain local.

User confirmation (2026-11-01): keep packages cohesive, without requiring another
evidence package to be enabled or adding a measurement layer. Reuse the existing
source-envelope input; retain pure-axis/source channels and append conditioned
or joint results without extra votes. Real dependency changes still require
freshness checks. The potential package now has a default-off experimental
`distance_modulated_axis_support` channel that consumes the distance package's
processed proximity port through an explicit typed dependency; its production
formula remains undecided. Group distance remains a separate reusable
calculation and evidence package. Its `.17` design/readiness was accepted by the owner on 2026-11-03 after a
guarded nonspatial NetworkX 3.6.1 tie/lineage probe and confirmed S4/source audit.
The kernel, same-view adapter, full-pair runner and output-only preview now exist
in the isolated workspace. The historical superseded-S4 `group_distance_ifc/run_v1/` records all
37 groups and 666 pairs: Euclidean computed for every pair, hybrid `outside` for
every pair. All group unions lie outside S4; 5651 in-domain cells are established
occupied by IfcSlab `ifc-object:2mbfCNlr9T48ZweNBN3dyn`, 36 cells are outside,
and free/unknown graph nodes/edges/searches/routes are zero. Full artifact pair/hash
reconciliation is recorded, but useful real-route validity and user visual acceptance
remain open. Never invent an occupancy exclusion or enlarge the confirmed domain to
produce a route. See [IFC execution evidence](project/evidence/group-distance-ifc-v1.md).
See the [frozen spec](superpowers/specs/2026-11-02-group-distance-module-design.md)
and [implementation plan](superpowers/plans/2026-11-03-group-distance-module-implementation.md)
and the live checklist. Hierarchy spec .14 is frozen and plan .15 is written. `.16.1-.16.3`
are implemented and retained-replay validated; owner accepted `.16.4` and
overall `.16` on 2026-11-01 within the frozen axis-only scope.
See the minimum standard for the bounded decision.

The source-axis `g→k` field view is implemented and replay-validated from
retained IFC-derived envelopes at
`outputs/design/group_axis_potential_ifc_replay/run_20261031T142448Z/`.
Every usable actual whole-group
axis provides a reference view; all qualified scope groups remain rows of
`S(g,k)=c_g*cos²(theta_g-theta_k)`, modulo 180°. No fixed region/K, threshold,
winner or true-cluster claim; this projection preserves complete E and is not
general M. Reuse existing envelopes/output/freshness and unchanged evaluate
signature, not a proposal framework. Separate stable scene/anchor/query-plane/
recipe identity from canonical content/version fingerprints for edit/undo reuse.
Retain source and pair channels, provenance and shared-source dependencies;
anchor clarity stays separate. Self cells remain computable but are excluded
from non-self profile; extent stays unspecified. A read-only support-weighted
soft-view direction includes and identifies self, reports anchor_only/coverage/
zero/cancellation, never multiplies clarity twice or updates the reference.
The replay contains 37 usable axes and 1,369 cells, with package freshness
`fresh`. Owner/user result review .12.6 closed on 2026-10-31: after the real
matrix and representative IFC plans, the user replied “不错，我理解了” and
the owner accepted the current overlapping reference-support views. See the
[visual review record](project/evidence/group-axis-source-axis-visual-preview-v1.md).
This does not approve hierarchy, reality calibration or browser interaction.
Unobserved invalid/no-anchor/zero-support states are covered only by focused
structural or mathematical checks and are not claimed as pinned-IFC facts.
See [`2026-10-30-group-axis-potential-field-identity-and-generation-protocol.md`](superpowers/specs/2026-10-30-group-axis-potential-field-identity-and-generation-protocol.md).
At the time of this axis-only record, Geometry, Frame, Form+Scale, and arrangement
work remained deferred. The later Grid/Frame slice `.6b.3` is now complete for
its recorded scope; Form+Scale and arrangement remain deferred, while broader
Frame cases stay open. Hierarchy spec .14 and plan .15 are complete as documentation gates; `.16.1-.16.3` are
implemented and replay-validated. Owner accepted `.16.4`, all Task 4 subitems
and parent `.16` after final independent audit, within the frozen axis-only
scope. Later Frame work still requires owner direction.

### Group-field hierarchy decision — .16 complete / retained replay and offline owner accepted

The owner-reviewed frozen spec
[`2026-11-01-group-axis-field-hierarchy-design.md`](superpowers/specs/2026-11-01-group-axis-field-hierarchy-design.md)
defines one circular angular-arc recipe over actual source-axis classes with
`beta<90°`. Every leaf and scope row remains durable; families retain all
leaves, use `J_F(g)=max S(g,k)` once, compare residual against `P\F`, and report
scale persistence only as scale persistence. No fixed K, winner, hard
membership, formal promotion, compression, or parent-as-new-anchor is allowed.

The implementation plan is
[`2026-11-01-group-axis-field-hierarchy-implementation.md`](superpowers/plans/2026-11-01-group-axis-field-hierarchy-implementation.md).
The ordinary helper `features/group_field_hierarchy.py`, namespace-bound
additive factory mode, retained runner and indexed same-plane output preview
are implemented. The shared core, evaluate signature and room model are
unchanged. The runner compares the stored contract as a write-time receipt;
independent subset/full contract tests cover stale/fresh comparisons, not live
editing or recomputation.

Current replay `outputs/design/group_axis_field_hierarchy_ifc/replay_v2/` preserves
37 leaves/1,369 leaf cells/4,112 legacy outputs and records 703 families/26,011
family cells/1,332 residual edges/668 exact event pairs. The total is 34,268
outputs and indexed targets. Source SHA-256 is
`1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`, project
GlobalId `2uGd6yom9GZe5$z7LfbGW0`, plane `ifc-world-plan`; 51 retained input
hashes are recorded. Status is `fresh`, `recompute_required=false`. Current
preview `outputs/design/group_axis_field_hierarchy_preview/run_20261101T101331Z/`
has 17 matching artifact hashes, 14 matching input hashes and complete indexes;
107 retained files are unchanged. Independent audit covered 314,167 actual
source references/1,332 residual summaries; retained `S`/`J`/topology equal v1.
See the [evidence record](project/evidence/group-axis-field-hierarchy-v1.md) for
final 8-helper/1-targeted/3-renderer test results and historical 52/4 runs.

V2 repairs no-axis/zero-mass unavailable states, canonical modulo endpoints,
valid descriptor admission, anchor contribution mass/fraction and positive-
contributor `anchor_only`, profile leaf-cell coverage/status counts, residual
known mass/mean, and actual original cell target refs. Browser rational pairs
are exact decimal strings; original machine integer pairs remain intact. V1
and its old preview remain historical evidence of the earlier failures.

The owner inspected final report/status/metadata/code/test changes and three
offline PNGs. H204's two anchors do not remove any of 37 support rows; H159/H174
are overlapping incomparable tops (27 shared refs; G06 0.227040/0.592176).
H174's `[89.9999974008°,90°)` lifespan is not robustness. The shared geometry,
0..1 scale and orange anchors were accepted. Local HTML was blocked by browser
file-URL policy; no workaround or browser acceptance occurred.

An actual singleton subset was tested, but the original 37-group full scene
did not observe singleton, missing/invalid axes, zero clarity/mass,
cancellation, exact event ties or other planes. `<90°` is a direction band; separated parallel
organizations remain indistinguishable, and `n_eff` is not independent sample
size. Live UI/browser interaction, metadata counters, real rotation/undo,
real-world cluster validity and cross-package fusion are outside this verified
slice. Final independent audit had no blockers; `.16.4` and overall `.16` are
complete under owner GO, not user-reviewed or real-world validity acceptance.
Frame/geometry/fusion work is not started. The 2026-10-31 decision note remains
historical and superseded.

## BIM Preview And Handoff Rule

The Blender preview is an output-only inspection surface. It consumes a
serialized preview manifest produced from Neutral Scene source geometry and
inference evidence; it does not define regions, paths, trends, boundaries,
grids, weights, or scores. Source meshes use their authored triangle topology,
while derived overlays use separate tagged objects in `OM_AnalysisPreview`.
Repeated generation may remove only objects and materials carrying the preview
tag. Missing runtime Blender execution must remain an explicit verification
limitation rather than being inferred from a successful Python manifest build.

## Region Trend Frame Rule

Terminal furniture and furniture-group direction is derived from final
world-space `Analysis` `MassPatch` plan geometry in the analysis coordinate
system. Member terminal frames are recomputed from that geometry for group
trend and coherence; authored local orientation, placement rotation, block
axes, and transform history remain provenance-only audit fields and must not
affect trend, strength, clarity, coherence, or column-grid alignment. When
terminal geometry is unavailable, the adapter exposes an explicit uncertainty
or documented geometry fallback rather than fabricating a historical direction.

### Single-Furniture Frame Rule

Single-furniture orientation is a description-layer fact, separate from group
or region trend. Compute it from the furniture's authored or imported
`Analysis` `MassPatch` plan projection; use `Body` only as an audit comparison.
Use area-weighted 2D PCA over the MassPatch triangles so tessellation density
does not become a hidden weight. Report a primary axis, its orthogonal
secondary axis, both extents, eigenvalues, and the continuous orientation
strength `(lambda_primary - lambda_secondary) / (lambda_primary +
lambda_secondary)`. A square or circular proxy may retain a deterministic
angle for rendering, but its near-zero strength states that the direction is
not informative. Furniture count, group membership, affordance, and region
membership must not affect this single-object strength.

Region trend is a two-axis frame inferred from activity-group frame evidence. The raw activity-group/frame angle remains auditable as `axis-original-angle` when a later correction is applied.

Trend ground truth is member furniture frame consensus when directional member evidence exists. Shape geometry is separate: PCA, hulls, bbox envelopes, and affordance extents describe region shape, occupancy, and path spacing, but they should not override trend direction. A single directional furniture item can therefore have strong trend strength; evidence support should be audited separately from concentration.

Near-orthogonal visual noise should not be corrected by a hard small-angle threshold. The accepted rule is explainability-first: compare the current region frame with its nearest 0/90-equivalent frame, and correct only when the orthogonal frame Pareto-dominates the current frame. That means the orthogonal frame must keep the projection envelope no larger, explain member furniture frames at least as well, have some member-frame support, and improve at least one of area or member alignment.

This correction applies only to the region trend/frame metadata. It must not reintroduce broad region-shape candidate selection or rewrite the SVG/BIM proxy geometry. Real oblique organization, such as the oblique north tables or west lounge samples, should remain oblique when the orthogonal frame explains the members or envelope worse.

After the final region trend angle is selected, `axis-primary-extent` and `axis-secondary-extent` must be recomputed in that same final frame. Do not carry PCA extents across angle normalization or correction, because overlays and downstream audits draw lengths from these metadata fields.

## Evaluation Matrix

The current matrix organizes and audits objective description evidence. A later perception-calibrated model may select, combine, and weight those descriptions. Neither layer should depend on SVG-specific rendering, SVG element names, or hand-authored SVG overlay conventions.

## Practical Test

If a behavior still works when the scene is a plain Python dict with `Rect` geometry and no SVG parser involved, it belongs to the inference or matrix layer. If it requires `data-*` parsing or XML traversal, it belongs to the input adapter layer.

## Code Comment Rule

This is mandatory for every new or modified project-owned code path. Every
function must have an English-first docstring. Important computation or functional
blocks must have English-first comments that explain why the step exists, especially
inference, scoring, geometry conversion, graph construction, serialization,
and adapter handoff logic. Comments must clarify intent rather than restate
obvious assignments. Short Chinese annotations may be added where they improve
communication with project stakeholders, but they supplement rather than replace
the English documentation.

All new or modified project-owned code should follow this rule.
Every function should have a docstring.
Important computation steps should have comments that explain why they exist.

Before each checkpoint, audit the touched project-owned files for this rule and
repair omissions before declaring the checkpoint ready.
Vendored OCTA toolbox code is exempt unless it is edited.

## Unified Field kernel — US1/US2/US3 implemented; FreeSpaceField instance implemented

### IMPLEMENTED — Spec002 offline inspection output

Spec002 implements an output-only HTML/SVG inspection layer for the frozen
whole-height `FreeSpaceField` handoff. The implemented route is:

```text
authenticated frozen package
  -> runner-local whole-height NeutralSceneV2
  -> analysis_scene_view
  -> existing FreeSpaceField
  -> build_field_layer_manifest
  -> self-contained HTML/SVG inspection
```

This implemented layer does not create a second semantic field, alter the Field core,
rebuild a direct-preview resolver, or promote into the evaluator, room model,
B3 loader, clearance, or connectivity. It must preserve explicit world-XY
metres, frozen source-origin metadata, the effective shared-view offset, exact domain holes, upstream boundary identity,
and per-proxy provenance. The five locked unresolved ids retain canonical
`missing_geometry` uncertainty before shared-view promotion; captured
references/arrays are audit-only where qualified geometry refs are absent.
Historical `z=1.6 m` samples remain section evidence only and are not reused as
whole-height values. Serialization may deduplicate repeated global provenance
only if each original cell record remains exactly recoverable.

US1 now implements one global `Field` concept with shallow capabilities in
`features/field_core.py`: `Field`, `FieldQuery`, `FieldSample`, and the
six-state status vocabulary are production code with immutable query/sample
metadata and exact scalar/batch lookup. US2 now implements
`features/space_field_adapter.py:B3AdapterView` and
`features/space_field_visualization.py:build_field_layer_manifest` as
read-only seams over validated B3 data. The B3 loader, free-space bundle, and
live evaluator promotion remain unchanged or planned; the Spec002 runner owns
its output-only SVG/HTML renderer.
Spatial occupancy, distance, demand, influence, and object-to-candidate-group
evidence share domain/frame/query/provenance semantics but remain distinct
channels. Exact lookup and batch lookup are required; interpolation is
optional. A missing domain is `not_available`, a valid query outside an
available domain is `outside`, incomplete evidence is `unknown`, and a limited
accepted-substitute whole-height result is `conditional`; every conditional
sample must include a non-empty explanation of its representation limitation.
None may be silently
converted to known free or whole-height truth. See
`specs/001-field-kernel-free-space/owner-decision.md` and the implementation
section in `docs/software-architecture.md`.

The concrete `FreeSpaceField` instance in
`features/free_space_field.py` is an exact-cell, two-dimensional
physical-occupancy field over already resolved `analysis_scene_view` plan
components. It composes the shared `Field` core and existing geometry helper;
it does not rescan sources, call the resolver, introduce a runtime
`FieldBundle`, or alter boundary exclusion. It supports only the frozen
whole-height handoff; section/height-band/tilted-plane/demand requests remain
`not_available`. It does not change `evaluate_scene`, room-model output, B3
live promotion, clearance, connectivity, or decay semantics. Final precision
independent review is complete for this slice, with the final focused and
combined evidence recorded as 67 and 141 passed. B3/live promotion and
constitution ratification remain open.

The shared field output boundary is the immutable
`FieldResultEnvelope` (`field-result-envelope/v1`). It carries the canonical
target and query, raw result status, normalized channel set, frozen channel
records, support, projection metadata, provenance, explanation, and cache
identity. Cache identity is computed at the complete target/query/channel and
input/source/recipe/algorithm/schema boundary; a `FieldSample` or rendered
manifest is only a projection and never defines cache validity. Raw status and
unavailable channel records remain auditable even when no scalar value can be
projected.

`FieldSample` is the validated scalar projection used by existing field
consumers. `field-layer-manifest/v1` is the visualization projection. Its
adapter preserves raw status, channel set, channel records, provenance, and
mapping explanation; when the envelope cannot produce a valid sample it uses
the conservative `unknown` status and `unknown` visual state. This retains the
existing free-space compatibility semantics and does not reinterpret partial,
unavailable, invalid, outside, or ambiguous evidence as known free space.

The shared core provides `EvidencePackage` as the execution template for
package-owned derived outputs and `EvidencePackageOutput` as the validated
runtime result. A package supplies a required callable and version; the
template runs it against immutable source envelopes and validates additive
output channels, status/scale metadata, lineage, and preservation of every
source envelope and channel. Algorithm tracing uses channel method/algorithm/
schema provenance when declared, otherwise package function/version scoped to
the channel; actual inputs use lineage, source cache identities and explicit
dependencies. Each channel retains its observation, scale and status.
The outer package contract/status/manifest carries target/query/scope,
freshness/recompute state and published views; these are not fields on
`EvidencePackageOutput`. Direct construction remains possible, so the template
is not a global restriction on callers.

Cross-package readback uses explicit package/output/target/channel references.
The raw reader checks identity only. The resolver gates a caller-supplied
freshness value; freshness calculation belongs to the package-status layer or
caller. Stale/unavailable channels expose no usable observation, and outputs
derived from them must use `observation=None` even when marked partial. The
published result keeps compact references. The saved-readback rollout adds
fixed-v1 envelope/output JSON readers with saved identity and optional content
fingerprint checks; legacy publications remain readable with artifact SHA and
fresh current-contract comparison.
Direct self-dependencies are rejected. `EvidencePackage.evaluate()` checks
indirect cycles before its callback only when the caller provides an explicit
graph covering all nodes and matching current/available typed-upstream
declarations; the no-graph legacy call makes no complete-graph guarantee.
No registry or scheduler supplies that graph automatically.
Cross-package fusion still requires reviewed semantic-scale compatibility and
must retain every package contribution.

For the furniture-group evidence work, keep the compact decision index at
[`project/group-evidence-design-index.md`](project/group-evidence-design-index.md).
Every new group-evidence design decision must be recorded there before its
implementation is treated as settled. Each entry stays concise and points to
the owning code, test, or design record; the implementation plan remains the
checklist and the potential/trend note remains the detailed rationale.

This implementation slice has no group candidate inference, group candidate
selector, scalar aggregation, score or weight calculation, or job/result
registry. Object-to-candidate-group evidence and later scalar aggregation
remain future/design-only work and must not be described as implemented by the
field envelope.

The first geometry relation package is implemented in
`features/group_geometry_relation_field.py`. It adapts the existing
IFC-derived authored-group member-pair observations into descriptive
`FieldResultEnvelope` records. The package does not infer group membership,
support, potential, strength, or a winner. The 2026-10-27 delivery maps every
one of the 666 group-pair envelopes to pair JSON/SVG with an overview and
source/plane/unit manifest; all 667 SVG files parsed and representative PNG
views were visually reviewed. The corrected contract test passed on the
retained real IFC scene/description, not an independent geometry extraction.
Overlap, shared-member and missing/invalid/partial branches are not covered
by this source. The user accepted the geometry-field sample review on
2026-10-27 ("合理"); next clarify evidence use and rules before stage-2
comparisons. Complete candidate-by-unit attribution, strength and further
evidence packages remain pending. See the [package record](project/evidence/geometry-relation-field-package-v1.md#current-verification-and-limits).
`describe_group_relations`
reuses the unshifted geometry projections from its single `analysis_scene_view`
call to avoid projecting those meshes twice; this invocation-local cache is a
temporary performance workaround, not a shared cache contract.

The second diagnostic package is `features/group_trend_alignment_field.py`.
Its current public group-target channels are `overall_group_axis` and
`layout_axis`. The lower-level `member_frame` and `member_axis` descriptors
remain available as suppressed audit data so the single-furniture layer can be
restored without deleting history. The former four-channel IFC run remains a
historical v1 artifact; the current runner uses the v2 schema. The package
does not compose potential or strength and does not mutate group membership.

The user's 2026-10-27 plane decision is temporary world-XY supplied by
`scene.context.analysis_plane`. Group queries must match that plane and
diagnostic drawing must consume the same plane-local polygons. Do not encode
world-XY as an evidence rule or treat this as camera-plane integration.

The geometry and trend package runners also emit the shared read-only
`field-evidence-package-status/v1` payload beside their contracts. This is a
UI-facing handoff only; the future UI consumes `recompute_required`, `reasons`,
and `affected_targets` without deriving freshness from rendered views.
The runner-written status compares a new contract with itself as a write-time
receipt. Later consumers must compare the stored contract with a newly built
current contract. Artifact validation checks every declared path for non-empty
readable bytes; it does not validate content or checksums.
Automatic recomputation, cache storage/eviction, and automatically maintained
target-level dependency graphs are outside this boundary; the core only
validates a complete caller-supplied package graph when one is provided.

## 2026-11-20 场景级 Grid 关系设计收口

本轮对 Grid 的空间级扩展完成建筑学文献、空间统计候选、grill 和实现范围审查。完整 furniture group 仍是最小观测单位；新增目标是保存整个组集合相对真实有限 Grid 的 raw relation，而不是把交叠碎片当新组。当前认可的第一步是 `layout_scene` 级关系对象和两张场景图：position 图同时显示完整 Body、bay shares、具名局部位置和组间位移；direction 图继续沿用原 PCA/paired-direction 语义。

没有冻结新的生产 0–1 位置标量。fixed-coupling anchored GW-style 公式保留为研究候选，因同一大开间内远距组的 cell-share collapse、当前 cell 缺少源定义 reference point、组数相关的 anchor 稀释、scene-specific normalization 及缺少独立 placement domain 而被阻止。未来若需“依据开间/独立性”效应，必须先认证独立有限空间域和联合刚体平移 null；不能使用 `1-p`，不能把当前含家具 free-space 当独立基线，不能把 scene 值复制到组级。

本设计边界、候选研究和验收矩阵维护在 `docs/project/group-grid-spatial-association-design.md` 与其 evidence 子目录；当前生产代码和旧 B/D 产物保持不变，直至下一轮明确授权实现 raw scene relation slice。

最终 grill 补充：场景 relation 的 pair edge 必须保留端点质心、分析平面中的 `delta_xy` 和欧氏距离；只复用距离标量会丢失组间方向与整体布局顺序。结构性 raw 关系可将 `domain_binding` 标为 `absent` 并明确 `structural_descriptive`，但任何 placement/opportunity 数值估计都必须另有认证的独立有限域、reference/null 与 estimand。实现计划见 `superpowers/plans/2026-11-20-grid-scene-relation-final-plan.md`。
