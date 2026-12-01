# Form + Scale v1 implementation evidence and ledger

**Current v7 / algorithm v3 static maps accepted by the user, 2026-12-01.** After viewing the two published metric maps, the user replied “无问题，可以更新大checklist然后看下一步是什么”. This accepts the current category/count and paired-furniture static plan results. [Owner acceptance](group-form-scale-owner-acceptance-2026-12-01.md) records the exact image hashes and maintained gates. Browser interaction, wider physical calibration and whole `.6c` remain open; the replay section below retains the technical inspection status at handoff.

<a id="v7-algorithm-v3-real-replay-20261201"></a>

## Current v7 / algorithm v3 real IFC replay — 2026-12-01

Owner authorized this continuation after accepting the earlier two-main-metric layout. The sole writer remains root in `D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/form-scale-label-priority-20261130`; main working files are read-only. All 12 source-file hashes matched the prior handoff manifest before the accepted-byte checkpoint `5f375cb5a0ca1b75f9e76769dbdb29f17b1a9edc` (`codex/form-scale-v3-accepted-baseline`, change `zulyruornqsosukrvqsrnzmyvptxuuqy`). The earlier 196-test independent acceptance is retained, not rerun.

The designated IFC was fully rehashed before execution: `408618044` bytes, SHA-256 `1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`. The runner actually reopened this file and extracted Analysis / MassPatch geometry for all 95 original members. This is a new replay of publication interface **v7**, algorithm **`category-jaccard-and-matched-member-similarity/v3`**, not replay of the old v1 envelopes. The runner verified the IFC bytes again after completion.

Actual command, exit 0, cwd = the candidate workspace above:

```powershell
pixi run --as-is --manifest-path 'D:/PROJECTS/understandOtherPackage/order_analyzer/pixi.toml' python -B scripts/design/group_level/run_group_form_scale_ifc.py --ifc 'D:/PROJECTS/understandOtherPackage/order_analyzer/outputs/full-rhino-ifc-2026-09-23/live-rhino-10500-furniture-groups.ifc' --output-dir 'outputs/design/group_form_scale_ifc/category-paired-v7-algorithm-v3-20261201-full' --all-groups --up 0 0 1 --up-source 'Source common world vertical, matching accepted Form + Scale plan' --sample-count 32 --yaw-steps 8 --sampling-seed 11 --point-validation-tolerance 1e-10 --transport-tolerance 1e-9 --transport-max-iterations 10000 --rectangle-area-relative-tolerance 1e-10 --dimension-tolerance-m 1e-6 --output-version 7 --numeric-mode full --verify-exhaustive
```

No dependency installation, dimension policy, formula/default-entry change or IFC write was performed. The source-authenticated built-in category map is used. The explicit up vector, common world frame and SI plane remain those of the accepted plan.

| Actual run | Result |
| --- | --- |
| Original coverage | 37 groups, 95 members, 666 group pairs, 4386 member rows |
| IFC open / extraction after open | 11.9439915 s / 1.3979983 s |
| Cold package | 23.1677603 s; cache miss; one kernel call |
| Identical warm request | 35.3682152 s; cache hit; zero kernel calls; identical payload fingerprint |
| No numerical reuse | 1.1942309 s; all 666 pairs, both score evidence records and all 4386 relations exactly equal |
| Cold numeric work | 95 geometry preparations; 80 surface integrations + 15 reuses; 80 dimension measurements + 15 reuses; 1671 member-form comparisons + 627 reuses |
| No-reuse numeric work | 95 preparations, integrations and measurements; 2298 eligible same-category form comparisons |
| Published scores | Both channels computed on all 666 pairs; category/count range 2/3–1; paired range 0.9111658304347555–1 |

All 4386 original rows remain; 2298 eligible same-category rows have form values. Cross-category rows remain present without invented form comparisons. The warm elapsed time is greater than cold; these measurements do not establish an overall cache speedup. Full details are in `report.json`, with a small `outputs/design/group_form_scale_acceptance/v3-20261201/run_summary.json` and actual log `real-ifc-run.log`.

| New actual pair | Category/count | Paired furniture |
| --- | ---: | ---: |
| G01 / G07 | 1 | 0.9999997266699213 |
| G01 / G28 | 1 | 0.9111660257752066 |
| G07 / G28 | 1 | 0.9111661233159442 |
| G01 / G16 | 0.6666666666666666 | 0.9999982957924947 |
| G01 / G04 | 1 | 0.9111662214361553 |

New reader, complete-plan views and matrices are respectively under `outputs/design/group_form_scale_view/category-paired-v7-algorithm-v3-20261201-{results,main-view,main-matrices}`. The accepted source geometry is reused byte-for-byte from sibling `form-scale-context-research-20261123/outputs/design/group_form_scale_view/real37-20261125-semantics-plan-geometry/plan_geometry.json`, SHA-256 `6f6654684aec28767d1015748e56c689a9deb7a2894cffee73f486fc5d88c676`. Static renderer, interactive renderer and matrix renderer all exited 0. Both main PNGs were actually viewed by root: all groups remain on the original plan, legends sit outside furniture, reference G01 is hatched, and scale endpoints are 0–1. Three-decimal labels are rounded saved values, not replacement unit scores. Static and interactive readbacks preserve unknown/status, bounds, coverage and assignment ambiguity. `node --check` passed the generated `plan-script.js`.

Browser interaction is **not verified**: opening the new file URL was queued in Codex, but CUA found no tab; a direct create request was rejected by the browser URL security policy because `file:` is not allowed. No alternate browser, loopback workaround or policy bypass was attempted. Static viewing and data checks do not claim interactive acceptance. The user's old image acceptance applies to the historical algorithm v1 images; new v3 technical inspection is separate.

Independent verifier `replay_audit` actually ran `independent_replay_audit.py` and `independent_visual_audit.py` using the same main Pixi `--as-is` environment, both exit 0. Its new-source replay recovered 95 complete meshes (36744 vertices / 39744 triangles), then independently invoked the no-reuse kernel: 95 preparations / surface integrations / dimension measurements and 2298 comparisons, 0.7349338 seconds. All 1332 scalars plus full quantity evidence, 666 composition overlaps and 4386 complete relations exactly match publication. Separate category arithmetic and exhaustive tiny assignment enumeration covered all 666 pairs and 1542 selected edges; 652 assignments are unique and 14 remain ambiguous. Reordered independent averaging differs by at most 2.220446049250313e-16 and is checked at 1e-14; the production no-reuse comparison remains exact.

The independent visual audit checks reader 1332 scores / 666 full paired details, static 216 nonself readings / 6 unpublished self markers over G01/G07/G28, interactive embedded data with 72 readings per reference, matrix 1332 scores, and 52 recorded asset hashes. It actually viewed both main PNGs and gives **SPEC PASS / QUALITY PASS for this authorized replay and visual delivery**. The initial all-payload equality check identified the existing plan adapter's explicit omission of 95 all-null sampling placeholders and 95 unused full-3D mesh fields. After validating only those deliberate omissions, every retained publication and projected geometry fact matches exactly; no product change was needed. See `outputs/design/group_form_scale_acceptance/v3-20261201/independent_{replay,visual}_audit.json`, their scripts/logs, and `independent_acceptance.md`. Root also actually viewed G07 category/count and G28 paired-furniture PNGs. Existing algorithm/tests/renderers remain byte-identical to the accepted handoff; there was no new affected code regression to run.

Final frozen file hashes, exact candidate diff and local jj identity are in `outputs/design/group_form_scale_acceptance/v3-20261201/{frozen_manifest,delivery_receipt}.json` and `candidate.patch`. Broader cross-model samples, qualified effective variants, formal physical calibration and whole `.6c` acceptance remain open. Owner alone performs subsequent integration, push or workspace cleanup.

<a id="category-count-and-paired-furniture-v7"></a>

## 类别件数与配对质量（2026-11-30，v7）

**用户接受与回交（2026-12-01）。** 用户查看双主指标可视化后明确“非常好可以交回owner了”。交回最初派出该工作的 `评估 StageA-D 下一步` 会话，完整代码／产物／验证及版本边界见[owner 交接记录](group-form-scale-owner-handoff-2026-12-01.md)。交接前在当前文件上重跑全部 10 个 Form + Scale 测试模块，196 项通过（12.13 秒）。首次回交时，历史图值仍为算法 v1，算法 v3 的真实 IFC 回放与自动浏览器交互分别保留待办。本次续作已完成上方真实 v3 回放；浏览器交互仍未验。

两个读数都作用于原家具组对，范围为 0–1，均为主要指标。选择参照组后，两张主图分别在真实原组轮廓上显示类别与件数相似度、已配对家具相似度；交互页前两个按钮切换这两项。组对详情保留配对证据与覆盖情况。

