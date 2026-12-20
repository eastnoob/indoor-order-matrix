# Group Evidence Design Index

[BIM 标注笔记](../superpowers/specs/2026-12-18-bim-ifc-minimal-tags-design.md)集中记录 IFC 原生字段、已有 OM 用途、一桌两椅与带窗墙的建模示例，以及指定模型核验结果。

**Isovist `.6f` 现行状态。** [独立证据包](../superpowers/plans/2026-10-26-group-attribution-evidence-field-implementation.md#isovist-package)已完成技术验收，见 [run04 图件与 Owner 评审](evidence/isovist-ifc-20261215.md#isovist-owner-reception)。[默认格心模式与显式连通片后备](isovist_3d_visibility_research_note_20261208.md#isovist-evidence-reuse)使用不同的观察权重。阶段 2 仍跳过、未完成。

**2026-12-15 全包 Owner 审查与 12-20 修复。** Isovist 的地面格与家具组共用观察域和面积分母；其余包保持各自的节点、参照、组对或场景语义。审查发现的问题已按[修复与验收记录](evidence-package-semantic-repair-plan-20261220.md)实施并做合成路径回归。原始审查证据仍保留在[Owner 审查](evidence/evidence-package-owner-audit-20261215.md)。

## 第二项复核 · 证据包结构

[11 项复核与验收记录](evidence/evidence-package-structure.md#第二项结构复核)涵盖 Trend 的发布引用、Isovist 的参数与缓存决定、Local Trend 的加工结果复用。Geometry Relation 继续用于成员对审计。

## 第三项复核 · 换一个目标，参照和权重会变吗

核对版本 `c8f4a1b5c3fc`。在同一场景、同一测量设置下，切换读取目标应保留其他目标的原读数。各位置能否直接比较，还取决于它们使用哪些参照、哪些参照有数据。

| 项目 | 比较时应固定或一并查看的条件 |
|---|---|
| [Isovist](../../features/isovist_field.py#L94) | 地面与家具组共用全部合格站位及其代表面积之和。视线未决时保留上下界，站位资格未知时暂停归一。 |
| [Local Trend](../../features/group_local_trend_adaptation.py#L735) | 全场共用距离和几何尺度。各组排除自身，按距离等因素加权。同一节点、同一参照类别的 A、B 共用有效参照及分母。场景摘要对有读数的节点等权平均。 |
| [Axis Potential](../../features/group_axis_potential_field.py#L472) 与 [Hierarchy](../../features/group_field_hierarchy.py#L403) | 每条参考轴对应一列支持值，列内不重新归一。每个方向族逐组取最大支持。比较均值时须区分全范围与排除参考组后的范围，并检查缺失行。 |
| [Grid / Frame](../../features/group_grid_alignment.py#L617) 与 Scene Grid | 轴网固定。各组的有效覆盖面积可不同，覆盖不全时只有局部方向均值。Scene Grid 原始记录描述同一轴网中的位置和组对关系。 |
| Free Space 与 Trend Alignment | 前者按同一网格与采样规则判定位置资格。后者描述各组自身几何，比较方向时要区分唯一长轴、正交框架和方向未定义。 |
| [Geometry Relation](../../features/group_geometry_relation_field.py#L121) | 原始间隙和交叠面积保留分析单位及其平方，跨模型比较前先换算。判定交叠的阈值统一用 m²。归一化间隙除以两成员面积和的平方根。 |
| [Distance](../../features/group_distance_evidence_package.py#L877) | 原始读数是组对距离。转为相对接近度时固定声明的组对集合，重新选取集合可能改变共同中位数或极值。 |
| [Form + Scale v7](../../features/group_form_scale_v7.py#L173) | 类别相似度按各类数量的交集总数除以并集总数。配对相似度只对同类匹配成员取平均，须同时看双方匹配覆盖率。 |

**缺失参照可能让局部均值升高。** 用[合成夹具](../../test/test_group_local_trend_adaptation.py#L15)放置三组等高、等长、等占用率的家具，无墙，横坐标为 0、1、3 m，方向为 0°、0°、90°。6 种输入顺序得到相同的 Local Trend A 值，依次为 0.532、0.518、0，场景均值为 0.350。只将第三组方向设为未知，前两组仅剩彼此可供比较，均值升至 1.000，状态为 `partial`，第三组无值。布局没有改善，变化来自参照缺失。即便缓存是 `fresh`，仍须看[各读数的状态](../../features/group_local_trend_publication.py#L69)、覆盖和参照范围。

**复核范围。** 第三项独立回归 76 项通过，另核对 7 项定向测试，各轮可能重叠。未重跑大型 IFC。

**交叉复核。** 仅读取已发布结果的子集不会改变保留行。删除输入组再计算则可能改变全场尺度。在缺失证据的 Local Trend 合成例中，10 条有值的 `partial` 经缓存、两种保存格式和公开通道读回均保留了状态。Axis 与 Hierarchy 的方向即使标 `computed`，也要看覆盖率，方向可算并不保证全部参照齐全。

**[Axis 支持者标记](../../features/group_axis_potential_field.py#L380)待修。** [定义](../superpowers/specs/2026-10-30-group-axis-potential-field-support-mapping.md#两种下游读法)要求只有自身提供正支持时才标 `anchor_only`。在 `c8f4a1b5c3fc` 上复现了两个边界情况。

- 合成输入中，自身清晰度为零，另一组独自提供正支持，仍被标为 `anchor_only`。当前 Trend 对等轴几何会回退至正交框架或未定义方向，此例限于 Axis 能接受的输入。
- 用确认范围入口传入两个正好垂直的长方形组。`cos²(90°)` 的浮点余量使另一组贡献约 `3×10⁻³³`，支持者被计为两个，漏标 `anchor_only`。修复应按贡献者身份判断，并让精确垂直的支持值为零，保留近垂直的真实小值。

## 证据包与证据来源各自回答什么问题

下表列出各项测量的对象和用途。能生成证据记录与具备[独立证据包的运行、缓存和读回能力](evidence/evidence-package-structure.md#package-owned-lifecycle--approved-2026-11-12)分开核对。

| 证据包或来源 | 当前主要计算 | 用来回答什么 |
| --- | --- | --- |
| [Free Space](../../features/free_space_evidence_package.py) | 判定网格采样位置是自由、占用还是不确定；可按格心或自由空间连通片采样。 | 为需要自由空间站位的计算提供位置准入。它不直接等于可走净宽或精确自由面积。 |
| [Grid / Frame](../../features/group_grid_alignment_evidence_package.py) | 将每个家具组整体投影与同一有限轴网比较，计算覆盖、相对轴线的位置及方向覆盖／偏差。 | 家具组相对设计轴网占了哪里，方向是否与轴线吻合。最终位置评价仍有暂停项。 |
| [Geometry Relation](../../features/group_geometry_relation_field.py)（保留审计用途） | 每对家具组一份记录，逐对保存跨组成员之间的边界间隙、接触、正面积交叠及来源。 | 哪些成员相接、相隔或交叠？组级汇总仍为 `deferred`。 |
| [Trend Alignment](evidence/group-trend-alignment-field-package-v2.md)（独立证据包） | 分析范围内每个合格家具组一份记录，保留整体几何方向框架和组内成员中心的排列轴。 | 家具组本体大致朝向什么方向，组内成员又沿什么方向排布？ |
| [Distance](../../features/group_distance_evidence_package.py) | 两组质心之间的直线距离；可选计算结合自由空间网格与入口偏移的路径距离。 | 两组直线相距多远；若启用路径计算，沿当前离散自由空间模型相距多远。路径值不是连续空间精确最短路证明。 |
| [Axis Potential](../../features/group_axis_potential_field.py) | 比较家具组轴向与参考组轴向，计算角度差、方向相似度、清晰度支持，并汇总场景方向支持；距离调制是单独可选项。 | 哪些组支持某条参考方向，以及全场方向是否集中。它不是物理力或概率。 |
| [Hierarchy](../../features/group_field_hierarchy.py) | 把同一分析平面上的家具组轴向组成可重叠的方向族，并计算各族支持分布。 | 场景中有哪些共享方向的组群及其支持情况；不据此推断家具归属或因果层级。 |
| [Local Trend](../../features/group_local_trend_evidence_package.py) | 在原家具组节点上计算 A／B 两种离散适配读数，分别保留家具组、墙体及组合参照，并提供场景摘要。 | 比较各家具组位置附近的局部方向适配情况；不是连续插值场或建筑质量分。 |
| [Form + Scale](../../features/group_form_scale_evidence_package.py) | 比较组对类别组成、成员替身形态分布、尺寸范围及成员对应记录。 | 看不同组的成员形态与尺度是重复、变化还是差异；不评选“最佳尺寸”或输出质量分。 |
| [Scene Grid](../../features/scene_grid_relation_evidence_package.py) | 描述一组完整家具组相对有限轴网的场景布局，并记录组质心端点、位移和组对直线距离。 | 看整组家具在轴网中的整体分布，以及组与组之间相对位移如何。 |
| [Isovist](../../features/isovist_evidence_package.py) | 对每个合格自由空间观察位置，按面积汇总其与地面格或家具组之间的直接视线关系；两类目标共用观察域和分母。 | 从自由空间的哪些位置能直接看见各地面格或家具组。占用格观察权重为零；不按可见表面积加权。 |

**Geometry Relation 暂不升级为独立证据包。** 保留现有计算、审计记录、[诊断图](evidence/geometry-relation-field-package-v1.md)和[候选分组实验](../../scripts/design/group_level/run_seed_candidate_profile_experiment.py)。目前未发现其他正式证据包使用这些成员对读数。[Trend 与它共用单组几何计算](../../features/group_self_description.py)，正式方向计算跳过跨组成员配对。历史文档里的“包”指当时交付的记录与图件。

**Geometry Relation 的判定范围。** 在坐标精度允许的范围内，面积严格超过 `overlap_area_tolerance_m2` 时才算交叠。默认 1 mm² 是可调整的项目初值，尚未做家具交叠校准。显式传 0 可识别任意可测的正面积交叠。见[修复记录](evidence-package-semantic-repair-plan-20261220.md#task-3-geometry-relation-overlap-area-parameter-and-cache-identity)。

**来源和排列轴。** Form + Scale 仅使用与当前采集来源一致的合格类别事实。Trend 的组内排列方向由成员中心的分布决定，米和毫米应给出一致的方向或未定义状态。整组轮廓的备用框架仅用于整组朝向。

**2026-12-20 家具组朝向与轴网分工（实现并合成验收）。**家具组始终是计算和报告单位。趋势对齐包负责判断整组朝向；唯一长轴仍用 180° 周期，等轴组可按整组外轮廓边框发布 90° 周期框架；整体轮廓仍方向不敏感则保留未定义状态。Grid 使用已发布方向，不重复分析组方向。轴势与 Local Trend 不把正交框架中的任一边当作唯一长轴，并记录排除。

**2026-12-20 Isovist 上游新鲜度（已修复与合成验收）。**Isovist 在本次证据包计算中核对引用的自由空间身份、地址、定位、原始状态和值；过期标为 stale，无法核实标为 unavailable。两者均不发布可用观察值。时间间隔不用于判断新鲜度。

**2026-12-20 保存结果读回状态（已修复）。**当前读回可用性与原始计算状态分别表达。来源不可用时通过 `saved_readback` 保留原状态和说明。

**2026-12-20 Isovist 占用／域外格读回（先测试后采用）。**零观察权重占用格和裁剪范围内的域外格保留 not-evaluated 状态与原因；不产生观察值。

**2026-12-20 自由空间离散复用（复现与等价验收）。**原格心和自由片占用判据保留；`STRtree` 只剪掉不可能相交的障碍物，最终结论仍由原精确几何测试产生。稀疏 100 物体夹具下，完整逐格证据指纹保持一致，候选谓词从每种模式 102,400 个全扫机会降为分别 96 和 299。它不把布尔格读数重新解释为连续自由面积。

**2026-12-20 轴势／层级平面一致性（防御性约束，已合成验收）。**拒绝同一次聚合中互不一致的已声明分析平面；没有指定平面的历史输入仍由统一显式包上下文接纳。层级子族的 `child_family_refs` 指向实际子族，完整状态由完整支持行决定。

**2026-12-20 面积容差（设计确认，适用范围待单独落实）。**若未来另行设计家具组整体投影的重叠关系，应使用独立绝对面积阈值，单位 m²；该阈值仅用于区分真实重叠与数值误差，不从长度容差推算。具体数值须依据模型精度并通过测试校准。此规则不改变当前 Geometry Relation 的成员级审计职责。

**2026-12-20 修复与当前边界。**逐包实现、局部 JJ checkpoint、计数证据和未验证边界见[实施与验收记录](evidence-package-semantic-repair-plan-20261220.md)。尚未推进 SQLite 替换、完整生产时间基准、全量测试或 fresh Blender / IFC 接受。

**以下为设计历史。** 视域条目中的“未实施”等状态按当时记录阅读。

**[Isovist 通用原则 §30](isovist_3d_visibility_research_note_20261208.md#isovist-defaults)。** 两个分量按已确认的类别采用默认行为，例外只影响对应部分。缺少决定性证据时保留未知。适用于站位、边界、部件遮挡和家具组，尚未实施。

**[家具几何 §31](isovist_3d_visibility_research_note_20261208.md#isovist-group-substitutes) 与 [计算决定 §32](isovist_3d_visibility_research_note_20261208.md#isovist-computation)。** 原组成员三维 `Analysis` 替身同时作为目标和遮挡物。[三维视域库复核 §33](isovist_3d_visibility_research_note_20261208.md#isovist-library-review) 记录 pysovist、t4gpd、Ladybug、Visilib 等的可用接口和局限。尚未实施。

**视域遮挡设计。** 通过 [§28](isovist_3d_visibility_research_note_20261208.md#isovist-ifc-component-ray-tracing-20261217) 的有限三维线段识别交点。普通玻璃默认放行，分析侧清单排除妨碍直视的玻璃，不需要透射率。真实框架与实体按交点遮挡，无法区分框和玻璃时保留未知。现有网格缺少面与部件的绑定，Pixi 中 `trimesh` 的射线查询缺少 `rtree`，后端仍待验证。未实施。
**2026-12-17 IFC 外墙属性与排除提案 §§26–27。**IFC4 有可选用的 `Pset_WallCommon.IsExternal`，指定 IFC 未导出，见[标准及模型核验 §26](isovist_3d_visibility_research_note_20261208.md#isovist-ifc-external-wall-property-20261217)。用户提出有明确外墙证据时不纳入 blocker 集合、缺属性时沿用边界证据；此规则会让射线忽略实体外墙，是项目约定，尚未实施，见[§27](isovist_3d_visibility_research_note_20261208.md#isovist-optional-external-wall-exclusion-20261217)。

**2026-12-17 `A`–`C` 端墙玻璃／高度。**[§24](isovist_3d_visibility_research_note_20261208.md#isovist-physical-wall-height-20261217) 补齐：清玻璃命中后沿线继续查询，实际低墙若不与该目标高度的三维线段相交则不挡。
**2026-12-17 [边界及外墙 §§23、25、27](isovist_3d_visibility_research_note_20261208.md#isovist-optional-external-wall-exclusion-20261217)。**合成轮廓和虚拟补线不挡视线；外墙的最新提案是有明确外部证据时从 blocker 集合排除，覆盖 §25 的物理墙面默认参与规则。该项目约定未实施，且可能忽略实际不透明外墙。

**视域站位设计。** 按 [§21](isovist_3d_visibility_research_note_20261208.md#isovist-free-value-input-20261215) 仅使用基础自由空间，默认不受可供区影响。预留的上游权重接口仅在用户明确要求时启用。[§22](isovist_3d_visibility_research_note_20261208.md#isovist-ifc-occlusion-20261215) 记录指定模型的门窗与吧台探查。

**2026-12-15 视域变量与站位规则已确认：**[直接视线联系覆盖率 §18](isovist_3d_visibility_research_note_20261208.md#isovist-unified-contact-field-20261215) 对空间眼点和家具组使用同一自由空间面积分母。家具组存在实际可见部分即形成联系，不累计表面积。按[用户决定 §20](isovist_3d_visibility_research_note_20261208.md#isovist-freespace-eligibility-20261215)，`freespace` 全部合法，不再筛选；占用格站位权重严格为 0，家具组仍可被看见。光学状态和数值验证见[§19](isovist_3d_visibility_research_note_20261208.md#isovist-accepted-definition-next-20261215)。未实施；下方同日记录保留为讨论历史。

**2026-12-15 视域变量用途审查（覆盖下方两量候选）：**回读 `.6f` 原任务、本地适配 D10/R11 与融合语义后，建议本包描述各站位的视觉可达性：可见空间及实体可见关系，为后续视觉关系评价提供条件。撤回“可见体积＋可见表面积”作为默认两分量，也不再优先把体积指定为最终主变量；体积仍可读作视域大小，总表面积未确立本项目用途。保留合格站位与观察者×目标结构，区分观察侧和目标侧。视觉条件的下游消费与最终单值映射未确定，不自动改 `.6e` 或新增融合票。详见[笔记 §17](isovist_3d_visibility_research_note_20261208.md#isovist-purpose-review-20261215)。设计判断未获最终确认，未实施。

以下同日 §14–16 条目保留探索历史；关于默认面积／体积量尺的推荐以 §17 修正为准。

**2026-12-15 视域离散基底与两分量建议：**用户追问载体及两个分量；当前候选将主结果统一挂在合格楼地面观察单元，保存可见空间体积 V（m³）和可见真实表面面积 A_vis（m²），并保留表面对象/类别分解。观察格×目标表面关系可按原组回读，家具组投影显示选定站位的组可见面积或跨观察面积汇总；不承载虚构的组中心人眼 isovist。二维 `free=true` 不是站立/净空证明，两个量不直接相加。详见[笔记 §16](isovist_3d_visibility_research_note_20261208.md#isovist-support-components-20261215)。尚未确认量尺或实施。

**2026-12-15 视域设计语义审查（修正上一候选建议）：**合法站位＋三维遮挡＋带身份最近命中符合几何主干；核心应明确为眼点的可见集合及其测量。用户所说“全部加总”可由可见表面片与眼点构成棱锥并累加体积，家具、地面和墙面共同限定可见域。优先建议标准可见体积作为基准标量场，同时保留几何与语义分解；“整体组织/一致性”是此前额外推断，本轮撤回其作为默认目标的建议。角占比加权属性仍是未确立的扩展，不称为标准 isovist 综合分。详见[笔记 §15](isovist_3d_visibility_research_note_20261208.md#isovist-semantic-review-20261215)。这是定义审查与候选修正，未实施、未验收。

**2026-12-15 从所见整体构造视域场（用户目标已明确，数学设计为候选）：**最终输出须为空间场；本次将“站在一点看到的全部加总”理解为以观察位置组织可见整体，而不是只数可见家具组或只求空体积。推荐复用 isovist/网格求交，先保留带语义、距离、方向与来源的首个可信命中，再按已定义测度产生场值；完整封闭场景的全表面角占比直接求和恒为一，不能作为最终分数。立体角是几何权重，不是注意权重；原 `.6e` 分数可见加权仅是另一个待审议的映射。详见[研究笔记 §14](isovist_3d_visibility_research_note_20261208.md#visible-scene-field-design-20261215)。未增加手调权重、生产实现或新验收；不把候选结构记为用户已批准。

**2026-12-09 视域目标澄清（目标语义由用户纠正，算法仍为候选）：**“人不能站在家具上”只限制观察点准入；家具组既被看见，也可遮挡其他目标。地面也可被看见，但作为独立实体表面通道与自由空间体积区分。候选设计保留有效地面观察位置与家具组的可见关系，允许按位置或按组读取；自由空间体积、地板表面、家具组表面分别统计，现有组/墙预算不改。带身份首命中射线、可见立体角、地面表面可见面积与组级汇总是待审议方案，未实现、未验收，也不启动 `.6f` 实施。详见[研究笔记 §13.1b](isovist_3d_visibility_research_note_20261208.md#131b-观察点被看见的家具与结果离散域2026-12-09-修正)及[§13.1c](isovist_3d_visibility_research_note_20261208.md#131c-地面作为可见表面而非自由空间体积)。

**2026-12-08 接收核验索引：**完整调用链、`current_owner`／retained 调用说明、G0–G4 技术范围、基线缓存限制与保留结果绝对地址见[本地接收记录](evidence/local-trend-owner-acceptance-20261208.md)。主目录已本地接收，339 项合同回归及主目录保留 Body 重算通过；G5、`.6e` 与用户正式验收保持开放。

**当前本地适配实施范围，2026-12-03：**阶段 2 继续跳过、未完成；用户后续
单独授权 `.6e` 按 [R55](../superpowers/specs/2026-12-02-group-local-trend-adaptation-design.md)
持续实施。隔离 own-JJ 工作线已接受范围 helper `46994497` 和组／墙事实层
`dcc7aad4`、A/B 数值核 `ae027b4d` 和发布／缓存 `1a77cfd2`；后者范围审计修复的
独立 43 项及公开 API 暖缓存探针通过。既有入口接门与 adapter owner 类现已接受于
`15c4646e`，最终独立 233 项与三项恢复／并发探针通过。Task6 原生输出路径已在
`1c9644ed` 本地验收：独立原失败探针与 224 项通过。完整既有回归已执行，
4264 通过、58 跳过、19 失败、10 准备错误，分类见实施证据。Task 7 已交付 A/B
原组对和原组墙、四流节点和全场同平面查看及旧 pin 兼容回放，157 项相关检查通过。
最终独立复审与版本以实施证据指向的收据为准。真实 live 接线、当前 IFC／域、
浏览器、实际图面及感知实验仍待完成。
`.6`／`.6d` 暂缓、`.6f`／阶段 3 不启动。
[实施证据](evidence/group-local-trend-adaptation-implementation.md)拥有测试、字节与 JJ 收据；
下方较早的排期描述保留为历史，不覆盖当前用户决定。

下面保留主目录 2026-12-01/02 的原始研究与用户决定；其中未实施说明是当日历史。

**阶段 2 当前跳过，2026-12-01：**用户明确将阶段 2 标为跳过、未完成；已完成
子项与证据保留，未完成项继续不勾选且不自动进入阶段 3。全空间排列 `.6d` 及对应
`.6` 契约审阅仍保留为暂缓项，移除其作为阶段 2 完成必要条件的要求；新增 `.6e`
本地趋势适配包与 `.6f` 视域遮挡包也保留为待设计/完成的未勾选任务。用户单独授权
新独立子 chat 先讨论 `.6e` 设计；不恢复排列或启动新包实现，不将暂缓记成完成。
详见[维护清单当前决定](../superpowers/plans/2026-10-26-group-attribution-evidence-field-implementation.md#stage2-current-priority-20261201)。

**本地适配概念澄清与访谈（2026-12-01）：**用户定义为一个东西与附近更大他者的
统一程度；参照包括群体／多数与墙体等强实体。完整预期包含形态、款式、势，当前
仅用势，包说明须明示预期与当前覆盖。[讨论笔记](group-local-trend-adaptation-design-note.md)
区分用户确认、已有实现、候选建议和未决规则；scope、参照冲突与数值规则未冻结，
`.6e` 实现和验收均未开始，阶段状态不变。
**已有层核对（同日）：**势包 `FieldFamily / hierarchy` 已实现可重叠的更大方向
组织、逐组支持与家族方向；其形成不使用空间距离，不能直接等同于附近多数。
复用边界和历史 axis-only 验收范围见[笔记 §2.1](group-local-trend-adaptation-design-note.md)。
**主体方向来源（R31）：**用户选择以整个家具组的综合方向作为本地适配主体方向，
优先使用已有`overall_group_axis`；局部参照对象及其方向、scope和总分合成仍未决。
**墙体方向关系（R32/R33）：**用户确认每面／每段墙保留自身长轴方向，分别与家具组
的`overall_group_axis`比较；不预先合成单一墙向。墙体关系的家具组级汇总仍未决。
**最终组织形式（R34）：**用户确认最终结果应形成空间场；墙体／家具组配对是局部观测，
逐配对来源先保留，家具组级分数可作为场的派生读数。场的构造和量尺仍未冻结。
**场的离散性（R35已确认）：**用户确认`.6e`首版只在家具组节点上形成离散场；连续空间
场、region网格场及传播／插值语义暂不带入当前包。
**全配对关系（R36）：**用户明确“两两配对”是每个家具组与 scope 内所有相关墙体和其
他家具组逐一配对；不选择唯一参照对象，具体节点合成仍未冻结。
**配对方向（R37复核中）：**现有组对渠道是无序组对；建议不要自动复制反向原始关系。
只有在主体／参照角色产生不同语义时，才增加方向化派生读数；墙体通常只作为家具组参照。
**参照关系澄清（同日）：**用户提出相对墙体低、相对群体高可以并存，各自保留
依据；“实体权重强于群体”作为候选优先原则记录，综合用途与数值规则待定。
不把群体对墙结论直接复制到各成员。详见[访谈 R3](group-local-trend-adaptation-design-note.md)。
**研究与参数约束（同日）：**用户明确永不手动定义参数、阈值或权重，先通过
Consensus、ScanSci PDF 和三路独立研究核证实体/群体参照及有序感命题。
[文献核对](evidence/local-adaptation-literature-review-2026-12-01.md)区分条件性边界作用、
方向组织的直接有序评价证据和记忆/偏好代理；补核 306 人货架实验与 22 人统一
斜置工作室研究，未将实体恒优先或当前本地适配的独立因果效应记为已验证。
未选择评分公式，`.6e` 和阶段状态不变。
**继续寻求支持（同日）：**[第二轮核读](evidence/local-adaptation-support-followup-2026-12-01.md)
补入物体—框架方向 fit、场景驱动朝向预期及内外框参照实验，支持有效参照参与
局部适配的机制；与直接 order 研究的完整连接仍为假设。实体恒优先未确立，
没有引入任何评分参数；访谈 R5、Consensus 第二轮与 ScanSci 队列已维护。
**建筑学主线（同日）：**用户明确以建筑学为主要依据。[原典核读](evidence/local-adaptation-architectural-grounding-2026-12-01.md)
记录 Ching 的部分—整体秩序／共同基准／家具与围合、Alexander 的情境适配及
Habraken 的环境层级；区分理论支持、项目解释与感知实验证明。R6 已维护，
实体恒优先与量化规则仍未冻结。
**Zotero研究归档（同日）：**“本地违背”已回读14条文献（11新增、3复用）、
11条子笔记、3条带原文献链接的独立研究笔记及1条综合论证笔记。
原3条的子笔记挂接因当前接口限制尚未完成；详见[归档回执](evidence/local-adaptation-zotero-archive-2026-12-01.md)。
[独立论证](evidence/local-adaptation-argumentation-2026-12-01.md)串联建筑学主线与
分段实验支持，并保留反例和未决连接；不冻结评分或推进阶段与实现状态。
**本地适配计算设计（同日，R10）：**用户倾向保留不同参照下的关系，并优先探索
能合成一个总体适配分。讨论转入计算语义；R11已撤回此前以跨墙可见性澄清本地
参照资格的追问，用户明确视域遮挡应归独立`.6f`。R12／R13转向参照重要性，
用户确认高度是一项依据，长度与连续性也可能改变先后；未选择属性组合量法。
R14另确认，其他条件与重要性不变时，改善对较弱参照的适配也应提高总分；
R15中助手曾据Merrell原文推荐允许平行／正交支持适配；R17用户进一步决定
并列保留A同轴适配（0°高、向90°逐渐降低）与B正交框架适配（0°／90°附近行为
等价、两端高而中间斜向低），后续通过实验比较，未选择赢家、函数或实验方案。
**双输出澄清（2026-12-02，R18）：**用户明确同一份输入每次同时输出独立具名的
A／B两个结果，不作为互斥选项，也不平均合并；这项输出要求已记录，尚未实现。
R16已核现有coherence／支持读数会受方向抵消影响，但没有本地适配总分的
独立散度扣分；不能无解释把惩罚正交的旧读数叠乘到B。不将`.6f`自动设为本包前置。
已有方向家族不使用位置／距离，不能直接当作本地群体。尚未选择计算路线、
合成函数或参数，`.6e`仍未完成，详见[持续讨论笔记](group-local-trend-adaptation-design-note.md)。
边界高度文献的[增量核对与Zotero回执](evidence/local-adaptation-height-source-archive-2026-12-01.md)
另记原论文复用、关联笔记及尚未完成的原条目归类／挂子边界。
**整体算法优先（2026-12-02，R20）：**用户要求先解释配对、全局分数及未来场，
R19自身贡献问题暂停、未回答。[讨论笔记R20](group-local-trend-adaptation-design-note.md)
记录助手候选：对象到墙／群体参照的关系矩阵，同次A／B，分别合成对象读数与场景
摘要，保留未来位置／方向查询场所需信息；不预压为单根全局方向。归一化参照作用
汇总和等计原组场景均值仅供审阅，未获用户选择；作用量尚未定义，不手填权重或
几何映射，也不重复计入分段墙／重叠家族。关系场可复用现有框架，连续空间场
仍需位置作用规则；没有冻结公式、运行时修改或完成验收，阶段状态保持不变。
**欧氏衰减与共同贡献（同日，R21）：**用户再次明确最小单位是家具组，并提出
对其他组及墙体两两配对、使用距离包欧氏衰减。助手推荐真实原组逐次贡献、按方向
共同作用，先不另造硬群体再重复加票；适配程度与支持规模分开。组对欧氏渠道实际
为质心到质心，墙距及共同量尺尚无定义，具体加工函数也未选定。附近同向组数量
是否应增强相对墙的影响待用户回答，墙高／长度／连续性的作用仍未解决；详见
[R21持续笔记](group-local-trend-adaptation-design-note.md)。没有新增公式实现或完成验收。
**高度作用候选（同日，R22）：**用户先追问如何落实越高权重越大。助手提出
实测高度×距离衰减，再按总作用归一化；它在固定其他条件时增加该参照作用，
不保证适配分升高。线性比例是待审阅候选，不由单调性唯一推出；组／墙高度的
可比定义、长度／连续性作用及距离加工仍未定。群体数量问题未答；详见
[R22持续笔记](group-local-trend-adaptation-design-note.md)，未授权实现或完成验收。
**家具高度来源（同日，R23）：**官方IFC家具属性集包含`NominalHeight`，当前
指定IFC文本未检出该字段，未推断不存在所有自定义高度。现有Form＋Scale从完整
Analysis/MassPatch三维替身顶点沿统一竖向计算逐件H；它不是标称参数或原实物
准确性证明。现有组描述没有单一组H，当轮尚未选择组高聚合，也不批准
R22线性权重。源码、标准及只读范围见[R23持续笔记](group-local-trend-adaptation-design-note.md)。
**组高候选比较（同日，R24）：**用户问平均或最高，助手建议以原成员高度算术
平均描述组的通常竖向尺度、最高成员高度另作描述；当轮尚未选择，保留为历史。区分成员
最高高度与整组竖向跨度，缺失不得静默删去后称完整均值；没有统计参数不等于
统计选择已获验证。见[R24笔记](group-local-trend-adaptation-design-note.md)，未新增代码或渠道。
**组高口径决定（同日，R25）：**用户授权助手决定平均或最高后，助手选定原家具
成员自身物理高度的算术平均；每个原家具实例计一次，最高成员高度另作描述。
组高聚合设计已确定、尚未实现；缺高不补0或静默剔除，不用标高、平面height或
整组竖向跨度代替。高度×距离、参照权重、墙距与总算法仍未选定，`.6e`和阶段2
继续未完成。见[R25决定与边界](group-local-trend-adaptation-design-note.md)，Zotero状态由
[实际归档回执](evidence/local-adaptation-height-source-archive-2026-12-01.md)维护。
本轮已回读R25决定`LNDJTGBX`及R21历史候选补存`383M44R3`；旧条目保留，
目标分类最终核验26项。R23后续首次预检连接重置，仍待归档，不声称全部同步。
**围合region与墙参照核对（同日，R26）：**选墙围合域投影的设计规定确实存在，
自由空间／路径链已有精确domain门控，但当前没有所有包统一几何筛域的强制层；
趋势／势／Form＋Scale／Grid独立入口仍按各自scope。83项定向现有回归通过，
验证域内外／洞／边界接触、边界成员的室内占用排除及原事实保留，不是新IFC验收。
围合墙源引用仍在确认域及原场景中；`boundary_member_source_ids`的排除声明
不等于通用完整墙名册，不能拿occupancy反推`.6e`参照。助手建议区分被评／查询域
与围合墙参照上下文，按确认域墙源引用保留参照；不扩域或加buffer，真正其他
域外墙、相关墙段／面及距离规则当轮未定。见[R26核对与候选](group-local-trend-adaptation-design-note.md)。
该轮未获新的范围批准、没有实现；后续用户的墙范围决定见R27。
**墙参照范围确认（同日，R27）：**用户确定包含region内全部墙与生成该region时
使用的围合墙，其余域外墙不纳入。同一原墙源去重，不要求围合墙中心或整墙落在
域内，不按强弱筛去域内墙，也不扩大region或加buffer。墙范围已确定、尚未实现；
具体跨边界判定、相关墙段／面、墙距、作用权重及家具组scope仍待合同明确。
见[R27决定](group-local-trend-adaptation-design-note.md)，`.6e`及阶段状态不变。

**统一region运行范围（同日，R28）：**用户要求所有模型级分析始终限定在设定好的
region，并评估／推进此前各包的统一前置门。源码核对确认是既有B4墙体围合机制；
确认候选可直接成为`AnalysisDomain`，原生`IfcSpace`创建是另一路实际功能，
Saved Region本身不恢复当前确认。当前并非所有包已强制筛域。原组准入与完整
几何测量分开；R29已确定正面积跨界组纳入并保留完整几何，R30已确定零面积边界接触只保留审计、不进入数值计算，
不暗选或裁组。范围门／入口／缓存／重聚合
及指定源验证列入[主清单](../superpowers/plans/2026-10-26-group-attribution-evidence-field-implementation.md#confirmed-region-scope-gate-20261202)
与[改造草案](../superpowers/plans/2026-12-02-confirmed-analysis-domain-scope-gate.md)，
均未实施／验收。R28不授权`.6e`评分、不恢复阶段2／3、`.6d`、`.6f`或Grid位置。
详见[持续笔记R28](group-local-trend-adaptation-design-note.md)，Zotero状态由归档日志维护。

**Form + Scale 主目录已本地接入（2026-12-01）。** v7／算法 v3 当前实物
回放、新静态图及 107 文件已独立核验；主目录原样十四模块回归 343 项通过。
[owner checklist、回退与保留图页](evidence/group-form-scale-owner-acceptance-2026-12-01.md)
区分历史 v1 用户认可、新 v3 技术检查与本次用户静态图认可，以及未完成的交互／实物标定。
`.6c` 整项仍开放，Grid 最终位置与排列不恢复；下方接入前记录保留为历史。

**Form + Scale v7 / algorithm v3 real replay, 2026-12-01:** actual authenticated IFC reread, full geometry, cold/warm and no-reuse comparison, new two-main-metric plan maps and matrices. [Current evidence](evidence/group-form-scale-implementation-v1.md#v7-algorithm-v3-real-replay-20261201) separates this technical inspection from old v1 user image acceptance. Browser interaction, owner integration, physical calibration and whole `.6c` remain open.

**Owner-accepted local integration, 2026-11-23:** full Grid source history and the
position-pause decision are now in the main workspace. Independent SPEC PASS /
QUALITY PASS and owner acceptance are recorded in the [integration gates and rollback record](evidence/grid-owner-integration-2026-11-23.md).
Direction D remains complete; final position stays paused. Original D and
position artifacts remain in their retained sibling workspaces, not main.
Package defaults remain raw-only and scene position remains opt-in; the older
Grid IFC design runner still explicitly produces its descriptive B and D.

One-line decisions for the furniture-group evidence work. Keep this index
short. Each entry points to the implementation or the design record that owns
the detail.

**Form + Scale field-goal correction, 2026-11-24:** the user rejects interactive
lookup as the design goal. [Research note §10](group-form-scale-context-research-note.md#10-按场目标重写的设计提案2026-11-24)
proposes full-scope fields anchored by actual groups: pairwise inputs, explicit
form/member-size channels and raw Euclidean metres. The user requires no
artificial thresholds; the length-scale/kernel proposal is withdrawn. No radius,
top-K, similarity cutoff or distance weight is selected. This is an unapproved
field-structure proposal; §9's viewer-first recommendation is withdrawn. No
implementation or actual distance adoption; all 666 spatial channels and `.6c`
acceptance remain open.

**Form + Scale output/cache audit, 2026-11-24:** [Research note §10.6](group-form-scale-context-research-note.md#106-正式输出及证据包缓存落点规范核对2026-11-24)
places the proposed reference field in core raw alongside the five existing
channels; optional processed remains separate. Final semantic CacheStore binding
is not yet implemented; current ordinary raw receipts contain no new field.

**Form + Scale numerical output port, 2026-11-24:** the raw five-channel
publication remains the default. An explicit `group_form_scale_standardize_form_values`
processor now provides DF/cF divided by the theoretical `sqrt(2)` bound while
retaining H/L/W, ratios, composition and spatial references in their native
scales. It has an independent processed identity/cache and introduces no
threshold, distance weighting or fused score; the reference field remains deferred.

**Form + Scale source correction, 2026-11-24:** user now chooses existing
Analysis/MassPatch as the only sampling source. The v2 contract retains saved
overlapping/internal proxy surfaces and labels H/L/W as substitute extents;
historical Body acceptance below does not verify the new source. Corrected
input/package/runner and fresh designated-source verification now pass:122 focused
tests, independent SPEC/QUALITY and all five members' full source arrays/640 points.
See [acceptance](evidence/group-form-scale-proxy-independent-acceptance.md); no arrangement
or Grid-position restart, overlap/calibration/full-scene architectural acceptance remains open.

**Actual Form + Scale delivery, 2026-11-24:** bounded14-recipe sensitivity and
complete37/95-member/666-pair/4386-row publication now exist with a standalone
[readable results page](../../outputs/design/group_form_scale_view/real37-20261124/index.html).
All intrinsic form rows are computed; all spatial channels remain unavailable.
Viewer data/JS checks pass; browser visual review is incomplete after URL
verification stopped Computer Use. Exploratory recipe, architectural calibration
and visual acceptance remain distinct; see the existing execution ledger.

**Form + Scale category-count and paired-furniture v7, 2026-11-30 (provisional):**
explicit `version="7"` publishes two separate 0--1 channels for each original
group pair: `group_category_count_similarity` is multiset Jaccard over authenticated
categories and counts; `group_paired_furniture_similarity` is one-to-one matching
within shared categories, prioritizing the same nominal model and then measured
H/L/W plus source surface form. Assignment priority and direct similarity are
separate: direct unit similarity requires equal occurrence-bound `type_ref` and
`variant_ref` plus qualified source evidence that the variant covers extents.
Numeric requests measure usable geometry on these edges too, so extent or surface
disagreement can lower their continuous edge score. If geometry is unavailable,
the qualified identity retains its unit score; non-equivalent missing geometry
remains bounded/statused. With no confirmed shared category, the paired channel
is not applicable. The historical algorithm v1 replay covers 37 groups, 95 members and
666 pairs, including G01/G16 (0.666667, 1.000000) and G01/G04
(1.000000, 0.911166). The v3 implementation and regression suite distinguish an
exact scalar from a unique member assignment and invalidate v1/v2 cache receipts;
the historical algorithm v1 source envelopes are not a v3 replay because they lack newly
requested geometry for nominal same-model, non-equivalent edges. This remains
a trial: the real scene contains no qualified effective-variant refs and only
one chair substitution across models, so cross-model calibration and real-scene
validation of the identity rule remain open.
[v7 evidence](evidence/group-form-scale-implementation-v1.md#category-count-and-paired-furniture-v7);
`features/group_form_scale_v7.py`.

**Historical Body first implementation, 2026-11-24:** the user authorized readiness
assessment and code. The numerical kernel and qualified neutral Body/five-channel
publication and designated two-group IFC runner are independently SPEC/QUALITY PASS.
Final focused regression passes 102 tests; unchanged shared interfaces retain
186 passing tests. Native vertex merging failed coverage despite correct extrema;
the accepted runner directly reads saved triangular Body facets and independently
matches all five members' complete source arrays. The [implementation plan](../superpowers/plans/2026-11-24-group-form-scale-implementation.md)
and [execution evidence](evidence/group-form-scale-implementation-v1.md) own historical Body
acceptance. Calibration and whole-scene architectural validation remain open;
this supersedes older Form + Scale deferral statements, without restarting arrangement
or Grid final position.

**Form + Scale semantic clarification, 2026-11-24:** non-repeating forms remain
valid relations: compare their form difference and each named dimension, preserving
scale links or contrasts and spatial references. Repetition is not an admission
gate; no new classifier, threshold or part-level explanation is introduced. See
the [final contract §1](../superpowers/specs/2026-11-24-group-form-scale-output-numerical-contract.md#1-建筑学语义与范围).

**Historical Grid status, 2026-11-21:** [Position-package status note](grid-position-current-status.md)
consolidates the old colour-compression/attribution diagnosis, candidate comparison
and open G0 gate; no replacement algorithm is selected or accepted.

**Historical Grid gate, 2026-11-21:** [Individual positional-deviation semantics are
NOT CLEARED; normalization-only revision is ON HOLD](evidence/grid-position-algorithm-semantic-audit-2026-11-21.md).
A strict-interior/all-distinct witness reproduces a falling target local/raw
attribution despite increasing target-to-fixed L1 distances and global J.
Earlier numerical/formula/lineage/technical image passes remain within that
scope; the implemented per-group row below is not semantic acceptance. No
replacement estimator or output conversion is accepted for production; D is unchanged.

**User semantic-retention directive:** preserve the
[original per-group Grid-relative layout-recurrence meaning](evidence/per-group-position-scalar-grill-2026-11-21.md).
The [location-constraint increment candidate](evidence/grid-position-location-constraint-repair-design-2026-11-21.md)
has bounded mathematical/small-control support, but has not established that
semantic preservation. Its implementation recommendation is withdrawn; retain
it as research-only. Actual37 integration/new images are unrun; the v1 row below
retains historical technical scope, not semantic acceptance.

| Decision | Meaning | Status | Code / evidence |
| --- | --- | --- | --- |
| Form + Scale / context | V2 samples existing Analysis/MassPatch source surfaces with overlap/internal faces retained; H/L/W are substitute extents. It describes form repetition, variation and difference alongside named H/L/W, B/A ratios, original counts and spatial references. Five raw channels preserve original-group targets and every member-pair row; DF∈[0,√2] describes member form distribution. No size winner, DS\|F, threshold or quality score. | Corrected Analysis kernel/publication/direct-source runner independently SPEC/QUALITY PASS;122 focused tests and complete source/sample verification pass. Source-array acceptance covers two original groups/five members; subsequent complete37/95-member/666-pair/4386-row publication and a standalone readable view now exist. View data/JS checks pass; browser visual acceptance is incomplete. Explicit recipe, source qualifications, states and cache binding are implemented. Sampling/angle calibration, whole-scene discrimination and architectural acceptance remain open; arrangement and Grid position stay paused. | [Contract](../superpowers/specs/2026-11-24-group-form-scale-output-numerical-contract.md); [Research](group-form-scale-context-research-note.md); [Implementation evidence](evidence/group-form-scale-implementation-v1.md) |
| Package-owned lifecycle | Complete package includes entry, algorithms, raw/processed artifacts, cache policy and storage adapter; compose existing functions/template, preserve layering, content/freshness distinction and historical raw compatibility. | Locally verified; SPEC PASS / QUALITY PASS; 353 combined tests and separate retained hierarchy acceptance | [Lifecycle plan](../superpowers/plans/2026-11-12-evidence-package-lifecycle.md); [Structure](evidence/evidence-package-structure.md#package-owned-lifecycle--approved-2026-11-12) |
| Symmetric reciprocal distance output | Full-scope endpoint-normalized reciprocal gives .99/.01 with equal margins; fixed .01 is a trial convention. Preserve raw distance, lineage and prior processors. | Independently verified: 173 tests, 666 readings, actual PNGs; user visual judgment separate | `features/group_distance_evidence_package.py`; [Maintained checklist](group-distance-decay-development-note.md#对称反比例输出实现与模型测试2026-11-12) |
| Linear distance comparison | Full-scope `.01+.99*(max-d)/(max-min)` preserves distance-gap ratios; fixed .01 is a trial convention. Raw/reciprocal retained; no potential integration. | Independently verified: 154 tests, 666 exact readings, actual PNGs; user visual judgment pending | `features/group_distance_evidence_package.py`; [Trial/checklist](group-distance-decay-development-note.md#线性正底座对照试验2026-11-12) |
| Public unit | A furniture group is the active analysis unit; single-furniture channels remain suppressed/audit. | Confirmed, implemented | `features/group_trend_alignment_field.py`; `features/group_geometry_relation_field.py` |
| Group axis | `overall_group_axis` is the whole-group PCA major axis, undirected modulo 180°. | Confirmed, implemented | `features/group_self_description.py`; `features/group_trend_alignment_field.py` |
| Axis clarity | `strength = (λ1−λ2)/(λ1+λ2)` describes how clearly one group axis is expressed; it is not probability or physical force. | Confirmed, implemented | `features/group_self_description.py`; `test/test_group_axis_potential_field.py` |
| Axis potential aggregate | Use clarity-weighted doubled-angle resultant; keep direction, coherence, support, coverage and exclusions separate. | Confirmed, implemented | `features/group_axis_potential_field.py`; `outputs/design/group_axis_potential_ifc/run_20261029T010230Z/` |
| Axis relation | Every unordered full-scope pair is only a relation address; preserve angle, `cos²(δ)`, clarity similarity, and `min(ca,cb)` support separately. No combined score or extra global-resultant vote. | Confirmed, implemented | `features/group_axis_potential_field.py`; `scripts/design/group_level/run_group_axis_relation_ifc.py`; `outputs/design/group_axis_relation_diagnostic/run_20261029T131057Z/`; detailed rule in `docs/project/group-potential-and-trend-design-note.md` |
| Package output | A package owns its output function; source envelopes/channels are preserved and derived channels are additive and traceable. | Confirmed, implemented | `features/field_core.py`; `docs/superpowers/specs/2026-10-28-evidence-package-output-contract.md` |
| Optional processed port | Keep existing raw publication and cache; per-package processor defaults off. Missing function returns `OUTPUT_FUNCTION_NOT_CONFIGURED` with no value; errors/nonfresh input have separate empty results. Runtime processing identity is separate; no default formula. | User confirmed; implementation/acceptance tracked in plan | [`Package structure`](evidence/evidence-package-structure.md); [`Optional-processing checklist`](../superpowers/plans/2026-11-12-evidence-package-optional-processing.md); `features/field_core.py` |
| Pure-distance processed trial | User-confirmed scope-median `m/(m+d)` preserves raw metres and uses one ruler across all pairs; observed farthest need not approach zero, and scope changes may change values. No sizes, potential rule or physical calibration. | Confirmed working rule; unchanged implementation/visuals reused; acceptance in note | [`Trial checklist`](group-distance-decay-development-note.md#optional-processed-port-pure-distance-trial2026-11-12); `features/group_distance_evidence_package.py`; `scripts/design/group_level/run_group_distance_processed_ifc.py` |
| Free-space package | One descriptive `free_space` channel per lattice cell uses the shared envelope/package/output/contract/freshness path; one retained compact result preserves raw occupancy, six statuses and seven sample fields. The adapter owns compute/cache reuse; saved publication remains historical and does not assert live currentness. | Implemented; retained decode/readback and focused tests verified; native preview/user visual acceptance remain separate | `features/free_space_evidence_package.py`; `adapters/free_space_evidence_package.py`; [`Package evidence ledger`](evidence/free-space-evidence-package-2026-11-07.md); [`Exact reading guide`](../free_space_result_reading.md) |
| Package minimum standard | Every package declares producer/function identity, source channels, deterministic targets, query/scope/plane, dependency fingerprints, channel semantics, normalization, freshness, and visualization manifest; shared core reuses the existing envelope/output/status contracts. | Design baseline | `docs/superpowers/specs/2026-10-30-evidence-package-minimal-standard.md` |
| Package cohesion | Each package owns its calculations and remains independently runnable. Existing `evaluate(source_envelopes)` calls stay compatible; opted-in packages may add explicit channel dependencies. Retain pure-axis/source channels; conditioned or joint results are additive, without automatic extra votes. The distance kernel remains reusable computation with a separate two-channel evidence-package wrapper; the potential package now has a default-off experimental `distance_modulated_axis_support` channel through an explicit typed processed dependency. | User-confirmed design; shared cross-package readback verified; experimental distance-to-potential integration implemented and independently accepted at the artifact/runner level; production formula remains unfrozen | [`Package minimum standard`](../superpowers/specs/2026-10-30-evidence-package-minimal-standard.md); `features/field_core.py`; `features/group_axis_potential_field.py`; [`Distance-potential evidence`](evidence/distance-potential-integration-2026-11-15.md) |
| Cross-package readback | Complete package/output/target/channel addresses allow different targets of the same channel. Fixed-v1 JSON readers reuse validated types; serialized payload fingerprint binds observations/status/provenance, while computation identity, file SHA and current-contract freshness remain distinct. Independent `current_source_envelopes` bind target/query/channels/cache/raw status/value/support/source IDs, excluding outer audit provenance, before numeric use; missing sources are unavailable and mismatches rejected. A supplied graph must cover nodes and match actual declarations before execution; no-graph calls retain legacy limits. Stale/unavailable derived observations are null. The distance-conditioned potential trial uses this path and preserves the upstream raw and processed ports. | Shared contract and faithful retained readback verified; experimental distance-to-potential integration is default-off and remains outside production fusion/calibration | [`Structure and readback design`](evidence/evidence-package-structure.md); [`Rollout plan`](../superpowers/plans/2026-11-09-evidence-package-integration-cleanup.md); [`Evidence`](evidence/evidence-package-integration-cleanup-2026-11-09.md); `features/field_core.py` |
| Channel traceability | Existing channel provenance identifies method/algorithm/schema when declared, otherwise package function/version scoped by channel; `derived_from`, source cache fingerprints and explicit dependencies bind actual inputs. Full channel content can use the existing fingerprint helper; geometry/trend inherit envelope metadata. | Design settled for current producers; no additional algorithm/snapshot class required | [`Package structure`](evidence/evidence-package-structure.md); [`Producer matrix`](evidence/evidence-package-integration-cleanup-2026-11-09.md#2026-11-10-saved-snapshot-rollout) |
| Fusion output / research | 支持输出非负且越大越支持；正式底层保留完整向量。建议同问题、固定配方、完整覆盖时以等语义证据族均值给单值，未知凸权重范围作旁侧诊断；场支持映射仍待定。 | 正向约束已确认；融合建议待审阅、未实现 | `docs/project/evidence-field-fusion-kernel-research-note.md` |
| Geometry package | Group geometry relations are descriptive observations only; they do not create support, strength, candidates or membership. | Confirmed, implemented | `features/group_geometry_relation_field.py` |
| Potential field identity | Every usable actual whole-group axis supplies an anchored reference view; all qualified scope groups remain rows. No fixed region/K, threshold, winner or discovered-cluster claim. | Implemented, replay-validated; current result accepted 2026-10-31 (.12.6) | [`Identity/generation protocol`](../superpowers/specs/2026-10-30-group-axis-potential-field-identity-and-generation-protocol.md); [`IFC replay evidence`](evidence/group-axis-source-axis-field-v1.md); [`Visual review`](evidence/group-axis-source-axis-visual-preview-v1.md) |
| Potential field support | `S(g,alpha)=c_g cos²(theta_g−alpha)` is a reference-conditioned projection; preserve complete E/channels/status/lineage, not a replacement general M. Self retained; non-self profile excludes anchor; package signature unchanged. | Implemented, replay-validated; current result accepted 2026-10-31 (.12.6) | [`Support mapping`](../superpowers/specs/2026-10-30-group-axis-potential-field-support-mapping.md); [`IFC replay evidence`](evidence/group-axis-source-axis-field-v1.md); [`Visual review`](evidence/group-axis-source-axis-visual-preview-v1.md) |
| Soft-view direction | Read-only `Q_k=ΣS(g,k)exp(i2theta_g)` uses support once, includes/identifies self and anchor_only, never updates reference or validates support. | Implemented, replay-validated; current result accepted 2026-10-31 (.12.6) | [`Identity/generation protocol`](../superpowers/specs/2026-10-30-group-axis-potential-field-identity-and-generation-protocol.md); [`IFC replay evidence`](evidence/group-axis-source-axis-field-v1.md); [`Visual review`](evidence/group-axis-source-axis-visual-preview-v1.md) |
| Field hierarchy / merge | Owner-selected circular angular-arc recipe over exact source-axis direction classes: `beta<90°`, all retained leaves/small families, `J_F(g)=max S(g,k)`, complementary residual against `P\F`, scale persistence only, no promotion/compression/new anchor. | Owner accepted 2026-11-01; `.16.4` and overall `.16` complete within retained-source/offline scope | [`Frozen hierarchy spec`](../superpowers/specs/2026-11-01-group-axis-field-hierarchy-design.md); [`Replay evidence`](evidence/group-axis-field-hierarchy-v1.md); [`Implementation plan`](../superpowers/plans/2026-11-01-group-axis-field-hierarchy-implementation.md); [`Historical merge note`](group-field-merge-decision-note.md) |
| Group distance module / package | Reusable fixed-centroid Euclidean and free-space path computation; the separate package exposes exactly `euclidean_distance` and `path_distance`. Free space is an authenticated input. Saved route witnesses do not establish global shortestness or live currentness; potential may explicitly opt in to processed Euclidean proximity while the pure-axis path remains independent. | 37 groups, 666 pairs, 1,332 computed outputs; independent SPEC PASS / quality Approved; 85 passed / 1 existing skip. `.18/.18.10/.18.C4` visually accepted 2026-11-17; both distance diagrams reconfirmed 2026-11-18 | `features/group_distance.py`; `features/group_distance_evidence_package.py`; [`Implementation plan`](../superpowers/plans/2026-11-03-group-distance-module-implementation.md); [`Publication and limits`](evidence/group-distance-ifc-v1.md#user-visual-acceptance--2026-11-17) |
| Camera / wall domain prerequisite | Analysis uses an explicitly selected wall enclosure projected onto the selected native camera plane. The bounded Spec008 workflow is recovered with WORLD SI shell/holes and one projection. The prior S4 confirmation remains execution history but its selection is superseded by the user's right-hall + left-passage correction; actual S3 candidate identified (207.24092382549588 m², 37/37 groups intersect); existing 10 mm² residual request policy gives accepted/active confirmation with unchanged geometry, retained A22 diagnostics and separate 1 mm² opening budget; final manifest/result binding frozen under `group_distance_ifc/domain_correction_inspection/`; no slab/bbox fallback or new enclosure algorithm. | Corrected S3 confirmation/run `.18.C1–.18.C3` complete; `.18.C4` user visual review accepted 2026-11-17; displayed distance results reconfirmed 2026-11-18. Historical S4 selection remains superseded | [`Prerequisite checklist and plan`](../superpowers/plans/2026-11-02-wall-domain-camera-prerequisite.md); [`Accepted display`](evidence/group-distance-ifc-v1.md#user-visual-acceptance--2026-11-17); `features/analysis_requests.py` |
| Frame business target | Whole original group versus real finite IFC axes: keep bay shares, spatial U/V distances/ratios and paired mean angular deviations independent. Reuse the original PCA source, retain coverage/reasons, publish descriptive raw only. No invented threshold, score, new group or axis. | Near-term implementation/technical replay verified; displayed designated-IFC v2 plots accepted by user 2026-11-19; general-grid validation remains open | `features/group_grid_alignment.py`; `features/group_grid_alignment_evidence_package.py`; [`Design/checklist §§22–23`](group-grid-alignment-design-note.md); [`v2 manifest`](../../outputs/design/group_grid_alignment_ifc/run_20261119_frame_v2/manifest.json) |
| Scene Grid relation | A separate `layout_scene` raw object describes the scoped collection of complete groups against one finite Grid. Preserve nested bay shares/U/V readings plus centroid endpoints, `delta_xy` and Euclidean pair distances in one dependent edge table; `domain_binding=absent` is valid for structural description. Independent placement domains gate opportunity/independence/significance claims, not all deterministic descriptive discrepancies. No scene scalar or pairwise votes in the first slice. | Independently verified: Task 1 157 passed / seven historical fixture skips; Task 2 86 passed without skips plus actual strict cache replay; SPEC PASS / QUALITY PASS. 37 groups/666 pairs; technical first-view inspection passed; direction byte-identical; user visual acceptance pending | `features/scene_grid_relation.py`; `features/scene_grid_relation_evidence_package.py`; [`Final design`](group-grid-spatial-association-design.md); [`Implementation plan`](../superpowers/plans/2026-11-20-grid-scene-relation-final-plan.md); [`Acceptance`](evidence/scene-grid-relation-implementation-2026-11-21.md) |
| Historical per-group position trial | One `centroid_recurrence_discrepancy` scalar-or-null per original group: indexed centroids versus a self-fitted fractional motif copied into every actual bay, including empty ones. Raw `e_i=l_i+r/N`; only processing applies `e_i/(1+e_i)` on fixed dimensionless `[0,1]`, scale `grid-centroid-recurrence-discrepancy/1`. Contextual recurrence, not physical movement, full-Body conformity, quality or calibrated D fusion. | Numerical prerequisite, atlas, solver, corrected processor/cache and runner independently SPEC/QUALITY PASS. Actual retained production: 37 computed groups/95 members/9 axes/10 bays/4 empty/666 pairs; raw hit/hit, processed miss/hit; fixed0--1 position map and byte-identical D. Original harness final receipt failure preserved; saved-only recovery and independent artifact/technical image checks pass. Root affected regression 727 passed/9 historical input skips. User visual acceptance separate; earlier TIME_CAP/STALL/rejected mechanisms stay historical. | `features/grid_position_recurrence.py`; `features/scene_grid_position_processing.py`; [`Production acceptance`](evidence/grid-centroid-recurrence-production-2026-11-21.md); [`Reference contract`](evidence/grid-position-reference-contract-2026-11-21.json); [`Synthesis`](evidence/per-group-position-scalar-grill-2026-11-21.md); [`Maintained design`](group-grid-spatial-association-design.md) |
| Current Grid status / next step | Rotation/direction D is complete. Final position semantics and design/implementation/output/visual iteration are paused beyond the current checklist's final stage-4 item. Preserve old B descriptions, position trials and all source history; no automatic restart. | Main local integration accepted by owner; independent SPEC PASS / QUALITY PASS. Overall `.6b` remains open. Form + Scale was separately authorized on 2026-11-24 and is recorded above; arrangement remains deferred. | [Integration gates / rollback / artifact locations](evidence/grid-owner-integration-2026-11-23.md); [Position status](grid-position-current-status.md); [Execution checklist](../superpowers/plans/2026-10-26-group-attribution-evidence-field-implementation.md) |

Current Frame evidence (2026-11-19): 37 original groups, 9 finite axes, 10 cells,
222 raw outputs and 74 source envelopes; all six channels computed for all groups.
The v2 replay had a cold calculation followed by identical cache reuse, with the
original IFC unchanged. Core checks: 4 passed; package checks: 6 passed plus the
separately added member-binding regression, 1 passed. Details and historical
rulings remain in the [design note, §§20–23](group-grid-alignment-design-note.md).

The core uses GEOS shared finite-intersection nodes and inherited original-axis
labels, not Fraction arithmetic or a snap threshold. Algorithm `/2` derives coverage
from original admitted-cell unions; source/member/query mismatches fail before cache.
Actual numerical paths include 22 direct-area and 15 approximate triangle-round
results (budget 4096); this does not establish curved/nonorthogonal generality.
User accepted the displayed v2 plots on 2026-11-19; curved/materially nonorthogonal
grids, automatic multi-Grid choice and live UI remain unvalidated.

Status meanings: **Confirmed, implemented** has code and recorded
verification; **Implemented and replay-validated; owner acceptance pending**
has code and retained-source verification but awaits result acceptance;
**Design confirmed; implementation pending** is user-approved but not coded;
**Owner-reviewed frozen design** is accepted as the current
rule but is not implementation evidence; **Owner-reviewed draft** still awaits user review and is not implemented;
**Design under review** must not be coded as settled behavior;
**Planned** has ordering but needs its own rule review.

The execution checklist and full rationale remain in the implementation plan
and the potential/trend design note. This index is the first lookup point.
