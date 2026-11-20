# Grid Evidence Package Implementation Plan

> **执行状态（2026-11-20）：** A–F 的实现与独立运行验收已完成；有限直轴交付见 §8。
> 第 1/4/7 节的初查叙述保留为历史；当前工作线见 §4.1 和本计划的 `progress.md`。

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 由当前 agent 负责完成 Grid/Frame 证据包：把已接受的关系定义落实为可追源、可重放、独立状态的六个 raw 渠道，并用数学合同测试和指定 IFC 分别验收。

**Architecture:** 延续 `group_grid_alignment` 数值内核、现有 package 入口、IFC adapter 和真实数据 runner。直接使用现装 IfcOpenShell 与 Shapely/GEOS 的提取、有限几何、布尔运算、距离、分面和约束三角剖分；只实现本项目的来源身份、准入和读数合同。

**Tech Stack:** Pixi / Python 3.12；本机核验为 Shapely 2.1.2、GEOS 3.14.1、IfcOpenShell 0.8.5；现有 EvidencePackage / 参数 / 缓存 / 序列化。

**Spec:** `docs/project/group-grid-alignment-design-note.md`，主要为 §§9–19、22–24；通用合同见下表。

## Global Constraints

- 家具原组是最小分析和输出主体；单元、交叠片和查询位置仅是该组的证据地址。
- 本期使用已指定真实 IFC 的单一 Grid；有限直轴首版**包含斜交、同族不同向和交点切分**，不只包含矩形网。
- 完整 Body 实占并集保留孔洞与离散部件；不使用凸包、包围盒或最大部件替代。
- 复用同一 typed `overall_group_axis`；`S=(M+90) mod 180`，不再做 PCA；clarity 原样保留，不参与偏离加权。
- 只发布 `grid_reference / bay_overlap / axis_position_u / axis_position_v / direction_coverage / direction_deviation`；processing 默认关闭。
- 不新增业务距离、角度、面积或质量阈值；不补轴、延长、凑最近轴对或制造质量分。
- 完整组均值要求完整 Body 且真实共同覆盖为 1；未知不填零、部分不重新归一到全组。
- 数值预算限制计算工作，不改变物理覆盖；细化差不是严格误差界。
- 用 Pixi；jj 优先且只读检查加 `--ignore-working-copy`；保留现有脏改动与历史产物。
- 不扩展 Form+Scale、现场 UI、自动多 Grid 选择或一般曲线网；不改变共享 `group_distance._shape` 来迁就 Frame。
- 2026-11-20 用户接受原始 PCA envelope 引用，势包携带 PCA 的上游设计暂不处理：不改势包输出/来源结构、PCA 发布、引用类型或共享框架。

## 1. 本次交付和工作线

本文件是用户要求的**实施内容、验收与算法复用整理**，不是把实施交给用户的阅读清单。执行人是当前 agent，后续按以下任务连续实施；本轮未改生产算法或配置，不把计划中的测试写成已经通过。

- 工作区：`default`，`D:\PROJECTS\understandOtherPackage\order_analyzer`。
- 只读检查：`jj 0.46.0`；parent `mzvzkkptwvmx / 35967e7c72bf`；当前 change `lwtwqvyylytr`、commit `bcdebb589a09`。
- 该 revision **不证明当前未快照文件字节**。检查时已有 14 份 Grid 相关脏文件，本次保留；三路 subagent 仅做只读需求、实现边界和开源复用核查。
- root 是版本写入人；本轮不提交、推送、合并或清理。后续实现候选应记录实际文件哈希，由不同 agent 实跑验收并做 SPEC/QUALITY review，再按既有版本授权处理。
- visual：本次文档/来源核查省略新图；既有指定 IFC 总览/焦点图可作历史基线。算法改变后按 Task 6 判断是否须重绘，不能把旧图当新候选验证。

## 2. 文档用途和优先级

| 文档 | 优先级／角色 | 覆盖内容和用法 |
| --- | --- | --- |
| `docs/project/group-grid-alignment-design-note.md` | P0，业务主依据 | §§9–12 的成套方向与位置，§13 指定 Grid，§§15–18 数值、准入和发布；§§22–24 是已执行记录。后文的明确纠正优先于早期历史措辞。 |
| `docs/project/evidence/evidence-package-structure.md` | P0，包架构主依据 | 入口准备事实及管理生命周期；纯内核计算；raw/processed 分离；复用现有组合结构，不新增 manager。 |
| `docs/superpowers/specs/2026-10-30-evidence-package-minimal-standard.md` | P0，通用最低合同 | 声明、范围/plane/query、独立状态、来源保留、freshness 与验收记录。 |
| `docs/superpowers/specs/2026-10-28-evidence-package-output-contract.md` | P0，输出合同 | 原始来源与 additive outputs、单位/状态/lineage、序列化和加工口边界。 |
| `docs/superpowers/specs/2026-10-28-evidence-package-freshness-cache-status-protocol.md` | P0，复用合同 | 当前性、缓存身份、返回结果状态与缓存查找状态。 |
| `docs/indoor_layout_evaluation_matrix_architecture_memory.md`、`docs/software-architecture.md` | P0，工作线与代码地图 | 定位当前实现、复用层次及 jj/环境规则；不是替代业务设计的算法规范。 |
| `docs/superpowers/plans/2026-11-12-evidence-package-lifecycle.md` | P1，已执行通用计划 | 查现成入口、storage、status/cache_status 的做法；不重做全仓生命周期改造。 |
| `docs/project/evidence/group-frame-package-preflight-v1.md` | P1，输入/历史补充 | 指定 IFC 的 Grid 提取及业务澄清来源；不是当前数值公式主依据。 |
| `docs/superpowers/plans/2026-11-09-evidence-package-structure.md`、`2026-11-09-evidence-package-integration-cleanup.md`、`2026-11-12-evidence-package-optional-processing.md` | P2，补充/历史实施 | 仅为现有能力提供背景；不据此扩展本轮、清理历史或开启 processing。 |
| 旧 `column-grid` / `group-frame` / `4θ` 设计与计划 | P2，历史方案 | 不把旧正交/区域打分或成员方向算法混入当前原组—实际 Grid 关系。 |

## 3. 实际改动必须到达的位置

