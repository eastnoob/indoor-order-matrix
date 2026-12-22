# 第四项复核 · 证据缓存和重复工作

逐对距离、选定参考组后的分布、全场均值各自保留。Axis 距离调制仍然取对应组对的接近度。复用的依据是本次确认的模型和实际保存的证据。仅凭组 ID、旧摘要或调用方自报的结果不能证明可以复用。

本页保留各轮基线。指定 IFC 的复测见[共享来源与墙高修复](#共享来源与墙高修复)，加工缓存与 Axis 暖读见[接近度加工的共享来源](#接近度加工的共享来源)。

## 实施与验收顺序

| 工作 | 验收判据 |
|---|---|
| Distance 加工 | 均值和逐对接近度各自只解码一次相同的原始距离。跨锁交接时仍查验版本，避免读到交接期间被替换的记录。 |
| Axis 距离调制 | 可核对最近一次独立计算且上游有效时，跳过整套欧氏求解。逐项核对来源、范围、成员、平面、参数、依赖和实际内容。上游缺失或不符时不能读出可用的旧调制结果。 |
| Local Trend | 在一次调用内共享已核实的组几何。选定的 Analysis、趋势来源或传入组事实被替换时仍应识别。保留精度区间和墙体积分语义。 |
| Trend Alignment | 独立 Axis 与支持目录参数的 Local Trend 入口在新进程复用方向记录。覆盖显式目录、关闭缓存、旧式单参提供者与上游变化。 |

用 Pixi 锁定环境和临时目录，对照首次计算、同进程命中和新进程读回。Distance、Axis 使用三组家具，Local Trend 使用两组。13 组对照的输出标识、内容指纹和命中状态均一致。另存的四份欧氏距离原始发布与基线逐字节一致。复用旧缓存副本时，均值、纯轴势、Local Trend 和距离调制均命中，原有 JSON 未变化。

## 怎样启用

独立 Axis 端口默认沿用 `CacheStore.root`。Local Trend 默认沿用 `cache_path` 或紧凑回执路径的父目录。两者在该目录的 `group-trend-alignment/` 下保存方向证据。传 `trend_cache_directory` 可指定共享目录，显式 `None` 关闭继承。无可用目录或旧式单参 owner 时保留原有行为。

`run_current_ifc` 在 `use_raw_cache=False` 时同时关闭两层缓存。若紧凑存储目录就是最终交付目录，已有交付合同只接收指针、对象和清单，脚本默认关闭方向缓存，可显式指定外部目录。实际批处理 worker 使用交付目录的父目录，可自动继承。

## 复核记录

| 入口 | 对照与限制 | 本地 JJ |
|---|---|---|
| Trend | 新进程分别读独立 Axis、普通 Local Trend、紧凑 Local Trend。禁止调用方向计算时三者均命中。单参 owner 仍按原行为运行。 | `6a27b14c` |
| IFC 运行脚本 | 受控输入验证缓存选择与紧凑存储交付。脚本默认值原先会覆盖包的继承选项。 | `eb391ad0` |
| Local Trend | 两组家具冷算、暖读各从 4 次组并集降至 2 次。携带独立快照时由 6 次降至 4 次。只有同一次调用的原输入对象可复用。 | `083b7470` |
| Distance | 均值、逐对接近度命中时，各自对原始距离的解码从 2 次降到 1 次。跨锁核对版本仍需访问存储两次。 | `35343c11` |
| Axis | 同进程命中距离调制时，重复求解从 3 对降至 0 对，距离组并集从 3 次降至 0 次。原始距离解码从 3 次降至 1 次，存储访问从 3 次降至 2 次。当前 Body 投影仍准备一次。 | `35343c11` |

进程内只保存最近一次成功计算的两个指纹，分别对应欧氏距离的实际输入及完整发布。新进程或另一套计算替换了这条记录后，轴势调制要重新核算一次。清除记录模拟这一情形，第一次核算 3 对，下一次 0 对，两次都命中已存的调制结果。存储缺失、替换、上游失效、平面或原始来源变化仍需检查。

独立复核发现 `True` 和 `1` 在 Python 中相等但来源记录不同，还发现可变的完整性标志可能在准备后改变。修复后，Local Trend 对独立的方向记录重新测量，在输入处拒绝非布尔的 `complete`。外部组事实仍与当前测量比较。

## 验证和回退

主目录两组定向回归分别通过 253 项和 363 项，共 616 项。独立复核对照合并候选 `4e1c43bd` 的 12 个代码和测试文件，全部匹配，规格和质量审查均通过。独立重跑的 40 项有重叠，不计入总数。此阶段未运行全仓测试、真实 IFC 或 Blender。后续指定 IFC 的实测范围见下文。

在仓库根目录可用 PowerShell 复跑两组测试。

```powershell
pixi run --frozen python -m pytest -q --tb=short `
  test/test_group_local_trend_fact_reuse.py test/test_group_local_trend_inputs.py `
  test/test_group_local_trend_evidence_package.py test/test_local_trend_ifc_cache_inheritance.py `
  test/test_group_local_trend_ifc_delivery.py test/test_group_local_trend_compact_saved.py `
  test/test_group_local_trend_compact_scope.py test/test_group_local_trend_saved_v2.py `
  test/test_group_local_trend_wall_package_integration.py test/test_group_local_trend_storage.py `
  test/test_bonsai_confirmed_scope_owner.py test/test_group_local_trend_body_proof.py `
  test/test_group_local_trend_body_support.py

pixi run --frozen python -m pytest -q --tb=short `
  test/test_group_distance_axis_current_reuse.py test/test_group_distance_output_ports.py `
  test/test_group_distance_processing.py test/test_group_axis_current_owner.py `
  test/test_group_axis_port_reuse.py test/test_group_axis_repetition_processing.py `
  test/test_group_current_scope_gate.py test/test_group_global_fields_acceptance.py `
  test/test_downstream_trend_persistence.py test/test_group_trend_alignment_evidence_package.py `
  test/test_output_port_cache.py test/test_cache_store.py test/test_cache_store_concurrency.py
```

JJ 基线为 `codex/global-fields-accepted`（`760407dc`），本次本地接收点为 `codex/reuse-accepted`。可用 `jj workspace add -r codex/global-fields-accepted ../order_analyzer_reuse_baseline` 在独立目录还原基线。若需在已接收版本上撤销本轮修改，按文档、`35343c11`、`083b7470`、`eb391ad0`、`6a27b14c` 的顺序逐项反向应用。原有索引草稿不在提交内。

## 存储选择

三组样例的欧氏发布为 160,173 字节，其中完全相同的 `metric_scene` 为 10,561 字节，出现 9 次，占 59.34%。对应三个组对分别保存的来源、封装及输出。在本机以相同字节分别热读文件、从已打开的 SQLite 连接按主键读取 BLOB，再单独对内存中的内容调用 `_decode_raw_port`。各预热一次后取 21 次的中位数，基线分别为 0.048、0.233、39.279 毫秒。三项不包含完整业务入口或并发负载。

本轮保留现有存储。单纯迁移相同 JSON 仍会重复保存场景并支付解码成本。若要进一步缩减记录，优先评估单份场景与逐对来源引用，需验证旧记录兼容、引用完整性、删除与历史读回。若要解决多模型检索、集中管理或并发写入问题，应另外测量这些负载。

## 指定 IFC 追加实测

以下为整改前的基线，保留失败原因和原始测量口径。

基线 `codex/reuse-accepted`（`d2aabd98`）。重新打开 [原 IFC](../../../outputs/full-rhino-ifc-2026-09-23/live-rhino-10500-furniture-groups.ifc)，核验文件、项目、产品和原组清单，沿用 [Isovist run04](isovist-ifc-20261215.md#isovist-reuse-run04) 已固定的 Blender 采集，按原意图重新确认右厅和通道。未新开 Blender。单进程这次的文件读取、采集核验及范围准备为 163.26 秒；完整原组准入、读取 IFC Analysis、独立重验和安装共 303.33 秒。确认域 207.2409 m²，37 组，666 个无序组对。[本次记录](../../../outputs/design/evidence_reuse_ifc/verification02/steps.jsonl)与[范围回执](../../../outputs/design/evidence_reuse_ifc/verification02/cold/owner_receipt.json)仅在本机。

**阻塞：大模型完整 Distance 出口未验收。** 实测当前 `metric_scene.to_dict()` 紧凑 JSON 为 149,066,694 字节。`current_scope_entry.current_distance_bundle` 经 `scope_binding` 携带全场景；`group_distance_output_ports._selected_publication` 把同一 `geometry_registration` 放在每对的来源通道、来源封装和输出通道中。按现有 `serialize_raw_port_publication` 展开，光场景部分就需要 `149,066,694 × 3 × 666 = 297,835,254,612` 字节。这个数是按实测单份大小推算的，未尝试分配或写入；当时盘上可用 73,380,569,088 字节。完整当前入口及依赖它的距离调制未跑通，不能拿回放替代这项验收。

优先在生成组对前固定一次完整场景、成员与平面登记，再由各对引用同一份已核实的内容。组对 ID 的派生也须避免逐对遍历全场景。只在最后压缩文件无法解决内存构造和反复计算指纹。保留原始组对、参考组分布、全场均值及各自的证据来源。需单独验证旧发布读回、引用失效与替换、跨进程读回、真实模型冷暖用时和峰值内存，再决定 G5 的接收范围。

**实测分段（秒）。** 同一确认快照内，在 Local Trend 准备和核验时调用 Trend 包。距离和轴势另用刚提取的真实 Body 投影和已保存的方向通道，经 `*_from_retained_facts` 回放。以下为本机单次观测，部分阶段并行；两条链各自计时，不相加。新进程只重开保存的数据。

| 测量范围 | 首次 | 同进程复用 | 新进程回放 |
|---|---:|---:|---:|
| Trend，含当前快照的身份核对 | 264.40 | 85.42 | 仅单独读回，不与前两列比较 |
| Local Trend 准备及核验，含上一行 | 470.24 | 438.63 | 未测 |
| 距离均值，首次包含原始距离计算 | 47.60 | 21.74 | 21.45 |
| 逐对接近度，首次已有原始距离 | 69.21 | 32.64 | 32.64 |
| 纯轴势和距离调制，已有距离与方向 | 67.47 | 61.50 | 60.50 |

37 组成员与历史一致，95 件 Analysis 齐全，质心对照历史图面最大差 0.71 微米。方向的 74 条原始读数均 `computed`，暖读跳过方向算法。两次 Local Trend 准备与核验各做 37 次组并集，组、墙事实和方向结果一致。Local Trend 数值计算另用 2.51 秒，仅调用一次；未计完整发布及读回。准备、核验和回放开销仍需分段排查。

距离与轴势回放三次输出指纹一致，37 个平均距离和方向重复度的结果文件分别逐字节一致。暖读和重启均跳过距离、轴势及调制求解。以独立质心求和核对 37 个均值，以原始支持乘逐对接近度核对 1,332 个非自身调制值，最大绝对差均为 0。37 个自身项均无调制值。与[历史表](evidence-global-fields.csv)比较，均值最大差 `3.11e-14` 米，方向重复度最大差 `1.30e-11`。源 IFC 前后哈希一致。

**Local Trend 另有覆盖缺口。** [数值结果](../../../outputs/design/evidence_reuse_ifc/verification02/local_result.json)的 A/B 为 0.668347 / 0.521104，37 组均为 `partial`。对照[原 Body 回放](local-trend-owner-acceptance-20261208.md)的 0.649283 / 0.518430，666 对距离未变。两项受控对照解释了差值：

1. 墙 `294Z8iLcPGnwvfQC8ShKsd` 的 1,116 个三角面中有 251 个投影面积大于零但不超过 `1e-12 m²`。`geometry_views._polygon_components` 过滤这些面，`ifc_local_trend_geometry._related_line_height` 却用所有正面积面严格比对。轮廓对称差仅 `6.76e-17 m²` 仍被拒绝。该墙未触发拓扑重试。同源同域只改用全部正面积投影作对照，墙高由未知变为 4.5 米。应统一两处投影依据，保留真实漏面、错位和缺证的拒绝，不能直接填高。
2. 墙 `3R_rUQk_TQmBN0VHbYhNx6` 的历史回放只有 Body。本次还有已确认的 B4 剖面，实测相关长度从 5.093 米增至 7.200 米。这是输入范围差异，不能要求新分数等于旧图。旧事实单独去掉第一面墙的高度后，A/B 最大差仍为 `5.45e-4`；再同步第二面墙的支撑区间和总长度，最大差降至 `4.76e-13`。日志中未同步总长度的中间试验 `historical-two-differences` 不用于此结论。

本机探针在 `.superpowers/sdd/evidence-reuse/`：`ifc_scope.py cold`、`ifc_ports.py cold warm`、`ifc_ports.py restart`、`ifc_wall.py`、`ifc_section.py`。由 Pixi 锁定环境运行；重做冷算须另选空目录。原生 Blender 实时采集、完整当前入口及 G5 独立验收仍开放。

## 跨包场景重复与修复提案

**整改前的对照。** 多个包经 `current_owner` 进入时都会携带完整 `metric_scene`。差异在于把场景挂在包、组、组对还是每个输出通道上。之前用已保存的投影回放 Distance，绕过了这一入口。小模型的数值一致和缓存命中也无法证明大模型的发布成本可接受。

用 `test/test_group_current_scope_gate.py` 的 `_grid_owner` 和 `synthetic_frame_inputs` 生成 2、3、4 组。将 `touch-mesh` 移入域内，3 组再移入 `outside-mesh`，4 组再将 `b` 移入域内并从 `crossing` 单独分组。对每个规模使用相同的确认场景，统计展开后具有完整几何的 `metric_scene` 次数。2、4 组另逐份核对与当前场景内容相等。Distance 使用 `serialize_raw_port_publication`，其他包使用 `serialize_evidence_package_output`，审计和兼容返回使用 `_json_value`。不计外围状态和临时对象。次数仅代表该层展开量，不等同于磁盘占用或峰值内存。

| 入口及被检查的输出 | 2 组 / 1 对 | 3 组 / 3 对 | 4 组 / 6 对 | 重复位置 |
|---|---:|---:|---:|---|
| Distance 欧氏原始端口 | 3 | 9 | 18 | 每对的来源通道、来源封装、原始输出各一份 |
| Geometry Relation 成员审计 | 1 | 3 | 6 | 每个组对的审计封装。没有测量正式包文件 |
| Form + Scale v7 | 2 | 3 | 4 | 每组的输入上下文。此探针无 Analysis 资格，仅核查来源结构 |
| Axis Potential 原始包 | 2 | 3 | 4 | 每组的 Trend 来源 |
| Trend Alignment 原始包 / 默认兼容返回 | 0 / 2 | 0 / 3 | 0 / 4 | 原始包采用紧凑绑定，默认返回逐组附加场景 |
| Grid / Frame | 22 | 33 | 44 | 组来源、参考及多个通道 |
| Scene Grid | 53 | 75 | 97 | 再次展开上游 Grid、组通道和域依据 |

另用 `test/test_group_local_trend_evidence_package.py` 的两组 `_FixtureOwner` 核查 Local Trend。原始发布的场景来源中有一份 `metric_scene`，还保留独立的 `original_scene`。组对通过来源引用追溯。此计数不覆盖准备和验证时的重复遍历。轴网只核查已有输出载荷，位置评价继续悬置。

### 建议实施与验收顺序

1. **统一墙高核验的投影依据，独立交付。** 由 `geometry_views` 提供正式轮廓和验高共用的有效面筛选、合并与拓扑重试。验高从待核验的三维网格独立产生同口径轮廓并严格比较。高度极值仍从原始三维面和实际接触段求取，保留投影为线的竖直面。验证微小面、孔洞、错位、真实缺面、错源和错平面。更新受影响的计算版本并隔离旧缓存。在同一 B4 输入下复核该墙 4.5 m、37 组状态和 A/B 差异，保留其他真实缺证。
2. **在 Distance 首先验证共用的来源引用。** 每次确认范围后固定一个可追溯的场景来源。包内登记一次成员、平面、坐标原点和来源指纹。复用已有的紧凑范围绑定和证据引用机制，避免将完整成员表也带到每对。按场景来源指纹及有序化的两个组 ID 派生地址。`_pair_targets`、内核 `_pair_id`、加工和读回共用同一规则。改变地址或存储形状时使用新版本，旧版仍按原合同读取。保留欧氏、路径及 Free Space 原始采样各自的身份。
3. **按消费链迁移。** Distance 均值加工、逐对接近度、Axis 调制共用一次已核实的登记，逐对继续核对端点和来源。保留完整组对、参考组分布及全场读数。再分批处理 Trend 返回与 Axis、Form + Scale、Grid 与 Scene Grid 的嵌套数据、Geometry Relation 的审计封装。保持各包职责。检查其他当前入口是否通过不同字段携带大对象。
4. **验证成本和结果。** 用同一模型改变组数和无关几何大小，要求每个独立发布中完整场景最多一份，组对循环不遍历完整场景。对照旧版数值、状态和来源可追溯性。覆盖缺失、错配、替换、删除、旧版读回、重启及上游变化。最后用指定 IFC 的 `current_owner` 入口实测冷算、暖读、跨进程读回、发布字节及峰值内存，独立核对 666 对、37 个均值和 1,332 个非自身调制结果。

## 共享来源与墙高修复

**墙高。** `geometry_views.projected_triangle_components` 和验高共用逐网格的面筛选、合并与拓扑重试。先从待验三维网格重建轮廓，严格核对正式投影；再用完整三维面求支撑段上的高度极值。竖面和微面仍可能决定高度。轮廓错位、真实缺口、来源或平面不符仍拒绝。墙高策略 `/2` 隔离旧缓存。

同一 IFC、同一已确认 B4 输入及 95 件家具，重新提取墙证据，复用既有方向读数，重建的 37 组事实指纹与基线一致。墙 `294Z8iLcPGnwvfQC8ShKsd` 恢复为 4.5 m。11 面墙中，8 面有支撑段，均算出 4.5 m；其余 3 面没有支撑段，保留 `not_evaluated`。37 组综合 A、B 均由 `partial` 转为 `computed`，全场 A/B 从 0.668347 / 0.521104 变为 **0.649866 / 0.518752**。666 对的组 ID、距离、方向一致性不变，墙贡献和相关端点权重随之改变。B4 和早期仅 Body 的支撑范围不同，未强求复刻旧图。见本机[墙事实](../../../outputs/design/evidence_reuse_ifc/scope03/wall_facts.json)和[本地趋势结果](../../../outputs/design/evidence_reuse_ifc/scope03/local_result.json)。

**范围与缓存。** 当前模型重验后保有完整场景。各组和组对只需要可核验的 `/3` 引用，绑定原场景、计算场景、来源标识、实际域和准入组、有效会话状态及准入明细。重新确认相同范围时，操作编号与时间只进入审计；确认记录必须先重放通过，缺记录不能用缓存补授权。修订、冲突、失效、成员或未被本项算法使用的网格发生变化，旧引用不再适用。要取回完整事实，必须经 `resolve_scope_reference` 向当前 owner 重新核实。

Trend 逐组返回默认采用 `/3`；显式 `compact_scope=False/True` 分别保留 `/1`、`/2`。Local Trend 保存端需要独立复核，在唯一来源中保留原场景和计算场景各一份，用 `/2` 交接。Geometry Relation 仍只做成员审计。Grid / Frame 和 Scene Grid 核对逐组几何、方向引用、域、上游及组对归属。未更改位置评价。

**距离。** `group-distance-semantic/v2` 的欧氏和路径原始发布各有一份场景登记，含范围引用、成员、平面与原点。组对由登记摘要和两个组 ID 定位，保留本对原始读数和来源。切换参考组只改变读取的组对；全场均值使用各组自己的全部同伴；距离调制仍使用每对的接近度。原生 Free Space 依赖继续独立校验。旧版 v1 沿用旧合同和地址，不自动变成当前证据。

小样本验证了跨组来源错绑、读数与来源矛盾、同址替换、缺件、类型错配及历史读回。五格路径样例删除原生 Free Space 记录后，路径不可读，独立欧氏仍可读。三组样例中，Axis 各个读取边界的登记复核合计约占该次用时的 1%–1.5%，保留独立核对。这个比例不外推到大模型。

**跨包复核。** 按上表的 2、3、4 组构造重新序列化，表中每种输出和新增核对的距离均值中，完整 `metric_scene` 均为 0 份。欧氏原始输出依次为 10,606、19,359、32,365 字节，各有一份登记。Scene Grid 仍分别含 53、75、97 个短引用，保留逐项追溯。1、3、6 个组对的地址和距离分别与 Distance 一致。这里比较的是载荷结构；Form + Scale v7 的这组试验不判断类别资格。

### 指定 IFC 复测

使用 `b6212613` 和 `270f97dd` 对应的实码，重新打开原 IFC，核对已固定的 run04 采集，按原墙意图重新确认右厅和通道。实测范围 207.2409 m²、37 组、95 件。打开与准备 171.32 秒，真正的 `BonsaiConfirmedScopeOwner` 首次完整重验 308.92 秒。之后在一次冻结的确认范围内调用 `current_owner` 出口，共享本次投影上下文。距离和轴势使用新的缓存目录，Trend 使用已核实的上次原始发布。未启动 Blender。

首次只求解 666 次欧氏距离，原始出口保留 666 对，含一份场景登记，未内嵌完整计算场景。独立用质心复算全部距离，按每组 36 个同伴复算 37 个均值，均与读数精确相同；每组引用恰好覆盖其 36 个组对。用倒数距离再归一化独立核对 666 个接近度，最大绝对差 `3.33e-16`。按纯轴势乘对应接近度核对 1,332 个非自身调制值，最大绝对差 0；37 个自身项保持无值。

新进程用了 46.04 秒重开墙高轮次保存的完整双场景快照（317,846,862 字节），再通过测试用的快照提供者读回；这里没有重开 IFC、实时重验或以快照授权。两次确认仅操作编号与时间不同。新进程读取均值命中原缓存，未调用欧氏求解，但仍需 135.48 秒，包含重建场景指纹与投影等初始化。未单独拆分该段时间。不能用同进程暖读估算重启成本。

| 本机单次观测，秒，已扣除上述准备与范围重验 | 首次 | 同进程暖读 | 新进程快照回放 |
|---|---:|---:|---:|
| 欧氏全场均值，含原始距离获取 | 66.35 | 9.33 | 135.48 |
| 额外单独读取原始发布并核对 | 4.77 | 4.83 | 4.52 |
| 逐对接近度 | 50.61 | 20.02 | 18.80 |
| 获取方向来源、纯轴势与距离调制 | 58.67 | 50.86 | 49.95 |

五份发布的内容指纹在三轮中分别一致。暖读没有再次求解距离、纯轴势或调制。重启后轴势与调制命中，但进程内的独立计算凭据已失效，Axis 仍重算 666 对欧氏距离作数值核对。首次与同进程暖读的 Python 进程峰值工作集为 5,805,780,992 字节（含模型），新进程为 3,740,008,448 字节。源 IFC 哈希前后一致。基线约 298 GB 是旧格式仅场景部分的推算量，不是历史实写文件或内存实测。

本机[实测日志](../../../outputs/design/evidence_reuse_ifc/scope03/steps.jsonl)的端口数据仅取 `final-*`；对照[重新确认记录](../../../outputs/design/evidence_reuse_ifc/scope03/distance-live4/domain_confirm.json)和[墙高轮次记录](../../../outputs/design/evidence_reuse_ifc/scope03/current/domain_confirm.json)。实时采集、原生路径在该大模型上的完整冷暖、所有包端到端的时间及 G5 正式验收仍开放。

### 接近度加工的共享来源

指定模型的欧氏原始发布 3,557,423 字节、分组均值 477,170 字节、对称倒数接近度 **95,751,292 字节**。纯轴势和调制分别为 18,584,883 和 9,195,157 字节。五份 `payload.json` 合计 127,565,925 字节，不含 IFC、原始采集、方向证据、外层回执与实验快照。

每条接近度都要引用全场 666 对，才能追溯最小值、最大值和中位数。原来有 443,556 个引用位置。相同 `derived_from` 数组合计 92,703,870 字节；相同的 95 个 `source_ids` 数组合计 2,278,386 字节。两种数组扣除首份后重复 **94,839,640 字节**。

**存一次，逐对读。** 三种欧氏接近度（中位数、线性、对称倒数）的成功加工结果用 `semantic-output-receipt/v2` 存一份全场来源。每行保留本对地址和 `lineage_ref: 0`。读回要对照本次核实的原始距离，核对完整组对、成员、通道、配方和两层逻辑指纹。返回的每行仍有全部引用。全场均值每组只依赖自身的 36 对，继续独立存储。

`CacheStore` 的目录、地址、回执、上游关系和物理校验机制沿用原合同。新版能命中旧 v1 文件，无须重算、改写或批量迁移。新写入的 v2 要用新版读取；若回退程序，配回原 v1 目录或使用独立空目录。存量文件不会自动缩小。

**指定 IFC 快照回放。** 以同一份首轮双场景快照、已确认边界和 37 组的独立质心为对照。旧版读取原缓存副本，新版从空的 Distance / Axis 目录开始，两边都用原 Trend 缓存的副本。没有重新打开 IFC 或借快照替代实时授权。新接近度文件为 **902,386 字节，减少 99.06%**；五份合计 32,717,019 字节。独立展开后整份文件与 v1 逐字节相同，另四份文件本身逐字节相同。只替换接近度时，新读者仍能按旧 Axis 已保存的精确引用读取原调制结果；只读旧版时也未改写原结果或回执。

| 本机单次墙钟时间，秒 | 旧版同进程命中 | 新版同进程命中 | 旧版新进程 | 新版新进程 |
|---|---:|---:|---:|---:|
| 全场均值，含当前输入准备 | 8.70 | 8.74 | 135.07 | 148.61 |
| 逐对接近度 | 19.66 | 9.07 | 18.75 | 8.75 |
| 方向来源、纯轴势和距离调制 | 51.83 | 20.58 | 50.42 | 21.59 |

表内不含打开快照，首次均值还包含场景指纹、投影等输入准备。新进程这一步旧版为 129.62 秒，新版为 143.73 秒，均未调用距离求解。Axis 同进程命中时未重算距离、纯轴势或调制；换进程后仍独立核对 666 对距离一次。独立复算的距离、37 个均值和 1,332 个非自身调制值误差均为 0，37 个自身项无值；接近度最大绝对误差 `3.33e-16`。完整快照回放的进程峰值工作集均约 3.74 GB，不能把磁盘节约解读成同等内存降幅。

**耗时来源。** 旧版 Axis 暖读为取引用完整序列化接近度 8 次，合计 26.45 秒。新版按原顺序将共享数组的编码送入摘要计算，严格解码并验证后的接近度对象只保留一个可复用的逻辑引用。调用方构造和替换的对象不继承该凭据。命中时不再展开全量 JSON，仍逐次检查缓存和实际依赖。单独对已存原始距离做加工，首次调用 48.03 → 6.84 秒，其中加工函数 0.53 → 0.49 秒、构造含摘要的存储载荷 6.56 → 0.09 秒；同一调用内相同载荷与校验上下文的完整解码从 3 次降至 1 次。显式索取 v1 字节仍需生成 95,750,395 字节；兼容摘要仍须处理等量的逻辑字节，不能声称全部计算随组对数线性增长。

新版 Axis 暖读的 20.58 秒中，原始发布转字节 22 次，占 10.95 秒（截至读数计时结束）。原始对象可能含可变的嵌套值，暂不跨读取保存其摘要。重启输入准备与原始摘要是两个独立的后续优化点。查阅本机[逐项核对](../../../outputs/design/evidence_reuse_ifc/prox04/comparison.json)、[旧版](../../../outputs/design/evidence_reuse_ifc/prox04/baseline/steps.jsonl)与[新版](../../../outputs/design/evidence_reuse_ifc/prox04/compact/steps.jsonl)计时、[单独加工基线](../../../outputs/design/evidence_reuse_ifc/prox04/original/bridge.json)和[兼容性检查](../../../outputs/design/evidence_reuse_ifc/prox04/selected/bridge.json)。

## 其余证据

Free Space 已用 Shapely STRtree 筛选占用物。Grid / Frame 已复用轴线和角差，空间位置改变时权重也会变化。Scene Grid 已共用质心端点，位置评价继续悬置。Form + Scale 共用原始匹配，Hierarchy 共用方向族。Isovist 命中可跳过射线求交。Geometry Relation 仅作成员审计，成员边界间隙和组质心距离含义不同。

后续可测量 Free Space 未知支撑扫描、成员审计多边形构造和其他入口的方向复用。项目已有 Shapely、NetworkX、NumPy、SciPy 和 Trimesh。本轮未确认有等价库可直接替换带误差边界的 Local Trend 积分。
