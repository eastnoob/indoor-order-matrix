# Group Form + Scale Implementation Plan

## Current v7 / algorithm v3 real replay — 2026-12-01

Authorized by owner chat `01a17389-9f50-7700-a8d7-c2e0ad7b3d09`; this is execution of the accepted two-metric design. Workspace: `D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/form-scale-label-priority-20261130`. Root is the sole version writer. Main is read-only; integration, push and workspace cleanup belong to owner.

- [x] Authenticate all 12 handed-off source files and the sole designated IFC (408618044 bytes; SHA-256 `1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`). Authenticate saved plan geometry (`6f6654684aec28767d1015748e56c689a9deb7a2894cffee73f486fc5d88c676`).
- [x] Save accepted bytes before new work: change `zulyruornqsosukrvqsrnzmyvptxuuqy`, commit `5f375cb5a0ca1b75f9e76769dbdb29f17b1a9edc`, bookmark `codex/form-scale-v3-accepted-baseline`; parent `2719bf7add059e1faa0aae28fad173ebd58d10da`. Only the 12 handoff files are included.
- [x] Read the actual IFC afresh with explicit output v7 / algorithm `category-jaccard-and-matched-member-similarity/v3`, full numeric request and exhaustive verification. Check cold/warm receipts, 37 groups / 95 members / 666 pairs / 4386 rows, scores, bounds, coverage and assignment ambiguity. Actual run exit 0; warm has zero kernel calls and identical payload. 652 unique / 14 ambiguous assignments are preserved.
- [x] Generate the accepted complete-plan two main PNG/SVG maps, interactive page and existing matrices from new results; fixed 0–1 scales. Inspect static images and G01/G07/G28 readings; record browser verification separately. Root viewed both main PNGs, G07 category and G28 paired PNGs. Browser file access was policy-blocked; interaction remains unverified.
- [x] Obtain independent actual artifact/cache/value verification and SPEC / QUALITY verdicts. Independent no-reuse replay checks 1332 complete scalar evidence records and 4386 relations exactly; independent assignment enumeration checks all 666 pairs. Static audit checks 216 readings and matrix/reader 1332 each. SPEC PASS / QUALITY PASS for this increment; [evidence and final frozen handoff](../../project/evidence/group-form-scale-implementation-v1.md#v7-algorithm-v3-real-replay-20261201).
- [x] Owner-only integration and affected main regression: source history is retained in main; original 14-module command passes 343 tests in main. [Owner acceptance checklist](../../project/evidence/group-form-scale-owner-acceptance-2026-12-01.md) owns independent final review and local checkpoint identities.
- [x] User accepts the current output v7 / algorithm v3 two-main-metric static plan maps on 2026-12-01 after viewing both published results; exact image hashes and the acceptance scope are recorded in the owner checklist.
- [ ] Browser interaction, broader real furniture/variant calibration and whole `.6c` acceptance remain open.

Visual: required for the new result colors/readings on the already accepted original plan; geometry/layout are reused. Numerical/cache checks use direct evidence. Old user-accepted images remain historical interface v7 / algorithm v1. The user separately accepted the current v7 / algorithm v3 static maps on 2026-12-01; browser interaction and physical calibration remain open.

Ruling: jj snapshot traversal encountered access-denied old `.pytest-tmp-*` scratch directories. Add a local pytest scratch ignore pattern, without deleting or altering those directories. The operational ignore change is outside the accepted 12-file baseline and will be identified in the final delivery. Shared commit-object writes require sandbox escalation; candidate working files remain isolated. No Git fallback, main working-file change or shared-master movement is used.

Ruling: reuse the existing plan/evidence ledger and native jj workspace rather than the skill's Git-specific scratch scripts. This preserves the project's jj-first workflow and the owner's explicit no-cleanup boundary. The prior independent 196-test acceptance is retained; only failures/new substantive fixes trigger affected regression.

Final scope/gap assessment: authorized real replay and new technical visual inspection are complete. No production fix was required. Final local commit/bookmark, source/asset hashes and exact diff are frozen in `outputs/design/group_form_scale_acceptance/v3-20261201/delivery_receipt.json`; owner acceptance/integration were subsequently completed locally as recorded in the owner checklist. Browser interaction, missing qualified effective-variant evidence, wider real cross-model calibration and whole `.6c` stay open. No additional product work is started.

<a id="category-first-continuation"></a>

## 类别优先与同类形态复核

本轮实施位于 JJ 工作区 `form-scale-label-priority-20261130`，接续已验证的 v4 本地基线 `6f4ef778`。[决策表、流程图与覆盖示例](../../project/group-form-scale-real-furniture-shape-audit.md#category-first-evidence) · [v5 实施与回放](../../project/evidence/group-form-scale-implementation-v1.md#category-first-v5-trial)

采用显式 `version="5"` 接入。类别事实由专用 IFC 入口绑定来源和原成员；包内在 `group_form_scale_v5.py` 分别决定尺寸和形态请求，复用 v4 数值方法，发布版本独立的组对分数与覆盖信息。核对从无几何的标签路径、同类配对、形态部分覆盖到正式包缓存和地面投影。使用 Pixi 定向回归；对缺少实物定标的条件，只接收显式、带来源的试算规则。

- [x] **类别取证及组级决策。** 从专用 IFC 入口交接可追溯的类别，按原成员发布类别签名、结论和理由。覆盖未知件无法补足的情形。已有类别件数差异即停止形态。类别件数缺证则直接复核共有的已知类别。
- [x] **同类配对和分段计算。** 同类中优先同族。尺寸测量和表面积分按各自需要执行。构成单独出分，形态只复核准入的类别。已证接近、尺寸缺证和已证可区分各走自己的分支。
- [x] **输出与重放。** 更新包、缓存、量尺和专用视图版本。保留两个组对分数及各自状态，形态覆盖不足时展示类别证据和 A/B 原成员覆盖。用新的产物目录核对实物全场、原成员明细、零跨类形态比较和同请求的冷暖重放。
- [ ] **实物定标。** 用可信的现实家具组对确定尺寸可区分／已接近的证据条件，验证同类原始形态排序，再冻结两个 0–1 映射函数的正式量尺。

<a id="label-priority"></a>

## 标签优先与两个组对指标（2026-11-30）

以下记录已交付的 v4 族优先方案。下一版工作见[类别优先与同类形态复核](#category-first-continuation)。

用户已确认单件家具按可信的族身份优先配对，家具组按各族的件数判断构成是否相同。

同一真实参照家具组与场内每个其他原组产生两个读数，显示在目标组的原位地面投影上。**成员形态相似度**沿用面积加权的三维表面分布和连续水平转角，并按各类外形在组内的比例比较。**构成相似度**优先按可信标签逐件配对，同时计入配对家具的外形、实测长宽高和未配对件数。

| 验收项 | 预期行为 |
| --- | --- |
| 单件分类 | 以可信的家具族身份判断同族或异族。本场景的 `type_ref` 与 `OM_Layout.TypeFamilyId` 一一对应，前者作为稳定身份，后者作为来源标签。缺少 `type_ref` 时，可用经校验且在同一来源范围内可比的 `TypeFamilyId`。身份缺失或冲突时记录未知。 |
| 组级分类 | 按 IFC 原组的实际成员生成「家具族 × 件数」构成标签。成员族身份齐全且每个族件数相同，即判定族构成相同。源组名用于展示及与构成标签核对。保留有效规格的证据状态。 |
| 构成分配对 | 每件家具至多配一次。先保证尽可能多的同族配对。其余配对及同族条件下的具体配对由外形和实测尺寸决定。 |
| 计算复用和评分 | 先判组标签。族构成相同可直接给出标签结论，连续分数复用已核实结果或按需补算。标签不同、缺失或冲突时默认展开成员核查，复用已有结果并仅补算所需项。所有原成员仍计入。 |
| 算法和交付 | 用真实家具及原始实测尺寸核对。按原组身份保留两个组对结果、标签依据和计算状态，投影读取同一组对的两个结果。以已选的表面积分为几何方法，正式展示量尺仍待校准。 |

输入、证据包、原型及投影的现状核查见下文。[双指标设计](../specs/2026-11-30-group-form-scale-label-priority.md)给出数值和发布规则。实施从已验收的 `a9534a17` 开始，按本计划的 JJ 工作区方案接续。

### 实施前的代码达成度

| 验收项 | 达成度 | 已核对的行为 |
| --- | --- | --- |
| 单件家具族 | 部分 | IFC 输入已保留 `type_ref`。95 件家具的族标签与三个 `type_ref` 完全对应。取用显式 `TypeFamilyId` 及族身份缺失时的处理仍待接入。 |
| 组级分类 | 部分 | 37 个 IFC 组共有三个源组名，分别对应展示层按族件数生成的 C01、C02、C03，逐组核对一致。证据包现有分类针对完整规格，232 个同族组合组对的完整规格仍为 `unknown`，其余 434 对为 `different`。族构成有待作为证据包结果发布。 |
| 构成分配对与复用 | 未达成 | 试算按形态和实测尺寸配对，保留每件至多一次及数量影响。同族优先配对和跨实例的等价输入复用仍待实现。 |
| 成员形态与实测尺寸 | 原型达成 | 表面积分与连续转角已覆盖全部 666 组对。发布内核继续使用旧的表面采样和离散转角。实测长、宽、高及倍比已经由证据包提供。 |
| 两个组对分数与原位投影 | 部分 | 原位轮廓、参照组和组对查找已实现。图面读取发布版形态差异 DF 和完整规格构成类别。两个新版相似度仍待发布和接入投影。 |

现有发布内核先为成员做几何准备，再逐组对计算全部成员关系。实测同标签的 G07／G01 与异标签的 G07／G28，各采样 6 件并计算 9 次成员形态。全场 4,386 条已算的成员关系里，1,488 条来自 232 个同标签组对。这个数是现行计算的对照基线。新流程需分别统计标签结论和连续分数请求的计算量。

<a id="label-priority-execution"></a>

### 实施与验收顺序

按[双指标设计](../specs/2026-11-30-group-form-scale-label-priority.md)实施。用 Pixi 的 Python 3.12、既有 NumPy／SciPy、包缓存和专用 IFC runner。实现先有针对性地写失败对照，再完成对应改造及回归。所有结果使用原组及原成员身份。

| 工作项 | 负责文件 | 可复核的交付 |
| --- | --- | --- |
| A. 设计 | 本计划、双指标设计、研究笔记和架构图谱 | 冻结身份、范围、求解、状态和版本的方案，记录发布前的实物校准项目 |
| B. 取证及计算 | `features/group_form_scale_scene_input.py`、`features/group_form_scale_v4.py`、`features/group_form_scale_evidence_package.py`；专用 IFC runner 的取证入口 | 族优先、数值按需、可验证等价复用，v4 raw 结果及 v3 回归 |
| C. 发布及重放 | `scripts/design/group_level/run_group_form_scale_ifc.py`、`view_group_form_scale_results.py`、`view_group_form_scale_plan.py` 和消费同一结果的两个专用 `plot_*`；同包显示语义辅助文件按实际接口需要调整 | 全场发布、缓存冷暖重放、真实投影和旧证据兼容 |

- [x] **B1 族事实。** 在专用 IFC 入口读原成员的类型关联和显式族属性，经 `form_scale_scene_inputs` 把来源、规范族键和验证状态交给包。使用既有中性对象事实容器。把族和有效规格状态分开。在 IFC／包测试覆盖实物椅桌、经验证的族引用回退、冲突、缺失、异来源同名，以及实际成员和源组标签不一致。实际场景期望 232 相同、434 不同，原规格类别仍为 232 未知、434 不同。
- [x] **B2 请求和缺项。** 在现有组对选择之后确定标签判定和数值请求。加入仅标签、按标签核查和完整数值三种显式路径。用调用计数证明仅标签不调用 Analysis 三角面读取、表面积分、尺寸计算和求解，默认核查可跳过同签名的数值求解，显式补算只求所需组对。验证无效成员或几何不会被丢弃，状态区分待算、缺失和失败。保留完整原成员明细及方向。
- [x] **B3 几何和配对。** 从原型移入积分与连续转角计算，沿用合格源面与实测 H/L/W。形态用全成员等质量运输，构成用最大同族数约束的一对一指派。在小规模原成员组合上穷举比对两层目标，包含一次高几何分的跨族选择试图抢走同族配对、同族边有多种组合、件数不等、同分和未知族。用真实 G07／G28 核对桌子优先配对，用 G01／G02 核对多出的一件仍计入构成分，用 G07／G01 核对同标签路径的懒计算。覆盖表面记录重排、等价细分、同一家具的平移及非固定采样角的水平转向。
- [x] **B4 数值复用及输出。** 指纹分开覆盖形态与尺寸，变化的几何、单位、竖轴、来源或算法应使受影响的事实失效。标签变化应重新判定构成和配对。用不复用的穷尽计算对照同一版本的全部分数、状态及配对目标，用包版本或量尺身份拒绝旧收据对新版数值的伪命中。保证模式和组对范围进入包身份，冷暖同请求发布同一份证据。核对旧 `/√2` processor 仅接收 v3 旧量尺。
- [ ] **C1 实物量尺。** 用新增真实家具形态核验样本数量与来源，记录盲比排序、形态相近而实测尺寸有差的实例，以及有限阶面积矩可能漏掉的真实结构变化。先审阅四阶排序、形态分的范围和构成边权影响，再确定正式阶数及版本化量尺。保留预览结果的试算标记，正式数值采用通过本项的配方。
- [x] **C2 实际场景。** 用同一原始 IFC 或受认证的保存源运行仅标签、默认核查、完整冷跑、同输入暖重放和无复用穷尽对照。保存配方、模式、来源指纹、每类比较次数和耗时。分别报告 IFC 读取、几何准备、积分和尺寸、成员比较、组求解、整包缓存命中和渲染。核对 37 组、95 件、666 对、4,386 条可定位成员关系、全数值模式的正反查阅及两个指标。原位视图至少查看参照 G01、G07、G28；检查两项数值与各目标包记录一致，未知及未请求项保留可见状态。旧 v3 存档按原 schema 读取，新结果写新目录。

v4 试算已完成 C2。C1 补做了一款真实 `ExampleChair` 的四个原始摆放和实测尺寸对照。同源 Rhino 归档仍覆盖原三族。正式校准还需要更多带合格 Analysis 表示的不同家具型号，以及隐藏标签的外形盲比。具体模式、耗时、浏览器核查及版本见[试算验收记录](../../project/evidence/group-form-scale-implementation-v1.md#family-first-v4-trial)。

集中回归命令如下。各步还应运行自身新增的定向对照。

```powershell
pixi run pytest -q test/test_group_form_scale.py test/test_group_form_scale_v4.py test/test_group_form_scale_evidence_package.py test/test_group_form_scale_display_semantics.py test/test_group_form_scale_ifc.py
```

### JJ 工作区与变更设计

- **基线。** 已安装 JJ 0.46.0。现有 `form-scale-context-research-20261123` 的工作变更为 `qouxkzov`，已登记提交 `ff70c88f`，父提交 `a9534a17` 是已验收的现行包和图面基线。bookmark `codex/form-scale-context-research` 所指的 `6a682d58` 是它的祖先。默认工作区 `88ababf2` 与该基线分叉，两者共同祖先为 `e7650fa4`。用明确提交 ID 审计祖先关系和 diff。
- **研究与实施工作区。** 在原工作区完成研究和设计。它在登记的 JJ 树之外已有研究笔记、计划、架构记录和未跟踪原型，且对已检查的多份代码文件有 CRLF 与基线 LF 的字节差异。实施从 `a9534a17` 建原生 JJ 工作区，防止这些差异进入检查点。按任务逐个复核并转入设计文档和必要的研究材料。改过的文件按基线行尾恢复后比对有效差异，其他文件留在原工作区。开始前核对任务路径的磁盘字节、JJ revisions 和忽略产物。任何选取涉及原文件的混合改动时，只转入已识别的任务段落。
- **本地变更。** 先 A `docs(form-scale): design family-first comparison`，再 B `feat(form-scale): calculate family-first pair evidence`，最后 C `feat(form-scale): publish pair scores on the source plan`。A 可独立评审。B 的最小 IFC 接入随族事实测试走，C 承接完整发布、缓存与对照收据。需要保存既有研究原型时，作为 A 之前的独立研究变更，只选形态研究笔记和两份原型。实际输入 IFC、旧 raw 缓存和渲染产物保留为外部证据，版本记录保存出处、SHA-256、回放命令和摘要。
- **审阅和回退。** Root 是唯一版本操作者。提交前在新工作区核对 `jj diff --summary` 与文件白名单，提交后用 `jj --ignore-working-copy diff -r <change>` 检查并记录 change ID、commit ID 及验收结果。撤回发布可在任务线写 C 的反向变更。撤回计算 B 时先撤 C，再撤 B，保留可复核的设计。出现冲突先在独立的 JJ 工作区查看及测试反向变更。bookmark 移动、默认工作区集成和远程推送另行决策。

实施时从仓库根目录使用已核对的命令形态。创建后在新工作区操作；回退示例中的变更和 tip 均替换为已核实的任务线 ID。

```powershell
jj --ignore-working-copy log -r 'a9534a17::ff70c88f'
jj --ignore-working-copy diff --from a9534a17 --to ff70c88f --summary
jj workspace add --no-colocate --name form-scale-label-priority-20261130 -r a9534a17 .worktrees/form-scale-label-priority-20261130
jj revert -r <change> --onto <task-tip>
```


[标签优先流程图](../../project/group-form-scale-context-research-note.md#family-label-first) · [核查依据与验证记录](../../project/evidence/group-form-scale-implementation-v1.md#label-priority-audit)

## Type/instance semantics correction — 2026-11-25 (verified delivery)

User authorizes code fixes across the affected Form + Scale flow. Continue the
existing jj workspace `form-scale-context-research-20261123` at
`D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/form-scale-context-research-20261123`.
Base: `b64320c8c43f38bf69b6e174aba828fe95695b1c`; initial empty change
`zurqnqtk`, commit `2d530d2f`. Root owns architecture/spec/ledger and is the sole
version writer. File-disjoint delegated tasks share the frozen display interface.
No push, merge, workspace cleanup, new classification threshold or Grid work.

- [x] Trace source → kernel → package/cache → reader → static/interactive plots;
  distinguish actual computation defects from display-instance/type ambiguity.
- [x] Repair false composition `unknown` for complete differing nominal type
  multiplicities; preserve unknown for unqualified equality, version raw output
  and cache, replay saved sources and compare every geometric value/state.
- [x] Add one shared design-only catalog and meaningful behavioral tests:
  source-bound nominal T/type refs, exact type/count C/compositions, original G
  group and member instances, explicit missingness, no mutation of numeric facts.
- [x] Update both viewers and both plot scripts with shared identity colors and
  dynamic counts; add actual-plan type/composition modes and standalone figures;
  retain independent DF/cF/metre rulers, published effective-composition states,
  37 instances / 95 members / 666 pairs / 4386 rows in the real-source fixture.
- [x] Generate new-date artifacts, independently verify helper and renderers
  through different agents, inspect actual visuals, and checkpoint task files.

Verified delivery uses the fresh IFC run in
`outputs/design/group_form_scale_ifc/real37-20261125-semantics-run/`, the
saved-source replay in `real37-20261125-semantics-replay/`, the interactive
reader and real-plane view under `outputs/design/group_form_scale_view/`, and
the independent receipts under `outputs/design/group_form_scale_acceptance/semantics-20261125/`.
The two independent receipts establish 37 placement groups, 95 members, 666
published pairs, 4386 relation rows, 434 `different` and 232 `unknown`
composition conclusions, exact preservation of all geometric readings and
canonical B/A directions, and unchanged prior delivery files. Root inspected
the result reader, actual-plan viewer and static gallery in the browser.

Visual: required and completed, establishing that three repeated nominal combinations are
legible on the real shared plane and that T/C/G labels cannot be confused with
continuous DF colors. Reuse the authenticated source geometry and published
numbers; preserve old artifacts. Tests must also cover unknown types, missing
variants, repeated/same-named types, order changes and unchanged canonical B/A.
The existing evidence ledger records execution, frozen bytes, review and limits.

## Actual delivery continuation — 2026-11-24

User authorizes sensitivity/full-scope publication and emphasizes that tests are
supporting evidence, not the final package. Existing five-channel callable API
plus saved real results/readable view are the concrete delivery.

- [x] Bounded14 real-source K/seed/M recipes; exact baseline replay and invariant
  proxy dimensions; K128 remains an uncalibrated exploratory recipe.
- [x] Existing runner publishes complete37groups/95members/666pairs/4386rows;
  all DF/cF rows computed, source unchanged, warm cache skips kernel.
- [x] Standalone HTML preserves all real rows/12160points, type states, metre
  H/L/W and directed ratios with saved transport explanation; exact embedded
  facts and JavaScript syntax checked. No new metric/distance calculation.
- [ ] Browser/user visual interpretation: Computer Use stopped because the
  browser URL could not be verified; no visual acceptance is claimed.

Actual artifacts/commands/hashes/limits are recorded in the same
[execution ledger](../../project/evidence/group-form-scale-implementation-v1.md).
Real spatial context, full architectural calibration and master `.6c` remain
open. No production algorithm or other-package work is added here.

## User-directed proxy correction — 2026-11-24

The [contract v2 source correction](../specs/2026-11-24-group-form-scale-output-numerical-contract.md)
supersedes Body requirements in the historical Tasks 1–3 below. Workline:
`form-scale-context-research-20261123`, absolute workspace
`D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/form-scale-context-research-20261123`,
parent `6cee46c3`, working change `zkmnysxx` (initial empty commit `36080f58`).
Root remains the sole version writer. No shared adapter/framework or dependency changes.

- [x] Rename representation-specific kernel API/metadata without changing the transport mathematics; keep surface area measure and explicitly record retained overlap.
- [x] Qualify only existing Analysis/MassPatch, bind the separate neutral substitute to the original member, retain missing slots and reject Body fallback; version package/cache and substitute extent meanings.
- [x] Update the existing direct-source IFC runner to select Analysis only, keep exact source-face accounting and one unit/placement conversion; new source-only preview/run, original groups public.
- [x] Run meaningful focused tests and independently verify corrected source/identity/sampling/cache behavior and the actual two-group output. Preserve old Body runs and their bounded acceptance.
- [x] Synchronize research/architecture/status, record local accepted jj checkpoint and stop within this correction.

Correction acceptance: root122 focused tests, independent kernel42 plus package/runner80,
fresh independent whole-code122 and whole-source/640-point verification pass.
[Acceptance](../../project/evidence/group-form-scale-proxy-independent-acceptance.md) and
[execution ledger](../../project/evidence/group-form-scale-implementation-v1.md) own exact
hashes, source, run, local version and limits. The original Body task records below
are history; current code uses the v2 Analysis contract.

**Visual: required; completed.** A new actual-source sample overlay checks that the selected
proxy, samples and measurements share placement; old Body views cannot answer this
changed-source question. Numerical source accounting and cache checks remain separate.

> **For agentic workers:** Use superpowers:subagent-driven-development with the project verified-agent-workflow. Root is the only jj writer; dependent tasks reuse this existing jj workspace. User has authorized implementation; proceed through verification without another method-selection question.

**Goal:** Implement the finalized five-output Form + Scale contract on neutral original-group Body facts, with reproducible numerical computation and the existing evidence-package lifecycle.

**Architecture:** Keep sampling, geometry measurements and transport outside adapters/builders. Reuse NeutralSceneV2/AuthoredGroup/MeshGeometry3D; a focused scene-input adapter qualifies Body and preserves missing members. A package module supplies genuine source envelopes, descriptive outputs and shared raw cache/freshness.

**Tech Stack:** Pixi Python 3.12.13, NumPy 2.4.3, SciPy 1.17.1, Shapely 2.1.2; existing shared evidence contracts. No new dependency or Blender process.

**Spec:** [Final output/numerical contract](../specs/2026-11-24-group-form-scale-output-numerical-contract.md).

## Global Constraints

- Original furniture groups are the public units; member rows are nested explanations. Preserve all original members and n×m rows.
- Exact cF/DF∈[0,√2], mean Euclidean point assignment and balanced equal-member transport; no DS|F, second scale LP, threshold/classifier or support.
- Explicit up, uniform yaw grid, Body-derived samples and complete-Body H/L/W; preserve co-optimal rectangle ambiguity.
- Required recipe values and sources have no hidden defaults. Finite JSON, independent per-quantity status, no missing-as-zero or changed denominator.
- Raw-only default; existing cache/freshness and source-envelope lineage. No model export change, new registry, global cache or shared framework change.
- Read actual mesh coordinate/units provenance: already-world/m neutral meshes receive no further placement or unit conversion. The designated-source reader converts source coordinates and applies complete placement exactly once; it records any exact zero/duplicate treatment. Analysis/default fallback is not qualified Body.
- English-first docstrings for every function and comments for important numerical/source handoffs.
- Root owns jj history. No remote push, merge, workspace deletion, IFC writes, Grid D/position changes or arrangement work.

## Review Focus

1. World-space Body must not be transformed twice; reject unqualified fallback geometry (Task 2). Task 3 additionally checks every source positive-area facet, since extrema alone missed actual native vertex welding.
2. Equal-area rectangle ties can have different side lengths; retain alternatives rather than one Shapely winner (Task 1).
3. Missing member/unknown type/zero dimension affect different quantities; preserve all pair rows (Tasks 1–2).
4. Optional missing/stale distance must not contaminate intrinsic outputs or create illegal self-package lineage (Task 2).
5. Solver controls must be used: point assignment finite termination is fixed, tolerance validates its output; group LP has real residual/budget controls (Task 1).

## Shared Interfaces

Task 1 owns `features/group_form_scale.py`:

- `FormScaleRecipe(sample_count, yaw_steps, sampling_seed, point_validation_tolerance, transport_tolerance, transport_max_iterations, rectangle_area_relative_tolerance, dimension_tolerance_m)` — all required, immutable validated fields.
- `MemberBody(member_id, meshes, type_ref, variant_ref, source_refs, complete, provenance)` — meshes is tuple[MeshGeometry3D,...]; absent/partial Body stays explicit. Metadata has no numerical shortcut authority by itself.
- `calculate_group_form_scale(groups, members, *, up, recipe, pairs=None) -> dict` — groups are AuthoredGroup records; members maps original member ID to MemberBody; result contains `groups` keyed by original ID and `pairs` keyed by canonical JSON pair ID.
- Group description contains original members/count and prepared measurements. Pair records contain `group_a/group_b`, `composition`, `form` (`value/status/reason` plus diagnostics), and `relations` (all member rows). Quantities are `{value,status,reason,scale_id,source_refs}`; no private NumPy arrays leak into JSON.

Task 2 owns `features/group_form_scale_scene_input.py` and `features/group_form_scale_evidence_package.py`:

- `form_scale_scene_inputs(scene, *, body_qualification) -> (groups, members)` — explicit per-member qualification where the neutral source cannot itself prove selected Body completeness. Input resolution does not measure geometry.
- `build_group_form_scale_evidence_package()` and `run_group_form_scale_package(groups, members, *, up, recipe, parameter_sources, query, source_identity, cache_path=None, spatial_context=None, analysis_context=None, package_planes=None)`.
- `spatial_context` is optional source-bound existing distance context; it must retain actual references/status and freshness, never recompute distance. A missing context is a valid unavailable spatial reading.
- Stable package/function/channel/scale IDs exactly follow the spec. Reuse source envelopes and storage utilities. Pair source refs point to the two actual group inputs, not sibling outputs.

Task 2 handoff clarification: each supplied member qualification names `geometry_refs`,
actual `representation_refs`, `representation_identifier="Body"`, `complete`,
`coordinate_space="world"`, `transform_applied=True`, the scene's `frame`, a
nonempty extraction `method` and `version`, explicit `geometry_error` facts (including unknown),
and `source_refs`. `variant_ref` requires separate positive qualification and
source evidence. Missing qualification retains the member as unavailable.
The runtime parameter snapshot records the eight recipe controls plus
`coordinate_context`, `body_qualification`, `scope`, `sampling_method`, and
`solver_methods`; all thirteen require actual source labels. A source context's
precision alone does not certify surface-sampling or triangulation error.

## Task 1: Reproducible geometry and transport kernel

**Files:** create `features/group_form_scale.py`, `test/test_group_form_scale.py`.

**Consumes:** existing neutral records and the shared interfaces above. **Produces:** validated recipe/member facts and finite structured kernel results for Task 2.

- [x] Write behavior tests for required values, same representation self-zero/replay, uniform scale, yaw-grid alignment, explicit up, three-to-one mass and count differences, missing members, all-pair size ownership, zero height, rectangle equal-side ties and unequal-side ties, independence from K/seed for dimensions and unrelated groups.
- [x] Run `pixi run pytest test/test_group_form_scale.py -q`; record initial failure before implementation.
- [x] Implement area-uniform seeded surface sampling, RMS normalization, uniform yaw + `linear_sum_assignment`, unregularized balanced `linprog(method="highs")` with actual budget/feasibility checks. Enumerate convex-hull edge orientations for minimum-area rectangle alternatives.
- [x] Run the focused test command; record result, implementation report and file hashes. Tests of mathematical meshes prove arithmetic only, not architectural calibration. Implementer and independent verifier: 39 passed.
- [x] Different verifier runs acceptance and gives specification/quality verdicts; root accepts task-owned bytes with jj. Task 1: 39 tests plus 9 independent controls, SPEC PASS / QUALITY PASS; root hash readback matched.

**visual:** omitted. Analytic controls establish this task's arithmetic; no invented scene diagram is evidence of real validity.

## Task 2: Neutral Body handoff and five-channel publication

**Files:** create `features/group_form_scale_scene_input.py`, `features/group_form_scale_evidence_package.py`, `test/test_group_form_scale_evidence_package.py`; necessary source-specific metadata fix only if actual neutral adapter facts are insufficient.

**Consumes:** Task 1 types/result. **Produces:** a callable raw-only package entry, actual input envelopes, raw output, contract/cache_status/status/cache_key. No new processor is supplied by v1.

- [x] Write failing tests for actual original-group target kinds, exact five channels, canonical orientation, nested quantity scales/statuses, source lineage, required parameter provenance, finite serialization, raw cache hit skipping kernel, relevant recipe/geometry invalidation and optional absent/stale distance isolation.
- [x] Add neutral scene handoff tests covering Body completeness, world-space transform/units, unknown classification and shared/missing members.
- [x] Implement the focused adapter and package using existing parameter/storage/freshness APIs; do not change shared classes or room_analysis_model.
- [x] Run `pixi run pytest test/test_group_form_scale.py test/test_group_form_scale_evidence_package.py -q`; record report/hashes. Revised candidate: 75 passed; independent acceptance is recorded separately after variant/member-binding repairs.
- [x] Different verifier runs acceptance and supplies explicit spec/quality verdicts; root accepts task-owned bytes with jj. Revised candidate: 75 tests plus six independent controls, SPEC PASS / QUALITY PASS; root hash readback matched. Exact accepted version is recorded in the ledger after the local version operation.

**visual:** omitted for metadata/cache/serialization; actual source-to-mesh placement is checked in Task 3.

## Task 3: Designated IFC smoke, independent acceptance and delivery

**Files:** create `scripts/design/group_level/run_group_form_scale_ifc.py`, `test/test_group_form_scale_ifc.py`, `docs/project/evidence/group-form-scale-implementation-v1.md`; update architecture, design index, research status and master checklist.

**Consumes:** original IFC, existing neutral group/unit/placement facts and Task 2 entry. After the first native-mesh run failed independent surface coverage, the designated-source runner directly reads its saved triangular `IfcPolygonalFaceSet` Body facets. It applies units/full placement once, keeps all source-referenced vertices for dimensions, and declares exact zero-area/duplicate-face treatment. Unsupported geometry remains unavailable; native fallback cannot certify source equivalence. **Produces:** replayable explicit-recipe execution, source hashes, focused real-member measurements and minimal source/sample view.

- [x] Resolve the designated IFC; preserve before/after SHA. CLI requires all numerical recipe inputs and explicit up, records their origin. No empirical defaults were added.
- [x] Run actual Body input → kernel → package: two original groups/five members/one pair/six rows. Exact-source v2 is accepted; the first native-mesh run remains a source-fidelity failure. This is not complete-scene validation.
- [x] Use actual Body vertices and derived samples in the labelled side/plan view. Root and independent reviewer viewed the new PNG; independent source extrema/H and full vertex/triangle arrays agree. View and source hashes are retained.
- [x] Freeze hashes and independently verify. Final Task 3: 27 runner tests plus actual-source/artifact checks, SPEC PASS / QUALITY PASS. Whole bounded Tasks 1–3: SPEC PASS / QUALITY PASS. See final independent acceptance; old failure and verifier-schema-error logs are preserved.
- [x] Update master `.6c`, architecture, index and research with implemented scope and open calibration/architectural acceptance. Root final affected regression: 102 focused tests; unchanged shared interfaces retain 186 passing tests. Master `.6c` stays open.
- [x] Root confirms accepted hashes and records local jj commits. Task 3 accepted as `5fd6bc645b643200bfd1f75dbdb371948d04b683`; final status documents are a following local checkpoint. No push/merge; all workspaces/evidence preserved.

**visual:** required for the actual source/sample placement and vertical-axis question; not used to establish cache/freshness or aesthetic validity.

## Execution ledger

Use [implementation evidence/ledger](../../project/evidence/group-form-scale-implementation-v1.md) as the single durable record. Formal Spec Kit feature artifacts do not exist for this slice; perform a requirement/plan/task coverage assessment, not a claimed Spec Kit command run.

## Continuation: four explicit result-chart types, 2026-11-24

User request: provide actual DF matrix, composition matrix, group-description
overview and member form/scale detail charts outside the evidence package.
This is a display-only continuation of the saved real37 delivery. The field
proposal remains unimplemented and Grid position remains paused.

- [x] `view_group_form_scale_results.py`: show DF by default, add categorical
  composition matrix, all-group description overview, and selected-pair cF,
  endpoint dimensions and B/A charts. Preserve all 666 pair options and tables.
- [x] `plot_group_form_scale_results.py`: consume the existing reader's
  `published-data` JSON and receipt; export four PNG/SVG figure types plus exact
  plotted facts and a provenance manifest to a new directory.
- [x] Independent verifier checks all matrix entries/statuses, all 95 member
  dimensions, all 4386 relation rows, fixed ranges, artifact links and unchanged
  inputs. Actually run commands and issue SPEC / QUALITY verdicts.
- [x] Root views the rendered page and standalone images, checks tested hashes,
  records limits in the existing ledger and accepts only task-owned local jj edits.

**visual:** required. Resolve whether the user can see each promised result
chart without unfolding hidden sections or mistaking a source-sampling image
for a result. Static member detail uses the first canonical original pair;
the interactive chart must cover every saved pair, without selecting winners.

**Coverage assessment:** unknown composition stays distinct from same/different;
self-pairs stay unpublished; DF/cF use 0…√2; size ratios remain directed B/A;
missing quantities do not become zero; no new numerical/architectural threshold,
package API, dependency, source extraction, field or spatial score is introduced.

## Continuation: actual model-plan overlays, 2026-11-24

User correction: the required visualization is directly over the actual model
plan. The previous chart completion does not complete this requirement.
Workspace: `form-scale-context-research-20261123` at
`D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/form-scale-context-research-20261123`;
base `26ac9556a93129eb96a32315a3f7522bf6393d7b`, current change `wqllylmn`,
initial commit `045b12e1`. Root is the sole version writer; jj remains required.

- [x] Geometry helper: authenticate complete saved Analysis geometry, preserve
  all original IDs, and project world metres once to the published plane.
  If source rereading is necessary, verify the exact source SHA and document it.
- [x] Interactive viewer: one actual plan with all 37 groups / 95 members;
  explicit reference selection maps existing DF/composition to real footprints.
  Group descriptions, member H/L/W and selected canonical member relations stay
  attached to actual positions. Preserve every pair and member-row option.
- [x] Static renderer: directly visible plan PNG/SVG, with fixed DF/cF ruler,
  categorical unknown/self states, readable group labels and source manifest.
- [x] Independent acceptance: verify geometry/source/coordinate frame and saved
  values separately from rendering; inspect actual plan and interaction; issue
  SPEC and QUALITY verdicts. Root records verified bytes and local jj checkpoint.

**visual: required.** Resolve whether the visible result depicts furniture in
the model's actual shared plan, with values directly on their footprints and
legible reference/identity. No per-group recentering, sample convex-hull stand-in,
distance inference, interpolated field, new package channel or Grid work.

Allowed code: three new design scripts above. Consumed interfaces: authenticated
old viewer payload and saved source/cache facts; produced: authenticated
`plan_geometry.json`, plan HTML, PNG/SVG and manifests in the new plan directory.
Protected: production metrics/package/shared model, source IFC/raw/cache and all
old visual artifacts. Pixi executes checks; root owns documentation and versions.

Completed evidence: `outputs/design/group_form_scale_acceptance/plan-20261124/`.
Independent SPEC / QUALITY pass for the final three script hashes; all source
coordinates and triangle unions match exactly, including 70 holes per plot.
Root actually viewed four PNGs and all interactive modes, G04 reference/G01
target/all nine rows, original member clicking and zoom/reset. Static files use
G01 reference and G01/G02 row 0; the interactive plan retains every saved option.
Only source-envelope Analysis furniture is shown; no room wall data was invented.