- **类别与件数。** 设各类可配对数之和为 `K = Σ min(n_A[c], n_B[c])`，主分为 `K / (N_A + N_B − K)`。两个组的原件数、已认证类别与各类计数决定读数。
- **已配对家具。** 每件原家具至多配一次，只在同类别配对。先最大化已认证的同一名义型号配对数，再最大化数值边权；该名义型号身份仅用于配对优先级。只有两次原成员出现的 `type_ref`、`variant_ref` 相同，并且来源与原实例绑定的有效变体证据明确覆盖尺寸时，才将该边视为身份等价。数值模式会测量可用的 H／L／W 与源表面形态；身份等价边上的测量冲突也会通过连续边权降低分数。没有可用几何时，保留合格身份支持的 `1.0`。非身份等价边按实测 H／L／W 相似度乘以 `1 − 形态距离`。几何量取自合格 Analysis 替身。配对得分总和除以 `K`；只有成员级最优配对唯一时，才确认未配对件数与差异最大的一对。
- **缺证。** 类别或范围缺证时，保留已知类别中的候选配对。已知 `K = 0` 时，配对分不适用。非身份等价边几何缺证时，用全配对分母对可行匹配的上下界求平均，并保留明确的缺证状态；尺寸或形态其中一项有证时，可用它限定边权上界。合格身份边在几何不可用时保留已证明的单位边权。

本次边计分、身份资格和成员配对确认语义改为算法 v3，缓存身份随之变化，v1/v2 收据不会作为当前结果复用。精确标量分数不等于成员级配对唯一；出现同分最优配对时保留候选行，但不发布 `matches_confirmed`、未配对列表或差异最大成员。当前真实 IFC 中所有有效变体引用缺失，因此这次回放不能验证同一有效变体资格；跨型号替换仍只有一种椅子情形，量尺校准保持开放。

历史算法 v1 真实 IFC 回放覆盖 37 个原组、95 件家具、666 个组对并发布两个点值；禁用数值复用后，666 对及 4,386 条原成员关系与发布一致。v3 需要为名义同型号但缺少有效变体证据的边重新请求几何，现有算法 v1 源收据没有这部分几何，因此不作为 v3 回放结果复用。首次回交时 v3 仅由 fixture、身份绑定和缓存回归覆盖；本次续作已补齐上方指定 IFC 的真实回放。

| 真实组对 | 类别与件数 | 已配对家具 | 覆盖 |
| --- | ---: | ---: | --- |
| G01 / G16，少一把同款椅子 | 0.666667 | 1.000000 | 2/3，2/2 |
| G01 / G04，同件数、不同款椅子 | 1.000000 | 0.911166 | 3/3，3/3 |

历史算法 v1 收据位于 `outputs/design/group_form_scale_ifc/category-paired-v7-20261130-verified`；交互结果、原位图和静态矩阵分别位于 `outputs/design/group_form_scale_view/category-paired-v7-20261130-verified-{results,plan,matrix}`。要生成 v3 真实回放，需重新读取原 IFC，让新增的几何请求进入源收据。现有场景的跨型号组对只覆盖这一种椅子替换，没有合格有效变体引用，不能验证身份等价规则；跨型号量尺仍待更多实物定标。

**双主指标可视化补齐（2026-11-30）。** 保留上一版完整原位平面布局，`plot_group_form_scale_plan.py` 正式输出 `composition_similarity_plan.png/svg` 与 `paired_similarity_plan.png/svg`，图库将两图排在首位。`view_group_form_scale_plan.py` 将两个主按钮、两项读数及下载排在首位，非 v7 不显示配对模式；静态图与交互页写入同一目录，下载文件齐全。`plot_group_form_scale_results.py` 同步输出两个矩阵。配对分缺证时保留上限与状态，不将缺证解释为成员覆盖不足。

交付位于 `outputs/design/group_form_scale_view/category-paired-v7-20261130-main-view/`，矩阵位于 `category-paired-v7-20261130-main-matrices/`。真实数据仍为历史接口 v7／算法 v1：已独立核对 raw output、37 个源 envelope 和 cache contract 的算法字段，修正先前文档误写的 v2。未重读 IFC、重算指标或调整色阶。两张主图已实际查看；72 项相对 G01 的分数／状态及配对详情逐项等于认证 payload，37／95／666／4386 清单、脚本及 HTML 哈希、20 个图库链接、Python 与嵌入 JavaScript 语法均通过。独立检查另确认 1,332 项全场分数／状态等于原发布 JSON。浏览器工具无法读取 file 页面，本地预览也未成功，因此不声称交互验收完成。详见交付目录 `visual_validation.json`。

Plan: [2026-11-24 implementation](../../superpowers/plans/2026-11-24-group-form-scale-implementation.md). Spec: [final contract](../../superpowers/specs/2026-11-24-group-form-scale-output-numerical-contract.md).

<a id="overall-similarity-v6-trial"></a>

## v6 家具组综合相似度试算（2026-11-30）

按[设计](../../superpowers/specs/2026-11-30-group-form-scale-overall-similarity-design.md)和[实施计划](../../superpowers/plans/2026-11-30-group-form-scale-overall-similarity.md)，显式选择 `--output-version 6`。实施工作区为 `form-scale-label-priority-20261130`，父提交 `b8bafde9`，本地变更 `mkqpvtny`。构成和综合是两个 0–1 主指标。类别件数或尺寸足以区分时，综合直接采用构成分。形态复核成功时，以类别在两组中的确认原件数较小值除以较大原组件数为权重，再用加权形态距离扣减构成分。

同一实物 IFC 与 v5 显式试算判据重放覆盖 37 组、95 件、666 组对和 4,386 条原成员关系。336 对以件数区分，98 对以尺寸区分，232 对使用了同类形态复核。两个主指标各有 666 个点值，形态的 434 次提前结束仍发布综合分。热缓存进入内核 0 次，结果指纹相同。无复用对照核验所有组对的综合分、记载依据、已有形态与构成证据以及全部成员关系。

| 组对 | 构成相似度 | 家具组综合相似度 | 依据 |
| --- | ---: | ---: | --- |
| G01／G02 | 0.666665762 | 0.666665762 | 类别件数不同 |
| G01／G04 | 0.935031206 | 0.935031206 | 尺寸已足以区分 |
| G01／G07 | 0.999999843 | 0.999999743 | 同类形态复核，A/B 各覆盖 3 件 |

运行下方实物命令，将 `--output-version` 改为 `6`，并传入 v5 段的同一尺寸试算判据。原始产物与缓存收据位于 `outputs/design/group_form_scale_ifc/overall-v6-20261130-control`。其 `payload_fingerprint` 为 `c7bd5aba88bb5e95ec792d6c6aa65d3a3a1f996d3162b591ee725452d8cdf934`。原位图复用 `form-scale-context-research-20261123` 工作区验证过的 `real37-20261125-semantics-plan-geometry/plan_geometry.json`，与同一源指纹和原平面绑定。

交互结果页、交互原位图及双矩阵输出位于 `outputs/design/group_form_scale_view/overall-v6-20261130-{results,plan,matrices}-accepted`。原位目录同时保存以 G01 为参照的 `composition_similarity_plan.png/svg`、`overall_similarity_plan.png/svg` 与 `browser_validation.json`。179 项集中回归通过。Edge 验证 95 个原轮廓、双图层、读数、可展开证据、切换参照、矩阵点击、排序和下载路径。独立审查复核了 v4–v6 读回、真实组对结果及上限显示。部分点值带标记，深色矩阵单元使用白底标记。只有上限时显示不等式并向上取整。试算沿用两个非空原组的有效范围。接近 1 的微小差异可在侧栏读数看到。正式实物定标仍待完成。

<a id="category-first-v5-trial"></a>

## v5 类别优先试算（2026-11-30）

