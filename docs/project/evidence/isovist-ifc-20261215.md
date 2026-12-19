# 三维 Isovist 证据包验证记录

本次在 `isovist-6f` 隔离工作区核验直接视线覆盖率。量尺及异常规则见[研究笔记 §34](../isovist_3d_visibility_research_note_20261208.md#isovist-implementation)。下列图件和原始输出保存在该工作区 `outputs/design/isovist_ifc/`，未纳入版本库。

<a id="isovist-owner-reception"></a>

## run04：默认格心模式与 Owner 技术接收

先看 [地面自由格](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/run04-cell-center/base/isovist-cells.png)、[原家具组](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/run04-cell-center/base/isovist-groups.png)和[视线实例](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/run04-cell-center/base/isovist-sight-lines.png)。[Owner 评审](../../../../order_analyzer_isovist_6f/.superpowers/sdd/isovist-owner-20261215/review.md)核对了 [7 份产物的哈希](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/run04-cell-center/base/summary.json)及[定位表](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/run04-cell-center/base/isovist-map-locators.json)中的证据身份和确认域，接受这三张图对结果与不确定性的表达。L1、L4 可见，L2 受挡，L3 因光学属性未明而保留未知。左图下界只计已见，右图上界还计入未决，不能把上界当作确定可见。

887 条格记录中，576 个有效格有结果（133 个确定值、443 个区间），243 个占用格和 68 个域外格心不发布分值。37 个原组（95 件成员）均为区间。两个分量共用 142.7009 m² 的格心代表权重，并非精确连续自由面积。参数与两层缓存命中见[同域复跑](#isovist-reuse-run04)。

本次技术接收限于独立 `.6f` 证据包。功能线 `274be103fc71` 与主目录 `3fb0e6eebcb6` 的[模拟接收测试](../../../../order_analyzer_isovist_6f/.superpowers/sdd/isovist-owner-20261215/final-reception-tests.log)为 767 通过、2 失败。`auth_free_space` 和 `blender_wire` 的迁移用例在原主线也失败；旧执行器 `/2` 的收据不能直接满足 `/3` 请求。该评审记录的是合并候选，主目录实际接收以[版本员回执目录](../../../.superpowers/sdd/isovist-owner-integration-20261215/)为准。Owner 阅图不代表用户阅图、感知验证或阶段 2 通过。

## run02–run03：历史连通片模式

以下主图来自 run03 的 `free_component` 后备模式（394 个站位，0.5 m 网格，每个站位对每组取 64 个候选点）。 [地面自由格](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/run03/fine-dense/isovist-cells.png)和[原家具组](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/run03/fine-dense/isovist-groups.png)共用 0–1 色标，左图为已确认的下界，右图把未决面积也计入。灰格没有合法站位。两张图的分母均为 91.1950 m²。[视线实例](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/run03/fine-dense/isovist-sight-lines.png)和[定位表](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/run03/fine-dense/isovist-map-locators.json)给出 L1–L4 的眼点、三维终点、命中与原始记录编号。G01 等编号只用于本次绘图。

## 可以从结果中判断什么

确认域 207.2409 m²，眼高 1.5 m。0.5 m 网格中 887 格在域内，394 格自由，493 格被占用，站位资格未知面积为零。37 个原组、95 件成员全部准入。视域几何只使用成员的三维 `Analysis`。平面 `Body` 投影定位原组。表中地面取目标面积加权平均，家具按原组等权平均。数值是确定下界和可能上界的均值，无统计置信含义。

| 目录 | 间距 / 每组预算 | 眼点 | 自由面积 m² | 地面均值区间 | 家具组均值区间 | 家具组平均宽度 |
|---|---:|---:|---:|---:|---:|---:|
| run02/base | 1 m / 8 | 59 | 43.605 | 77.69–82.82% | 57.41–95.54% | 38.13 个百分点 |
| run02/more-targets | 1 m / 16 | 59 | 43.605 | 77.69–82.82% | 68.70–95.48% | 26.78 个百分点 |
| run02/dense-targets | 1 m / 64 | 59 | 43.605 | 77.69–82.82% | 87.88–95.30% | 7.42 个百分点 |
| run03/finer-grid | 0.5 m / 8 | 394 | 91.195 | 80.31–84.18% | 58.92–95.82% | 36.90 个百分点 |
| run03/fine-dense | 0.5 m / 64 | 394 | 91.195 | 80.31–84.18% | 89.33–95.71% | 6.38 个百分点 |

在主图中，地面下界接近 0 至 93.49%，上界 32.62–93.91%。家具组下界 77.39–98.08%，上界 92.46–99.18%。两类目标均无确定为 1 的结果。G36 下界高于 G27 上界，支持这两个组在本次离散条件下的比较。区间重叠时不据下界强行排名。

主图有 77,815 个眼点对，含 394 个自视。60,386 对可见，13,536 对受挡，3,893 对未决。14,578 条站位到组的关系中，12,850 条可见，642 条已证全挡，1,086 条未决。其中 619 条缺少正面积可见见证或全挡证明，467 条涉及光学未明。所有 431 个有效目标均为 `partial`。站位资格确定并不意味着视线全部确定。

原始裁剪保留所有正面积边片。最小片约 8.94 × 10⁻⁹ m²，127 个地面格的区间宽度小于 10⁻⁶。最大宽度 85.74 个百分点出现在面积仅约 6.26 × 10⁻⁸ m² 的第 24 行、第 29 列。按格计数会放大极小边片的影响，所以地面总体按面积报告。未以四舍五入消除未决。

## 加密与回读

上游按格判占用。格内与实体有正面积交集时，整格的站位权重为零。网格细化会释放原粗格中未被占据的子格。直接对照两档全场会混入 47.59 m² 的自由面积变化。

为分离这一影响，[固定支持复算](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/compare_support.py)核对同一模型、范围、平面、组、配方与格网原点。仅保留粗自由格下的细自由片，验证逐格面积相等后，从保存的关系重新积分，目标也按粗格聚合。43.605 m² 内站位由 59 增至 202，自视平均贡献从 2.23% 降至 0.56%。64 次采样时，地面平均区间为 77.59–82.75%，组平均区间为 87.73–95.27%。

地面下界平均绝对变化 1.52 个百分点。最大变化 36.94 个百分点发生在第 12 行第 14 列，域内面积仅 1.52 × 10⁻⁷ m²。完整 1 m² 格的最大变化为 6.94 个百分点，位于第 5 行第 11 列。组下界平均绝对变化 1.29 个百分点，最大 4.24 个百分点。整体均值接近，局部仍有离散误差。见[固定支持结果](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/run03/fine-dense/fixed-support.json)。

采样由 8 增到 64 时，同一格网的地面结果保持一致。细网格有两条全挡证明在加入更多候选挡面后未能重现，分别为眼点 275 → G29 和 387 → G24，代表约 0.25 m² 和 8.94 × 10⁻⁸ m²。投影并集及其深度容差依赖候选集合。两次加密结果均保留 `no_positive_area_witness_or_cover`，没有从已挡直接翻转为可见。预算增加不保证每条证明单调保留。64 是这次核验的预算，并未校准为其他模型的通用阈值。

主结果的[回放收据](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/run03/fine-dense/readback.json)核验了原始文件 SHA256、依赖新鲜度、目标和通道。以从零计的格地址和图上编号查回两条记录，均用 `A = 91.19500011 m²`。

| 目标 | 已见面积 V | 未决面积 U | [V/A, (V+U)/A] |
|---|---:|---:|---:|
| 第 0 行第 4 列 | 65.3300 m² | 7.5000 m² | 71.64–79.86% |
| G01，`ifc-group:0$9EwHOwDKmu25$icFA5wm` | 74.1950 m² | 11.7500 m² | 81.36–94.24% |

## 来源与重演

源 IFC 的 SHA256 为 `1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`。便携 Blender 采集[收据](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/native_probe01/capture_receipt.json)的 SHA256 为 `64d94ed5477a6b1a42dbd5c77c59a19b46d56000f0184b5098413bbb7a44ae17`。两个运行目录的 owner 收据仅格网参数有别。它们分别从已选右侧大厅及连接通道的意图重建有效确认域，并重新核对支撑楼板顶面 z = 0 m。源文件未改动。

清点全部 358 个 `IfcProduct`，有 354 个几何部件、1,897,913 个三角面。338 个部件判为不透明，11 面墙缺少内外分类，5 个窗未能分离框与玻璃。未排除外墙，无缺失几何记录。模型没有可验证的原生扣洞或花窗实例，这些判例另由构造测试验证。`--model-coverage` 仅在产品清点通过后对文件内查询范围声明覆盖，无法保证现实中没有漏建物。普通玻璃放行、材料例外和已确认外墙排除均为分析规则。

[运行入口](../../../scripts/design/group_level/run_isovist_ifc.py)重建主图所用参数的 PowerShell 示例，从隔离工作区根目录运行，指定新目录。首次采集可省略两个 `capture` 参数。当前采集脚本使用单楼层、可核对 Body 和已确认的墙域意图。换模型须从对应来源取得这些事实，其他表示按[通用契约](../isovist_3d_visibility_research_note_20261208.md#isovist-defaults)适配。下列对象标识只用于本例。

```powershell
$sightReceipt = Get-Content -Raw outputs/design/isovist_ifc/run03/owner_receipt.json | ConvertFrom-Json
pixi run python -B -m scripts.design.group_level.run_isovist_ifc `
  --source-ifc $sightReceipt.source.path --intended-domain $sightReceipt.intent.path `
  --authority $sightReceipt.intent_authority --support-authority $sightReceipt.support_authority `
  --support-slab-id '2mbfCNlr9T48ZweNBN3dyn' --eye-height-m 1.5 `
  --capture-receipt $sightReceipt.capture_receipt --capture-sha256 $sightReceipt.capture_sha256 `
  --spacing-m 0.5 --samples 64 --observation-sampling-mode free_component `
  --model-coverage --output outputs/design/isovist_ifc/replay01
```

该历史主图使用 `free_component` 以保持与原报告的连通片面积语义；公共入口默认使用
`cell_center`，新运行若不指定模式会得到格心代表权重结果。

首轮 `/2` 在组遮挡投影求并时发生 `GEOSException`，未交付结果。`/3` 对该失败保留局部未决，增加密集场景三维筛选。本次成功运行在两个 Pixi 进程中分步执行。每档网格各重新确认一次，1 m 逐步组装已核验自由空间和场景，0.5 m 通过 owner 的准备方法组装。随后复用同档已准备快照，调用公共入口同一内部发布函数 `_publish_prepared_isovist` 和 `publish`，各预算均冷算。其间核查原生模型、当前快照和文件。以上命令用于重新执行公共入口，五个案例没有分别从头启动 CLI。不同执行方式的合同与结果一致性另用测试核对。

按表格顺序，从已准备快照到产生包及缓存约 15.5、16.4、18.7、94.0、122.1 秒，另需约 4.6–17.0 秒出图与回读。按眼点分批，每站查询后续眼点及全部组。全挡证明尝试数分别为 980、702、286、6,177、1,728。两个进程峰值工作集各约 5.96 GB，含前序准备。采集、范围与自由空间另计，见 `run02` 和 `run03` 的 `timings.json`，准备时间包含交互间隔。

## 版本和核验

本地 jj 回退点依次为 `377761e4` 场景、`9e328cfd` 自由格与场、`84fb584c` 包和缓存、`592ea0d3` 原图、`d6679fb8` 原生运行、`cf3cb9b1` 密集查询及局部失败、`6a1290cb` 地图标注。主图使用最后一版标注，其余四次图件保留早期版式。恢复步骤见[实施表](../../superpowers/plans/2026-10-26-group-attribution-evidence-field-implementation.md#isovist-execution)。

独立核验给出 SPEC PASS 和 QUALITY Approved，适用于验证过的代码、已保存结果和区间报告。[代码检查](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/independent-review/review-prepared.json)通过 250 项，另有[图件显示复验](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/independent-review/review-maps-real.json)。[粗格复算](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/independent-review/review-run02.json)和[细格复算](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/independent-review/review-run03.json)逐项核对了两类目标、组成员、部件来源、图件定位和 20 条示例视线，独立重算固定支持结果的绝对误差不超过 10⁻¹⁰。用户阅图与主目录接收另计。

| 本地文件 | SHA256 |
|---|---|
| [run02/manifest.json](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/run02/manifest.json) | `1a80a3f4020cd8b522e75011e52e2c5b40e59400044a425f61b0d1170a09b186` |
| [run03/manifest.json](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/run03/manifest.json) | `5a70ce453cc0049f20c5da2d45eafa0073065d9ed9fbd150e80f6c0a4cbcba16` |
| [run03/fine-dense/isovist.json](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/run03/fine-dense/isovist.json) | `e91021aee33052cb850da33cb70b197e7106b12dd014f70a135af1ea2aee3614` |

<a id="isovist-reuse-run04"></a>

## run04：格心模式下复用已算证据

[run04 原运行](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/run04-cell-center/base/summary.json)和[暖读复跑](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/reuse-check/native/warm.json)使用同一份已固定的 `native_probe01` 采集、支撑楼板和确认域，范围指纹均为 `138d2ca8c5179a6d5986412d4fef0357ae2fd8808177cf6af62e8443f395c797`。参数为 `--spacing-m 0.5 --eye-height-m 1.5 --samples 64 --model-coverage --observation-sampling-mode cell_center`。两次均有 576 个站位、37 个原组，代表权重合计 142.7009 m²。上文 run03 的 394 个站位来自 `free_component`，两种取点规则见[研究笔记 §37](../isovist_3d_visibility_research_note_20261208.md#isovist-evidence-reuse)。

本次真实 CLI 通过 `--cache-dir outputs/design/isovist_ifc/reuse-check/native/cache` 指定共享平铺目录。[独立预热](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/reuse-check/native/prewarm.json)先用 Free Space 包生成 1,025 个格结果，`result_ref` 与 run04 一致。再将 run04 的视域缓存收据复制到同一根目录的 `isovist/`，由 CLI 写入新输出目录。两层均命中，`execute_analysis_request`、`calculate_isovist_field`、`Visibility._ensure_faces` 的调用次数均为 0。缓存文件未变。默认模型旁缓存另由夹具验证。

`package_seconds` 从 910.313 秒降到 397.506 秒，减少约 **56.3%**。暖读中，复核当前域用时 212.678 秒，自由空间读取与核验 104.233 秒，模型复核与场景构建 42.035 秒，视域关系重建与包发布 38.332 秒。包外的原生 owner 准备用时 189.022 秒，保存、回读与出图 23.152 秒，暖读 `main()` 总计 611.829 秒。56.3% 仅比较这两次包阶段的耗时，不能直接当作纯计算或整个 CLI 的加速比例。

逐文件比较的 7 份产物字节完全相同，包括原始证据、合同、回读结果、定位表和地面格、家具组、视线实例三张 PNG。[原始证据](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/run04-cell-center/base/isovist.json) SHA-256 为 `142f5ac8385759d25f37e7dad5300553dbdc12a560784c9936f50f5848d178c8`，暖读报告 SHA-256 为 `fc08d0829608b60cac24dbbf10b79138d4defaa171e47c0192472aeb6541e5d5`。

[候选 02](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/reuse-check/candidate-02.json)的[独立审查](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/reuse-check/acceptance-02.md)结论为 **SPEC PASS / QUALITY Approved**，覆盖 246 项通过的相关测试和 5 项通过的兼容配置检查。旧版迁移用例 `auth_free_space` 与 `blender_wire` 在基线和候选均失败，历史执行器 `/2` 与当前 `/3` 的差异保留。
