# Form + Scale owner 接收与后续验收

## 新版双主指标静态图：用户已接受（2026-12-01）

用户查看当前发布接口 v7／算法 v3 的两张原位图后明确回复“无问题，可以更新大checklist然后看下一步是什么”。本次接受覆盖以 G01 为参照、固定 0–1 色阶的类别与件数相似度 `group_category_count_similarity`、已配对家具相似度 `group_paired_furniture_similarity`。两图读取 `describe_group_form_scale` v7 已发布值，受验图片 SHA-256 分别为 `3361ce4af5a55717128c0aa3609fe85e4388d9de01bdada692ee24ce1458f23c`、`7329fdc58575a12719b5e3593172d953c68fed03f949639cac9837c9735a9c18`，路径见下方当前产物列表。

本次是新版静态结果的用户认可；自动浏览器交互、跨型号／有效变体实物和正式量尺仍待验证，`.6c` 整项开放。下一新开发项为 `.6d` 指定 IFC 全空间排列模式包，先讨论统一排列规则、组轴势方向输入及输出契约；本次更新记录下一项，尚未恢复排列实现。Grid 最终位置保持原暂停决定。

## 当前接收：算法 v3 真实回放与本地整合

2026-12-01 续作交回覆盖下方首次接收时的待回放状态。source 检查点为
`8ffc0ddba09ce563326fa115c371e865a47ce210`，书签
`codex/form-scale-v3-real-replay-20261201`；其干净 child 保留，不改写源线。
owner 双亲整合候选及原历史保留于 `.worktrees/form-scale-owner-integration-20261201-v2`，
双亲为 main 接收点 `64407bb299d6a33fad228ea6cde887c86cf50c93` 与 source 检查点。
主目录现已接入该候选，原样十四模块回归 343 项通过。两边历史保留；
本轮不改公式、默认入口、依赖、共享 master 或远端。

独立 owner verifier 再核对 107/107 实际文件哈希、指定 IFC 完整身份和真实数据，
SPEC PASS／QUALITY PASS。37 组／95 件／666 对／4386 原成员行完整；两项主指标
均为 666 computed。暖缓存命中且零内核调用，无复用对照一致；暖跑总耗时较长，
不声称整体提速。独立穷举保留 652 唯一配对、14 歧义，未伪认成员对应。
回执：[owner-delivery-verification.json](../../../.superpowers/sdd/form-scale-owner-integration-20261201/owner-delivery-verification.json)，
SHA256 `6da9b8bdda2ed885112da0da5c9cc0198ef485cb50189132e9ddfd4221055568`。

产物保留在原 source 工作区，未搬到主目录 outputs：

- [当前 v3 双主指标图页](../../../.worktrees/form-scale-label-priority-20261130/outputs/design/group_form_scale_view/category-paired-v7-algorithm-v3-20261201-main-view/index.html)
- [类别与件数原位图](../../../.worktrees/form-scale-label-priority-20261130/outputs/design/group_form_scale_view/category-paired-v7-algorithm-v3-20261201-main-view/composition_similarity_plan.png)
- [已配对家具相似度原位图](../../../.worktrees/form-scale-label-priority-20261130/outputs/design/group_form_scale_view/category-paired-v7-algorithm-v3-20261201-main-view/paired_similarity_plan.png)
- [当前 v3 矩阵](../../../.worktrees/form-scale-label-priority-20261130/outputs/design/group_form_scale_view/category-paired-v7-algorithm-v3-20261201-main-matrices/index.html)

上述新图已做静态技术检查，并已取得本次 v3 用户认可；旧 v1 用户图面认可作为独立历史保留。
浏览器交互未验；跨型号／有效变体实物样本及正式量尺不足，`.6c` 整项仍开放。

