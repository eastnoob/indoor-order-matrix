# 第四项复核 · 证据缓存和重复工作

逐对距离、选定参考组后的分布、全场均值各自保留。Axis 距离调制仍然取对应组对的接近度。复用的依据是本次确认的模型和实际保存的证据。仅凭组 ID、旧摘要或调用方自报的结果不能证明可以复用。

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

主目录两组定向回归分别通过 253 项和 363 项，共 616 项。独立复核对照合并候选 `4e1c43bd` 的 12 个代码和测试文件，全部匹配，规格和质量审查均通过。独立重跑的 40 项有重叠，不计入总数。未运行全仓测试、真实 IFC 或 Blender，不能据此估算大型模型的提速比例。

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

## 其余证据

Free Space 已用 Shapely STRtree 筛选占用物。Grid / Frame 已复用轴线和角差，空间位置改变时权重也会变化。Scene Grid 已共用质心端点，位置评价继续悬置。Form + Scale 共用原始匹配，Hierarchy 共用方向族。Isovist 命中可跳过射线求交。Geometry Relation 仅作成员审计，成员边界间隙和组质心距离含义不同。

后续可测量 Free Space 未知支撑扫描、成员审计多边形构造和其他入口的方向复用。项目已有 Shapely、NetworkX、NumPy、SciPy 和 Trimesh。本轮未确认有等价库可直接替换带误差边界的 Local Trend 积分。