| 位置 | 职责及实施边界 |
| --- | --- |
| `features/group_grid_alignment.py` | 有限拓扑、Body 交叠、单轴/轴对位置、成套方向及整轮求积；业务补齐只放这里。 |
| `features/group_grid_alignment_evidence_package.py` | 输入范围和同源 PCA 核验、六渠道、参数/contract/cache/storage；范围拒绝必须先于 cache。 |
| `adapters/ifc_bonsai.py:_native_grid_records` | 已有完整 U/V/W 清单、失败声明、提取与变换来源；只在有真实来源依据时增加事实，feature 不绕过 adapter 读 IFC。 |
| `scripts/design/group_level/run_group_grid_alignment_ifc.py` | 现有调用方、原始输入认证、CSV、总览/焦点图和 manifest；新增非成对条目不能被图表误画成成对读数。 |
| `test/test_group_grid_alignment.py`、`test/test_group_grid_alignment_evidence_package.py`、`test/test_ifc_grid_source_provenance.py` | 保留当前真实 IFC 断言与输入认证；不要替换成合成测试。 |
| 新 `test/test_group_grid_alignment_contract.py`、`test/test_group_grid_alignment_package_contract.py` | 小型纯数学 fixture 与包入口合同测试；不依赖外部 408 MB IFC 或临时 PCA 文件，不因真实 fixture 缺失而整组 skip。 |
| 上述两份架构文档、Grid 设计笔记 | 每次已验收增量同步当前地图和证据；历史记录保留。 |
| `pixi.toml` / `pixi.lock`、公共 exports、`room_analysis_model` | 本方案无新增依赖或公共类型，不改这些文件；后续若出现实际必要变更，先核对调用者和接口合同。 |

## 4. 需求—现状—工作—验收矩阵

| ID / 优先级 | 设计依据和行为 | 核查现状 | 必须有的验收 |
| --- | --- | --- | --- |
| R1 / P0 | §18.2 原组六 raw、无总分、processor 关 | 已有实现和真实 IFC 测试 | target 集合等于原组；每组每渠道恰一次；PCA 原 envelope 保留；raw roundtrip；无加工结果。 |
| R2 / P0 | §§10、17.1、18.1 完整 Body / query 与来源一致 | **Frame 自己的 domain/height_band 未门控**；现有检查只限制 PCA query | 带裁剪 domain 或 height_band 的 Frame 请求在 cache/kernel 前拒绝；正确完整请求继续工作（Task 1）。 |
| R3 / P0 | §§12、17.3、18.2 缺另一侧也留具名单轴距离 | **候选面直接 continue；开口区域无 entry**。轴几何仍在 reference，但位置渠道缺少可查询事实 | 开口/内部断头候选保留各已知轴距离；ratio=null；不能进入可靠成对覆盖、开间份额或方向摘要（Task 2）。 |
| R4 / P0 | §§10.4、17.3 零面积与无效输入分开 | **共享 `_shape` 拒绝所有 A=0，Frame 五渠道一起 invalid** | 可证明的点/线退化保留几何、接触与单轴距离，比例无定义；自交或非有限输入仍 invalid，不能修成面（Task 3）。 |
| R5 / P0 | §§11、17.2–4 有限真实单元和异常拓扑 | 主路径已有；独立覆盖不足 | 外尾/点触不误拒；内部正长残轴即使不碰家具也拒；冗余点不增原轴；重合保留身份；W 和各环不丢；叠层不拼网（Task 4）。 |
| R6 / P0 | §§9–11、15 同族异向、A/B 与整轮预算 | 有实现，真实矩形网不能证明斜交/异向正确 | 手算权重/A/B、U/V 换名、M+90、平手；带孔面域守恒；初轮及后轮预算边界；排序/重分段性质（Task 4）。 |
| R7 / P0 | §§16、18.3 独立可用性与分母 | 常规/缺 PCA/部分覆盖已有测试，组合不足 | 面积可用而 U 不可用/V 可用；known-zero 与 unknown 区分；partial 不发布 whole mean；没有 NaN/Inf（Tasks 2–5）。 |
| R8 / P0 | §§18.4、24 当前输入与配方决定复用 | lifecycle 已有；失效维度未穷尽 | 成功几何未变但声明失败/恢复、曲线来源、plane、PCA 内容或预算改变，旧结果不能复用；相同完整输入 raw 相同且跳过 kernel（Task 5）。 |
| R9 / P1 条件项 | §17.1 失败影响有可信范围时局部限制 | 当前 adapter **没有可信保守影响范围事实**；无定位时相关 Grid 保持未知符合合同。尚无消费可信范围的实现/验收 | 无定位必须未知；禁止拿采样 bbox 当证明。有真实保守范围事实后实现远端单元不连坐并补 adapter-to-package 测试；该项保持未覆盖，不冒称当前已支持（Task 4 的条件项）。 |
| R10 / P0 | §§22–24 真 IFC、持久化与可查看交付 | 有历史指定 IFC 成果，不能覆盖所有异常 | 最终候选冷算/命中/失效、完整 raw/contract/cache/CSV/图/manifest 一致；IFC 前后 hash 不变；实际没有的异常明确未覆盖（Task 6）。 |

### 4.1 结构硬验收与执行工作流（2026-11-20）

用户已要求当前 agent 连续实施到完成。执行工作区为 `grid-evidence-20261120`，绝对路径
`D:/PROJECTS/understandOtherPackage/order_analyzer_grid_evidence_20261120`；root 是唯一版本写入人。
项目 `skills/verified-agent-workflow/SKILL.md` 与 Superpowers 子代理开发、TDD、独立复核、完成前验证共同约束执行。
复用本计划，按 A=0A+1、B=0B、C=2+3、D=4、E=5、F=6 顺序执行；每批冻结实际字节，由不同代理实跑验收和 SPEC/QUALITY review。
任务证据见本计划专属 `.superpowers/sdd/2026-11-20-grid-evidence-package-implementation-and-reuse/`。

结构验收要求：现有入口负责事实、门控、上下文、参数、合同、缓存和存储；纯内核只计算关系；
每个原组六个唯一渠道，保留完整原始来源和精确引用；raw 与可选 processed 分离，processing 继续关闭；
复用现有组合模板和 combined cache，不新增 manager、共享几何层或势/距离计算依赖。
未知不填零，单个方向/轴族不可用不删除独立已知事实；内容身份不能替代独立当前性核验。

