# 软件架构

**[共用确认范围与距离登记](project/evidence/evidence-reuse-implementation.md#共享来源与墙高修复)。** `ConfirmedAnalysisScope` 在不可变快照上缓存场景指纹，`current_scope_entry.scope_reference` 用 `/3` 的五个定长摘要绑定来源标识、原场景、计算场景、有效确认范围和完整准入记录。范围含实际组清单、几何和生效会话状态。确认事件先由 owner 重放和核验，审计日志不参与数值地址。`resolve_scope_reference` 必须向当前 owner 重验，摘要本身不能恢复场景或授权。

- Trend 的默认逐组返回、Axis、Form + Scale、Grid / Frame、Scene Grid、Distance 及 Geometry Relation 成员审计使用紧凑引用。Grid 读回核对原组及其直接来源，Scene Grid 同时核对上游、确认域和组对。只改变来源绑定和读回校验，轴网位置评价继续悬置。
- `group_distance_registration.py` 在当前欧氏和路径两个独立原始出口各登记一次范围引用、成员、平面和原点。`group-distance-semantic/v2` 每对同时引用本对观测与登记；均值、接近度和 Axis 核对相同来源。路径仍须有匹配的原生 Free Space 证据。旧发布按原合同读取。
- [欧氏接近度的共享来源](project/evidence/evidence-reuse-implementation.md#接近度加工的共享来源)只改变加工缓存的存法。中位数、线性、对称倒数三种接近度可各自共用一份全场组对引用和成员来源。读取任一组对仍能看到完整依据；逻辑指纹和 Axis 的依赖地址沿用原值。
- `geometry_views.projected_triangle_components` 统一正式轮廓与 `ifc_local_trend_geometry` 独立验高的逐网格投影规则。轮廓须严格相等，局部高度取自完整三维面与支撑段的接触。墙高策略升至 `related_body_longitudinal_projection_surface_up/2`。

## IFC 文件全包预检与运行

[文件入口](../adapters/ifc_evidence_preflight.py)支持当前 IFC4 和已确认的墙围区域。[命令行](../scripts/design/group_level/check_ifc_evidence.py)只调用 `inspect_ifc`。`FileInspection.report` 可投影为文本和 JSON，保留问题、建议、原件、用途和实际选择。`run_ifc_batch` 每次从文件重新检查，使用同轮准备的输入。历史 JSON 无运行权限。文件入口与 Bonsai 现场采集各自绑定来源，现场采集和 Blender 面板仍按原有入口处理。

1. `ifc_bonsai` 的 `strict_representations=True` 要求原件 `Body` 和内嵌 `Analysis` 分别匹配实际读取的 STEP 记录。[源事实](../adapters/ifc_preflight_facts.py)核对模型身份、单位、原组与成员、类型与类别、门窗、墙属性和轴线交接。轴线在当前平面重用 Grid 的直线资格规则。`ifc_form_facts` 只接受当前版本的类别映射。原件可以参加多个组，Scene Grid 按组核验成员的唯一性。
2. [几何选择](../features/evidence_geometry_selection.py)按原件和用途核验归属、表示、世界坐标及投影。Trend 和 Local Trend 共用选择。独立 `OM_AnalysisProxy` 通过 [文件绑定](../adapters/ifc_preflight_proxies.py)限定为占用用途，保留其自己的 `Body` 与 `GeneratedProxy` 来源。标量指向一个原件，`IfcPropertyListValue` 给出同时覆盖的原件。普通建筑代理依旧按实体检查。混合覆盖了支撑楼板和室内物件的替身不能用于扣除楼板后的占用，须重新核验原件集合。每份实际选用的占用几何只进入一次。
3. [范围复核](../adapters/ifc_preflight_scope.py)核对 IFC、确认清单和同目录 `confirmed_domain_result.json`，在当前结构上重放有效确认。只有原记录证明来自同项目、米制且仅平移的 Blender 场景时，才允许用局部坐标与平移分别按 binary32 相加来比对围合轮廓。仍要求轮廓、请求、候选和边界来源匹配。成员投影和墙高继续使用文件原件。已准入的原墙若有明确接触段而仅局部高度无法证明，按 Local Trend 原有规则保留高度未决。缺原墙或支撑依据阻断整批。
4. [清单](../features/evidence_preflight.py)按规则和消费者检查覆盖。[整批入口](../features/evidence_batch.py)在首次缓存读取前检查全部执行入口、依赖关系、当前来源及红灯。任意一项红灯整批阻断。开始后再发现来源变化或执行失败时停止后续工作，`BatchResult` 不交出部分结果。测量本身的缺值或未决仍按各包定义处理。
5. [十二项执行](../adapters/ifc_evidence_jobs.py)覆盖[十一类输出](project/evidence/field-output-chain-next-steps-20261223.md)，其中距离分直线和路径，各有均值与相对值。[Free Space](../adapters/ifc_preflight_route.py)核实一块支撑楼板的顶面，按整高投影及格心采样，交给 Isovist 和路径距离。Trend 供 Axis、Hierarchy、Local Trend 和 Grid 核验。Grid 生成方向偏差，Scene Grid 认证同批 Grid 原始发布。Form 使用现有 v7 研究配方。Geometry Relation 保留成员审计。灯色只用于检查，场的单位、权重及通道定义沿用原合同。

**证据包复核补充。** [修复计划中的三项跟进](project/evidence-package-semantic-repair-plan-20261220.md#follow-up-implementation-three-residual-defects-2026-12-20)约定以下接口。

- `BonsaiConfirmedScopeOwner.prepare_form_scale_namespace()` 在已确认的采集快照中读取 `identity.external_dependencies.linked_ifc`，同时核对已有顶层来源。冲突或无合格来源时，Form + Scale 保留类别证据缺失。
- `group_self_description` 对成员中心的排列轴用长度容差的平方判断退化，用无量纲各向异性判断方向。`group_trend_alignment_field` 负责区分算法版本。
- Geometry Relation 的 `overlap_area_tolerance_m2` 由公共入口传入，默认 `1e-6` m²。原有参数机制保存数值、单位和来源。有效值进入成员审计、结果缓存身份和报告合同。正阈值下，相交部分的坐标统一换算到米再作面积判断，审计保留原单位实测面积。显式传零可识别任意可测的正面积。间隙和接触仍使用长度容差。

**2026-12-20 证据包复核状态。**[语义修复与验收记录](project/evidence-package-semantic-repair-plan-20261220.md)是本地实现依据：Geometry Relation 仍审计成员对；Trend 是整组方向权威，Grid 复用其方向；等轴框架不被误认为单一主轴；Isovist 只在本次 evaluate 的 Free Space 上游格身份、定位、状态和值均匹配时发布视域读数。保存读回将原计算状态和当前可读性分开。轴势、层级和 Local Trend保留混平面、身份或方向排除原因。`adapters/blender_analysis_result_wire.py` 的普通验证和列表只接受 `/3`；真实 `/2` Free Space 结果仅能经显式历史读回打开，并始终保持 `historical`，不能借当前观察升级。

**[Trend Alignment 独立证据包](project/evidence/group-trend-alignment-field-package-v2.md)** 由 `features/group_trend_alignment_evidence_package.py` 的 `run_group_trend_alignment_package` 接收当前 owner。已核验本次范围的下游经 `current_scope_entry.current_trend_sources` 复用同一快照。指定共享目录后，在计算方向前核对组清单、几何与替身、平面、查询、容差和版本。命中时从同一发布恢复完整或精简的逐组记录。外部传入的记录仍须与当前结果一致。无持久化时可沿用进程内最近一次几何描述。

**[第四项复核与缓存选择](project/evidence/evidence-reuse-implementation.md)**。`features/downstream_trend_cache.py` 为独立 Axis 和 Local Trend 解析方向缓存目录。省略时继承下游存储位置，显式目录优先，显式 `None` 关闭继承。Local Trend 对支持目录参数的 owner 转交该位置。`run_group_local_trend_ifc.run_current_ifc` 在关闭缓存或紧凑存储根与交付目录重合时停止自动继承。

`group_self_description.describe_group_trends` 跳过成员对审计。Geometry Relation 继续提供成员对审计、诊断和实验数据，暂不增加独立包的运行与缓存管理。

**Trend 引用约定。** 当前逐组记录的计算规则标识也要覆盖替身选择规则。无磁盘、首次计算和缓存读回三条路径应给出一致标识。切换规则后，旧 Axis 通道引用必须拒绝读取新发布。

**[第二项结构复核](project/evidence/evidence-package-structure.md#第二项结构复核)。** Isovist 在 `contract.parameter_snapshot` 中保存本次生效设置及其来源。`cache_status` 解释查找时能否复用，`status` 说明最终发布状态。命中时，`cache_status.reuse_origin.calculated_parameter_sources` 记录上次计算的来源。旧缓存只按原有输入与计算记录恢复参数值，来源未记载时标为 `unknown`。`isovist_run_receipt.py` 将决定和受影响目标数写入摘要。

Local Trend 仅在配置 `output_processor` 时加工。`group_local_trend_evidence_package.py` 先核对当前授权和原始发布，再按原始内容和配方读取独立加工回执。普通文件路径和 `group_local_trend_storage.LocalTrendReceiptStore` 的紧凑指针共用加工校验，`processed_cache_hit` 单独报告复用。仅支持原始记录的存储仍可在内存中加工。

`group_local_trend_inputs._reuse_group_local_trend_facts` 仅覆盖一次准备与核验。当前范围、查询、方向记录和选定 Analysis 都是本次测量的原对象时可取回该次构造的组事实。独立快照重新测量，`SelectedMemberAnalysis.complete` 只接受布尔值。成功和拒绝都会退出该上下文。

`FreeSpaceField` 用 Shapely `STRtree` 筛选可能与目标格相交的物理几何，但继续调用原精确中心覆盖或面积相交判据。索引不更改占用语义。

证据输出本身按不可变对象缓存 output identity 与 `(target, channel)` 索引；序列化和 `dataclasses.replace` 不带入派生索引。Distance、Axis 端口将首次通过验证的缓存回执直接复用；Local Trend 命中时仅验证一次。Grid 对本次运行用到的有限轴线与角差做一次准备；Scene Grid 将质心端点的已有组并集传给配对距离核。

**.6f 计算复用。** `run_isovist_package` 每次重验 owner、域、会话与原生 IFC。`adapters/isovist_owner.py` 经 `free_space_isovist.py` 将核实楼板后的同一子场景与请求交给 `run_free_space_package`。模型旁缓存从当前输入独立推导原场景与规范场景的身份，按已认证发布的项目来源选择匹配项。接收原场景的平铺条目时保留原来源和单元地址。数值键相同不足以证明来源一致；两种路径均须核对当前请求、完整布尔投影与逐格样本。视域按当前场景、上游证据和配方独立复用，命中可跳过三角面查询准备。

**IFC 文件批次的视域交接。** `adapters/ifc_preflight_consumers.prepare_consumers` 预先核对 Form 和 Isovist 各自选用的 `Analysis` 或 `Body`。整批放行后，`prepare_checked_isovist` 按本次楼板、请求和已发布的 Free Space 逐格核验站位，复用原始发布及预检选中的三角面。只把已准入组交作目标，仍保留域外遮挡物。缺少场景覆盖证明时保留视线未决。

严格文件读取为虚拟物件、普通注释及仅由实体子件表达的装配保留 `non_physical_reference` 角色，预检与实际占用均跳过这些引用，仍逐件检查实体子件。`prepare_checked_local_trend` 保留 Trend 选定的投影与几何引用。只有 Form 读到同版本、同原件和同一 STEP 表示的精确源面时，才复用各部件沿共同上向的坐标范围。源面引用的退化面顶点也计入外廓，未引用的点不计入。范围、版本及几何摘要随 `parts` 一起核验。

**替身归属。** 严格读取 IFC 时，`ifc_analysis_geometry.check_analysis_owner` 保留同一优先级内有冲突的原件身份、替身类别及用途声明。导出 `Tag` 仅在没有其他原件用它作 `Tag` 或 `GlobalId` 时可用于核实归属。`evidence_geometry_selection` 在全场景记录冲突，后续限制组范围时仍沿用核验过的原件，避免域外同名对象消失后错误恢复替身。

**缓存位置和计时。** `run_isovist_ifc.py` 跨输出目录和加密算例共享模型旁缓存，显式 `--cache-dir` 直接复用自由空间平铺目录。无定位参数的 API 不持久化，`use_cache=False` 或 `--no-cache` 关闭两层读写。缓存位置、两层命中与分段耗时不参与证据身份，CLI 的 `manifest.json` 只记一次原生 owner 准备时间。每个算例记录当前域复核、自由空间、模型复核与场景构建、视域计算或重建与证据发布（`visibility_seconds`），以及保存、回读和出图（`publication_seconds`）的耗时，并分别报告两层命中。

建模、导出与读取的设计见 [BIM 标注笔记](superpowers/specs/2026-12-18-bim-ifc-minimal-tags-design.md)。通用适配器、现场采集与形态尺度入口读取的 OM 字段不同，视域适配器按几何项追踪面与材料的对应，无法定位的部件保留未知。

**2B.6f 当前实施进度见[执行表](superpowers/plans/2026-10-26-group-attribution-evidence-field-implementation.md#isovist-execution)。** `adapters/free_space_isovist.py` 将完整物理场景和确认域绑定到自由空间包，核对源、格网、平面和逐格布尔值。`features/isovist_inputs.py` 保留原组 ID，并按请求选择的 `observation_sampling_mode` 从与模式匹配的自由空间证据还原观察支持和世界眼点（默认 `cell_center`，`free_component` 仅作显式后备）；格网和眼高使用当前声明的右手正交分析平面，眼高沿该平面法向计算。缺地面证据则保留面积和原因。

`adapters/ifc_isovist.py` 从完整 IFC 构建 `features/isovist_scene.py` 的世界米制部件和面来源。视域按登记的三维 Analysis 读取原组家具，其他物体读 Body。外墙排除、缺失几何、洞口和光学不确定性可回查。`features/isovist_visibility.py` 对任意已归一化的世界米制三角面场景执行有限线段查询，保留原面号、玻璃例外、未决原因和正面积目标见证。单件普通读取异常按稳定来源记录且不发布部分几何；仅在整个选定三角面表示、identity-WCS 上下文和放置均可验证且变换后坐标仍有限时生成保守世界包围盒，否则缺失仍可能令查询保持未知。目标适配和查询消费同一份场景。IFC 适配器不会从包围盒或对象数量推断场景完整性；调用方必须提供与自由空间一致的 scope、world-frame 和覆盖证明，否则包层保守拒绝或保留未知。

`features/isovist_evidence_package.run_isovist_package` 每次先重验当前域。`adapters/isovist_owner.py` 核对原生模型和采集清单，`features/isovist_field.py` 对同一组观察点的代表面积积分，输出自由格和原组两类目标的区间。`features/isovist_cache.py` 绑定自由空间依赖、几何与配方，保存原始关系并验证回读。`scripts/design/group_level/run_isovist_ifc.py` 用于单层 IFC 复跑和出图。见[实测与复跑](project/evidence/isovist-ifc-20261215.md)。构造场景检查不代表任意来源格式或 IFC 表示都已覆盖；新来源必须先由适配器满足同一中立输入契约。

**[Isovist 通用原则 §30](project/isovist_3d_visibility_research_note_20261208.md#isovist-defaults)。** `.6f` 在分析侧按已确认的类别应用默认规则和局部例外。两个分量共享遮挡判断，保留影响结论的未知。IFC 适配器只提供源事实。输入缺失的范围、拒绝条件及已验的表示见 §30.1。

**[家具几何 §31](project/isovist_3d_visibility_research_note_20261208.md#isovist-group-substitutes)、[计算判据 §32](project/isovist_3d_visibility_research_note_20261208.md#isovist-computation) 与 [现成库 §33](project/isovist_3d_visibility_research_note_20261208.md#isovist-library-review)。** `.6f` 用同一份成员三维 `Analysis` 替身做目标和遮挡，墙与门窗等取 `Body`。采用 trimesh 双精度求交和 Shapely 投影复核。小场景用平面索引，大场景用三维包围盒层次筛选。

**端墙判例。** [§24](project/isovist_3d_visibility_research_note_20261208.md#isovist-physical-wall-height-20261217) 按三维高度求交。越过矮墙的水平视线和指向低目标的斜视线可有不同结果。
**视域遮挡设计。** 通过 [§28](project/isovist_3d_visibility_research_note_20261208.md#isovist-ifc-component-ray-tracing-20261217) 的有限三维线段识别交点。普通玻璃默认放行，分析侧清单排除妨碍直视的玻璃，不需要透射率。真实框架与实体按交点遮挡，无法区分框和玻璃时保留未知。包内保留原面号和命中部件。
**2026-12-17 视域边界与外墙。**[§23、§25、§27](project/isovist_3d_visibility_research_note_20261208.md#isovist-optional-external-wall-exclusion-20261217) 区分 B2/B4 域轮廓、语义补线和真实墙体：域轮廓及虚拟补线不是 blocker；经 `IsExternal` 或现有边界来源确认并按项目规则排除的外墙不参与 blocker 查询；其它真实 Body 参与有限三维线段求交。允许路径出域再入域；缺少模型覆盖标为未知。`metric_scene` 对家具作准入过滤，不能单独保证沿线实体完整。

**视域站位设计。** 按 [§21](project/isovist_3d_visibility_research_note_20261208.md#isovist-free-value-input-20261215) 仅使用基础自由空间；观察支持模式由请求声明，默认为 `cell_center`，只用确认域内已知自由的格心，域外格心不换点。显式 `free_component` 在域内有正面积占用时排除整格，只对合格格子的域内连通片取内部点。两种模式共用 Free Space 生产器，分别绑定请求、发布和缓存身份。两者都核验 `domain_intersection_area`，以格或片的裁剪面积为样本代表权重，不等同于连续自由面积。默认不受可供区影响。预留的上游权重接口仅在用户明确要求时启用。[§22](project/isovist_3d_visibility_research_note_20261208.md#isovist-ifc-occlusion-20261215) 记录指定模型的门窗与吧台探查。

**指定 IFC 复核。** 0.5 m 格距下，`run03` 的 `free_component` 有 394 个站位，`run04` 的 `cell_center` 有 576 个站位（代表权重 142.7009 m²）。后者通过 `--cache-dir` 跨输出目录复用两层证据，7 份产物逐字节相同。默认模型旁缓存另用夹具验证。见[实测](project/evidence/isovist-ifc-20261215.md#isovist-reuse-run04)与[接收复核](project/evidence/isovist-ifc-20261215.md#isovist-owner-reception)。

**2026-12-15 统一可见性场与观察域：**`.6f` 直接采用当前确认域内 `free_space=true` 的全部单元作为观察域 O，不再做人体净空、支撑或步行可达性筛选。[现有自由空间包](../features/free_space_evidence_package.py)仍输出布尔补集及未知；合法站位是 `.6f` 对该结果的使用规则。占用位置站位权重严格为 0，不影响该处家具作为目标的资格。站位定义见[§20](project/isovist_3d_visibility_research_note_20261208.md#isovist-freespace-eligibility-20261215)。[§18 覆盖率](project/isovist_3d_visibility_research_note_20261208.md#isovist-unified-contact-field-20261215) F(T)=∫K(x,T)dA/Area(O) 对空间眼点和原家具组使用同一观察面积分母；家具组存在正立体角的可见部分即记一次。已知资格下的未决视线给出区间；站位资格未知时不归一化。光学／门状态与数值验证见[§19](project/isovist_3d_visibility_research_note_20261208.md#isovist-accepted-definition-next-20261215)。

**以下为早期探索，§14–17 的方案与实施状态按当时记录阅读。**

**2026-12-15 视域变量用途审查（当时研究建议，未实施）：**`.6f` 原任务为独立视线／遮挡证据包；本轮建议将职责明确为各合格站位的视觉可达性，保留可见空间及实体可见关系，供后续视觉关系评价读取。撤回下方“体积＋表面积”的默认两分量与体积作为最终主变量的优先推荐；体积仍是可见范围大小的读数，表面积无已确立的顶层用途。观察者×目标结构可保留，未定义新的最终标量或消费者，不自动修改 `.6e`、公共导出或融合配方。详见[研究笔记 §17](project/isovist_3d_visibility_research_note_20261208.md#isovist-purpose-review-20261215)。下方同日条目按探索历史阅读。

**2026-12-15 视域结果载体候选（未实施）：**主目标为合格楼地面观察单元，候选分量是该站位的可见空间体积与可见真实表面面积；对象分解通过观察单元×目标表面关系保存，再按既有组身份显示于家具组投影。空间占据、人体站位资格、可见表面与显示投影各自保留语义，未改变二维自由空间合同或公共导出。详见[研究笔记 §16](project/isovist_3d_visibility_research_note_20261208.md#isovist-support-components-20261215)。

**2026-12-15 视域语义审查后的主干建议（未实施）：**核心为有效眼点的可见空间集合及其测量；带来源的首命中方向/距离是数值表示，表面身份与类别为解释信息。以可见表面片和眼点构成棱锥的体积累加对应标准三维可见体积，可作为基准标量场；对象视觉占比加权属性仍是扩展，“所见组织”不作为默认 isovist 目标。完整几何不能由单个体积数替代，未知、光学与范围资格仍须保留。详见[研究笔记 §15](project/isovist_3d_visibility_research_note_20261208.md#isovist-semantic-review-20261215)；没有改变现有合同、生产入口或实施状态。

**2026-12-15 视域场设计讨论（研究层，未实施）：**用户要求最终形成空间场，并提出按“人站在这里所见的全部”组织局部值。当前候选以合格楼地面站位为输出位置，复用三维表面求交，保留逐方向的最近可信命中、距离、实体/面身份和语义，再由明确测度产生标量投影；家具、地面、墙和顶均可成为视觉内容。全表面角占比之和在完整封闭场景中为常数，不能直接作为综合评分。现有 `FieldResultEnvelope` 可作为未来结构化证据边界，`FieldSample` 仍只承载合格标量投影；没有新增场类、发布合同或运行入口。依据实际核对的 `geometry_views.occlusion_intersections`、`scene_evaluator._isovist_radial_proxy`、`field_core`、IFC 三角面适配器和 Pixi 依赖，需补充的是完整场景/光学资格、合法站位与带身份的最近命中交接。详细候选、复用边界和反例集中维护在[视域研究笔记 §14](project/isovist_3d_visibility_research_note_20261208.md#visible-scene-field-design-20261215)。`.6f` 仍为设计讨论，未实施、未验收。

**2026-12-08 接收核验索引：**完整调用链、`current_owner`／retained 调用说明、G0–G4 技术范围、基线缓存限制与保留结果绝对地址见[本地接收记录](project/evidence/local-trend-owner-acceptance-20261208.md)。主目录已本地接收，339 项合同回归及主目录保留 Body 重算通过；G5、`.6e` 与用户正式验收保持开放。

**2026-12-08 主目录已本地接收（有限代码范围）。**接收树 `62d47da9` 保留 source `7e7466ab` 及 owner 历史，全部 98 产品路径与冻结清单一致。修复 `aa503295` 的独立 SPEC/QUALITY 通过；路径／交付 56 项、实际 worker 受控边界 2 项通过。主目录的路径、范围门、并发、包合同等 339 项通过，保留完整 Body 重算逐字段一致。新增 intent preflight 接受洞中独立岛；host/worker 新收据绑定实际模块文件／SHA256，并在源码运行中变化时拒绝发布。当前入口要求 keyword `current_owner`，历史 `*_from_retained_facts` 不提供当前确认。四项基线缓存限制、原产物 pin、回退和最终身份见[接收记录](project/evidence/local-trend-owner-acceptance-20261208.md)。G5、最新算法 fresh native、用户正式验收及 `.6e` 整体保持开放；Stage 2／.6d／.6f／Stage 3 与 Grid 位置边界不变。

**2026-12-07 墙体修正的正式包持久性核验。**墙向推导、域相关 Body 支撑和高度
均在 IFC adapter → current owner → 证据包 → 数值核的正式路径中；完整墙事实及
版本策略进入发布和缓存身份。新增 3 项跨层回归验证无 Axis 的窗洞/凹形墙贡献、
暖缓存与策略变化失效，相关 133 项测试通过。本次未改生产算法，主线接入仍独立
待办；不把 fixture owner 测试称为新原生模型验收。见[持久性记录](project/evidence/local-trend-wall-package-persistence-20261207.md)。

**2026-12-07 墙体 Body 贡献链修正（代码与实际重算已验证）。**IFC adapter 继续优先采用
原生 Axis，没有可用 Axis 时使用严格特例/完整三维表面 PCA。单直线墙的支撑
现在取域相关真实 Body 接触的纵向区间并集，补入全高度 Body 的边界接触；
不再要求整体凸性或接触实物与中轴重合。高度在原共同 XY 平面裁切相关三角面
并测 up 跨度，独立于支撑是否完整，不再要求闭壳凸体。原 Axis 失败可由成功
Body 替代并保留诊断。新 `wall_geometry_policy` 进入输入身份，公式和混合/曲线
映射保持。原生直线有限范围用输入坐标精确点积检查，避免旋转归一化误判且保留
真实短轴；61 项几何回归、158 项相关测试通过，独立 135 项和行为探针通过，
SPEC PASS／QUALITY Approved。实际保留 Body 重算保留 37 组、95 成员及 8/3
入域归属；8/8 墙的支撑测量完整，高度均为 4.5 m，296/296 组墙关系有正预算及分母。
综合 A/B 为 0.6492832534959965／0.5184297540321795，1491 项独立算术核对通过。
原生源未新采集、域未重新确认，run07 未改写。见[续修计划](superpowers/plans/2026-12-07-wall-body-contribution-followup.md)
及[本轮重算](<D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/local-trend-adaptation-jj-20261203/outputs/design/group_local_trend_ifc/body-support-20261207/replay-receipt.json>)。

**2026-12-05 用户图面追查：墙势覆盖仍不完整。**当前 adapter 对边界窗墙仅有
B4 截面支撑路径，未纳入窗上/窗下 Body 的边界接触；严格全局凸性又导致右斜墙
微米级非凸接触丢失，并阻断两面非凸闭合墙的相关高度。两墙方向都已具备，
但没有进入 run07 墙预算。A/B 是全组对加权方向适配读数，不是总体布局质量。
完整依据和后续修复边界见[图面诊断](project/evidence/group-local-trend-run07-20261205/plan-diagnosis.md)。
本次只记录已查明行为，未修改算法或冻结的 run07。用户已授权先推送远端再清理
旧输出；run07 全包及聚焦验收材料已先备份于远端 JJ `aec079fd8062`，本次授权
取代下文历史“保留旧输出目录”的物理保留要求，小型历史证据继续保留。
旧十个目录的 4,369 个文件（逻辑 6,215,875,080 字节）已删除；run07 的全部
2,127 个逐文件哈希及外部两项来源 pin 均在删除后核对一致，详见同目录清理收据。

**Run07 final closeout：保存层与高度修复已接受，修正后的 run07 已交付。**保存层接受于
JJ `5ee45277cfb1eafa09092aec6196a33eb9072e1d`；仅 adapter 和聚焦测试组成的高度修复
接受于 JJ `42555821ea9a75179b72493d7f44c054f6117e0a`。两条高度证明路径之后统一
转换为有限、非负的内置 `float`，`height_scalar_policy=proved_finite_builtin_float/1`
使旧错误缓存失效；严格数值核和公式不变。保存层 340 项与高度修复 134 项相关测试
分别记录，两组覆盖存在重叠。Run07 固定 198 个运行文件（仅 adapter 相对 run06
变化，其余 197 个相同），沿用原来源、授权域和唯一便携 Blender；完整三阶段及宿主
后检查以 exit 0 完成，总耗时 5163.566617 秒，缓存依次 false／true／false，
三阶段非状态文档完全一致。独立审计通过每阶段 2006 项场景检查、8444 项保存算术和
502 项几何检查，以及墙 r3 的 9694 项检查／296 行／431262 积分面板／8 项 PCA。
11 面墙均有方向（3 严格、8 完整三维 PCA），8 面入域、3 面排除；支撑完整 3 面、
高度完整 1 面。已证明 4.5 m 的唯一合格墙为 37 个不同家具组产生正预算，37/296 行
具备预算，37/37 组及场景各流仍为部分证据。墙 A/B 为
0.6747709715391865／0.46375519142927296；综合 A/B 为
0.7160497986297278／0.5312542869619893。四张正式评分 PNG 已经根代理和独立复核
查看，summary 与默认 lean details 串行完成，实际静态绑定检查通过。
封存的完整 run07 目录为 121,237,287 字节／2,127 文件，比 run05 的 3,752,704,415
字节减少 96.76933556196433%（约 3.75 GB 降至 121.24 MB）。worker 生命周期峰值
working set 为 14,492,573,696 字节，Blender 为 13,242,945,536 字节；30 秒采样中
观测到的最大同时进程树合计为 18,440,589,312 字节，不能称作真实生命周期总峰值，
也不累加各进程峰值。内存问题仍未解决。最终说明及元数据的独立 closure 已在其
记录范围内通过，精确回执见 run07 收尾证据。浏览器／感知验收、主树集成、推送及
清理均未完成。下方 run06 缺陷历史原样保留。

**Run06 收尾发现的数值类型边界缺陷（待修复重算）。**紧凑保存层的完整本轮目录
实测为 120,587,149 字节／2,127 文件（含说明及评分图、明细网页），相对旧版
3,752,704,415 字节减少 96.78666%。三阶段原生计算、宿主检查、已发布值与积分／PCA
核对完成，但返回值观察发现：`ifc_local_trend_geometry._finish_wall` 保留三维 NumPy
运算产生的 `numpy.float64` 高度；核的严格内置数字校验把已证明的 4.5 m 判为无效，
导致本应可用的墙预算缺失。该问题不属于方向缺失，也不由保存层导致。
现有墙审计仅在预算已存在时重算数值，尚缺独立的预算存在性断言；不能把它的
通过收据解释成完整数值正确性。Run06 及其原始收据保留；下一步在适配器边界
规范化已证明的有限高度，补回归和独立缺失预算拒绝探针，再另建修复后运行。
严格数值核、来源／确认域门及所有历史产物保持原规则。内存峰值仍约 14.44 GB。

**保存层优化已通过代码与保留数据验收（2026-12-04）。**用户授权无损规范化：
本地趋势专用内容对象存储复用几何与大型来源集合，saved `/2` 按需重建长表，
三阶段各自运算但共用不可变保存对象，默认明细 HTML 不嵌入全部调试负载。
已接受的 `features/group_local_trend_storage.py` 已接入包专用缓存和 saved/capture
边界；共享 `field_core`、既有 JSON 缓存和数学规则不改。旧 `/1` 保存/pin
继续读取。独立 r1 审查发现的 Unicode 身份碰撞、编码前限额和 manifest 预读
保护三项问题已修复；r2 独立 79 项检查及四组探针通过，SPEC PASS／QUALITY
Approved，root 相关 16 模块 340 项通过。修复版完整语义重验、三份发布与 capture
对象闭包、四张 PNG 像素及同 renderer 全部 summary 值对照均通过独立验收。
对象池为 58,690,297 字节；实际转换包为 105,676,749 字节，对比旧目录
3,752,704,415 字节。包含未复制原生元数据的全轮等效 120,144,883 字节仍是估计。
默认明细 HTML 从 128,959,457 降到 20,953,993 字节。完整 compact 渲染峰值
RSS 9.35 GB，内存问题尚未解决。中断的旧 warm 过程保留，恢复收据明确按引用
验证／发布，不声称重新调用数值核；新的原生三次调用仍必须独立执行。
Root 已将精确 11 路径接受为 JJ `5ee45277cfb1eafa09092aec6196a33eb9072e1d`，
随后固定 198 个运行文件及源／意图并启动唯一 live-run-06。三次实际调用和宿主
后检查均已完成；新的独立数值审计与评分图验收仍在进行，见现有 Task10。

**三维墙向备用分支（2026-12-04，已本地独立验收）。**用户要求保留严格矩形棱柱路径，
失败后用完整三维 Body 估计方向。专用 `ifc_wall_direction.py` 积分三角面的面积加权
三维协方差，以最小主成分作为厚度法向，再与共同 up 叉乘取得纵向；现有 adapter
顺序调用，coverage 保存估计方法、三维特征值与适用性诊断。严格证明行为不变；
估计用独立 kind，saved plan 只规范已登记的直线几何，raw/audit 保留估计身份。
方向取得不等于物理支撑或高度合格。完整事实内容参与既有缓存身份。
实际源回放与图面进入单独目录，run05 和历史源保持不变；实施和验收状态见现有
计划的 Task 9。实际保留源回放已取得 11/11 方向（3 严格、8 估计），域内 8/8；
支撑完整 3/8、高度完整 1/8，旧分值没有重算。平面及三维图面与 125 项定向测试
已生成。独立复核执行 125 项测试及解析矩、实际源和 SVG/三维输入探针，
SPEC PASS／QUALITY Approved；本地 JJ `e6b8032bce1dd7c3605382a53ad208584c29b098`
仅接受九个冻结路径，逐字节核验通过。没有新的原生采集、评分重算或主树集成；
不将方向估计等同完整墙参照。收据见现有实施目录 `task-9-accepted.json`。

**实际模型最终交付状态（2026-12-04，柏林；覆盖下方较早阶段状态）。**
`live-run-05` 已完成首次计算、缓存读取和独立无缓存重算，耗时分别为
1733.234、1701.5、1571.813 秒；三轮 output、payload 和 scope 指纹完全一致，
缓存命中依次为 false／true／false。便携 Blender 宿主后检查已接受：106 个完整
Body 的原生表示、item、坐标、placement，以及原组成员、产品清单和相机均已重验；
源 IFC 未写入。授权大厅／通道面积为 207.24092382549588 m²，无孔洞。
正式组参照、墙参照、综合适配和等权方向一致性四张中文 A/B 平面已生成；它们
读取独立固定 pin 的本轮保存结果，保留 37 个原家具组、95 个组成员和 11 面原墙。
根代理已查看四张正式 PNG，并向用户内嵌展示综合图。summary manifest 的 SHA-256
为 `7eb32840e5994e51b1e6dc741d3e0bba71448c3f1eb648134580fbd3fb91a704`。
明细 SVG／离线 HTML 已生成，实际数值审计通过 8,444 项算术和 502 项几何检查；
三轮运行／完整 B4 平面、原生后检查、完整 capture 身份及新确认与历史域意图的
来源闭环均通过。最终独立审查为 SPEC PASS／QUALITY Approved。本地 JJ 提交
`2411016e545859ccbdaaeedf0bbea5faf9f6d7ff` 仅接受冻结的 19 个运行文件；根代理
前后核验确认历史产物、源 IFC 和主工作区身份未变。正式图面、实际读数及说明位于
`outputs/design/group_local_trend_ifc/real-model-20261204/live-run-05/模型分析说明.md`。
综合／家具组 A=0.7183677719170264、B=0.5353956967843368；等权方向一致性
A=0.7044862602657535、B=0.5217400461455。37/37 组有值但均为部分证据；墙参照
无有效公共分母，仍缺失。A=0 为垂直、1 为平行；B=0 为 45° 斜交、1 为平行或
垂直。这些方向指标不表示整体布局优劣。持续生产交互 UI、浏览器交互及感知／用户
验收仍开放。本次为独立运行入口的限定技术交付，未整合主工作区或推送。
这条记录不改写下方带日期的失败历史，也不代表整项目测试全绿。

**实际模型当前状态（2026-12-04 04:13，柏林）。**run04 完成数值计算并保存
480,813,126 字节缓存，随后在保存真实棱柱墙的直线载体时失败。保存端仅把已知
载体规范为图面几何类型，保留 raw/audit 证明标签，19 路径冻结候选已通过独立
97 项检查与 SPEC PASS／QUALITY Approved；真实 11 墙及下游视图接口回放通过。
根代理已启动唯一 `live-run-05`，重建实际源、完整 Body 和已授权大厅／通道确认。
本轮新域确认通过，首次完整计算及七角色保存已于 04:48 返回成功；缓存读取与
无缓存重算对照、宿主后检查仍在等待。实际 run04 四种评分预览已完成独立几何、
数值绑定、标签、颜色和米制比例检查，37 组／95 成员／11 墙均保留。
run04 的只读评分预览另用明确未完成标注；它不能代替 run05 三轮一致、宿主
后检查及最终图面验收。候选与精确收据见本轮实施证据，源 IFC 不写入。

**实际模型运行入口候选（2026-12-04，run03 发布失败，修复中）。**
run03 于柏林时间 02:56 在来源 envelope 的严格 JSON 解码前置检查失败；
完整几何事实准备及当前事实校验已返回，但尚无 cold manifest、有效评分或宿主验收。
失败保留于 `live-run-03`。同源 11 墙的实际生产函数回放定位到墙 #143854 的
`observation.height_m=numpy.float64(4.5)`；最初的矩阵归因已被实际 tuple 变换链反证。
包来源边界现在执行既有 canonical JSON 编码／解码，再交给不变的严格读取器；
完整 canonical 字节和指纹相等。已退出进程没有保存内存来源，不声称直接捕获首个坏值。
该轮约 50 分钟的发布前准备也确认了完整几何被反复投影的运行成本；修复候选在
`geometry_views.py` 中已加入每次调用显式开启、完整精确输入绑定的纯投影复用上下文。
默认路径保持原算法；三轮各自新建上下文，来源、几何资格、当前域和 Analysis 校验
照常运行，拓扑重试诊断按当前 warning 规则保留。累计 18 路径候选及快照已冻结，
独立实现复核已通过 SPEC PASS／QUALITY Approved（291 项，历史 30 产物及两旧 pin
读取保持）。唯一 `live-run-04` 已在数值核和缓存写入后退出失败：保存端 `_wall_plan`
未识别实际棱柱证明生成的直线载体标签。当前修复仅在 plan 几何判别处规范该已知
直线类型，raw／audit 保留证明标签；先用实际墙记录验证完整保存与视图链。
未产生 cold manifest 或宿主验收；三轮一致与实际评分图面交付仍开放。
实际 run02 已完成原生完整 Body 与新域确认，但在发布前发现每组来源重复嵌入完整
模型，七份保存记录仅几何数组下界已达 20.57 GB，超过当时可用磁盘；已主动停止并
保留失败证据。紧凑来源修复的 15 个冻结路径已通过独立 165 项检查与
SPEC PASS／QUALITY Approved。根代理于 2026-12-04 02:01（柏林）启动唯一的
`live-run-03`；新域确认通过，但本轮发布失败，宿主后检查与评分图面尚未验收。
本地趋势专用的版本化紧凑来源绑定保留完整场景于认证 scope 来源中，当前身份、
完整几何和数值规则继续执行；实现复核不能代替实际结果验收。
`run_group_local_trend_real_model.py` 启动指定便携 Blender，
`capture_group_local_trend_real_model.py` 在临时 Bonsai 场景中保留完整源 Body
三角面并验证源身份、原组成员、原生相机、坐标及选定 representation/item。
主线程同步等待私有 Pixi 子进程；`group_local_trend_real_worker.py` 以新相机平面
和新 reducer 确认重验既有大厅／通道意图，通过已接受 current provider/owner
执行冷算、暖缓存及不复用缓存的重算，宿主后检查成功才写 acceptance。
这条独立运行入口尚未接入持续交互 UI。源 IFC 不写入；历史确认状态不恢复。
`group_local_trend_body_proof.py` 只负责完整源三角面及 binary32 转换证明。
`render_group_local_trend_real_summary.py` 只读独立 pin 的保存发布，生成中文
A/B 真实 Body 平面对照：组、墙、综合与等权方向一致性，未知墙向保留缺失。
场景均值沿用保存的数值回执。图面同时标注有值、部分和缺值组数，按组展示
`node_diagnostics` 里的参照覆盖。观测到零权重也算有记录。绘图不重新评分。
实际运行、读数与图面的验收状态以本轮实施证据为准。

**Task6 原生输出路径已本地验收（2026-12-03）。**JJ 提交
`1c9644edc022c95bcbe338dcb341f67dbca0b372` 新增只读固定源入口
`scripts/design/group_level/run_group_local_trend_ifc.py`：验证路径／字节／项目和
原 IFC 身份，通过注入的 `CurrentBonsaiIfcProvider` 与持续会话调用已接受 owner；
生产 provider 注册仍开放。`group_local_trend_saved.py` 以独立 manifest pin
核对原始收据、七角色合同、scope／plane／source 及完整长表和 Body 图面。
`render_group_local_trend_preview.py` 只读保存结果，在同一米制图面显示原组对、
原组墙贡献，以及 A/B 各自的组、墙、综合、核心节点和全场覆盖。组墙图保留四个
发布贡献字段及其独立状态。各读数链接精确地址、误差界、覆盖与来源收据。
保存端按已登记的 `/1`、`/2` renderer 身份验证，预览 manifest 分别记录保存时身份和
实际执行的渲染代码字节。Task 7 对受控数据的 157 项相关检查通过，旧 pin 和全部
13 个原产物保持逐字节一致。最终独立复审与版本以[实施证据](project/evidence/group-local-trend-adaptation-implementation.md#task-7-final-delivery-fix-and-bounded-evidence-2026-12-03)指向的收据为准。
独立初验的原生完整 Analysis 交接缺少世界变换凭据；共享精确 reader 在实际
转换与几何校验后记录该凭据，owner 保护不变。R1 独立原失败探针及 224 项通过，
SPEC PASS／QUALITY Approved，另行逐面核对两份 Analysis 世界坐标。真实当前域、原墙
归属、浏览器交互、实际图面和感知验收继续开放。

**统一范围门已本地验收（2026-12-03）。**Task5 在独立初验及四轮修复后，
56 个冻结路径通过 SPEC PASS／QUALITY Pass，定向 JJ 提交
`15c4646e6d607c42fd34a53ca1e380114d8a79f4`。最终独立 233 项与三项原回归
探针通过；缺失 Space、外来距离来源／平面、typed Analysis owner、native 精确
样本与重叠 Body 的原始缺陷及会话并发缺陷均有保留证据。无 reducer 状态的准入
拒绝仍推进观测 epoch，保留原确认绑定并阻止较旧 capture 发布；新有效观测可恢复。
这不是实际 live runtime 接通或整项目全绿结论。初验与各轮命令见
[实施证据](project/evidence/group-local-trend-adaptation-implementation.md)。

**旧包统一范围门已接受地图（2026-12-03）。**隔离工作线已接受
`features/current_scope_entry.py`，集中执行 required-owner 复核、完整 scope／来源
比较、Body 投影和 retained 外层标注；趋势／几何、轴势及 ports、距离及 ports、
Form＋Scale、Grid 和 scene Grid 的 current 入口接入该门。纯计算 worker 和显式
`*_from_retained_facts` 保留事实回放语义，历史输出不能借此成为当前授权。
`adapters/blender_analysis_session.prepare_domain_revalidation_inputs` 抽出域操作的
现有身份推导；`adapters/bonsai_confirmed_scope_owner.py` 的
`BonsaiScopeObservation`、`BonsaiScopeSession` 与 `BonsaiConfirmedScopeOwner`
负责 capture/context、完整 prior／epoch 比较、成功／拒绝状态保存，以及最终
scope 返回前的 admitted-only exact Analysis 安装／复核。距离的可选
`publication_scope` 单独绑定发布依赖，不改 native source／query／sample 身份；
Body 投影保留完整原成员分片。生产 capture／持续 UI session／IFC provider
尚未接通；完整既有回归已执行：4264 通过、58 跳过、19 失败、10 准备错误。
69 个已接受文件退出后匹配；8 个失败节点在历史／精确父版本复现，其余 21 项
因输入缺失无法检查目标行为，详见实施证据。主目录未集成。

**本地适配发布层已本地验收（2026-12-03）。**独立 JJ 提交
`1a77cfd214eb444aa67ba881e97fba2c3fc84575` 新增本地趋势包与冷暖共用发布校验。
当前 owner 先复核最终 scope，再准备并核对完整事实，然后才构建来源／查缓存；raw
保留原组对、组墙、节点及全场 A/B、四流、覆盖与数值误差收据，processed 默认未配置。
scope 审计须与独立当前 scope／组／墙事实比较，不能用待验审计自证。
该缺陷修复后的独立 43 项和公开 API 拒绝／重建／零工作暖命中探针通过，
SPEC PASS／QUALITY Approved；初评共享范围 162 项与单独原 child control 1 项保留。
三个提交文件逐字节匹配验收快照。Task5 owner 与旧包入口现已本地验收；
Task6 真实当前 IFC／域／图面与感知验收仍未完成，主目录未集成。
下方“候选未验收”为按时间保留的历史，不覆盖本条当前状态。

当前隔离工作线的 `.6e` 模块接缝如下。Tasks 1–5 和 Task 6 原生输出路径已本地
验收；实际 live provider 接线仍开放。

| 模块 | 已接受职责与出口 |
| --- | --- |
| `features/confirmed_analysis_scope.py` | `prepare_confirmed_analysis_scope` 重放当前域确认，完整原组 Body 正面积准入，返回不可变 `ConfirmedAnalysisScope`；不是当前身份的独立采集者。 |
| `adapters/ifc_analysis_geometry.py`、`ifc_local_trend_geometry.py` | 完整选定 Analysis 的只读提取／原 owner 核对与保守墙向、支撑证据准备；现有 F+S runner 复用前者。 |
| `features/group_local_trend_inputs.py`、`group_local_trend_wall_geometry.py` | 完整原组事实和有限原墙 carrier／支撑；未知物理对应保留缺失。 |
| `features/group_local_trend_adaptation.py`、两个 numerics helper | 纯 A/B、四因子与原墙长度积分、节点／等组全场及误差收据，不调用 IFC 或 current owner。 |
| `features/group_local_trend_evidence_package.py` | `LocalTrendCurrentInputs`、包工厂和 `run_group_local_trend_package`；强制 owner 先复核，再比较完整事实，绑定七角色契约与缓存。 |
| `features/group_local_trend_storage.py`（r2 已接受） | 本地趋势专用内容对象池、压缩与逻辑双身份、显式引用路径和缓存端口；saved `/2`、三阶段发布及 capture 共用不可变对象。严格限额、Unicode 标量及文件路径检查不赋予 current 授权。 |
| `features/group_local_trend_publication.py` | 原组对／节点／全场 raw 地址、直接来源链与冷暖共用 `validate_local_trend_publication`；不重算数值核。 |
| `features/current_scope_entry.py` | current owner 前置复核、完整 scope／来源比较、保留原成员分片的 Body 投影及明确 retained 路径。 |
| `adapters/bonsai_confirmed_scope_owner.py` | 持续会话 epoch／prior 比较、观测拒绝持久化、准入后 Analysis 安装及 final scope 准备；实际 capture／IFC provider 由应用提供。 |
| `scripts/design/group_level/run_group_local_trend_ifc.py` | 只读固定源入口，经应用注入的 provider 接入当前 owner，产出保存结果。 |
| `scripts/design/group_level/group_local_trend_saved.py`、`render_group_local_trend_preview.py` | 独立 pin 及已登记的发布时视图身份绑定只读回放。实际 renderer 另记身份；原组对、原组墙贡献、四流节点和全场共同消费保存的米制图面与读数。 |
| `scripts/design/group_level/run_group_local_trend_real_model.py`、`capture_group_local_trend_real_model.py`、`group_local_trend_body_proof.py` | 独立便携 Blender 事务、完整源 Body 三角面及 binary32 转换证明、发布后的原生身份／几何后检查；不写源 IFC。 |
| `scripts/design/group_level/group_local_trend_real_worker.py` | 从新捕获与新确认重验既有空间意图，经 current provider／owner 执行冷算、暖缓存和无缓存重算，释放不再参与计算的临时完整对象。 |
| `scripts/design/group_level/render_group_local_trend_real_summary.py` | 只读独立 pin 的真实发布，生成组／墙／综合／等权方向一致性四张中文 A/B 完整 Body 平面。 |
| `current_scope_entry.py`、本地趋势 owner／发布层及 saved reader 的 `/2` 接缝 | Local Trend 显式请求 `compact_scope=True`，唯一 scope 来源各保留一份原场景和计算场景，保存端能独立重建 `/2`；拒绝仅能由当前 owner 解析的 `/3`。底层 `scope_binding` 默认及显式 `False` 保留 `/1`，Trend 默认逐组交接用 `/3`。 |

方向事实来自既有趋势源；距离使用本核的完整 Body 并集质心路径，没有另接外部距离
发布消费口。raw 的数学派生量仍是主发布结果，包外长表／图面只读它们。features
通过 owner 端口依赖事实，不导入 adapter 或 design runner；Task5 已接受 owner
适配类与旧包门，Task 6 已交付当前源 runner 和固定 pin 的保留读入口，实际 live
接线仍开放。

**本地适配发布接缝实施中（2026-12-03，候选未验收）。**Task 1–3 的本地验收不变。
Task 4 要求 owner 先返回独立复核后的最终 `ConfirmedAnalysisScope`，再由
`prepare_local_trend_inputs(scope)` 准备绑定同一 scope 的事实。准入后的精确
Analysis 安装／重放与最终复核属于 adapter owner；发布层不复制安装算法，
也不接受准备 bundle 改写 scope。拟建缓存入口每次先复核当前上下文，再绑定
完整事实并查缓存；普通无密钥校验和不认证任意重算哈希的分值。旧入口改造与
真实当前 IFC／图面仍未验收，主目录未集成，root 统一执行验收后的 JJ 检查点。

**本地适配数值核已本地验收（2026-12-03）。**独立 JJ 提交
`ae027b4db7cb7e8c399c642a08d284bebc4d95b4` 新增
`features/group_local_trend_adaptation.py`、`group_local_trend_numerics.py` 与
`group_local_trend_wall_numerics.py`。纯核入口
`calculate_local_trend_adaptation(scope, groups, walls, *, euclidean_pairs=None)`
产出不可变的组对／组墙／节点／等组全场 A/B 读数、公共尺度、独立覆盖与向外误差界；
`local_trend_adaptation_recipe()` 可在缓存前绑定固定数值政策。
已知零汇总缺陷经一轮修复，独立 25 项与数学探针通过，SPEC PASS／QUALITY Approved。
初轮宽集 231 通过、1 历史跳过，包含明确记账的只读历史 JSON 定位适配。
有界算术以给定几何事实为条件；包发布、当前入口改造及真实 IFC／图面／感知仍未验收，
主目录尚未接入。下方旧阶段说明按日期保留。

**本地适配事实层已本地验收（2026-12-03）。**独立 JJ 工作线的
`dcc7aad409c7d0852f656ef70ccf818719d363eb` 新增
`features/group_local_trend_inputs.py`（完整原组 Body 并集质心、认证
overall_group_axis、原成员自身高均值和 U/E/C）、
`features/group_local_trend_wall_geometry.py`（不可变有限线／圆载体、规范支撑与
原墙审计）和 `adapters/ifc_local_trend_geometry.py`（原 IFC owner 核对、选定
Analysis、墙向及确认域真实支撑）。共享精确 Analysis reader 位于
`adapters/ifc_analysis_geometry.py`，原 Form＋Scale runner 复用它。
局部已证长度不能代替整墙总长／预算；复杂曲面映射、非凸墙高和缺失来源保持
不可用。独立四模块 139 通过、1 历史样本跳过，SPEC PASS／QUALITY Approved。
数值核、包发布、旧入口改造及真实当前 IFC 域／图面仍未完成；主目录未集成此工作线。

**本地适配实施进度（2026-12-03，部分）。**隔离工作线已独立核验并本地提交
`features/confirmed_analysis_scope.py`（`46994497a8aa3096e850e41df470df9c24653246`）：
先复核当前域确认与失效事件，再按完整原组 Body 投影的正面积交集准入，输出完整
原组的 `metric_scene` 和不可变审计绑定。该快照不能自证当前；业务入口仍须重算当前
身份、保存成功／拒绝携带的会话状态。墙／组事实准备已在上述 Task 2 接受；数值核、
发布缓存与旧包改造尚未完成。[实施证据](project/evidence/group-local-trend-adaptation-implementation.md)
保留具体测试与剩余缺口。下方“设计、未实现”条目是本轮实施前的设计基线；阶段2仍跳过、未完成。

当前工作线已恢复为 `.worktrees/local-trend-adaptation-jj-20261203` 的独立
非 colocated JJ 仓库，精确保留已验收 Task 1 的祖先与原 Git 回退证据。
主目录默认 change 未快照或改写；Task 2 与 Task 3 随后均已独立验收。
任务内已验收书签仅指向独立核验后的提交；迁移本身不代表包功能验收。

**本地趋势适配 R55 的原设计基线（2026-12-02）。**[完整方案](superpowers/specs/2026-12-02-group-local-trend-adaptation-design.md)取代讨论笔记 R49–R54 的冲突算法候选，提出原组离散 A/B 场、显式四因子作用量、原墙唯一预算及沿墙距离积分。B4 域已扣除墙实体，墙筛选须含全部边界环真实结构支撑；`wall_source_refs` 可能覆盖整个相连墙网。当前能力和验收边界见本页开头。阶段 2 仍跳过、未完成，`.6d` 暂缓，`.6f` 和阶段 3 不启动。

**确认region统一运行门（2026-12-02，要求已定、改造未实施）。**用户要求模型级
分析的对象准入资格与查询位置始终由设定好的确认域约束，并评估／推进此前各包接入。该region复用
已有B4围合候选→明确确认→`AnalysisDomain`；原生`IfcSpace`生成／采用是另一路
已有能力，Saved Region存盘／选择不恢复当前确认。自由空间／路径已有精确域
约束；趋势、势、Form＋Scale、Grid及独立欧氏入口尚无统一范围门，不能声称
当前代码已整体满足。拟在模型准备／业务facade／runner、当前缓存读取前核验
来源／平面／域几何／确认与freshness，形成原组准入scope；数值kernel保持只消费
显式输入，`field_core`不加入墙域几何规则。无有效域拒绝模型级运行，不回退全场。
R29已确定正面积跨界家具组纳入且保留完整成员及几何；R30已确定零面积边界接触只保留审计、不进入数值计算。
不能裁片重算PCA或形态。
Form＋Scale／Grid既有完整几何query保护须保留，范围绑定不能简单等同于
`FieldQuery.domain_id`。scope变化重建组对和范围聚合／加工，缓存复用仍需当前
域发布核验；历史产物保留。`.6e`墙参照另保留域内墙与生成围合墙，不扩大被评域。
B4生成／确认是前置准备，不要求自身先有确认域。详见[主清单G0–G5](superpowers/plans/2026-10-26-group-attribution-evidence-field-implementation.md#confirmed-region-scope-gate-20261202)
及[改造草案](superpowers/plans/2026-12-02-confirmed-analysis-domain-scope-gate.md)。
本次只同步设计与现状，不批准本地适配评分或恢复暂停任务。

**阶段 2 跳过与新包排队（2026-12-01）。**用户明确将阶段 2 当前标为跳过、
未完成；已完成子项与历史证据保留，未完成项不自动补勾或启动阶段 3。全空间排列
契约 `.6` 与实现 `.6d` 继续保留为未完成，移除阶段 2 完成必要条件；新增 `.6e`
本地趋势适配包和 `.6f` 视域遮挡包也作为未勾选的设计/完成任务排队。用户单独授权
新独立子 chat 先讨论 `.6e` 设计；阶段 2 整体仍跳过，不恢复 `.6d` 或启动新包实现。
这是排期与门条件调整，没有运行时或接口
变更。详见[当前 checklist 与通过条件](superpowers/plans/2026-10-26-group-attribution-evidence-field-implementation.md#stage2-current-priority-20261201)。
Grid 最终位置保持暂停，Form + Scale 既有交互/实物标定未决保持开放。

**Form + Scale 已本地接入主目录（2026-12-01）。** 原实现历史与 owner 接收
记录均保留；107 份交付文件、当前算法 v3 真实回放及新静态图已独立核验。
主目录原样十四模块回归 **343 项通过**，27 个新增运行／测试／renderer 文件
与 source 仅检出换行差异；公式、默认入口、依赖及共享输出未改。
显式发布接口 v7／算法 v3、Analysis／MassPatch 来源及原组单元不变。
[owner 接收 checklist](project/evidence/group-form-scale-owner-acceptance-2026-12-01.md)
记录验收、回退与最终本地身份。产物留在原 source，未搬到主目录 outputs。
用户于 2026-12-01 已认可当前 v7／算法 v3 两项发布指标的静态原位图。
浏览器交互及实物量尺未完成，`.6c` 保持开放；下方旧接收状态为历史。

**Form + Scale 当前算法真实回放（2026-12-01）。** 原独立 jj 工作区已重新打开指定原 IFC，以显式发布接口 v7／算法 `category-jaccard-and-matched-member-similarity/v3` 准备全部 95 原成员的 Analysis 几何，保留 37 组、666 对、4386 原成员行。冷暖发布指纹一致、暖内核调用为零，无复用穷尽对照一致。新双主指标原位 PNG/SVG、交互页及矩阵使用已认证同源几何和原有固定 0–1 布局，路径为 `outputs/design/group_form_scale_view/category-paired-v7-algorithm-v3-20261201-*`。静态两图已查看；浏览器 file URL 被策略阻止，交互仍未验。历史 v1 图与用户认可单独保留。[真实回放与独立验证记录](project/evidence/group-form-scale-implementation-v1.md#v7-algorithm-v3-real-replay-20261201)记录后续冻结身份；本轮没有新生产层或公式改动，主目录接入、跨型号／有效变体实物定标及 `.6c` 整项仍由 owner 续验。

**Form + Scale 类别件数与配对质量（2026-11-30，v7）。** 显式 `version="7"` 使用 [v7 内核](../features/group_form_scale_v7.py)，为每个原家具组对分别发布 `group_category_count_similarity` 和 `group_paired_furniture_similarity`。两项都是主指标：类别与件数按原组的认证类别和件数显示多重集 Jaccard，已配对家具显示同类一对一配对后的平均质量。两个 design 平面 renderer 均将两项放在首位，交互页切换同一原位轮廓，静态各输出 PNG/SVG，矩阵 renderer 也分别输出两项；色阶固定 0–1，只读已发布值。组对详情保留两侧覆盖件数与已确认的差异最大一对。配对分的分母是可配对件数。已认证的同一名义型号仍优先进入配对，但只有两次原成员出现的 `type_ref`、`variant_ref` 相同，且来源／实例绑定的有效变体证据明确覆盖尺寸时，才可作为身份等价。数值模式会为可配对边请求几何；两侧几何可用时仍比较实测 H／L／W 和源表面形态，冲突通过连续边权降低分数。几何不可用时保留合格身份所支持的 1.0；其他边的几何缺证继续表现为界限与状态。真实 IFC 样本没有合格有效变体引用，不能验证这一身份规则；跨型号配对分仍待更多实物定标。

v7 自有发布量尺与缓存身份；本次 edge/identity/成员配对确认语义算法升至 v3，使 v1/v2 收据失效并重新计算。精确标量分数与唯一成员配对分开发布；同分最优配对保留候选行，不伪称成员对应已确认。缺证保留范围或状态，已知没有同类交集时配对分显示不适用。IFC 入口与证据包共用几何请求，原位图使用同源的原家具投影。较早的真实场景收据属于算法 v1 历史回放；上方 2026-12-01 的 v3 新回放已重新读取 IFC，补齐此前被名义身份短路的几何边。v3–v6 仍可按各版本读回。[实施与回放](project/evidence/group-form-scale-implementation-v1.md#category-count-and-paired-furniture-v7)

**Form + Scale 综合相似度（2026-11-30，v6 试算）。** 证据包通过显式 `version="6"` 复用 v5 类别、族、尺寸与同类形态的决策。独立输出函数 `features/group_form_scale_v6.py` 为每个原组对发布 `group_overall_similarity`。件数或尺寸已区分时直接发布构成分。实际完成的形态复核按涉及的原家具件数扣减。有件数差、全组构成缺证时可给出上限。综合通道保存分数依据、形态状态和参与类别，并使用独立量尺与缓存身份。

结果页、原位图和静态图以构成相似度、家具组综合相似度为主指标，形态证据在组对详情中展开。套用显示量尺时保留部分点值和仅有上限的区别。v3–v5 按原版本读取。该 0–1 输出仍待定标。[设计](superpowers/specs/2026-11-30-group-form-scale-overall-similarity-design.md) · [实物重放](project/evidence/group-form-scale-implementation-v1.md#overall-similarity-v6-trial)

**Form + Scale 类别优先（2026-11-30，v5 试算）。** 专用 IFC 入口绑定来源和原家具实例，分别提供类别与族证据。`features/group_form_scale_v5.py` 先用原组的类别件数决策。同类内优先同族，按有效规格或实测高、长、宽独立计算构成相似度。类别件数已证不同即结束形态路径。类别件数缺证直接复核两侧共有的已知类别。件数一致时，带来源的尺寸规则证明接近后才复核需要区分的类别。形态按类别分别计算，覆盖两组全部原成员时才发布全组分。

证据包以显式 `version="5"` 接入，发布两个独立的 0–1 试算分数及其状态，保留原组对、成员关系和 B/A 方向。结果阅读器、真实地面原位图和静态图使用发布版本和量尺。形态部分覆盖保留类别分与 A/B 成员覆盖。试算策略、原始来源与结果共同进入缓存身份。[实施与回放](project/evidence/group-form-scale-implementation-v1.md#category-first-v5-trial)

**Form + Scale 双指标发布（2026-11-30，v4 试算）。** 专用 IFC 入口用类型关系核实 `OM_Layout.TypeFamilyId`，把族证据绑定到来源和原家具实例。`features/group_form_scale_v4.py` 按真实成员计数和数值请求工作。成员形态相似度覆盖所有原成员，构成相似度先最大化同族配对数，再用形态及实测高、长、宽比较配对，并计入多出的件数。证据包分别发布两个 0–1 组对标量，连同族结论、有效规格结论、成员明细和空间引用。只有已认证的版本化来源及等价数值输入才能跨请求复用。

专用结果阅读器和原位图按发布版本读取。交互和静态视图在同一真实地面投影上展示两个分数及各自状态。v3 保留原默认入口；旧 `/√2` processor 只处理旧量尺。四阶形态试算仍待更丰富的真实样本校准。[双指标设计](superpowers/specs/2026-11-30-group-form-scale-label-priority.md) · [实施与回放](project/evidence/group-form-scale-implementation-v1.md#family-first-v4-trial)

**家具形态稳定性专项，2026-11-30（设计试验）：**`scripts/design/group_level/probe_group_form_scale_shape_stability.py` 重现了现有 Analysis 源面采样受面记录顺序、等价细分及离散转角影响的问题。`scripts/design/group_level/probe_group_form_scale_surface_moments.py` 只读已保存的 Analysis／MassPatch 源面和组对证据，用二至六阶面积矩及连续水平转角替换试算的成员形态距离。两次全场重放逐字节一致，覆盖 37 组与 666 个组对。六件真实家具及 G01 / G02 的等价变更对照验证了数值稳定性。形态关系排序、展示量尺及构成分中的形态影响仍需实物校准。两个读数按真实参照组组织，地面投影负责定位。原型和收据位于设计层。[专项笔记](project/group-form-scale-real-furniture-shape-audit.md)

**家具类型／摆放实例口径修复，2026-11-25（已验证交付）：**用户授权统一修正所有 Form + Scale
展示中的层级混淆。现有内核使用原摆放组与原成员作为分析目标，并未聚类出 37 类家具；
真实保存数据含 3 个名义 `type_ref`、3 种精确的型号数量组合、37 个组实例与 95 个成员实例。
新增 design-only `form_scale_display_semantics.py`，以同一来源下的完整型号引用和数量多重集
产生 T（名义型号）／C（名义组合）目录；G 始终是摆放组实例索引。两个 viewer 与两个 plot
共同消费目录、计数、标签与身份色，补齐真实平面上的名义型号／组合显示。
型号缺失保留未知；型号相同不证明有效规格相同，95 个缺失 variant 不得被目录补成 same。
DF／cF 与尺寸仍是独立连续量，颜色不能解读成分类；保留原 ID、666 组对、4386 成员行、
既有几何数值和逐量状态。计算链另发现 `_composition` 对已知不同型号多重集的假 unknown：
即使有效规格缺失，完整型号数量不同仍足够判 different；同型号但规格不明仍保留 unknown。
该判断修复随 package output／observation／composition scale v3 发布并使旧缓存失效，
不改变形态算法／量尺／采样器。由保存源包重放生成新日期证据及图页，旧证据保留；
真实 666 对预期为 434 different／232 unknown／0 same，其中 98 对由已有型号事实修正。
实现、几何数值逐项比较与交叉独立验收记录在原计划／账本。新鲜全场重放、
保存源无 IFC 重放和独立 renderer audit 均通过。真实平面、结果阅读器与静态四图
已在浏览器查看，T/C/G 标识与连续 DF 量尺保持分离。新产物位于
`outputs/design/group_form_scale_ifc/real37-20261125-semantics-run/`、
`outputs/design/group_form_scale_ifc/real37-20261125-semantics-replay/` 和
`outputs/design/group_form_scale_view/real37-20261125-semantics*`；验收收据位于
`outputs/design/group_form_scale_acceptance/semantics-20261125/`。

**用户纠正后的模型平面叠图交付，2026-11-24：**下方四类统计图技术交付未满足用户
要求的真实模型平面可视化，不能据此声称该目标完成。继续在同一 Form + Scale 工作区，
由 `scripts/design/group_level/form_scale_plan_geometry.py` 认证保存的 Analysis 几何并统一投影；
`view_group_form_scale_plan.py` 与 `plot_group_form_scale_plan.py` 只读已发布结果，
将 DF、构成、原组说明和成员形态／尺寸叠在真实家具位置上。新产物写入
`outputs/design/group_form_scale_view/real37-20261124-plan/`，保留旧图。
以明确选定的真实原组显示已有 pair 值；不求平均组分数、不推断距离、不插值，
不实现尚在设计的新 reference_field 渠道。37 组／95 成员身份、米制世界坐标和
canonical B/A 方向必须可认证，轮廓不能用采样点凸包冒充。视觉验收必需，
实际实现、源几何来源与独立验收续记在同一计划及证据账本。现已只读 raw-cache
source envelopes 恢复 36,744 世界顶点／39,744 源三角，95 个原位轮廓及 70 个孔；
无需重读 IFC。四张 PNG/SVG 与交互平面已生成，独立 SPEC / QUALITY 通过，
源投影坐标差和轮廓对称差均为 0，31 个保护路径不变。Root 实际查看四张成图，
在浏览器切换四模式、G04 参照及 G01 的完整 9 行关系、原成员与放大／恢复，
确认图例在图外且全图保留家具。该平面是保存的家具 Analysis 替身范围，
未增加未保存的墙体；建筑学成立、采样标定与用户接受仍分别保留。

**Form + Scale 包外可视化补齐，2026-11-24（已验证交付）：**完成原任务的四类结果图交付。
旧阅读器仅有折叠 DF 矩阵、所选组对采样图与成员数值表；构成矩阵、全组描述总览和
成员形态—尺度图尚缺。`view_group_form_scale_results.py` 负责只读发布结果的交互 SVG；
新增 `plot_group_form_scale_results.py` 只读旧阅读器内嵌结果并输出独立 PNG/SVG 与来源清单。
两者均位于 design 脚本层，不成为证据包功能，不重新计算指标、读取 IFC 或推断距离。
保留 0…√2 量尺、unknown、未发布对角线和原成员身份；视觉交付与数值/建筑学验收分别记录。
独立 SPEC / QUALITY 通过，逐项核对 37 组 / 95 成员 / 666 对 / 4386 行及 12 个保护文件。
Root 实际查看四类图并在浏览器切换至 G01/G04，完整 9 行随之更新。静态 PNG/SVG 与画廊在
`outputs/design/group_form_scale_view/real37-20261124-figures-v2/`，全组对交互页面在
`outputs/design/group_form_scale_view/real37-20261124-visible-v2/`。这更新了旧版浏览器验收未完成的
状态；采样标定、建筑学解释及用户视觉接受仍是另外的事项。详见原执行账本的补图记录。

**Form + Scale 场目标纠正，2026-11-24：**用户明确目标是证据场，撤回以交互查阅
为终点的 §9 推荐。[研究笔记 §10](project/group-form-scale-context-research-note.md#10-按场目标重写的设计提案2026-11-24)
现提出真实原组锚定的全作用域多通道场：两两比较供底料，按参照 k 组织全部 g 的
形式差异、具名成员尺寸关系及原始欧氏米数；不做组间一对一分配。用户进一步明确
不人为设置任何阈值，前述 ℓ／空间衰减核提案已撤回；不选择邻域半径、最近 K、
相似判线或距离权重。该场结构仍待用户审阅，不是现有五渠道已实现的能力或已定义的
标量支持。数值容差只约束计算有效性。未来 semantic raw 接入仍须补本包来源／成员／
平面准入，复用现有 output／dependency／cache；不修改共享模型或框架。当前代码、
缓存与 666 个 unavailable 空间渠道未变，`.6c` 仍开放。

**Form + Scale 正式输出／缓存规范核对，2026-11-24：**[研究笔记 §10.6](project/group-form-scale-context-research-note.md#106-正式输出及证据包缓存落点规范核对2026-11-24)
明确参照场拟作为新增核心 raw 渠道，保留既有五渠道；撤回聊天中先归入可选 processed
的判断。每个真实参照组 k 发布完整场列，逐单元保留形态／具名尺寸／原始欧氏量及状态。
最终接已有 semantic-output／CacheStore 模型侧缓存；当前代码仍只有普通 `cache_path`
raw receipt，`processed_output=None`，未实现新场或模型侧存储绑定。只更新设计，未改代码。

**Form + Scale 来源纠正，2026-11-24：**用户要求只采样已有 Analysis／MassPatch
替身。现已在原任务工作区完成 `group_form_scale.py`、scene-input／package 和专用
IFC runner：原组／成员身份不变，独立替身 owner 显式绑定原成员；采样保留重叠／
内部源面的面积，H/L/W 表示完整替身范围。接口改为 MemberGeometry、
sample_member_surface、geometry_qualification，算法／量尺／schema／cache 版本同步更新。
不增加布尔框架，不修改共享 adapter 或 room_analysis_model。
[合同 v2](superpowers/specs/2026-11-24-group-form-scale-output-numerical-contract.md)
覆盖下方旧 Body 来源选择；更正后的 122 项专门测试、独立 SPEC／QUALITY、
五成员完整源数组及 640 采样点核对均通过，见[新来源验收](project/evidence/group-form-scale-proxy-independent-acceptance.md)。
历史验收不冒充新来源结果；参数标定、重叠敏感性及全场建筑学验收仍开放。

**实际交付续作，2026-11-24：**新增两个 design 脚本：
`probe_group_form_scale_sampling.py` 从已验收 source envelopes 复建相同输入，
调用现有内核检查 14 种有限配方；`view_group_form_scale_results.py` 只读发布 JSON，
不打开 IFC／采样／测距或重算指标，生成独立 HTML 结果阅读器。
现有 runner 已执行全 37 组／95 成员／666 组对／4386 行并验证缓存重放。
结果页保留具名尺寸／B:A、逐量状态与完整成员解释，数据嵌入及 JS 核对通过；
浏览器 URL 验证受阻，视觉检查未完成。真实距离未输入，空间渠道 unavailable。
详见同一[执行证据](project/evidence/group-form-scale-implementation-v1.md)。
无生产算法、共享 adapter／框架、模型导出或依赖变更。

**Historical Body first implementation accepted locally, 2026-11-24:** the
[implementation plan](superpowers/plans/2026-11-24-group-form-scale-implementation.md)
and [evidence ledger](project/evidence/group-form-scale-implementation-v1.md) own
the work. `features/group_form_scale.py` now implements the numerical kernel
(Task 1: 39 focused tests plus 9 independent controls, SPEC/QUALITY PASS).
`features/group_form_scale_scene_input.py` now qualifies neutral Body handoffs;
`features/group_form_scale_evidence_package.py` publishes five raw descriptive
outputs with 13 explicit parameter sources and the existing raw-cache lifecycle.
Task 2 independently passes 75 focused tests and six additional controls,
SPEC/QUALITY PASS, after closing missing-Body variant qualification and original
distance-member identity findings. Intrinsic outputs depend only on their actual
group inputs. Optional combined raw distance is read only when source revision,
full membership, frame/plane and freshness bind; unsupported semantic distance
ports remain audit-only. No distance calculation is duplicated. The existing
IFC adapter still owns neutral group/unit/placement facts. Task 3's designated-source
runner directly reads saved triangular `IfcPolygonalFaceSet` Body surfaces after
independent checking found native meshing merged near vertices. It keeps all
referenced source vertices for dimensions and records exact zero-area/duplicate
face handling; unsupported geometry remains unavailable. Task 3 and the bounded
Tasks 1–3 scope independently pass SPEC/QUALITY. The tested two groups/five members
match independent full source arrays; all six member rows remain. Root final
regression is 102 focused tests; unchanged shared interfaces retain 186 passing
tests. Real-source acceptance is recorded in the same ledger, separate from the
first rejected native run. Full 37-group discrimination remains untested.
No room_analysis_model/shared framework change was made. Numerical implementation
acceptance does not establish sampling calibration or architectural validity.

**Form + Scale output/numerical contract finalized, 2026-11-24:** the
[v1 contract](superpowers/specs/2026-11-24-group-form-scale-output-numerical-contract.md)
owns five designed channels: `group_description` (original group target),
`composition_comparison`, `group_member_form_difference`,
`member_form_scale_relations`, and `spatial_context` (original group-pair targets).
The [research note](project/group-form-scale-context-research-note.md) retains the
architectural derivation and rejected alternatives. Semantic readings cover form
repetition, variation within repetition, and differing forms with either shared
dimension relationships or size contrasts. Non-repetition still uses the same
outputs; it adds no binary threshold or structural-part attribution. Qualified classification and
fact reuse precede centered/RMS-normalized Body point mean EMD with yaw-only
alignment, then full-mass equal-member group transport. Exact cF/DF are in
[0,sqrt(2)], higher meaning more geometric difference. Member counts stay explicit.
Full Body geometry, rather than sampled points, supplies H and minimum-area
horizontal rectangle long/short extents L/W. Multiple rectangle axes with equal
sorted extents remain measurable; differing co-optimal extents are ambiguous.
All original member-pair rows retain cF, both endpoints' H/L/W and directed B/A
ratios under canonical group-ID ordering, with per-quantity states and sources.
No optimal T filters size rows; DS|F and the second scale optimization are withdrawn.
The contract fixes scales, status/null handling, explicit up/frame inputs, the
uniform yaw-grid approximation, and required reproducible sampling/solver/measurement
recipes without invented K/M/tolerance defaults. Mandatory runtime values and their
source remain implementation inputs; calibration and Body/variant qualification
still need actual validation. Raw/processed remain separate; processing defaults off.
Context references existing distance evidence and does not add support votes.
The design freeze itself did not register a package or change code, consumers,
cache frameworks or model exports. Later implementation is recorded above;
sampling calibration and complete-scene architectural acceptance remain pending.
Analysis trend qualification is not automatic Body-form fidelity.
Member rows are nested explanations; 2D and whole-group configuration stay separate.
Arrangement and Grid final position stay paused; D is unchanged.

**Owner-accepted local integration, 2026-11-23:** full Grid source history and the
position-pause decision are now in the main workspace. Independent SPEC PASS /
QUALITY PASS and owner acceptance are recorded in the [integration gates and rollback record](project/evidence/grid-owner-integration-2026-11-23.md).
Direction D remains complete; final position stays paused. Original D and
position artifacts remain in their retained sibling workspaces, not main.
Package defaults remain raw-only and scene position remains opt-in; the older
Grid IFC design runner still explicitly produces its descriptive B and D.

**User-directed pause, 2026-11-23:** Grid rotation/direction D is complete.
The position metric is not finalized: pause position design, implementation and
visualization iteration, and defer it beyond the final step of the
[master checklist](superpowers/plans/2026-10-26-group-attribution-evidence-field-implementation.md#当前-checklist-之外的远期规划2026-11-23).
It does not block other current tasks and must not resume automatically.
Keep existing candidate code, technical tests and real37 artifacts as research
history. Current v2 measures observed contextual recurrence discrepancy under
declared Grid registrations; it does not establish architectural coordination
or independence. Earlier technical passes do not finalize position semantics.
No implementation, artifact or D changes accompany this status update.

**Subdivision correction implemented and replayed, 2026-11-22:** current user feedback
reopens v1 semantic sufficiency, not the package structure. Within the same
seven Gaussian kernel/processing/runner/test paths, add fixed h=.5/.25/.125
axial one-step comparisons with third-original-root continuation and matched
kernel/window/taper scale; retain whole-bay branch and fixed0--1 publication.
Bump algorithm/processor/scale to /2 and bind new facts/recipe to cached
validation. No raw/atlas/shared-core/API/export/config/PCA/Body/D changes or
single-bay applicability expansion. The owning design and existing ledger's
subbay-production brief freeze the formula, tests and fresh real37 view.
Seven frozen files independently pass SPEC/QUALITY:79focused tests,77fresh
independent tests and1,950scalar fact checks; root affected8file regression277
pass. Strict real37/95members/666rawpairs replay exits0 with raw hit/hit and
processed miss/hit. Fixed0--1 range.007639--.254463; only left-column
G06/G20/G27/G11 select h=.125, other33 values unchanged. Source-bound saved
reconstruction,32protected paths and21v1artifacts pass; raw/D are unchanged.
Root viewed the complete-Body PNG. Delivery is
`outputs/design/scene_grid_relation_ifc/run_20261122_rooted_gaussian_v2/`.
Final independent delivery/docs review and local checkpoint are tracked in
the existing ledger. Dyadic axial resolution remains bounded, single-bay
applicability is unchanged, and no cross-channel D calibration is claimed.
V1 entries below retain their historical frozen-formula/source-verification
scope; user visual acceptance is separate.

**Historical v1 rooted Gaussian integration, 2026-11-22:** the existing scene
position factory/validator gains explicit `rooted-gaussian` dispatch. New
`grid_position_rooted_gaussian.py` owns fixed-Grid point-multiset comparison
facts; `scene_grid_gaussian_position_processing.py` owns ratio/minimum
publication, original source bindings, distinct recipe/scale/cache identity
and complete deterministic saved-fact validation. The existing IFC runner adds
the corresponding fixed0--1 visual/export/manifest profile. The existing atlas
admits only a complete rectangular inventory: fixed spans must fit two copies
(`2abs(tx)<=W,2abs(ty)<=H`), without hard root home-bay selection. No raw
producer, atlas, shared-core, upstream source/PCA or direction-D changes.
Seven frozen files independently pass SPEC/QUALITY (55core/processing and
5runner tests, package A09 shape/rotation controls); affected regression258pass.
Strict real37 replay delivers37computed/95members/666pairs, fixed0--1 range
.046758--.563131, raw hit/hit and processed miss/hit.32protected paths,21old
artifacts and byte-identical accepted D are verified. The existing ledger
records final delivery review/checkpoint; the standalone unconstrained
experiment below is not the final support policy. New delivery:
`outputs/design/scene_grid_relation_ifc/run_20261122_rooted_gaussian_v1/`.

**Existing-algorithm probe, 2026-11-22:** The [owning design](project/group-grid-spatial-association-design.md#existing-algorithm-route-and-executed-rooted-gaussian-probe--2026-11-22)
records a fixed-Grid rooted Gaussian counting-measure successor. The standalone
`scripts/design/group_level/probe_grid_rooted_gaussian.py` has no production callers:
it computes continuous shared finite-domain support, complete signed root clouds,
Gaussian self/cross overlaps and nonzero Grid-span registration, then exercises
an explicitly experimental package-style normalization. It reads saved original37
atlas anchors and writes a new research receipt; no raw/atlas/producer/cache,
dependency, API/export, source geometry, D or retained image changes. Ten bounded
assertions pass, including previous crossing/ordering failures; full semantic,
recipe and production acceptance remain separate from that result.

**Repair validation, 2026-11-21:** The proposed direct Body-share-to-position-mass
handoff fails existing A09 before integration. An exact rotation-only control
keeps area/centroids/pair vectors fixed but changes participation capacities;
normalizing them gives W1 2/9 instead of zero. See the [owning gate and replay](project/group-grid-spatial-association-design.md#conditional-implementation-gate--2026-11-21).
Retain complete Body/support facts, original unit occurrence identities and the
fixed cross-bay comparison direction; the scored participation/rooted formula
requires a new design. No production function, dependency, export, lifecycle,
cached artifact or D was changed. These diagnostics do not execute a rooted score.

**Semantic sufficiency decision, 2026-11-21:** Current peer-bay processing does
not satisfy the original position-output target. ABAB/AABB order blindness and
a finite one-sided jump across an ordinary internal axis are now executed
counterexamples; see the [owning design decision](project/group-grid-spatial-association-design.md#semantic-sufficiency-decision--2026-11-21).
Redesign must address the comparison unit and context construction while retaining
the existing pure solver / package processing / runner boundaries. This audit
changes status documentation only; current source, APIs, dependencies, cached
artifacts and D remain unchanged. Earlier frozen-formula technical passes remain
valid in their scope and do not override this failed semantic gate.

**Observed-peer implementation, 2026-11-21:** The top practical increment
in [the existing design](project/group-grid-spatial-association-design.md#practical-observed-peer-increment--2026-11-21)
owns this bounded continuation. `grid_position_peer_recurrence.py` is the pure
observed-context rooted-assignment algorithm; `scene_grid_peer_position_processing.py`
owns its versioned scalar/null publication and witness validation, reusing existing
authenticated scene inputs/atlas/own-group bindings. The existing factory and
validator dispatch explicit `peer-bay`; legacy defaults/receipts remain intact.
The IFC runner selects it explicitly and draws only published `e_i/2` on fixed0--1,
copying D unchanged. This is centroid-only observed peer/subset compatibility,
not a learned ideal, quality or calibrated D equivalent. Fixed-context continuity
does not establish continuity when centroid bay membership changes; exact-axis/
insufficient-peer cases are reasoned null. No upstream PCA, shared core, room
exports, dependencies or atlas changes. The package handoff uses authenticated
physical covering-cell membership and a versioned, residual-bounded intersection
clamp only for separate solver coordinates; original atlas coordinates/fingerprint
remain intact. Conflicts become reasoned complete-context nulls. Admission policy
is part of processed-cache identity. Saved validation checks source/context and
witness arithmetic without re-solving an optimum. Final affected regression:
179 passed; independent repaired processor/runner: 62 passed. Initial actual37
values match exhaustive injections. Final v2 strict replay exits 0: 37 computed /
95 members, raw hit/hit, processed miss/hit, fixed 0--1 publication, unchanged raw
identity and byte-identical accepted D. Root saved/source/artifact verification
passes, as does independent whole-scope SPEC / QUALITY review for this bounded
increment. The execution ledger records the reviewed bytes and local checkpoint. Delivery is
`outputs/design/scene_grid_relation_ifc/run_20261121_observed_peer_v2/`.
The sections below retain earlier method/research history and do not override
this explicitly restricted opt-in method or close the old global semantic gate.

**Earlier complete-reference research, 2026-11-21:** The
[semantic-preserving draft](project/group-grid-spatial-association-design.md#semantic-preserving-repair-design-draft--2026-11-21)
and [requirements R1–R8](project/evidence/per-group-position-scalar-grill-2026-11-21.md)
record the five-stage boundary, acceptance cards and now-executed bounded
rooted-layout experiment. The standalone research script
`scripts/design/group_level/probe_grid_position_rooted_reference.py` owns only
explicit rational fixtures, independent injection/continuous-vertex oracles,
SciPy comparisons and exclusive new-run JSON receipts; no production caller
imports it. Its 43 cases compute correctly but retain 1/N registration and
all-equal per-group limitations, including continuous phase fitting. A frozen-N0
complete-copy reference can also hide local differences in unused slots.
The rooted candidate is not promoted as the per-group repair; completion
Shapley stays deferred, no production replacement is selected or module changed, and
G0 reference/reading remains open. Fractional intensity cannot substitute for
co-occurrence. Any later accepted solver must reuse scene raw/atlas and
package-owned processing/lifecycle/runner boundaries. No production-source, dependency,
export, shared-core, upstream PCA, actual37 or D changes follow from this test.

**Latest algorithm audit, 2026-11-21:** The frozen solver remains numerically
and specification-correct; individual positional-deviation semantics are
**NOT CLEARED**, so a normalization-only revision is **ON HOLD**. A replicated
distinct strict-interior three-bay control increases the moving group's L1
separation from every fixed group and increases J, yet lowers its local cost
and raw attribution. Increasing output conversion cannot repair this ordering.
This is balanced contextual allocation, not evidence of a coding defect or
architectural-quality theorem. Current modules, raw/cache boundaries, sources
and D remain unchanged; no production replacement is accepted. See the
[semantic audit](project/evidence/grid-position-algorithm-semantic-audit-2026-11-21.md)
for the exact fixture, numerical qualifications and 105 fresh solver/atlas tests.

**Semantic retention precedes repair implementation:** the user requires the
original per-group Grid-relative layout-recurrence meaning, with intergroup
organization, a declared applicable reference and independent D. The
[semantic lock and controls](project/evidence/per-group-position-scalar-grill-2026-11-21.md)
govern candidate selection. The [location-constraint increment](project/evidence/grid-position-location-constraint-repair-design-2026-11-21.md)
has bounded mathematical/tiny-control support as constraint sensitivity, but
has not established preservation of the original construct. Its implementation
recommendation is withdrawn; it remains research-only. Do not redefine the
output or remove semantic gates to fit a solver. Raw/atlas/D, shared core,
production source and actual37 images remain unchanged.

**Production continuation, 2026-11-21:** The fixed exact2**20 public-objective
handoff is independently SPEC/QUALITY PASS on fresh original/reversed actual37
solves (135actualLP each; independent fresh gaps1.37952e-11/1.37561e-11).
Production extraction now follows the accepted atlas: new pure
`features/grid_position_recurrence.py`, new package-owned
`features/scene_grid_position_processing.py`, and local opt-in wiring in the
existing scene adapter/IFC runner. Only processing maps `e_i=l_i+r/N` to
`e_i/(1+e_i)`; the output channel is `centroid_recurrence_discrepancy` on fixed
dimensionless0--1 scale. Raw-only defaults, shared core/storage/model exports,
upstream producers and original D stay unchanged. These are the accepted
production module boundaries. See [acceptance and exact scope](project/evidence/grid-centroid-recurrence-production-2026-11-21.md).
The pure solver extraction is independently SPEC/QUALITY PASS (105solver/atlas
tests and65independent original-model/cold-LP/QP/dual/resource checks). Corrected
package-owned processor/lifecycle is also independently SPEC/QUALITY PASS:
178focused,148adjacent/7historical receipt skips and50independent probes. Its
single validator rechecks atlas admission only for nulls; computed validation
never rebuilds/fits. Runner v2 is independently SPEC/QUALITY PASS (19 tests plus
68 independent checks), accepted at `a5d3d922`. Actual retained delivery contains
37 computed position records/95 members/nine axes/ten bays including four empty
bays, with raw hit/hit and processed miss/hit. The new map uses exact published
values and a fixed0--1 legend; accepted D PNG/SVG/processed JSON are copied
byte-for-byte. The original harness's final receipt serialization failed;
separate saved-only recovery passes without refitting or changing any artifacts.
Independent saved-artifact/technical PNG/SVG review passes; user visual acceptance
is separate. The following research/checkpoint status descriptions through the
per-group research section are history, not current module/API/dependency status.

**Current implementation task, 2026-11-21:** Research checkpoint `e1d3cd3c` is
accepted. The dependent `pozyxqxn` pure-atlas slice has independently passed
SPEC/QUALITY review: 69 focused tests, 39 independent checks and actual37 replay
with canonical delta0. `features/grid_position_atlas.py` validates retained
world3D axes, actual AnalysisPlane/offset, source-local order, complete finite
quad topology and original Body/member/centroid-audit binding before returning
one continuous ordinal-bay chart. It publishes no score and invokes no solver.
See [atlas acceptance](project/evidence/grid-position-atlas-acceptance-2026-11-21.md).
The separate exact-input public-HiGHS v2 experiment now passed the full1482-atom
input handoff but stopped NUMERICAL_STALL after144LP/174.7107s: corrected gap
4.7063863917e-10 exceeds1e-10. Its dual-certificate floor is preserved; a separate
exact2**20 objective-unit handoff is being prepared, retaining original-unit
checks and all gates. Production processing/cache/runner wiring remains gated
on numerical acceptance. Earlier checkpoint statuses below are historical.

## Per-group position scalar — research review, 2026-11-21

The latest requirement is one continuous position scalar-or-null per original furniture group, using one declared ruler and preserving independent D. The [maintained synthesis](project/evidence/per-group-position-scalar-grill-2026-11-21.md) distinguishes the earlier rejected mechanisms from the now-frozen finite-reference research contract: indexed centroid unit masses versus one fractional motif measure copied into every fixed actual bay, L1 costs, closed-boundary multiplicity, `J=sum(l_i^2)+r^2/N`, and `e_i=l_i+r/N`. Its fixed-inventory unique-profile/continuity and exact Cartesian dictionary arguments have passed bounded mathematical preflight; this is centroid recurrence, not physical displacement, full-Body conformity or authored correspondence. A descriptive reference discrepancy does not universally require an independent room domain; opportunity/independence/significance claims do. No production position processor is implemented. The accepted scene raw producer, callers, exports and direction artifacts are unchanged; future package-owned processing can target each original group, superseding the older scene-only scalar restriction.

The subsequent pairwise-feasibility grill establishes that complete equal-weight signed-vector squared matching reduces to linear squared-position assignment for equal-cardinality bijections; no QAP dependency is needed for that control. This equivalence concerns minimizers, not Grid registration error or arbitrary sparse losses. Two-group continuous layout-cost attribution exists but does not equal actual group displacement, and a tested entropy expectation can favor a collapsed layout over perfect recurrence. Production semantics remain open. SciPy was exercised only in the original project's existing Pixi environment; the scene workspace environment lacks it and no dependency was added.

The retained-raw reference audit checked all 1023 nonempty subsets of ten cells: 48 complete-Body-closed subsets, zero disjoint translation-congruent reference pairs preserving cell partitions. The follow-up upstream audit is complete: exact native/capture/bundle/scene bindings cover 37 groups/95 members, but no applicable authored expected positions or independent saved layout correspondence were found within the inspected corpus. Source-family labels are retained facts; FunctionalRole is uniformly chair, including TABLE labels. Current export code chooses bounds-min origins, without authenticated historical build identity; native poses are actual observations, not authenticated authored anchors. Direct OM filtering and canonical-capture preservation are distinct paths; no schema expansion is justified. `placement_rule_profile` remains prose-only. The [durable audit receipt](project/evidence/grid-upstream-reference-audit-2026-11-21.json) records source addresses and bounded negatives.

Complete-Body preservation does not require equal-cardinality closed/congruent comparison patches, and the user did not require actual displacement in metres. The earlier bounded six-group experiment rejected both frozen mechanisms: hard-home-bay capacity matching with exact Shapley has unequal per-group crossing limits; continuous overlapping Gaussian fields penalize identical actual-bay motifs shifted into the finite edge strips. Continuity alone does not validate recurrence semantics. Root replayed three probes in the existing scene Pixi environment; the second was also independently rerun. Full vectors, branch formulas and scoped results remain in the [experiment receipt](project/evidence/grid-position-recurrence-experiment-2026-11-21.json) and maintained synthesis. Those failures are not relabelled by the later finite-reference candidate and are not a general impossibility result.

The finite-reference candidate's first numerical method remains TIME_CAP/unresolved. A separately frozen compact Wolfe minimum-norm profile solver passed all 18 tiny controls and actual independent SPEC PASS / QUALITY PASS: 110 LP calls, maximum fresh corrected gap `4.982680934517703e-13`, maximum measured primal residual `2.220446049250313e-16`. Those controls used the original Pixi NumPy/SciPy environment without adding a dependency; measured feasibility/arithmetic guards are not interval certificates. Independent retained-chart replay passed for all 37 groups/95 members/nine axes/ten cells, including four empty cells, on the source-local 00--11 piecewise-affine chart over `[0,5] x [0,2]`. The ruler is ordinal-bay-fraction L1: roughly 5 m and 6 m sides each become one unit. Exact chart-evaluator bytes/version are bound because equivalent binary64 formulas can change exact breakpoint representation. The 549,822-variable cold real numerical preflight terminated **TIME_CAP / NUMERICAL_UNRESOLVED** after 39 LP calls: 604.7546 seconds at the call boundary, 605.7788 seconds including exit authentication, final fresh corrected gap `0.007663634516 > 1e-10`, measured primal residual `2.22e-16`, and `all_source_bytes_unchanged=true`. Root authenticated/froze that terminal evidence. It is a numerical/resource failure, not model-semantic rejection, and does not erase independent tiny/chart passes. The real limits remain 1,000 LP calls/600 total seconds per solve, at most 39 retained/40 transient profile vertices and the original gap/tolerance and independent rerun/permutation requirements. A separately frozen public persistent highspy 1.16.0 same-model numerical experiment has passed independent SPEC/QUALITY preflight and root freeze and is now running; it changes only the LP handoff in an isolated scratch Pixi environment. No warm numerical pass or speedup is claimed, and the cold terminal result is preserved. See the [durable contract receipt](project/evidence/grid-position-reference-contract-2026-11-21.json). Production processing/lifecycle, output conversion and final position/direction views remain unimplemented/separate gates; no new production score, API, dependency or export follows. Accepted raw/IFC/PCA/Grid and independent D remain unchanged. Visual omitted: this update records checked prose, topology and numerical receipts.

## Scene Grid relation — implemented and independently verified, 2026-11-21

The current implementation work is isolated on jj bookmark `codex/grid-scene-position`, based on the prior two-channel Grid delivery `5d61453f`. The frozen computational contract is maintained in [the scene design](project/group-grid-spatial-association-design.md#executable-relation-algorithm-v1--frozen-2026-11-21).

`features/scene_grid_relation.py` owns the pure scene relation; `features/scene_grid_relation_evidence_package.py` owns source-bound raw publication/cache/status. The raw-only adapter consumes an explicitly current Grid result/sources/contract, validates its source/group/member/Body/plane/query binding before lookup, and publishes one `layout_scene/scene_grid_relation` output. Original Grid/PCA sources stay unchanged; one scene-context envelope binds upstream payload, domain and recipe into shared raw identity. Nodes retain full Bodies and nested six-channel observations; canonical pairs retain endpoint centroids, signed displacement, Euclidean metres and unavailable reasons. They are centroid-anchor relations, not complete boundary relations. Task 1 was independently accepted at `4a30284a03c2`: 157 passed / seven historical fixture skips, SPEC PASS / QUALITY PASS, candidate hashes unchanged. Pure empty-scope calculation is supported; existing nonempty upstream contracts constrain the adapter.

`scripts/design/group_level/run_scene_grid_relation_ifc.py` owns a separate strict retained-raw IFC replay and descriptive position scene/share/occupied-domain view; it copies the accepted direction PNG/SVG byte-for-byte. Independent Task 2 acceptance passed 86 tests without skips and an actual strict Grid/scene hit with kernels/PCA/processing/save forbidden. Real replay verified 37 groups/95 members/nine axes/ten cells/666 computed pairs, unchanged source/input/old-code/artifact hashes and exact upstream raw. The existing Grid kernel, B/D processor and runner are protected baseline inputs. This slice adds no scene score or exported room-model field. Technical PNG/SVG inspection passed; user visual acceptance remains pending. See [implementation and acceptance](project/evidence/scene-grid-relation-implementation-2026-11-21.md).

**Grid two-channel processing (2026-11-20, implemented and independently accepted):**
The accepted raw producer stays unchanged. The package-owned
`features/group_grid_alignment_processing.py` processor now publishes position
imbalance B and paired-direction deviation D as separate `[0,1]` scalar/null
records. Opt-in package wiring reuses shared processed storage and freshness;
the designated IFC runner publishes two full-scene metric views. Task 1 was
independently accepted at `ef2301e7` (60 focused tests and retained-raw replay);
Task 2 at `b4472484b9f1` (682 independent tests and four probes; a separate
historical-runner rerun passed 26). Default package callers remain raw-only.
The runner's explicit `--reuse-raw-cache` copies receipt bytes into a new run,
authenticates current inputs once and requires the existing strict package gate
on both calls; a mismatch cannot cold-compute. Its independent processing-budget
flag defaults to 4096. The selected actual delivery is
`outputs/design/group_grid_alignment_ifc/run_20261120_two_channel_budget16384/`:
37 targets / 74 processed slots; B has 31 whole, four covered and two invalid/null
records, D has 37 whole records. Both fixed-0–1 maps retain the same full Body
geometry/holes, finite source axes and all group labels. The four covered B records
did not pass strict whole-domain geometry proof; they do not prove furniture outside
the Grid. D retains the raw 15 approximate groups. The 4096/16384 diagnostic
comparison and optional 65536 probe retain separate processed identities and
unchanged raw bytes; refinement differences are not error bounds. Implementer
verification passed 165 focused tests, including unique disconnected-Body SVG IDs;
independent final Task 3 review is complete: SPEC PASS and QUALITY PASS, with 32 delta tests and final artifact/source hash checks.
Evidence is tracked in
`docs/superpowers/plans/2026-11-20-grid-two-channel-processing.md` and design
note sections 26–26.2. No upstream potential or exported room-model change.

**2026-11-20 Grid contract execution:** Task A is independently accepted: the
package preflight accepts original/current PCA member-binding schemas without
rewriting sources, rejects conflicts, and requires uncropped full-height Frame
queries before cache/kernel. Independent lightweight acceptance: 23 passed.
Remaining work is tracked in the 2026-11-20 Grid implementation/reuse plan.
Task B is independently accepted (47 tests): the designated runner authenticates
full containers and source/coordinate registration before reuse, while numerical
identity includes consumed facts only; container hashes/paths remain manifest audit.
Task C is independently accepted (45 tests plus independent coordinate/domain
probes): algorithm `/3` keeps trusted named-axis distances outside reliable pair
domains without increasing coverage, gates metre readings on source/placement/plane
trust, and preserves exact point/line Body facts with null area ratios/means.
The strict shared distance parser is unchanged. GEOS robust overlay may snap on
numerical failure; no exact-topology/no-internal-snapping guarantee is claimed.
Task D is independently accepted (71 tests and separate mathematical probes).
`_integrate_direction` canonicalizes the domain before existing Shapely CDT and
triangle coordinates before partition identity. The finite straight skew/nonparallel,
source-lineage, holes and whole-round budget contracts now have durable mathematical
tests; real nonorthogonal IFC acceptance remains separate.
Task E is independently accepted (199 package/shared/kernel tests, no skips).
No production layer was added: existing context/contract/cache/storage preserves
exact-hit skips, consumed-fact invalidation, six states and complete original sources.
Existing generic readback gates numerical use on independent current sources/contract.
Final runtime F (2026-11-20): independent 237 tests passed without skips. New cold
`outputs/design/group_grid_alignment_ifc/run_20261120_contract_acceptance/`
verifies 37 groups/9 axes/10 cells/222 outputs/74 sources, identical repeat-hit raw,
74 original PCA references, all 37 CSV rows and 8 artifact hashes/byte counts.
New overview/focus were technically inspected; original IFC/workspace bytes are
unchanged. This completes the accepted finite-straight package scope, not general `.6b`.

**Grid 当前增量 `.6b.3`（2026-11-19，已完成）：**在现有包入口补齐通用生命周期的
`status/cache_status/cache_key`，复用 `field_core.evaluate_evidence_package_freshness`，
由现有 IFC runner 留存状态；不改计算内核、raw 配方或加工规则。指定 IFC 冷启动、重复命中
和失效回归已记录在 Grid 设计笔记；Form＋Scale 独立暂缓，整体 `.6b` 仍开放。

## Frame target and existing grid seam — clarified 2026-11-18

**Current code map (2026-11-20):** `features/group_grid_alignment.py` owns finite
source-cell topology, full-Body overlap, reconstructible U/V axis positions and
same-PCA paired-direction deviations. `features/group_grid_alignment_evidence_package.py`
owns six independent raw channels, selected-plane binding, source/member/query checks
before cache lookup and the existing raw-storage contract; processing is off by
default. Explicit `output_processor` configuration adds shared processed-cache
reuse without changing the raw contract; `require_raw_cache_hit=True` rejects
before evaluation/save/processing when current sources or the receipt do not match.
`features/group_grid_alignment_processing.py` owns the B common-domain finite-axis
integration and D raw-pair normalization, with independent scope/status/lineage.
`scripts/design/group_level/run_group_grid_alignment_ifc.py` authenticates retained
Body/PCA against the designated IFC and publishes raw/processed JSON, raw/processed
CSV, legacy overview/focus and two independent processed metric maps. Its manifest
binds source/copied receipt bytes, lifecycle hits, recipes and numerical diagnostics.
No new scene type, manager, PCA or room-model export is introduced. Algorithm
`/3` retains `/2` Body partitioning using admitted original-cell unions, preserving true partial
coverage without repeated-clip numerical gaps. The following paragraphs preserve
design history; the maintained note records current execution and acceptance.
The designated-IFC v2 runner verified 37 groups, 222 outputs and 74 retained sources
against 9 finite axes / 10 cells; every channel is computed, unchanged inputs reuse
identical raw cache, and the IFC hash is unchanged. Core: 4 passed; package: 6 plus
1 added regression passed. Actual numerical methods are 22 direct-area and 15
approximate triangle-round results (4096 budget), not certified error bounds.
See [the maintained result/checklist](project/group-grid-alignment-design-note.md)
and `outputs/design/group_grid_alignment_ifc/run_20261119_frame_v2/manifest.json`.
User accepted the displayed designated-IFC v2 overview/focus plots on 2026-11-19;
curved/materially nonorthogonal grids, automatic multi-Grid choice and live UI remain
unvalidated. Overall `.6b` stays open; this feedback is not universal algorithm validation.

The `.6b` Frame package under implementation concerns whole-group alignment to an authored
IFC structural grid/net, including nonorthogonal nets. The existing furniture group
remains the smallest analysis/output subject; cell pieces
and locations remain evidence bound to that group, without new analysis entities
or independent scores. Whole-group directions remain fixed across these pieces.
Direction observations use actual IFC axis curves; constructing interior directions from bay boundaries is
a separate design, outside the current scope. It is not the existing
member-direction `group_frame` consensus. `_native_grid_records` in
`adapters/ifc_bonsai.py` already reads explicit grid/axis identities, U/V/W lists,
ordered curves and world-SI placement; the designated IFC readback found 1 Grid
and 9 axes. Existing `features/column_grid.py` includes orthogonal-frame and
straight-line bay assumptions, so its scores are not an approved general-net
algorithm. This is a business-target/readback clarification only; no executable
package or interface has changed. The [maintained design note](project/group-grid-alignment-design-note.md)
separates direction/position coordination, native placement from derived geometry,
and records 10 verified bays in the current straight rectangular net. Initial
source extraction remains in the [readback record](project/evidence/group-frame-package-preflight-v1.md#current-business-target--user-clarification-2026-11-18).

The follow-up design discussion now treats the group's main and perpendicular
auxiliary directions as one coupled pair. Existing `overall_group_axis` still
exports only the main angle and clarity; recovering the perpendicular companion
expands that same PCA pair without another PCA or independent strength. The user has accepted the
local rules for established two-U/two-V cells: both sides participate, each
occupied piece keeps its local references, and relative-distance weights combine
angular deviations within each family. Original-axis identity prevents split
segments from becoming extra votes. Raw gaps and both complete U/V correspondences
remain available. The maintained note now proposes complete Body-union occupied
locations and uniform area means of explicitly paired local deviations. For
weighted main-to-family gaps a/b, the orthogonal auxiliary gives A=(a,90-b) and
B=(b,90-a); one complete row is no worse in either component, yielding local
min(a,b) and 90-max(a,b), with both rows and correspondence changes retained.
This local unlabeled-pair rule explicitly refines the earlier blanket ban on
local selection. Follow-up discussion confirmed area as an averaging weight
and kept directional deviation separate from bay-position ratios. Whole-group
means require complete geometry and reliable area coverage; partial coverage
publishes covered means and coverage only. General cell completeness and
numerical integration remain open; cross-cell pointwise continuity is not
guaranteed. The first-release scope is reliable source-proven finite-straight
two-U/two-V cells; other cases retain raw facts and coverage states. Acceptance
obligations are listed separately from unexecuted numerical/IFC checks, allowing
item 3 position design to continue. No interface or implementation has changed.
The latest user constraint makes Frame quantities descriptive only, without
invented thresholds, quality/support conversion or assignment. Section 12 now
proposes per-cell, source-identified finite-axis distances and the existing
distance ratio, retaining their occupied-area distribution and spatial relations.
U/V position validity is independent of group-direction validity; equal distance
does not establish centering, and ratios across different reference pairs are
not averaged into a group position. The user accepted the complementary purposes:
bay shares describe distribution among cells; axis distances describe placement
within them. These remain separate observations, with neither quality nor
assignment inferred. Section 12.4 records that acceptance; detailed ratio,
distribution and output choices remain open. Checklist item 5 concerns
dimensional/dimensionless expression, not support.
Section 12.5 proposes a complete footprint/grid overview with per-cell area shares
and spatially bound local distance readings. Retained geometry, validity and rules
allow reconstruction; CDF curves remain an optional derived view, not a required
new output. The user accepted the two-level view and reiterated the furniture
group as the smallest unit; numerical/interface details remain open, with no UI change.
Section 12.6 reconfirms both position observations. The user corrected section 13:
first establish the Grid applicable to the whole group's location, using that one
when known; do not default to every model Grid. Genuine cross-grid applicability
is distinct from an unknown reference. Remainders without established cells are
not automatically classified as outside versus missing data; retain their known
reasons, with explicit finite-reference evidence required for outside claims.
No nearest-axis/grid fallback is added. SourceObject contains level/containment facts,
but AuthoredGrid does not directly certify applicability. Read-only inspection found
no native grid-placement binding; PackageAnalysisContext carries planes, not Grids.
On 2026-11-19 the user accepted the designated IFC's unique Grid as this analysis's
comparison reference. This supersedes the earlier section 13.1 requirement for a
separate local-applicability declaration: no IfcGridPlacement or per-group binding
is needed for the geometric comparison. Record the analysis choice separately from
native placement/ownership, without generalizing to multi-Grid automatic selection.
Section 13.2 keeps groups and known facts but
skips Frame direction/local-position readings without reliable local references;
known zero coverage and valid partial readings survive. Separate near-term and
far-future checklists record implementation authorization versus deferred fully
automatic multi-Grid applicability. The implemented group-level Frame producer
owns this gate; keep it separate from the old region/4-theta column-grid code
or an unused standalone helper. Multi-Grid automation is a later redesign, does
not require human selection and does not block the near-term release; no invented
distance threshold or mandatory separation assumption is added. Section 14 proposes parallel
area/share, finite-axis metres/distance ratio and mean angular-deviation readings
with their own validity/coverage; no new score. Its numerical expression remains
a candidate pending contract closure; item 4's near-term design is confirmed,
with 4.1 recording policy/implementation authorization, not executed work.
This documentation update makes no interface or executable change.
Sections 15/16 propose direct geometry-area computation and constant-gap area
weights, with deterministic triangle-centroid quadrature/midpoint refinement for
varying gaps. Complete-domain rounds publish approximate means and work/termination
diagnostics, not certified error or convergence; numerical limits do not reduce
geometric coverage. Original-group descriptive raw channels carry independent
statuses, with processing off by default and existing cache/freshness dependencies
including the numerical recipe. Do not use the legacy FieldSample projection to
erase valid channels when another reading is unavailable. These are candidates,
without interface changes, implementation or numerical/IFC acceptance.
`_native_grid_records` now retains original curve type and direct-polyline versus
tessellated extraction provenance in existing Grid/Axis provenance; sampled
points alone still cannot certify generic straightness. Existing Shapely noding and
polygonization helpers are patterns only, not a Frame producer.
The 2026-11-19 checklist audit closes item 4 only for the accepted near-term
temporary design and separates engineering-contract gaps from execution checks.
Next specify source/cell admission, then consolidate sections 14–16 into the
numerical publication and independent observation/status/dependency contract.
Business purposes and formulas are already discussed; unrun tests, budget tuning
or field naming alone do not mean those business questions remain unanswered.
Dangling-axis influence is assessed for the candidate cell and proven affected
scope, not just intersection with the occupied furniture piece; isolated contact
does not automatically invalidate a cell. No code or interface changes were made.
Section 17 adds a temporary, source-relative cell-admission contract candidate:
retain the full declared axis inventory and read failures; require exact finite
straight geometry, reliable transforms and original-axis lineage; node actual
intersections and retain all face rings. Positive-length internal residual axes
prevent treating an outer loop as a complete local reference. Proven external
tails/isolated contacts do not; uncertain influence is localized only with source
proof, otherwise relevant Grid admission stays unknown. Keep area, per-family
position and paired-direction validity separate. Successful axis_refs still omit
failed extractions, while Grid provenance now preserves the complete declared U/V/W
inventory, per-axis read result/curve source/type/method/scale, world transform and
placement reliability. Existing uncertainty behavior is retained. Old snapshots
do not acquire these facts automatically. No feature-layer IFC bypass or new neutral type is added.
This closure-based policy is a workaround, with separate far-future G1–G5 for
automatic open-grid/local-axis relations and verifiable source/topology semantics.
These do not block release, invent axes or require human resolution.
Section 18 consolidates the existing evidence-package responsibility map and the
sections 14–17 publication contract: one channel per original-group/address with
structured Grid/cell entries, independent reference/area/U/V-position/direction-
coverage/paired-deviation channels, explicit field units/statuses and method metadata.
Physical coverage and numerical completion stay separate; recipe/domain/budget facts
enter actual cache checks. No new manager, global status or cache framework is planned.
Verified direction seam: `group_trend_alignment_field` supplies `overall_group_axis`
with angle/strength/direction_status/basis/center; potential reads and retains it in
raw `source_envelopes`. Frame uses that same current typed source and
`EvidenceChannelReference`, deriving S=(M+90) mod 180. There is no explicit group
auxiliary-angle output or potential `overall_group_axis` output to resolve through
`EvidencePackageChannelReference`; aggregate/support directions cannot replace it.
Potential activation and another PCA are unnecessary. The source record belongs
to potential raw_output.source_envelopes, one of its raw/processed output ports;
absence from derived outputs does not mean absence from the raw result. Frame
directly reuses this existing PCA source and leaves processing off.
Section 19 now completes the near-term design-draft/static-review handoff; no
material business-formula or publication gap remains within the stated first-release
scope. Whole-contract user freeze and runtime acceptance are still separate. First
validate input applicability/axis inventory/type/extraction provenance and complete
Body facts; then finite topology and local area/position, existing-PCA directional
calculation, source-envelope publication and existing cache/storage, followed by
targeted/IFC verification. No new neutral type, manager, unused selector, output
port or PCA producer is required. component_shape can skip invalid polygons, so
its surviving geometry alone cannot certify whole-group completeness. This run's
Grid reference is explicitly established by the corrected section 13.1; local
source/cell admission and coverage remain independently checked. No executable change.
Actual-input audit (2026-11-19, maintained note section 20) verified the unchanged
IFC, all nine exact finite straight axes, 37-group/95-member PCA source reuse,
and authenticated Body projections with compatible XY. No native Grid binding was
found, but its absence no longer blocks the user-confirmed comparison. The narrow
adapter source-provenance patch is implemented (note section 21):
`test/test_ifc_grid_source_provenance.py` passed two designated-IFC tests for
declaration/coordinate roundtrip and a read failure on one real axis; source hash
is unchanged. Curved-axis/placement-failure acceptance and old-snapshot upgrades
are not claimed. Next build finite local references/readings, consume the selected
Grid in the real Frame producer and retain unknowns where local geometry is
insufficient. This patch does not establish Frame or IFC visual acceptance.

Finite-reference/local-relation implementation is recorded in note section 22.
GEOS pairwise finite intersections share crossing coordinates; split edges inherit
original-axis IDs and polygonize reuses the same labelled nodes, avoiding post-hoc
long-axis intersection mismatches. This is IEEE floating geometry, not rational
arithmetic; no application-level snapping, extension or geometric threshold is
added, but GEOS robust overlay may snap internally on numerical failure. User visual
acceptance and actual curved/general multi-Grid validation remain separate.

## AnalysisContext ancestor and package snapshots — locally verified 2026-11-18

The scene `AnalysisContext` is the single ancestor for package plane selection
and owns exactly one required `analysis_plane`, which is the scene's default
plane. Each `EvidencePackage.evaluate()` and `process_output()` call resolves a
fresh frozen `PackageAnalysisContext` snapshot before producer, processor,
storage, or cache work. When `package_planes` is omitted, the snapshot contains
the scene default; an explicit package plane or plane set replaces that default
instead of merging with it.

Multiple planes are admitted only when the package declares multi-plane support
and the caller explicitly enables it. Empty, duplicate, malformed, conflicting,
or unauthorized selections fail at the boundary. The old unique complete
source-query inference remains only as a narrow migration path when no explicit
context is supplied.

Context selection is not numerical use. A package that ignores the snapshot
keeps the same output/cache identity and bytes across planes, with no projection,
grid, or model extraction. A plane-using package must include plane identity and
revision in its package-owned output, contract, parameter snapshot, or explicit
dependency before cache lookup; the generic cache layer does not infer that use.
The migrated free-space, group-axis, group-distance, output-port, and lifecycle
callers resolve and forward the frozen snapshot through their nested package
calls.

`EvidencePackage` remains a composed execution/publication template and does not
inherit from `AnalysisContext`. Existing `NativePlaneSettings` and
`AnalysisPlaneCatalog` remain native/UI adapter helpers; wiring those settings
to the new ancestor path and `.blend` restart/session acceptance are deferred.
The core is integrated into the default workspace. The
[owner acceptance record](project/evidence/analysis-context-ancestor-owner-acceptance-2026-11-18.md)
records 1,028 fresh selected passes, a separate 215-pass root-path smoke,
independent review and the exact-hash legacy compatibility repair. Earlier
delivery evidence remains in the [verification record](project/evidence/analysis-context-ancestor-verification-2026-11-18.md).
Whole-repository green status and native lifecycle acceptance are unverified;
no remote push or workspace cleanup was performed.

## Model-side cache — Plan B locally verified 2026-11-16

Distance, potential, free-space and Blender worker entries now select the
model-side store through `SidecarLocator` and the package locator helpers. An explicit cache directory wins;
saved IFC/Blend files use the shared model-stem `.order_analyzer` directory;
unsaved callers supply a session-specific temporary root. A failed location
never silently falls back to repository outputs. Existing calls without any
locator retain their established nonpersistent or explicit legacy-flat behavior.

`features/cache_paths.py` owns the model-stem sidecar locator, validated
`CacheAddress`, filesystem containment and immutable `SourceBinding`.
Every address separates source fingerprint, package, output port, raw/processed
layer and result identity. Existing packages use `output_port="combined"`.
Path checks reject symlinks, Windows junctions and other reparse points before
following or creating directory ancestors, and repeat containment checks after
creation. An explicit store root is used directly without repository fallback.

`features/cache_store.py` persists complete entries at
`sources/<source>/outputs/<package>/<port>/<layer>/<identity>/`.
It validates caller-supplied payloads, fsyncs payload and receipt in a sibling
staging directory, rereads both, then publishes through a directory rename that
refuses an existing destination. Windows uses `os.rename`; Linux uses
`renameat2(RENAME_NOREPLACE)`. Unsupported platforms/filesystems fail explicitly.
An existing or competing publication is reused only after full wrapper,
exact payload-byte and package-validator checks. Conflicts preserve existing
bytes; interrupted or losing stages remain outside the addressable namespace.
The existing `evidence_package_storage.write_receipt` supplies atomic JSON
replacement and receipt fsync.

Storage receipts use `cache-receipt/v1`, bind the full address and opaque
package contract, and record payload format, byte length, SHA256, upstream
addresses, completion status and receipt fingerprint. Reads reject duplicate
JSON keys, nonfinite JSON, unexpected wrapper fields, mismatched addresses and
invalid payload integrity. Missing or invalid stored upstreams prevent a hit.
Current package-owned callbacks authorize payload reuse and receive a frozen
contract through `CacheValidationContext`; storage never calculates results,
resolves parameters, imports Blender adapters or selects numerical eligibility.
`CacheEntry.receipt` and callback contracts are detached and deeply frozen.

Source facts persist independently at `sources/<source>/source.json` under
`source-binding/v1`. `put_source_binding` consumes independently verified source
facts; it does not inspect model geometry. First publication creates the file
without replacement, and later publications require unchanged canonical
identity, content fingerprint and external fingerprints before updating only
the locator. Neither locators nor storage paths become calculation inputs.
Distance storage projects the existing factual scene/group dependencies into
its source namespace; the historical calculation contract still binds all
query and repair inputs. Clearance versions therefore share a source directory
while retaining different calculation identities.

Identity locks cover lookup, calculation and publication. Reentrant process
locks coordinate Store instances, and OS locks release after process exit;
timeouts have a typed exception. Catalog/authentication changes use a separate
short lock. `list` and `rebuild_index` derive storage validity and upstream
availability from receipts; they cannot authorize current numerical reuse.
Exact deletion uses the complete five-part address. Missing upstream entries
make downstream entries orphaned without rewriting their signed payloads.

Authentication keys are create-once files under `auth/<SHA256(secret)>/`.
Every entry names its own key domain; `.default_auth_key.json` preserves the
destination default for new publications when migration adds source domains.
Secrets are excluded from public receipts and representations. Migration copies
validated receipt/payload bytes, source bindings and key domains; source entry
locks are released before destination publication locks. Durable lookup
attestations and migration provenance remain separate from immutable payloads
and the disposable index. The narrow `legacy_cache_compatibility.json` profile
pins the reviewed original/current implementation hashes and unchanged
numerical dependencies. Unknown implementations or numerical versions miss.
Legacy candidates use only keys rebuilt from independent current facts; adapters
do not scan arbitrary JSON or accept a receipt's own key as factual evidence.
`manifest.json` records format/producer versions, persisted source bindings and
migration history. It is metadata and cannot authorize numerical reuse.

Closed run logs/checkpoints and settings migrate with their original bytes;
active runs and scratch remain at their current location. Conflicting settings
are retained in an imported profile. Checkpoint consumers still enforce the
accepted route, input, parameter and algorithm bindings before resumption.

All eight Blender UI launch sites pass a model/temporary locator into runtime
jobs. Request/result/log/diagnostic files and terminal journals live beside the
model while Pixi, imports and child working directories use the trusted project
root. Capture verifies portable scene content and external IFC fingerprints
before reusing a canonical source identity; elapsed timing is audit data only.
Relocation changes the display locator while unchanged capture content retains
calculation keys and original result references.

The five group-level CLIs use model-side run/cache locations by default and
validate source-manifest locators against current bytes. Explicit output
contracts remain caller-specific: distance and hierarchy use exact directories,
potential live/replay use parent roots, and modulation allocates a unique run.
Hierarchy retains its complete 37-group input guard and output containment checks.
Each CLI wraps its publication in `run_journal`, recording `running` followed
by `complete` or `failed`; default model-side hierarchy outputs keep that journal
at their unique run parent, while explicit output roots keep it at the exact root.
The B handoff records 786/786 required tests (807.82 seconds), 712 unchanged
frozen file hashes, SPEC PASS / QUALITY APPROVED and exact evidence.
Plan C's semantic publication, distance producers, selected processing and
potential consumers below are locally accepted at
`4edfdb504f48f88612375471f5e9bcc68dcc45ae`. The
[C handoff](superpowers/handoffs/2026-11-15-plan-c-complete.md) records 620
distinct required PASS nodes as 619 original passes plus one corrected-node
pass, with exact deletion and mixed-codec relocation verified. C remains opt-in;
its accepted delivery was pushed at `3f9e6c45`. Intermediate runtime is deferred.

## Package parameters and model-side cache — Plan A locally verified 2026-11-16

The approved [master design](superpowers/specs/2026-11-15-parameter-owned-sidecar-cache-design.md)
has sequential [Plan A](superpowers/plans/2026-11-15-package-owned-parameters.md),
[Plan B](superpowers/plans/2026-11-15-model-side-cache-store-migration.md), and
[Plan C](superpowers/plans/2026-11-15-output-port-and-intermediate-cache.md).
Plan A Tasks 1–4 have accepted checkpoints in commits `bba814f87fda68f1778e5c43c073b797b0d1e24e`,
`8ebe4e5b7e2d7eb2fddc95f5330cfa52befbda02`,
`7f521c903c688885454359f446b260f89505a4d1`, and
`418be9199f73f38443f499549eed4dfcab677933`, after the preflight fixture
checkpoint `9d39d27032752a61ac98c73a1015152d4f48c614`. Final A implementation `92ff7d521415c95d505c2e35eca60781e09b7f96`
passes 533/533 required tests and independent SPEC/QUALITY review; it implements the typed parameter/receipt layer described below. Plan B's implementation
is described above; Plan C's current implementation is mapped below. The [planning delivery record](superpowers/handoffs/2026-11-15-parameter-cache-planning-delivery.md)
owns workline identities, review evidence, recovery and scope limits.
Its 2026-11-16 acceptance audit also fixes required-node/outcome evidence,
real-runner numerical/concurrency checks, fresh-process migration and immutable
stage handoffs; these are execution gates, not new runtime components.

### Task 5 acceptance repair — retained distance adoption and axis readback

The retained IFC distance runner now handles the known pre-A publication
boundary explicitly. It independently rebuilds the legacy untyped contract
from the current authenticated bundle, requires every non-parameter contract
field to match byte-pinned history, and then uses
reconstruct_legacy_group_distance_contract to attest the historical parameter
values with authenticated-retained-bundle sources. The saved contract remains
historical; adoption metadata preserves its origin and calculated/requested
parameter values. A mismatch in query, algorithm, target, source, schema or
artifact identity remains a miss/error and cannot be made fresh by adoption.

The axis distance-modulation runner receives that adopted historical contract,
the independently rebuilt current contract, and the independently rebuilt
source envelopes from the distance loader. Its second saved readback therefore
retains the strict current-source comparison and does not compare a saved
contract with itself. The retained package bytes and all fixed source hashes
are unchanged.

The final A prerequisite also validates saved repair routes against the current
accepted graph (including diagonal guards), current owner accesses, movement
headings, exact arithmetic replay and a fresh route-only geometry check.
Rejected semantic bytes are retained before replacement; retention errors abort
publication. Valid checkpoints still avoid source search. Final complete acceptance passed 533/533 nodes with all 315 frozen hashes
unchanged; independent review is SPEC PASS / QUALITY APPROVED. The earlier
509-node candidate was preserved but not accepted before this repair.

A provides an independent `features/evidence_package_parameters.py` for owner
schemas, frozen effective/calculated snapshots, computation-impact projection,
typed raw/processed lookup metadata, and strict explicit legacy adoption.
The accepted owners are `free_space`, `group-walk-distance`, and
`group-axis-potential`; authenticated free-space lookup verifies the HMAC and
document before shared parameter comparison. Opening variable clearance CLI
inputs is protected by the accepted fail-closed checkpoint guard. A does not
provide the model-side CacheStore, sidecar migration, locking, output-port
split, or intermediate persistence.

B implements `features/cache_paths.py` and `features/cache_store.py` as storage
infrastructure, below package semantics. The model-side root holds namespaced
source/package/semantic-port/raw-or-processed/identity entries, rebuildable
catalogs and separate authentication key domains. Package validators retain
control of contracts, algorithms and freshness. UI run request/result/log files
live beside the model while trusted Pixi/module execution stays rooted in
the repository. Portable source binding and narrowly verified legacy lookup
compatibility address the historical absolute IFC locator and implementation
hash coupling; the retained pre-A bytes and restart gates establish reuse.

C Task 1 reviewed actual accepted A/B and passed the independent B regression
gate. `features/output_port_cache.py` now owns frozen `OutputPortContract`,
`OutputPortRef`, `RawPortPublication` and `PortRun`, exact selected-view binding,
the `semantic-output-receipt/v1` raw envelope and B-backed raw save/load.
Semantic kind and raw/processed layer are distinct; the historical channel
reference `port=raw/processed` and original serializers remain unchanged.
The contract binds exact target/channel pairs, selected parameter projection
and full upstream references. Contract input identity, selected inner payload
digest and outer stored-envelope digest remain separate. Loaders validate the
original inner bytes before decoding, compare independently supplied current
owner declarations, and restrict reuse/warnings to declared selected names while
preserving the full historical audit. Native upstreams retain their owner codec.

`features/group_distance_output_ports.py` supplies the opt-in independent
distance entry points: `euclidean_port_contract`, `distance_port_contracts`,
`evaluate_euclidean_port`, `evaluate_path_port`, `run_group_distance_ports` and
`project_verified_distance_ports`. For current `/3` inputs, each selected
port stores one `layout_scene` registration. Pair IDs use its digest and
the ordered endpoints. The Euclidean registration binds effective scope
state, excluding audit events and route-only facts. Historical v1 inline
registrations and combined IDs and APIs remain unchanged;
adoption reopens an exact B entry through its original owner before projecting
new selected views without producers. Old-to-new target mappings stay in
external adoption provenance. Automatic combined fallback is checked after a
selected miss; invalid historical fallback bytes cannot block independent
hits. Invalid selected entries are retained through B quarantine before only
that missing port is recalculated. Explicit combined selection remains strict.

`features/group_distance.py` shares the original `_euclidean_reading` with
`calculate_euclidean_pairs`; its explicit route-only branch skips that reading
while retaining route/witness/uncertainty calculations. Path receipts bind the
full native free-space address when saved samples are used.
Its recipe binds the existing NetworkX and Shapely numerical versions; restoring
the same recipe selects the original saved version.
The independent path entry also requires repair policy to match the current
bundle and owner snapshot; historical combined readers keep their old behavior.
`adapters/free_space_distance.py::build_distance_free_space_validator` owns
the independent wire/native-request/context and exact-sample comparison;
features never guess a B address from a wire ResultRef. The adapter shares its
sample handoff without reprojecting furniture. A successful check is reused
only for identical payload bytes within the same immutable validator context.

`ProcessedPortPublication`, `processed_port_key`, `run_port_processor` and the
read-only `load_processed_port` in `features/output_port_cache.py` bind the
selected raw reference and exact selected bytes to the existing processor's
effective recipe. The independent current raw contract and owner snapshot are
required before lookup or processing. Existing core processed serialization
validates the inner raw identity, selected payload fingerprint and channel
lineage; the semantic envelope does not duplicate raw geometry. A processed
entry has an exact B dependency on its raw address. Public readers calculate
nothing and retain damaged bytes; the owning runner quarantines a damaged
version before recalculating it. Raw and processed warning comparisons retain
the complete historical/requested audit while only declared selected raw
parameters affect reuse. Failed processing publishes no complete cache entry.

The processed storage envelope `semantic-output-receipt/v2` is reserved for
the three Euclidean proximity recipes with shared global lineage. Its
`euclidean-proximity-shared-lineage/v1` view stores one `shared_lineage`
with `derived_from` and `source_ids`; each output addresses it by `lineage_ref`.
The reader checks these sets against the verified raw port and restores
complete channels. The store checksums the physical bytes. The inner digest
and `OutputPortRef` still identify the full logical v1 view, so Axis and
other consumers need no migration. Existing v1 entries remain readable in
place. Raw publications and group means keep their original encoding.
`features/group_distance_proximity_storage.py` streams the v1 digests with
pre-encoded shared arrays. Only verified, decoded proximity publications
retain the derived reference. A constructed or replaced object calculates
its own. `field_core` preserves an already canonical immutable lineage tuple;
adjacent rows sharing that tuple can reuse the source check only when status
and observation presence agree. Every row still checks its own value range.

`run_euclidean_processed_port` builds the independent Euclidean contract,
reuses or calculates only that raw port, and invokes the existing distance
package processor. It never requests route inputs or path work.
Distance and Axis each create a private `_PortReadSession` in
`features/output_port_cache.py` for one invocation. A successful typed decode
can be reused only for identical bytes, address and validation context,
including the canonical storage contract and, for processed results, the
exact raw reference. The handoff between raw and processed locks still
reopens the stored version. Deletion, replacement and upstream checks remain
visible even when the decoder runs only once.

`features/group_axis_output_ports.py` supplies `bind_port_distance_modulation`
and `run_group_axis_output_ports`. The binder reopens exact raw and processed
Euclidean references using independently supplied current raw-owner and
processor intent. Geometry/member/plane registration excludes route-only
queries only for the known standalone Euclidean schema; the historical
combined consumer keeps its complete query check. The existing numerical
modulation helper consumes the verified processed view and cached pure-axis
outputs, preserving the support-times-proximity formula.
Before cache lookup, the binder materializes adjacency iterables and reuses the
core graph closure/cycle checks plus current/upstream declared-edge checks.
It passes that normalized graph to evaluation, preserving the same admission
on misses and hits without consuming one-shot adjacency twice.

For current distance modulation, `features/group_distance_output_ports.py`
retains two fingerprints from the last successful Euclidean calculation in
this process. They identify the current input facts and declarations, and the
complete raw publication. After checking current owner facts and admitting
the stored dependencies, Axis can skip the numerical comparison only when
both fingerprints match and the dependency is fresh. Reading disk or accepting
a caller's publication cannot populate this slot. A restart or a different
calculation requires a full comparison on the next applicable request.

The pure `axis_potential` port selects no modulation-switch values or distance
dependencies. Expected addresses are enumerated through existing target helpers
without invoking the base evaluator. Optional `distance_modulated_axis_support`
selects the enable switch and depends on the exact pure-axis raw and processed
Euclidean B addresses. These same-package storage edges do not change the
historical package-level graph. Missing/deleted Euclidean dependencies use the
existing channel redaction to return unavailable nonself values and never save
a complete replacement; independent pure-axis results remain usable. Owning
runners retain corrupt versions through B quarantine before rebuilding only
the affected port.

Euclidean output and its modulation exclude route/free-space dependencies. The
explicit intermediate contract remains design only; no concrete stage warrants
runtime adoption or another backend.

## Evidence-package authoring boundary — clarified 2026-11-17

A logical package composes its entry, declared inputs/parameters, numerical
functions, shared publication template, optional processing and existing storage.
`EvidencePackage` is a frozen configurable template, not a required superclass
or a model/cache/UI manager. Its two business methods are `evaluate()` and
`process_output()`; package `run_*` entries own orchestration. Callers prepare
the declared scope with sufficient algorithm context; complete source retention
means all supplied evidence, not the whole model. `ParameterSpec.exposed`
declares eligibility for a future UI adjustment panel; `resolve()` still accepts
valid programmatic overrides regardless of the flag. Semantic output kinds and
raw/processed layers remain distinct; intermediate-stage runtime stays deferred.
The maintained [structure guide](project/evidence/evidence-package-structure.md)
and [authoring template](superpowers/specs/2026-10-30-evidence-package-minimal-standard.md)
record these boundaries and current opt-in A/B/C APIs. No UI or new override
prohibition is introduced by this documentation clarification.

## Package-owned lifecycle — locally verified 2026-11-12

The dedicated `evidence-package-lifecycle` jj workspace starts from `b8a66a65`
on `codex/evidence-package-lifecycle`; the source distance workline is preserved.
The [lifecycle plan](superpowers/plans/2026-11-12-evidence-package-lifecycle.md)
composes package entry functions, existing algorithms and storage adapters with
the unchanged role of the frozen `EvidencePackage` publication/processing
template. A storage adapter is inside the logical package capability, while its
code remains in the appropriate layer. Pure features do not import Blender
session adapters. `run_free_space_package` in the existing adapter,
`run_group_distance_package` and `run_group_axis_potential_package` in their
feature modules own calculation/cache decisions. The small
`features/evidence_package_storage.py` supplies typed raw/processed receipts and
atomic storage; the free-space adapter retains authenticated storage and the
legacy publication identity separately from its revision-normalized content key.
Returned `status` describes the current publication while `cache_status` keeps
the precomputation decision, reasons and actual affected output targets. The
potential input cache key is separate from its output-target publication
contract. Existing evaluate APIs, producer order, formulas/defaults and raw v1
remain the compatibility boundary.

`features/field_core.py` provides separate `evidence-processed-output/v1` JSON
with full payload integrity and exact raw-content binding. Explicit processed
references add a port and processing identity while historical raw references
retain four wire fields. Readers/dependencies select one port without fallback;
decoding does not run callbacks. Saved processed consumption additionally needs
independent current source/contract and recipe context. Independent final review
is SPEC PASS / QUALITY PASS: 353 combined tests passed, with one unchanged
hierarchy test deliberately excluded and covered by the separate 46-pass
retained-hierarchy run. The plan records scope, commands and local checkpoints.

## Symmetric reciprocal processed trial — 2026-11-12 / locally verified

`build_euclidean_symmetric_reciprocal_proximity_processor(expected_target_ids=...)`
in `features/group_distance_evidence_package.py` supplies an explicit processor for
`s=.01+.98*(b-d)/(b-a)*(m+a)/(m+d)`, with complete-scope minimum `a`, maximum `b`
and median `m`. It preserves reciprocal curvature and gives observed .99/.01
endpoints with equal margins. Raw publication/caches and older processors/defaults
remain the existing boundary. Missing/unusable/nonfresh input, constant scope,
nonpositive median or unrepresentable arithmetic must produce no processed value.
`scripts/design/group_level/run_group_distance_linear_comparison_ifc.py` adds
the explicit `--compare-symmetric-reciprocal` mode while preserving its ordinary
two-curve mode. Its plots consume actual processed values on the same
authenticated IFC unions; no geometry/routes rebuild or potential integration.
See the [implementation and acceptance checklist](project/group-distance-decay-development-note.md#对称反比例输出实现与模型测试2026-11-12).
Implementation, independent verification and local acceptance are recorded there.
Independent acceptance passed 173 focused tests, all 666 readings/identities,
312 historical artifact hashes and both actual PNGs: SPEC PASS / QUALITY Approved,
no findings. Root retains the workline for local acceptance; user visual judgment
and later potential integration remain separate.

## User-requested linear-floor comparison — 2026-11-12 / locally verified

The bounded distance trial adds an explicit default-off
`build_euclidean_linear_proximity_processor(expected_target_ids=...)` beside the
retained reciprocal processor. It uses one complete Euclidean scope and
`s=.01+.99*(d_max-d)/(d_max-d_min)`: nearest 1, farthest .01, preserving distance-gap
ratios. Missing/unusable/nonfresh input or a zero span produces no numeric result.
The floor is a trial convention; extrema/scope changes can alter earlier values.
Raw channels, reciprocal behavior and all production defaults remain unchanged.

`scripts/design/group_level/run_group_distance_linear_comparison_ifc.py` reuses
authenticated retained IFC inputs and actual package processing interfaces for
both curves. It exports all 666 raw/reciprocal/linear readings, standalone curves,
same-source plan comparisons and a lineage/hash manifest to a fresh directory.
No geometry/route rebuild, processed persistence or potential integration.
See the maintained [trial checklist](project/group-distance-decay-development-note.md#线性正底座对照试验2026-11-12)
for independent verification and owner acceptance; user visual judgment is separate.
Independent acceptance passed 154 focused tests, all 666 exact formula/raw/
reciprocal comparisons, both actual PNG views and all 302 historical artifact
hashes. SPEC PASS / QUALITY Approved; the trial remains explicit and default-off.

## Opt-in pure Euclidean processed-port trial — 2026-11-12

`features/group_distance_evidence_package.py` adds the explicit experimental
`build_euclidean_median_proximity_processor(expected_target_ids=...)`. It uses
only the complete declared Euclidean scope and publishes relative proximity
`n=m/(m+d)` through the existing runtime processed port; `m` is the scope
median. Unusable/incomplete inputs or a nonpositive median fail closed. Every
processed channel cites all raw Euclidean channels used by the common ruler.
The existing raw factory default, two raw channels, caches and JSON stay intact.

`scripts/design/group_level/run_group_distance_processed_ifc.py` reuses the
authenticated retained IFC loader, processes the actual distance producer, and
renders supplied processed values beside raw metres. All 37 groups / 666 pairs
use one ruler; the source selector never recalculates that ruler. New PNG/SVG,
HTML and compact trial exports do not rebuild geometry or routes. This is
scope-relative display/consumer normalization, without furniture-size weighting,
potential integration, physical attenuation or cross-scene calibration.
Changing scope can change existing pair values. See the bounded
[trial/checklist](project/group-distance-decay-development-note.md#optional-processed-port-pure-distance-trial2026-11-12)
for verification and acceptance; implementation alone is not acceptance.
The bounded candidate independently passed 135 focused tests, full 666-pair
raw/processed comparison and actual PNG/Edge inspection; specification PASS,
quality Approved. User visual assessment remains open.

The user confirmed continuing with this reciprocal as the bounded working rule:
the observed farthest pair need not approach zero; zero is an infinite-distance
limit. It preserves ordering, compresses distant differences and does not
preserve distance-gap ratios. Scope-median selection is explicit and can change
earlier pair values when groups are added. Reuse the unchanged implementation
and retained visuals; this does not select a production default or implement
processed cross-package consumption. See the dated working-rule confirmation
and maintained checklist in the trial note above.

## Evidence-package optional processing — 2026-11-12 / locally verified

The existing `group-distance-decay` jj workline implements the user-confirmed
two-port template in `features/field_core.py`. `EvidencePackage.evaluate()`
continues the required legacy calculation/publication callback and returns the
unchanged raw `EvidencePackageOutput`; its source evidence, cache identities,
JSON v1 and saved channel readback remain the existing boundary.

An optional keyword-only `output_processor` defaults to `None`.
`process_output(raw_output, package_freshness="unavailable")` returns a separate
`EvidenceProcessedOutput`. Missing configuration yields
`OUTPUT_FUNCTION_NOT_CONFIGURED`; nonfresh input skips processing and yields
`OUTPUT_SOURCE_NOT_FRESH`; callback/output failure yields
`OUTPUT_PROCESSING_FAILED`. Each error has no processed channels or usable
numeric fallback. A configured callback consumes only the already published
raw result and immutable declared parameters. Raw-channel references, statuses,
finite data and declared scalar bounds are checked. A separate processing
identity binds full raw content and processor ID/version/parameters without
polluting raw computation identity.

Free-space, distance and both potential factory variants only forward this
optional configuration. At this original optional-processing checkpoint,
adapters, computation kernels and persistence were unchanged and processed
results were runtime-only. The lifecycle extension above adds persistence and
explicit processed dependencies without changing that checkpoint's formulas.
No normalization
default, size weighting or exponent 0.6 is configured; the later trial above
opts in explicitly without changing those defaults.
See [package structure](project/evidence/evidence-package-structure.md),
[minimum standard](superpowers/specs/2026-10-30-evidence-package-minimal-standard.md)
and the [execution/acceptance checklist](superpowers/plans/2026-11-12-evidence-package-optional-processing.md).
Independent verification passed 58 processing tests, 165 core tests and full raw
roundtrip/republication of the real free-space, distance and potential caches.
The accepted implementation checkpoint is `17ab4ec8`; no spatial result changed.
The checklist records actual verification and parent-owned local acceptance;
this architecture entry alone does not certify either. Visuals are omitted
because this change concerns routing/status/identity and leaves spatial results
unchanged.

## Geometry-scaled Euclidean IFC experiment — 2026-11-11

The isolated `group-distance-decay` workline adds only
`scripts/design/group_level/run_group_distance_decay_ifc.py` and its focused
`test/test_group_distance_decay_ifc.py`; no shared contract, public export,
room-analysis-model layer or production default changes. The output-only runner
reuses the existing retained-input fingerprint check, group union geometry,
hole-aware polygon moments, source-envelope/contract builders and secure saved
channel readback. It selects all 666 Euclidean targets from 37 real IFC groups.
Pinned original/derived IFC hashes and an ordered STEP-entity comparison bind
the additive analysis-plane derivative; the added drawing geometry is explicitly
excluded from physical mass under the existing role policy.

Each computed row checks the canonical group pair, centroid references and
coordinates, cached distance audit, camera plane/query and complete channel
address. The experimental formula is
`rho²=trace(area-uniform covariance of union); ell=sqrt(rho_g²+rho_h²); w=exp(-d_E/ell)`.
It reads cached Euclidean distance, never path values; whole-package freshness
still applies. Invalid or unavailable required readings retain status/reason and
null response. The output preserves original distance, scales, q/w and lineage.

Final artifacts live under
`outputs/design/group_distance_decay_ifc/run_20261111_rms_rss_v3/`: CSV/JSON,
selected-source PNG/SVG, an interactive actual-union SVG/HTML with 37 source
choices and 666 pair anchors, and a hash manifest. All source views use the
same absolute [0,1] color scale. This remains an uncalibrated, reversible
experiment; the separate potential trial consumes the processed distance port
only through an explicit default-off dependency and does not mix world-plane
and camera-plane caches.

The explicit, default-off `--compare-reciprocal` mode reuses that authenticated
loader and unchanged `build_decay_rows`. `build_comparison_rows` only appends
`w_reciprocal=1/(1+q)` and `group-union-rms-rss-reciprocal/1`; original `w`
remains exponential. Comparison rows/run use distinct
`group-distance-decay-comparison-rows/1` / `group-distance-decay-comparison-run/1`
schemas. Required-input failures retain null reciprocal values and original
status/reason/lineage. The original default schemas and numeric semantics remain.
Comparison PNG/SVG reuse the same union renderer for side-by-side source plans
and both-curve q scatter. HTML reuses the same 37-source SVG and 666 pair anchors,
adding a labelled curve selector (comparison-only default reciprocal), both
response columns and synchronized formula/legend/tooltips on absolute [0,1].
No source geometry, scale, query, evidence framework or shared API changes.
The reciprocal positive tail is an experimental amplitude choice, with no
universal positive floor or claim of real interaction or objective calibration.
The comparison run lives at
`outputs/design/group_distance_decay_ifc/run_20261111_rms_rss_reciprocal_comparison_v1/`;
the exponential v3 directory remains the unchanged numeric baseline.
The separate, default-off `--compare-sqrt-reciprocal` flag includes both old
responses and appends only `w_sqrt_reciprocal=1/sqrt(1+q)` with version
`group-union-rms-rss-sqrt-reciprocal/1`. Three-curve rows/run use
`group-distance-decay-three-curve-rows/1` / `group-distance-decay-three-curve-run/1`;
the flag works alone. Older modes retain their schemas and numeric semantics.
The same status gate leaves unavailable third responses null. Its PNG/SVG
compare reciprocal and square-root reciprocal source plans plus all-three q
scatter; HTML offers all three curves and defaults to square-root reciprocal
only in this new mode. Actual unions, absolute [0,1] colors, anchors and input
validation are reused. The new run is
`outputs/design/group_distance_decay_ifc/run_20261111_rms_rss_sqrt_reciprocal_comparison_v1/`.
Both historical runs are preserved. Exponent 1/2 is an uncalibrated modeling
choice, with no fixed floor, interaction proof or production integration.
The separate, default-off `--compare-power-06` flag works alone and includes
all three historical responses. It appends only `w_power_06=(1+q)^(-0.6)` and
`power_06_formula_version=group-union-rms-rss-power-06/1` to each row, retaining
the same q, scales, status/null gate and lineage. New rows/run use
`group-distance-decay-four-curve-rows/1` / `group-distance-decay-four-curve-run/1`;
formula metadata includes the fixed exponent 0.6. Older flags, schemas and
selected defaults remain unchanged. PNG/SVG compare exponent 0.5 on the left
and 0.6 in the middle, using identical source unions and absolute [0,1] colors;
the right q scatter preserves all four responses and uses purple for 0.6.
HTML defaults to 0.6 only in this mode and retains four response columns,
37 source choices, 666 pair anchors, filtering, navigation and keyboard focus,
with synchronized formula/version, legend, readout and tooltips. The fresh run
is `outputs/design/group_distance_decay_ifc/run_20261111_power_06_comparison_v1/`;
the three historical six-file runs are preserved. This remains output-only,
uncalibrated and unintegrated with potential packages; exponent 0.6 is a modeling
choice rather than evidence of real interaction or objective calibration.
See the [development note](project/group-distance-decay-development-note.md)
for input lineage, verification receipts, limitations and pending user review.

## Evidence-package saved readback rollout — 2026-11-10 / locally verified candidate

The isolated `evidence-package-structure-e86` candidate is extending the existing
v1 envelope/output boundary with fixed-schema JSON readers and a serialized
`payload_fingerprint`. Existing dataclass validation remains authoritative;
saved `output_identity` is required, and a content fingerprint is checked when
present. Legacy publications without dependencies or fingerprints remain
readable. Computation identity, complete payload integrity, pinned file bytes,
and freshness against a freshly built current contract are separate checks.

The concrete consumer is an output-only, faithful channel readback package in
`scripts/design/group_level/replay_evidence_package_readback.py`. It selects
explicit published channel references, pins artifact SHA-256, compares retained
contracts with freshly built contracts, and supplies a complete dependency
graph before execution. The distance-conditioned potential trial uses this
path as an additive package-owned channel; it does not alter the default
potential publication or choose a cross-package fusion formula.
Before numeric readback, independent `current_source_envelopes` must match a
signature of `target`, `query`, `channel_set`, `cache_identity`, `raw_status`,
`value`, `support` and `source_ids`; package ID alone is insufficient. Missing
context yields unavailable; input/query/plane mismatch is rejected. Outer
`source_freshness`/visualization provenance is audit-only and excluded from
this input signature. The P1 repair is implemented and passed scoped independent
review; the retained replay report records zero errors.
The camera-plane free-space/distance chain and world-plane
potential/trend/geometry snapshots remain separate. Per-channel algorithm and
input tracing reuse provenance, package function/version, `derived_from`,
source cache identities and explicit dependencies; no parallel class tree is
needed. The focused rollout tests and retained saved-artifact replay passed;
the existing core checkpoint `51b8c6e7` is a subset, with no mainline merge or push. See the
[integration plan](superpowers/plans/2026-11-09-evidence-package-integration-cleanup.md)
and [evidence record](project/evidence/evidence-package-integration-cleanup-2026-11-09.md).

Potential saved roundtrip preserves all 4,112 outputs and 37 sources. Exact
reexecution uses the pinned original producer `envelopes.json` order: runtime
source sorting otherwise permutes its historical `per_group` audit list. This
does not change a formula or version. The final retained report preserves the
initial ordering failure and the corrected original-producer-order replay.

## Free-space evidence package — 2026-11-07 / implementation and verification in progress

The authorized package reuses the existing `FreeSpaceField` computation through
`features/analysis_requests.py:execute_analysis_request`. Its shared-contract
boundary is `features/free_space_evidence_package.py`: the
`build_free_space_evidence_package` factory returns the existing `EvidencePackage`,
and `build_free_space_package_contract` declares the existing whole-package
dependency/freshness contract. `EvidencePackage.evaluate(source_envelopes)`
returns the same `EvidencePackageOutput` used by potential and distance packages;
the legacy call remains valid, with optional dependencies available to packages
that explicitly consume another package's published channel.
There is one descriptive derived channel, `free_space`, for every lattice cell.
This does not add a score, clearance channel or room-model field.

One field-scope `FieldResultEnvelope` retains the complete compact
`free_space_run` document once. Cell outputs carry lineage and
`observation.cell_locator` with `row`, `column`, `cell_index` and `result_ref`.
The retained document preserves the original occupied Boolean (`True` means
occupied), all six `FieldStatus` values and all seven `FieldSample` fields;
per-cell projection does not duplicate complete calculation provenance. Raw
sample status and package computation status remain separate.

`adapters/free_space_evidence_package.py:evaluate_free_space_package(scene,
request, cache_directory=None)` owns reusable computation/cache orchestration.
A miss calls the existing executor and compact serializer. A valid hit reuses
the authenticated compact document and package contract, skips geometry/field
generators, and rebuilds the cheap package output projection. Cache identities
bind source, query, plane, domain/scope, sampling and implementation/schema
dependencies. A cache hit preserves its calculation origin; it is not a new
live native observation. The companion
`evaluate_saved_free_space_package(snapshot)` accepts an exact opened result.
The feature module owns evidence semantics; the adapter reuses existing wire
validation and persistence without moving Blender session concerns into features.

`scripts/design/space_field/run_free_space_evidence_package.py` publishes saved
evidence, shared output/contract/status and visualization bindings. Saved
publication compares the retained contract with no independently observed current
contract, so current freshness is `unavailable` and `read_state` is `historical`.
Self-comparison is not evidence of live currentness. The native preview consumes
the same package and manifest and writes PNG/Blend artifacts; it supplies no
replacement numerical truth. Planned delivery is
`outputs/design/free_space_evidence_package/run_20261107/`. Implementation,
tests, timings, native verification, reviews and commit acceptance are tracked in
the [package evidence ledger](project/evidence/free-space-evidence-package-2026-11-07.md);
none is certified by this architecture entry. This work is isolated in
`order_analyzer_free_space_evidence` from base `58fdf846`; prior proxy route-repair
working files are outside the authorized change.

## Directional group-route repair — 2026-11-06 / active experiment

`features/group_distance_repair.py:global_repair_result` is the constrained
continuation over the accepted group-distance baseline. It batches one source
group against all later targets, searches `(cell, incoming_heading)` states on
the observed lattice, and performs exact edge/turn replay only for selected
routes. Screen-approved state transitions are cached lazily in the shared
clearance context and reused across source searches; per-search exact failures
remain separate blacklists. Checkpoints are source-scoped and fingerprinted by
input, baseline, policy, group order, and `GLOBAL_METHOD_VERSION`.

Terminal statuses distinguish an exact route (`exact_route_verified`), missing
access (`proxy_unreachable`), observed topological infeasibility
(`infeasible_observed`), and a still-possible but unresolved route
(`unresolved_unknown`). An unresolved status is never promoted to a pass.
The retained `run_global_full_current_20261106_merged/repair_result.json` now
contains all 666 unordered pairs of 37 groups, each with an
`exact_route_verified` selected route under `global-directional-lazy-exact/3`.
This establishes feasibility of the saved routes under the recorded directional
policy; the experiment does not establish global shortestness. The original
baseline readings remain historical inputs rather than the repaired outputs.

`features/group_distance_evidence_package.py` publishes those saved observations
through the existing `EvidencePackage` / `EvidencePackageOutput` contract. Its
only derived channels are `euclidean_distance` and `path_distance`, in metres.
Path distance decomposes into source centroid offset, the selected free-space
polyline, and target centroid offset; endpoint offsets are metric-only. Free
space remains an authenticated input dependency and exact ResultRef, without a
third channel or a duplicate sample field. Source envelopes retain the selected
witness, raw readings, dependencies, plane/query context and retained-result
reference. Saved/bundle dependency or pair-scope mismatches are rejected.

`scripts/design/group_level/run_group_distance_evidence_package.py` publishes a
saved repair without repeating graph construction or search. It writes the
two-channel output, common package contract/status, input and visual file
hashes, and a manifest mapping pair identities to native Blender collections,
objects and timeline frames. Retained-publication freshness does not assert
live-scene currentness. Per-pair Blender views distinguish Euclidean straight
lines, selected clearance routes and metric endpoint offsets. This delivery
lives in sibling jj workspace `clearance-proxy`
(`order_analyzer_free_space_distance_bridge_proxy`); main-tree integration is
separate. Acceptance commands, actual candidate hashes, artifact locations and
known limits are recorded in the existing distance evidence ledger.

## Analysis board workline — 2026-11-04 / core independently accepted

The free-space baseline is now backed up at `codex/free-space-cache@origin`
(`d08cd0eb`). The approved next increment is the [persistent board design](superpowers/specs/2026-11-04-analysis-board-design.md),
[implementation checklist](superpowers/plans/2026-11-04-analysis-board.md) and
[delivery ledger](project/evidence/analysis-board-2026-11-04.md). Task 1 implements
`blender_addon/order_analyzer_ui/board.py`: a strict saved descriptor on a stable
Empty, explicit external ResultRefs with independently retained identity/backend
expectations, historical restoration and unavailable/hidden failure behavior.
The shared hidden result mesh is built in scene units; a child applies a
slab-relative Z offset and per-object categorical materials. Exact source reuse
also requires the stored native scale. `palettes.py` provides sampled cividis,
viridis and magma plus finite numeric display mapping; its source license is
retained in `PALETTE_LICENSE.txt`. Shader colors convert sRGB at the native handoff;
the addon imports no Matplotlib. Overlay retains its API with finite lift and SI
unit conversion corrected. Task 2 connects runtime publication to
`board.attach_result`, historical load and explicit saved-result selection to
`restore_boards`/`select_result`, and the existing Analysis Results panel to
display-only style controls. Board/source, mesh, material and node ownership roles
are excluded from physical capture; the depsgraph guard recognizes those roles
while ordinary source-material edits remain factual updates. Runtime observes
actual scene scale changes before the neutral Scene-update path, invalidates
Domain currentness and restores board presentation historically at the new scale.
Datum-free legacy results retain a hidden result-only display with an explicit
unavailable-board message. `build_display_fragments` projects meshes through
`geometry_views._project_to_plane` in the selected plane-local frame, clips there
and transforms fragments back to world SI, preserving polygon holes and area.
Focused integration acceptance passes 410 affected tests after independent review
fixes. The restored-board depsgraph path recognizes owned presentation resources
without runtime handles, addon re-registration handles missed scale changes, and
the Boolean free-space panel no longer presents inert numeric range controls;
saved-result selection is limited to explicit board entries. Portable Blender 5.2
native acceptance has also passed for actual S3 attachment, hidden-source/shared
mesh placement, palette/opacity changes, save/reopen restoration and historical
status. Keep calculation plane, source/cache truth and historical display state
separate; ordinary source materials remain factual updates.

## Free-space prerequisite workline — 2026-11-04 / independently verified

The independently verified 2026-11-04 baseline used the isolated `free-space-cache`
jj workspace at `D:/PROJECTS/understandOtherPackage/order_analyzer_free_space_cache`.
That workline restored the camera/capture/request/session/addon dependency closure;
the main-tree absence statements below remain historical context. Current owner-root
availability is recorded by the [integration plan](superpowers/plans/2026-11-17-abc-owner-integration.md)
and actual source/tests. The independent Task 0 baseline is 507 passed (33.84 s), with one
installed-dependency warning; it is not new-feature acceptance.

Use [verified-agent-workflow](../skills/verified-agent-workflow/SKILL.md) and the
[current checklist](superpowers/plans/2026-11-04-free-space-prerequisite-checklist.md).
Reuse `bonsai_analysis_plane` for native drawing identity, `bonsai_space_authoring`
for slab datum, `analysis_requests`/`geometry_views` for finite-band projection,
and the existing result wire/session for persistence and current reads. Slab datum
wiring and inclusive participation audit are independently accepted (Task 3:
`3faec84f`). Task 4 adds content lookup in the session after canonical capture,
binding, datum, domain and support validation but before legacy proxy activation
or projection. It reuses the complete result wire and serializer for a fresh
current-job publication; the distance kernel is outside this workline.

Task 4's implementation boundary is `blender_analysis_session`: pure validated
scene preparation precedes a content-addressed disk lookup, and misses retain
the existing activation/request/display generation. The fixed CLI supplies a
persistent workline cache under `outputs/blender_analysis/content_cache/v1`.
Content excludes job/request IDs, declared display metadata and plane audit
revision while including physical facts, exact domain/selection, query/datum,
rules and implementation versions. `analysis_requests` retains its strict
revision-sensitive semantic identity through a shared pure identity recipe.
Hits reconstruct current request/query/support/binding metadata through the
existing sample serializer, preserving calculation provenance and its origin
ResultRef. Current reads still require independent native observation of the
new publication. Task 4 is independently accepted at `ea4fe375`: 416 checks
passed, with additional fresh-process generation-boundary and failure probes.
Actual native S3 first/repeat publications now independently pass. The repeat
reuses the exact first content key and calculation origin, and all 24,442 cell
values/statuses match. A separate fresh-process replay forbids all six generation
boundaries and produces the same repeat result bytes without changing its cache
file. This replay proves reuse, not native currentness. The actual 0.2 m variant
misses a distinct key, and restored ordinary Start at 0.1 m hits the original
key and first calculation origin. Independent four-run reconciliation preserves
every stored first/repeat/restored cell value/status. The scene sampling property
was never changed; the variant uses the supported runtime request API, without
accepting the separate broad UI sampling callback.

Task 5's 24,442-cell native run exposed a separate codec scaling defect:
serialization and validation repeatedly traverse large shared provenance for
each cell. An independent bounded 1,024-point probe counts `4*N+7` shared
payload visits in serialization and `N+2` per validator. The isolated
`free-space-wire-scale` workspace (base `ea4fe375`, change `kopsuxvo`, frozen
revision `662f8814`) supplied the independently accepted session/wire correction,
now integrated into this checkout at `a19bfc85`. Exact core Field-owned metadata is detached
once; generic mutable samples retain per-evaluation detachment. Cache rebinding
owns its document once and reuses core metadata overlays. Strict validation
uses one normalized document and private shallow sample views while retaining
every cell/ref/delta/identity/fragment check, defensive public decoding and the
original successful validator return identity. Wire versions and exports stay
unchanged. Independent affected regression passed 866 tests with one existing
skip; separate scale, seven-field/six-state parity, alias and malformed-input
probes passed, with specification and quality verdicts PASS. Refreshed native
23-resource evidence passed in `native-codec-scale-preflight.json` and
`task5-independent-codec-scale-preflight.json`. Actual field and identical-input
cache acceptance now pass at the retained native publication instants. The original
native job was cancelled normally after about 41 minutes without a result;
its request and logs remain historical evidence. No worker stack was sampled,
so this finding does not identify its active instruction or sole bottleneck.
Independent correction review reproduced and then verified rejection of
pair-list provenance coercion and Mapping-subclass provenance/query lookup
hooks. Their regression coverage is part of the accepted normalized-validation
correction. Evidence: `task5-wire-scale-scope-probe.json` and the independent
wire-scale final review under `outputs/design/free_space_prerequisite/verification`.

The actual 0.1 m S3 field has 14,047 established known-empty samples, 7,023
established occupied samples and 3,372 outside/null samples. Unknown sources and
geometry failures are empty. The necessary actual source/domain/result plan
alignment view independently passes and was delivered inline. Thin source
outlines include above-band context; they do not define occupancy. Known empty
does not establish walkability or clearance. The exact-result reading guide's
current and historical blocks pass on the actual repeat publication, including
all seven sample fields and seven identity/currentness refusals. Conditional,
unknown, invalid and not-available samples are unobserved in this actual run
and remain covered by synthetic tests. See the current acceptance summary in
[the evidence ledger](project/evidence/free-space-prerequisite-2026-11-04.md).
Actual four-run and final whole-scope specification/quality verdicts are PASS,
with no product gaps. Local acceptance is `9ff90182` (change `qurnkros`, parent
`a19bfc85`); Tasks 0–6 are complete in this isolated workline. Current acceptance
bookkeeping is change `qpslwnyq`. The main and distance workspaces are not
integrated by this delivery; no push, merge or distance execution is implied.

Task 1's native lifecycle and matrix correction are independently accepted
(`a951c761`). Native creation/reuse/update, non-unit scenes, recovery and save
have been observed. Save/reopen retained the managed IFC marker, GUID and SI
height; ordinary native import omitted the camera object and initially ensure
rejected that missing link. The bounded managed-restore correction now restores
the camera through the official importer inside one owned recovery event,
retaining the same annotation/GUID and creating no duplicate drawing. Independent
restore acceptance passed at `ca47cb83` (306 passed, one existing skip), including
audited native same-GUID restoration and partial-import rollback. Restoration is
separate from cache behavior.
`adapters/bonsai_analysis_plane.py:ensure_native_analysis_plane(*, elevation_m,
project_global_id=None, camera_guid=None, storey_ref=None,
query_kind="whole_height_projection")` finds exactly one native
`IfcAnnotation(ObjectType="DRAWING")` through `OM_AnalysisPlane` ownership
(`Owner="order_analyzer"`, `Role="analysis_plane"`, `Version="1"`, matching
`ProjectGlobalId`), or creates it. Explicit existing GUID/project identity must
match that owned drawing. The public elevation is world metres; native creation
places the exact camera before class assignment, and updates retain GUID/object
identity through `Drawing.sync_object_placement`. Non-unit Blender scenes use a
camera-scoped SI handoff to the installed metre-based Surveyor before its native
georeference conversion. Ownership writes and updates use owned native
transactions and the existing snapshot/recovery boundary, now retaining camera
pose and Bonsai placement checksums. Duplicate ownership/native links, wrong
project, invalid/tilted pose and unsupported exact-section orientation reject.
`create_native_drawing` retains its ordinary defaults, adding optional
`elevation_m=None`, `managed=False`, and
`query_kind="whole_height_projection"`. The addon's explicit New action calls
ensure with its existing elevation property (initial default 1.6 m); adoption
and refresh keep their observed pose and GUID-based revision behavior. Static
IFC DRAWING annotations gain the existing `drawing_camera` role so both physical
inventory paths exclude them, while ordinary annotations and name lookalikes
retain their existing roles. Live native-camera and owned-helper exclusions stay
in use. Unit tests cover real IFC transaction/property-set/serialization behavior
behind synthetic Blender seams. Loaded-byte/resource preflight has passed; the
combined current S3 datum/domain/field view and actual field/cache acceptance
remain Task 5 checks. Managed
native reopening and restoration have already passed the recorded lifecycle gate.

The existing exact result/sample interfaces and current-versus-historical
observation requirements are documented in
[Reading an exact free-space result](free_space_result_reading.md).

## Free-space query clarified by the user — 2026-11-03 / existing capabilities audited

Task 2 is independently accepted and committed (`e02d899b`). It wires `ground_to_analysis_plane_band` to
the selected slab's verified horizontal upper surface, using plane-local bounds
`(datum_z_m - plane.origin[2], 0)`. `AnalysisRequest.height_band_datum` retains the
full immutable receipt in request identity and result serialization. The live
session checks that receipt against the frozen captured project, exact slab and
storey identities, containment, five-field SI mesh digest and recomputed top
before any occupancy execution. Generic direct finite bands remain datum-free;
whole-height and absolute-world-Z section queries remain independent. Numerical
regressions establish this wiring; actual native datum/plane alignment remains
Task 5 evidence.

Current task semantics are floor-upper-surface → analysis-plane-height physical
mass projection, restricted to the projected confirmed domain. Object scope
includes boundary contact; known occupied cells still require positive-area
intersection. The exact plane section is a separate retained query interface.
The recovered UI already offers `ground_to_analysis_plane_band`
(`blender_addon/order_analyzer_ui/__init__.py:_make_analysis_request`), and
`features/analysis_requests.py:_occupancy` uses the existing
`geometry_views.plan_projection(..., height_band=...)` before constructing
`FreeSpaceField`. At that audit the UI assumed world ground Z=0; Task 2 now uses
`adapters/bonsai_space_authoring.py:resolve_slab_datum` as its selected floor
lower bound. Task 3 now passes the existing qualified plane-local domain polygon
to `_occupancy`, which intersects each selected physical footprint with the exact
shell and holes. Immutable `projected_domain_participation` provenance classifies
`inside`, `crossing`, `boundary_contact` and `disjoint`, with exact intersection
area, selected geometry refs and original-owner/substitute coverage. Each selected
proxy is audited once for its full represented owner set. Contact participates in
the source audit with zero occupied area; disjoint and contact-only geometry are
omitted from the field inputs. Factual `selected_records` and physical source
inventory remain intact, including accepted-substitute conditionality. Exact
boundary/support exclusions, nonphysical sources, legal-empty height/section
queries and unresolved geometry carry explicit reasons with an unevaluated domain
relation when no qualified footprint exists. Failed geometry remains unknown and
the existing trusted-support checks remain in force. No buffer or tolerance-based
area inflation is applied; FreeSpaceField retains its positive-area cell rule.
The executor's existing backend file hashes now include `analysis_requests.py`,
so these semantics change the content identity without changing the result wire.
The historical distance-run S3 input explicitly declares `whole_height_planar_mass_patch`,
`height_band=null`; that run is not evidence for the clarified query. The earlier
support-binding diagnosis below is an audit of another supported scope mechanism,
not the prescribed solution. Eleven existing UI/request/projection/slab/domain/
section checks passed in Pixi in 5.55s at the original audit. Task 3 independent
analytic acceptance passed; fresh S3 visual validation remains open; see the
existing distance checklist.

## 当前任务：选区纠正 — PRIOR S4 SUPERSEDED / INTENDED S3 CONFIRMED / CORRECTED UNREACHABLE RUN RETAINED

**2026-11-03 current intent correction:** 用户红线选择右侧家具大厅和左侧连接通道。原窄 S4 及 `group_distance_ifc/run_v1/` 的 666 outside 仅是历史错误选区结果；其确认执行记录保留，但选区身份不再代表当前意图。worker/reviewer 已由实际源识别候选 S3（207.24092382549588 m²，37/37 组相交），`.18.C1` 完成；原请求因 A22 斜墙 residual 3.4968646007715876 mm² refused；owner 已选择既有 per-request `aperture_residual_tolerance_m2=1e-5`（10 mm²）策略，prepare 后的 fresh confirmation 已 accepted/active，面积及零孔 shell 不变。A22 保留 `above_area_budget=true`、`significant_residual=false`、`scenario_closed=false`，独立 opening budget `1e-6 m²`（1 mm²）不变。依据[既有 residual policy](project/evidence/d6-inner-space-residual-tolerance.md)，无 global/default/schema 改动、几何修复或 closure override；新请求的 manifest/result binding 已于 `domain_correction_inspection/confirmed_domain_manifest.json` / `confirmed_domain_result.json` 冻结，session revision 1 的 `user-red-outline-s3-20261103` action 记录用户明确选区，旧 refusal 保留；`.18.C2–.18.C3` 完成；实际 `run_v2_corrected_domain/` 为 37 centroids inside、666 Euclidean computed / 666 hybrid unreachable/null / 0 routes。343 occupancy 保留 slab，21,064 established occupied + 3,378 outside，graph nodes/edges/searches 0。`run_v2_corrected_domain/preview/index.html` 已交付，`.18.C4/.18.10` user review 和 `.18.8` 有用真实路径验证仍 open。S3 inferred floor support 尚不具备 occupancy exclusion 资格，不得排除 slab 或更改高度策略；本轮 whole-height occupancy 实际阻断所有路线。实施延续见 distance plan `.18.C1–.18.C4`，`.18` 仍 open。

**2026-11-03 historical free-space investigation (before Tasks 1–4):** Existing whole-height inspection explicitly carried the historical `excluded_support_slab` scope into `run_free_space_field_inspection.py`; it did not obtain free cells by choosing a height band. The general seam was `bonsai_live.validate_support_binding` → `blender_analysis_session.execute_live_analysis` → the exact domain-support/member exclusion in `analysis_requests` and `neutral_scene_views`. A validated specific support changed request-local interior occupancy while retaining factual sources and geometry; an absent or stale binding excluded nothing. `evaluate_domain_request` exposed support candidates/binding only for authored IfcSpace, returning `support_status=not_applicable` for inferred wall domains such as S3. Historical B3 identified the same slab GUID, but its IFC hash and domain differed and could not supply a current binding. Full result serialization, atomic writing and exact ResultRef/sample reading existed; content-key cache selection and downstream reuse were not yet connected. Request semantic identity included plane revision. The isolated `free-space-cache` workspace then used parent `9c0b024b`, before the six-file path-band draft. Six existing support/identity/result-reader checks passed under Pixi (3.58s); this was not a new S3 run or user acceptance. Current accepted cache behavior is described above under Task 4; the [distance implementation checklist](superpowers/plans/2026-11-03-group-distance-module-implementation.md) remains a separate workline.

2026-11-02 用户确认所有分析范围来自选定墙体围合区域在选定相机分析平面上的投影。任务工作区 `order_analyzer_group_distance` 已恢复并核验 sibling `order_analyzer_spec008` 的有界实现闭包；原主工作区尚未集成。Spec008 有 2026-10-19/20 disposable 验收，但实际实现文件未包含在其当前 jj revision，恢复已按实际磁盘 bytes/hash 记录，不能按 revision 宣称已恢复。

复用链：native drawing camera → `AnalysisPlane`；选墙 → 原 B4 / `domain_handoff` 显式确认 → shell/holes 的 WORLD SI support mesh → `AnalysisRequest` 在选定 camera plane 投影。指定 IFC 的 S4 墙域确认已在隔离任务工作区的 S4 产物中完成，manifest/result 绑定和源字节已复核；该确认尚未宣称已安装回主树。不要将 support vertices 预变换成 camera-local 后再投影。B4 structural frame 与 camera frame 分别保留来源身份；倾斜按既有能力拒绝。无确认域时，不能用楼板、家具 bbox、旧网格或画布顶替。计划与执行证据见[前置计划](superpowers/plans/2026-11-02-wall-domain-camera-prerequisite.md)。距离 kernel、IFC runner 与 output-only renderer 已在隔离工作区实现；`.17` readiness 已冻结，原 S4 的历史完整结果是 666 Euclidean computed / 666 hybrid outside / 0 routes，`.18` 保留有用真实路径与用户视觉验收。下列 PENDING 描述继续指原主树部署状态。

**Owner integration — 2026-11-17:** The cumulative A/B/C source includes the recovered request, camera, live-capture, session, Space-authoring and addon dependency closure. The [integration plan](superpowers/plans/2026-11-17-abc-owner-integration.md) records verification and owner-root promotion separately. Earlier ABSENT/PENDING descriptions refer to the original root deployment; historical native acceptance remains bound to its recorded workspace and bytes. This integration does not claim fresh native Blender acceptance. Native identity, height, shell/holes and recovery requirements below remain binding.

## Spec008 Analyzer workflow completion — DESIGN / IMPLEMENTATION PENDING

[Spec008](../specs/008-analyzer-workflow-completion/spec.md) / [plan](../specs/008-analyzer-workflow-completion/plan.md) record the 2026-10-19 workflow completion design. These are the workflow design requirements; source presence and native acceptance are distinct. The recovered dependency closure is included in the cumulative A/B/C integration, with integrated verification tracked separately. The inspected workflow baseline is sibling `order_analyzer_spec004_delivery` (`spec004-delivery@4b332704`, actual file bytes also require verification); the original pre-integration root lacked its addon/request/live-session dependencies. `workflow007@1a271593` has an unresolved `features/analysis_requests.py` conflict and is not the integration baseline. The owner integration reconciles that recovered closure in an isolated jj workspace without overwriting unrelated work; it does not replace the recorded native correctness gates.

Planned ownership: the addon owns explicit drawing-camera create/adopt/refresh and Space confirmation; `adapters/bonsai_analysis_plane.py` reuses `CameraBinding` and `AnalysisPlane`; `adapters/bonsai_live.py` retains canonical source, storey and structural-context qualification; one narrow planned `adapters/bonsai_space_authoring.py` translates the exact frozen B4 shell/holes into native profiles/extrusion and coordinates transaction recovery. Plane and Space get only thin composition bindings, with native identity/geometry authoritative. Base elevation, B4 cut height and extrusion height remain distinct. Storey height comes from an explicit traceable authored quantity or manual entry; selected slab base is its unique horizontal upper surface. Tilted/multilevel unsupported inputs reject explicitly. Existing B4 service/reducer, both wall modes, candidate UI and diagnostics remain authoritative.

The inspected native `Spatial.set_space_representation_from_polygon` uses only the exterior ring; Spec008 therefore plans `ShapeBuilder.profile(..., inner_curves=...)` before native extrusion/representation assignment. Seed-only `bim.generate_space` cannot satisfy this contract. Exceptions in native `IfcStore.execute_ifc_operator` finalize undo bookkeeping; they do not establish automatic atomic rollback. Exact identity return and fault-injected IFC/Blender/history recovery are release gates. Furniture participation must reach group/affordance/trend consumers through the shared policy while retaining physical occupancy. Existing AnalysisRequest/Field/result persistence stay in use; no public `room_analysis_model` shape change, new enclosure algorithm or general object/result framework. B3 remains OPEN.

## Spec004 Blender analysis workflow — APPROVED / IMPLEMENTATION IN PROGRESS

[Spec004](../specs/004-blender-analysis-workflow/spec.md) and [plan](../specs/004-blender-analysis-workflow/plan.md) were approved by the user on 2026-10-15 and are **APPROVED / IMPLEMENTATION IN PROGRESS**. They describe the planned lightweight Blender addon, canonical capture, separate B4 structural context, Pixi occupancy/display fragments and persisted results. Spec003 request/plane/live-capture dependencies **were absent from the original root** and are present in the cumulative integration source, while B4/domain handoff files exist; T0 must verify Git checkpoint `23d24a3` and its approved dependency/import closure in isolation, preserving dirty history. Production implementation and acceptance are not yet claimed; historical architecture statements below are not proof that absent files exist in this checkout.

The planned deliverable is a unified Analysis workbench: one `N → Analysis` panel with independently collapsible Domain and Free-space sections. Domain preserves complete existing B4 UI/service capabilities independently of free-space execution, including tolerance/closed-aperture assumptions, outlines/holes/area/labels, counts, selection/explicit confirmation, current/attempt/refusal/stale and aperture residual diagnostics. B4 keeps its existing service/reducer; free-space keeps AnalysisRequest/Field and existing operation vocabulary. Shared capture/identity/confirmed-domain/result access lets later operations join incrementally, without a new framework/DSL/job registry; the substitute registry remains representation selection. Planned immutable domain/free-space documents expose manifest-derived metadata list, exact ResultRef open and sample read/reconstruct through one live/embedded entry. Version/identity/freshness mismatch and stale-as-current reject; unknown/conditional/provenance persist, mesh is display only. Headless consumer contracts are planned; no current downstream analysis consumer or future analysis implementation is claimed. B3 remains OPEN.

The approved 2026-10-17 extension adds a separate `Space Authoring` panel. It reuses the existing B4 service/reducer to prepare a versioned candidate cache and spatial index once, then performs hover/list selection through cached point-in-polygon queries. It calls Bonsai's native IfcSpace representation seam only after explicit user confirmation and fresh identity/height validation. Preparation is cancellable and timer-driven with real stage progress; cache freshness and candidate decisions are persisted as analyzer diagnostics, while the resulting IfcSpace remains native IFC truth. This extension does not replace B4, add a second enclosure algorithm, or create a general job framework.

本文件是 `order_analyzer` 的当前代码架构图与跨层变更入口。它记录“现在实际存在什么”和“已选但尚未完成什么”两种状态；目标状态不得冒充当前实现。

## 🧭 使用规则与范围

任何项目工作先参考本图，确定写什么、怎么写、放在哪里。若图缺项或过期，先查实际代码、测试、fixture、配置和导出，再更新本图；架构变更必须与代码同步维护，不能用旧图掩盖实现事实。

多步骤开发采用项目 [verified-agent-workflow](../skills/verified-agent-workflow/SKILL.md)：需求/计划/任务一致性检查 → 逐项实现 → 独立 agent 实际验收 → 规格/质量审查 → 修复复验 → 本地 jj 提交 → 全范围缺口收敛。每条工作线和任务记录版本身份；可视化仅用于无法靠现有数值/测试充分确认的正确性问题，task brief 必须说明生成、省略或复用的理由，不增加例行逐项人工审批。该流程管理交付证据，不新增生产调度框架或改变分析层职责。

用户于 2026-10-15 澄清：所有后续版本与工作区管理优先使用 **jj**，含派工会话；隔离开发和并行工作副本优先用 **`jj workspace`**，远端推送可用时使用 **`jj git push`**。jj 不可用或不能完成所需操作时，允许使用 Git 命令或 Git worktree，并简述具体原因、保持工作区与历史状态一致。只读 jj 检查使用 `jj --ignore-working-copy`，保留既有 dirty work；完整规则见[项目记忆](indoor_layout_evaluation_matrix_architecture_memory.md#jj-first-version-and-workspace-management)。旧计划的 Git 优先要求和绝对禁用 Git 要求均服从此规则。

当前有两条并列入口：`features/analyzer.py:OrderAnalyzer` 是二维矩阵/OCTA 兼容入口；`adapters/* -> NeutralSceneV2 -> analysis_scene_view -> infer_scene_evidence -> evaluate_scene` 是 indoor-layout 描述与评价入口。

本轮“占用/替身主链”与冻结 B3 shared enrollment 已实现；当前验证状态为 **IMPLEMENTED / VERIFICATION IN PROGRESS**。已实现的是默认 whole-height 与指定 world-XY 高度（B3 `z=1.6 m`）的冻结 358-source 接入；不代表任意倾斜 plane、通用 height band、live adapter promotion、完整 occupancy 或 complete clearance。

## 🗺️ 当前实际代码图

The B3 whole-height preview is output-only: verified frozen meshes become
`MassPatch` plan projections in a fresh `preview_*` directory. It retains the
locked physical selection, three proxies, owner substitution and boundary-door
exclusion. In `geometry_views._polygon_components`, a GEOS topology exception
alone permits a warned retry on a 1e-12 plane-unit precision grid; ordinary
projections retain full precision. A failed retry remains an exception and the
preview records its support as unknown. This does not repair source meshes or
change the exact-height section helper, occupancy completeness or clearance.

```mermaid
flowchart TD
    accTitle: Current order analyzer architecture
    accDescr: Source adapters preserve facts in NeutralSceneV2; inference derives evidence; evaluation emits matrix rows and handoff payloads; the OCTA matrix path remains parallel and Blender preview is output-only.
    svg_adapter["adapters/svg_scene.py\nload_svg_neutral_scene"]
    ifc_adapter["adapters/ifc_bonsai.py\nload_ifc_neutral_scene"]
    blender_adapter["adapters/blender_geometry.py\nload_blender_neutral_scene"]
    rhino_source["adapters/rhino_visualarq_source.py\nnormalize_visualarq_source"]
    rhino_grid["adapters/rhino_visualarq_grid.py\nnormalize_visualarq_guides"]
    rhino_exporter["test/bim/export_rhino_source_ifc.py\nwrite_ifc / IFC grid export"]
    legacy_svg["features/scene_loader.py\nload_structured_svg_scene\ncompatibility"]
    neutral_contract["features/scene_contract.py\nNeutralSceneV2 + factual records"]
    scene_view["features/neutral_scene_views.py\nanalysis_scene_view"]
    substitutes["features/geometry_substitutes.py\nMassPatch / SurfacePatch / AffordanceZone"]
    discovery["features/analysis_substitute_discovery.py\ndiscover / resolve_source_representation"]
    registry["features/substitute_contract.py\nregistry / contract matching"]
    section_helper["features/section_views.py\nexact_plane_section / section_record_rejection"]
    inference["features/scene_inference.py\ninfer_scene_evidence"]
    affordance["features/affordance/*\nprofiles / geometry / evaluator / grid"]
    frame_runner["test/bim/run_ifc_furniture_frames.py\nstandalone frame runner"]
    frames["features/furniture_frame.py\ninfer_furniture_frame"]
    group_api["features/group_self_description.py\ndescribe_group_relations\nstandalone authored-group API"]
    position_grammar["features/position_grammar.py\nregion/group grammar"]
    columns["features/column_grid.py\ncolumn_grid_evidence"]
    analysis_regions["evaluator analysis_scene\nview + inferred_regions"]
    evaluator["features/scene_evaluator.py\nevaluate_scene\nmetrics / free space / graphs / payload"]
    model["features/room_analysis_model.py\nbuild_room_analysis_model"]
    payload["adapter_payload + JSON validators"]
    preview["adapters/blender_preview.py\nbuild_preview_manifest(scene, matrix)\noutput-only"]
    b3_bindings["docs/project/evidence/b3-physical-occupancy-bindings.json\nB3-only bindings"]
    b3_runner["scripts/design/space_field/run_b3_shared_occupancy_enrollment.py\nB3-only runner"]
    b3_package["outputs/design/b3_shared_occupancy_enrollment/run_*\nfrozen serialized package"]
    inspection_runner["scripts/design/space_field/run_free_space_field_inspection.py\nwhole-height inspection runner"]
    inspection_manifest["outputs/design/free_space_field_inspection/run_*\ninspection_manifest.json"]
    inspection_html["inspection.html\ninline SVG + embedded JSON"]
    b3_loader["features/discrete_space_field.py\nload_discrete_space_field"]
    octa_api["features/analyzer.py\nOrderAnalyzer"]
    octa["OCTA_toolbox-master/octa\nGrid / Stimulus / GridPattern / Order"]
    svg_adapter -->|data: source facts| neutral_contract
    ifc_adapter -->|data: source facts| neutral_contract
    blender_adapter -->|data: source facts| neutral_contract
    rhino_source -->|data: normalized dict| rhino_exporter
    rhino_grid -->|data: normalized dict| rhino_exporter
    rhino_exporter -->|data: native IFC file| ifc_adapter
    legacy_svg -->|data: legacy scene dict| scene_view
    neutral_contract -->|data: typed facts| scene_view
    neutral_contract -->|data: typed facts| discovery
    registry -->|data: operation descriptors| discovery
    discovery -->|data: selected occupancy and diagnostics| scene_view
    b3_bindings -->|data: source-owned bindings and scope| b3_runner
    registry -->|data: physical_occupancy_section descriptor| b3_runner
    b3_runner -->|data: resolver/query request| discovery
    discovery -->|data: eligible selection| b3_runner
    b3_runner -->|data: frozen evidence + selected records| section_helper
    section_helper -->|data: occupied / legal-empty / unknown| b3_runner
    neutral_contract -->|data: geometry facts| substitutes
    scene_view -->|data: normalized scene| inference
    substitutes -->|data: MassPatch projections| scene_view
    affordance -->|data: authored/derived zones| inference
    scene_view -->|data: normalized scene| evaluator
    inference -->|data: evidence| evaluator
    scene_view -->|data: scene input| group_api
    discovery -->|data: resolved trend binding| group_api
    evaluator -->|data: view + inferred regions| analysis_regions
    analysis_regions -->|data: region/grid input| columns
    columns -->|data: column evidence| evaluator
    evaluator -->|data: group input| position_grammar
    position_grammar -->|data: grammar evidence| evaluator
    frame_runner -->|data: IFC analysis mesh| frames
    frames -->|data: frame result| frame_runner
    evaluator -->|data: matrix| model
    evaluator -->|data: handoff records| payload
    neutral_contract -->|data: source scene| preview
    evaluator -->|data: matrix evidence| preview
    b3_runner -->|data: writes accepted artifacts| b3_package
    b3_package -->|data: frozen field/source sections| b3_loader
    b3_package -->|data: authenticated whole-height inputs| inspection_runner
    inspection_runner -->|data: manifest + timings + provenance| inspection_manifest
    inspection_manifest -->|data: embedded payload| inspection_html
    octa_api -->|data/API result| octa
```

### 当前入口与真实符号

| Concern | Current entry | Boundary |
| --- | --- | --- |
| OCTA order | `features/analyzer.py:OrderAnalyzer` (`_build_grid`, `_apply_matrix`, `_prepare`, `calculate_order`, `report`) | Grid order compatibility; not Neutral Scene semantics |
| Canonical SVG | `adapters/svg_scene.py:load_svg_neutral_scene` | Converts authored SVG facts to `NeutralSceneV2`; SVG does not define matrix behavior |
| Legacy SVG | `features/scene_loader.py:load_structured_svg_scene` | Plain-dict compatibility path; semantic drift risk |
| IFC/Bonsai | `adapters/ifc_bonsai.py:load_ifc_neutral_scene` | IFC facts, groups, grids, openings, surfaces, domain, provenance |
| Blender source | `adapters/blender_geometry.py:load_blender_neutral_scene` | Explicit source handoff; ordinary meshes are not silently BIM-classified |
| Contract | `features/scene_contract.py:NeutralSceneV2` | `AnalysisContext`, `AnalysisDomain`, `SourceObject`, `MeshGeometry3D`, authored groups/grids/affordances/openings, uncertainty |
| Compatibility view | `features/neutral_scene_views.py:analysis_scene_view` | Central Neutral-v2/legacy bridge |
| Inference | `features/scene_inference.py:infer_scene_evidence` | Zones, extents, groups, regions, gap paths, networks, boundaries, interface relations; it does not call `infer_furniture_frame` or `describe_group_relations` |
| Occupancy resolution | `features/analysis_substitute_discovery.py:resolve_source_representation`; `features/substitute_contract.py` operation descriptors | Selects original/substitute/unresolved, including `physical_occupancy` and free-space delegation |
| Resolved Neutral view | `features/neutral_scene_views.py:_resolved_physical_occupancy` | Builds physical inventory, MassPatch/GeneratedProxy selection, exact many-to-one coverage, and unresolved source ids |
| Physical free-space handoff | `features/scene_evaluator.py:_physical_occupancy_blockers`, `_negative_space_descriptor` | Delegates `free_space` to resolved `physical_occupancy`; propagates unknown status instead of known free |
| B3 exact section | `features/section_views.py:exact_plane_section`, `section_record_rejection`; `scripts/design/space_field/run_b3_shared_occupancy_enrollment.py` | Qualifies frozen original sections and three new proxy sections at explicit world XY `z=1.6 m` without changing live evaluator behavior |
| Evaluation | `features/scene_evaluator.py:evaluate_scene` | Rows, score matrix, free-space/LOS/path graphs, evidence geometry, adapter payload |
| Room model | `features/room_analysis_model.py:build_room_analysis_model` | Description/model aggregation; does not define scoring algorithms |
| Standalone frame | `features/furniture_frame.py:infer_furniture_frame`, used by `test/bim/run_ifc_furniture_frames.py` | Furniture mesh frame calculation outside `infer_scene_evidence` |
| Standalone authored-group API | `features/group_self_description.py:describe_group_relations`; `features/_authored_group_inventory.py:_build_authored_group_inventory`; `adapters/ifc_bonsai.py:_native_group_records` | Direct Neutral Scene inventory preserves raw references, duplicate/unresolved-reference audit, shared membership, and explicit empty IFC groups before geometry/relation description. Reuses the unshifted geometry projections held by the current `analysis_scene_view` call; this is an invocation-local performance workaround. Eligibility reports input completeness separately from `group_geometry.geometry_status`; empty groups remain audit-only and ordinary IFC groups remain non-furniture. Separate from `scene_inference.py` and the lossy compatibility view. |
| Position grammar | `features/position_grammar.py:region_position_grammar_evidence`, `group_assembly_grammar_evidence` | Evaluator-side grammar evidence |
| Column grid | `features/column_grid.py:column_grid_evidence` | Evaluator passes `analysis_scene` containing view data plus inferred regions |
| Preview | `adapters/blender_preview.py:build_preview_manifest(scene, matrix)` | Consumes Neutral Scene source geometry plus evaluator matrix evidence; output-only inspection |
| Spec002 inspection | `scripts/design/space_field/run_free_space_field_inspection.py:build_inspection` | Authenticates frozen whole-height inputs, calls `analysis_scene_view`, evaluates `FreeSpaceField`, and writes manifest/HTML output only |

## 🔁 Indoor-layout evaluation sequence

```mermaid
sequenceDiagram
    accTitle: Indoor layout evaluation sequence
    accDescr: A source adapter creates a Neutral Scene, the compatibility view exposes inputs, inference derives evidence, and evaluation creates rows and handoff outputs.
    participant caller as Caller
    participant adapter as Adapter
    participant scene as NeutralSceneV2
    participant view as analysis_scene_view
    participant infer as infer_scene_evidence
    participant eval as evaluate_scene
    participant out as room model / payload
    caller->>adapter: call: load SVG, IFC/Bonsai, or Blender source
    adapter->>scene: data: facts + provenance + uncertainty
    eval->>view: call: normalize Neutral v2 or legacy dict
    eval->>infer: call: derive zones, extents, groups, regions, paths, networks
    eval->>eval: call: derive columns, free space, LOS/isovist, boundary rows
    eval->>out: call: build room model + adapter payload
    out-->>caller: data: rows, scores, evidence, handoff records
```

## 📐 Group, region, and trend semantics

Group inference is not trend inference. Group membership may use authored groups, semantic keys, affordance extents, overlap/network evidence, region keys, and explicit relations. Trend is an independent description of directional organization from final world-space `Analysis` geometry and member-frame evidence. Trend must not silently add, remove, split, or merge group membership.

```mermaid
flowchart LR
    accTitle: Group and trend separation
    accDescr: Multiple evidence families support group inference; trend is a separate description over selected members and cannot rewrite membership.
    membership_facts["Membership facts\nauthored groups / semantic keys / relations"]
    extent_evidence["Extent evidence\nMassPatch + affordance projections"]
    network_evidence["Network evidence\noverlap / region-internal graph"]
    group_result["Group inference\nselected members + union extent"]
    trend_geometry["Trend evidence\nmember frames + final world geometry"]
    trend_result["Trend description\naxis / strength / clarity / coherence"]
    membership_facts -->|data| group_result
    extent_evidence -->|data| group_result
    network_evidence -->|data| group_result
    group_result -->|data| trend_geometry -->|data| trend_result
    trend_result -->|audit metadata only; no membership mutation| group_result
```

Relevant symbols: `scene_inference.py:furniture_groups`, `_furniture_group_frame`, `_region_frame_mean`, `_frame_with_explainability_correction`; `features/furniture_frame.py:infer_furniture_frame`; `features/group_self_description.py:describe_group_relations`.

## ⚙️ Operation → inputs → consumer contract → representation

The shared vocabulary is intentionally small. It does not imply inheritance, plugins, or a general-purpose solid engine. Each operation declares input requirements and accepted representations; selection returns original, approved substitute, or unresolved diagnostics.

```mermaid
flowchart LR
    accTitle: Operation contract selection
    accDescr: An operation declares requirements and a consumer contract; selection chooses a qualified representation or returns unresolved diagnostics.
    operation["Operation\nphysical_occupancy / trend / frame / affordance / boundary"]
    requirements["Input requirements\nids, geometry refs, plane, height band, domain, provenance"]
    contract["Consumer contract\nkind, analysis role, representation, fallback, coverage"]
    selection["Representation selection\noriginal / approved substitute / unresolved"]
    consumer["Consumer\nfree space, trend, frame, affordance, boundary"]
    operation -->|declares| requirements -->|validated by| contract -->|selects| selection -->|feeds| consumer
```

The current implementation uses `features/analysis_substitute_discovery.py:resolve_source_representation` with operation descriptors loaded by `features/substitute_contract.py` from the single registry, `scripts/design/group_level/trend_substitute_registry.json`, and consumes the result in `features/neutral_scene_views.py:_resolved_physical_occupancy`. The B3 runner passes an explicit query to the same resolver and uses `features/section_views.py` for frozen section qualification before writing its isolated package. `MassPatch` is the geometry kind; `GeneratedProxy` is a representation provenance identifier, not a second substitute type. Default whole-height and trend behavior remain unchanged. Arbitrary tilted planes, general height bands, live adapter promotion, and complete clearance remain later work.

| Operation | Consumer | Representation requirement | Registration status | Migration status |
| --- | --- | --- | --- | --- |
| `physical_occupancy` | `scene_evaluator.py:_physical_occupancy_blockers`, `_negative_space_descriptor` | Whole-height planar physical geometry with exact-once source accounting and unknown propagation | `resolve_source_representation` + operation descriptor | **二维主链已实现并验证** |
| `free_space` | `scene_evaluator.py:_negative_space_descriptor` and topology helpers | Delegates to `physical_occupancy`; no independent substitute semantics | Operation descriptor delegates upstream input | **二维主链已实现并验证** |
| `physical_occupancy_section` | `scripts/design/space_field/run_b3_shared_occupancy_enrollment.py` via `resolve_source_representation` and `features/section_views.py` | Same physical `MassPatch` representative, explicit world XY height in metres, B3 `z=1.6 m`; exact declared source coverage | Registry descriptor implemented; B3-only runner path | **IMPLEMENTED / VERIFICATION IN PROGRESS** |
| `trend` | `group_self_description.py` through `resolve_function_substitute` | Final world-space `Analysis` `MassPatch` | Shared operation resolver, preserving the compatibility wrapper | Current; must not alter membership; inference-side group frames remain separate |
| `single_furniture_frame` | `furniture_frame.py:infer_furniture_frame` | Area-weighted 2D PCA over furniture `MassPatch` | No shared operation registration | Current |
| `affordance` | `features/affordance/*`, `scene_inference.py` | Authored `AuthoredAffordanceZone` or explicit fixture helper output | No shared operation registration | Current |
| `boundary_channels` | `neutral_scene_views.py`, `boundary_evidence.py`, evaluator rows | Geometry plus height/material/surface/opening facts; separate channels | No shared operation registration | Current, multiple evidence helpers |
| B3 serialized field | `features/discrete_space_field.py:load_discrete_space_field` | Validated field package and tri-state missingness | Standalone serialized-loader contract | A loader unchanged; frozen shared enrollment implemented; B3/live/clearance limits remain open |

## 🚧 Selected target and migration state

```mermaid
flowchart TD
    accTitle: Occupancy migration status
    accDescr: The selected migration targets occupancy and substitute accounting while preserving current adapters and public output contracts.
    current["CURRENT\nNeutralSceneV2 + analysis_scene_view\nlegacy evaluator paths"]
    target["SELECTED TARGET\noperation requirements + consumer contract + representation selection"]
    worker["已实现并验证\n二维 occupancy/substitute main chain"]
    later["LATER\narbitrary planes / height bands\nlive adapters / complete clearance"]
    current -->|migration decision| target -->|implementation status| worker -->|future scope| later
```

Not current: arbitrary tilted-plane occupancy, general height-band semantics, live adapter promotion, complete clearance, complete real-world occupancy, a universal resolver for every metric, a rule DSL, plugin architecture, adapter-specific occupancy inference, a new solid engine, or a new public `room_analysis_model` field. Accepted historical B3 packages remain unchanged.

### B3 shared occupancy enrollment — IMPLEMENTED / VERIFICATION IN PROGRESS

The implementation and evidence are documented in [B3 shared occupancy enrollment plan](project/b3-shared-occupancy-enrollment-plan.md). The descriptor, B3-only bindings, shared resolver/query path, section helper, runner, and frozen package are implemented. Owner verification is still in progress; this is not an `OWNER ACCEPTED` claim.

```mermaid
flowchart LR
    accTitle: B3 occupancy enrollment
    accDescr: A B3-only package reuses the shared physical occupancy resolver, qualifies an exact world-plane section from the same MassPatch representative, and writes a new immutable serialized package without changing default whole-height or trend behavior.
    frozen_inputs["Frozen B3 evidence\n358 sources / 354 captures / 3 proxies"]
    b3_scene["B3-only Neutral Scene\nnew bindings + scope + hashes"]
    descriptor["physical_occupancy_section\nimplemented registry descriptor"]
    resolver["resolve_source_representation\nquery-aware selection"]
    occupancy["_resolved_physical_occupancy\ncoverage + unknown propagation"]
    section["Shared exact-world-plane section helper\nB3 datum0 + z=1.6"]
    package["outputs/design/b3_shared_occupancy_enrollment/run_*"]
    loader["load_discrete_space_field\nexisting A loader"]
    frozen_inputs -->|data| b3_scene -->|data| resolver
    descriptor -->|data| resolver -->|data| occupancy -->|data| section -->|data| package -->|data| loader
```

The implemented route keeps binding eligibility separate from section qualification. One valid physical binding represents the same three-dimensional `MassPatch` for both default whole-height and explicit section queries; adding two query-specific bindings for the same consumer is ambiguous and is rejected. `GeneratedProxy` remains provenance, not a geometry kind. Generic arbitrary height semantics, live adapter promotion, and complete clearance remain open.

### B3 serialized branch isolation

The B3 branch is intentionally isolated from the live Neutral Scene evaluator:

```mermaid
flowchart LR
    accTitle: B3 serialized branch
    accDescr: B3 runners produce frozen serialized evidence packages, and the discrete field loader validates and reads those packages as a separate consumer path.
    runner["scripts/design/space_field/run_b3_*\nrunner"]
    frozen["outputs/design/b3_*\nfrozen package"]
    loader["features/discrete_space_field.py\nload_discrete_space_field"]
    runner -->|writes serialized artifacts| frozen -->|reads and validates| loader
```

The accepted handoff at `outputs/design/b3_occupancy_only_handoff/` and the current loader tests are evidence packages, not proof that B3 has been promoted into the production occupancy resolver.

## 🧪 Architecture-change checklist

The unchecked items below are a reusable checklist for each future change, not an open-task ledger. This round's evidence is recorded separately below.

- [ ] Read this document, `AGENTS.md`, the architecture memory, and `docs/room_analysis_model_development_standard.md`.
- [ ] Confirm the layer: adapter, Neutral Scene, view/resolver, inference, evaluator, room model, or output-only preview.
- [ ] Search all callers and direct private-helper tests with `rg`.
- [ ] Preserve source ids, provenance, uncertainty, and exact membership semantics.
- [ ] For substitutes, validate source binding, consumer, kind, analysis role, representation, geometry refs, ambiguity, and exactly-once coverage.
- [x] For the current two-dimensional occupancy chain, verify operation descriptors, `resolve_source_representation`, `_resolved_physical_occupancy`, exact many-to-one coverage, and unknown propagation through free-space.
- [ ] Keep missing/failed geometry unknown or unavailable; never known free.
- [ ] Keep physical occupancy separate from furniture eligibility, grouping, trend, affordance, and channel blockers.
- [ ] Do not let trend or preview overlays mutate group membership or matrix semantics.
- [ ] For free space, test explicit-domain and missing-domain behavior, occupancy union, boundary members, blockers, and serialized status/provenance.
- [ ] For room-model changes, attach metrics to `target_layer` and `target_id`; keep scoring outside `build_room_analysis_model`.
- [ ] For B3 changes, preserve accepted packages and distinguish current evidence from historical plans.
- [ ] Update this document and the architecture memory together when a shared boundary changes.
- [ ] Run focused tests for the changed operation and downstream consumers; record unrun live/expensive checks.

### This round's verification record

- Historical B3 implementation report: **60 focused tests passed**; the current Field owner suite is recorded separately below as 74 tests. Neither is full-suite evidence.
- New package: `outputs/design/b3_shared_occupancy_enrollment/run_20261009T141817Z_8e23c2/`, `execution.json` reports `exit_0`.
- `comparison_audit.json` reports **9,648 sample mismatches = 0**, `frozen_original_rows_identical = true`, and zero delta for all four recorded areas; `conditional_free_area_m2 = 190.1616840398615`.
- The unchanged A loader read all four serialized variants. The implementation preserves default whole-height/trend behavior, keeps B3 isolated from the live evaluator, and retains complete occupancy/clearance as null/open.
- A prior failed run `run_20261009T141637Z_243803` with mappingproxy serialization error remains historical evidence; the later run is the successful implementation package.
- Reproduction command from the repository root (historical focused command; do not rerun here):

```powershell
pixi run pytest test/test_physical_occupancy_resolution.py test/test_analysis_substitute_discovery.py test/test_trend_core_checkpoint_1a.py test/test_neutral_scene_analysis_regression.py test/test_group_self_description.py scripts/design/group_level/test_trend_substitute_registry.py test/test_floorplan_scene_loader.py -k "not floorplan_scene_loader or inferred_gap_path_occupancy_by_objects_and_affordances or inferred_gap_path_free_space_overlap or inferred_gap_path_cad_free_space_overlap or compares_inferred_gap_paths_to_explicit_paths" -q
```

- Not run in this documentation sync: live IFC/Blender adapters, the full repository suite, or Mermaid rendering. Arbitrary tilted-plane/height-band semantics, live adapter promotion, and complete clearance remain open.

## 🔗 Related documents

- [Architecture memory](indoor_layout_evaluation_matrix_architecture_memory.md)
- [Room analysis model standard](room_analysis_model_development_standard.md)
- [Substitute architecture note](analysis_description_and_substitute_architecture_note.md)
- [Physical occupancy policy plan](project/physical-occupancy-policy-plan.md) — scoped two-dimensional implementation complete/verified; height and B3 generic enrollment remain open
- [B3 field handoff and occupancy plan](project/b3-space-field-handoff-and-occupancy-plan.md) — accepted packages/history; B3 remains open
- [FreeSpaceField instance design](project/free-space-field-instance-design.md) — concrete exact-cell occupancy field; B3 and evaluator promotion remain separate

## 🧭 Unified Field kernel — US1/US2/US3 implemented; US4 isolated instance implemented

### IMPLEMENTED — Spec002 offline FreeSpaceField inspection output layer

Spec002 implements an output-only, offline HTML/SVG inspection seam. It
authenticate the frozen whole-height package, build a runner-local
`NeutralSceneV2`, pass it through `analysis_scene_view`, and then construct the
existing `FreeSpaceField`. It is not a second Field layer and does not promote
the field into `evaluate_scene`, `room_analysis_model`, the B3 loader, or live
adapters.

The implemented seam consumes the successful
`run_20261009T142454Z_0d7308` package as distributed artifacts, not
`preview_input.json` alone. It preserves explicit world-XY metres,
the frozen source origin metadata (`origin_offset_m=[0,0]`) and the effective
view offset returned by `analysis_scene_view`, domain geometry with holes, exact boundary membership,
and per-proxy provenance. The five locked unresolved ids retain canonical
`missing_geometry` uncertainty before shared-view promotion; capture refs/arrays
are audit-only when qualified `geometry_refs` are absent. If that handoff cannot
be represented without changing `features/*`, implementation stops for owner
ruling.

The renderer calls `build_field_layer_manifest`, deduplicates repeated
global provenance only at serialization, records timings/output sizes, and
keeps all six statuses distinct. Historical 9,648/zero-mismatch evidence is
eye-plane package history, not the new whole-height acceptance sample.

The first architecture slice implements the immutable core contract in
`features/field_core.py`. It defines `Field`, `FieldQuery`, `FieldSample`, and
the six-state `FieldStatus` vocabulary with exact lookup, ordered batch lookup,
deeply frozen audit payloads, and status-gated values. US2 adds the read-only
`B3AdapterView` and `build_field_layer_manifest` seams over validated B3
deliveries. The B3 loader, `evaluate_scene`, `room_analysis_model`, default
overlay, `FreeSpaceFieldBundle`, and live promotion remain unchanged or future
work. The Spec002 runner owns its output-only SVG/HTML rendering and does not
modify those layers. US4 adds
`features/free_space_field.py:FreeSpaceField`, a concrete composition over
the core that consumes pre-resolved whole-height `physical_occupancy`
components. It uses existing geometry composition helpers and does not add a
second base hierarchy, runtime `FieldBundle`, source scanning, or resolver
logic. The live evaluator bridge remains absent.

`FieldResultEnvelope` is the shared immutable output and audit boundary for
field computations. Its schema identity is `field-result-envelope/v1`; it
retains the canonical target, query, raw result status, normalized channel
set, per-channel observations and requirements, support, provenance,
explanation, projection metadata, and a cache identity derived from the
target/query/channel declarations and input, source, recipe, algorithm, and
schema fingerprints. Raw status and channel records are preserved even when
an individual channel is unavailable or a structured value is only partial.
The cache identity therefore belongs to the complete envelope input boundary,
not to a display sample or a rendered manifest.

`FieldSample` is a validated scalar projection of an envelope. The
`field-layer-manifest/v1` representation is a visualization projection built
from the same envelope and may use the sample when its invariants are met.
When no valid sample projection exists, the manifest keeps raw status,
channel-set, channel records, provenance, and explanation and falls back to
`status="unknown"` and `visual_state="unknown"`; it must not turn partial,
unavailable, invalid, outside, or ambiguous evidence into known free space.
This preserves the existing free-space field compatibility path and its
whole-height limitations while keeping audit data recoverable.

This slice does not implement group candidate inference, a group candidate
selector, scalar aggregation, perceptual scores or weights, or a job/result
registry. Candidate-group evidence remains future/design-only; any later group
inference or scalar aggregation must consume envelopes without changing this
boundary.

The first relation evidence package is implemented in
`features/group_geometry_relation_field.py`. Its public target is an
authored furniture-group pair. Boundary-gap, contact, and positive-area
overlap observations remain available for replay, but the raw member-pair
records are explicitly audit-only and group-level aggregation is still
deferred. The adapter also records the historical semantic/neighborhood
relations and why position-grammar and column-grid evidence are not attached
to this envelope. Candidate inference, the complete candidate-by-unit
attribution field, membership edges, potential, and strength remain separate
work.

The package requires `FieldQuery.plane == scene.context.analysis_plane`.
The current IFC supplies world-XY by the user's temporary choice; neither the
package nor the planar renderer owns that choice. The 1B contract test calls
`scripts/design/group_level/render_group_geometry_relation_field_ifc.py`,
which consumes that run's description/envelopes and draws the existing
plane-local member polygons without loading IFC or projecting meshes again.
The 2026-10-27 delivery maps all 666 group-pair envelopes to pair JSON/SVG,
with an overview and source/plane/unit manifest. All 667 SVG files parsed;
overview, near/far separation and contact PNG samples were visually reviewed.
The corrected contract test passed by replaying the retained real IFC scene
and description; this was not an independent second geometry extraction.
This source covers computed gap/contact observations only: overlap, shared
members and missing/invalid/partial branches remain unverified. See the
[package verification record](project/evidence/geometry-relation-field-package-v1.md#current-verification-and-limits).
The user accepted the geometry-field sample review on 2026-10-27 ("合理").
The second package is the diagnostic-only
`features/group_trend_alignment_field.py`. Its current public channels are
`overall_group_axis` and `layout_axis` for one `furniture_group` target.
`member_frame` and `member_axis` remain in lower-level descriptors and
provenance as suppressed audit data. The historical v1 run (37 envelopes and
148 plane-local SVG views) is retained; the current runner uses the v2 schema
and draws only the two active group-level channels. These descriptors preserve
geometric concentration diagnostics; they do not define potential,
membership, strength, candidate closure, or a winner. See the [trend package
history record](project/evidence/group-relation-history-audit-v1.md).
Stage-2 readout comparison, blind review, and recipe decisions remain open.
Camera integration and other analysis planes have not been verified.

`features/field_core.py` defines `EvidencePackage` as the shared execution
template for package-owned derived outputs and `EvidencePackageOutput` as its
validated additive result. A package must provide a callable output function
and version; the template runs it against immutable source envelopes and
validates channel shape, status, scale metadata, lineage, duplicate prevention
and complete source preservation. Derived channels remain separate from raw
channels, and output-function version participates in the derived identity.
Channel algorithm tracing uses existing method/algorithm/schema provenance,
otherwise package function/version scoped to the named channel. Source channels
may inherit envelope provenance; `derived_from`, source cache fingerprints and
explicit dependencies identify actual inputs. The runtime output carries source envelopes,
additive outputs and compact dependencies. Target/query/scope, freshness and
visualization manifest live in surrounding package contract/status/manifest
records, not as fields on `EvidencePackageOutput`.

An opted-in package can read a declared upstream package channel. The raw
reader checks identity only; downstream computation uses the resolver/context,
which gates the caller-supplied freshness separately from the channel's domain
status. The resolver does not calculate freshness itself. Stale or unavailable
channels are available only as audit metadata when a typed source output exists,
with the observation redacted from computation; outputs derived from those
dependencies must have `observation=None`, including `partial` outputs. An
unavailable dependency without a source output has no observation. Published
outputs store compact dependency references, not nested upstream outputs.
The saved-readback rollout adds fixed-v1 envelope/output readers that reuse
validated types and reject unknown structural fields/schema. Saved output
identity is required; optional full-payload fingerprints detect changed
observations/statuses that computation identity does not cover. Legacy
no-dependency/no-fingerprint publications remain readable with pinned file
bytes and current-contract comparison. Different targets may consume the same
channel name. Direct self-dependencies are rejected. An explicitly supplied
graph must cover every referenced node and match current/available typed
upstream declaration edges before its acyclic callback boundary. The compatible
no-graph call makes no complete-graph or global-cycle guarantee. No registry or
scheduler is maintained. The separate readback consumer preserves existing
channels and does not make potential consume group-distance.
`features/group_axis_potential_field.py` now adds the reviewed axis-only
diagnostic package. It consumes only each source envelope's
`overall_group_axis`, weights the undirected doubled-angle vectors by the
existing PCA clarity, and emits additive `aggregate_direction`,
`direction_coherence`, `resultant_strength`, `coverage`, and excluded-axis
diagnostics. `layout_axis` and suppressed member channels remain source audit
data and do not enter the resultant. The complete-scene target summarizes all
currently supplied authored furniture groups; it does not infer a higher-level
group, membership, candidate, or winner. The pinned-IFC replay runner reuses
the verified IFC-derived trend envelopes and analysis-plane geometry without
rerunning extraction. The contract does not verify the scientific correctness
of a package formula or define cross-package fusion; raw source channels remain
present in serialized output.

The full-scope pairwise axis-relation channels are user-confirmed additive
evidence in the axis-potential package: undirected angle gap, `cos²(δ)`
direction similarity, clarity similarity, and `min(ca, cb)` common clarity
support. The read-only IFC diagnostic runner is
`scripts/design/group_level/run_group_axis_relation_ifc.py`; its retained
artifact at `outputs/design/group_axis_relation_diagnostic/run_20261029T131057Z/`
covers all 37 groups and 666 unordered pairs, writes symmetric matrices and a
neutral plan, and keeps each pair as a relation address rather than a pairing or
group selection. The package replay preserves all source envelopes and emits
2,664 independently traceable pair-channel outputs. It does not emit a
combined score or add pair readings as extra votes in the global resultant.
Existing group-pair geometry observations remain a separate package and do not
satisfy this axis-relation layer.

All evidence packages follow the minimum shared declaration in
[`docs/superpowers/specs/2026-10-30-evidence-package-minimal-standard.md`](superpowers/specs/2026-10-30-evidence-package-minimal-standard.md):
producer/function identity, declared source channels, deterministic targets,
query/scope/plane, dependency fingerprints, channel semantics, package-owned
normalization, freshness status, and IFC visualization manifest. The shared
core validates structure and lineage; it does not choose package formulas or
cross-package fusion.

On 2026-11-01 the user confirmed package cohesion: a package owns the calculations
needed for its declared relation without requiring another evidence package to
be enabled. Reuse ordinary functions and valid caches; do not introduce a shared
measurement layer or package scheduler. Existing source-envelope calls remain
valid; an opted-in package may declare explicit cross-package dependencies.
Pure-axis/source channels stay intact; distance-conditioned or joint results are
additional named outputs, not automatic extra votes. Real source changes still
invalidate dependent results. The current distance-conditioned axis channel is
explicitly default-off and experimental.
The reusable group-distance module is implemented in `features/group_distance.py`,
with the pinned-IFC runner `scripts/design/group_level/run_group_distance_ifc.py`
and output-only `render_group_distance_preview.py`. Kernel review is owner accepted;
13 focused nonspatial checks and 4 runner/renderer delivery checks are recorded.
The authorized `.18.8b` continuation upgrades route adjacency to corner-safe
eight-neighbor weighted edges under a
new v2 algorithm/schema identity; footprint accesses remain four-neighbor shared
edges. Both orthogonal flank queries are required diagonal support, and exact
domain coverage still constrains every center segment. Historical v1 readers
remain supported. The runner reuses authenticated retained v3 input bytes
without reprojecting geometry or regenerating free-space; v4 outputs are fresh.
V2 is `group-distance/2` / `group-distance/v2`, with edge support
`eight-neighbor-two-flank-occurrences/1`. Additive uncertainty occurrence counts
keep deterministic predecessor recovery compositional; existing path-cell counts
retain their meaning and distinct support controls state. Guard keys/query refs
resolve full sample authority through the manifest and exact ResultRef. Failure
components include edge guard dependencies even without a cardinal connection.
The actual candidate `run_v4_eight_neighbor/` has all 666 computed routes, equal
immutable replay, 13,800 nodes/51,293 edges/36 source runs in each graph, and
14,983 selected diagonals with 29,966 checked guard occurrences. Full pair
comparison preserves identities/Euclidean/centroids and reports 587 shorter plus
79 equal hybrid readings; largest reduction is 5.253573574692414 m. The complete
HTML/CSV preview has all 666 locators. Independent numerical verification passes
the actual full-scope source/sample/topology/guard/domain/CSV/replay probe and
affected checks. Independent native reopen verification passes; final specification
review is PASS and quality is Approved, with no findings. Technical `.18.8b` is
complete; user visual gates `.18.10`/`.18.C4` remain open. The existing plan/ledger
holds the evidence; root records the accepted local commit separately.
The `.18.8a` continuation adds an explicit exact-result sample handoff in
`adapters/free_space_distance.py`. It opens the existing immutable ResultRef using
consumer expectations, authenticates its retained native request/capture, projects
only group/domain geometry in the original plane coordinates, and carries the
original lattice, bool values, six statuses, query and result lineage into
`GroupDistanceInput`. The kernel consumes those saved samples without invoking
`FreeSpaceField`; the existing whole-height constructor route remains unchanged.
`scripts/design/group_level/run_group_distance_free_space.py` supplies the reusable
historical-publication CLI. Known-empty samples retain the full source inventory
through integer references into `free_space_result.source_ids`; shared support
context is stored once and each cell keeps its local geometry plus an exact
ResultRef/row/column locator for complete original support and provenance.
Blender board meshes/materials are display-only. A saved read remains historical
unless the caller supplies the independently verified native observation.
The accepted four-neighbor baseline is `outputs/design/group_distance_ifc/run_v3_finite_band_result/`,
using the accepted 1.6 m finite-band result `fe3243c13b3f45daac8744efc46f3962`.
It preserves all 24,442 saved samples and projects 37 groups from the authenticated
producing capture. Both graphs have 13,800 nodes, 26,301 edges and 36 batched source
searches; all 666 hybrid distances/routes are computed. Implementer checks cover
48,734 selected nodes, 48,068 edges, access/lineage/arithmetic and equal immutable-
bundle replay. Independent final specification review is PASS and code quality
is Approved. Its baseline complete
preview is `run_v3_finite_band_result/preview/index.html`; the HTML payload retains
only fields consumed by its viewer, with full numerical evidence in the run.
User visual acceptance `.18.10`/`.18.C4` remains pending.
The historical superseded-selection package `outputs/design/group_distance_ifc/run_v1/` has
37 groups, 666 computed Euclidean readings, 666 `outside` hybrid observations and
666 indexed status views under `preview/`. Every group union lies outside S4;
all 5651 in-domain grid cells are occupied by the retained IfcSlab source, with
36 outside cells, no free/unknown cells and zero graph searches/routes. This is an
input/domain and whole-height occupancy limit, not evidence of broken Dijkstra.
Source/hash/pair reconciliation and separate runtime/memory scopes are in the
[IFC evidence](project/evidence/group-distance-ifc-v1.md) and
[implementation checklist](superpowers/plans/2026-11-03-group-distance-module-implementation.md).
The user has corrected the selection to the right furniture hall plus left passage; matching candidate S3 is confirmed and active under the explicit existing 10 mm² residual request policy, retaining A22 diagnostics, unchanged geometry and the separate 1 mm² opening budget. Corrected manifest/result bindings are frozen in `domain_correction_inspection/`. The historical whole-height `run_v2_corrected_domain/` has all 37 centroids inside, 666 Euclidean computed and 666 hybrid unreachable/null with zero routes. After the existing exact boundary-member exclusion, 343 occupancy records remain; every one of 21,064 occupied samples includes the retained slab, with 3,378 outside samples and zero graph nodes/edges/searches. Its historical preview is `run_v2_corrected_domain/preview/index.html`; independent review verified 12 runner/preview hashes, 666 locators, SVG viewer and corrected S3 visuals. Combined kernel/delivery checks passed 19 tests in 14.68s before the metadata-only count correction; focused post-correction delivery checks passed 6 tests in 17.71s. Its occupancy is 343 records, with 353 retained as pre-rebind history; metrics and kernel output are unchanged. The historical outside-only and all-unreachable packages are not current distance inputs. Current v3 technical acceptance is complete; user visual acceptance keeps `.18` open. No
occupancy exclusion or domain expansion is implied. The frozen numerical contract
still uses NetworkX 3.6.1 scalar labels, deterministic tight-predecessor recovery
and explicit binary64 component residual diagnostics.
Distance-conditioned potential formulas remain undecided; this module does not add
a potential-package channel or alter the accepted `.16` hierarchy.

The 2026-11-04 continuation adds an opt-in directional-clearance route model in
the same kernel. `clearance_policy=None` preserves the accepted v4
`group-distance/2` behavior and historical readers. When enabled, the kernel
uses `group-distance/3` / `group-distance/v3` with
`eight-neighbor-two-flank-occurrences-directional-clearance/1`; states are
`(cell,incoming_heading)`, access candidates retain direction, and every
positive-length segment plus continuous heading turn is checked against the
authenticated retained projected physical polygons and exact domain boundary.
Every eligible center also retains the four shared-edge access headings, even
when neither adjacent route edge supplies that direction; any outgoing move
still pays its complete turn check. Access-only seed states obey the same
center value/status gate as ordinary graph nodes, including endpoint-only routes.
The policy is `L>=0.225 m`, `R>=0.225 m`, `L+R>=0.55 m` at the same route
position. Cached lattice samples still own walkability and status support; they
do not become a subcell route or an isotropic erosion. Endpoint centroid/proxy
offsets remain metric-only. Constrained route witnesses carry side/turn sample
refs, physical/domain limiting witnesses, and uncertainty statuses. The design,
focused checklist, and pending same-S3 old/new visual gate are recorded in
`superpowers/specs/2026-11-04-group-distance-clearance-design.md` and
`superpowers/plans/2026-11-04-group-distance-clearance-implementation.md`.
The 2026-11-05 continuation authenticates the retained 1.6 m S3/v4 bundle before
binding an explicit clearance policy in both runners. Geometry, saved samples
and the exact free-space ResultRef remain unchanged. The constrained kernel
nodes combined physical/domain boundaries once and indexes complete segments.
Conservative local bounds limit minimum queries; batched ray intersections and
calculation-local feasibility caches avoid repeated full-scene work. Turn totals
include the interior stationary minimum of each fixed-segment visibility interval;
endpoint/midpoint checks alone are insufficient. Vertex events retain their actual
boundary point as a candidate, avoiding a trigonometric rounding miss without
buffering ordinary rays. Visibility envelopes exclude occluded turn events while
retaining collapsed-angle vertex candidates. Rechecks retain the original ray
origin/direction and complete-index seeds, avoiding diagonal reconstruction drift.
Full edge/turn first-hit sweeps supply side-cell status dependencies; positive
area uses the DE-9IM interior dimension-two predicate, while degenerate rays
retain positive-length support on both adjoining cells. Uncapped witnesses are materialized for selected routes
and rechecked against the complete boundary index. Route summaries include edges
and turns. The preview and native comparison readers authenticate policy-only
input changes and display the saved narrowest cross-section with left/right values.
Per-edge independent side minima form conservative display bands; their sum is
never labeled as the same-position minimum total. Constrained HTML retains only
the summary and display coordinates; full witnesses remain in numerical output.
Real constrained execution and independent acceptance remain pending in the
existing distance ledger; historical v4 artifacts remain the accepted baseline.
This confirmation does not change the .14/.15 order.

The source-axis `g→k` support mapping is implemented and replay-validated against
the retained IFC-derived trend envelopes. The owner-reviewed design supersedes the
external-only prerequisite: continuous `S(g,alpha)=c_g*cos²(theta_g-alpha)`
uses every usable actual `overall_group_axis` as an anchored reference view k,
with every qualified scope group retained as a row. No fixed region/K, radius,
threshold, mode detection or winner is introduced. Parallel references remain
views/aliases, not extra votes or discovered organization clusters. This is a
reference-conditioned projection of complete E, not its replacement or final M.
The proposed fixed producer reads existing source envelopes;
`EvidencePackage.evaluate(source_envelopes)` remains valid, and the optional
dependency context does not add a proposal-envelope framework. Logical field identity binds scene namespace,
immutable anchor group ID, query/plane identity and recipe; canonical content
fingerprints include normalized scope/query/plane/source axes/envelopes/versions,
excluding timestamps/revisions so edit/undo can reuse original contents.
Cell lineage references the actual row and anchor axis channels; all original
and pair channels/states/provenance remain. Anchor clarity is separate, not
another factor. Extent stays absent/unspecified; no extent profile is fabricated.
Self cells are retained but excluded from the non-self known-value profile
(`expected=N_scope-1`, unknown not zero, valid zero counts toward coverage).
A separate proposed read-only `Q_k=ΣS(g,k)exp(i2theta_g)` describes the full soft
view including self, using support once and reporting self weight/fraction,
positive count, anchor_only, coverage, zero-support and cancellation states.
It never updates the reference, validates support, or changes the existing
global aggregate helper's singleton semantics. No usable anchor in nonempty
scope yields an actual-source scope diagnostic; empty scope is handled before
evaluate, preserving existing core nonempty contracts.
The retained-envelope replay at
`outputs/design/group_axis_potential_ifc_replay/run_20261031T142448Z/`
contains 37 usable source axes and 1,369 cells (37 self, 1,332 non-self), 37
non-self profiles, 37 read-only direction descriptions and 37 same-plane SVG
views. It writes the shared package contract and a `fresh` package status while
reusing retained geometry without extraction or synthetic scenes. No-anchor
scope diagnostics and singleton/zero/cancellation semantics have focused
structural or mathematical checks. This does not claim those unobserved states
occur in the pinned IFC. Owner/user result review closed on 2026-10-31 for
the current overlapping reference-support views: the user replied
“不错，我理解了” after viewing the matrix and representative IFC plans.
This acceptance does not establish reality calibration, hierarchy approval or
browser interaction acceptance; see the [visual review record](project/evidence/group-axis-source-axis-visual-preview-v1.md). See
[`2026-10-30-group-axis-potential-field-identity-and-generation-protocol.md`](superpowers/specs/2026-10-30-group-axis-potential-field-identity-and-generation-protocol.md).
At the time of this axis-only record, Geometry, Frame, Form+Scale, and arrangement
packages remained deferred. The later Grid/Frame slice `.6b.3` is now complete
for its recorded scope; Form+Scale and arrangement remain deferred, while broader
Frame cases stay open. Hierarchy spec .14 is frozen and plan .15 is written; `.16.1-.16.3` are implemented and
retained-replay validated. The owner accepted `.16.4` and parent `.16` on
2026-11-01 within the frozen axis-only scope; both are complete. See the
[hierarchy evidence record](project/evidence/group-axis-field-hierarchy-v1.md).

The output-only renderer
`scripts/design/group_level/render_group_axis_potential_preview.py` reads that
retained replay without reevaluating support or extracting IFC geometry. Its
standalone HTML links the complete numerical group-by-anchor matrix, a selected
field's same-plane furniture geometry, and one group's support across every
field. Three sampled reference views and a source/artifact manifest accompany
the preview under `outputs/design/group_axis_potential_visual_preview/`.
This presentation layer preserves the original matrix/profile/direction values
and does not change production semantics, membership, or field-family behavior.

### Whole-scene readings on the original furniture groups

The [field definitions and examples](project/evidence/global-single-field-design.md)
use one fixed scene and one reading per original group and channel. Each
processor is opt-in. The caller selects a target **after** processing and reads
`processed_output`. The underlying pair records remain available through the raw
port. Each reading cites the evidence from its own publication.

The shared [read_evidence_field](../features/evidence_field_reader.py) consumer
selects one published channel and target kind from the raw or explicitly
supplied processed output. It verifies the raw binding once, then indexes the
existing freshness-gated channel records by target identity. It does not
derive a third publication, infer coordinates or combine channels. This also
keeps Isovist floor cells and furniture groups distinct on the same channel.

| Entry point | Processor | Output |
|---|---|---|
| `run_euclidean_processed_port` | [build_group_mean_distance_processor](../features/group_distance_processing.py) | `mean_euclidean_distance_m` in metres |
| `run_path_processed_port` | [build_group_mean_path_distance_processor](../features/group_distance_processing.py) | `mean_path_distance_m` in metres, including both centroid access offsets |
| [run_distance_fields](../features/group_distance_output_ports.py) with `port="euclidean_distance"` or `port="path_distance"` | Select `include_mean=True` by default and `include_relative=True` on request | Separate `PortRun` entries for `mean` and `relative`. The latter publishes `group_relative_euclidean_proximity` or `group_relative_path_proximity`. |
| `run_group_form_scale_package` with `version="7"` | [build_group_form_scale_repetition_processor](../features/group_form_scale_processing.py) | `category_count_repetition` and `whole_group_form_scale_repetition` |
| `run_group_axis_potential_package` | [build_group_axis_repetition_processor](../features/group_axis_repetition_processing.py) | `axis_direction_repetition` |

Distance permits original group targets only for the registered mean and
relative recipes of the selected port. Both reuse the same raw publication
and a lazy per-call summary. `output_port_cache` verifies the roster against
the geometry registration. A mean cites its incident pairs. A relative reading
cites every pair in the port because its reference is the median of all
complete group means. `group_distance_proximity_storage` stores their shared
sources once in `group-relative-proximity-shared-lineage/v1`. The separate
pair proximity format consumed by Axis retains its own scope and schema.
The [package inventory](project/evidence/field-output-chain-next-steps-20261223.md)
identifies direct fields, optional processors and remaining design questions.

The two v7 readings share the published
category counts and pairing results. The direction processor uses angular
gaps and keeps the support matrix and family measurements separate.

Axis releases `axis-with-relations-v2` and `axis-with-hierarchy-v3` distinguish
the sole positive contributor by identity. Perpendicular axes contribute
exactly zero. This correction changes the raw cache identities in both modes.

### Group-field hierarchy / merge — IMPLEMENTED / RETAINED REPLAY AND OFFLINE OWNER ACCEPTED

The opt-in [group field processor](../features/group_field_hierarchy_processing.py)
reads the original publication through `build_group_field_hierarchy_processor()`
on the namespace-bound Axis Potential package. It publishes `mean_family_alignment`
and `effective_family_count` on the original furniture group targets. The first
uses stored `direction_alignment` and the exact family intervals. The second uses
full lifetimes of participating families, including simultaneous ones. Neither
uses clarity weights. The raw weighted support matrix and its cache identity stay
available. See [usage, coverage and replay](project/evidence/global-single-field-design.md#hierarchy-fields).

The owner-reviewed spec
[`2026-11-01-group-axis-field-hierarchy-design.md`](superpowers/specs/2026-11-01-group-axis-field-hierarchy-design.md)
freezes an automatic circular angular-arc family recipe over actual source-axis
classes with `beta<90°`. Every source-axis leaf and scope row remains durable;
families retain all leaves, use `J_F(g)=max S(g,k)` once, compare child residual
against `P\F`, and report scale persistence as a scale measure only. There is
no formal promotion, compression, fixed K, winner, hard membership, or
parent-as-new-anchor.

This layer is downstream of the source-axis `g→k` mapping and reuses the
existing `EvidencePackage`/`FieldResultEnvelope` contracts. The ordinary helper
is `features/group_field_hierarchy.py:build_axis_field_hierarchy`; the existing
`build_group_axis_potential_package(*, scene_namespace=None)` factory preserves
legacy mode and appends hierarchy outputs when a non-empty namespace is given.
the hierarchy implementation used `evaluate(source_envelopes)` without changing
the then-current shared contracts. The existing runner's
`_package_contract(..., scene_namespace=...)` includes the
hierarchy identity and target union. Independent subset/full contract tests
check stale/fresh comparisons; the runner status is a write-time receipt, not
evidence of live editing or recomputation.

`scripts/design/group_level/run_group_field_hierarchy_ifc.py` replays retained
envelopes and same-plane geometry without loading IFC. The existing output-only
renderer adds complete indexed family views and a family matrix when hierarchy
artifacts are present. No new execution framework, public export or room-model
field was added. The [implementation plan](superpowers/plans/2026-11-01-group-axis-field-hierarchy-implementation.md)
retains the historical 52 helper/package/freshness tests and 4 runner/preview
tests. Final recorded checks are 8 helper tests (42.33s), a post-change targeted
invariant test (1 passed, 7 deselected, 22.40s), and 3 renderer tests (35.72s).
Compilation and the exact replay/renderer CLI executions exited 0.

The current replay `outputs/design/group_axis_field_hierarchy_ifc/replay_v2/` preserves
37 leaves, 1,369 leaf cells and 4,112 legacy outputs, and adds 30,156 hierarchy
outputs: 703 families, 26,011 family cells, 1,332 residual edges and 668 exact
event pairs are recorded. There are 34,268 total outputs and index entries.
The source SHA-256 is
`1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`, project
GlobalId is `2uGd6yom9GZe5$z7LfbGW0`, plane is `ifc-world-plan`, and 51 retained
input hashes are recorded. Status is `fresh` with `recompute_required=false`.
The current preview `outputs/design/group_axis_field_hierarchy_preview/run_20261101T101331Z/`
has 17 matching artifact hashes, 14 matching input hashes and complete indexes;
107 retained files are unchanged. Independent audit covered 314,167 actual
source references and 1,332 residual summaries, and found retained `S`/`J`/
topology equal to v1. Detailed manifests and checks are in
the [hierarchy evidence record](project/evidence/group-axis-field-hierarchy-v1.md).

V2 repairs frozen-contract direction/status/audit omissions: canonical modulo-
180 endpoints and valid descriptor admission; no-axis/zero-mass unavailable
states; anchor contribution mass/fraction and positive-contributor `anchor_only`;
profile leaf-cell coverage/status counts; residual known mass/mean; actual
original cell target references. Browser-facing rational pairs use exact decimal
strings while machine integer pairs remain intact. V1 and its old preview are
retained as historical evidence of the earlier omissions/display failure.

The owner inspected the final report/status/metadata/code/test changes and
three offline family PNGs: H204 has G10/G12 anchors but 37 support rows; H159 and
H174 are overlapping incomparable tops with 27 shared references and G06 support
0.227040/0.592176. The same geometry, 0..1 scale and orange anchor outlines were
accepted. H174's narrow `[89.9999974008°,90°)` lifespan is a scale fact, not
robustness. Browser file-URL policy blocked local HTML; no workaround was used.

The actual singleton subset was tested; it was not a singleton observation in
the original 37-group full scene. Missing/invalid axes, zero clarity/mass,
cancellation, exact event ties and other planes remain unobserved in that scene.
`<90°` describes a direction band;
spatially separated parallel organizations remain indistinguishable, and
`n_eff` is not an independent sample count. Live UI, browser interaction,
metadata edit counters, real rotation/undo, real-world cluster validity and
cross-package fusion are not accepted by this slice. Final independent audit
had no remaining blockers; the owner authorized completion of `.16.4`, all Task
4 subitems and parent `.16`. This is owner acceptance, not user review or
real-world cluster validity. Frame/geometry/fusion work is not started here.

The output-only diagnostic runner
`scripts/design/group_level/run_group_candidate_recipe_diagnostic.py` compares
parallel one-step proposal shapes from the retained geometry observations. It
reuses stored IFC-derived projections and emits complete-scope plane-local SVG
views; it does not implement candidate inference, attribution, membership,
strength, closure, or winner selection. The two diagnostic recipes remain
parallel and unresolved until the Stage-2 review gates are satisfied.

The set-level diagnostic runner
`scripts/design/group_level/run_group_set_candidate_diagnostic.py` converts
the retained pair observations into multi-group component views. Its
nearest-neighbour and contact graphs are chaining baselines, and its
complete-link views expose the current geometry-only limitation. Candidate
selection, authored membership, attribution and strength remain deferred.

Both group runners now write `package_contract.json` and a stable
`package_status.json` using the shared read-only freshness protocol in
`features/field_core.py`. The status payload is the planned UI handoff: a future
Analysis consumer reads `freshness`, `recompute_required`, `reasons`, and
`affected_targets` directly and does not infer freshness from visual manifests or
per-envelope status. UI implementation, UI-triggered automatic recomputation and
target-level dependency graphs remain deferred. The package entries above now
own execution and validated cache reuse; core freshness assessment remains
read-only. The core does expose
a caller-supplied package-graph cycle validator; it does not maintain a registry
or schedule dependency traversal automatically.
The runner-written status is a write-time receipt comparing the newly created
contract with itself; a later consumer must compare the saved contract with a
freshly built current contract. Each runner checks all declared artifact paths
for non-empty readable bytes, but does not validate artifact contents or hashes.

```mermaid
flowchart LR
    domain["AnalysisDomain + frame + query context"] --> core["Field core\nvalue schema + status + provenance"]
    core --> lookup["exact lookup / batch lookup"]
    core -. optional capability .-> sample["spatial sample / projection"]
    core -. optional capability .-> topology["topology / distance operator"]
    occupancy["pre-resolved physical occupancy / plan components"] --> free["FreeSpaceField\nimplemented exact-cell instance"]
    core --> free
    demand["body or route demand\nfuture separate channel"]
    evidence["geometry / semantic / space evidence"] --> relation["relation field\nobject -> candidate group"]
    core --> relation
    b3["load_discrete_space_field\nexisting frozen loader"] --> adapter["B3AdapterView\nimplemented read-only adapter"]
    adapter -. maps validated records .-> core
    core --> viz["build_field_layer_manifest\nimplemented manifest; Spec002 runner renders output-only HTML/SVG"]
    evaluator["evaluate_scene"] -. explicit owner-approved bridge only .-> bundle
```

The core shares domain, frame, query context, value schema, representation,
status, and provenance across spatial and relational uses. Exact lookup and
batch lookup are required; interpolation is optional and is not required by a
relation field. Physical occupancy, distance, demand, and influence remain
separate channels. Occupancy and measured distance do not decay; decay is an
explicit influence/operator parameter.

The implemented status gates are: malformed required input is `invalid`, a
missing domain or channel is `not_available`, a valid target outside an
available domain is `outside`, insufficient evidence is `unknown`, accepted
substitute-backed whole-height results are `conditional`, and complete
original-backed scope is `established`. A `conditional` sample must carry a
non-empty explanation of its representation limitation; status alone cannot
hide why the value is bounded.
The detailed decision is in
`specs/001-field-kernel-free-space/owner-decision.md`.

The owner verification command for the focused US1/US2 checks, unchanged B3
loader baseline, and US3 replay reports **74 passed**. The final isolated US4
precision-repair evidence reports **67 new plus 74 existing = 141 passed**.
It covers core status
and immutability, adapter identity/status mapping, manifest state separation,
loader compatibility, and deterministic design-only replay. The B3 JSON
loader, `evaluate_scene`, `room_analysis_model`, default overlay, complete
free-space geometry, clearance, runtime `FieldBundle`, and live evaluator
promotion remain unchanged or future work. The Spec002 output-only SVG/HTML
renderer is a separate implemented runner and does not alter those layers. US4
is accepted as an isolated
slice; B3/live promotion and constitution ratification remain open.
