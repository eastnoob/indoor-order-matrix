# 墙朝向按用途准入（2026-12-05）

用户本轮明确：几何体在方向比较中只需要提供朝向，不应要求它先完成实体、
支撑或高度证明。本次据此修正方向资格和方向消费者；不是继续加强几何认证。

## 方向取得

原生 Axis、来源明确的纵向面、严格矩形棱柱路径保持既有优先顺序。三维 Body
备用方法仍为三角面表面积加权的连续三维协方差，取最小特征向量作为统计法向，
与共同 up 叉乘得到墙的无向切向。没有改成纯二维投影 PCA。

`triangle_surface_area_weighted_3d_pca/2` 不再要求闭合二流形、全部顶点被引用、
厚度方差比不超过 0.1 或最小特征值大于零。开放平面和零厚度面可以提供方向；
厚度比保留为诊断，不再决定准入。仅被三角面引用的点参与校验、表面矩和端点。
保留非法索引、被引用的非有限坐标、重复/退化三角面，以及真正不可辨识的最小
特征空间与 common-up 叉乘数值退化。数值唯一性使用机器精度量级保护，不加
主观角度/形状分类门。诊断明确 `solid_proof=false`。

## 方向消费与影响权重

同一获准原墙的所有 carrier 若具有相同无向直线切向，A/B 在任何站点都相同，
可直接计算 `A=(u·v)^2`、`B=(2A−1)^2`，每原墙一次单位方向质量。不需要先知道
实体相关支撑长度、占据率、高度或目标质心，不因为窗洞切段而丢失同一朝向。
偏移、反向或分段不能增加方向票数。未决/域外墙不能因有方向而获得入域授权。

原生弯墙或具有不同切向的分支仍须保留方向分布；没有相关测度时不能任取首段
冒充整墙方向。其原有相关弧长积分路径保持。新的
`wall_direction_core_policy=constant_original_wall_tangent_independent_of_size/1`
进入 recipe 身份，避免旧缓存冒充本轮方向消费者结果；每行 core 标明 basis。

本次没有删除 R55 的 h/U/C/P 四因子、修改相关支撑测度、补 `height=1`、填平
实体洞口或改成整墙凸包长度。方向 core 可用与完整加权贡献可用分别表达。
完整加权墙贡献的尺寸/支撑提取仍是独立问题，旧 run07 不会因本次代码修改而
自动成为新结果。本次未执行原生模型交易或整场评分重算。

## 找回三维参考图

历史续聊 turn `01a24172-35b1-7933-9f86-b4c1014b4715` 展示了“真实模型墙方向：
平面与三维 Body”。它显示完整墙 Body 与每墙方向线，不以线长、位置或颜色
表示加权影响强度。原图随已授权旧目录清理而删除。

本次从 Task9 的 677,821 字节保留输入、已接受的旧 PCA v1 与原绘图器快照轻量
重绘 11 面墙，不恢复旧大包。新 PNG 为 354,614 字节，不含家具和确认域轮廓。
原始开口仍保留；方向线抬高中位仅为可见性。图及来源收据位于
`outputs/design/group_local_trend_ifc/direction-use-20261205/`。

## 验证

方向估计器先见 5 项预期 RED（旧资格门拒绝有效方向），再为 25 项 GREEN。
消费者先见 7 项预期 RED（`incomplete_original_wall_length` 连带抹掉方向），
修正后五个相关模块集成验证 exit 0：**159 passed in 217.23s**，包含新增的
非平行分支反例，以及保存读取、缓存身份和实际 carrier 绘图回归。
验证模块为 `test_group_local_trend_adaptation`、`test_ifc_wall_surface_pca`、
`test_group_local_trend_wall_geometry`、`test_group_local_trend_saved_wall_carriers`、
`test_group_local_trend_evidence_package`。

W 目录含连字符，旧相对导入测试需在测试进程中注册既有允许的
`local_adaptation_worktree` 包名。初次包名不合适导致保存 contract 拒绝；修正
测试启动器后五个模块全部通过，不放宽产品 producer 校验。启动器为 Task11
`task-11-run-tests.py`，经主 Pixi manifest 的 `python -B` 执行，不改仓库测试配置。
新 core policy 放在 kernel 的 `numerical_policy` 内，与 saved 的原有 recipe
重建位置一致；不需要放宽保存读取或改写旧存档。

另行启动的全项目试跑收集 4,570 项，约 9% 时见失败后停止，没有完整汇总，
不计入验收，也不宣称全库通过。对当时失败位置及相邻用例的定向复查结果为
**3 failed, 10 passed, 4547 deselected, 10 errors in 264.56s**：

- `test_analysis_requests.py` 的
  `test_legacy_profile_pins_real_current_implementation_bytes` 与
  `test_legacy_profile_admits_reviewed_files_only_on_recorded_numerical_stack`
  失败，涉及 legacy profile 记录的实现哈希/数值栈兼容身份不匹配。