本节与[大 checklist](../../superpowers/plans/2026-10-26-group-attribution-evidence-field-implementation.md#form-scale-owner-receipt)在执行中共同维护：

- [x] 当前算法 v3 真实 IFC 回放、冷暖与无复用对照、新图和矩阵交付。
- [x] owner 独立认证 107 文件、完整 IFC、实际数据与两张主 PNG。
- [x] 用户于 2026-12-01 接受当前 v7／算法 v3 两张出口函数发布指标静态原位图。
- [x] source 检查点与原产物保留；独立双亲整合候选已建立，四份文档冲突已消解。
- [x] 整合候选受影响回归与独立 staging SPEC／QUALITY 审阅；主目录 343 项全过关闭隔离目录的一项失败。
- [x] 主目录接入、导入与实际文件核验：27 个新增 runtime／test／renderer 文件与 source 相同，1222 个原可读文件未变。
- [x] 最终文档独立 SPEC／QUALITY 复核、本地 accepted 检查点与干净 child；[内容验收](../../../.superpowers/sdd/form-scale-owner-integration-20261201/independent/final-content-review.json)及外部 `final-receipt.json` 记录身份。
- [ ] 自动浏览器交互单独验收。
- [ ] 实物样本／量尺与 `.6c` 整项另据证据验收。

主目录旧测试 scratch 的读取权限阻塞 snapshot；不删除或改权限，整合候选从独立空
workspace 初始化。失败初始化目录只含本任务 `.jj` 元数据，保留记录，不作清理。
reference field、距离融合、Grid 最终位置和排列保持既有边界。

整合副本实际回归：十个 Form + Scale 模块的 196 项均通过；合计十四模块
342 passed／1 failed。唯一失败为共享 context 的双 namespace 导入测试，
它假定项目父目录下的名称为 `order_analyzer`，隔离副本目录名不满足此前提。
未改测试或加路径别名；主目录接入后原样重跑十四模块，作为最终门。
前后 33 个源文件及主／候选 manifest、lock 均未变；
[实际日志与回执目录](../../../.superpowers/sdd/form-scale-owner-integration-20261201/tests/)
保留失败，不将其声称为全通过。

主目录最终回归：**343 passed in 6.75s，exit 0**，原十四模块与原测试均未修改。
六个关键模块均从主目录加载；33 受验文件、manifest／lock 前后不变。
[main-receipt.json](../../../.superpowers/sdd/form-scale-owner-integration-20261201/tests/main-receipt.json)
及[实际日志](../../../.superpowers/sdd/form-scale-owner-integration-20261201/tests/main-pytest.log)
保留命令、模块路径和证据；日志 SHA256 为
`5936ea4f6950a589672f52a5fc5ccbe47c4cfb1ca635f4b2adcf19348e5e9553`。
[实际检出核验](../../../.superpowers/sdd/form-scale-owner-integration-20261201/main-checkout-verification.json)
记录 44 新增路径与六份预期文档／ignore 变化，无其他已读文件变化；50 个历史不可读路径不清理。
回退 bookmark `codex/form-scale-owner-preintegration-20261201` 指向 `64407bb2`。
最终 accepted bookmark／commit 与干净 child 记录于同证据根 `final-receipt.json`，避免自引用改写。
本次未重复 IFC 计算、渲染或启动新功能，不 push、不清理 source。

## 首次接收历史（以下待办状态已由上方当前接收覆盖）

日期：2026-12-01。接收独立续作 chat `01a22d6e-f9a9-73b0-ae95-d88fc89d2c3e` 的交付。已实际读回用户“非常好可以交回owner了”的指令；这是双主指标图面的接受与回交，不是整个 `.6c` 或主线整合完成。

## 当前交付与身份

- 实现与产物仍在 [独立 jj 工作区交接记录](../../../.worktrees/form-scale-label-priority-20261130/docs/project/evidence/group-form-scale-owner-handoff-2026-12-01.md)。两个主指标是类别与件数相似度 `group_category_count_similarity`、已配对家具相似度 `group_paired_furniture_similarity`；原家具组仍是公开分析单元。
- 显式发布接口为 v7，当前算法为 `category-jaccard-and-matched-member-similarity/v3`；默认入口仍为原发布 v3。发布版本与算法版本是不同身份。
- 交接基线 `2719bf7add059e1faa0aae28fad173ebd58d10da`，候选只读快照 `zulyruor / 8aa1e01bfa62c656db710ec5ad8a083712611e9a` 不包含全部最新磁盘修改。接收依据是交接 manifest 中的实际文件哈希，不是该快照。
- 主目录本轮开始时为干净的 `pnmplsuv / 88ababf28d7ccee6e962156152a98ff40a5fdb28`，父提交 `e7650fa44b3a9426cddb02cccc318433b47884f7`。本轮只同步 owner 状态、架构索引与 checklist，没有将候选代码合入主目录。

## 独立核对

不同于实现者的 verifier 在候选工作区、主目录的锁定 Pixi 环境下实际运行全部十个 Form + Scale 测试模块：**196 passed，exit 0**。命令、环境、日志和前后哈希保存在 [独立验收回执](../../../.superpowers/sdd/form-scale-owner-acceptance-20261201/independent-receipt.json)。交接的 12 个实际源文件、1 份 patch、6 份产物清单哈希全部匹配，测试前后保持一致。未安装依赖或改变锁文件。

独立审查 `form_scale_handoff_review` 对本次 v7／算法 v3 实现及双主图交回增量给出 **SPEC PASS／QUALITY PASS**，没有阻塞接收的代码或合同问题。owner 接收该增量；该结论不涵盖尚未执行的真实 v3 回放、浏览器交互、整合或正式量尺标定。独立测试回执 SHA-256 为 `5e4093f03dddb9a3e900743a1d97d58020cd31d6842a5dcbf8258cb0028c9c97`。

指定 IFC 已重新完整计算 SHA-256：`408618044` bytes，`1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`，与本项目指定源一致。

visual=reuse。用户已接受的 [双主指标原位图页](../../../.worktrees/form-scale-label-priority-20261130/outputs/design/group_form_scale_view/category-paired-v7-20261130-main-view/index.html) 保留；本轮未重新渲染。该图值是发布接口 v7／历史算法 v1，不能作为当前算法 v3 的真实回放。自动浏览器交互仍未验收；静态图、数值核对和用户视觉接受分别记录。

## 维护中的接收 checklist

后续每次推进同时更新本节及 [大 checklist](../../superpowers/plans/2026-10-26-group-attribution-evidence-field-implementation.md#form-scale-owner-receipt)，保留未完成项，不以测试通过替代实物量尺或全包验收。

- [x] 读取原交接及用户接受指令，核对实际候选文件、图页和源 IFC 身份。
- [x] 独立重跑十个测试模块并确认前后候选字节不变；196 项通过。
- [x] 完成 owner 的候选 SPEC／QUALITY 审阅，接收当前增量；真实回放、交互、整合及标定保持开放。
- [ ] 在同一指定 IFC 上运行显式 v7／当前算法 v3 的真实回放、缓存重放及无复用对照，输出新目录并核对 37 组／95 件／666 对／4,386 条原成员行。旧 v1 保存源缺少被旧身份捷径省略的几何，不能直接当作此次回放输入。
- [ ] 用同源已认证的 `plan_geometry.json` 和已认可布局展示新版两项读数；检查状态、界限、配对歧义及数值来源。自动浏览器交互单独验收。
- [ ] 核实最新实际修改后保存本地 jj 检查点；在独立候选中整合并运行主目录受影响回归，再决定主线接入。原工作区、历史图与回退点保留。
- [ ] 完成现有计划中尚开放的实物形态排序／跨型号量尺验证，另据证据裁定 `.6c` 整项。

当前下一步是最新版真实回放的准备与执行，不重开证据包设计。reference field、距离融合、Grid 最终位置和排列的既有暂停／设计边界保持原决定；本次回交不自动恢复它们。远端推送和工作区清理未在本轮执行。
