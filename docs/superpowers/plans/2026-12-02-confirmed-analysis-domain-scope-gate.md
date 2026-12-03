# 确认分析域统一范围门与既有包接入计划草案

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans when implementing the resolved tasks. Steps use checkbox (`- [ ]`) syntax. R30 records the resolved boundary-contact rule; runtime retrofit and acceptance remain pending.

**Goal:** 将用户设定、当前有效的确认分析域作为所有模型级证据包运行的共同前置范围，并接入已有各包。

**Architecture:** 复用B4／原生IfcSpace采用及`AnalysisDomain`确认机制，在模型准备和业务入口先验证确认绑定、再准备原家具组scope。各包消费获准原组的完整成员与几何；通用field契约继续负责输出与freshness，不接管墙域业务。

**Tech Stack:** 既有Python 3.12／Pixi、NeutralScene、AnalysisDomain、Shapely、EvidencePackage／EvidencePackageOutput与原缓存结构；不新增依赖。

**Spec:** [持续设计笔记D21／D22、R27／R28](../../project/group-local-trend-adaptation-design-note.md)；[主清单G0–G5](2026-10-26-group-attribution-evidence-field-implementation.md#confirmed-region-scope-gate-20261202)是唯一执行状态清单。既有[证据包最小规范](../specs/2026-10-30-evidence-package-minimal-standard.md)及各包数值／来源合同继续适用。

## 状态与约束

2026-12-03 当前续记：隔离 own-JJ 工作线已验收范围 helper（`46994497`）和
本地适配发布／缓存（`1a77cfd2`）；完整原组正面积准入与当前范围审计已由测试核验。
旧包公共入口、adapter owner 类和调用迁移已在 Task5 本地验收并定向 JJ 提交
`15c4646e`：最终独立 233 项及三项并发／恢复探针通过，56 路径匹配冻结字节。
实际 live capture／持续 UI 会话／IFC provider 接线与真实当前 IFC／域／图面仍开放；
完整既有回归已独立执行：4264 通过、58 跳过、19 失败、10 准备错误；退出后
69 个接受路径匹配，失败／缺失输入逐项保留于实施证据。
Task 7 的 157 项相关检查包含 scope gate、owner、原生 Analysis 交接、保存回放与
同平面视图。只读视图使用已发布的范围与米制几何；旧 pin 发布保持逐字节一致。
使用[实施证据中的 Task 7 收据](../../project/evidence/group-local-trend-adaptation-implementation.md#task-7-final-delivery-fix-and-bounded-evidence-2026-12-03)确定最终独立复审和版本。
下方 2026-12-02 草案与未实现说明保留当轮状态，
不覆盖这部分进度，也不据局部技术检查勾选主清单 G0–G5。

2026-12-02：用户已要求统一范围并评估／推进旧包改造。源码核对和本草案已完成；
运行时接入尚未实施。R29已确定正面积跨界原组纳入并保留完整几何；R30已确定零面积边界
接触只保留审计、不进入数值计算；本草案
仍不是可直接执行的冻结数值合同，确切范围绑定结构／函数签名须在G0真实源审计后落定。确切新范围绑定结构／函数签名须在
G0回答后与现有调用接口一同落定并同步合同，不在此虚构已有API。

- 所有模型级新计算、当前结果发布及缓存命中均须经过当前确认域门；不得静默
  回退全模型、家具bbox、画布、旧S3名字或Saved Region。域门约束被评对象的
  准入资格和查询位置；若G0允许跨界原组完整测量，获准组仍可按原包合同保留
  域外几何，不能把“运行在region内”误写成无条件裁剪完整原组。纯数学内核与
  既有回归可保留显式输入接口，不据此建立绕过范围门的模型级入口。
- B4捕获／围合候选生成／确认是分析前置准备；允许读取所需墙源，不能要求它
  先有确认域而形成循环。候选生成不计作已获准的家具分析。
- 保留精确shell／holes、来源、单位和共同分析平面；不增加buffer、半径、最近K、
  感知阈值、权重或新围合算法。数值有效性容差沿用有来源的既有几何合同。
- 最小公开单元仍为原家具组。范围门筛原组资格；不切出新组，不删除成员后
  重算原组PCA、质心、尺寸、形态分或分母。若G0选择允许跨界组，完整几何可
  延续既有测量合同；R29已确认正面积跨界组可纳入并保留完整原组几何；
  R30已确定零面积边界接触只保留审计、不进入数值计算。若未来出现独立的完整覆盖
  合同，须另行审阅其准入语义，不能用裁片替代当前完整原组测量。
- `.6e`墙参照采用域内全部墙与生成围合墙的并集、按原墙源去重；其他域外墙
  排除。R55具体化为正面积域内墙部分及与当前域全部边界环有正长度真实结构接触的墙支撑，包含内部墙洞边界；只有相关部分参与长度／权重，完整原墙保留审计。不把围合墙例外变成域外被评对象或查询位置的许可，不从occupancy名单推断墙名册。
- **R55源码更正：**B4域已扣除结构实体，单用墙与域正面积相交会漏内部墙；`wall_source_refs`覆盖相连supporting component，不是精确所选contour的围合墙清单。须按当前轮廓及真实结构贡献重建精确归属。墙Axis与实体有厚度偏移，相关支撑到轴区间的映射不能用Axis直接裁室内polygon代替。详见[完整方案§3–5](../specs/2026-12-02-group-local-trend-adaptation-design.md)。这些都是待实施／验证的合同，不改变现有运行时。
- 指定真实源及身份门继续沿用主计划；不创建模拟场景补齐现实覆盖。历史
  全模型结果及完成记录保留，不改名冒充当前域输出。
- 本轮尚未进行源IFC写入、Blender启动、评分函数实现或新几何运行。规则落定后
  范围改造所需验证按主清单既有指定源及当前输入门执行，不另造重复许可流程；
  评分实现与源IFC写入不由范围改造自动获得授权。阶段2仍跳过未完成，`.6d`／`.6f`／Grid最终
  位置与阶段3不自动恢复；不提交／推送，版本管理遵循jj优先规则。

## 身份核对与已有接缝

| 机制／文件 | 已有行为 | 接入约束 |
| --- | --- | --- |
| `features/_semantic_enclosure.py` | B4围合候选／轮廓 | 候选不是有效当前域；复用算法。 |
| `features/_analysis_domain_handoff.py` | 候选确认、AnalysisDomain、墙源引用、失效 | 使用实际当前绑定，不能仅对比domain ID。 |
| `adapters/bonsai_space_authoring.py`、`adapters/blender_analysis_session.py` | 创建原生IfcSpace／采用Space／B4会话 | 不要求创建实体；生成后仍核验当前确认。 |
| `blender_addon/order_analyzer_ui/regions.py`及UI RegionSelect | 保存范围事实，选择后待重新核验 | Saved Region不是当前确认令牌。 |
| `features/analysis_requests.py` | 精确domain与洞、inside／crossing／contact／disjoint | 是物理占用源参与分类，不自动成为原组准入规则。 |
| `features/_authored_group_inventory.py` | role／成员有效性清单 | 当前不负责域内几何资格。 |
| `features/package_analysis_context.py` | 包的分析平面上下文 | 当前未携带共同region准入；若扩展须保持平面既有验证。 |
| `features/group_form_scale_evidence_package.py` | 完整Analysis query拒绝非空domain或高度带 | 将准入范围与完整测量分开，不能删除保护来假装接入。 |
| `scripts/design/group_level/run_group_grid_alignment_ifc.py` | 完整Body投影及原PCA，拒绝域裁切 | 先选原组，再消费完整几何与原方向。 |

历史距离工作区的`domain_correction_inspection/confirmed_domain_manifest.json`及
`confirmed_domain_result.json`只读核到S3是直接确认B4推断域：`source_id=null`，
`authored_domain=null`、`space_binding=null`、墙源引用11项。历史记录不替代
当前源／平面／会话重核，也不证明当前UI后来没有原生Space。

## 改造路线

采用入口准备统一scope、各包保留完整几何的最小接入路线。几何和确认校验
复用现有实现；只写薄的共同范围准备／验证接缝。仅填写`domain_id`不能完成
几何筛选和当前确认，且会撞Form＋Scale／Grid合同；计算后过滤也不能满足
用户对运行范围的要求。无需为此新增包注册器、隐式selector或第二套field框架。

具体共同绑定的待落定内容是：当前域／候选／request／confirmation身份、来源
revision及plane／frame／单位、精确域几何身份、原组／成员与完整几何身份、
准入规则版本，以及入选／排除／不可判定的逐组原因。它是新接口的必要内容，
不是声称这些字段已经存在于一个共享结构中。

## G0：确定原家具组准入规则

**Files:** 本文、持续讨论笔记、主checklist；核对`_authored_group_inventory.py`、
`group_self_description.py`与`analysis_requests.py`已有几何语义。

- [ ] 记录R29/R30回答：跨界原组只要有部分正面积在域内，就纳入并计算完整原组；
  零面积边界接触只保留审计、不进入数值计算。按回答记录接触、洞、缺完整几何的
  语义，不能暗选质心。
- [ ] 在指定真实源建立每个原组与当前域的关系审计；未能可靠判断的组保留
  不可判定和原因。明确所用完整footprint的来源／投影，不将occupancy高度
  切片冒充完整组。若包没有显式点查询，须在此合同中定义其域内定位事实；
  不能自行引入质心、半径或新的阈值。先解决来源兼容，再冻结跨包准入接口与版本。

**完成证据：**用户回答、具体规则和真实源清单一致。没有答案时不勾选，不
启动依赖这条准入规则的计算改造或新的整场发布。

## G1：共用确认域准备与验证

**Files:** 拟在`features/`增加一个薄的业务范围模块，名称／签名随G0合同确定；
复用`_analysis_domain_handoff.py`，在必要时扩展`package_analysis_context.py`。
已有确认守卫参考`run_group_distance_ifc.py::confirmed_domain`，不让features
反向导入design runner。`field_core.py`不承载几何业务。

- [ ] 根据G0落定绑定接口，复用当前会话验证source／frame／request／candidate／
  域几何／冲突与确认；输出只读的准入scope及完整审计，不隐式重新确认域。
- [ ] 在各模型级计算和缓存读取前调用门。无有效域、历史Region、失效、来源
  或平面不符须明确拒绝；不能先读旧缓存，再因命中而跳过验证。
- [ ] 清点全部现有模型级证据包／facade／生产与retained入口，逐项记录接门
  位置；下列组包清单不自动代表其他模型级入口已覆盖。校验实际查询位置落在
  精确域内，不能用查询frame或同名domain ID代替空间资格。非显式点查询包的
  位置事实由G0原组准入合同提供，不在G1临时猜测。
- [ ] 以既有`test_blender_analysis_session.py`、`test_blender_analysis_regions.py`、
  `test_package_analysis_context.py`等作回归；新增有指定真实来源的断言验证
  当前绑定通过、过期／不一致拒绝及拒绝时未调用计算／缓存发布。

**完成证据：**当前身份及拒绝行为可追溯，实际接口／版本已同步到合同和架构。
旧夹具通过不代替指定源验收；未覆盖的输入明确保留。

## G2：趋势、几何关系、轴势与hierarchy

**Files:** `group_self_description.py`、`group_trend_alignment_field.py`、
`group_geometry_relation_field.py`、`group_axis_potential_field.py`、
`group_field_hierarchy.py`及实际业务入口；对应design runners为
`run_group_trend_alignment_field_ifc.py`、`run_group_axis_relation_ifc.py`、
`run_group_axis_potential_ifc.py`、`run_group_field_hierarchy_ifc.py`。

- [ ] 在描述／关系计算前消费G1的准入原组；保留完整成员、所需几何和声明
  上下文。域外组不参加配对、合力、coherence或家族形成。
- [ ] 按当前scope重建source envelopes、组对、支持矩阵与hierarchy；同一入选
  组的内禀方向不因域裁切而改变。逐项审计旧固定37组等retained断言，不
  简单删去身份完整性保护，而是改为验证当前完整准入清单。
- [ ] 回归既有self-description、geometry-relation、axis-potential、hierarchy
  测试；趋势包装的实际覆盖在self-description及有关测试中核对，不虚构一个
  当前不存在的`test/test_group_trend_alignment_field.py`。真实源验证输出组集
  等于准入集，聚合只来自该集，每个入选组的完整成员不变。

**完成证据：**scope／targets一致，内禀测量保真，范围聚合重建可复核。

## G3：距离、Form＋Scale与Grid

**Files:** `group_distance_evidence_package.py`、`group_distance_output_ports.py`、
`group_form_scale_scene_input.py`、`group_form_scale_evidence_package.py`、
`group_grid_alignment_evidence_package.py`及相应业务adapter／IFC与retained入口；
重点检查`run_group_distance_ifc.py`、`run_group_distance_evidence_package.py`、
`run_group_form_scale_ifc.py`、`run_group_grid_alignment_ifc.py`。

- [ ] 各入口在提取数值输入／请求形态／测距前验证G1，先形成scope再传完整
  原组。共享来源捕获可以获取准入所需事实，不对未获准的域外组执行包的测量／
  评分；获准的跨界原组是否保留域外几何由G0规则和原包合同决定。
- [ ] 距离保留全组union-centroid欧氏语义与path独立域／障碍约束；Form＋Scale
  保留完整Analysis测量query，Grid保留完整Body及原PCA。逐项协调其跨包
  来源、plane、完整成员与新范围绑定，不用域裁切替换完整测量。
- [ ] 回归距离output ports／evidence、Form＋Scale及Grid的现有合同测试；真实
  源对照核验入选组原有内禀数值、组对与成员行。域外目标不请求计算、不输出
  当前cell；缺证保留原状态，不删成员后重新归一化。

**完成证据：**所有实际入口使用同一范围门，既有完整几何保护和量尺语义保留。
本项不恢复Grid位置指标设计，不改变`.6e`评分未实现状态。

## G4：缓存、范围发布与依赖完整scope的加工

**Files:** 前述各包contract／runner及既有缓存适配；共用缓存框架仅在实际结构
无法表达必要范围绑定时另作明确合同修订，不因接门默认重写框架。

- [ ] 把本次scope、当前绑定及准入规则版本放入其真实影响的contract／发布
  身份。改变域后先重验准入；即使入选组未变，不能直接接受旧发布为当前域。
- [ ] 按新scope重算势／家族和完整scope processor；距离median加工重建expected
  target集合，不过滤旧processed值冒充新值。保持纯Euclidean等内禀数值的
  真实依赖，不为假装失效而让数值公式依赖无关path网格。
- [ ] 用同源冷／暖调用与真实保存事实回放验证：范围切换无旧聚合／越域目标，
  未变内禀事实可安全复用，当前发布仍绑定新域；旧收据／历史产物保留。

**完成证据：**缓存命中不能绕门，scope变化行为与实际依赖一致。

## G5：指定源交付、独立审查与状态收口

- [ ] 按主计划核验指定原IFC身份、单位、plane、当前域确认及来源。历史S3
  仅作核对依据；未通过当前身份门不启动新现实运行，不自动确认或替换源。
- [ ] 全量核对所有原组的入选／排除／不可判定原因、成员及各包targets／pairs；
  含洞、跨界、接触、非生成域外墙、缺证和失效中源实际覆盖的情况逐项记录。
  未出现的分支写未覆盖，不创建模拟布局／预置读数补验收。
- [ ] 用同源平面图展示精确域、全部当前对象及逐结果状态，manifest关联组／
  pair／输出／图面。范围排除原因可查，不能只提供汇总数或隐藏域外图元。
- [ ] 独立SPEC／QUALITY核对入口无绕行、当前缓存、完整原组、数值语义和
  实物覆盖边界；主checklist按证据逐项勾选。记录技术验收与owner／用户审阅
  的区别，未满足的门保留未完成。

## Review Focus

1. Saved Region或旧manifest看似confirmed，当前会话已失效：G1验证拒绝。
2. 域洞、接触、跨界、缺完整footprint：G0固定准入语义；G3／G5核验域门与完整
   几何合同没有混淆。
3. 同一domain ID下来源／plane／outline变化：G1核验内容，G4阻止旧发布复活。
4. 域外组已在描述或数值请求中计算、只在最后过滤：G2／G3核验调用与目标清单。
5. scope缩小后仍沿用旧聚合或median加工：G4重算，G5核对全部当前结果。

## 本轮记录

2026-12-02仅核对现有源码、既有测试内容及历史指定源收据并更新文档；没有
运行时改造、测试运行、IFC写入、Blender启动或计算缓存重算。跨界原组准入语义
已由R29/R30回答，但指定源关系审计仍待完成。D21／D22是已确定要求，具体范围绑定及接入尚未实现；本草案不使
阶段2或任何尚未完成包自动通过。