以原家具组为比较单位，按可信类别计数并决定是否进入形态复核。构成在同类内优先同族配对，边权来自经核实的等价规格或实测高、长、宽。分母取两组原件数的较大值。类别件数缺证时复核两侧共有的已知类别。形态按类计算，覆盖两组所有原成员后才发布全组分。两个试算指标各用独立的固定 0–1 量尺。[决策图与分支](../group-form-scale-real-furniture-shape-audit.md#category-first-evidence)

实施工作区为 `form-scale-label-priority-20261130`，以 `6f4ef778` 为父提交，本地变更为 `vlymyuwq`。显式选择 `--output-version 5`，其缓存身份覆盖类别和来源事实、所选组对、尺寸规则及算法。源文件 SHA-256 `1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`。按该源核实的族映射得到 58 把椅子和 37 张桌子。通用 `IfcFurniture` 和误填的 `ObjectType=chair` 均无判类资格。

| 实物全场重放 | 构成分已算组对 | 形态分已算组对 | 已算成员形态行 | 跨类形态行 |
| --- | ---: | ---: | ---: | ---: |
| 默认 v5 | 666 | 0 | 0 | 0 |
| 显式试算判据 | 666 | 232 | 800 | 0 |

两遍都保留 37 个原组、95 件、666 个组对和 4,386 条原成员关系。336 对类别件数已证不同。其余 330 对中，试算判据用尺寸区分了 98 对，同类形态复核覆盖 232 对。两遍每一对的构成分逐值一致，范围 0.634176–1。试算形态分集中在 0.999999856–1，对应本场由尺寸筛入的近似家具。两遍独立关闭数值复用后与发布结果一致，暖缓存沿用相同结果指纹，内核进入次数均为零。试算重放实际执行 80 次尺寸测量、80 次表面积分和 635 次成员形态比较，另复用 15、15 和 165 次。

规格等价要求原件归属和来源引用匹配，并明确覆盖尺寸。已有同一组对要求的双端测量时，实测可揭示与规格的冲突。仅凭完整有效规格即可结束的组对省去额外测量。同族优先的多个可行配对若对尺寸接近给出不同结论，保留待核实。类别不全时，当前实现能证明的完整分数包括同族满权配对覆盖较小组的情形。数值 memo 只复用形态积分和成员距离，覆盖范围由本组对的证据请求确定。采用早期已决类别的既有形态证据，需要独立认证并纳入请求身份；当前接口没有这项输入。

集中回归 172 项通过，覆盖类别缺证情况下的形态部分覆盖、配对歧义、跨组对尺寸隔离、规格归属与冲突、版本量尺校验。真实结果页与原位图的 666 组对读数已逐项核对。在 Edge 中切换形态、构成和参照，核对 95 个实物轮廓、A/B 覆盖、成员行和 B/A。浏览器验证及重放汇总位于 `outputs/design/group_form_scale_view/category-first-v5-20261130-plan-final-control/{browser_validation,acceptance}.json`。同目录保存原位 HTML 和六组 PNG/SVG，双矩阵在同级 `category-first-v5-20261130-results-static-final-control`。两次原包和收据在 `outputs/design/group_form_scale_ifc/category-first-v5-20261130-final` 与同级 `-final-control` 目录。

重放沿用下节的 IFC 源和参数，将 `--output-version` 改为 `5` 并保留 `--verify-exhaustive`。试算对照另传 `--dimension-policy outputs/design/group_form_scale_ifc/category-first-v5-20261130-control-policy.json`。其中 `close=0.001`、`different=0.1`、`uncertainty=0.0002` 用于激活并核对本场尺寸分支。默认 v5 无尺寸判据，仍可发布构成分。正式使用的尺寸判据、真实同类外形排序和 0–1 量尺继续由实物定标任务验收。

<a id="family-first-v4-trial"></a>

## v4 家具族优先试算（2026-11-30）

[双指标设计](../../superpowers/specs/2026-11-30-group-form-scale-label-priority.md)授权在原组对上分别发布成员形态相似度、构成相似度。两项都是 0–1，越高越相似。族签名来自原组的实际成员。源组名随事实保存用于查阅。可读的族名和原始 IFC 类型关联必须相互核实，通用 IFC 类与展示名不参与族认定。

源文件为仓库根目录下 `outputs/full-rhino-ifc-2026-09-23/live-rhino-10500-furniture-groups.ifc`，SHA-256 `1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`。三个族覆盖全部 95 件。三种模式均保留 37 个原组、666 个原组对及 4,386 条原成员关系。232 对的族构成相同、有效规格未知。434 对的族构成和原规格类别均判不同。

| 模式 | 双分数已计算组对 | 未计算组对 | 成员形态关系已计算 | 读取 Analysis 的成员 |
| --- | ---: | ---: | ---: | ---: |
| `labels` | 0 | 666 | 0 | 0 |
| `auto` | 434 | 232 | 2,898 | 95 |
| `full` | 666 | 0 | 4,386 | 95 |

完整模式的无复用对照核对原始形态差异、两项分数、指派及全部成员明细。G01/G07 对照覆盖同族签名，自动模式的双分数保留空值。G07/G28 优先配对两张同族桌子。G01/G02 的一件未配对家具计入构成分母。浏览器以 G01、G07、G28 为参照切换两个图层，检查原轮廓坐标、两项分数、可选成员行和旧 v3。切换参照保留解释中的 canonical A/B 与 B/A 倍比。

完整模式实际执行 80 次表面积分、80 次尺寸计算和 3,106 次成员形态比较。无复用对照分别需要 95、95 和 4,386 次。自动模式执行 1,953 次成员形态比较和各 434 次组形态运输与构成指派，两个分数及成员行与完整模式中相同组对逐值一致。三模式的热重放均命中同一请求的整包缓存，内核调用数为零，结果指纹一致。整包读写的墙钟耗时单列于收据，两次实跑的对照不作为整体提速结论。

独立复核提出三项边界修正，分别以失败用例复现再验证。族事实绑定原家具身份，防止同一来源内错用另一个无类型关联实例的标签。跨请求数值缓存绑定完整的版本化来源指纹，无版本来源只在请求内复用。v4 保留认证失败所涉原成员行，将受影响的数值标为 `invalid`，并保留原族证据和不受影响的组对结果；v3 保留原输入拒绝规则。复核也验证了矩形等面积多解、零高尺寸状态、空间证据隔离及运输求解控制。另有定向 IFC 回归，禁止未链接类型的实例借用已冲突的族映射。最终 161 项集中回归及 398 项扩展回归通过。扩展回归从主工作区只读复用保留的生命周期夹具，并在测试进程中提供包导入别名。

使用 `form-scale-label-priority-20261130` 原生 JJ 工作区。基线 `a9534a17`，形态探索 `c681aa4b`，设计 `fcb65e04`，计算 `c540aaba`，发布变更 `towlmltk`。研究 bookmark 仍在 `6a682d58`。保留两个原工作区及原始产物，回放和正式交付目录均不入版本。

源回放目录为实施工作区 `outputs/design/group_form_scale_ifc/family-first-v4-20261130-checked-{full,auto,labels}`。最终交互原位图、双矩阵和静态 PNG/SVG 位于 `outputs/design/group_form_scale_view/family-first-20261130-delivery-*`。完整原位图目录的 `acceptance.json` 保存逐模式调用计数、时钟测量、实测范围、源和渲染文件哈希及对照数值。`browser_validation.json` 保存八页交互核对结果。完整模式的成员形态相似度范围为 0.973558–1.000000，构成相似度范围为 0.622244–1.000000。图例两项均使用固定的 0–1 量尺。

从实施工作区用 Pixi 重放指定源；`full` 增加 `--verify-exhaustive`。`labels` 和 `auto` 各用自己的输出目录。v4 继续接收既有 K／角度／种子参数以适配 runner 合同，试算形态由连续水平转角和四阶面积矩给出。

```powershell
pixi run python scripts/design/group_level/run_group_form_scale_ifc.py --ifc $sourceIfc --output-dir $newDirectory --all-groups --up 0 0 1 --up-source 'Source common world vertical, matching accepted Form + Scale plan' --sample-count 32 --yaw-steps 8 --sampling-seed 11 --point-validation-tolerance 1e-10 --transport-tolerance 1e-9 --transport-max-iterations 10000 --rectangle-area-relative-tolerance 1e-10 --dimension-tolerance-m 1e-6 --output-version 4 --numeric-mode full --verify-exhaustive
```

归档补查到一款可用于单件对照的 `ExampleChair`。两份四椅 IFC 字节相同（SHA-256 `a7a3556c31e6e24fb972f508723374170f01b6082bcc159c2a21e31f854d4673`），来自同一 Rhino 实例化示例的四个朝向。四件都通过原 Analysis 三角面、单位和摆位认证，源关系只有一个通用 IFC 组。用 v4 方法复算得到同型号最大形态距离 `9.55×10⁻⁹`。取 `Chair_E`，它与指定源 NormalChair 的形态距离为 `0.02274`，两者实测 H/L/W 分别约为 `0.779/0.571/0.556 m` 和 `0.752/0.510/0.493 m`，构成一个形态较接近而尺寸有差的实物对照。

另三份 Rhino IFC 都来自同一 `testRoom-0916.3dm`，三份 Analysis 替身清单字节相同。选其中 `standard-rhino.ifc` 按原 Analysis 读取 95 件，以水平包围范围中心作一对一对应，匹配后仍为指定场景的三族 44／14／37 件。对应中心距离中位数约 0.045 毫米，最大约 160 毫米，四阶形态距离最大 `0.01102`。这些是同一场景两个导出版本的对照。其余核对的 IFC 中，`exampleChair.ifc`、`live-rhino-source.ifc` 和 `order-analyzer-live-visualarq-grid.ifc` 的 4／3／1 件家具均无 Analysis。清单、原始尺寸和对应明细见完整原位图目录的 `calibration_inventory.json`、`calibration_four_chair_probe.json` 和 `calibration_rhino_geometry_probe.json`。

正式实物量尺仍待补齐。指定场景的形态分集中在约 0.974–1.000，已有一个椅桌形态距离小于两款椅子间距离的对照。新增的 `ExampleChair` 只增加一种外形。正式排序、量尺和构成边权仍需要更多有合格 Analysis 的真实型号，以及隐藏族标签的外形盲比。[实物形态专项](../group-form-scale-real-furniture-shape-audit.md)

<a id="label-priority-audit"></a>

## 标签优先设计的达成度核查（2026-11-30）

核查范围包括当前工作区的 IFC 输入、发布内核、表面积分原型及实际平面读取路径。[现行计划](../../superpowers/plans/2026-11-24-group-form-scale-implementation.md#label-priority)

- 以既有源清单的 SHA-256 校验原 IFC4 文件，再按保存结果里的 GlobalId 读回 37 个组、95 个成员和三个型号对象。95 件均为 `IfcFurniture`，`ObjectType` 全为 `chair`，实例 `PredefinedType` 全为空。三份 `IfcFurnitureType` 的名称均为 `ChairType`、`PredefinedType` 均为 `NOTDEFINED`，但三个 `type_ref` 各自不同。既有型号目录中，37 件为 `TABLE_StandardCaffeeTable`、44 件为 `CHAIR_CozyChair`、14 件为 `CHAIR_NormalChair`。37 个组都为 `IfcGroup`，`ObjectType` 均为 `furniture_group`。这些通用类和冲突字段无法做本场景的椅子／桌子大类判断。[源清单](../../../outputs/design/group_form_scale_ifc/real37-20261125-semantics-run/source_manifest.json)
- 通过 IFC 属性关联和类型关联逐件核对 95 个成员。`OM_Layout.TypeFamilyId` 有三个值，`CHAIR_CozyChair` 44 件、`CHAIR_NormalChair` 14 件、`TABLE_StandardCaffeeTable` 37 件。它们和实际类型对象的 `GlobalId` 一一对应。导出代码也按 `type_family_id` 创建类型对象。37 组按族计数得到三种组合，对应 14、16、7 个摆放组。`OM_Layout.FunctionalRole` 均为 `chair`。[导出代码](../../../test/bim/export_rhino_source_ifc.py#L437)
- 从相同 IFC 的原组成员关联逐一核对 37 组。`IfcGroup.Name` 的三个取值与实际族数量构成一一对应。`1CozyChairAndTable` 对应 C01 的 16 组，`2CozyChairsWithTable` 对应 C02 的 14 组，`2NormalChairWithTable` 对应 C03 的 7 组。各组的 `OM_Layout` 只含 `GroupRole`、`MemberCount`、`SourceGroupId` 和 `SemanticStatus`。`SourceGroupId` 在 37 组中各不相同，直接 IFC 分类关联为 0。计划以实际成员的族和件数作为构成判据，源组名用于展示及交叉核对。[组导出代码](../../../test/bim/export_rhino_source_ifc.py#L508)
- 证据包以 `type_ref` 和已认证的 `variant_ref` 计算完整规格构成，展示层按完整 `type_ref` 件数生成名义组合。666 个组对中，232 对族组合相同且完整规格为 `unknown`，434 对族组合不同且完整规格为 `different`。当前 IFC 输入已带 `type_ref`，显式 `TypeFamilyId` 尚未进入证据包的匹配输入。[IFC 输入](../../../scripts/design/group_level/run_group_form_scale_ifc.py#L295) · [证据包分类](../../../features/group_form_scale.py#L540) · [展示目录](../../../scripts/design/group_level/form_scale_display_semantics.py#L89)
- 原型按面积矩和连续水平转角计算成员距离，随后用等成员权重计算组形态距离。构成分的匹配权重是 `(1 − 原型成员距离) × 实测尺寸倍比几何均值`，配对合计除以较大组的件数。组合时未使用标签。原型与发布包的组对 ID 集合完全一致，均为 666 对。二者的缓存分别按原成员、成员对或保存输入身份复用，尚未按经过确认的跨实例等价输入复用。[原型配对](../../../scripts/design/group_level/probe_group_form_scale_surface_moments.py#L191) · [发布内核](../../../features/group_form_scale.py#L573) · [全场原型收据](../../../outputs/design/group_form_scale_acceptance/shape-stability-20261130/surface-moments-exploration-v3.json)
- 现有平面图按参照与目标原组 ID 读取已发布组对，显示原位投影上的旧 DF 或完整规格类别。以 G01／G02 为例，图面数据的 DF 为 0.079827、完整规格构成为 `different`。四阶原型收据另有形态距离 0.007692 和未计标签的构成试算 0.666666。平面读取路径尚未消费原型的两个值。[发布渠道](../../../features/group_form_scale_evidence_package.py#L248) · [原位平面读取](../../../scripts/design/group_level/view_group_form_scale_plan.py#L139)
- 用已保存的真实 Analysis 源面在发布内核中重跑 G07／G01（同族构成）和 G07／G28（异族构成）。两次均调用 6 次成员采样及 9 次成员形态比较，两组对的完整规格结论分别为 `unknown` 和 `different`。对全场保存结果按组标签拆分，232 个同标签组对有 1,488 条成员关系，434 个异标签组对有 2,898 条。4,386 条成员形态均已计算且对应不同的成员对。整个证据包命中缓存时能跳过内核，冷路径的复用键只识别同一原成员对。[发布内核](../../../features/group_form_scale.py#L573) · [原始证据缓存](../../../features/group_form_scale_evidence_package.py#L614)

运行 `pixi run pytest -q test/test_group_form_scale.py test/test_group_form_scale_evidence_package.py test/test_group_form_scale_display_semantics.py test/test_group_form_scale_ifc.py`，145 项全部通过。现有测试覆盖当前证据合同和渲染数据。族身份接入、同族优先配对和新版双分数发布对应计划中的待实现验收项。平面位置沿用既有投影证据。

## Type / nominal composition / placement instance correction — 2026-11-25 (verified delivery)

User identified that the real plan appears to classify a few repeating furniture
types into many classes, and explicitly authorized a code correction across the
affected flow. Work continues in the same task-owned jj workspace. Parent is
`b64320c8c43f38bf69b6e174aba828fe95695b1c`; initial empty change `zurqnqtk`,
commit `2d530d2f`. Installed jj is verified and its commit help inspected. Root
remains sole version writer; no remote push, merge or cleanup is authorized.

Source findings: 37 original group instances, 95 original member instances;
three nominal type refs (37 tables, 44 Cozy chairs, 14 Normal chairs); three exact
type/count compositions (16 one-Cozy+table, 14 two-Cozy+table, 7 two-Normal+table).
All 95 effective variants are absent. G labels are assigned by sorted original
group ID in the reader, not by a clustering algorithm. Some older sample and
dimension views color identity by group-local member index, causing the same
type to receive different identity colors. A shared source-bound display catalog
and all four renderer updates repair that inconsistency.

Ruling: nominal types and nominal type/count compositions may be displayed from
existing exact refs without adding a geometric classifier or changing public
analysis targets. Unknown effective variants stay unknown, and display metadata
never overwrites existing numerical or categorical publication. Audit the
production composition path separately before deciding whether it needs a fix.

Production audit decision: `_composition` returns false `unknown` when member
counts match and all nominal type refs are known but their multiplicities differ,
solely because effective variants are absent. Root authorizes the minimal proof
of difference before the qualified effective-variant equality branch. Same type
with missing variants stays unknown. The real fixture has 98 such pairs; expected
fresh outcomes are 434 different / 232 unknown / 0 same. Package output function,
observation schema and composition scale advance to v3 to invalidate old raw
cache reuse. Numeric algorithm/sampler/scales remain unchanged. Audit implements
and self-tests this repair, then replays saved source envelopes without IFC
access into `real37-20261125-semantics/`, with exact old/new numeric/state checks.

Delegated ownership: `audit_visuals` audits the production path and implements
the shared helper/tests; `viewer_charts` owns both viewers; `static_figures` owns
both plot scripts. Their write sets are disjoint. Static independently accepts
the helper; audit independently accepts the renderers. Root reviews evidence,
maintains documentation and performs only accepted local version operations.
Visual: required for the actual-plane type/combination views and legibility.
Implementation and technical acceptance are complete; no user acceptance is inferred.

Fresh all-group execution succeeded in
`outputs/design/group_form_scale_ifc/real37-20261125-semantics-run/` with 37
placement groups, 95 members, 666 pairs and 4386 member rows. The package
published 434 `different` and 232 `unknown` composition conclusions, with no
`same` result. The source IFC was unchanged and the warm replay skipped the
kernel. The saved-source replay in
`outputs/design/group_form_scale_ifc/real37-20261125-semantics-replay/` read
only retained source envelopes, rejected the legacy v2 cache, made one cold
kernel call, made zero warm calls, and proved all geometric readings, original
source observations, and canonical B/A relations exact. The prior delivery
directory stayed byte-for-byte unchanged.

The independent renderer audit is
`outputs/design/group_form_scale_acceptance/semantics-20261125/independent-renderer-audit-v2.json`.
It verifies all published quantities and states, all 37/95 identities, all
666 pairs and 4386 relation rows, the actual-plan geometry membership, and the
v3 display counts. Root inspected the result reader, actual-plan viewer and
static gallery in the browser. The earlier interrupted replay log is retained
as history; the corrected receipt is
`saved-source-replay-acceptance.json`.

Root accepted the task-owned local jj checkpoint at commit
`3cfefd37ce179af8c9053412ba2258f0686d32c0`
(`fix(form-scale): separate nominal types from placement instances`). The
workspace is clean after that checkpoint. No push, merge, mainline integration,
or workspace cleanup was performed.

## Workline and authority

- Date: 2026-11-24, Europe/Berlin. User authorized readiness self-check, implementation design and code.
- Workspace: `form-scale-context-research-20261123`, `D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/form-scale-context-research-20261123`.
- Design base accepted locally: change `pxuwxzwpyyly`, commit `ffdd59815c78`.
- Implementation start: change `wruvwttlqlny`, commit `7a823f6a912b` (empty at start). Parent main integration: `e7650fa44b3a9426cddb02cccc318433b47884f7`.
- Version writer: root only. Existing task-owned workspace is suitable; no push/merge or deletion. jj installed help inspected. Read-only revision views use `--ignore-working-copy`; actual candidate files/hashes separately establish bytes.
- Environment confirmed through Pixi: SciPy 1.17.1, Shapely 2.1.2, NumPy 2.4.3; Python remains locked to 3.12.13.

## Readiness and coverage assessment

`form_scale_readiness`: PASS, no unresolved semantic/main-algorithm blocker. Form difference need not be labelled repeated/non-repeated. Finite sampling fidelity and real discrimination remain validation limits, not a reason to restart design.

This is an assessment against existing artifacts, not execution of formal Spec Kit commands.

| Task(s) | Shared boundary / self-consistency check | Result |
| --- | --- | --- |
| 1 | Tests and implementation both use mean Euclidean assignment, full balanced member mass, Body dimensions and independent quantities | Consistent; no hidden solver controls |
| 2 | Tests and files use the same Task 1 types and result keys; source adapter resolves facts without scoring | Consistent; no framework/model change |
| 3 | Real run consumes Task 2 entry and records explicit actual recipe, scope, hashes and view | Consistent; subset smoke is not whole-scene/aesthetic acceptance |
| 1→2 | MemberBody/FormScaleRecipe/calculate result keys declared before dispatch | Same signatures and ownership |
| 2→3 | run_group_form_scale_package and native neutral Body handoff | Same input/context/source responsibilities |
| 1→3 | Mathematical controls vs actual IFC proof | Kept distinct; real placement uses actual source view |

Root interpretation: user authorization supersedes generic skill pauses for another execution-method approval. Project workflow/jj guidance supersedes skill Git/worktree commands and automatic workspace deletion. Independent read-only explorers are not implementation writers.

## User-directed source correction — 2026-11-24

The user requires sampling the existing multi-part substitute, never original
Body geometry. The [v2 contract](../../superpowers/specs/2026-11-24-group-form-scale-output-numerical-contract.md)
now owns that source and its explicit retained-overlap measure. Historical Body
results/acceptance below remain valid only for their original source contract.
Current correction uses the same task workspace, parent `6cee46c3`, working
change `zkmnysxx` (initial empty commit `36080f58`); root is sole version writer.

Root read-only parsed the designated unchanged IFC: all 95 furniture Analysis
representations are Tessellation with one IfcPolygonalFaceSet each. Selected two
groups' tables have 120 coordinates/96 triangular faces; chairs 696/792.
`Closed=None`; source-index-connected surface fragments are not inferred solids.
Inspection: `outputs/design/group_form_scale_ifc/proxy-source-inspection-20261124.json`.
Independent read-only source reviewer agrees: direct proxy-surface sampling
satisfies this correction without a Boolean framework, provided overlap/internal
surface mass and substitute-only extents are explicit. It does not certify a
small overlap effect or union boundary. That inspection preceded the corrected
implementation and fresh run recorded next.

## Corrected Analysis candidate and actual run

All seven corrected implementation/test files are frozen in
`outputs/design/group_form_scale_acceptance/proxy-v2/candidate-sha256.json`.
Kernel: `7017581514fde5d6879221b5d506aec036e6f1cafcd954bef5d6841f20f6878c`;
scene input: `5c6a37aeb4ae02117fa8a74945b787314394a3c8a83fd61c02912ff77949bb78`;
package: `9e062e9c0aa9f644908f591d983fc4d691d7f306d50fda5e5e6ca3ae2e6f8f2f`;
runner: `6070f17f5c27eaa313af9b67dc91617c1046760777a6efdec716310d1b2430cc`.

Root ran `pixi run pytest test/test_group_form_scale.py test/test_group_form_scale_evidence_package.py test/test_group_form_scale_ifc.py -q`:
**122 passed in 4.29s**, exit 0, on these frozen bytes. Implementer slices were
42 kernel / 51 package / 29 runner tests. Independent kernel review separately
ran 42 tests and gave SPEC PASS / QUALITY PASS; its JSON/log/diff are in the same
`proxy-v2` acceptance directory. The three new kernel controls show retained
internal-surface mass can change form with unchanged extents; dimensions preserve
source vertices from removed exact-zero faces; identities are updated. Shared
framework/adapters/dependencies are unchanged, so the prior 186 shared-interface
regressions retain their scope; they are not claimed as newly executed.

Fresh designated-source run, exit 0:
`outputs/design/group_form_scale_ifc/smoke-20261124-analysis-proxy-v3/`.
The command uses `--group-limit 2 --up 0 0 1 --up-source` with the explicit saved
IFC context axis explanation, `--sample-count 128 --yaw-steps 36 --sampling-seed 20261124`,
`--point-validation-tolerance 1e-10 --transport-tolerance 1e-9`,
`--transport-max-iterations 10000 --rectangle-area-relative-tolerance 1e-10`
and `--dimension-tolerance-m 1e-6`. Its output log is
`outputs/design/group_form_scale_acceptance/proxy-v2/real-run-root.log`; recipe
and source facts are saved in `report.json` / `source_manifest.json`.
It selects the same two original groups, five members and six complete member
rows. K=128, M=36, seed=20261124; tolerances/budget remain the explicitly supplied
uncalibrated engineering recipe from the Body trial. Only Analysis source geometry
is extracted and sampled. H/L/W are computed substitute extents; no real distance
was supplied, so spatial context stays unavailable. DF=`0.07982685852243544` is
one reading of the saved proxy-surface measure, not an architectural classification
or an estimate of the effect of overlap. Old Body DF values are not substituted.

Single run: parse/extraction **11.4379442s**; cold package **0.5677641s**, kernel1;
warm **0.3766184s**, kernel0, cache hit with identical payload. Package times exclude
extraction/hash/plot work. These are observations for this source/scope/recipe,
not a general speed ratio or a controlled Body-versus-proxy benchmark.
Source SHA256 remains `1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`,
408618044 bytes; pre/post identities match.

Root directly viewed `analysis_samples_plan_side.png`: selected Analysis vertices,
world/metre sample crosses and substitute extent table agree spatially for the
actual two groups. Its SHA256 is
`7425c05563fa7a0ce824fcd80849d7211705c6e6fc237d57786ca74ebaf5b192`.
The abstraction is visible; this picture is not proof of complete source-face
coverage or a small overlap effect. Independent whole-source/artifact acceptance and fresh code review now pass.
Prior Body output directories and failure evidence are preserved.

## Corrected source acceptance — root accepted

The independent source reviewer parsed the designated IFC once and used Fraction
source-face accounting and its own recursive placement. All five selected Analysis
parts match **every full saved vertex and retained triangle**; all **640 samples**
lie on the selected source surfaces and reproduce the declared recipe. Independent
H/L/W, all six cF/yaw-assignment objectives and the full equal-member transport
agree. An independent 3×2 capped-greedy vertex solve gives
DF=`0.0798268585224352`, consistent with published `0.07982685852243544`.
Actual warm replay is fresh, skips the kernel, preserves payload and cache bytes;
source SHA remains unchanged. Its real-source verifier exited 0 on its first run
(~14.52s), with evidence under `proxy-v2/source-numerical-independent.json` and
associated logs. The reviewer separately ran 80 package/runner tests and reuses
its already verified 42-test kernel slice. See
[corrected independent acceptance](group-form-scale-proxy-independent-acceptance.md).

A fresh code reviewer independently returned **SPEC PASS / QUALITY PASS** with no
blocking findings for all seven frozen files, reran **122 tests in 4.13s**, and
verified all hashes. Log: `proxy-v2/code-review-focused.log`. Reviewed numerical
ASTs retain the existing yaw/point-assignment/equal-member-transport semantics;
source selection, qualified ownership, versioning and descriptive source meanings
are the intended correction. Root also verified every one of the 14 frozen code/
test/run-artifact hashes and all changed production functions' English docstrings.

Root accepts the bounded correction after these independent gates. No new Boolean
union, detailed-Body equivalence, overlap-smallness, full37 architectural or recipe
calibration claim follows. The user's selected proxy is the sampling target;
retained-overlap representation dependence is part of the published meaning.
Accepted local correction: change `zkmnysxxlqxzmuxpoxwzvmlkrxkwrozr`, commit
`37acea88a928b283c2e79067c111f009499f5eec`
(`fix(form-scale): sample existing Analysis substitutes and preserve source overlap semantics`).
Root alone wrote this local checkpoint after confirming all 14 frozen code/test/run
hashes and independent acceptance SHA256
`5b2d22bd269e669d06f2445db2f98d626f997af89bd33f1c8765cf38765ba3ad`.
The following documentation-only checkpoint records this accepted version;
`codex/form-scale-context-research` advances locally to that checkpoint. No push,
merge, shared-master change or other-workspace write is part of this correction.

## Task progress

- Task 1: root accepts the frozen numerical kernel after [independent SPEC PASS / QUALITY PASS](group-form-scale-task1-independent-acceptance.md): 39 focused tests and 9 independent arithmetic controls passed. [Implementation report](form-scale-task1-implementation-report.md) records RED/GREEN, the exact downstream interface and limits. Root readback matches kernel `7708cdf30e1cd5d8c06cb8ccc336f2437a0c817856ce3e53887dcd2b5b6f239e`, tests `44c118626caf20ed119068dc976c3966cc628ca9e190a8bcc2978d6e5387193a`, and acceptance record `f884505e29cc28914e2f9801330cbcd0027ed22c9de787636c4314f7dbdbe8d9`. Actual SciPy-bundled HiGHS is 1.12.0; standalone highspy is not this path's solver. Local accepted commit is recorded after the root version operation.
- Task 1 accepted local version: change `wruvwttlqlny`, commit `81b0c533` (`feat(form-scale): add verified Body form and dimension kernel`). Root was the sole version writer.
- Task 2: root accepts the repaired frozen adapter/package after independent **SPEC PASS / QUALITY PASS**, 75 focused tests and six additional independent controls. Change `quxuoutu`, initial empty commit `dcc048fe`, parent accepted Task 1 `81b0c533`; root remains the version writer. The initial 63-test candidate was rejected: unqualified non-null `variant_ref` escaped validation without meshes, and broad Body provenance refs were incorrectly treated as distance member IDs. Both findings are closed in the revised candidate. A transient Windows `os.replace` WinError5 in the first revised suite is retained in the independent logs; the unchanged failed test passed on retry and the final full 75-test suite passed. See [independent acceptance](group-form-scale-task2-independent-acceptance.md) and [implementation report](group-form-scale-task2-implementation-report.md). Root readback matches scene adapter `18e12f2603806bd1b798f916a0cc8a59cc1e57d2237e8eb20a2e2d39563d999c`, package `a49a564f7539dcb39d29ba1ca1807b7233811a5760a92bbd257022fcfe577164`, tests `356358c87043f808b076750cd4ab4a964301e7501003f289fcfd2d15a94f8667` and report `d9a03ee125a8423628a4a2d7f6475ea51042af6ca69fb3bf6898c8ad38ba9fb2`. Visual omitted for this metadata/cache/serialization slice. No shared framework/kernel/model changes.
- Task 3 historical preparation: `form_scale_ifc_runner_impl` was preparing only its separate runner/tests/report against the settled Task 2 API while Task 2 finishes. Numerical/source acceptance and accepted versioning remain dependent on Task 2. Root will use selected jj paths so unaccepted Task 3 bytes cannot enter the Task 2 commit. This bounded overlap avoids idle time; implementation writers have disjoint file ownership. A different source reviewer is independently deriving the five actual members' complete-Body world extrema from original IFC face coordinates and placements, without the kernel/native mesh producer.
- Task 2 accepted local version: change `quxuoutu`, commit `2e9551c5` (`feat(form-scale): publish verified source-bound descriptive evidence`). Independent acceptance record SHA256 `a89e85f2cab6c86be19aeba4f4e0bd5c37be7a670630aca6dcf30cd53f4887a7` matched root readback. Selected-path commit kept all unfinished Task 3 code/report/source-oracle documentation in working child `kuuywysn` (initial commit `b9e12469`). Actual IFC runner execution was authorized to start only after this acceptance.

## Shared regression and environment

Root ran `pixi run pytest test/test_field_core.py test/test_evidence_package_output.py test/test_evidence_package_parameters.py test/test_evidence_package_freshness.py test/test_evidence_package_readback.py test/test_package_analysis_context.py -q` in the task workspace. Initial result was 185 passed / one failure: the existing two-namespace subprocess import test assumes the checkout directory is named `order_analyzer`; this jj workspace has a different name, so `import order_analyzer` was unavailable. No source/test changes were made for this environment issue.

A task-only junction `outputs/design/group_form_scale_acceptance/namespace/order_analyzer` points to this exact workspace. With its parent supplied as the subprocess-inherited `PYTHONPATH`, the same command passed **186 tests in 7.12s**, exit 0. The original environment variable was restored. The retained log is `outputs/design/group_form_scale_acceptance/shared-regression.log`. Both namespace imports therefore resolve the current workspace bytes, not the main checkout.

## Acceptance limits

At ledger creation no IFC extraction or numeric run had occurred. Tasks 1–3 are now independently accepted within the bounded implementation contract. The first real Task 3 run remains rejected for form-source fidelity despite matching extrema: native near-vertex merging lost unique positive-area facets in three members. Retained `smoke-20261124` artifacts and independent `surface-coverage-check.json`/`surface-weld-diagnostic.json` record that failure; its DF is not accepted. The accepted bounded repair directly reads saved triangular Body, preserves all referenced vertices and declares exact zero-area/duplicate treatment. `smoke-20261124-exact-body-v2` passed complete source-array comparison for the selected five members. No kernel, package or shared adapter change was required for this finding.

Finite sampling fidelity, recipe calibration, complete-scene performance and architectural interpretation remain open. Existing Grid D/final-position and arrangement boundaries stay unchanged.

## Task 3 corrected candidate and root readback

The frozen candidate is `exact-body-source-triangles-world/v2`: runner
`8d22658aabecfa49a8f3a8903681825ec8a18e06e620f6f61c4ce2f80ac0ff91`,
tests `fa7292dbed3fe2c6ba69a4fbadb4500c257e71d1cbd4b3cc4f3cffa5e2dfb757`,
implementation report `438eebe4e4c530369f858ea3d6407436a0ec764303112683feb71af2517683f7`.
See [Task 3 report](group-form-scale-task3-implementation-report.md) for the exact
CLI, supported geometry, retained original-face accounting, before/after source
SHA and the old rejected candidate. Its frozen manifest is
`outputs/design/group_form_scale_ifc/task3_candidate_sha256_v2.json`.

Root ran `pixi run pytest test/test_group_form_scale.py test/test_group_form_scale_evidence_package.py test/test_group_form_scale_ifc.py -q`
in this workspace: **102 passed in 5.02s**, exit 0. Log:
`outputs/design/group_form_scale_acceptance/focused-final-v2-regression.log`.
The accepted Task 1/2 files and tests still match their original hashes; no shared
code changed after the 186-test shared regression, so its evidence is reused.

The corrected real run is
`outputs/design/group_form_scale_ifc/smoke-20261124-exact-body-v2/`:
2 original groups / 5 distinct members / 1 group pair / 6 member rows, all H/L/W
and cF computed. DF=`0.08965590589812986` is one uncalibrated descriptive reading,
not a repeated/nonrepeated judgement. Original member mass is 1/3 versus 1/2;
missing distance remains unavailable. K=128, M=36, seed=20261124 and all tolerances
are explicit engineering inputs. The fixed-point yaw-grid bound excludes
sampling, original export and solver error.

Single-run parse/extraction: 16.9118078s; cold package/cache: 6.0625760s with
kernel count 1; warm package/cache: 4.0845472s with kernel count 0, raw hit and
identical payload. Package times exclude extraction, hashing and plotting. They
establish the tested cache behavior, not a general speed factor.

Root directly viewed the new plan/side PNG: the first group visibly contains
two chair-shaped members and a round-table-shaped member; the second one of
each. Original IDs, sample overlays, explicit vertical range and metre H/L/W
table are legible. This verifies the depicted source/sample placement, not
surface coverage by sight or semantic function from shape. PNG SHA256:
`f51c718e66c86f0bb74f2918641cc518f7d5181be6a65a34c8a117fe8878f482`.

## Final independent acceptance and local version

[Final independent acceptance](group-form-scale-task3-independent-acceptance.md)
returns **Task 3 and Tasks 1–3 whole bounded implementation SPEC PASS / QUALITY PASS**.
The reviewer actually ran 27 runner tests; independently derived exact source
surface accounting with Fraction arithmetic; compared every saved full world
vertex and retained triangle; checked all six rows, dimensions/ratios, full member
mass, DF objective, finite JSON, source identity, raw replay and the actual new PNG.
It reuses unchanged Task 1/2 acceptance rather than claiming new arithmetic proof.
Acceptance record SHA256:
`3a4032a3649bc90f9b17ef2305af5b3e0c58b913a734998f91b67966f9268441`.
The first verifier manifest-key error and old native failure remain in separate
retained logs; successful artifact verification is `exact-body-v2-artifact-check-final.log`.

Root's immediate precommit readback matched all 18 candidate/evidence/artifact
hashes. Accepted Task 3: change `kuuywysn`, commit
`5fd6bc645b643200bfd1f75dbdb371948d04b683`
(`feat(form-scale): verify exact IFC Body source and executable runner`).
Selected-path commit preserved the eight root status/design documents in child
`sxwvnoor` (initial commit `ab863381`) for this final convergence checkpoint.
No push, merge, shared-master change, other-workspace write or deletion occurred.

The architecture map/memory, index, existing master `.6c`, plan and research §8
now distinguish this accepted first implementation from calibration/full-scene
architectural acceptance. Master `.6c` stays open; arrangement and Grid position
remain paused. Newly added local implementation links resolve. A wider scan found
four historical artifact links absent from this isolated workspace; root confirmed
all four already occur in the accepted parent and did not rewrite their history.

No in-scope implementation blocker remains. Next work, if selected by the owner,
is actual-source sampling/yaw sensitivity and 37-group architectural interpretation,
not a restart of algorithm design or automatic implementation of another package.

## Actual delivery continuation — 2026-11-24

The user authorizes the next steps and explicitly points out that tests are not
the package's final deliverable. This continuation produces actual complete-scope
saved evidence and a readable group/pair view using the existing five-channel
API. It does not substitute test counts for semantic or visual acceptance.
No production algorithm, source choice, channel or threshold is changed.

### Bounded sampling and yaw experiment

`scripts/design/group_level/probe_group_form_scale_sampling.py` reuses the frozen
two-group/five-member exact source envelopes in the accepted proxy-v3 raw cache.
The cache/source manifest hashes are checked before reconstructing the existing
MemberGeometry inputs; no Body is read, no IFC is parsed for geometry, and no
placement is replayed. Original IFC pre/post hashes match. Existing kernel
execution covers all six member rows in each of 14 explicit recipes:

```powershell
pixi run python -B scripts/design/group_level/probe_group_form_scale_sampling.py --input-dir outputs/design/group_form_scale_ifc/smoke-20261124-analysis-proxy-v3 --accepted-manifest outputs/design/group_form_scale_acceptance/proxy-v2/candidate-sha256.json --output-dir outputs/design/group_form_scale_sampling/run-20261124 --sample-counts 64 128 256 512 --seeds 20261124 20261125 20261126 --yaw-steps 36 72 144
```

Execution exits 0. Baseline K128/M36/seed20261124 exactly reproduces accepted
DF=`0.07982685852243544`. Across three seeds at M36:

| K | Observed DF minimum–maximum | Observed range width |
| --- | --- | --- |
| 64 | 0.076512–0.097655 | 0.021143 |
| 128 | 0.074554–0.084909 | 0.010355 |
| 256 | 0.074356–0.080569 | 0.006214 |
| 512 | 0.071522–0.072283 | 0.000761 |

These are observed spreads for this one real pair, not certified error bounds,
monotone convergence or a full-scene calibration. The K512 mean also differs
from K128, so a narrower three-seed spread does not establish accuracy. H/L/W
are identical across all 14 runs (maximum difference 0m), as intended for full
proxy-derived extents. Fixed K128/seed20261124 samples have identical fingerprints
at M36/72/144: DF is unchanged, while one of six cF rows decreases by
`0.000582895` at M144. This does not certify other pairs' angle error.

The engineering K128/M36 recipe is retained for complete-scene exploratory
publication and browsing; small numerical gaps are not promoted to reliable
architectural ranks or repeated/nonrepeated classes. The experiment does not
isolate retained overlap/internal-face representation effects.

Artifacts: `outputs/design/group_form_scale_sampling/run-20261124/` contains all
14 per-recipe JSONs, `report.json` and the actually viewed
`sampling_sensitivity.png`. Script SHA256
`0e95ec58d43a99254548d464ec838eb1950294db5014fcd295e1db3af9ae17f6`;
report SHA256 `d892473bb04f9963402c81a194a2e2a05d56602b0d0138683b4b39e3eb5e9d2a`.
The script's functions all have English docstrings; root checked the saved run
count and baseline reproduction, reusing actual experiment evidence rather than
rerunning unchanged production tests.

### Complete original-group publication and readable delivery

The unchanged accepted runner was executed on all original groups:

```powershell
pixi run python -B scripts/design/group_level/run_group_form_scale_ifc.py --all-groups --output-dir outputs/design/group_form_scale_ifc/real37-20261124-analysis-k128m36 --up 0 0 1 --up-source 'Designated IFC context #8 world axis; explicit user-selected horizontal layout frame' --sample-count 128 --yaw-steps 36 --sampling-seed 20261124 --point-validation-tolerance 1e-10 --transport-tolerance 1e-9 --transport-max-iterations 10000 --rectangle-area-relative-tolerance 1e-10 --dimension-tolerance-m 1e-6
```

Exit 0; log `outputs/design/group_form_scale_acceptance/real37-20261124-run.log`.
Actual source selection is `all_groups=true`: **37 original groups / 95 members /
666 group pairs / 4386 member rows / 12160 samples**. Every DF and cF row is
computed. All member rows equal the sum of the complete n×m products over the
666 original group pairs. Source SHA remains
`1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`.
Root checked the source selection, complete counts, all DF states/ranges and
unchanged source identities against the saved report, facts and manifest.

DF minimum=`1.3677380376379934e-15`, maximum=`0.3212331677642545`,
median=`0.07982671491348847`. These describe this saved representation/recipe;
they are not repeat/nonrepeat cutoffs. Channel counts/statuses are:

- `group_description`: 37 computed.
- `composition_comparison`: 336 computed / 330 partial; unknown effective
  variants remain unknown even when nominal types/counts are present.
- `group_member_form_difference`: 666 computed.
- `member_form_scale_relations`: 666 computed, all 4386 rows retained.
- `spatial_context`: 666 not_available because no actual distance input was supplied.

Observed source parse/extraction=18.0171s; cold package/cache=141.0062s;
warm package/cache=23.0524s with **kernel calls=0**, fresh hit and identical
payload. This is one actual full-scope run, not a speed benchmark or proof of
an optimized production memory budget. `raw_output.json` is 326826110 bytes and
`raw_cache.json` is 174235774 bytes; the standalone view embeds only the facts
needed to read the results. The existing runner's generic `scope_limit` string
still calls the run engineering smoke/not whole-scene calibration. The actual
selection and counts above establish complete authored-group scope; neither
that string nor all-group execution establishes architectural calibration.

The saved delivery includes raw output/cache, source/input/report/view manifests,
and a full source/sample PNG in the new real37 directory. Prior Body/proxy-smoke
and failed artifacts are retained.

`scripts/design/group_level/view_group_form_scale_results.py` reads only those
published JSON artifacts, never geometry/IFC or another package. It generates
`outputs/design/group_form_scale_view/real37-20261124/index.html` using:

```powershell
pixi run python -B scripts/design/group_level/view_group_form_scale_results.py --input-dir outputs/design/group_form_scale_ifc/real37-20261124-analysis-k128m36 --output-dir outputs/design/group_form_scale_view/real37-20261124
```

The standalone HTML offers all group pairs, fixed 0…√2 DF matrix, same-scale
plan/side sample displays, original count/type/unknown facts, every member cF,
both H/L/W endpoints in metres and B/A ratios, plus saved equal-member masses/
transport-plan explanation. Transport does not imply unique furniture identity.
No threshold, winner, quality score or new distance is computed in the view.
Sample plots preserve within-group placement but translate groups for layout;
they do not show between-group distance or exact substitute boundaries.

The view implementer compared **219300 scalar fact fields**, all member IDs,
all 4386 rows, 12160 points, 666 transport plans/masses/uniqueness states and
composition/spatial facts with the original raw output. Every pair retains its
n×m rows. Finite JSON, JavaScript `node --check` and Python function docstrings
pass. `view_receipt.json` records input hashes and coverage.
Viewer script SHA256=`329eec144f6f5e21ce4d03b2a2ef2e5184018b43cb3d92763768b93e47740ebb`;
HTML=`892f3b57519fb74ad71f51737a1e32d7743cb56da99414dc02a657fa54453444`;
receipt=`2c7bbf5f80397cf99e9540eac48959dbba810083b82a620017ace275daee0b0a`.

**Browser visual review remains uncompleted.** The local server returned HTTP
200 but the in-app browser encountered a connection reset; Computer Use then
stopped because it could not verify whether the current browser URL was allowed.
Root did not bypass that boundary or claim the page was seen/accepted. The
self-contained HTML is retained for local opening. The temporary server was
stopped. This transport/UI limitation does not invalidate the saved numerical
and source-to-view data checks, but those checks do not replace visual review.

Current usable delivery is the callable raw evidence package plus full-scope
saved results and the readable artifact. Final architectural/user visual
acceptance, sampling/overlap calibration and actual spatial-context connection
remain separate open work. No production code/dependency/shared model changes,
Grid position, arrangement, remote push or mainline integration occurred.

## Four result-chart delivery correction — 2026-11-24

Resume point: the user asked whether the cited image and four promised result
views actually exist. Read-only audit found the source/sample PNG exists, but
the old reader has only a folded DF SVG, A/B sample panels and numerical tables.
Composition matrix, all-group description overview and member relation charts
are missing. Earlier statements that imply all four were visually delivered
are superseded by this finding.

Workline: jj workspace `form-scale-context-research-20261123`, absolute path
`D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/form-scale-context-research-20261123`.
Base `6a682d58dcd1024d3e73d1509d7825ea33727c28`; initial current change
`loxkxwovwmmxoprzuokrzosmktlloltu`, commit `ee267e8ff57e029c50edf54c39c9fb7f2dea4910`.
Root is the sole version writer. Installed jj help checked; initial read-only
status was clean. Reuse this task-owned workspace; preserve all prior outputs.

Task briefs and assertions are appended to the existing implementation plan.
Root maintains architecture and delivery, separate agents implement independent
static and interactive display files, and a third agent independently accepts
the final bytes. Visual required: inspect all four chart types and actual pair
switching. No source IFC/metric/distance computation, package changes, field
implementation, Grid-position iteration, push, merge or workspace cleanup.

### Delivered charts and independent acceptance

Static figures are generated from the old authenticated `published-data` JSON
and receipt, preserving previous files:

```powershell
pixi run python -B scripts/design/group_level/plot_group_form_scale_results.py --view-dir outputs/design/group_form_scale_view/real37-20261124 --output-dir outputs/design/group_form_scale_view/real37-20261124-figures-v2
pixi run python -B scripts/design/group_level/view_group_form_scale_results.py --input-dir outputs/design/group_form_scale_ifc/real37-20261124-analysis-k128m36 --output-dir outputs/design/group_form_scale_view/real37-20261124-visible-v2
```

Both commands exit 0. The static directory contains four PNG/SVG types:
`df_matrix`, `composition_matrix`, `group_description_overview`, and
`member_form_scale_detail`; it also contains a four-panel `delivery_preview.png`,
an HTML gallery, exact `source_values.json` and `figure_manifest.json`.
The static member figure shows all six rows of the first canonical G01/G02
pair; the interactive member chart and tables cover all 666 saved pairs.
The first static-render directory is retained as iteration history; final
delivery is the `-figures-v2` directory above.

Frozen script SHA256:

- Viewer: `aae9920db055a3f93af13f929566c617b522b14531d1b99def122d7da6ee52fe`.
- Static exporter: `e23bb7abe6b014a861306ac91f8df36265841df0dbc6d195e3e4006898db24ad`.
- Final HTML: `75595d6e758a5783dfa814582ffcc9ec832f6a1df1721709c231c0e48a983569`.
- Static manifest: `7aaea33283483c01bf9d41ae3571ff6338808d2a85594f4cf80566907b02942f`.

A different agent actually ran:

```powershell
pixi run python -B outputs/design/group_form_scale_acceptance/visual-20261124/independent_acceptance.py
```

Cwd is this workline; environment is Pixi Python 3.12.13. Exit 0, explicit
**SPEC PASS / QUALITY PASS**. `independent-report.json` and
`independent-acceptance.log` in the same acceptance directory record:

- Exact new/old embedded facts and exact static facts: 37 groups, 95 members,
  666 pairs, 4386 rows, 12160 samples and 219300 member quantity fields.
- All 2738 matrix cells (two 37×37 matrices), original labels, missing states
  and unpublished diagonals. Composition remains 336 different / 330 unknown /
  zero same; mirrored cells do not double the reported pair counts.
- Actual Matplotlib artist values, fixed DF/cF 0…√2, all PNG/SVG dimensions and
  hashes, Python function docstrings, JS syntax and display-only imports.
- Actual JS execution for all 666 member charts / 4386 rows, 285 member H/L/W
  dots, pointer/keyboard pair choice and missing-quantity controls. This is
  an independent DOM harness, not a browser-visual claim.
- Twelve protected core/runner/source/cache/old-output files remain unchanged.

Root independently re-read the report and both final script hashes. Root
viewed the static four-panel preview and full member chart, then actually
opened the gallery and interactive view in the in-app browser. All four
gallery images loaded with nonzero native sizes. The rendered interactive
DF/composition matrices and group overview were inspected; selecting G01/G04
updated the member plot/title/table from six to all nine rows. Browser DOM
confirmed 666 pair options and 1332 selectable cells per mirrored matrix.
The local server initially had connection resets; restarting the same
loopback-only server with HTTP/1.1 resolved delivery and the final visual
checks succeeded. Both final browser tabs are marked as deliverables.

`root-browser-visual-check.json` records the observed UI outcome separately
from the independent numerical report. Root is the sole local version writer;
the accepted jj identity is recorded after checkpointing in
`outputs/design/group_form_scale_acceptance/visual-20261124/local-checkpoint.json`.
No production package, saved numerical result, source IFC or dependence was
changed. Spatial contexts remain unavailable. Sampling calibration,
architectural interpretation, new reference-field implementation and user
visual acceptance are not claimed by this display delivery.

## User correction: actual model-plan overlay, 2026-11-24

The user clarified that results must be visualized directly on the real model
plan. The preceding statistical-chart delivery did not satisfy this goal;
its SPEC/QUALITY verdicts cover those charts only.

Continue the same task-owned jj workspace
`D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/form-scale-context-research-20261123`.
Base `26ac9556a93129eb96a32315a3f7522bf6393d7b`; initial empty change
`wqllylmn`, commit `045b12e1`. Root remains sole version writer. Installed jj
help was inspected; no Git fallback, remote push, merge or cleanup is needed.

Implementation brief: add only three design scripts, a geometry JSON, actual
plan PNG/SVG and an interactive SVG plan in `real37-20261124-plan/`. Inputs are
the authenticated old viewer payload and complete world/metre Analysis meshes
saved in raw-cache source envelopes. No IFC reread or metric calculation is
needed. All original identities and placement are preserved; triangle projection
and union only construct display footprints, not a new metric or sampling source.
One explicit original reference controls the existing DF/composition relation
colors. The plan also shows group descriptions and member H/L/W; selecting a
member relation highlights its real endpoints with saved cF/canonical B/A.

Visual: required, to establish the actual shared model plane and readable
placement of result overlays. Independent source reconstruction, exact values,
protected-byte checks and actual browser/image inspection precede completion.
The independent verifier has frozen 31 protected paths and independently read
37 groups / 95 members / 36,744 world vertices / 39,744 source triangles.
No threshold, distance, interpolation, group-average score or new reference-field
package channel is introduced. Grid position stays paused.

### Final model-plan implementation and acceptance

Executed in this workline with Pixi Python 3.12.13 (all exit 0):

```text
pixi run python -B scripts/design/group_level/form_scale_plan_geometry.py --input-dir outputs/design/group_form_scale_ifc/real37-20261124-analysis-k128m36 --view-dir outputs/design/group_form_scale_view/real37-20261124 --output-dir outputs/design/group_form_scale_view/real37-20261124-plan
pixi run python -B scripts/design/group_level/view_group_form_scale_plan.py --view-dir outputs/design/group_form_scale_view/real37-20261124 --geometry outputs/design/group_form_scale_view/real37-20261124-plan/plan_geometry.json --output-dir outputs/design/group_form_scale_view/real37-20261124-plan
pixi run python -B scripts/design/group_level/plot_group_form_scale_plan.py --view-dir outputs/design/group_form_scale_view/real37-20261124 --geometry outputs/design/group_form_scale_view/real37-20261124-plan/plan_geometry.json --output-dir outputs/design/group_form_scale_view/real37-20261124-plan
pixi run python -B outputs/design/group_form_scale_acceptance/plan-20261124/independent_plan_acceptance.py
```

The geometry/viewer generation commands and independent Node/artist execution
are recorded with their exact arguments in the acceptance directory logs and
receipts. Complete geometry is read from `raw_cache.json` source envelopes,
authenticated against the accepted publication. No IFC reread is needed.
37 groups / 95 members / 36,744 world vertices / 39,744 source triangles match
the independent source reconstruction exactly. Projection is `(world-origin)`
against the declared basis once, with zero coordinate delta and zero projected
union symmetric difference. All 70 holes survive. Matplotlib nonzero fill uses
robust ring orientation rather than cancellation-prone world-coordinate area.

New artifacts in `real37-20261124-plan/`:

- `df_plan.png/svg`: full original furniture plan, existing DF against G01,
  fixed 0…sqrt(2), reference itself explicitly unpublished.
- `composition_plan.png/svg`: same plan with published categories and unknown.
- `group_description_plan.png/svg`: original group/count labels and individual
  published member H in metres; complete H/L/W retained in the manifest.
- `member_form_scale_plan.png/svg`: real endpoints of canonical G01/G02 row 0,
  annotated H/L/W, cF and original B/A.
- `index.html`: interactive real plan, all four modes, 37 possible references,
  all 666 pairs / 4386 member rows, member selection, zoom and pan.
- `plan_geometry.json`, `plan_view_receipt.json`, `plan_static_manifest.json`:
  exact geometry, inputs and outputs bound by content hashes.

Independent final **SPEC PASS / QUALITY PASS** is recorded in
`plan-20261124/independent-plan-report.json` and
`independent-plan-final-readable-labels.log`. Actual checks include 380
Matplotlib member paths (95 per image), all four sets of 70 hole windings,
all static facts and hashes, 7030 reference/mode fill checks, all 666 canonical
pairs in both reference directions, all 285 member dimension fills and 3945
screen-font checks at three viewports and three zoom levels. The 31 protected
paths remain unchanged. This is fresh model-plan acceptance, distinct from
the previous statistical-chart verdicts.

Final script SHA256 values:

```text
form_scale_plan_geometry.py  6d97e5d41cae6be79440519c03073409a32426d536a06fea8fd8279e47c00e0d
view_group_form_scale_plan.py 37fe8c5e7c59f106ad2dae61e3a8b623cf46a6c15e1bfc8d45f2f4e111b0ae72
plot_group_form_scale_plan.py 6e7a9fb05a2e6ef1600e798c5241481bb868c844483c47dac921c9b3cd2bb5a4
```

Root opened and inspected all four PNGs. In the actual in-app browser, root
viewed DF/composition/group-description/member-L modes, switched to G04
reference, clicked the original G01 member, selected the last of all nine
G01/G04 rows, zoomed and restored the full plane. The final page is restored to
G01/G02 row 0 and marked as a deliverable. Readable labels stay 11/10/8.5 screen
pixels and the legend stays in normal document flow outside the plan, so it
cannot cover bottom-row furniture. The observed outcome is separately recorded
in `root-browser-visual-check.json`; it does not imply user acceptance.

The plan deliberately shows only source-envelope furniture Analysis substitutes;
unsaved room walls are not invented. No numerical result, package API, metric,
source IFC, shared model or dependency changed. Spatial outputs stay unavailable.
Local jj checkpoint identity is recorded separately in `local-checkpoint.json`.
