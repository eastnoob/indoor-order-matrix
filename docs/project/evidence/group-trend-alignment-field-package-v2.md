# Group trend alignment evidence package v2

## 独立证据包决策

**结构复核后，Trend Alignment 已成为独立证据包。** Grid / Frame、Axis Potential、Hierarchy 和 Local Trend 共用整组方向。[独立运行入口](../../../features/group_trend_alignment_evidence_package.py)保留[原方向算法](../../../features/group_trend_alignment_field.py)和逐组读数，支持跨进程复用。

```python
from features.group_trend_alignment_evidence_package import run_group_trend_alignment_package

result = run_group_trend_alignment_package(current_owner=owner, cache_directory=cache_dir)
directions = result["envelopes"]
```

`owner` 提供本次确认的完整家具组。`raw_output` 可按组和通道读取，`envelopes` 是原下游所用的逐组记录。无合格组时返回空记录和 `unavailable`。`status` 描述发布状态，`cache_hit` 和 `cache_status` 说明是否复用及原因。独立入口省略目录时不写磁盘。

共用同一个目录时，传入根目录 `cache_dir`，包在其中建立 `group-trend-alignment/`。Axis Potential 默认沿用其显式 `cache_directory`，设置 `trend_cache_directory=None` 可关闭上游持久化。Grid / Frame、Axis 输出端口及使用 Bonsai owner 的 Local Trend 可传 `trend_cache_directory=cache_dir`。Scene Grid 通过 `grid_options` 传入，Hierarchy 随 Axis 复用。Local Trend 使用精简来源，避免每组重复保存模型网格。

### 实施与验收

- [x] 复用[公共证据包机制](evidence-package-structure.md)，按组发布两个通道，保留状态、成员绑定、来源和单位。单轴、正交框架、未定义方向各有明确状态。加工默认关闭，启用后单独缓存。
- [x] 计算前核对模型、确认范围、实际几何、成员与替身绑定、平面、查询和计算版本。长度和几何容差来自场景上下文，未引入额外调参项。损坏或错配的记录触发重算，范围确认失效时拒绝读缓存。
- [x] [下游入口](../../../features/current_scope_entry.py)沿用同一次范围确认。外部提供的测量必须匹配本次核验的结果。验证完整与精简记录、下游读数及排除原因，跳过跨组成员对审计。

独立验收在 `default` 工作区 `D:\PROJECTS\understandOtherPackage\order_analyzer` 执行，基线 `3b399068fd00`，工作变更 `qxoqrvyz`，测试版本 `a93b8108`。9 个测试文件共 217 项通过。实际命令、环境、文件指纹和日志保存在本机 `outputs/design/trend_package_acceptance/a93b8108/`。另用两个 Python 进程验证同一小场景，第二次禁用方向计算仍命中，逐组记录指纹一致。未重跑完整 IFC 或启动 Blender。

## 2026-10-28 双通道定义

当前公开单位是 `furniture_group`。Active channels are:

- `overall_group_axis`: the whole group geometry axis;
- `layout_axis`: the group member-centroid layout axis.

`member_frame` and `member_axis` remain in `group_self_description` and in
the envelope provenance as suppressed audit descriptors. They are not in the
active `channel_set`, do not create new visual layers, and do not participate
in candidate, membership, potential, or strength calculations.

The old v1 four-channel IFC run is retained as historical evidence in
[`group-trend-alignment-field-package-v1.md`](group-trend-alignment-field-package-v1.md).
The v2 diagnostic report at `outputs/design/group_trend_alignment_field_ifc/run_20261027T232920Z/report.json`
records 37 eligible groups, 37 envelopes and 74 views. It predates the
standalone package and covers only the historical two-channel calculation.

The current `EvidencePackageOutput` binds each direction to its group's
geometry inventory and preserves the facts needed to reconstruct the original
trend envelope. This trend-descriptor package itself does not emit
axis-similarity or resultant channels. The independent
`group-axis-potential` package consumes its `overall_group_axis` source channel
and implements the reviewed aggregate baseline; that package boundary does
not add similarity or clarity-compatibility channels to this trend package.