- `test_b3_shared_occupancy_enrollment.py` 的
  `test_frozen_identity_scope_and_accepted_original_sections_are_bound` 失败，
  缺少冻结输出 `b3_occupancy_only_handoff/run_20261009T091601Z_242b33/field_samples.json`。
- `test_b3_occupancy_only_handoff.py` 的 4 个参数化用例与
  `test_b3_proxy_eye_plane_comparison.py` 的 6 个用例均在 setup 报错，缺少冻结输出
  `b3_eye_plane_field/run_20261008T211817Z_095de3/artifact_manifest.json`。
- 中断的全库试跑还见到
  `test_blender_analysis_board.py::test_malformed_sidecar_root_hides_display_and_continues_restoring[17]`
  失败；它与相邻用例在定向复查中通过，尚未确定是否存在运行顺序影响。

上述问题没有作基线复现，不能据此断言为本轮前已有；本次未扩大修改范围，也未
为恢复全库测试而重建已清理的大输出。原生整场评分没有重跑。

实际 11 墙以保留输入比较新版与已接受旧方向，全部通过；端点最大差 0 m，
无向切向点积在浮点精度内均为 1。此检查未重新确认域，沿用历史 8 入域/3 域外
标记，不能冒充新原生交易。小收据为图目录中的 `reference-wall-direction-v2-check.json`。

## 保留模型实际评分重算

用户追问新评分图的位置后，本轮已对同一份固定 run07 数学输入实际调用当前
`calculate_local_trend_adaptation` 一次，并生成独立评分平面。前述“未整场评分
重算”记录描述方向修正和三维参考图阶段；本节记录之后完成的保留输入数值重算。
本轮仍未新采集 Blender、重新推导实际墙方向或重新确认分析域，未改写 run07。

来源为 `live-run-07/cold/manifest.json`，独立固定 SHA-256：
`ef342fca81e0a1973d5b661ebb0c7680c1bbfc24d70591a833e6c3b8d3b38b60`。
第一次尝试完整 saved reader 已返回，随后恢复原墙时错误地把三个序列化派生
字段传入构造器，尚未调用数值核。修正仅白名单接受这三个字段，并以构造后的
完整 `to_dict()` 严格对等；11 墙、33 派生值和两个拒绝探针均通过预检。

成功尝试使用操作级 `pinned-CAS-targeted-retained-facts/1`，校验固定 manifest、
根 stored SHA、全部引用槽/描述符及选中子树的原始严格 CAS 读取。它仅提取数学
事实、原模型绘图几何、旧分值对照及 selected Body 证明，不再次展开整份审计。
收据明确 `whole_saved_reader_called=false`、未重算未选中内容的完整根 logical
hash，不能将此路径表述为第二次完整 saved-reader 验收或新的 current authority。
本次读取 1,705 个对象 occurrence，当前数值核调用耗时 1.223 秒，包含恢复与六图
绘制的总耗时 300.136 秒；操作日志、入口和预检保留于 Task12 的 P 目录。

原 37 组、95 成员、11 墙及 8 入域/3 域外归属保持。296 条组墙 core 行全部使用
`original_wall_constant_tangent`，每组获得 8 个单位墙方向票，旧值为每组 3 个。
37 组的 core A/B 均改变；场景 core A 从 `0.6850371709846569` 变为
`0.670944120918409`，core B 从 `0.518766464378134` 变为
`0.5151695547979903`，状态均由 `partial` 变为 `computed`。
group、wall、combined 的节点/场景加权值和状态完全保持；combined A/B 仍分别为
`0.7160497986297278`、`0.5312542869619893`，状态 `partial`。正加权墙贡献仍为
1/8（37/296 条正预算），本轮没有补齐窗墙或右斜墙的尺寸/实体支撑预算。

新图位置为 `outputs/design/group_local_trend_ifc/direction-use-20261205/scored-plan-recomputed/`：

- `index.html`：四类 A/B 图合集。
- `combined_A.png`：对应用户截图的新版综合 A 平面，分值保持是预期结果。
- `core_A.png`：方向资格修正后的 A 平面；蓝色双向虚线展示全部 8 面入域原墙朝向，
  可跨窗洞表示同一方向，不代表实体填洞或势强度。
- `numerical-result.json`：本次数值核实际返回的完整结果，7,535,842 字节。
- `recompute-receipt.json`、`score-comparison.json`、`scores-summary.json` 和
  `independent-check.json`：精简来源、精确新旧值、绘图覆盖及独立检查。

交付共 13 文件、11,776,493 字节，其中六张 PNG 合计 3,487,009 字节；未复制 CAS
对象或模型网格。独立脚本不导入产品核，用 `A=(u·v)^2`、`B=(2A−1)^2` 校验全部
296 墙关系、37 节点和场景均值，绝对容差 `1e-12`；同时核对来源/范围身份、
产物哈希，以及 8 条 glyph 与原 carrier 的方向、端点和范围，结果 PASS。
已直接查看 `combined_A.png` 和 `core_A.png`，确认原模型平面、米制等比例、
分值文字、色条、洞口和右侧墙方向可见。本轮没有新增全库通过的声明。
