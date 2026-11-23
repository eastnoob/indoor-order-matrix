# Form + Scale owner 接收与后续验收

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
