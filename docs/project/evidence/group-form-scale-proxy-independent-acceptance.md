# Form + Scale 既有 Analysis 替身更正：独立验收

日期：2026-11-24（Europe/Berlin）。独立验收者：`form_scale_proxy_source_review`；
未参与本次候选实现。对冻结的来源更正范围，结论为 **SPEC PASS / QUALITY PASS**。
没有发现阻断本次替身采样要求的来源或数值问题。结论限下列七份代码／测试和
指定 IFC 的两组／五成员；不扩大为全场建筑学有效性或参数标定结论。

本次依据为[输出与数值合同 v2](../../superpowers/specs/2026-11-24-group-form-scale-output-numerical-contract.md)
顶部的用户纠正，以及[研究笔记 §1.4](../group-form-scale-context-research-note.md#14-用户选定既有-analysis-替身2026-11-24覆盖此前-body-方案)。
它们取代早期 Body 来源选择。旧 Body 验收保留历史地位，不为本次替身结果背书。

## 验收结论及独立性

- **来源符合要求：**形态与范围都来自原家具成员已有的 `Analysis`／MassPatch；
  原家具保留身份／类型／分组，独立替身 owner 持有几何，没有 Body 采样或缺失回退。
- **当前数值语义一致：**按保存的正面积源三角面面积采样，固定
  `source-surfaces-retain-overlap/v1`。内部面和其余重叠面保留，不能解释成体块并集外皮或体积。
- **数学未被来源更正暗改：**内核与 `6cee46c3` 对比通过；旋转／点级平均欧氏指派、
  等成员质量、完整组运输及具名尺寸倍比保持原定义。完整源面引用顶点用于尺寸，
  读取器负责剔除未引用坐标池项，内核不会再次按采样面筛掉尺寸极值。
- **独立真实来源复算通过：**没有调用生产 runner、adapter 的提取／placement helper
  或内核目标函数来建立期望几何。IfcOpenShell 只加载 IFC 实体事实；验收脚本另写
  `Fraction` 面检查、递归 placement、凸包矩形、点到三角面验证及组级最优值验证。
  最后单独调用公开包接口验证缓存，不能据此反向证明源几何。

验收者只写本记录及 `outputs/design/group_form_scale_acceptance/proxy-v2/` 中的
脚本／日志／验收产物；未改实现、真实 IFC 或版本历史。首次独立真实来源 verifier
即通过，没有失败中间结果需要撤回。

## 测试与冻结身份

本验收者独立运行内核 **42 passed / 1.26 s**，随后运行包与 IFC 入口
**80 passed / 3.19 s**。已通过的内核证据在后续验收直接复用。
另一个独立 code reviewer 对冻结七文件给出 **SPEC PASS / QUALITY PASS**，
其 **122 passed / 4.13 s** 日志也已查看；此项是分开的代码审查证据，不替代下面的真实源核对。

- [内核阶段记录](../../../outputs/design/group_form_scale_acceptance/proxy-v2/kernel-independent-review.json)
  ／[测试日志](../../../outputs/design/group_form_scale_acceptance/proxy-v2/kernel-pytest.log)
- [包与入口独立测试](../../../outputs/design/group_form_scale_acceptance/proxy-v2/package-runner-pytest.log)
- [另一个独立 code reviewer 测试日志](../../../outputs/design/group_form_scale_acceptance/proxy-v2/code-review-focused.log)
- [冻结清单](../../../outputs/design/group_form_scale_acceptance/proxy-v2/candidate-sha256.json)
  ／[本验收者独立核对](../../../outputs/design/group_form_scale_acceptance/proxy-v2/candidate-independent-check.json)：
  七份代码／测试和七份新 IFC 产物共 **14 项 hash 与 bytes 全部一致**。

| 文件 | 验收时 SHA256 |
| --- | --- |
| `features/group_form_scale.py` | `7017581514fde5d6879221b5d506aec036e6f1cafcd954bef5d6841f20f6878c` |
| `features/group_form_scale_scene_input.py` | `5c6a37aeb4ae02117fa8a74945b787314394a3c8a83fd61c02912ff77949bb78` |
| `features/group_form_scale_evidence_package.py` | `9e062e9c0aa9f644908f591d983fc4d691d7f306d50fda5e5e6ca3ae2e6f8f2f` |
| `scripts/design/group_level/run_group_form_scale_ifc.py` | `6070f17f5c27eaa313af9b67dc91617c1046760777a6efdec716310d1b2430cc` |
| `test/test_group_form_scale.py` | `fb3cd42d3b341e2610e0dbf2a5ef81492691a41335f212bed8f9b807be9f10e4` |
| `test/test_group_form_scale_evidence_package.py` | `ed0cfeaba23278afd0cf5f5ad98c3d584e52a581e1b8c3ea38af6564fd51c838` |
| `test/test_group_form_scale_ifc.py` | `c3619128cd2970baa94abd93b752e74cc57f49d4408d60dd924c37e6d2419bee` |

测试命令都使用 Pixi，Python `-B`、pytest `-p no:cacheprovider`；入口／包测试的
`--basetemp` 及 JUnit XML／日志也限本次验收目录。几何控制测试不是合成家具场景的验收证据。

## 指定 IFC 与源面逐项核对

原始来源：`D:/PROJECTS/understandOtherPackage/order_analyzer/outputs/full-rhino-ifc-2026-09-23/live-rhino-10500-furniture-groups.ifc`。
**408618044 bytes**；本验收前后均为
`1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`。
只解析该 IFC 一次；没有生成、编辑或保存它。

直接从 IFC 原分组关系核对两组完整成员，分别为三件和两件；没有重新分组。
五件原身份、实际 `IsTypedBy` 类型与独立替身的 `OM_SourceGlobalId` 绑定一致。
每件选择一个实际 `Analysis` representation 和一个 `IfcPolygonalFaceSet`，
它们均为三角面且 `Closed=None`。源单位是明确的 millimetre；通过独立递归
placement 算出世界坐标，再核对全部保存坐标，而非只看 bounds。

| 原成员 GlobalId | Analysis representation / part STEP | 引用顶点 / 保留三角面 |
| --- | --- | --- |
| `1acyT4JwbKp9$NF3I5PN6A` | `3566537 / 3566536` | `696 / 792` |
| `1pkzGj36LQOgB7c8Dmn6hq` | `3565736 / 3565735` | `120 / 96` |
| `3BK9K_jn5KqxOkE02_Vs5X` | `3573443 / 3573442` | `696 / 792` |
| `3hQEaFtvjG092HW56vRYCV` | `3574244 / 3574243` | `696 / 792` |
| `3zuGuBRlbTjvz0TmSAvDUi` | `3574349 / 3574348` | `120 / 96` |

五件合计 **2328 个引用顶点、2568 个保留三角面**；保留三角面顺序／索引逐项一致。
独立世界坐标的最大差为 **3.553×10⁻¹⁵ m**，在不同运算次序的浮点舍入范围内，
没有单位或 placement 重放。独立 `Fraction(float)` 叉积与精确坐标重复判定确认
五件均无精确零面积面、精确重复三角面或未引用坐标；源面记账与保存 manifest 一致。
真实来源本身不触发这些剔除分支，零面极值保留等分支由已有读取器／内核控制测试覆盖。
没有把表面索引连通片数称为封闭体块数，也未重建封闭块。

原始与替身 owner 分离已核对：原成员 `geometry_refs=[]`，其独立
`analysis_substitute` owner 只拥有对应 Analysis 网格。本包用途是
`consumer=group_form_scale`，没有把旧 `trend` 的二维用途资格当成三维验证。

## 采样、尺寸、六行与缓存

实际未标定工程配方：**K=128、M=36、seed=20261124**；up 显式为 `(0,0,1)`，
frame 绑定当前源 SHA。所有实际容差／预算和来源见新 `report.json`，不称生产默认值。

1. 五件共 **640 个采样点**逐点验证落在保留的真实 Analysis 源三角面上；
   最大法向残差 **3.766×10⁻¹⁵ m**。另写面积均匀／重心坐标公式复算，
   与保存样本的最大逐坐标差为 **0**；中心、RMS 及归一化点也一致。
2. 从完整源面引用顶点另用 SciPy hull 枚举所有边向矩形，独立核对五件 H/L/W，
   均符合声明精度；不拿采样点估计尺寸。图中桌替身范围约 `0.712×0.75×0.75 m`，
   是所选抽象表示的范围，不能冒称原精细家具的产品尺寸。
3. 完整保存 **3×2=6 条**成员笛卡尔关系，原两端身份与全部 H/L/W、B/A 倍比一致。
   每行另构全部 36 个姿态的欧氏距离矩阵，执行点级指派，核对最小值和发布的
   姿态／指派解释；没有调用生产 `_point_form`。
4. 发布运输计划非负、行和 `1/3`、列和 `1/2`。对于当前 3×2 情况，另以两列成本差
   作有上限的贪心分配，独立证明最优目标，未复用生产 LP 或其 dual receipt。
   独立 **DF=0.0798268585224352**；发布 **0.07982685852243544**，
   差约 **2.4×10⁻¹⁶**。运输是成员占比解释，未验证唯一性，不能称家具唯一对应。
5. 六份 JSON 产物均按有限 JSON 检查。空间渠道保持 `not_available`，距离列表空，
   没有伪造邻域、距离或总分。
6. 独立重建公开输入，在验收目录复制 raw cache，以禁止内核执行的方式再次调用公开包接口。
   实际 **cache hit / fresh、kernel calls=0**，payload fingerprint 相同，缓存副本也未改变。
   root 记录的冷／热包阶段耗时约 `0.568 / 0.377 s`，仅为本次 publication/cache 阶段，
   排除源提取、hash 和画图，不能据此声称替身整体比 Body 快多少。

完整独立结果与可重运行脚本：

- [逐成员／逐量结果](../../../outputs/design/group_form_scale_acceptance/proxy-v2/source-numerical-independent.json)
- [执行日志](../../../outputs/design/group_form_scale_acceptance/proxy-v2/source-numerical-independent.log)
- [独立 verifier](../../../outputs/design/group_form_scale_acceptance/proxy-v2/verify_proxy_source_numerics.py)

从本工作区运行：

```powershell
pixi run python -B outputs/design/group_form_scale_acceptance/proxy-v2/verify_proxy_source_numerics.py
```

## 图像已查看及验收边界

独立打开并查看[新的 Analysis 采样平面／侧面图](../../../outputs/design/group_form_scale_ifc/smoke-20261124-analysis-proxy-v3/analysis_samples_plan_side.png)：
上下两行对应原三件组／两件组；同色样本与替身顶点在实际世界坐标中一致，
侧面也与已核对的高度范围相符。桌的平面显示为本次体块抽象，未沿用旧 Body 图。
图像 SHA256 为
`7425c05563fa7a0ce824fcd80849d7211705c6e6fc237d57786ca74ebaf5b192`，
与 view manifest 和冻结清单一致。这里查看的是采样与来源叠图，不据此证明所有有限采样差异都可被人辨认。

**关键限定仍有效：**不同体块拆法／内部面／重叠会改变表面质量和归一化，
当前验收确认“按所声明的替身源表面计算正确”，没有测出这种影响很小。
本版不求并集外皮，不推断占用体积，不证明精细本体等价，不估计有限采样误差，
不声称 37 组全场均已验收或该数值已获建筑学／审美标定。
本次也未接真实距离输出、启动邻域加权、Grid position、排列或其他包。

七文件及新产物若发生变化，本记录的 hash 范围不能自动覆盖变化后的状态。
版本 checkpoint 和 owner 整合留给 root；本验收不执行版本写入。
