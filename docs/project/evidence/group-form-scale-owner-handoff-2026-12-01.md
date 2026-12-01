# Form + Scale owner 交接（2026-12-01）

## 本次续作：当前算法 v3 真实回放

以下为 owner 明确授权后的新增交付；本节覆盖下方原交接中“v3 回放待办”的当前状态，原历史记录保留。工作区不变，root 仍是候选唯一版本 writer，owner 接收后自行整合。

- 已认证原 12 文件并先保存回退点 `5f375cb5a0ca1b75f9e76769dbdb29f17b1a9edc`／`codex/form-scale-v3-accepted-baseline`。本次没有修改算法、公式、默认入口或依赖；新增版本文件仅为现有文档的状态与实际证据，以及阻止 jj 遍历旧 pytest scratch 的 `.gitignore` 条目。
- 完整 SHA-256 认证指定 408618044-byte IFC，并实际重新读取其 95 件 Analysis / MassPatch 几何。显式发布接口 v7，算法 `category-jaccard-and-matched-member-similarity/v3`，`full --verify-exhaustive`，保留 37 组、95 件、666 对、4386 原成员行。
- 冷包 23.1677603 秒，暖包 35.3682152 秒；暖缓存命中、内核调用 0、发布指纹完全一致。不主张整体提速。无复用对照 1.1942309 秒，完整分数及成员证据一致。独立 verifier 另从新保存源实际重放无复用路径。
- 新主图绝对目录：`D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/form-scale-label-priority-20261130/outputs/design/group_form_scale_view/category-paired-v7-algorithm-v3-20261201-main-view`。主文件是 `composition_similarity_plan.png/svg`、`paired_similarity_plan.png/svg` 与交互页 `index.html`。同级 `-results` 为原结果阅读器，`-main-matrices` 为两个主矩阵及辅助图，`-check-G07`／`-check-G28` 为额外参照的静态技术检查。
- 主计算目录：`outputs/design/group_form_scale_ifc/category-paired-v7-algorithm-v3-20261201-full`。实际命令、来源、时序与校准边界见[现有实现证据](group-form-scale-implementation-v1.md#v7-algorithm-v3-real-replay-20261201)。独立报告、图检、最终文件哈希／diff／jj 身份回执位于 `outputs/design/group_form_scale_acceptance/v3-20261201/`。
- 独立实际验收 **SPEC PASS／QUALITY PASS**：从新保存源重新运行无复用算法，1332 项完整主分证据、666 项构成及4386成员关系精确相等；独立穷举666对确认652唯一／14歧义。读图核对216静态主读数、两主矩阵1332值、完整交互内嵌数据与52个资产哈希。详细回执为 `independent_replay_audit.json`、`independent_visual_audit.json` 和 `independent_acceptance.md`。

两张主 PNG 已实际查看；G07、G28 的静态检查也已查看。新图是技术核验，用户此前对旧算法 v1 图面的接受另行保留。浏览器工具明确禁止 `file:` 协议，本次交互未验，没有绕过策略。跨型号及有效变体真实样本不足，正式量尺、`.6c` 整项、主目录接入及受影响回归仍 open。本次不 push、不整合、不移动共享 master，也不清理工作区。

本次最终提交和冻结清单以交付目录的 `delivery_receipt.json` 为准，避免文档把自身 commit/hash 写成循环依赖。

---

用户已接受两个主要指标的完整原位可视化，明确授权交回 owner。原 owner 是创建独立研究 chat 的 **评估 StageA-D 下一步**，会话 ID `01a17389-9f50-7700-a8d7-c2e0ad7b3d09`；其派出记录已实际读回。本轮续作会话为 `01a22d6e-f9a9-73b0-ae95-d88fc89d2c3e`。

## 交付行为

- 最终两项主指标为 `group_category_count_similarity`（类别与件数，多重集 Jaccard）和 `group_paired_furniture_similarity`（同类一对一配对后的平均质量）。配对分保留原件数、覆盖、缺证界限及状态。
- 当前算法 v3 将名义型号配对优先级与合格有效变体身份等价分开。可用实测几何会影响边权；精确标量分数与唯一成员配对分开确认，旧 v1/v2 缓存身份失效。发布接口仍为显式 v7，默认路径仍为 v3。
- 沿用上一版完整家具平面布局。两个主按钮、静态图库和下载均将这两项放在最前；各自输出 PNG/SVG，矩阵也补齐两项。固定 0–1 色阶，只读已发布结果。非 v7 页面移除配对按钮，部分缺证保留上限与状态。

## 位置与版本

任务 workspace：`D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/form-scale-label-priority-20261130`。

已有本地实现尖端／书签 `form-scale-v7`：`2719bf7add059e1faa0aae28fad173ebd58d10da`。当前只读 jj 工作副本记录是 change `zulyruor`／commit `8aa1e01bfa62c656db710ec5ad8a083712611e9a`，但 `--ignore-working-copy` 不会更新磁盘快照。**最新修正和 renderer 改动仍在实际文件中，不能仅依赖这个 commit 或 jj status 接收。** 本次交接没有新建提交、推送或整合主线。

实际文件相对上述 `2719bf7a` 的差异及 SHA-256 清单随交付保存：`outputs/design/group_form_scale_handoff/20261201/working-copy.patch`、`handoff_manifest.json`。它们包含当前 v7 内核、三个测试文件、三个 renderer、四份更新文档和本交接文档。原研究工作区的较早实现历史是本工作线的祖先，应由 owner 按现有整合流程核对。

最终图页相对于任务 workspace：

- `outputs/design/group_form_scale_view/category-paired-v7-20261130-main-view/index.html`：双指标交互页；同目录含两张主图、四张辅助图的 PNG/SVG、图库、预览、manifest、receipt 和 `visual_validation.json`。
- `outputs/design/group_form_scale_view/category-paired-v7-20261130-main-matrices/index.html`：两项矩阵与辅助图，含 `source_values.json` 和 `figure_manifest.json`。
- 已认证输入：`outputs/design/group_form_scale_view/category-paired-v7-20261130-verified-results/` 与 `outputs/design/group_form_scale_ifc/category-paired-v7-20261130-verified/`。

重新生成平面图需保存的同源几何：`D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/form-scale-context-research-20261123/outputs/design/group_form_scale_view/real37-20261125-semantics-plan-geometry/plan_geometry.json`。文件当前存在且来源哈希核对通过；已生成的 HTML/PNG/SVG 可独立使用。

## 验证

2026-12-01 在当前实际文件上运行主工作区 Pixi 锁定环境：

```powershell
pixi run --no-install --locked --manifest-path 'D:/PROJECTS/understandOtherPackage/order_analyzer/pixi.toml' python -B -m pytest -q test/test_group_form_scale.py test/test_group_form_scale_evidence_package.py test/test_group_form_scale_ifc.py test/test_group_form_scale_display_semantics.py test/test_group_form_scale_v4.py test/test_group_form_scale_v5.py test/test_group_form_scale_v6.py test/test_group_form_scale_v7.py test/test_group_form_scale_v7_identity.py test/test_group_form_scale_v7_cache.py
```

结果：**196 passed in 12.13s**。三脚本 Python 语法、嵌入 JavaScript 语法、图页／脚本／资产哈希与下载文件检查通过。两个主 PNG 已实际目视检查；相对 G01 的 72 项分数／状态及配对详情逐项等于认证 payload，独立审查核对全场 1,332 项分数／状态与原发布 JSON 完全一致。保持 37 组、95 成员、666 组对、4,386 条成员关系。

## 接收边界与待办

1. 当前可视化来自 **发布接口 v7／历史算法 v1**，不是当前算法 v3 的真实回放。真实样本缺少合格有效变体引用，仅有一种跨型号椅子替换，身份规则和跨型号量尺仍需真实检验／定标。
2. 自动浏览器交互尚未验收：工具无法读 file 页面，本地预览未能加载。静态视觉核对、数据核对和用户接受已分别记录，不能替代该检查。
3. 原 IFC 目前存在于 `D:/PROJECTS/understandOtherPackage/order_analyzer/outputs/full-rhino-ifc-2026-09-23/live-rhino-10500-furniture-groups.ifc`，大小 408,618,044 B；本轮只核对存在性和大小，未重读全文件核实 SHA-256。owner 如安排 v3 回放，先核对源身份，再用新输出目录重跑。
4. 本次用户接受的是双主指标可视化并授权回交。整个 `.6c`、reference field、距离融合、Grid 位置与排列的既有状态继续由 owner 按原计划裁定。

owner 下一步可从交付清单审阅实际源文件和待整合差异，接收该工作线，再安排真实 v3 回放及整合验证。