Ruling：整 receipt/bundle/report 的认证 hash、路径、距离专用 query/occupancy/domain 以及不被 Grid 消费的
capture 摘要留在 manifest 审计，不进入数值 common/model 指纹。认证仍先于复用；原始 IFC、实际 Body/PCA/Grid、
成员、完整性、坐标注册的消费事实和配方继续参与合同。仅移动 PCA hash 不足以关闭该项。

指定 IFC 的既有 14 项测试已在隔离工作区重新通过（132.68 s）；这是实施前基线，不是新功能完成。

## 5. GitHub 检索与直接复用决定（2026-11-20）

会话没有可调用的 GitHub 插件搜索 action，因此实际使用 GitHub 公开 repository-search API 和官方仓库源码；没有改用随机博客实现。API 搜索包括 `shapely in:name`、`IfcOpenShell in:name`、`triangle user:drufat`、`cgal in:name user:CGAL`，并检查了 `"IfcGrid" "shapely" in:readme` 与 `"grid alignment" IFC in:readme`。后两项只返回少量候选，不能据此证明不存在别的完整实现，也不把名称命中当成本项目合同匹配。

| 算法/能力 | 查到的正式实现 | 决定与理由 |
| --- | --- | --- |
| IFC 来源、单位和 placement | [IfcOpenShell](https://github.com/IfcOpenShell/IfcOpenShell)，现有 adapter 已用；仓库 LGPL-3.0 许可声明 | **直接沿用**现有提取链，不在 feature 再写 IFC 几何器。 |
| 有限段交点、距离、Body 并/交/差、面积、分面 | [Shapely 2.1.2](https://github.com/shapely/shapely/tree/2.1.2)，`intersection / distance / unary_union / polygonize_full`，BSD-3-Clause；底层 [GEOS 3.14.1](https://github.com/libgeos/geos/tree/3.14.1)，LGPL-2.1 | **直接沿用**已安装内核。`polygonize_full` 的 face/cut/dangle/invalid 事实可复用；现有 `_source_edges` 仅保留交点共享和原轴标签，不复制几何内核。 |
| 带孔约束三角剖分 | Shapely [`constrained_delaunay_triangles`](https://github.com/shapely/shapely/blob/2.1.2/shapely/constructive.py#L546)，调用 GEOS [ConstrainedDelaunayTriangulator](https://github.com/libgeos/geos/blob/3.14.1/include/geos/triangulate/polygon/ConstrainedDelaunayTriangulator.h) | **直接沿用，当前代码已调用**。GEOS header 明确支持孔洞；不再自写 triangulator 或引入另一剖分依赖。 |
| 原轴身份与精确构造的替代路线 | [CGAL Arrangement_with_history_2](https://github.com/CGAL/cgal/blob/v6.1/Arrangement_on_surface_2/include/CGAL/Arrangement_with_history_2.h)；[CGAL 6.1 Arrangements with History 文档](https://doc.cgal.org/6.1/Arrangement_on_surface_2/index.html) | 确实有 input-curve/halfedge 来源关系能力；精确构造候选须使用 `Arr_segment_traits_2<Exact_predicates_exact_constructions_kernel>`，不能仅凭容器类名保证。IFC axis_id 仍须与输入 curve handle 显式绑定。该 header 为 GPL-3.0-or-later OR commercial；会引入 C++/绑定和新的数值表示。本期**不迁移**；严格 exact-construction 要求另作内核决策。 |
| 另一套三角剖分 | [drufat/triangle](https://github.com/drufat/triangle)，底层 [triangle-c](https://github.com/drufat/triangle-c/blob/master/triangle.c) | 不新增：现装 CDT 已覆盖所需几何；wrapper LGPL-3.0 不覆盖底层 C 自订商业分发条款，不能按 wrapper 标签直接判断全部许可。 |
| 通用数值积分 | [SciPy cubature](https://github.com/scipy/scipy/blob/v1.16.3/scipy/integrate/_cubature.py)，BSD-3-Clause | 不替换：上下界多维域/自适应规则不是本合同的带孔面域、全域完整轮次和整轮预算调度；迁移后业务调度仍须保留。 |

必须由项目保留的薄层是：原轴全清单和 lineage、局部准入、同一 PCA 成套对应、独立状态、确定性排序与整轮发布。没有证据表明搜索到的某个仓库可原样承担这套业务合同；不据此宣称网络上绝无成品。

### 数值内核的明确限制

设计 §17.2 写了“不吸附”。GEOS [`OverlayNGRobust.cpp`](https://github.com/libgeos/geos/blob/3.14.1/src/operation/overlayng/OverlayNGRobust.cpp) 先尝试 floating noder，失败后可以走 `overlaySnapTries`、`overlaySR`。因此，**没有业务 epsilon 或 `grid_size=0`，不能证明底层从未数值吸附**。当前 provenance 中 `no snapping` 的绝对表述没有这种证明，后续必须准确标明内核策略。

继续复用 GEOS 的决定没有悄悄改写设计：本实现不主动补缝/延长/设置吸附阈值，但严格禁止内核任何吸附的合同尚未验证，保持显式限制。不能因指定 IFC 未报错，就声称证明了从未 fallback；也不为这一风险直接把整个项目迁到 CGAL。

## 5.1 证据包协同：已算结果、共享输入与本包新关系

2026-11-20 用户补充要求：实施前还须逐项判断跨包结果复用，避免 Grid 重算已有事实。以下判断已核实际代码和保存产物；**已发布结果、raw 保留来源、留存输入是三种不同身份**，不能因为都存成 JSON 就混称另一证据包的输出。

| Grid 所需内容 | 现有来源／准确字段 | 复用判断和进入 Grid 的位置 |
| --- | --- | --- |
| 整组主轴 M、clarity、方向状态、PCA方法标识；必要时展示源 center | 势包 `raw_output.source_envelopes[g].value.channels[channel=="overall_group_axis"].observation.descriptor` 的 `angle / strength / direction_status / basis / center`；也可直接接共同趋势来源 | **可直接复用已算结果**，源 envelope 原样保留。M=angle，clarity=strength；descriptor.basis 是方法标识，方向坐标基底另取 source.query.plane.basis。center 只代表该 Analysis PCA 来源，不能冒充 Body 并集质心。当前指定 runner 已走这条路径。 |
| 同一组的副方向 S | 上一行的 M | **轻量字段展开** `S=(M+90)%180`；不再求特征向量、不再计算 covariance；没有独立副轴 strength。 |
| 完整 Body 原占地、孔洞、组成员及平面/offset | 距离 runner 留存的 `input_bundle.json -> groups[].components / source_refs / status`、`analysis_plane / origin_offset`，并结合来源/注册报告证明完整性 | **复用已有输入数据**；当前 Grid 已直接使用 `bundle.groups`，不重新提取同一份 Body。这不是距离包已发布的 Body 渠道。需要真实几何 G，不能只取标量面积。 |
| 同一 Body 的 union_area / centroid / component_count | 距离 `observations.json[].geometry_audit[group_id]`，也保留在距离 raw 的 pair source observation；`group_distance._group_geometry` 确实由 `_shape(group.components)` 的 union 计算 | **认证后标量语义可复用或核验**，但不是 `euclidean_distance/path_distance` 的公开 observation，也没有完整 union geometry/孔洞。当前 Grid 本就需要 union 几何做裁剪，读取其 `.area` 不构成另写面积算法；不为取得37个标量强制计算666组对距离或新增接口。 |
| 原 IFC Grid/轴身份、有限曲线、U/V/W 声明、单位和变换 | 现有 adapter/canonical scene 的 `AuthoredGrid / AuthoredGridAxis` 及 provenance | **复用已有来源事实/提取链**，不是复用旧 column-grid 的评分。已有且当前的快照可由调用方提供，不必 feature 自己再读 IFC；旧快照若缺声明/失败/提取证明，不能靠点列自行补证。 |
| 分析平面与当前计算范围 | 既有 `AnalysisPlane / PackageAnalysisContext`、query 和 Body/Analysis registration | **共享上下文**，核验或做已证明的坐标转换；不得只改 plane 名字就混用。原 PCA 与 Body 可是不同表示，当前指定案例只接受已登记的同XY投影关系。 |
| 自描述的 support_area / center / covariance、layout_axis、member_axis/frame | `description.group_geometry[]` 及 trend source | **不能替代** Body union面积/质心、原组 overall PCA 或 Grid方向。support_area 是成员加性矩支持；`union_area_status` 仍 deferred；layout 是成员中心PCA，member方向是共识。已有 overall descriptor 时，也不应再由 covariance 求一次 PCA。 |
| 势包 aggregate_direction / soft_view_direction / axis_field_support / distance_modulated_axis_support | 势包 raw 或 processed 的 additive outputs | **不能替代**原组 M/S 或组—真实轴网的偏离；这些是多组或条件支持关系。不能因它们改配方而自动强制重算未变的 Grid 输入。 |
| 势包 axis_angle_gap / coverage | 前者目标是家具组对；后者是有效组数覆盖 | **不能替代** group→IFC轴角差或 Grid 的真实面积覆盖 H/G；同名“角差/覆盖”不代表同一分母、参照或目标。 |
| 距离包 euclidean_distance / path_distance | 前者是原组并集面积重心之间的距离；后者是基于自由空间的组间路径距离 | **不能替代** Body位置→有限原轴的距离、单元内位置比或面积覆盖。可按原有组对语义独立引用，但不作为Grid六渠道的同义读数，也不为Grid强制运行路径搜索。 |
| 自由空间 Boolean/占据图、geometry-relation 成员对 gap/contact/overlap | free-space outputs / geometry-relation source channels | **不能替代**完整 Body实占并集、Grid cell或组—轴接触；高度带/裁剪/栅格占据与全高Body不是同一几何；成员对关系仍为audit-only，不是组—Grid关系。 |
| 旧 group_frame / column_grid 结果 | 原成员4θ共识、正交frame/区域或旧bay推导 | **不能直接复用为当前结果**；旧算法的对象、正交/fallback假设与有限原轴准入合同不同。可读历史作对照，不作为当前 computed 证明。 |
| 已有 Grid 六渠道 raw | `run_20261119_*` 的 package/cache/raw/contract | **当前合同命中时可整包复用**，跳过 kernel。输入、规则、来源或预算不同则按现有包入口重算；本期不为单独复用旧 cells 新造中间缓存或绕过子依赖校验。 |

**Grid 本包仍需计算的新关系：**选定实际 Grid 的可靠有限单元及准入；完整 Body 对这些单元的交叠、占整组份额；每族具名有限轴距离/距离比与有效域；共同方向域 H 和面积覆盖；同一 PCA 对四轴的角差、双侧权重、A/B 对应、面积积分与数值记录。其他包没有发布与这些目标、参照、分母、来源和配方相同的结果。几何操作直接用现装库，不意味着重新实现几何算法。

### 实际产物证据与接口边界

- 已回读现有势包 combined/raw receipt：37 source envelopes、5481 additive outputs，SHA `abee922003cf6b37870ff9fc371263e7ff6b760ebb93c7423098e1fc45aac624`。37份 `overall_group_axis` 来源均 computed，包含95个 accepted 原成员绑定；势包的 `.outputs` **没有**同名 overall 渠道。其源 envelope 与 `outputs/design/group_axis_field_hierarchy_ifc/replay_v2/envelopes.json` 按原组对齐完全相同。
- 当前双渠道趋势产物 `outputs/design/group_trend_alignment_field_ifc/run_20261027T232920Z/envelopes.json` 的37个 overall descriptor 又与上面逐组相同。**当前接口不完全兼容**：新 producer 用 `member_bindings_audit`，旧 receipt 用 `member_bindings`，Grid validator 只读后者。实际单源探针旧版通过、新版被拒；应补字段兼容核验，不是重算 PCA。
- 原组PCA正确的 lineage 是 `EvidenceChannelReference.from_envelope(source,"overall_group_axis")`。`EvidencePackageChannelReference` 仅解析 package `.outputs`，不进入 `.source_envelopes`；不能伪造势包 overall output 地址。真正消费某个已发布 raw/processed channel 时，才用包级 reference/dependency，声明准确 port；processed 还须绑定 raw内容与 processing identity。当前 Grid 的 package dependencies 为空，它复用的是共同 source facts，不能将其描述为已接入势包 additive outputs。
- 距离留存 Body：37组/95原成员、保留62个带孔组件；逐组 Body union面积与现有 Grid `bay_overlap.group_area_m2` 相同。距离 audit 的 union_area 与同一bundle几何一致，但 pair摘要不含完整 components。Grid现有raw为74 source envelopes（37份Frame几何+37份原PCA）和222 outputs。
- 来源复用需同时核对：原模型内容版本、原组及成员全集、表示类型/完整性、坐标/单位/plane注册、query范围、源字段语义和当前性。文件存在、历史fresh、相同group ID、相同angle或output identity都不能单独证明可用。
- 同一PCA经趋势、势包、历史receipt到达时仍是一条事实；调用方选一个已认证的来源路径，不投多票，也不拿多份副本当多方向支持。缺PCA只令方向相关渠道不可用，已知面积/位置继续保留，不强制先运行整个势包。

### 最小依赖边界

当前 runner 把**整个势receipt的SHA**放在 `source_identity.pca_receipt_sha256`；该值进入 Frame geometry observation 和包 scene/model/source 指纹。若5481项无关势输出改变，即使37份原PCA完全未变，也会导致Grid不必要失效。Task 0 应把文件级完整性认证与实际数值依赖分开：receipt SHA继续由独立可信期望值认证并记manifest，不能移入另一个仍被model hash的common字段；Grid计算身份保留当前原IFC SHA、实际Body和完整性、原PCA完整envelope、Grid/轴、plane/query和本包配方。原PCA内容或来源变更仍必须失效。

## 5.2 原始引用与开工判断（2026-11-20 已确认）

- 来源归属和用户决定详记于 `docs/project/group-grid-alignment-design-note.md` 的“来源归属、原始 PCA 引用与开工结论”。PCA 由 group_self_description 计算、趋势 envelope 提供；势包只是当前认证的留存容器。Body bundle 是距离流程输入，union 标量是其来源审计；原 IFC/plane 是共享事实，不将它们混称为正式包输出。
- 实际保存产物只读比对通过：Grid v2、势 receipt、原始留存 envelope 的37份 PCA 身份集合和完整语义内容一致，74条方向相关 PCA 引用全部解析到原记录。当前引用终点是原 envelope，不是原趋势包正式输出地址或历史首次文件。
- **可以直接开始 Grid 增量实现**，无需先改势包或要求用户作新的设计选择。采用现有入口/runner/框架，先 Task 0A、再 0B，然后 Task 1–6；“可开工”不代表这些任务已完成或最终验收通过。
- 有限直轴的数学边界、可信失败影响范围、GEOS 数值限制和真实案例缺口仍按原任务验收，不用上述来源比对替代几何/数值证明。

## 6. 分任务实施与验收

### Task 0（P0）：共享事实复用接线与跨包验收

**Files:** `features/group_grid_alignment_evidence_package.py:_validate_axis_sources`；现有runner的 `source_identity`/manifest；轻量package合同测试。只改 Grid 消费端；不修改 trend/potential 生产端及其公共渠道，不加“为了转交而再发布”的overall新渠道，不重跑PCA，也不新增依赖管理器。

**Interfaces:** 当前Grid仍接 `axis_envelopes: Iterable[FieldResultEnvelope]` 和 `groups: Iterable[GroupProjection]`；识别已核对的旧/新绑定字段但不改写原envelope；调用方仍负责当前来源认证。

**Execution slices:** 0A 先完成下列新旧来源兼容、认证和原始引用保留测试；0B 再完成 runner 的 receipt 认证/数值依赖分离及缓存验收。每片独立回归，不以处理上游势包设计作为前置条件。

- [x] 先写旧 `member_bindings` 与新 `member_bindings_audit` 两条真实等价来源的接入红测。两者需要相同的accepted原成员核验；不接受只有角度/ID的裸dict，不把audit里的未accepted记录升级为依据。
- [x] 采用最小兼容读取，两个字段同时存在却不一致时拒绝；之后保留现有source hash、query/frame、原组与成员全集核验。示意改法中的observation须先通过现有Mapping检查：

```python
old = observation.get("member_bindings")
current = observation.get("member_bindings_audit")
if old is not None and current is not None and _json_value(old) != _json_value(current):
    raise ValueError("PCA original member binding records conflict")
bindings = old if old is not None else (current or ())
```

- [x] 运行时patch现有 `_covariance_axis` 为sentinel，两个受支持来源均不得再做PCA；保留原source envelope，比较方向数值而不要求两种包装的source identity相同。缺方向时依旧保留独立几何渠道。调用方只送每组一条已认证overall来源，不叠加重复副本。
- [x] 序列化回读后，逐组核对完整原始PCA envelope和 `derived_from` 的原 `result_identity / target_identity / channel`，每条方向PCA引用必须解析到原记录；没有对应原记录的引用必须被现有包合同拒绝。不伪造原趋势包的 published output 地址，也不新增文件定位协议。
- [x] 不改变 `_read_authenticated` 的完整文件认证。把无关势输出的整receipt SHA从Grid数值 `source_identity` 中移除，单独保留在manifest；完整PCA typed sources仍参与现有model/source指纹。只改manifest不能假装已经消除仍被common/model hash的依赖。
- [x] 三个独立断言：①新receipt经可信期望SHA认证，只有aggregate/支持输出改变且PCA/Body/Grid相同，Grid仍命中、kernel不运行；②receipt被篡改而可信期望SHA未更新，必须在提取来源前拒绝；③原PCA descriptor/strength/member/query/source改变时旧Grid结果不能复用。processed仅改加工配方而raw原PCA未变，同样不构成Grid必需依赖。
- [x] 完整Body继续复用现有bundle数据及注册/完整性证明；有缓存不能跳过这些核验，也不为取得Body要求先计算路径距离/自由空间支持。已有union_area仅作同义标量/对照，不增加666组对计算。
- [x] 未来若实际消费某包additive output，使用现有完整package/output/target/channel/port引用和freshness；本轮PCA来源接线不伪装成包级published dependency。visual omitted：源值相等、身份、sentinel和cache命中可直接证明。
- [x] 不同agent执行轻量package测试并做SPEC/QUALITY review；核验两种schema来源的所有原始记录均未被改写。

### Task 1（P0）：完整 Frame 请求范围门控

**Files:** 修改 `features/group_grid_alignment_evidence_package.py:_source_envelopes`；新轻量测试 `test/test_group_grid_alignment_package_contract.py`。现有 runner 已传 `domain_id=None / height_band=None`；不改其输入含义。

**Interfaces:** 消费 `run_group_grid_alignment_package(..., query: FieldQuery, ...)`；输出类型不变。沿用现有 plane/source/member 核验。

- [x] 为小型有效四轴/1m²组 fixture 参数化测试 `domain_id="cropped-domain"` 与 `height_band=(0,1)`；patch `load_raw_entry` 和 kernel 为一旦调用就抛 `AssertionError`，要求首先抛 `ValueError`。
- [x] 先观察红测，再在 plane 核验之后、构造 sources/cache 之前增加以下局部门控：

```python
if query.domain_id is not None or query.height_band is not None:
    raise ValueError("Frame query must request full-height whole-group Body without a cropped domain")
```

- [x] 正常 None/None 请求仍产生六渠道；拒绝请求不创建缓存文件。运行 `pixi run pytest test/test_group_grid_alignment_package_contract.py -q`。
- [x] 独立 reviewer 实跑并核对 SPEC/QUALITY；同步架构中的入口范围说明。visual omitted：异常发生顺序由 sentinel 和无文件写入直接证明。

### Task 2（P0）：候选/开口区的具名单轴事实

**Files:** 修改内核 `_group_relations / _position_entry` 附近；新 `test/test_group_grid_alignment_contract.py`；核对 runner 的位置 entry 消费与 JSON/CSV，不改变六渠道地址。

**Interfaces:** 复用 `read_axis_position(entry, point)` 现有非成对支路：返回 `distances` 和 `ratio=None`。具名原轴仍用现有 `axis_id / geometry / family`；没有面时 `cell_id=None`，不能伪造闭合单元。

- [x] 红测 A：10×10 四边网删除右轴，家具 `[1,2]×[1,2]`；没有闭合单元，仍能查询所选 Grid 已知 U/V 原轴距离。
- [x] 红测 B：同四边网加内部 `(5,5)→(7,5)` 断头轴，家具仍在 `[1,2]×[1,2]`；候选面拒绝且保留单轴距离，包括已知内部轴身份，不能因不碰家具忽略它。
- [x] 对候选交叠及尚未建立参照的 Body 部分发布 facts-only entry；原轴仅表示已知所选 Grid 来源，不从中选“最近两条”或断言当地成对关系。完整可靠轴对仍走原路径。
- [x] 数值距离另核验可靠 world/SI、投影 plane、原轴几何与 Body 坐标注册。不能仅因 `_line_fact` 成功或轴进入 `local` 就信任坐标：Grid 的 placement/单位不可靠时，它仍可能有 local 点列。对此保留 ID/原事实和原因，但不发布可用米数。增加 placement=false、单位未知、plane/来源冲突的负测；无定位失败轴使拓扑未知时，其他已核可靠轴的独立距离仍可保留。
- [x] 保持下列核心断言；`entry` 由上述实际结果取出，不能只手造一个 entry 测 reader：

```python
reading = read_axis_position(entry, (1.5, 1.5))
assert reading["distances"]
assert reading["ratio"] is None
assert all(item["distance_m"] >= 0 for item in reading["distances"])
assert result["channels"]["direction_deviation"]["whole_group_mean_degrees"] is None
```

- [x] 区分 facts-only 和可靠位置覆盖；真实域外查询仍拒绝。可靠 V 不因 U 不可用而删除。新事实改变 raw 内容，递增 `ALGORITHM_VERSION` 以使旧缓存失效，包结构版本仅在实际破坏兼容时变更。
- [x] 跑轻量内核、包序列化及当前 IFC 位置回归；独立验收。visual reuse/required：若 runner 对 facts-only 不再假画轴对、数学域有歧义，生成一张带轴 ID 的最小数学图，否则数值断言即可。

### Task 3（P0）：退化 Body 保留独立非面积事实

**Files:** 只改 Frame 内核的 Body 读取/状态分支及轻量合同测试；不放宽 `features/group_distance.py:_shape`，不增加公共 Scene 类型。

**Interfaces:** 沿用 `GroupProjection.components` 原有限坐标；保留原输入与可证明的退化几何。复用 Task 2 的 facts-only 位置及 `read_axis_position`。

- [x] 三类红测：有限共线 ring `[(1,1),(2,1),(3,1)]`；全部顶点 `(1,1)`；非退化自交 bow-tie。前两者与自交输入不能同样归为“全部事实无效”。
- [x] 在 Frame 局部区分可证明为点/线的零面积输入与损坏的面。退化只保存可由有限原坐标证明的几何和接触；不 `buffer(0)` 修面、不丢坏部件后宣称完整 Body。存在孔洞或混合坏输入时不能用任意 hull 猜解释。
- [x] 已知完整零面积时 `group_area_m2=0`，比例/面积覆盖/方向均值为 null 并给原因；保留点/线碰轴或碰候选面的事实以及已知具名距离。缺失 Body 则面积仍未知，不能改成 0。距离沿用 Task 2 的坐标可靠性门控；线 case 查 `(1.5,1)`，点 case 查 `(1,1)`，不能把域外查询失败误认成退化事实的验证。

```python
assert channels["bay_overlap"]["group_area_m2"] == 0
assert channels["bay_overlap"]["coverage"] is None
assert channels["direction_deviation"]["whole_group_mean_degrees"] is None
domain = shape(entry["domain"])
point = (1.0, 1.0) if domain.geom_type == "Point" else (1.5, 1.0)
assert domain.covers(Point(point))
assert read_axis_position(entry, point)["ratio"] is None
```

- [x] 对双零距离单独断言：两个已知值都是 0、`ratio=None`、有原因，不加 epsilon。非有限坐标/非退化自交保持 invalid；所有 JSON 通过 `json.dumps(..., allow_nan=False)`。
- [x] 运行 Task 2 的轻量回归及共享距离测试的相关 `_shape` 用例，证明未放宽其他调用者。visual omitted，有限坐标和接触可直接核验。

### Task 4（P0）：有限直轴数学与求积合同

**Files:** 新轻量内核测试；仅在测试证明实际违约时修改对应内核函数。fixture 采用 typed `AuthoredGrid / AuthoredGridAxis / AnalysisPlane` 并显式携带 U/V/W 声明和精确 polyline 来源；数学数据不得伪称 IFC 提取。

**Interfaces:** `calculate_group_grid_alignment(...)` 为主要被测入口；点值和积分内核补充检查 `_direction_values / _integrate_direction`，不以私有函数单测替代整个 producer。

- [x] 10×10 基线的外尾和单点触不改变可靠面；图 A 开口不补轴；图 B 内部断头不触家具也拒绝候选；接触面积保持 0。
- [x] 重复共线顶点/反向端点/轴输入重排不增加原轴数。不同 ID 同线不去身份：可靠面积可留，U 多源导致 U pair 不可用时 V 仍可用；U/V 冲突不得伪成四轴。
- [x] W 对角切分和 W 边界不删除 W；所有 boundary ring 有来源。嵌套环与带孔 Body 的面积由几何并集独立核对，不用文件 docstring 声称已测孔洞。
- [x] 非平行同族、斜交四边界属于本期：对四轴实际距离逐点手算，再测 U/V 换名和 M+90。权重/成套公式断言如下；这些是代数测试，不是新业务阈值：

```python
d1, d2 = 1.0, 4.0
a = (d2 * 0.0 + d1 * 30.0) / (d1 + d2)
b = 70.0
assert a == 6.0
assert [min(a, b), 90 - max(a, b)] == [6.0, 20.0]
assert [a, 90 - b] == [6.0, 20.0]  # A is one complete correspondence.
```

- [x] 保留 A/B 平手身份，角值不失效；clarity 改变不改变偏离；同源平面旋转正确变换、不同深度投影不得拼网。
- [x] 三角面并集与真实带孔域差面积为 0，三角面积和等于域面积。使用边长4、中心边长2孔的数学域：真面积12、初始8三角；变化场预算 `7/8/39/40` 分别为无整轮/1轮8次/1轮8次/2轮40次；预算变化不改变面积或物理覆盖。
- [x] 恒定场用已知角值的直接面积加权精确对照。变化场增加独立解析对称检查：方域 `[1,2]²` 上令有限轴距离为 `x,y`，U 角差为 `90,0`、V 角差均0，则成对域均值为 `(0,45)`；这些 prescribed entries 只验积分器，不宣称它们来自一个真实 cell。孔洞/非对称域另外使用独立密集 midpoint 参考报告数值差；差值是测试精度诊断，不是生产严格误差证书。
- [x] 输入顺序、ring 起点/方向与组件顺序变化核对 domain/canonical partition/结果；同场重新分片核对守恒和数值差，不强求不同有限剖分逐位相等。
- [x] 失败来源无定位保持相关 Grid 未知。**可信局部影响范围条件项仍开放**：现有 adapter 不提供证明范围，不新增一个靠 bbox 猜影响的机制；以后来源确实提供可靠保守范围时，补“远端单元不连坐”端到端实现/验收。真实曲轴、叠层、局部失败 IFC 缺例照实记未覆盖。
- [x] 修正 `_grid_reference` 的 `topology.numeric_note`，撤掉无证明的绝对 `no snapping`，改为 `IEEE finite GEOS operations; no application-level snapping, extension or threshold; GEOS robust overlay may snap on numerical failure; exact topology is not guaranteed`；新增 provenance 断言，保持旧产物原样并让新候选进入新配方身份。严格“内核从未吸附”仍未验收，不能用这条元数据修正声称合同已经满足。
- [x] 独立 agent 实跑 `pixi run pytest test/test_group_grid_alignment_contract.py -q` 并对照 §17.4；只修失败点，不重写几何引擎。

### Task 5（P0）：六渠道、身份、缓存和状态组合

**Files:** 轻量 package 测试及现有真实 package 测试；生产入口仅按失败测试修改。共用 EvidencePackage/storage/freshness，不新增缓存层。

**Interfaces:** 现有 `run_group_grid_alignment_package` 返回 raw/processed/contract/status/cache_key/cache_hit/cache_status；只读重放保留原来源。

- [x] 参数化依赖变化：原轴声明失败→恢复、提取 provenance、placement、Body completeness、PCA descriptor 内容、plane revision、预算。每次从同一基线建立 cache，修改一项后不得复用原 raw。
- [x] 相同输入第二次调用 patch kernel 和 save 为 sentinel，必须命中且 raw 相等；返回 `status=fresh` 与此前 `cache_status` 的决策分别核验。
- [x] 原组×六渠道唯一；非 computed 的 explanation 非空；raw 来源未改；partial 只提供 covered mean；U不可用/V可用/缺方向/预算不足组合互不抹除事实。加工口仍 None。
- [x] 运行以下共享输出/缓存回归，命令显式使根目录可导入：

```powershell
$env:PYTHONPATH='.'
pixi run pytest test/test_group_grid_alignment_package_contract.py test/test_evidence_package_output.py test/test_evidence_package_freshness.py test/test_evidence_package_readback.py -q
```

- [x] 独立 SPEC/QUALITY review；冻结文件哈希和实际命令/退出码。visual omitted：图片不能证明当前性或 cache 命中。

### Task 6（P0）：最终指定 IFC 交付

**Files:** 既有 runner/三份实际 IFC 测试、受影响架构说明；产物只写一个新的 `outputs/design/group_grid_alignment_ifc/run_20261120_contract_acceptance/`，若同名已存在则使用新的 UTC 时间后缀，绝不覆盖历史 run。

**Interfaces:** 沿用 `load_frame_inputs()` 认证的原 IFC、完整 Body、原 PCA receipt 和 registration；输出原有 package/cache/contract/CSV/overview/focus/manifest。

- [x] 先跑实际输入测试；缺输入或 skip 不是实际 IFC PASS。现存外部 Body/PCA 路径需认证内容 hash，不凭“文件存在”或旧 fresh 字样使用。

```powershell
pixi run pytest test/test_group_grid_alignment.py test/test_group_grid_alignment_evidence_package.py test/test_ifc_grid_source_provenance.py -q
$env:PYTHONPATH='.'
pixi run python scripts/design/group_level/run_group_grid_alignment_ifc.py --output outputs/design/group_grid_alignment_ifc/run_20261120_contract_acceptance
```

- [x] 在该指定 IFC 的既有范围核验 37 原组、9 有限轴、10 单元、222 渠道、74 source envelopes；如数量变化先追源，不修改期望以掩盖丢失。新算法 identity 必须实际进入 contract。
- [x] 第一遍冷算、第二遍 cache 命中且 raw 完全相同；序列化回读与 saved cache/contract 一致；CSV逐项核对；manifest记录产物 byte/hash、输入 hash、版本、预算和生命周期状态；源 IFC 前后 hash 相同。
- [x] visual required（若几何/数值输出改变）：检查完整原组/孔洞/跨单元、finite axes、焦点 query 的 ID/距离/单位和原 PCA。仅入口拒绝或状态元数据改变且真实几何字节未变时可复用已接受图，记录复用依据；不重复索取同一区域确认。
- [x] 最终区分三栏：数学合同 PASS、指定 IFC PASS、尚无真实 IFC 案例。不能用矩形网的 PASS 关闭非正交实际 IFC、可定位失败或一般曲线的未覆盖项。
- [x] 同步 Grid 设计笔记和两份架构当前说明，由另一 agent 核对最终字节和验收记录；只按现有授权建立 task-owned jj 接受点，不自动 push/merge/cleanup。

## 7. 本轮已执行证据与实施完成的区别

2026-11-20 本轮只读/文档整理已执行：

- [x] 读取主设计、通用合同和实际内核/入口/调用者/测试；三路 agent 返回需求矩阵、缺口探针和开源比较。
- [x] GitHub 公开 API repository search 与官方 pinned source 核对；没有新增依赖、复制未知许可的第三方代码或改锁文件。
- [x] Pixi 内现装库能力 smoke，退出码0：Shapely2.1.2 / GEOS3.14.1 / IfcOpenShell0.8.5；带孔域8三角、面积12、并集差面积0；有限矩形分面面积8，外尾长1，cuts/invalid为空。此 smoke **不是本包或真实 IFC 验收**。
- [x] 只读数学探针复现 Frame 裁剪请求未拒绝、候选/开口位置 entries 为空。探针没有改输入文件或历史 IFC。
- [x] 不同 agent 复核计划：需求复核 SPEC PASS（仅计划级）；复用核查确认核心选择，并补齐 CGAL exact-kernel 前提、数值 provenance 修正任务与 SciPy 许可。两个初版验收问题——不可靠坐标误算距离、点域用错查询点——已修正；这些结论不替代后续实现验收。
- [x] 原始引用只读实接比对：37份完整PCA envelope在Grid v2、势receipt和原始留存来源中一致，74条PCA引用全部可解析；已记录正式包地址/首次文件不可由此保证的边界。用户确认势包设计暂不动；独立readiness复核确认无开工前用户决策或上游重构阻塞。
- [x] Tasks 0–6 的实现与候选独立验收已执行，实际接受点、命令与证据见 §8 和执行台账。代码片段保留最初计划语境，以实际代码/验收为准。

历史记录：三份实际 Grid 测试合计14 passed、共享输出/freshness/readback合计97 passed；指定 IFC 历史 run 为37组/9轴/10单元/222输出/74来源。它们支持现有正常路径，**不是本轮重跑，也不证明 §11/17 全部边界**。

完成标准是上述交付链有实际运行证据和显式剩余限制，不是读完文档、列完文件、测试名字提到孔洞，或把未覆盖改称远期。以上保存原实施顺序；实际执行结果如下。

## 8. 有限直轴交付与验收（2026-11-20）

工作区为 `grid-evidence-20261120`，绝对路径
`D:/PROJECTS/understandOtherPackage/order_analyzer_grid_evidence_20261120`。
采用项目 verified-agent-workflow 与 Superpowers 子代理开发/TDD/独立复核/完成前验证；
本计划的执行台账为 `.superpowers/sdd/2026-11-20-grid-evidence-package-implementation-and-reuse/progress.md`。

| 批次 | 独立验收 | 本地 jj 接受点 |
| --- | --- | --- |
| A（0A+1）来源兼容及完整范围门控 | 23 passed，SPEC/QUALITY PASS | `229ffcae3086` |
| B（0B）认证与实际数值依赖分离 | 47 passed，SPEC/QUALITY PASS | `bd77a13306b1` |
| C（2+3）可信单轴及点/线事实 | 45 passed，另有独立坐标/域探针 | `dbe7dfc924fe` |
| D（4）拓扑/数学/求积分区规范化 | 71 passed，另有梯形/32 环变体/预算探针 | `99a435179b31` |
| E（5）包生命周期及通用回读 | 199 passed，无跳过，SPEC/QUALITY PASS | `15c880db374e` |
| F（6）最终受影响回归及指定 IFC | 237 passed，无跳过，真实产物对账 | 由最终文档检查点和执行台账记录 |

各行是阶段验收，不能把重复包含的测试数相加声称总覆盖。
最终指定 IFC 产物为
`outputs/design/group_grid_alignment_ifc/run_20261120_contract_acceptance/`：
37 组、9 轴、10 单元、222 输出、74 来源；冷算 miss 后重复 hit、raw 相同。
74 原始 PCA 引用、37 行 CSV、8 份 manifest 产物 byte/hash 及 raw/cache/contract 全部对账；
原 IFC 与原工作区相关 15 份既有文件不变，18 份冻结运行代码/测试/配置不变。
新总览/焦点图已技术核对；不把代理检查记为新的用户认可。

与 v2 共享 observation 的面积、覆盖、轴和单元逐值相同；19 处方向均值或细化差的浮点变化
最大为 `7.105427357601002e-15` 度。规范化分区身份与新的事实/数值说明字段按配方变化保留，
不以容差掩盖差异，也不据此声称严格积分误差界。

保留的执行取舍：jj 工作区隔离、root 单一版本写入人，原工作区与历史证据不清理；
A–F 是一次未发布的 `/3` 候选，最终在新冷目录验收，不复用开发中间态 `/3` 缓存。
若违反该缓存边界，可能读到旧分区身份/有限预算均值。未推送、合并或删除工作区。

- [ ] 条件项 R9：上游提供可信保守失败影响范围后，补局部限制的端到端实现与真实验收；当前不支持。
- [ ] 严格禁止 GEOS 内部吸附/精确拓扑及严格求积误差界：当前未证明，不以无业务 epsilon 替代。
- [ ] 明显非正交、叠层或局部失败的真实 IFC，曲轴、多 Grid 自动选择和 live UI：当前没有覆盖证明。

数学合同与指定 IFC 分别 PASS；本轮已接受的有限直轴证据包范围完成，通用 `.6b` 不因此关闭。
