# 家具组归属证据场实施计划

**2026-12-23 当前优先项 · [G5 指定 IFC 全包验收](#g5-file-run-20261223)**

G0–G4 已通过既定技术检查。下一步用当前 IFC 文件入口验证 11 类工作、12 项执行，交付能查到每个读数及其依据的同源平面图册。预检、实模计算、独立复核与用户阅图分别记录。阶段 2 的候选规则讨论仍跳过，阶段 3 未启动。

**证据包第三、四项复核 · 全场读数与缓存复用**

- [x] 三包已通过加工出口提供平均质心距离、方向重复、类别件数重复、整套形态与尺度重复。每个指标按原家具组读数，切换选中组不改变计算。已修正 Axis 仅自身支持的判断，补全 Local Trend 缺失参照说明。435 项定向测试通过。见[实施记录](2026-12-15-evidence-global-fields.md)、[37 组历史四联图](../../project/evidence/evidence-global-fields.png)和[逐组读数](../../project/evidence/evidence-global-fields.csv)。
- [x] 第四项复核已完成。Distance、Axis、Local Trend 和 Trend Alignment 减少了重复解码、距离求解、组几何测量和跨进程方向计算。616 项定向测试通过，13 组受控对照的输出标识、内容指纹和命中状态一致。存储沿用现有格式。见[整改与验收记录](../../project/evidence/evidence-reuse-implementation.md)。轴网位置评价继续悬置，Geometry Relation 保留成员对审计用途。
- [x] **指定 IFC：Distance 完整场景重复。** 欧氏原始发布只登记一次，37 组、666 对实测 3.56 MB。首次、同进程暖读和新进程完整快照回放的五份结果指纹分别一致。666 对、37 个均值、1,332 个非自身调制值独立核对无差异。新进程 Axis 仍独立核验距离。见[计时与峰值内存](../../project/evidence/evidence-reuse-implementation.md#指定-ifc-复测)。
- [x] **跨包复用同一场景来源。** Geometry Relation 审计、Trend 默认返回、Axis、Form + Scale、Grid 和 Scene Grid 已使用可重验的引用。2、3、4 组对照未再展开完整计算场景。已验证同组来源、跨组错绑拒绝与历史回放。见[跨包复核](../../project/evidence/evidence-reuse-implementation.md#共享来源与墙高修复)。轴网位置评价继续悬置。
- [x] **Local Trend 墙高核验。** 共用逐网格的正式投影规则，保留独立轮廓与三维接触核验。指定 IFC 的 B4 范围内该墙恢复为 4.5 m，37 组综合 A/B 从 `partial` 恢复为 `computed`。见[单墙对照](../../project/evidence/evidence-reuse-implementation.md#共享来源与墙高修复)。G5 保持开放。
- [x] **接近度加工的来源清单去重。** 37 组、666 条对称倒数接近度从 95.75 MB 降到 0.90 MB。展开与旧版逐字节相同；旧缓存直接命中，原 Axis 引用可读。完整快照同进程暖读接近度 19.66 → 9.07 秒，Axis 两个出口合计 51.83 → 20.58 秒。见[实测与边界](../../project/evidence/evidence-reuse-implementation.md#接近度加工的共享来源)。
- [ ] **性能后续，单独评估。** 新进程第一次获取距离时的场景准备、暖读时原始证据反复转字节仍较慢。复用前须排除可变引用造成的同址内容变化，并保留独立的上游和数值核验。当前第四项复核已收口，G5 仍开放。

**轴网评价当前决定（阶段 2B.6b）**

- [x] **方向场 D 已完成并复核。** 各家具组对照同一轴网，按组读取 `paired_direction_deviation`。越低越对齐。仅覆盖局部时标明 `partial`。本次 41 项定向测试通过，其中 32 项覆盖 Trend 方向输入、[D 的加工输出](../../../features/group_grid_alignment_processing.py)、缺值、覆盖范围与缓存读回，9 项核对[斜轴网、旋转及角度积分](../../../test/test_group_grid_alignment_contract.py)。
- [ ] **轴网位置评价（Grid / Frame、Scene Grid）悬置。** 暂停处理和探索，保留已有记录与试验。仅在用户明确要求恢复后继续。此项不阻塞其他工作，`.6b` 整体仍未全部完成。见[悬置范围](#当前-checklist-之外的远期规划2026-11-23)。

**结构复核后的决定**（见[证据索引](../../project/group-evidence-design-index.md)与[Trend 验收清单](../../project/evidence/group-trend-alignment-field-package-v2.md)）

- [x] Geometry Relation 保留成员对审计、诊断图和实验用途。暂不增加独立包入口或组级聚合。
- [x] Trend Alignment 已升级为独立证据包。已验证跨进程读回、下游复用双通道结果和命中时跳过方向计算。217 项回归通过，覆盖小场景与受控 IFC，用例范围见上方验收清单。

**[阶段 2B.6f](#isovist-package) 已完成独立证据包技术验收。** 见[指定 IFC 的 Owner 阅图与接收范围](../../project/evidence/isovist-ifc-20261215.md#isovist-owner-reception)。下文早期的 `.6f` 未启动或未勾选记录保留当时状态。阶段 2 仍跳过、未完成。

**2026-12-08 有限本地接收完成：**完整 source 与确认域门已接入主目录；最终修复独立 SPEC/QUALITY 通过，主目录 339 项及保留 Body 重算通过。四项基线缓存限制延期，G0–G4 只涵盖受验代码／合同；G5、`.6e` 整包与用户正式验收保持开放。接收、回退和最终身份见[接收记录](../../project/evidence/local-trend-owner-acceptance-20261208.md)。下方按日期保留实施历史与原 Stage 2／.6d／.6f／Stage 3／Grid 位置边界。

**2026-12-03 `.6e` 单独实施续记（部分）：**用户后续已授权按 R55 实施；
原“只讨论设计、实现未启动”记录保留为当时状态。隔离工作线的确认域／完整原组
准入 helper 已独立验收并本地提交 `46994497a8aa3096e850e41df470df9c24653246`，
23 项范围测试及 15 项相关 reducer 测试通过。墙／组事实层现已独立验收，
在 own-JJ 工作线定向提交 `dcc7aad409c7d0852f656ef70ccf818719d363eb`：
四模块 139 通过、1 历史 IFC 样本跳过，SPEC PASS／QUALITY Approved；
未解析墙支撑不冒充完整长度／预算。A/B 数值核现也已独立验收并定向 JJ 提交
`ae027b4db7cb7e8c399c642a08d284bebc4d95b4`：最终 25 项及独立数学探针通过，
已知零汇总问题已修复；初轮宽集 231 通过、1 历史跳过及夹具定位适配另记。
发布／缓存已定向 JJ 提交 `1a77cfd214eb444aa67ba881e97fba2c3fc84575`：
scope 审计绑定修复后独立 43 项与公开 API 拒绝／重建／零工作暖命中探针通过，
SPEC PASS／QUALITY Approved。旧包统一入口与 adapter owner 类已在 Task5 验收，
定向 JJ 提交 `15c4646e6d607c42fd34a53ca1e380114d8a79f4`：最终独立 233 项及三项
回归探针通过，56 路径逐字节匹配。Task6 原生输出路径已在 `1c9644ed` 本地验收：
原失败探针与独立 224 项通过。完整既有回归已执行：4264 通过、58 跳过、19 失败、
10 准备错误；退出后 69 路径匹配，失败与缺失输入逐项分类，不宣称整项目全绿。
Task 7 已实现 A/B 逐原组对、原组墙四贡献和四流节点／全场同平面读取，并用独立 pin
重读旧发布。157 项相关检查通过。最终独立复审与版本以实施证据指向的收据为准。
实际 live 接线、真实当前域、浏览器、图面和感知验收仍开放。
G0–G5 与 `.6e` 整项
继续未勾选。阶段 2 仍跳过、未完成；`.6d` 暂缓，`.6f` 和阶段 3 不启动。
具体范围、失败和 JJ 回退原因见[实施证据](../../project/evidence/group-local-trend-adaptation-implementation.md)。

<a id="stage2-current-priority-20261201"></a>

**2026-12-01 当前状态（用户决定）：阶段 2 继续跳过、未完成；排列暂缓。**
`.6d` 全空间排列模式包继续保留在本 checklist 中，标为**暂缓、未完成**，
移除其作为阶段 2 完成必要条件的要求；对应 `.6` 契约审阅一并暂缓。
暂缓不等于已完成或删除，也不因轴势前置已完成而自动恢复。
阶段 2 的已完成子项和证据继续保留；其余未完成门当前标记为跳过，不自动补勾，
也不因新增包而自动进入阶段 3。缺少依据的量尺和规则仍须明确保留未决，不能补默认值。
在 `.6d` 后追加 `.6e` 本地趋势适配包与 `.6f` 视域遮挡包的设计及完成任务，
均保持未勾选。当前单独开启独立子 chat，先与用户讨论 `.6e` 设计；实现尚未启动。
Grid 最终位置保持原暂停范围，Form + Scale 既有验收与标定未决保持开放。

<a id="confirmed-region-scope-gate-20261202"></a>

**2026-12-02 统一运行范围要求（用户新增，改造尚未实施）：**所有模型级分析的
被评对象准入资格及查询位置始终由用户设定、当前有效的确认分析域约束。用户要求评估／
推进此前各包的范围门接入；不是只约束未来`.6e`。源码确认用户记得的是既有B4
墙体围合机制：候选确认后直接成为`AnalysisDomain`，也可另行创建原生`IfcSpace`
再采用为域；不要求先写IFC。Saved Region、候选名或历史manifest不能代替当前
确认／freshness核验。复用精确shell／holes及墙源引用，不再写围合算法。
当前自由空间／路径链已有域约束，趋势／势／Form＋Scale／Grid等入口尚未统一
执行；以下新增任务保持未勾选，不能把设计要求写成已实现保证。

**2026-12-08 主目录接收后的 G0–G4 技术裁定：**下列五项仅就已测试的代码／合同范围勾选；
最终本地 accepted 身份待本轮主目录独立审查后写入外部收据。完整原组准入、当前 owner、缓存前拒绝、
ABA、暖缓存重验与显式 retained 入口均有专项回归。指定真实源的当前确认、
全包冷暖运行、原位图和用户验收继续由 G5 单独负责，不能由此关闭 G5 或 `.6e`。
[逐项证据和限制](../../project/evidence/local-trend-owner-acceptance-20261208.md)。
原 2026-12-02“尚未实施”与 12 月 3 日“保持未勾”段落保留为当日历史。

- [x] **G0 原家具组边界规则：**记录R29已确认的正面积跨界组规则：只要部分
  正面积在域内，就纳入并计算完整原组；零面积边界接触只保留审计，不进入数值计算。
  缺失几何保留不可判定。范围准入不改原组成员，不能以裁片替代完整原几何。
- [x] **G1 共用确认域前置门：**在模型准备／各包业务入口验证source、plane、
  request、candidate、域轮廓及当前确认；验证先于当前缓存读取／发布。缺域、
  未确认、失效或冲突拒绝运行，不回退全模型。B4生成／确认是前置准备，不构成
  对其自身的循环依赖；不将几何业务规则塞进`field_core`。
- [x] **G2 趋势／几何关系／势与hierarchy接入：**按准入scope准备原组及组对，
  在计算前接门；重建范围内聚合／支持／家族，不靠最后过滤输出或隐藏图元。
- [x] **G3 距离／Form＋Scale／Grid接入：**各实际入口及retained replay共用
  范围绑定；保留完整原组质心、Analysis测量与原PCA。协调Form＋Scale／Grid
  既有无域裁切query合同，不能只填`FieldQuery.domain_id`绕过保护。
- [x] **G4 当前缓存与范围发布：**scope变化重建targets／pairs，重算依赖完整
  scope的加工；纯几何读数只按真实依赖复用，发布前重验当前域绑定。版本化
  受影响合同／缓存身份，保留历史产物，不改标旧全模型结果。
- [ ] **G5 指定源及独立验收：**核验指定IFC真实身份、确认域、全部原组准入
  清单、完整成员、域内外／洞／跨界／缺证／失效及冷暖缓存行为；使用真实同源
  平面图与manifest展示全部当前结果。现实源未覆盖的分支留未覆盖，既有测试
  仅作回归；完成独立SPEC／QUALITY后才勾对应改造项。

<a id="g5-file-run-20261223"></a>

**G5 文件入口的执行顺序 · 2026-12-23**

- [x] **核对指定文件和入口。** [源文件与原组逐项对照](../../../outputs/design/ifc_preflight_20261223/g5-input-crosscheck.json)核实路径、字节数、SHA-256、IFC4、项目和毫米单位。直接从 `IfcRelAssignsToGroup` 取得的 37 组、95 件家具逐组匹配上次 G5 的成员记录，组 ID 与本次预检的准入清单相同。[执行入口](../../../adapters/ifc_evidence_jobs.py)的 12 项任务经 `check_jobs(file_jobs())` 核对通过。
- [x] **核对已完成的文件预检。** [清单](../../../outputs/design/ifc_preflight_20261223/checklist.html)记录 S3 为 0 红、22 黄、903 绿。[预检实施记录](2026-12-23-ifc-evidence-preflight.md)覆盖小型 IFC 整批运行。实模每次启动仍由 `run_ifc_batch` 重新核验当前文件、平面、确认区域、原组和成员。任一红灯阻止整批计算及缓存读取。黄灯允许执行，保留替代来源或未决原因。
- [ ] **同一批次首次计算。** 用独立空目录、0.5 m 格距、1.5 m 眼高运行当前全部任务，记录各包目标、组对、状态、引用、耗时与峰值内存。优先核对[旧验收记录](../../../outputs/design/g5_luna/owner/acceptance.md)中缺输入的三条链路，即轴网到 Grid 和 Scene Grid、类别与替身到 Form + Scale、同批 Free Space 到路径距离。核对视域是否引用同一份 Free Space。留意历史 Local Trend 合跑的内存中止。
- [ ] **解释黄灯的实际影响。** 在同批结果里追查未决视线、家具类别映射和三面墙的局部高度。[墙面试算](../../project/evidence/field-output-chain-next-steps-20261223.md#实模验收前的范围和墙高复核)提示坐标精度差异。须逐段核对当前剖面与原墙的对应。缺证时保留未决，不能回填历史高度。此项随整批核验，不要求先消除黄灯。
- [ ] **复核复用和失效。** 同进程再读并重启后读回，逐通道比较目标、数值或区间、单位、状态及来源。对有缓存的发布分别记录命中和重算，特别核实 Form 原始发布、Hierarchy、Isovist 与 Local Trend。核对当前来源或请求变化后的失效范围。该 IFC 未出现的分支保留未覆盖。
- [ ] **同源图册和独立验收。** 按[各包输出定义](../../project/evidence/field-output-chain-next-steps-20261223.md#现有两种出口怎样连到场)分别展示各量。结果索引要能把组、组对、站位及成员审计定位到图面和原始记录。标明缺值、范围排除及依据。旧图册可选的距离调制轴势与当前默认方向重复度分别列明，未请求的通道不沿用旧值。独立复核规格与实现质量后记录技术结论，用户阅图另记。文件验证不代替现场采集验证。

墙参照继续采用R27的“域内全部墙 ∪ 生成该region所用围合墙”，按原墙身份
去重；边界墙参照保留不等于扩大被评域。R55补齐相关部分规则：正面积域内墙部分及与全部边界环有正长度真实结构接触的支撑；内部墙洞边界不能漏掉。B4已扣除墙实体，且wall_source_refs可能覆盖整个相连墙网，不能直接用其当精确围合墙名册。参见[完整方案§3–5](../specs/2026-12-02-group-local-trend-adaptation-design.md)。规则已记录，运行时归属／范围门及验收仍未完成。
具体文件、当前保护与依赖顺序见[范围门改造草案](2026-12-02-confirmed-analysis-domain-scope-gate.md)
及[讨论R28](../../project/group-local-trend-adaptation-design-note.md)。本项不批准
`.6e`评分或源IFC写入；范围规则落定后的必要验证按既有指定源及当前确认域输入
门执行，本轮尚未运行。阶段2跳过未完成，`.6d`／`.6f`／Grid最终位置和
阶段3均不自动恢复。已完成历史子项不撤勾，也不冒充本轮范围改造验收。

<a id="form-scale-owner-receipt"></a>

**2026-12-01 owner 主目录已本地接入：** 保留原 source 与 main 两条历史；
当前算法 v3 真实回放与新图已独立核验。37 组／95 成员／666 对／4386 成员行不变。
[owner 接收记录](../../project/evidence/group-form-scale-owner-acceptance-2026-12-01.md)
持续维护以下门，不以局部技术通过替代整包验收。

- [x] 接收历史双主图用户认可与候选实现，独立 196 项回归；原接收记录保留。
- [x] 当前 v3 真实 IFC 冷暖／无复用、新静态原位图与数据独立核对；107 文件 hash 一致，SPEC／QUALITY PASS。
- [x] 用户于 2026-12-01 查看当前 v7／算法 v3 两张出口函数发布指标静态原位图，明确回复“无问题”；新版图面验收完成，准确图片身份见 owner 接收记录。
- [x] 保存 source 检查点 `8ffc0ddb`；构建双亲整合候选，保留 owner 接收记录。
- [x] 整合候选独立 SPEC／QUALITY 审阅通过；原样主目录回归 343 项通过，关闭隔离目录名导致的一项导入失败。
- [x] 主目录接入、实际导入和 27 文件 source 一致性核验；33 受验文件及 Pixi manifest／lock 前后不变。
- [x] 最终文档独立 SPEC／QUALITY 复核、本地 accepted 检查点与干净 child；[内容验收](../../../.superpowers/sdd/form-scale-owner-integration-20261201/independent/final-content-review.json)与最终外部 `final-receipt.json` 记录身份。
- [ ] 自动浏览器交互单独验收；当前 file URL 被工具策略阻止。
- [ ] 跨型号／有效变体实物及量尺验证，另据证据裁定 `.6c`；整项保持开放。

产物留在 source 工作区，入口见 owner 记录。新版 v3 静态图现已取得用户认可；历史 v1 接受独立保留。
reference field、距离融合、Grid 最终位置和排列不自动恢复。下方记录保留当时状态。

**下一项评估（2026-12-01）：** `.6c` 可见的双主指标静态结果已由用户接受，交互和实物量尺仍待验证。阶段 2 当前跳过；`.6d` 排列继续暂缓保留。新增 `.6e` 本地趋势适配包与 `.6f` 视域遮挡包，当前先在独立子 chat 讨论 `.6e` 设计，未启动任何新包实现。

**2026-12-01 候选工作线续作，owner 整合另行执行：**当前发布接口 v7／算法 v3 已从指定 IFC 真实重新取几何并运行完整数值，保留 37 组、95 件、666 对、4386 原成员行。历史 v1 用户图面认可继续保留。

- [x] 核对受验字节、指定源及同源 plan geometry，并保存 12 文件本地 jj 回退点 `5f375cb5`。
- [x] 当前算法 v3 真实 IFC 冷跑、同请求暖命中零内核调用、无复用全量对照。
- [x] 沿用已认可完整原位布局生成新版两个主要指标 PNG/SVG、交互页及矩阵，并实际查看静态两图。
- [x] 独立实际无复用重放及新结果／缓存／图值审计：1332 完整分数证据、4386 成员行、666 组对穷举配对、216 静态读数均通过，SPEC PASS／QUALITY PASS。冻结清单／diff／本地 checkpoint 交接入口见[本工作线 checklist](2026-11-24-group-form-scale-implementation.md#current-v7--algorithm-v3-real-replay--2026-12-01)；owner 接收和整合另行执行。
- [ ] 自动浏览器交互仍未验：本地 file URL 被工具策略阻止。owner 的主目录接入和受影响回归另行执行。
- [ ] 跨型号／有效变体实物样本和量尺仍不足，`.6c` 整项保持 open；reference field、距离融合、Grid 位置及排列不启动。

本轮[真实回放记录](../../project/evidence/group-form-scale-implementation-v1.md#v7-algorithm-v3-real-replay-20261201)不覆盖下方历史决定；推进时同时维护此处与工作线 checklist。

**2026-11-24 Form + Scale 实际交付续作：**按用户“进行，但测试不是最终”的要求，
已完成 14 种真实替身采样／角预算对照，并用现有包发布全部 37 组／95 成员／666 组对／
4386 成员关系及缓存重放。新增仅设计脚本和独立 HTML 结果阅读器，详见同一
[执行证据](../../project/evidence/group-form-scale-implementation-v1.md)及
[实际结果页](../../../outputs/design/group_form_scale_view/real37-20261124/index.html)。
数据嵌入／JS 检查通过；浏览器因 URL 无法验证而停止，视觉检查尚未完成。
工程配方未标定，真实距离仍未接入；`.6c` 整项仍开放，`.6d`／Grid 最终位置继续暂停。

**2026-11-24 Form + Scale 来源更正：**用户要求只采样既有 Analysis／MassPatch 替身，不采样原始 Body。本包保留源面的重叠／内部面积，H/L/W 明确为替身范围；不是并集外皮或精细本体相似。[合同 v2](../specs/2026-11-24-group-form-scale-output-numerical-contract.md)覆盖下方历史来源选择。更正代码、资格、量尺和缓存已通过 122 项专门测试、独立 SPEC／QUALITY 及两组五成员全部源数组／640 采样点核对；旧 Body 产物／验收仍保留。`.6c` 标定及全场建筑学验收开放；`.6d` 与 Grid 最终位置维持暂停。

**2026-11-24 Form + Scale 单独获准实施（Body 来源历史）：**用户要求自检并尝试设计／代码实现，覆盖下方历史 `.6c` 暂缓状态。纯内核及五渠道来源／缓存发布已独立 SPEC／QUALITY PASS；指定两组 IFC 源三角面直读入口已通过最终独立验收；全部 Tasks 1–3 SPEC／QUALITY PASS，最终专门回归 102 项、共享接口回归 186 项通过，详见[执行证据](../../project/evidence/group-form-scale-implementation-v1.md)。`.6c` 整项仍不勾：参数标定、全场区分力和建筑学验收尚待完成。排列 `.6d`、Grid 最终位置维持暂停。

**2026-11-23 本地主目录整合已由 owner 接受：**Grid 源码研发历史及暂停决定已接入主工作区，
独立 SPEC／QUALITY 验收通过；[整合 checklist／回滚／图面位置](../../project/evidence/grid-owner-integration-2026-11-23.md)
记录 G0–G5 与验收证据。D 已完成、最终位置暂停的决定不变，整体 `.6b` 不勾全完成；
阶段 4 末项之后的远期位置规划保留，不自动启动新任务。

**2026-11-23 执行记录。** Grid／Frame 包的旋转／方向 D 已完成。位置指标尚未正式定案，暂停设计、实现及可视化迭代。已有位置代码、技术测试和图面保留为试验记录。当前范围见清单开头的轴网评价决定。

- [x] **Grid 旋转／方向 D：已完成。**保留既有独立输出、固定 `[0,1]` 尺度及已认可方向图；本次不再迭代。
- [ ] **Grid 位置：未定案、暂停、远期规划。**移至[当前 checklist 最后一步之后](#当前-checklist-之外的远期规划2026-11-23)，不阻塞当前其他任务，不自动恢复；这不自动启动 `.6c`、`.6d` 或其他暂缓工作。

**2026-11-19 历史执行顺序（已由上方 2026-11-23 决定覆盖）：**Grid（原称 Frame，`.6b`）与形态／尺寸（Form + Scale，`.6c`）是两个独立证据包；当前只推进 Grid。形态／尺寸不是 Grid 的组成部分或前置依赖。

- [x] **确认两包独立及当前优先级。**依据用户本次指令“先更新大 checklist……现在我们只先做 grid”；此前建议转入 `.6c` 预审不再作为下一步。
- [ ] **当时仅推进 `.6b` Grid（历史）。**保留 `.6b.2` 已完成的实现、缓存、指定 IFC 验证及图面认可；整体 `.6b` 仍未完成。后续 Grid 增量继续在现有设计笔记与本清单中维护，不重复已完成验收，也不因本次顺序确认自动启动超远期多网、开放网或 live UI。
  **当前增量 `.6b.3` 已完成：**Grid 包已补齐通用生命周期状态出口，核验原始输出不变，并完成指定 IFC 冷启动／重复命中／失效状态回归与结果收口。
- [ ] **当时暂缓 `.6c` 形态／尺寸包（历史）。**2026-11-24 用户已单独授权第一版实现，当前状态以上方记录及 `.6c` 为准。`.6d` 排列包继续保留为后续规划。

**2026-11-02 当前执行前置（用户新增授权，距离实现暂停）：**所有分析先采用“选定墙体围合区域 → 在选定相机分析平面上的投影”。指定 IFC 的相机 → AnalysisPlane → S4 墙域投影与显式确认已在[前置实施计划](2026-11-02-wall-domain-camera-prerequisite.md)的 S4 产物中完成。本授权仅覆盖相机/选墙/确认及真实 IFC 验证所需 UI 接线，不扩展分组 UI 或提前执行距离算法；下文 `.17` 距离设计/readiness 门已于 2026-11-03 通过；独立实施计划随后执行。

- [x] **.17.P0 定位前置缺口与复用源：**独立审计确认指定 IFC 无 drawing camera / IfcSpace，主树缺工作流闭包，Spec008 实际磁盘实现可复用；已有 WORLD SI domain mesh → camera-plane 投影接缝，不另写变换器。
- [x] **.17.P1 恢复相机/选墙工作流：已完成。**独立 jj workspace `order_analyzer_group_distance` 已恢复必要闭包并保留较新证据包代码；40/40 目标哈希、51 项组/轴回归、220 项输入契约回归（1 skipped）和独立审阅已记录。相机域测试的 4 个 `octa` 导入失败保留为环境证据，不归因于恢复模块。
- [x] **.17.P2 指定 IFC 原生相机与墙候选可视化：已完成候选准备。**当前源指纹、实际加载源码字节、相机平面和 5 个真实墙体候选已记录在 `outputs/design/wall_domain_camera_prerequisite/run_20261102T210601Z/`；候选仍未确认。
- [x] **.17.P3 显式选定并确认墙域、冻结输入：**已确认 S4；相机、`AnalysisPlane`、source revision、request identity、candidate identity 与 confirmed domain identity 已冻结并记录。P3 完成时距离实现尚未开始；当前实现/验收状态见 `.18`，楼板、画布及家具包围盒不可替代。证据：`outputs/design/wall_domain_camera_prerequisite/run_20261102T210601Z/s4_confirmed_manifest.json` 与 `s4_confirm_result.json`。 **Selection superseded, 2026-11-03:** 用户红线纠正为右侧家具大厅及左侧连接通道；历史 P3 execution 保持完成，纠正的 S3 intended-domain confirmation 已依据 fresh accepted/active manifest/result 冻结（`.18.C2`），纠正 rerun 已完成（`.18.C3`），user review 待完成（`.18.C4`）。

> **执行约束：**执行本计划时必须持续维护本文 checklist。每完成一个任务，先补上验证命令或审阅证据，再勾选对应项；失败或阻塞时保持未勾选，写明原因，并停止依赖该项的后续任务。范围或设计需要变化时，先更新 spec 和 checklist，再继续。不得用诊断夹具通过来代替生产实现或现实有效性证据。

**目标：**在不把家具组当作 ground truth、不强制唯一分区的前提下，按已审阅 spec 建立输入契约门、真实证据审阅门，以及门通过后的候选记录和完整作用域归属证据场。允许得到“证据场可用、标量读数仍未决”的结果。

**状态：**阶段 1 已实现并通过指定回归。阶段 1B.0–1B.6 已按当前真实 IFC 的覆盖范围完成交付与自检：37 组、95 成员、666 组对全部有几何关系 envelope 和对应 JSON/SVG，完整 manifest 与图面样本已核查。扩展契约测试在保留的真实 scene/description 上重放通过；未独立重提几何。重叠、共享成员、missing/invalid/partial 等本源未出现的分支仍未覆盖。用户于 2026-10-27 对总览、分离及接触示例的审阅答复“合理”，阶段 1B 用户审阅门已通过。阶段 2B.0 已建立证据包最小通用规范；阶段 2B.6a.4a–4b 已补充并验证派生输出承载契约及通用输出函数执行模板；阶段 2B.6a.5 已实现并复用指定 IFC 验证全场 axis-only 合力输出；阶段 2B.6a.7–.8 已完成组间 axis-relation 诊断及其接入，覆盖 37 组、666 个无序组对、2,664 个独立关系通道输出。势包 `g→k` 支持映射已完成指定 IFC 保留来源回放；用户于 2026-10-31 查看矩阵和平面图后答复“不错，我理解了”，owner 接受当前参考支持视图范围，.11a/.12/.12.6 已完成。2026-11-01 owner 冻结 hierarchy spec .14，完成 .15 plan；.16.1-.16.4 和总体 .16 已在最终独立 audit 无 blocker 后获 owner 接受。当前为 `outputs/design/group_axis_field_hierarchy_ifc/replay_v2/` 与 `outputs/design/group_axis_field_hierarchy_preview/run_20261101T101331Z/`，frozen-contract 与 JSON.parse 精确整数显示修复完成；旧 v1/preview 和失败保留为历史。这是 frozen axis-only retained/offline 范围的 owner 接受，不是 user-reviewed 或现实 cluster validity 接受。browser/live UI、metadata counters、其他 planes、跨包融合、候选推断、几何/Frame/Form+Scale 包及新 IFC 几何提取未由本轮验证或启动。

**依据：**[目标对齐与范围边界](../../project/grouping-goal-alignment.md)、[非概率强度 spec](../../project/grouping-strength-spec.md)、[协议执行结果](../../project/evidence/grouping-strength-design-protocol-results.md)、[输入清单切片计划](2026-10-26-group-attribution-field.md)。

## 固定边界

- AuthoredGroup 是有来源的输入事实，不是真值。只有明确 `furniture_group` 标记或 adapter 明确声明的等价标记才合格；空组只留审计，不进候选节点；重复引用只在身份和证据计数中去重；失效引用留存并带状态；共享对象保留在每个引用它的合格组中，不作 first-wins，也不自动视为互斥。
- 候选是可重叠、嵌套、并存、未覆盖全域的组织假设。候选提议、完整作用域归属场、组 profile 和下游势契合分开处理；明确且可解析的互斥只否决端点共同进入一个候选，不清零端点读数。
- unknown、partial、invalid、conditional、conflict、not_available、not_evaluated 和 incomplete 都保留状态、原因与来源，不换成数值零。范围外于 proposal extent 但仍在冻结作用域内的单元可报告边界张力；scope 外实体不补 field cell。
- 不批准概率语义、标量 `M` 公式、权重、阈值、跨候选归一化、唯一 recipe/winner、UI、公共 API 或 `room_analysis_model` 形状变化。不新增依赖；不恢复 Stage B 合成标签拟合路线。
- legacy dictionary 只使用其逐对象 marker 能表达的信息；不合成空组、悬空引用或共享成员事实。`analysis_scene_view` 的单值 `group` / `region` / `furniture_group` 投影及其旧消费者保持兼容，不从中反推共享关系。canonical contract 继续拒绝重复和悬空引用。
- 本轮增补的首个证据包只使用组间几何关系：成员对的原始/归一化边界间隙、接触、正面积重叠、重叠面积和 witness/source refs。它们是结构化观察，不是支持分数、势强度或正式归属边。
- 证据包通过共享 `FieldResultEnvelope` / `EvidenceChannelRecord` 接入；不新增第二套 field kernel、通用插件框架、DSL、job/result registry 或隐式 selector。后续证据包可以自带几何计算和规则，但必须输出同一类 target/query/channel/status/source/provenance 契约。
- 包内输出规则由证据包自己的必需输出函数计算；共享 `EvidencePackage.evaluate()` 执行函数，并用 `EvidencePackageOutput` 校验返回结构、状态、量尺元数据、来源渠道和完整输入保留。不得覆盖/删除输入渠道；归一化不自动代表跨包可比，且本契约不定义融合公式。该校验保证结构与来源契约，不代替对包内计算公式的科学审阅；直接构造输出对象仍可用于现有兼容/序列化路径。
- **本阶段唯一现实数据源（依据历史项目记录推断并暂锁定）：**`outputs/full-rhino-ifc-2026-09-23/live-rhino-10500-furniture-groups.ifc`。任何新运行只读此 IFC；不得换用其他 IFC、SVG、手工拼接 NeutralScene、模拟组/家具/几何或缓存旧观测冒充本轮结果。既有协议夹具只是历史设计审查记录，不是本阶段的数据或现实验证。
- **阶段 1B–4 全程数据边界：**所有新测试运行、读数比较、盲审、recipe/search/profile 诊断与结果只能由上述指定 IFC 的实际记录和从其几何计算出的观测产生。不得新建模拟布局、组、成员、几何、关系或预置读数；不在 IFC 中出现的情形记为“未覆盖”，不得造样例补齐。阶段 0/1 已有夹具与测试仅保留为历史设计或回归证据，不得作为阶段 1B–4 的输入、通过依据或现实有效性证据。
- **源文件身份门：**2026-10-27 在当前工作区观察到该路径文件为 `408618044` bytes、SHA-256 `1C97E93D5C6F6E2F2430816ACA2D2F72BB44FED1AC98AFA3AED567AE905CC077`。历史关系实验使用同一路径但记录的是 `408617800` bytes、SHA-256 `018fca31c0d5b0a952d74baa52cd7da56a4a1a36e6df2e5c5f070a0ca35a1240`；历史图和计数不得代表当前字节版本。每次运行前核验路径、长度和 SHA-256，并读取/记录当前 IFC schema、project GlobalId、单位和 group/member 身份；指纹与本计划记录不符时停止，不自动改用新输入或旧输出。
- 关系几何只从该 IFC 的明确 `IfcGroup.ObjectType == "furniture_group"` 成员声明、成员 `IfcFurniture` 的 `Body` 几何及其 IFC placement 得出。沿用现有只读 IFC→NeutralScene/`describe_group_relations` 几何路径，应用 source unit/placement 转换恰好一次，再投影到 `scene.context.analysis_plane`；统一线性观测单位并在输出中记录 source unit、转换、frame、容差和算法版本。用户于 2026-10-27 确认当前先采用 world-XY，但不能将其写死在证据包或绘图规则中；未来由相机功能提供新的场景平面，查询、计算和绘图须共同读取该平面。没有合格 `AnalysisDomain` 时，当前结果和平面图明确标作 world-XY 诊断投影，不称为生产分析平面。
- 每个跨组成员对只观察边界距离、面积归一化间隙、接触、正面积重叠/重叠面积，并保留 IFC group/member/source refs、witness、状态和共享成员依赖。当前 `_member_pair_observation` 的计算依据是 Shapely 投影多边形的边界距离与交集面积；接触由间隙容差和非重叠共同定义。组级归并仍 deferred；几何相近、接触或重叠均不生成支持边、候选、成员归属、势或强度。
- **可视化是每次新运行的交付门：**结果必须配套由同一指纹 IFC 生成的平面图；真实家具投影/组身份作为底图，间隙 witness、接触、重叠及不可用/失效状态有清晰区分和图例。不得只画代表性组对而隐藏其余结果：每个 envelope/组对都必须可在完整图层、分幅图或可索引的逐组对平面图中找到，manifest 必须把结果 ID 映射到图面并与 JSON 结果数核对。图及 manifest 显示 IFC 路径/指纹、schema/project identity、坐标 frame、单位、投影说明和 diagnostic-only 边界；缺失几何仍以 ID/status 标出，不补画虚构几何。
- **阶段 2–4 可视化门：**每个新读数、盲审观察、recipe/搜索诊断及可用 profile/field cell 均须能在同一 IFC 指纹生成的平面图中定位；用标注、图层或分幅展示完整结果，并由 manifest 映射结果 ID 与图面。不能合理投影到平面图的内容须标明不可映射并阻断该结果被当作已完成证据，不得仅用汇总表或文字替代空间结果。

## Checklist 维护协议

1. 本文是执行中的唯一状态清单。每个任务完成后，在 checklist 中附上通过的命令、报告路径或审阅记录，再将 `[ ]` 改为 `[x]`；仅开始、部分完成或代码已改但验证未过，都不能勾选。
2. 任务失败、输入资料缺失或前置门未通过时，保留 `[ ]`，在同一项后加 `BLOCKED — 原因 / 所需证据`，并停止所有依赖该项的任务。不要把“未决”记成“通过”。
3. 每次开始新阶段前先检查前置门的 checklist 和证据。若要改变范围、状态语义、recipe 规则或输出形状，先修订 spec/计划并记录审阅，再恢复执行。
4. 每次阶段交接前更新“执行记录”：记录当前门、已完成项、阻塞项和下一项。保留其他工作区改动；jj 优先用于后续版本/工作区管理，不提交、不推送，除非用户另行授权。

### jj 可追溯执行协议（用户确认后启用，2026-10-27）

- 每个实验/实现增量开始前，先记录 `jj status`、`jj diff --stat`、当前
  change id、bookmark 和 `jj op log` 的最新操作；不把未相关 dirty work 静默
  丢弃或重置。
- 用户已授权为本次开发保留本地可回溯历史，但不授权远端 push。对已完成的
  当前基线先建立带说明的本地 checkpoint，再在其子 change 中进行 seed/seed-set
  实验；实验与基线的变更说明必须明确区分“文档/计划”“诊断实现”和“生产实现”。
- 每个增量完成后记录 `jj diff`、验证命令、产物路径和 change id；失败时保留
  失败 change 和日志，不把失败结果改写成通过。需要撤回时优先使用 jj 的
  `jj op log` / `jj op restore` 或恢复到明确的父 change，不直接删除工作目录。
- 本计划不自动执行 `jj git push`、合并或重写远端历史。任何后续 checkpoint
  都只在当前 `codex/group-attribution-evidence-field` 工作线上保留，除非用户
  另行指定 bookmark 或发布动作。

## 计划任务

### 阶段 0：复用已完成的设计审查基线

- [x] 复用协议报告中已重放的 I/C/S/F/D/P 诊断矩阵；其结论只证明夹具表达能力，不证明生产路径或真实量尺。证据：`docs/project/evidence/grouping-strength-design-protocol-results.md`。
- [x] 复用已独立审阅的非概率强度 spec；将标量映射、家族融合和现实校准继续列为未决。证据：`docs/project/grouping-strength-spec.md` 状态与第 5、6、8 节。
- [x] 复用已完成的 AuthoredGroup 输入清单切片，不重做 inventory helper；本计划仅追踪切片审查发现的剩余状态传播和 IFC 空组缺口。证据：`docs/superpowers/plans/2026-10-26-group-attribution-field.md` 与当前实现。

### 阶段 1：对齐输入身份和状态语义

**范围：**只修复中立场景输入事实的传递与审计，不改变旧投影、canonical 拒绝规则或任何候选/强度算法。

- [x] 在 `group_self_description` 的逐组 eligibility 记录中传播 inventory 的 `input_completeness_status`，不要把 partial/invalid 输入报告成 computed；区分输入完整性与几何计算状态。证据：`test_neutral_eligibility_preserves_input_status_separately_from_geometry_status`。
- [x] 调整 IFC group 适配，使显式空 `IfcGroup` 仍能作为 NeutralScene 输入事实到达审计；空家具组标为审计项，不产生候选节点。保留普通 IFC 组的非家具角色，不推断其资格。证据：`test_adapter_retains_empty_ifc_groups_for_authored_group_audit`。
- [x] 增加 partial、全失效引用、显式空 IFC 家具组的回归断言；确认重复引用仍只计一次、共享对象仍映射到所有合格组。证据：`test_neutral_eligibility_preserves_input_status_separately_from_geometry_status`、`test_empty_authored_furniture_group_stays_in_audit_not_eligibility`、`test_neutral_group_description_keeps_inventory_edges_and_deduplicates_geometry`、`test_inventory_preserves_authored_group_edges_without_collapsing_shared_members`。
- [x] 回归确认 canonical contract 仍拒绝重复/悬空引用，`analysis_scene_view` 的兼容投影不变，legacy 路径不补造其无法表达的事实。证据：阶段 1 回归命令覆盖 `test/test_canonical_layout_contract.py`、`test/test_scene_contract.py`、`test/test_group_self_description.py`；221 passed。
- [x] 同步 `docs/software-architecture.md`，只记录实际输入流和审计边界；未声称候选、归属或强度算法已实现。
- [x] 运行 `pixi run pytest test/test_authored_group_inventory.py test/test_group_self_description.py test/test_ifc_bonsai_adapter.py test/test_canonical_layout_contract.py test/test_scene_contract.py -q`；结果：`221 passed in 772.39s (0:12:52)`。focused regressions：`3 passed in 0.28s`。

**阶段 1 执行结论：通过。**输入资格状态、IFC 空组保留、重复/共享/失效引用审计及旧边界的指定回归均通过。架构文档已同步。此门只允许进入阶段 1B 的几何关系场；尚未实现或审阅阶段 1B。

**阶段 1 通过条件：**输入身份规则在 inventory、IFC adapter 与 group description 输出间一致；所有回归测试通过；strict canonical 与旧兼容投影保持原约束。未通过则停在此阶段。

### 阶段 1B（增补）：建立仅组间几何关系的首个证据场

**进入条件：**阶段 1 已通过；若阶段 1 尚未完成，只能先写契约测试和文档，不得把几何观察接入生产场输出。

**本阶段目的：**把现有 `group_self_description` 的组间成员对几何观察包装成可审计、可重放的关系场记录，作为后续证据包的最小接入样板。这里的“场”只表示结构化关系证据；不把“近/接触/重叠”解释成同场支持，也不派生势1相似度、正向支持、候选、强度或 winner。

**现实输入：**本阶段新增实现、测试运行和诊断产物只使用固定的真实 IFC 路径及通过源文件身份门的字节版本。不得创建模拟布局、家具组、成员几何或关系结果；历史实验只作方法背景，不能替代当前输入重跑。每次产生的关系结果都必须能在同一 IFC 的平面图中定位。

**首个证据包输入/输出契约：**

| 项目 | 契约 |
| --- | --- |
| 输入 | 指定 IFC 中阶段 1 合格的 `AuthoredGroup` 对、其 IFC Body 几何来源、冻结作用域、`FieldQuery`（`domain_id` 表示 scope，`frame/plane/height_band/tolerance/revision` 保留查询上下文） |
| 目标 | 每个稳定排序的组对产生一个 `target={kind: "furniture_group_pair", id: canonical_json([group_a, group_b]), identity: ...}`；组 ID 先规范排序，再以无歧义的紧凑 JSON 数组编码，避免合法组 ID 含分隔符时碰撞；不能随输入顺序变化 |
| 几何通道 | `boundary_gap`、`contact`、`positive_area_overlap`；观察中保留 raw/normalized gap、overlap area、member-pair 列表和 witness/source refs |
| 状态 | 保留 computed/partial/invalid/not_available/not_evaluated 等原始状态；shared-member 作为依赖诊断保留，不改写成支持或冲突 |
| 记录边界 | 每个结果是一个 `FieldResultEnvelope`，包含 `FieldQuery`、channel records、source IDs、package provenance、解释和 cache identity；不生成 `field_projection` 或标量值 |
| 可重放性 | 当前指定 IFC 的路径/长度/SHA、来源/查询/证据包算法/模式版本进入 fingerprint；pair、channel、member-pair 和 source refs 稳定排序；相同输入重复运行得到相同结构和 identity |

**证据包适配规则：**未来证据包可以在自己的适配模块中计算几何或读取标签，但不能把规则写进 `field_core.py`；`field_core.py` 只负责共享结果契约、状态冻结、来源审计和 cache identity。几何首包必须复用 `_group_relations` / `_member_pair_observation`，不得复制 Shapely 几何计算；组级 `raw_boundary_gap`、`contact`、`overlap` 仍保持 deferred，首包只包装现有 member-pair observations。所有关系数值必须来自本阶段身份门通过的 IFC 运行；没有出现在 IFC 中的几何情形不得用合成对象补造，记为未覆盖。

- [x] **1B.0 锁定并资格化唯一 IFC 输入。**只读核验固定路径、文件长度、SHA-256、IFC schema/project GlobalId、长度单位、精确家具组身份及成员引用；确认当前版本与上方观察到的指纹一致。核验 IFC 文件前后 hash 相同；输出本阶段 source manifest。资格检查确认 37 组均为精确家具组标记、95 条成员引用均指向有 Body 表示的 IfcFurniture，且没有重复 GlobalId 引用；Body 表示的几何有效性留待真实关系提取阶段核验。证据：`docs/project/evidence/group-attribution-ifc-source-manifest.json`；`pixi run python` + IfcOpenShell 0.8.5 只读清单检查；文件前后 SHA-256 相同。任一身份/单位/几何资格与预期不符则停止，不复用旧 hash 下的历史 PNG/JSON。
- [x] **1B.1 先写 IFC 驱动的契约测试。**`test/test_group_geometry_relation_field.py` 只读取通过身份门的 IFC，经现有 adapter 和关系描述路径取得真实组对，断言 envelope 的 target/query/channel/provenance、`field_projection is None`、描述性通道和无 support/strength 语义；由 manifest 的 37 个真实组推导并核验 666 个无序组对。验证命令：`pixi run pytest test/test_group_geometry_relation_field.py -q`；结果：`1 passed in 1441.70s`（2026-10-27），第二次运行修正适配器规范 `ifc-group:<GlobalId>` 后通过。不得用模拟场景或历史产物替代。
- [x] **1B.2 实现最小几何包适配器。**`features/group_geometry_relation_field.py` 提供 `build_group_geometry_relation_envelopes`，复用 `describe_group_relations(scene)` 的 member-pair observations、状态、shared-member 依赖和来源 witness，按稳定 pair ID 输出 `FieldResultEnvelope`；未修改公共 API、canonical validation 或 `room_analysis_model`。证据：上述 IFC 驱动契约测试通过。
- [x] **1B.3 接入共享 field 契约。**三个几何通道均为 `EvidenceChannelRecord`，保留 descriptive polarity、状态、source refs、单位和 provenance；缺失/失效不填零；使用 `build_field_result_cache_identity`。证据：上述 IFC 驱动契约测试断言 channel set、descriptive polarity、无 support、source/input fingerprint 和非空 identity。
- [x] **1B.3a 临时复用投影。**组关系路径复用本次 `analysis_scene_view` 已计算的未平移几何投影，避免重复投影；不建立跨调用缓存或新的缓存机制。验证：`pixi run pytest test/test_group_self_description.py -q`，42 passed（2026-10-27，仅为既有逻辑回归，不计作指定 IFC 的 1B 现实证据）。
- [x] **1B.4 基于指定 IFC 做回归验证。**核查 666 组对/4386 成员对均为 computed、source refs 和共享依赖元数据与本源一致、组对排序稳定；每组对选一个真实 computed 成员对复算正反方向，共 666 样本；同一真实 description 重建 envelope 的值与 identity 一致。证据：本阶段结项记录及 `outputs/design/group_geometry_relation_field_ifc/run_20261027T165920Z_fb0d96/artifact_validation.json`，修正测试在保留的真实 IFC 现场重放 `1 passed in 5.88s`，exit code 0。未独立重提几何；正面积重叠、共享成员、missing/invalid/partial/unavailable 分支本源没有，保持未覆盖，不代表状态传播已验证。不得构造模拟几何补覆盖。
- [x] **1B.5 同步场与证据包文档。**新增 `docs/project/evidence/geometry-relation-field-package-v1.md`，描述场基础模块、首包输入输出、状态和未决边界；同步 `docs/project/grouping-goal-alignment.md`、`docs/software-architecture.md` 和 `docs/indoor_layout_evaluation_matrix_architecture_memory.md`，只记录已实现的共享 Field core 接入和首包边界，不提前声称完整归属场或 free-space/live promotion 已完成。证据：上述四份文档已更新。
- [x] **1B.6 生成并审查 IFC 平面图结果。**本轮产物目录 `outputs/design/group_geometry_relation_field_ifc/run_20261027T165920Z_fb0d96` 含完整 envelopes、plane-local geometry、666 对 JSON/SVG、overview 及 view manifest；全部 667 SVG 解析通过，每个 envelope 与 pair JSON/图面一一对应。总览、最近/最远分离组对、接触组对 PNG 已目视审阅；逐对完整性为结构/manifest 检查，不声称逐张目视。运行前后源 hash 一致，图面包含源身份、平面、单位和 diagnostic-only 标记。证据：`artifact_validation.json`、下方结项记录及首包文档；独立只读产物复审认可当前源覆盖范围内交付。
- [x] **交接门：用户审阅几何关系场。**2026-10-27，向用户说明审阅范围为总览中的投影布局、分离示例中的来源组及最近边界、接触示例中的投影接触；用户答复“合理”。这是展示结果的样本审阅认可，不扩大为全部状态/其他平面或归属强度的认可。下一步先讨论阶段 2 所需的证据用途和规则；新证据包仍须逐个讨论输入/规则/状态/输出。

**阶段 1B 通过条件：**唯一 IFC 源身份经核验且运行前后未变；每个合格组对都能得到可审计的几何关系 envelope；状态、共享成员依赖、source refs、query 和 fingerprint 可追且重放稳定；所有结果均可在本轮 IFC 平面图中定位；没有 selector、formal membership edge、positive support、strength、winner 或概率语义。通过后先停下来审阅几何场，再讨论下一个证据包。

**执行记录（2026-10-27 续）：**1B.1–1B.3 的真实 IFC 契约测试首次运行发现测试期望使用裸 GlobalId，而适配器规范身份为 `ifc-group:<GlobalId>`；修正测试身份编码后重新运行通过。两次运行均读取同一 manifest 指纹 IFC；首次失败不计为通过证据，第二次 `1 passed in 1441.70s` 作为当前证据。由于全 IFC Body 三角化成本约 24 分钟，后续验证不得未经审阅擅自改用抽样、旧 hash 产物或模拟场景。

**执行记录（2026-10-27，投影复用）：**`_neutral_scene_view` 将本次未平移的投影组件留在私有 view 元数据中，`_neutral_inputs` 和已接受的 trend 替身几何复用这些组件；没有改投影算法或几何/状态语义。`pixi run pytest test/test_group_self_description.py -q` 通过（42 passed），其中既有合成回归仅用于代码兼容检查，不作为 1B 现实证据。完整 IFC 状态审计及全结果平面图仍未完成。

**执行记录（2026-10-27，分析平面与合并验证）：**当前使用场景提供的 world-XY；证据包新增 query plane 与 scene plane 一致性校验，绘图复用同次关系描述的平面局部多边形。1B.4/1B.6 的 IFC 契约测试与全量报告合并在一次加载中进行，不引入持久投影缓存。早先仅打印平面名称的遗留加载已结束；首次报告运行因检阅发现名称字段和审计变量错误而中止，不计作通过证据。两项 checklist 保持未勾选，待修正后的真实运行与图面审查。

**合并验证失败记录：**`pixi run pytest test/test_group_geometry_relation_field.py -q -s` 在 `1193.51s` 后失败于 shared-member provenance 的比较：Field core 冻结后的 `member_ids=()` 与原描述的 `member_ids=[]` 内容相同，测试直接比较嵌套容器却把冻结类型差异当成事实差异。修正为逐字段比较状态及成员 ID 列表，未修改生产数据或几何规则；失败不计通过。下一轮加 `--pdb` 保留意外失败时的真实计算现场，避免丢失数据后反复加载 IFC。

**扩展验证与重放记录（2026-10-27）：**下一轮 `pixi run pytest test/test_group_geometry_relation_field.py -q -s --pdb` 发现测试引用被公开 description 过滤掉的私有 `_tolerances`；修正为读取 `scene.context.geometry_tolerance`。该外层运行最终仍为 `1 failed in 1356.70s`，不计通过。调试器保留本轮真实 IFC scene 和 description；重载修正后的测试，仅将 loader/descriptor 返回值指向这两份真实对象，再执行同一测试的 nested pytest，得到 `1 passed in 5.88s`、exit code 0、对称性样本 666/666。通过证据是保留真实计算现场的重放，不是新一轮独立完整 IFC 几何提取；identity 检查也是同一 description 的 envelope 重建，不声称独立提取可重复性。

**阶段 1B 结项记录（2026-10-27，交付待用户审阅）：**源文件长度 `408618044`、SHA-256 `1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`，运行前后及独立只读产物复审一致。37 组/95 成员产生 666 computed 组对、4386 computed 成员对，其中 4370 gap、16 contact、0 正面积 overlap；16 组对含 contact，666 组对也均有正 gap，组对类型不互斥。共享成员依赖为 0；666/666 组对有可追 source refs。全部结果已映射到本轮 `run_20261027T165920Z_fb0d96` 的 pair JSON/SVG 和 manifest；667 SVG 均可解析，总览、近距、远距、实际接触 PNG 样本可读。后续 SVG 文案/来源元数据刷新只使用本轮保存的 polygons/pair JSON，未修改几何观测、envelope 或 IFC。报告 helper 为 `scripts/design/group_level/render_group_geometry_relation_field_ifc.py:write_report`，由测试传入本次计算结果，不负责加载 IFC。详见[首包验证记录](../../project/evidence/geometry-relation-field-package-v1.md#current-verification-and-limits)及产物 `artifact_validation.json`。据此勾选 1B.4/1B.6；本源没有的重叠、共享成员、missing/invalid/partial/unavailable 分支及其传播保持未覆盖。world-XY 从 scene context 读取，其他平面/相机接入尚未验证。下一项仅为用户审阅几何场；阶段 2–4 不推进。

### 阶段 2：完成读数与现实解释性决策门（当前跳过、未完成）

**2026-12-01 状态覆盖：**阶段 2 整体继续跳过；已完成子项和历史证据不回滚，
未完成子项保持未勾选。阶段 2 不因本次新增证据包任务而自动恢复，也不自动触发阶段 3。

**进入条件增补：**阶段 1 与阶段 1B 均已通过，或其未决影响已记录并得到审阅；阶段 1B 的结构化几何观察不得被当作强度或现实解释性证据。

**Form + Scale 设计定稿时记录（2026-11-24，实施前历史）：**[正式合同 v1](../specs/2026-11-24-group-form-scale-output-numerical-contract.md)固定五个渠道：原组 `group_description`，原组对 `composition_comparison`、`group_member_form_difference`、`member_form_scale_relations`、`spatial_context`。表达形式重复／变化、具名高度／水平范围对比和空间参照，推导及旧方案审查留在[研究笔记](../../project/group-form-scale-context-research-note.md)。形态用归一化 Body 表面平均 EMD 与完整等成员运输，精确 cF／DF∈`[0,√2]`，数量单列。尺寸从完整 Body 测量，最小矩形同优边长不同逐项留 ambiguous；所有成员对保留 cF、H/L/W 和固定组 ID 顺序的 B/A 倍比，状态／来源逐量保存，不按最优 T 筛行，不再输出 DS|F 或第二尺度优化。合同已补齐量尺、坐标／up 输入、v1 均匀角网格和必填采样／测量／求解参数责任，不编 K／M／容差默认值。实际参数标定、Body／变体资格、实现及 IFC 验收仍待完成，`.6c` 整项不勾；无新代码、替身、数值／几何实验或计时。Analysis trend 资格不等于形态资格，原组边界、功能冲突及 raw-only 默认保留；`.6d` 和 Grid position 不恢复。

**Form + Scale 不重复分支设计补充（2026-11-24，实施前历史）：**正式合同 §1 明确形式重复、重复中的变化及形式差异均属有效关系；形式不同仍看具名尺寸的联系／反差和空间参照，不以重复为计算门槛。不新增分类器、阈值、输出或结构部位归因；原定数值合同及实现／IFC 待验状态保持。

**当前交接（2026-10-27）：**阶段 1B 样本审阅已获用户“合理”的答复。用户随后确认距离的软关联方向，并澄清上层组没有硬边界、不作“是否同组”的二值判定，但需可描述的组织功能以计算总体朝向。用户对“候选组织方式（这里简称组织视图）→完整 scope 软参与→总体方向/离散度”结构表示暂时同意；“组织视图”不是新增对象，只是对计划/spec 中 candidate `k` 的解释性称呼。该结构作为讨论基线，尚未批准候选 recipe、参与公式、阈值或成员对到组对的聚合；`seed/seed-set` 也只是待审提出方案，不是原计划既有机制，也不隐式加入方向相似性证据包。下一项讨论候选如何提出，以及距离怎样转成软参与程度；涉及输出/汇总边界时先增补 spec/checklist，再实施。需要用户回答时停止。下方真实比较、盲审及 recipe 等未执行项保持未勾选。

**试验增补（2026-10-27）：**用户同意先试 seed 思路。先做只读诊断：以现有真实 IFC 运行产物中的每个 AuthoredGroup 作为 seed，输出其对完整 scope 的组对距离剖面和可定位平面图；只保留原始/汇总几何观察与相对排序，不生成 participation、membership、support、strength、candidate closure 或 winner。该试验用于检查表示是否足以承载“总体方向”的后续输入，不改变阶段 2 的正式 recipe/读数决策。

**证据结构渐进原则（2026-10-27，用户确认）：**证据包、证据通道、Envelope 与最小证据分辨率先作为可演进的工作契约，不在首个几何包之后提前锁死最终组合方式。每新增一个证据包，先记录其输入数据、几何/标签规则、原子观察、通道、Envelope 目标、状态与来源要求；实现后检查现有结构是否能无损承载这些事实。若不能，先扩展契约并记录审阅，再继续实现；不得为了适配旧结构而丢弃原始观察、共享依赖、状态或来源。只有在多个真实证据包都完成结构审阅后，才裁定最小证据分辨率、跨通道派生规则和是否允许显式的有向证据组合。任何组合都必须保留输入通道和来源链，不能自动压成总分。

- [x] 将协议夹具已覆盖的完整 candidate×scope 表示、scope 外事实、状态分层、依赖引用、profile 覆盖和 singleton 缺证据视为设计诊断基线；如阶段 1 暴露新的契约缺口，只补那个缺口，不复制既有矩阵。证据：协议结果报告及 `scripts/design/group_level/run_group_attribution_field_slice.py`、`run_group_attribution_protocol_followup.py`。
- [x] **阶段 2A：seed 关系剖面诊断（仅表示试验）。**从现有指定 IFC 的完整几何关系产物生成每个 AuthoredGroup 作为 seed 的完整 scope 关系剖面和逐 seed 平面图；只输出 raw/normalized gap、contact/overlap 状态、source refs 与相对排序，不输出 participation 或任何归属/强度读数。验证命令：`pixi run python -m scripts.design.group_level.run_seed_candidate_profile_experiment`；外部审计确认 37 个真实 seed、666 个组对、每 seed 36 个关系、每 seed 37 个 scope 成员、37/37 SVG XML 可解析、source fingerprint/query plane 对齐，且 `participation_formula=null`、`strength_formula=null`、`candidate_closure=not_evaluated`。证据：[`group-seed-relation-profile-experiment-v1.md`](../../project/evidence/group-seed-relation-profile-experiment-v1.md) 与 [`run_20261027T_seed_profile_v1`](../../../outputs/design/group_seed_candidate_experiment/run_20261027T_seed_profile_v1)。该项只证明表示试验完成，不批准 seed recipe、参与度或强度；下一步为用户审阅少量 seed 平面图。
- [x] **阶段 2A.1：并行候选提议形状诊断（geometry-only）。**复用同一指定 IFC 的 seed profile 与组级投影，分别运行 `nearest-neighbour-one-step` 和 `contact-only-one-step`；每个 recipe 覆盖 37 个 seed，并为每个 seed 保留完整 37 组 scope、proposal extent、`closure_status=not_evaluated`、proposal evidence、原始 gap/contact/overlap 观察、状态、source/dependency refs 和平面图。不得生成 participation、membership、support、potential、strength 或 winner，也不选择唯一 recipe。验证命令：`pixi run pytest test/test_group_candidate_recipe_diagnostic.py -q`（2 passed）；`pixi run python -m scripts.design.group_level.run_group_candidate_recipe_diagnostic`；独立审计确认 74/74 SVG XML 可解析，最近邻 extent 为 34 个 2 组、3 个 3 组，接触 extent 为 8 个 1 组、26 个 2 组、3 个 3 组。证据：[`group-candidate-recipe-diagnostic-v1.md`](../../project/evidence/group-candidate-recipe-diagnostic-v1.md) 与 `outputs/design/group_candidate_recipe_diagnostic/run_20261028T_parallel_v1/`。该项只完成并行形状诊断；recipe 语义、闭包、归属读数和强度仍未决。
- [x] **阶段 2A.2：集合级候选诊断（geometry-only）。**将组对观察构成多组候选视图，比较最近邻关系图连通分量与接触关系图连通分量；候选只记录 `proposal_extent`、完整 scope、关系/来源引用和 `closure_status=not_evaluated`，不生成 authored membership、participation、potential、strength 或 winner。验证命令：`pixi run pytest test/test_group_set_candidate_diagnostic.py test/test_group_candidate_recipe_diagnostic.py test/test_group_evidence_unit_boundary.py -q`（6 passed）；`pixi run python -m scripts.design.group_level.run_group_set_candidate_diagnostic`；14+21 个集合视图、35/35 SVG XML 可解析、每套覆盖全部 37 组。证据：[`group-set-candidate-diagnostic-v1.md`](../../project/evidence/group-set-candidate-diagnostic-v1.md) 与 `outputs/design/group_set_candidate_diagnostic/run_20261028T_set_level_v1/`。该项只确认多组候选的表示方向；connected-components 仍是 chaining baseline，正式 selector、闭包和强度仍未决。
- [x] **阶段 2A.3：集合级连通与 complete-link 对照。**在同一真实 IFC 关系图上增加 maximal-clique/complete-link 诊断，并保留孤立组为 singleton diagnostic view；只比较集合形状，不生成 membership、participation、potential、strength 或 winner。验证：`pixi run pytest test/test_group_set_candidate_diagnostic.py -q`（2 passed）；更新 runner 生成 82/82 可解析 SVG。结果为最近邻 connected-components 14 个集合（含 3～4 组链）、接触 connected-components 21 个集合；最近邻 complete-link 23 个 2 组集合，接触 complete-link 16 个 2 组集合加 8 个 singleton。结论是当前 geometry-only 证据会在连通分量中链式合并，在 complete-link 中退化为两两集合；不能靠继续调这两个图规则得到稳定的多组组织视图。证据：[`group-set-candidate-complete-link-v1.md`](../../project/evidence/group-set-candidate-complete-link-v1.md) 与 `outputs/design/group_set_candidate_diagnostic/run_20261028T_set_level_v2/`。下一步不再调几何阈值，先讨论并加入第二类证据。
- [ ] **阶段 2B：证据结构适配审阅。**对每个后续证据包逐项记录输入、原子观察、通道、Envelope 目标、状态/来源和可视化定位；检查现有契约能否无损承载。若出现结构缺口，先更新 spec、架构文档和 checklist，再实现该包。阶段 2B 不提前裁定最终最小证据分辨率、跨通道组合或包套包规则；这些决定留到多个真实证据包完成结构审阅后。
- [x] **阶段 2B.0：建立证据包最小通用规范。**复用现有 `FieldResultEnvelope`、`EvidencePackage`、`EvidencePackageOutput` 和 freshness/status 协议，记录每个包必须声明的 producer/function、输入渠道、稳定 target set、query/scope/plane、依赖指纹、输出渠道/量尺、来源继承、失效状态、平面图和 manifest 要求。共享模板只校验结构，不猜测包内公式、候选、归属或跨包融合。证据：[`2026-10-30-evidence-package-minimal-standard.md`](../specs/2026-10-30-evidence-package-minimal-standard.md)。本项完成规范基线，但不表示所有现有包都已重新按该规范运行。
- [x] **阶段 2B.1：势/趋势现有实现审计。**审计 `furniture_frame.py`、`group_self_description.py`、`scene_inference.py` 及既有 trend 证据记录；确认已有组级 `overall_group_axis`、`member_frame`、`member_axis`、`layout_axis`，以及 typed Analysis 来源/状态传播；确认它们尚未接入几何关系 Envelope。历史趋势产物因 IFC hash 过期不可复用；旧测试 monkeypatch 漂移已修复，当前焦点回归 `13 passed`；当前 IFC 样本重放选出 3 个完整组，typed Analysis 均 accepted，四类 estimand 均 computed。证据：[`group-trend-alignment-audit-v1.md`](../../project/evidence/group-trend-alignment-audit-v1.md)。该项只完成现状审计，不批准第二包的最终通道或组合规则。
- [x] **阶段 2B.2：冻结势/趋势对齐包 v1 工作契约。**用户于 2026-10-27 同意以 `furniture_group` 为 target，保留 `overall_group_axis`、`member_frame`、`member_axis`、`layout_axis` 四个并行通道，并分别保留 typed Analysis bindings、source/provenance、状态和诊断证据。该项只冻结结构承载方式；组合、总体势/strength、权重、阈值、candidate/winner 与包套包仍未决定。证据：[`group-trend-alignment-audit-v1.md`](../../project/evidence/group-trend-alignment-audit-v1.md#approved-second-package-working-contract)。
- [x] **阶段 2B.3：当前 IFC 全量势/趋势对齐诊断。**只读运行固定 IFC，覆盖全部合格 AuthoredGroup；为每组输出四通道 Envelope/JSON、source/status audit、同一分析平面的组级可视化和 manifest。不得把诊断结果接入几何关系包的组合、candidate、membership 或 strength；不得用合成布局补足 IFC 未覆盖状态。验证：`pixi run python -m scripts.design.group_level.run_group_trend_alignment_field_ifc` 返回 `status=pass`；当前指纹前后均为 408618044 bytes / SHA-256 `1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`；37 envelopes、每个 4 channels、37 computed / 0 partial / 0 invalid / 0 not_available；148 SVG 与 manifest 条目，独立 XML 解析 `148/148` 通过。证据：[`group-trend-alignment-field-package-v1.md`](../../project/evidence/group-trend-alignment-field-package-v1.md) 与 `outputs/design/group_trend_alignment_field_ifc/run_20261027T224335Z/`。
- [x] **阶段 2B.4：静音单体家具层并审计早期 2D 组间关系。**趋势包公开通道收缩为 `overall_group_axis` 与 `layout_axis`；`member_frame`、`member_axis`、成员绑定和成员明细保留在底层描述/provenance 作为 suppressed audit，不再进入 active `channel_set` 或新图层。组间几何包继续以家具组对为 target，member-pair gap/contact/overlap 只标为 `audit_only`，组级聚合仍为 `deferred`。对照早期 `group_self_description`、`position_grammar`、`column_grid`、region-shape 与 network 设计，只有前者的 semantic/neighborhood 关系登记到当前 envelope provenance；位置模式和柱网关系保持独立证据域。证据：[`group-relation-history-audit-v1.md`](../../project/evidence/group-relation-history-audit-v1.md)、聚焦契约测试 `test/test_group_evidence_unit_boundary.py`（2 passed）。真实 IFC v2 runner 尚未重新执行；旧 v1 产物保留，不可当作 v2 验证。
- [x] **阶段 2B.5：实现 Evidence Package Freshness / Cache Status Protocol。**以现有 `FieldResultEnvelope`、几何/趋势包 runner 和静态 run artifacts 为依据，实现 package contract、cache snapshot、read-only freshness checker；保留 content-derived scene/model identity、edit-then-undo freshness、model/scene/plane/query/recipe/channel/schema invalidation、独立的 algorithm-version stale reason、UI 的 `recompute_required`/`reasons`/`affected_targets`、v1 whole-package invalidation。未实现 automatic recomputation、cache storage/eviction policy 或 local dependency graph。协议与回归证据：[`2026-10-28-evidence-package-freshness-cache-status-protocol.md`](../specs/2026-10-28-evidence-package-freshness-cache-status-protocol.md)、[`test_evidence_package_freshness.py`](../../../test/test_evidence_package_freshness.py)、几何/趋势 runner 的 `package_contract.json` 与 `package_status.json`。真实 IFC 的补充重算验证：[`recompute_report.json`](../../../outputs/design/group_evidence_actual_recompute_ifc/run_20261028T121537.640187Z/recompute_report.json) 与同目录 `baseline_plan.svg`、`rotated_plan.svg`；只覆盖两个真实家具组及内存旋转 17°，证明几何关系包和趋势包实际重算并产生相应变化，源 IFC 指纹未变。此验证不覆盖 37 组全量重跑，也没有势/强度 builder 可测。
- [ ] **阶段 2B.6：全空间排列模式证据包契约审阅。暂缓、未完成；移除阶段 2 完成必要条件（2026-12-01 用户决定）。**保留本项及原草案，不再以该契约门阻止当前阶段 2 收口。历史上因势方向输入未定义而阻塞；轴势已有后续实现，不自动表示排列输入及规则已审阅。已完成旧 `position_grammar` 和 FieldResultEnvelope 审计，确认同一分析平面内全部合格家具组使用同一比较规则、不按 region/position scope 拆分、组内单体排列 suppressed/audit、多模式保留为独立 hypotheses。绝对横纵轴方案已撤回；排列与现有势的用途衔接仍待讨论。当前只授权独立子 chat 解释现有实现及契合判据，不恢复新包设计/实现。契约与讨论记录：[`2026-10-28-global-arrangement-pattern-evidence-package-draft-v1.md`](../specs/2026-10-28-global-arrangement-pattern-evidence-package-draft-v1.md)、[`group-potential-and-trend-design-note.md`](../../project/group-potential-and-trend-design-note.md)。
- [x] **阶段 2B.6a：明确组级 axis-only 势如何复用现有描述。**当前实现只使用家具组整体的 `overall_group_axis` PCA 轴；`layout_axis`、单体 axis/frame 和成员层保持源审计，不参与势。完整场景输出是对当前 supplied authored groups 的 diagnostic summary，不推断 higher-level group、membership、candidate 或 winner。
- [x] **阶段 2B.6a.1：确认已有单组轴强度。**核对并沿用 `overall_group_axis.strength = (lambda_primary - lambda_secondary) / (lambda_primary + lambda_secondary)` 的确定性清晰度语义；保留退化/无效状态，不把它改称潜力强度或概率。证据：[`d6-trend-estimand-owner-review.md`](../../project/evidence/d6-trend-estimand-owner-review.md)、[`d6-trend-implementation-design-review.md`](../../project/evidence/d6-trend-implementation-design-review.md)、[`group_self_description.py`](../../../features/group_self_description.py)。
- [x] **阶段 2B.6a.2：确认组间相似性的观察维度。**用户确认比较无向 `overall_group_axis` 的夹角，也可以比较两组自身 PCA 清晰度；同向但低清晰度的轴关系/合力可以较弱。角度相似和清晰度关系都属于 relation evidence，不直接生成 membership、candidate 或 winner。`cos²(δ)`、清晰度相似和 `min(ca,cb)` 已在 2B.6a.6 获用户确认；尚未实现。
- [x] **阶段 2B.6a.3：确认证据包可内部组合多种观察与逻辑。**一个包可以在保留原始输入的基础上计算可追溯的派生读数；组间关系层已确认分通道输出，不将这些通道压成组合分数。
- [x] **阶段 2B.6a.3.1：确认清晰度的双重工作作用。**用户同意并列保留两种作用：清晰度作为组间轴关系的可信度/支持证据，同时作为上层合力中各组轴贡献的权重；两者分别记录，不互相覆盖，也不直接变成 membership 或概率。
- [x] **阶段 2B.6a.3.2：确认退化/不明确轴的传播。**低但有效的 clarity 保留角度并作为弱方向证据；`undefined`/degenerate 轴无角度可比较，不补零、不造方向，保留状态，聚合时不贡献方向并显式报告覆盖缺口。
- [x] **阶段 2B.6a.4：确认上层合力输出拆分。**用户确认上层聚合至少分别保留 `direction_coherence` 与 `resultant_strength`：同向但整体低清晰度时，一致性可以高而合力强度仍低；退化轴不贡献方向并保留覆盖缺口。具体权重、归一化和离散度公式仍待讨论。
- [x] **阶段 2B.6a.4a：落实证据包输出承载契约。**在共享 `field_core` 中增加不可变的 `EvidencePackageOutput`、`EvidenceOutputChannel`、`EvidenceOutputScale` 和来源渠道引用。输出函数可以由包自行拥有；共享层只校验并记录完整 source envelopes、追加派生渠道、量尺说明、来源链和输出函数版本。测试确认原始渠道全部保留、派生渠道不能覆盖原渠道、JSON 序列化包含两者。证据/spec：[`evidence-package-output-contract.md`](../specs/2026-10-28-evidence-package-output-contract.md)、测试：`test/test_evidence_package_output.py`；验证：`$env:PYTHONPATH='.'; pixi run pytest test/test_evidence_package_output.py test/test_field_core.py test/test_space_field_visualization.py test/test_group_evidence_unit_boundary.py -q`，`33 passed`。当前几何包和趋势包尚未启用派生输出，因为其聚合/相似/合力公式仍未审阅。
- [x] **阶段 2B.6a.4b：建立通用包输出函数执行模板。**`EvidencePackage` 要求包身份、输出函数身份/版本及可调用函数；`evaluate()` 将函数结果交给共享 `EvidencePackageOutput` 校验，确保输出结构、状态/量尺元数据、来源链、去重和完整源渠道保留。只验证结构契约，不替包确认公式科学性或跨包可比性；直接构造 `EvidencePackageOutput` 仍可用，不声称全局强制所有调用方经过模板。spec、架构文档和架构记忆已同步。验证：`$env:PYTHONPATH='.'; pixi run pytest test/test_evidence_package_output.py test/test_field_core.py test/test_space_field_visualization.py test/test_group_evidence_unit_boundary.py -q`（35 passed）；指定 IFC 集成冒烟（真实 2 组，未评估探针，不生成新证据公式）确认 2 envelopes → 2 outputs、`overall_group_axis`/`layout_axis` 源通道完整保留、JSON 可序列化且源指纹前后一致；样本组映射到同指纹的 4 张既有 IFC 平面 SVG，均通过 XML 解析。该冒烟不是 37 组全量验证；当前几何包和趋势包仍未接入派生输出。
- [x] **阶段 2B.6a.4c：落实证据包跨包读回契约（2026-11-09）。**在 `features/field_core.py` 增加显式 `EvidencePackageChannelReference`、`EvidencePackageDependency`、freshness-gated readback、上下文消费入口和依赖图环路校验；保留源包/源渠道身份，不递归嵌入源包对象。`read_evidence_package_channel()` 只做已知身份的原始读取，下游计算通过 resolver/context 执行 freshness 门控；stale/unavailable 渠道只能进入 observation 已脱敏的 audit 视图，任何带 observation 的派生输出都被拒绝。`source_output` 只是评估期 typed handle，发布对象和 JSON 只保留 compact refs。直接自依赖、规范化后自依赖、跨依赖重复声明均由输出边界拒绝；间接环路在调用方提供完整依赖图并调用校验器时拒绝，省略图时不保证间接环路检查，核心不维护 registry 或自动调度。运行时 output 与外围 package contract/status/manifest 的分层已写入设计文档；focused tests 与 compileall 结果以整合清理计划的独立验证记录为准。实现 bookmark 为 `codex/evidence-package-cross-package-readback`，当前 checkpoint `932f5fd0`。本项只落实共享契约，不表示 distance 已接入 potential，也不表示该线已合并主工作区。
- [ ] **未来主线整合门：跨包读回候选尚未并入当前主工作区。**参考线为 `a336524b → 932f5fd0 → 9f071266`，隔离候选 bookmark 为 `codex/evidence-package-integration-cleanup`，当前候选本地检查点为 `f9002bb7`，此前 `51b8c6e7` 仅覆盖共享核心子集。现有 [整合计划](2026-11-09-evidence-package-integration-cleanup.md) Tasks 6–8 已在隔离候选中完成并验证；本轮无 merge/push，保持 mainline、原参考 bookmark、无关 dirty work 和既有 free-space bookmark conflict。共享接口与各包读回完成不等于 distance-to-potential 业务整合；后者仍未实现，且现有 retained distance/potential 使用不同 plane。结果见 [证据记录](../../project/evidence/evidence-package-integration-cleanup-2026-11-09.md)。
- [x] **2026-11-10 rollout：保存输出读回与渠道追溯。**复用现有 provenance method/algorithm/schema、package function/version、`derived_from`、source cache 指纹和显式依赖；无需新增 channel algorithm/snapshot 类。固定 v1 parser 验证 saved identity 与存在时的完整 payload fingerprint，兼容旧无依赖/无指纹发布。独立读回包同时消费不同 target 的同名 distance 渠道，pin 文件 SHA、比较新建 current contract，并以独立 `current_source_envelopes` 核对 target/query/channel_set/cache_identity/raw_status/value/support/source_ids 输入签名；上下文缺失 unavailable，输入/query/plane 不匹配拒绝，顶层 source_freshness/visualization 审计 provenance 不入签名。完整图核对实际声明边；camera-plane free-space/distance 与 world-plane potential/trend/geometry 分开。验证证据见 [最终 retained report](../../../outputs/design/evidence_package_readback/run_20261110T100740Z/report.json)（SHA-256 `0412f58333a142477510cc2cd7755d0054e7a5b3e2ca2c5172e1dd3cfa2a7bfe`）和[整合证据记录](../../project/evidence/evidence-package-integration-cleanup-2026-11-09.md)。
- [x] **阶段 2B.6a.6：审阅并冻结组间 axis-potential relation 层设计。**用户确认完整 authored-group scope 的所有无序组对只作关系查阅地址，不构成配组；分开保留无向夹角、`cos²(δ)` 方向相似、端点 clarity、clarity 相似和 `min(ca,cb)` 共同支持；不输出总分，也不并入全场 resultant。证据：用户于 2026-10-29 确认关系读数，并确认全体家具组范围内两两可查；详细规则见 [`group-potential-and-trend-design-note.md`](../../project/group-potential-and-trend-design-note.md#group-to-group-relation-layer--user-confirmed-design-2026-10-29)。
- [x] **阶段 2B.6a.7：生成组间 axis-potential 关系诊断与可视化。**复用固定 IFC 指纹下现存的 37 组轴 Envelope 和 analysis-plane 投影，产出完整 666 条无序组对读数、方向相似/清晰度支持对称矩阵、可定位组对的中性 IFC 平面图及 manifest；不重提 IFC 几何、不造模拟数据、不画阈值关系边、不做配组。完成验证：所有组对均有记录，四个通道状态/来源可追溯，矩阵对称且对角线不适用，三张 SVG 可解析，结果 ID 可定位。证据：`outputs/design/group_axis_relation_diagnostic/run_20261029T131057Z/` 与 `test/test_group_axis_relation_diagnostic.py`（3 passed）。
- [x] **阶段 2B.6a.8：将已审阅的组间关系层接入 axis-potential 包。**`aggregate_group_axis_potential_outputs` 保留原有组级合力、覆盖与排除诊断，并追加每个无序组对的四个独立关系通道；所有派生通道引用两端 `overall_group_axis`，带独立量尺、状态、来源和版本。关系只作查阅地址，不生成配组、membership、combined score，也不向全场 resultant 追加投票。真实 IFC 保留 Envelope 回放验证覆盖 37 组、666 对、`666 * 4` 输出；焦点回归 24 passed，compileall 通过。证据：`features/group_axis_potential_field.py`、`test/test_group_axis_potential_field.py`、`docs/project/evidence/group-axis-relation-diagnostic-v1.md`。
- [x] **阶段 2B.6a.9：记录未知权重的证据融合研究（2026-10-30）。**记录用户确认的非负/越大越支持约束，保留完整向量；提出同问题、固定配方、完整覆盖下的等语义证据族均值及旁侧权重敏感性诊断。Space Syntax、soft OR、极端值和包内逻辑的适用边界及来源已留档；`g→k` 支持映射及支持值校验仍待审阅实现。本项只确认研究留档，不批准融合公式、实现或下一步顺序变化。证据：[`evidence-field-fusion-kernel-research-note.md`](../../project/evidence-field-fusion-kernel-research-note.md)。
- [x] **阶段 2B.6a.10：将通用规范纳入势包工作边界。**势包继续是当前唯一开发重点；通用模板要求包内保留原始轴/清晰度、派生关系、状态、来源、缓存身份和可视化 manifest。`g→k` 不是现有组对关系的直接改名，而是下一项单独审阅的场参与支持映射。几何、Frame、Form+Scale 和排列包均后移，不在本轮实现。
- [x] **阶段 2B.6a.11：历史 owner 支持映射决策留档。**当时的 owner 草案采用外部组织视图/参考轴、derived 参考的 leave-one-out 与 `group_clarity × cos²(delta)`。此勾选只表示历史审查记录存在，不表示用户批准了新 recipe，也不表示 `g→k` 已实现。**2026-10-30 supersession：**外部身份前置条件由下项 source-axis 草案取代；原审查与执行记录保留，当前决定以 .11a 用户审阅为门。证据：[`2026-10-30-group-axis-potential-field-support-mapping.md`](../specs/2026-10-30-group-axis-potential-field-support-mapping.md)。
- [x] **阶段 2B.6a.11a：用户审阅 source-axis 场身份与支持设计。**owner 已审阅当前 recipe：连续 `S(g,alpha)=c_g cos²(theta_g−alpha)`，每个实际可用 `overall_group_axis` 提供一列锚定参考，全部合格组保留为行；无固定区域/K/阈值/winner。支持是完整 `E` 的参考条件投影，不是通用 `M` 或真实组织簇。自身 cell 保留但排除 non-self profile；另以支持权重一次计算只读软视图方向，不回写参考轴。不新增 proposal envelope 框架，首版不先做 external/derived modes。2026-10-31，用户查看真实 IFC 矩阵及代表场平面图后答复“不错，我理解了”；owner 接受当前可重叠参考支持视图的实现范围，不扩大为现实归属校准或 hierarchy 认可。证据：[`身份与生成协议`](../specs/2026-10-30-group-axis-potential-field-identity-and-generation-protocol.md)、[可视化审阅记录](../../project/evidence/group-axis-source-axis-visual-preview-v1.md)。
- [x] **阶段 2B.6a.12：source-axis `g→k` 技术实现、指定 IFC 验证及 owner/user 结果审阅已完成。**复用现有 source envelopes、`EvidencePackage`/`EvidencePackageOutput`、freshness/status 和同源 IFC 平面几何；`evaluate(source_envelopes)` 签名不变。证据：[`group-axis-source-axis-field-v1.md`](../../project/evidence/group-axis-source-axis-field-v1.md)、下项 .12.6。几何联合、外部/derived reference recipes、UI 与新 IFC 提取不在本项。
- [x] **2B.6a.12.1 输入与身份。**37 个 retained source envelopes 均进入规范 scope，37 个有效轴作 anchor；field ID 纳入 source-axis recipe、query fingerprint 和不可变 anchor identity，package identity 纳入 scope、query/plane、来源依赖、输出渠道与版本且不含时间戳；同内容及反向输入顺序恢复同一输出 identity。非空 scope 无有效轴的专属诊断由 retained-envelope 状态测试验证；empty scope 仍由 `EvidencePackage.evaluate` 的既有非空契约拒绝。
- [x] **2B.6a.12.2 完整支持与来源。**37×37=1,369 个 `(g,k)` cell；每个 cell 保留角度、clarity、状态及两端 `overall_group_axis` lineage；只算 `c_g cos²(delta)`，anchor clarity 独立，四个 pair channels 和全部原 source envelopes/channel records 完整保留。37 个 self cell 的支持等于自身 clarity，且排除于 non-self profile；无 extent 派生。
- [x] **2B.6a.12.3 profile 与下游方向。**37 个 non-self profile 的 expected/valid 均为 36；37 个只读方向描述覆盖 37 个 scope rows、含 self weight/fraction、positive count 和 anchor-only 状态字段。singleton retained-envelope 检查确认 expected=0、coverage=null、profile unavailable、direction anchor_only。方向只用支持一次、不回写参考轴。
- [x] **2B.6a.12.4 契约与缓存检查。**focused tests 覆盖 0°/180°、输出顺序/同内容 output identity、单次 clarity 公式、完整矩阵与 lineage、non-self 分母、无 anchor scope 诊断、纯数学零支持及 doubled-angle 抵消；真实 IFC 回放验证 source/status/freshness 和原 pair 通道保留。真实 IFC 所有 37 轴均 computed；invalid/undefined target、零 clarity、field-level 零总支持/抵消仅由状态/纯数学检查覆盖，未作为 IFC 事实声称。
- [x] **2B.6a.12.5 指定 IFC 回放与图面验收。**复用 pinned SHA-256 `1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`（408,618,044 bytes）的 retained envelopes 和同源 analysis plane；实得 37×37=1,369 cells（37 self、1,332 non-self）。37 个视图均写支持与状态平面 SVG，37/37 XML 可解析；matrix/profile/directions、source manifest、contract/status、报告及 manifest 均可定位。freshness=`fresh`、`recompute_required=false`，未重提 IFC 几何。
- [x] **2B.6a.12.6 owner 与用户结果审阅。**2026-10-31，用户查看完整矩阵及代表场 IFC 平面图后答复“不错，我理解了”，owner 接受当前可重叠参考支持视图；它仍非真实簇/候选强度，平行空间分离不可区分、完全平行 aliases 与标量谐波限制仍适用。checklist、架构和证据包记录已同步；下一项为 .14 冻结 hierarchy/merge spec，再做 .15 implementation plan。证据：[回放记录](../../project/evidence/group-axis-source-axis-field-v1.md)、[可视化记录](../../project/evidence/group-axis-source-axis-visual-preview-v1.md)，最终预览 `outputs/design/group_axis_potential_visual_preview/run_20261031T174219Z/`。本次认可不包含浏览器实际交互、全量测试、现实校准或归并实现。
- [x] **阶段 2B.6a.13：记录基础场自动归并的决策基线与 readiness assessment。**已记录“保留全部基础场 → 场关系 → 多尺度 `FieldFamily`/父场”的 owner 草案；保留方向冗余、non-self profile 相似、共同覆盖、unique residual 与 persistence；complete-link 仅为保守候选，不冻结固定 `K`、winner、硬 membership 或 parent-as-new-anchor；“至少 3 组”明确为未冻结工程建议。笔记同时列出 singleton/two-group/no-valid-field/alias/compressed 边界及实现前缺口。证据：[`group-field-merge-decision-note.md`](../../project/group-field-merge-decision-note.md)。本项只表示决策记录和 readiness assessment 已形成，不表示归并算法已批准或实现。
- [x] **阶段 2B.6a.14：冻结 Field hierarchy / merge spec。**2026-11-01 owner 接受并冻结 [`2026-11-01-group-axis-field-hierarchy-design.md`](../specs/2026-11-01-group-axis-field-hierarchy-design.md)：首版是 `<90°` 连续圆弧方向类，保留全部叶/小族，`J_F(g)=max S(g,k)`，residual 比较 `P\F`，scale persistence 不是时间稳定性；exact dyadic topology/event pairs、状态/namespace/cache seam、完整 retained IFC 图面边界均已写明。无 formal promotion、compression、fixed K、winner、hard membership 或 parent-as-new-anchor。此项只证明 frozen spec 已获 owner 接受，不证明实现或现实解释性。
- [x] **阶段 2B.6a.15：在 spec 冻结后写可执行 implementation plan。**计划已保存为 [`2026-11-01-group-axis-field-hierarchy-implementation.md`](2026-11-01-group-axis-field-hierarchy-implementation.md)，明确四个独立 .16 任务、现有 package/Envelope/freshness 接线、focused Pixi checks、指定 retained replay、全量 indexed plan/manifest 和未覆盖边界。计划自检完成时尚无 hierarchy 实现；后续实现证据见 .16 执行记录。
- [x] **阶段 2B.6a.16：执行 frozen hierarchy plan。**`.16.1-.16.4` 已完成；2026-11-01 owner 最终 GO 接受 frozen axis-only retained/offline 结果及无 blocker 的 independent audit。当前 `replay_v2` / `run_20261101T101331Z` 保留 37 leaves/1,369 cells/4,112 legacy outputs、703 families/26,011 family cells/1,332 residual edges/668 events/34,268 targets；source hash/project/plane 未变，package fresh、recompute_required=false。107 retained files 未变，17 artifact/14 input hashes 匹配，314,167 actual refs 和 1,332 residual summaries 独立 audit 通过，S/J/topology 与 v1 相同。最终 helper 8 passed、post-change targeted invariant 1 passed/7 deselected、renderer 3 passed，compilation/exact replay/renderer CLI exit 0；旧 52/4 tests 为历史范围证据。详见 [hierarchy 证据记录](../../project/evidence/group-axis-field-hierarchy-v1.md)及详细计划。browser/live UI、真实 cluster validity 与后续 Frame/geometry/fusion 不在本次接受或启动范围。
- [x] **阶段 2B.6a.17.0：建立距离模块 owner 设计草案。**草案是可复用的距离计算模块，不是证据包，也不表示已实现；当前势包没有距离通道。距离模块设计与势包的距离使用分开：未来是否把哪种距离变成势包输入，要在模块定稿后另行讨论，不能作为模块工作的前提。证据：[距离模块设计草案](../specs/2026-11-02-group-distance-module-design.md)。
- [x] **阶段 2B.6a.17：完成家具组距离模块设计并通过 readiness 审阅。** `.17.1–.17.7` 的设计核查、`.17.4a` 后端适配裁决、`.17.8` owner/independent acceptance 和`.17.9` readiness 均于 2026-11-03 完成。设计已冻结；范围仍限于文档/探针，不声明生产实现、真实 IFC 距离或视觉验收。后续执行按 [`2026-11-03-group-distance-module-implementation.md`](../plans/2026-11-03-group-distance-module-implementation.md) 进行。
  - [x] **.17.1a FreeSpaceField 现状核查：**确认 `features/free_space_field.py:FreeSpaceField.evaluate` 查询明确网格单元的物理占用状态，使用冻结的 domain/frame/grid/query context；它不提供路径邻接、连通或最短路。证据：`features/free_space_field.py` 的 `FreeSpaceField` 与 `evaluate`；`features/field_core.py` 的 `FieldStatus`。这是已核实的接口边界，不等于距离模块设计已完成。
  - [x] **.17.1b 模块输入接缝代码审计：**核实 `analysis_scene_view` 可提供组投影与解析后的占用来源；`FreeSpaceField` 由调用方显式提供 domain/grid/occupancy，但没有公开通用距离 adapter 或网格只读接缝。指定 10500 IFC 目前也没有可复用的已确认 FreeSpaceField 实例；独立 B3 inspection 网格不可借用。证据：`features/neutral_scene_views.py:analysis_scene_view`、`group_self_description._neutral_inputs`、`features/free_space_field.py:FreeSpaceField.__init__/evaluate`、`scripts/design/space_field/run_free_space_field_inspection.py`。这项只表示代码路径审计完成，不表示距离输入接口或指定 IFC 网格已实现。
  - [x] **.17.1c 输入契约与网格来源（frozen 2026-11-03）：**冻结同一次 IFC scene-view 的组投影、`AnalysisPlane`、domain 几何/指纹、单位、显式 grid origin/spacing/shape、预解析 occupancy、scope 与来源身份输入。指定 IFC 的网格须在同一 IFC/domain 上以明示参数构建，先校验网格完整覆盖 domain；不借用 B3 网格、不读 FreeSpaceField 私有字段、不静默重采样。距离适配器必须消费确认产物 `s4_confirm_result.json` 的 active domain，并校验 `s4_confirmed_manifest.json` 的身份绑定；不能直接消费同目录仍为 `not_available` 的 `domain_result.json`，也不能复用旧 `ifc-world-plan` pair artifacts。只写契约，不在本阶段实现 adapter/网格。证据：距离 spec §3.1；指定 IFC 身份与输入缺口仍待实现阶段验证；S4 接缝审计见 [`owner grill`](../../project/evidence/distance-spec-grill-review-2026-11-02.md)。
  - [x] **.17.2 固定端点与两种原始距离（frozen 2026-11-03）：**审阅组整体投影 union 的几何质心作为固定起终点，以及质心—质心欧氏距离；另定义质心端点偏移 + 自由空间中段最短路 + 另一端偏移的混合距离。明确两种读数各自代表什么、互不替代；凹形/不连通组保留固定质心，不吸附、不拆成多个端点。证据：距离 spec §§3.2、4.1–4.2；文字设计已由用户授权的 owner 接受；真实结果视觉审阅随后进行。
  - [x] **.17.3 自由空间及接入规则（frozen 2026-11-03）：**依据既有 occupancy policy 核对哪些平面投影实体阻断自由空间；审阅足迹格正面积交、全部 4 邻接 free/unknown 接入候选、共享边端点偏移，以及 observed/optimistic 两套接入语义。接入候选必须同时满足路线节点的“格心在分析域内”条件；共享边中点是网格接口代理，端点连接段不宣称经过真实可行走域。确认 occupied/outside/unknown 不得冒充 known free，accepted/conditional 只按实际最优路径依赖传播；unknown 不能把不可达误判提前。证据：距离 spec §4.2；`occupancy-analysis-plane-and-free-space-policy-note.md`。
  - [x] **.17.4 路径图与算法（frozen 2026-11-03）：** 4-neighbor weighted Dijkstra, exact domain coverage, observed/optimistic graph semantics, stable group direction and conditional/unknown tie ordering are fixed. NetworkX 3.6.1 is the scalar numerical backend; canonical tight-predecessor recovery and explicit binary64 decomposition residual replace the earlier second-search proposal. Evidence: distance spec §§4.2–4.4 and [`readiness evidence`](../../project/evidence/distance-readiness-2026-11-03.md).
  - [x] **.17.4a 原生算法库适配裁决（completed 2026-11-03）：** guarded Pixi probe selected NetworkX 3.6.1 as the scalar numerical backend. 72 insertion-order permutations passed deterministic tight-predecessor recovery, conditional/unknown counts, access/path ordering and lineage checks; no second Dijkstra is used in the normal path. S4 confirmed manifest/result binding and pinned IFC hash were rechecked with `PYTHONNOUSERSITE=1`. The implementation plan defines the same-view S4/grid/query seam, explicit spacing, source-batched 37-group/666-pair run, resource logging and route/package reconciliation. The probe is nonspatial; full IFC runtime checks remain implementation work. Evidence: [`algorithm review`](../../project/evidence/distance-algorithm-package-review-2026-11-02.md), [`backend probe`](../../project/evidence/distance-backend-contract-probe-2026-11-02.md), [`readiness probe`](../../project/evidence/distance-readiness-probe-2026-11-03.py), [`implementation plan`](../plans/2026-11-03-group-distance-module-implementation.md).
  - [x] **.17.5 输出、状态和缓存身份（frozen 2026-11-03）：**审阅欧氏/混合距离独立输出、被选中接入组合的三段分项、路径/状态/来源引用、单位、算法/schema 版本、依赖指纹和 freshness；冻结 invalid/not_available/outside/partial/computed/unknown/unreachable 的优先级与状态依据。缺失输入/投影为 `NOT_AVAILABLE`，已提供但零面积、非有限或畸形几何为 `INVALID`，不得用 `PARTIAL` 代替；只有选中路线仍依赖 conditional，或 unknown lower bound 严格改善已知结果时才为 `PARTIAL`。不把未知当零或不可达，不在距离模块里做归一化、衰减或支持转换。证据：距离 spec §5；独立状态审阅记录（2026-11-02）。
  - [x] **.17.6 未来 IFC 验收设计（仅写验证协议；frozen 2026-11-03）：**锁定既定 IFC 路径并要求运行前核验实际指纹；规定未来验证覆盖完整组对、原始距离及状态/lineage，所有结果可由同一 IFC 分析平面图定位并与 manifest 对账。仅报告该 IFC 实际观测到的状态；未出现分支保持“未覆盖”，不得造模拟 IFC/家具/布局/距离。本 .17 阶段不执行该回放或制图。证据：距离 spec §6；指定 IFC 运行仍属于后续实现/验收阶段。
  - [x] **.17.7 同步设计文档（frozen 2026-11-03）：**已在势包与趋势笔记、架构文档、架构记忆和设计索引中记录：距离模块不是当前势包通道，当前势计算不读取距离；模块定稿后另行决定势包是否/如何消费距离。未决的势包距离公式没有被写成既定设计。证据：`group-potential-and-trend-design-note.md`、`software-architecture.md`、架构记忆、`group-evidence-design-index.md`。
  - [x] **.17.8 独立审阅和 owner acceptance（completed 2026-11-03）：** The independent endpoint/topology/state review findings and owner grill are resolved. Owner accepted the smallest floating-point correction before spec edits: backend labels determine selection, deterministic predecessor recovery handles ties, residual/ULP reporting explains component reassociation, and no normal second Dijkstra is required. The user delegated text-spec acceptance to the owner; actual IFC visual acceptance follows real output. Evidence: [`owner grill`](../../project/evidence/distance-spec-grill-review-2026-11-02.md), [`readiness evidence`](../../project/evidence/distance-readiness-2026-11-03.md).
  - [x] **.17.9 readiness 门（completed 2026-11-03）：**目标、模块边界、输入/输出、算法/状态、依赖身份、距离专用 artifact/index schema、666 组对覆盖对账及未来 IFC/可视化验收协议均已冻结并写入 [`2026-11-03-group-distance-module-implementation.md`](../plans/2026-11-03-group-distance-module-implementation.md)。实现、真实 IFC 全量运行、资源测量和用户视觉审阅仍是后续门；势包如何使用距离保持独立未决。
- [x] **阶段 2B.6a.18：距离实现、两通道证据包及用户图面审阅完成（2026-11-17）。**最新 retained publication 为 `run_global_full_current_20261106_merged/distance_evidence_package/`，实际位于 `D:/PROJECTS/understandOtherPackage/order_analyzer_free_space_distance_bridge_proxy/outputs/design/group_distance_ifc/`。37 个家具组、666 个无序组对完整保留，666 个 source envelopes 产生 `euclidean_distance` 与 `path_distance` 共 1,332 个 computed 输出；自由空间是输入依赖，不是第三通道。独立 specification **PASS**、quality **Approved**，相关验证 **85 passed / 1 existing skip**；原生 Blender inspector 的 666 个组对、2,664 个对象及 1–666 帧索引已核验。用户查看 `native_preview/distance-evidence-overview.png` 和 `distance-evidence-focus.png` 后答复“无问题”，关闭 `.18.10/.18.C4`，父项随之完成；该接受仅覆盖展示的分析区域和蓝/橙/绿距离表达，不扩大为逐对 native 交互验收。已核验保存的路线/几何见证；**未证明全局最短性，也不以历史缓存 freshness 声称当前模型未变**。原错误 S4 全 outside、纠正 S3 whole-height 全 unreachable 和后续 v3/v4 路线均保留为历史，不再作为当前零路线结论。详见[实施计划](2026-11-03-group-distance-module-implementation.md)与[图面接受记录](../../project/evidence/group-distance-ifc-v1.md#user-visual-acceptance--2026-11-17)。跨包读回 rollout 已完成；其后的 opt-in distance-to-potential 接入见下方 continuation，不在本项扩大业务公式或验证范围。

### Distance-to-potential continuation — 2026-11-15

At the start of this continuation on 2026-11-15, the lifecycle prerequisite was
accepted and reusable: `105passed1deselected`, with one deselected check. That
handoff did not close parent `.18`, `.18.10`, or `.18.C4`; their subsequent
2026-11-17 visual acceptance is recorded above. Neither acceptance freezes a
production formula or establishes fresh live-scene state.

- [x] Prove source/group/plane/scope compatibility before consumption. Accepted
  coordinate-registration evidence only: 37 groups/95 members match; descriptor/
  envelope and in-plane transform identities match; 37 Body unions mutually cover
  at the existing `0.001 m` distance tolerance; max centroid delta is
  `7.0574e-7 m`, symmetric difference `7.9930e-6 m²`. Exact geometry/query
  sameness is not asserted. Analysis-PCA shape and Body-centroid remain distinct
  estimands with separate plane/query/provenance. Evidence: compatibility report
  SHA-256 `cba773eb7efebbb0e36b76db0f31a9d31ceed431572b41c927c2993773abe68d`; the
  comparison script exits 0; the authenticated loader also verified original/
  derived IFC source and 666 Euclidean channels, with diagnostic/report readback
  exit 0. Distance camera identity (`basisz=1.6`) and pure-axis world identity
  (`basisz=0`) remain distinct.
- [x] Define and implement the minimum opt-in diagnostic path for consuming the
  distance package's accepted normalized Euclidean processed output while
  retaining pure-axis channels: `M_d(g,k)=S(g,k) × p(g,anchor(k))`, appending only
  potential-owned raw `distance_modulated_axis_support`. Accepted after focused
  opt-in tests and independent artifact checks; no size weight, `0.6` constant,
  production calibration or evidence-vote semantics.
- [x] Prepare the designated real-IFC before/after contrast visualization and
  manifest, retaining the old distance and pure-axis channels. Visual evidence is
  required for the distance effect and cannot be replaced by summary numbers.
  The fixed `[0,1]` S/p/M PNG, complete 37×37 matrix, 666-pair table, HTML and
  manifest are under `outputs/design/group_axis_distance_modulation_ifc_v2/`.
- [x] Obtain independent specification/quality acceptance and a local checkpoint;
  update this checklist and the progress ledger with evidence before ticking any item.
  Independent verdict: **SPEC PASS / QUALITY Approved** in
  `.superpowers/sdd/distance-potential-integration-20261115/verification/acceptance-result-20261115.md`.
  Local jj checkpoint created with message `feat: add opt-in distance-conditioned axis diagnostic` (inspect the parent of the empty working-copy change with `jj log -r '@-'`).

**Distance-to-potential continuation execution record (2026-11-15):**
The opt-in implementation consumes the processed Euclidean proximity channel
through an explicit typed dependency and appends only
`distance_modulated_axis_support`; all pure-axis channels and 37 self cells are
preserved. The first real runner exposed a `mappingproxy` manifest serialization
failure; wrapping the two manifest fields with the existing `_json_value` helper
fixed the root cause. The fresh authenticated runner now exits 0 at
`outputs/design/group_axis_distance_modulation_ifc_v2/verification_runner_fix_20261115/run_20261115_symmetric_reciprocal/`.
The accepted scope is 37 groups/95 members/666 unordered pairs/1,369 directed
cells/1,332 computed non-self cells/37 `NOT_AVAILABLE` self cells. All five
artifact hashes match, and every computed cell satisfies `M_d=S×p`. The broader
isolated-worktree regression has 11 missing unrelated historical fixtures; this
is recorded as an environment gap and does not invalidate the focused verdict.
At that 2026-11-15 checkpoint, user visual acceptance was still pending and no
production formula was frozen.

**Current-architecture replay and user visual acceptance (2026-11-18):**
The current-root runner used a fresh temporary cache and authenticated retained
IFC inputs: 37 groups, 95 members, 666 pairs, 1,369 directed cells, 1,332 computed
modulation cells and 37 unavailable self cells. S, raw distance, processed p and
M each have maximum absolute difference 0 against the accepted baseline; all
status/reason pairs and five artifact hashes match, and the PNG is byte-identical.
Five focused checks passed (no failures/errors/skips), including the semantic
output ports, cache reuse and missing-upstream redaction. Report:
`D:/temp/oa-current-modulation-20261118-d21ae16f/comparison.json`; JUnit SHA-256:
`efb7a5f85fc282b08c565814c85f1d4bd2098be4017437d2ad2cc78a76435bee`.
The user accepted this comparison and explicitly reconfirmed both distance
implementation diagrams. This closes the displayed-result review, not production
calibration, fresh IFC/PCA extraction or live Blender/UI lifecycle acceptance.
Details: [maintained evidence](../../project/evidence/distance-potential-integration-2026-11-15.md#current-architecture-replay-and-user-acceptance--2026-11-18).

Progress/evidence updates are required before ticks. No new IFC extraction,
synthetic scene, dependency, config, or room-model export is authorized by this
continuation.
- [x] **阶段 2B.6b.0：完成 Frame 包只读预审。**确认当前没有 active 的家具组级 Frame 包；`infer_furniture_frame` 仍是单体家具层并保持 suppressed/audit；可复用的组级输入为 support area、center、within/between/total covariance、分析平面、状态和来源。历史上 `group_axis`（2θ）与 `group_frame`（4θ）语义分离。未运行 IFC，未冻结规则，未写实现。证据：[`group-frame-package-preflight-v1.md`](../../project/evidence/group-frame-package-preflight-v1.md)。
- [ ] **阶段 2B.6b：家具组—IFC 轴网对齐证据包（用户称 Frame）。**2026-11-18 用户纠正目标：考察家具组与显式 IFC 柱网/轴网 net 的 alignment，net 不保证正交；不是家具组之间的正交 frame 共识。此前 `.6b.0` 为历史预审，不冻结当前算法。前置势包与距离图面已审阅；已只读提取指定 IFC 的 1 个 Grid、9 条轴并出图，坐标/来源见[读取记录](../../project/evidence/group-frame-package-preflight-v1.md#current-business-target--user-clarification-2026-11-18)。历史文件清理由独立 chat 盘点；用户随后授权先维护[设计笔记](../../project/group-grid-alignment-design-note.md)，明确方向协调与位置协调两个维度，完成下列 `.6b.1` 调查。近期规则、包实现/缓存及指定 IFC 技术验证已完成，用户于 2026-11-19 认可所展示 v2 总览/放大图（第 23 节）；曲轴、明显非正交变化网、通用多网自动选择及 live UI 仍未验收，整体 `.6b` 保留这些未完成范围；不得直接沿用旧 4θ 评分或从单体家具 frame 推导。
  **2026-11-23 当前范围：旋转／方向 D 已完成；位置未定案并暂停。**下文 `.6b.1`、`.6b.2` 及后续试验的完成标记只保留其各自调查、原始测量或技术验收范围，不代表位置指标最终落盘。位置后续工作移至本清单阶段 4 结束后的远期规划；整体 `.6b` 不改成全部完成。
- [x] **阶段 2B.6b.1：方向/位置维度及 IFC 轴网能力调查。**2026-11-18 确认方向协调与位置协调独立保留，具体读数仍待设计；核对 IFC4 schema 与指定 IFC，查明 `IfcGridPlacement` 的独立实体关系，复用现有几何得到 10 个 5×6 m 开间，角点/有效性/不重叠和源文件未改检查通过。证据与代码定位见[持续设计笔记](../../project/group-grid-alignment-design-note.md)。这是设计调查完成，不代表 `.6b` 证据包或评分实现完成。
- [x] **阶段 2B.6b.2：方向/位置测量的近期工作基线。**按已讨论的整组 Body、真实有限轴、当地双边参照及同源 PCA 主附轴规则执行；工程合同见[持续笔记第 18—23 节及 checklist](../../project/group-grid-alignment-design-note.md)。既有实施授权覆盖当前工作，不增加逐字段审批门，也不声称用户单独冻结了每项工程细节。代码、缓存及指定 IFC 技术验证已完成，v2 总览/放大图于 2026-11-19 获用户认可；通用网现实验证及 live UI 仍保留，整体 `.6b` 未完成。以下为按时间保留的历史讨论/实施记录。
  **`.6b.2` 范围澄清（2026-11-18）：**方向参照只取自 IFC 实际轴线；用户明确由开间边界推导内部方向是另一设计，Coons/双线性内部方向插值已移出当前路线。当前首版讨论有限直轴，曲线保持适用性状态；既有开间面积等位置观察继续保留。本项仍未完成。
  **`.6b.2` 最新设计进度（2026-11-18，checklist 复核）：**用户已接受普通两 U／两 V 单元的局部双侧参照、跨单元逐片关联、原轴身份去重和同族距离归一权重；各处复用整组同一套主附方向，U/V 分别加权角差，不生成虚拟方向。图例涉及五条原轴、七段边界，每处仍用当地四轴。持续笔记已拆出完成的设计子项 2.1–2.4；Body 方向观察域、一般边界完整性、A/B 整体处理、覆盖分母及跨单元切换仍待设计，二轴公式不自动推广到 W／多边界／曲线。不强制跨区锁定 U/V 字母，不隐式拼接局部赢家。下一步进入整组偏离汇总设计；第 2 项及 `.6b.2` 整项保持未勾选，不能进入实现。未实现、未运行新测试或重新验收 IFC。
  **`.6b.2` 整组汇总候选（2026-11-18，用户授权设计，尚待审阅）：**笔记第 10 节推荐完整 Body 实占并集、共同有效域及均匀面积平均。主轴对 U/V 的距离加权角差 `a/b` 给出成套 `A=(a,90-b)`、`B=(b,90-a)`；推荐逐位置显式选同一完整行，得到 `e_M=min(a,b)`、`e_S=90-max(a,b)` 后再做面积平均，保留两行及对应变化。这是对此前禁止局部拼接表述的明确调整，不是强锁全组字母，也不是分别挑单轴。完整几何及面积覆盖才发布整组两个均值，部分覆盖仅报告有效部分均值、覆盖率与原因；缺失 Body 的全组分母未知，不补零或按覆盖率缩小偏离。三位 subagent 复核及数学自查支持代数一致性；不保证普遍跨单元逐点连续，数值积分与一般边界适用性未验收。2.5／2.6 形成待审候选，第 2 项、第 3—5 项及 `.6b.2` 未勾完成；未实现或重算 IFC。
  **`.6b.2` 后续口径确认及下一步（2026-11-18）：**用户在汇总方案后回复“可以”，核对面积仅作偏离汇总权重、方向与开间位置读数分别保留，以及两类公式已写入笔记，随后要求下一步。笔记 2.6 据此标记设计讨论完成；第 11 节列明首版仅对可靠有限直轴两 U／两 V 发布汇总，其他范围保留原始关系与覆盖状态，并区分验收要求和未执行的实现／数值／IFC 检查。2.5／2.7 及第 2 项整项仍未结项，下一步进入第 3 项位置协调设计；不因实现验收未执行而阻止后续设计。未新增代码或运行 IFC。
  **`.6b.2` 量化约束与位置候选（2026-11-18）：**用户重申不人为设置任何阈值，数字只作关系表达；第 5 项据此从默认支持映射改为有量纲/无量纲表达。笔记第 12 节经两位 subagent 复核，提出按组—Grid—单元—原轴对保留 U/V 原始米数、`r=d1/(d1+d2)` 及实占面积分布，复用已有距离关系，不新增好坏分。位置有效域独立于方向域；等距不称整组居中，不跨不同参照对平均，不用均值掩盖两端分布。新公式和首版位置渠道范围尚待用户讨论，第 3—5 项及 `.6b.2` 保持未完成；未实现、未重算或验收 IFC。
  **`.6b.2` 两类位置命题确认（2026-11-18）：**用户在通俗解释后回复“有意思，可以，计入笔记”。笔记 12.4 据此确认：开间面积比例表达整组分布在哪些开间、各占多少；轴线距离表达在开间内部相对实际轴线的位置。两类观察分别保留，轴距不修补面积读数，也不自动给出好坏或归属。第 3 项更新为用途已确认、数值/分布/输出细节待收束，整项及 `.6b.2` 仍未完成；未实现或重新验收 IFC。
  **`.6b.2` 位置输出续议（2026-11-18）：**用户要求继续。经两位 subagent 复核，笔记 12.5 提出“整组总览＋当地读数”：完整组占地与实际轴网叠图、逐单元面积份额，以及绑定真实占据位置和 U/V 原轴对的米数/比例。由几何、有效域和规则保留可重建的各处关系；CDF 不列首版必需，不新增均值、分箱、等级或判定线。该输出安排仍是候选，第 3 项及 `.6b.2` 未勾完成，未修改接口、实现或运行 IFC。
  **`.6b.2` 家具组最小单元重申（2026-11-18）：**用户在通俗说明后认可上述两层查看方式，并提醒“最小的单元是家具组”。笔记开头及 12.5 明记：全部当地关系绑定原组及参照来源；单元内片区/位置仅作原组计算证据，不创建新组、独立分析或评分对象，也不重算局部主附方向。组级主体允许保留多条位置关系，不强压一个数值。数值/接口细节及第 3 项、`.6b.2` 整项仍未完成，未修改实现或运行 IFC。
  **`.6b.2` 两项位置设计再次确认及续议（2026-11-18）：**用户逐项确认“放在哪些开间、各占多少”和“在各开间里相对周围轴线的位置”，要求记笔记后继续（12.6）。第 13 节续议参照适用范围、跨开间/多 Grid 分别记账，以及已知有限单元范围外与未知/未建立的区别；不自动择网、不跨网合比例、不借最近轴或延长线补完整参照。SourceObject 已有容纳/楼层事实，AuthoredGrid 不直接证明适用性，来源关联仍待核。第 13 节为候选，第 3—5 项及 `.6b.2` 整项未完成；未新增接口、实现或 IFC 计算。
  **`.6b.2` 所在地参照与不可自动分类的纠正（2026-11-18）：**用户认为应参照物体所在地的那张网，并明确第 2 点为“无法自动划分范围外和资料不足”，认同未知处不补最近轴/延长线。第 13 节据此改为先确定覆盖整组所在地的适用网，明确一张就用该张，不默认并列模型全部网；实际跨网/多适用与参照网未知分别保留，不能按组中心选网。残余默认未建立参照并保留已知原因，只有明确有限参照证据才附记相对该范围在外。家具组身份不变；适用网识别及数值细节仍待设计，未实现或重算 IFC。
  **`.6b.2` 适用前提与量纲表达候选（2026-11-18）：**继续经 subagent 复核，13.1 提出以可追溯的所在地适用关系或明确当地适用声明为分析前提；来源身份/单纯指定 Grid 只证明来源或比较对象，未知/冲突保留，不自动择网。只读代码确认当前无原生 GridPlacement 读取绑定，PackageAnalysisContext 仅含平面；未增接口。第 14 节并列交叠面积/整组占比、当地 U/V 原轴米数/已有距离比、主附偏离度数及各自有效覆盖，不新增分数或阈值。两节仍为续议候选，第 3—5 项及 `.6b.2` 未勾完成；未实现或重算 IFC。
  **`.6b.2` 近期权宜方案接受与超远期拆分（2026-11-18）：**用户授权“先这样实现”，接受 13.1 的参照前提作为权宜之计，最终目标为人不参与的全自动判断。近期自动沿用已有可靠适用关系/上游明确范围，无依据或冲突保留未知，不新增逐组人工选网；13.2 明确未建立网内参照时保留组及原因并跳过 Frame 方向/当地位置计算，已知零覆盖与部分可靠读数保留，不影响其他包。笔记新增独立近期实现 checklist 与超远期多轴网自动判断 checklist，4.1 仅勾规则/实现授权；通用自动择网延后精细设计，不以远近阈值或“两网必然相距很远”为规则，也不阻塞近期首版。当前无新组级 Frame producer，后续门控须接入该包真实入口，不修改旧 region/4θ 评分冒充实现；未新增代码或运行 IFC，其余未定设计未随本次确认冻结。
  **`.6b.2` 数值与发布衔接候选（2026-11-18）：**用户要求继续，笔记第 15 节将数值路径具体化为真实面域面积、有限原轴距离、恒定角差片区直接加权，以及变化片区三角重心求积/中点确定性细分；只发布完成全有效域整轮的近似均值，保留预算、停止原因与细化差，后者不称严格误差或已证收敛。第 16 节沿用既有包/渠道/缓存类型，原组各读数分别保留状态，raw 描述性发布且 processor 默认关闭，计算预算不改变几何覆盖，缺方向不删除已知面积/位置。算法路径与状态衔接仍为候选，预算及实际接口/验收待落实；未实现、运行数值测试或重算 IFC，第 3—5 项及 `.6b.2` 未勾完成。
  **`.6b.2` 五项设计清单审计（2026-11-19）：**五大业务问题均已讨论到；第 1 项及第 4 项近期权宜设计已确认，第 2 项比较规则已明确，第 3/5 项已有具体候选。第 4 项按近期设计勾选，实现与远期自动多网仍分别未完。剩余设计是 2.5 的来源/单元准入合同，以及第 14—16 节统一的数值发布、独立观察/状态/依赖合同；预算试跑、字段命名或未执行验收不能单独充当业务设计缺口，不要求用户逐项审批。审计修正早期悬挂轴只看是否接触家具的表述，按候选单元及可证影响范围处理，单点接触不一律否定。下一步先收口 2.5；`.6b.2` 仍未完成，本次未改代码或运行 IFC。
  **`.6b.2` 当地单元权宜准入设计（2026-11-19）：**用户要求设计并同样注明权宜性质、另记超远期。笔记第 17 节给出可执行候选：对账原始声明轴清单及读取失败，要求精确有限直轴/可靠变换，真实交点分段保留原子面与全部边界环；内部正长度残留影响整个候选单元，已证明外侧尾段/单点接触不连带否定。未读轴影响只按可证范围局部限制，未知则相关 Grid 准入未知。面积、逐族位置、方向分别核验，完整性只相对声明来源，不声称建筑实际无未建模轴。现有成功 axis_refs 省略失败轴、成功来源缺精确/曲线类型，需后续适配器补证，不冒称现成能力。第 17 节是另一权宜候选，G1—G5 专列开放网/局部轴/来源及拓扑自动解释的超远期规划，独立于多网 F1—F5，均不阻塞近期。2.5 已成文待整体收口；下一步统一 14—17 的读数/状态/依赖，`.6b.2` 仍未完成。未改代码或运行 IFC。
  **`.6b.2` 既有结构与方向来源核对（2026-11-19）：**用户要求按已有证据包结构设计，追问主附轴能否直接来自势包。笔记第 18 节现统一 14—17 的原组独立 raw 渠道、逐字段单位/状态、物理覆盖与数值完成、真实来源/域/配方/预算缓存合同，processor 默认关闭，不新建管理器/状态/缓存框架。实际代码确认组 `overall_group_axis` 已为势包所用并保留于 source_envelopes，含 angle/strength/direction_status/basis/center；没有显式组附轴。Frame 复用同一当前 typed 来源，使用 EvidenceChannelReference，附轴按 `(M+90°) mod 180°` 派生，不重算 PCA/势、不要求先启用势包。不能用 EvidencePackageChannelReference 伪造同名势包 output，也不能借 aggregate/support/layout 或单家具方向补上。全组均值须完整 G 且真实 c=1；单轴事实、未知覆盖与未完成求积分别保留，直接面积计算不受求积轮次约束。2.5/2.7 及第 3/5 项已有连贯合同候选，下一步整体检查近期方案并编排最小实现/验证；`.6b.2` 保持未勾，不冒称用户确认新细节、producer 已实现或 IFC 已验收。
  **`.6b.2` 原始口 PCA 复用确认与整体交接（2026-11-19）：**用户进一步明确，问题是当前势包输出是否够复用 PCA，并确认所属输出口后要求记笔记继续。18.1 明记该数据属于两个口之一的 raw_output，路径为 source_envelopes 中原组 overall_group_axis；不在派生 outputs 另列同名渠道不等于不属于原始口。现成结果足够直接使用主角并恢复同一正交副方向，不重提几何/协方差/PCA，不经过加工口或新增输出口。两位 subagent 完成9—18节及真实代码接缝静态审计，无本期实质规则/发布缺口。第19节记录五大项设计稿齐备，修正清单仍暗示缺工程方案的旧措辞，区分已确认业务、整套冻结与实现验收。交接顺序为输入/适用及adapter来源核验→有限参照与当地关系→同源PCA方向及既有包/cache→针对性与指定IFC图面验证。当前Grid/平面事实不单独证明适用范围，须核验已有可追溯依据/声明，若无留未知；不得凭只有一网/投影相交补事实或要求逐组人工选择。这是输入就绪项，不是新增公式。未写代码、提取IFC或执行数值/模型验收，`.6b.2` 整套冻结仍未记录。
  **`.6b.2` 实际输入核验（2026-11-19）：**[笔记第 20 节](../../project/group-grid-alignment-design-note.md)记录三个只读审计：指定 IFC 指纹未变，1 Grid/9 条原轴完整且为精确双点直线；37 组/95 成员的现成 PCA source envelope 与当前缓存完全对齐，严格 Body 校验保留 53 分量/761 孔洞；全高投影与 PCA 平面 XY 对应已核实，平面/查询及 Analysis/Body 来源仍分别保留。未找到可靠当地适用声明，按 13.1 留 unknown；同层/单网/相交不能补事实。近期 checklist 仅勾“输入核验”，不勾输入就绪或实现。下一步在既有 adapter 补原轴来源持久化并在真实 Frame 入口接入适用未知门控，再接当地关系、现成 PCA、包/缓存和 IFC 验证；未重提几何、重算 PCA、实现 Frame 或验收新图。
  **`.6b.2` 参照前提纠正（2026-11-19，用户已接受）：**当前指定 IFC 的唯一 Grid #17 作为本次分析比较参照，不要求家具具有 `IfcGridPlacement`、逐组绑定或额外当地适用声明；此前因缺绑定/声明阻止本次计算的前提由此取代，原核验事实保留。记录该分析选择，不冒称 IFC 原生定位/归属，不推广成所有 IFC 必有唯一网或多网自动择网。局部真实轴线/单元不足、冲突或覆盖未建立仍按各渠道留未知。下一步补 adapter 来源持久化并建立有限参照/当地关系，复用现成 PCA 及既有包/缓存；此项仅纠正文档及 checklist，未完成 Frame 实现或 IFC 验收。
  **`.6b.2` 原轴来源持久化完成（2026-11-19）：**[笔记第 21 节](../../project/group-grid-alignment-design-note.md)记录 `adapters/ifc_bonsai.py:_native_grid_records` 已在现有 provenance 保留完整 U/V/W 声明（含失败轴）、逐轴读取/曲线来源/类型/方法/换算、Grid 变换可靠性及单位；成功 `axis_refs`、几何与既有 uncertainty 行为不变。`test/test_ifc_grid_source_provenance.py` 仅用指定真实 IFC，验证来源/坐标及 JSON 往返、单条实际轴读取失败后的完整声明；**2 passed**，原 IFC 指纹未变。近期 checklist 仅新增勾选来源记录；旧缓存不自动升级，实际曲轴/placement 失败未验收。下一步有限参照/当地关系及真实 Frame producer，随后复用 PCA、包/缓存和 IFC 图面；`.6b/.6b.2` 整项仍未完成。
  **`.6b.2` 有限参照与当地关系实施中（2026-11-19）：**用户同意继续，第 22 节记录原轴血缘随精确有限段交点/分段传递，再 polygonize 的实施路径，避免浮点回映误报，不加吸附阈值。当前并行实现真实组级计算、既有包接入及指定 IFC 图面；近期 checklist 标记实施中而不提前勾验收，不新增组、分数或 PCA。10 面/45 原子边/约 18 m 尾段仅为只读试验对照，新代码测试及运行证据尚待交回。
  **近期实现技术验证与图面认可（2026-11-19）：**`group_grid_alignment.py` 与既有证据包入口已实现；GEOS 共享交点/原轴血缘、原始单元并集覆盖（算法 `/2`）、独立渠道及缓存前 PCA 来源/成员/查询校验均已落地。Core **4 passed**，包 **6 passed＋新增单项 1 passed**；指定 IFC v2 得到 **37 原组／9 轴／10 单元／222 raw 输出／74 来源**，六渠道均为 37 computed，首次计算后原样重复命中，原 IFC 不变。22 组直接面积加权、15 组整轮三角重心求积（预算 4096）；不是通用非正交/曲轴误差证明。[笔记第 23 节与图面](../../project/group-grid-alignment-design-note.md)记录用户认可所展示 v2 结果及 checklist 同步；`user_visual_review=accepted`，整体 `.6b` 未勾完成。
- [x] **阶段 2B.6b.3：Grid 包状态接口与首版收口（已完成，2026-11-19）。**沿用既有 `evaluate_evidence_package_freshness`，为真实入口补 `status`、`cache_status`、`cache_key`，分别表达返回结果的当前状态与读取缓存时的重算决定；其中保留 `recompute_required`、原因和受影响组。不实现 UI、不新增加工公式或缓存框架。指定 IFC 重放验证首次计算、原样命中、输入声明变化失效，且预算不足不抹掉独立覆盖读数；37 组、222 条 raw 输出、10 个单元与 74 个来源保持与 v2 一致。定向测试 `14 passed`，Python 编译检查通过；结果目录为 `outputs/design/group_grid_alignment_ifc/run_20261119_grid_lifecycle_v1/`，并与已验收 v2 图面／raw 对照一致。持续记录见[设计笔记第 24 节](../../project/group-grid-alignment-design-note.md)。
- [ ] **阶段 2B.6c：家具组 Form + Scale 形态／尺寸证据包（当前 v7／算法 v3 真实回放已核验，新版双主指标静态图已获用户认可，已接入主目录并通过 343 项回归；交互／标定开放）。**当前两个主指标为类别与件数相似度、已配对家具相似度；原组及 Analysis／MassPatch 来源不变。接收与执行门见[文首维护 checklist](#form-scale-owner-receipt)。下述来源更正／五渠道合同记录保留其历史版本范围，不替代当前发布及验收状态。独立于 `.6b` Grid。[正式合同 v2](../specs/2026-11-24-group-form-scale-output-numerical-contract.md)及[研究笔记](../../project/group-form-scale-context-research-note.md)保留五渠道、论文及三椅对圆桌等裁决。按用户要求只采样既有 Analysis／MassPatch，保留重叠／内部源面，H/L/W 是替身范围，不回退 Body。[实施证据](../../project/evidence/group-form-scale-implementation-v1.md)和[新来源独立验收](../../project/evidence/group-form-scale-proxy-independent-acceptance.md)记录 122 项专门测试、独立 SPEC／QUALITY、两原组／五成员全部源数组／640 采样点／六行及真实缓存重放。全部原成员参与，数量单列；所有成员对保留 cF、H/L/W 和有方向倍比，不由 T 筛行，不新增条件尺度标量、重复阈值或质量分。旧 Body 与失败证据保留为历史。参数标定、重叠敏感性、37 组区分力及建筑学验收未完成，不把 smoke 当整项完成。不恢复 `.6d` 或 Grid position，也不成为 Grid 前置依赖。
  **`.6c` 场目标及无阈值约束（2026-11-24）：**用户要求先用欧氏距离、只设计／写笔记，明确目的是场且不人为设置任何阈值。以交互查阅为终点的 §9 推荐撤回；[研究笔记 §10](../../project/group-form-scale-context-research-note.md#10-按场目标重写的设计提案2026-11-24)提出真实组锚定的全作用域结构化场，保留连续形态差异、具名形态—尺寸绑定及原始欧氏米数。此前 ℓ／衰减核提案撤回，不选择半径、最近 K、相似判线或距离权重。新场结构仍待用户审阅，未定义标量支持；semantic 口实际准入仍待完成。没有代码或真实距离接入，666 个空间渠道仍不可用，`.6c` 保持开放。
  **`.6c` 输出／缓存规范核对（2026-11-24，设计记录）：**[研究笔记 §10.6](../../project/group-form-scale-context-research-note.md#106-正式输出及证据包缓存落点规范核对2026-11-24)将完整参照场列为拟新增核心 raw 渠道，保留五个既有渠道，撤回先归入可选 processed 的判断。最终复用已有 semantic-output／CacheStore 模型侧缓存；当前入口只支持普通 `cache_path` raw receipt，未实现新场或模型侧存储接线。发布 target／schema／版本及真实距离准入仍待冻结／实施，未勾完成。
- [ ] **阶段 2B.6d：指定 IFC 全空间排列模式包实现。暂缓、未完成；保留在 checklist，移除阶段 2 完成必要条件（2026-12-01 用户决定）。**阶段 2 当前跳过，本项不自动恢复、不勾完成。恢复时先复审现有代码可复用范围、排列与势的用途关系、方向输入及最终契约。以下保留 2026-10-28 草案的历史实现范围，不表示已冻结：全部合格家具组共享同一比较规则，方向来自已审阅的组轴势；输出独立模式 hypotheses、状态、来源、cache identity、完整平面可视化和 manifest，不生成 membership、potential、strength 或 winner。Frame 与 form/scale 不自动成为排列输入。当前独立子 chat 的既有代码与契合判据讨论不构成本项恢复。
- [ ] **阶段 2B.6e：本地趋势适配包设计与完成任务（新增 2026-12-01）。**本包先作为独立证据包候选保留，不改变阶段 2 当前跳过状态，也不恢复 `.6d`。设计阶段必须先明确“本地”对应的参考对象、作用域、分析平面、方向/中心来源，以及它与现有 `overall_group_axis`、`layout_axis`、趋势对齐包和势包原始通道的复用边界；不得先写默认邻域、半径、阈值、权重、winner 或合成强度。完成设计审阅后再依次维护以下未完成任务：
  **当前设计入口（2026-12-02，R55，自主收口、未实现）：**[完整方案](../specs/2026-12-02-group-local-trend-adaptation-design.md)整理家具组离散 A/B 场、固定四因子作用量、原墙唯一预算及沿墙欧氏距离积分、source-pair 平衡的距离尺度、缺失／状态／来源／缓存与验收任务。A=`cos²δ`、B=`cos²(2δ)`；h、U、C、P固定四次根，缺因子不改阶数。旧R54的长度抵消与数量解释已更正；真实多个参照允许共同影响，原墙几何分段不得增票。以下轮次保留为历史，其中“当前／尚未决定”按当轮时间阅读；与完整方案冲突时以R55为当前设计，不把方案写成冻结、实现或验收。阶段2仍跳过、`.6d`暂缓、`.6f`不启动；所有子任务继续未勾选。
  **讨论续记（2026-12-01，历史）：**[本地适配访谈笔记](../../project/group-local-trend-adaptation-design-note.md)记录用户已确认的“与附近更大他者的统一程度”、群体／多数及墙体等强实体两类参照；完整预期包含形态、款式与势，当前仅用势。正在逐题讨论，尚未冻结 scope、参照冲突或适配量法；下列任务保持未完成。
  **包边界澄清（同日，R11）：**用户指出隔墙看不见情形应留给后续视域包。墙作方向／组织参照属于本包讨论，墙作视线遮挡物的计算归`.6f`；撤回以遮挡情形裁定本地scope的追问，不自动添加跨墙纳入／排除规则，也不把`.6f`设为本包必需前置。当前继续澄清势的统一含义；用户倾向若可辩护则合成总体适配分，未选择函数或权重。
  **角度候选并列（同日，R17）：**用户决定暂时保留A同轴适配（0°高、向90°逐渐降低）与B正交框架适配（接近0°／90°行为等价，两端高、中间斜向低），后续通过实验判断；不选赢家或默认方案，未确定函数、阈值、系数、实验细节或实现。原始方向差分别保留，旧轴势包语义不变；R16核到的正交抵消不能无解释叠乘为B的额外扣分。记录在[持续访谈R17](../../project/group-local-trend-adaptation-design-note.md#r17并列保留两套角度适配假设后续实验判断)，下列任务继续未完成。
  **同时输出澄清（2026-12-02，R18）：**用户明确同一份输入、同次计算同时输出独立具名的A／B两个结果，后续实验比较；不是互斥运行选项，也不先合并成一个读数。双输出已作为设计要求记录，具体函数和实现仍未完成。
  **先议整体算法（同日，R20）：**用户要求先解释谁配对谁、全局唯一分数及未来形成场；自身贡献追问暂停、未回答。助手提出关系矩阵→对象A／B→场景A／B及未来位置／方向查询场的候选结构；归一化参照作用汇总、等计原组均值均未获用户选择，作用量、scope和状态传播仍未定义，不手填权重或几何映射。现有source-axis矩阵与关系Field仅是可复用结构，不是新适配实现；详见[持续笔记R20](../../project/group-local-trend-adaptation-design-note.md)。设计、实现及验收任务继续未完成。
  **欧氏衰减方向（同日，R21）：**用户再次确认最小单位为家具组，提出组对其他组及墙两两配对、用距离包欧氏衰减。具体processor、组墙距离及共同量尺未选定；助手建议原组分别贡献、按方向共同作用，先不另造硬群体再重复计票，并区分适配程度与支持规模。附近同向组增多是否增强对墙的相对影响仍待回答；墙高／长度／连续性作用未解决。记录在[持续笔记R21](../../project/group-local-trend-adaptation-design-note.md)，不启动实现或补勾下列任务。
  **高度如何落实（同日，R22）：**用户先追问越高权重越大；助手提出实测物理高度×距离衰减及相对归一化的线性候选，未获选择。它增加参照作用而非直接奖励适配分，不由单调原则唯一推出；组墙高度可比定义、长度／连续性及距离加工仍未定，R21数量问题未答。见[持续笔记R22](../../project/group-local-trend-adaptation-design-note.md)，设计、实现和验收状态不变。
  **家具高度来源核对（同日，R23）：**IFC标准有家具`NominalHeight`属性，指定文件文本未检出该字段；已有Form＋Scale可从完整Analysis/MassPatch三维替身计算逐件H，不是新包实现。当轮单一家具组H及墙／家具的共同高度定义尚未选择，R21数量与R22线性比例问题未答。见[持续笔记R23](../../project/group-local-trend-adaptation-design-note.md)，不补勾设计、实现或验收。
  **组高平均／最高比较（同日，R24，历史候选）：**助手倾向原成员高度算术平均作为通常竖向尺度，最高成员高度另作描述；当轮尚未选择，后续决定见R25，不改已有代码或输出。最高成员自身高度不等于整组世界竖向跨度，缺高不静默剔除；无手填参数也不构成感知验证。见[持续笔记R24](../../project/group-local-trend-adaptation-design-note.md)，任务继续未完成。
  **组高口径决定（同日，R25）：**用户授权助手决定后，助手选定原家具成员自身物理高度的算术平均，每个原家具实例计一次；最高成员高度另作描述。组高聚合设计已确定、尚未实现，缺高不补0或静默剔除，标高／平面height／整组竖向跨度不替代成员自身高度。本轮不选定高度×距离、参照权重、墙距或完整适配算法。见[持续笔记R25](../../project/group-local-trend-adaptation-design-note.md)，`.6e`设计、实现与验收继续未完成，阶段2保持跳过，不启动`.6d`／`.6f`／阶段3。
  **围合region与墙参照核对（同日，R26，历史候选）：**已有选墙围合域投影规定，自由空间／路径链确有精确domain门控，但未统一强制所有包筛域；83项定向现有回归通过，不等于真实IFC新验收或`.6e`完成。边界成员离开室内occupancy／blocker集合不删除原墙事实；确认域的墙source refs仍可追溯，不能将occupancy列表或不保证完整的边界排除声明当成墙参照名册。助手建议region约束被评家具组／查询位置，围合墙按确认域墙源引用作为独立参照上下文保留；当轮未获选择，后续墙范围确认见R27。见[持续笔记R26](../../project/group-local-trend-adaptation-design-note.md)，设计、实现和验收及阶段状态不变。
  **墙参照范围确认（同日，R27）：**用户确定墙参照为region内全部墙与生成该region时使用的围合墙的并集，其余域外墙不纳入；同一原墙源去重，不以墙中心或整墙在域内限制围合墙资格，不按强弱预筛域内墙，不扩大region或加buffer。此范围设计已确定、尚未实现；具体跨边界判定、相关墙段／面、墙距／作用权重及家具组scope仍未定。见[持续笔记R27](../../project/group-local-trend-adaptation-design-note.md)，`.6e`整体设计、实现、验收继续未完成，阶段2跳过，不启动`.6d`／`.6f`／阶段3。
  **统一运行范围（同日，R28）：**用户要求所有模型级分析始终限定在设定好的确认region，并评估／推进此前包的前置门。核到既有B4→AnalysisDomain及另行创建IfcSpace的真实路径；当前未全部统一接入。共用门、原组准入、旧合同兼容、缓存及范围重聚合列为上方[G0–G5](#confirmed-region-scope-gate-20261202)，跨界组规则已由R29与R30确定。本轮不冻结评分或启动`.6e`实现；详见[持续笔记R28](../../project/group-local-trend-adaptation-design-note.md)。
  **R29补充（同日）：**用户随后确认正面积跨界原家具组纳入并计算完整原组；R30确认零面积边界接触只保留审计、不进入数值计算。G0仍保留未勾，待指定源关系审计完成后再冻结准入合同；本轮不启动运行时改造。
  **全场单一总分确认（2026-12-02，R45；取代R20中尚未选择的等计均值候选）：**用户同意，若最终选择一个全场总分，先在A或B两种角度语义中选定一种，再对当前确认region内有有效综合读数的家具组节点等计求均值：`G^m = Σ_i T_i^m / N_valid_groups`。每个家具组只计一次；缺失／退化组不补零，须同时发布有效组数、总组数、覆盖率及原因。该值的语义是“所选角度语义下，当前scope内家具组相对于有效墙体和家具组参照的平均局部趋势适配读数”，不是概率、物理强度、建筑质量分或已验证的空间order分。A与B不平均成第三值；节点A/B双场及逐对关系仍是主要证据层，全场摘要是可追溯的额外派生通道。此项确认总分的统计单位和语义，不冻结节点总读数公式、参照作用量、A/B选择依据或现实解释性验证；`.6e`设计、实现与验收继续未完成。
  **节点汇总授权（2026-12-02，R49）：**用户授权助手自行决定节点 alignment 的汇总方式。对每个家具组节点，在同一A或B角度语义下，将所有有效逐对观察做算术平均：`T_i^m = Σ_j a_ij^m / N_valid(i)`。家具组参照子读数与墙体参照子读数分别对各自有效关系求均值；综合节点读数直接对全部有效关系求均值，不先把两个类别子读数做等权平均。该汇总不因参照数量增加而直接提高分数，不加入距离衰减、身高、长度、连续性、墙体优先系数或其他手动权重；缺失／方向退化不补零，保留覆盖状态；没有有效关系时节点读数为不可用。A／B仍分开输出。此项仅记录拟采用的节点统计规则，未冻结整体适配函数、参照作用量、跨包消费或现实解释性；`.6e`实现、指定IFC验证、SPEC／QUALITY与验收仍未完成。
  **不隐式引入共同量尺（2026-12-02，R50）：**用户授权助手决定是否把距离、家具组／墙体高度、长度和连续性转成节点alignment的作用量；结合“不要设计作用区域、效法其他包”的要求，当前工作方向是只用逐对A／B方向alignment及R49的有效关系均值作为节点核心读数。上述几何事实继续独立、可追溯地发布，不隐藏为墙体优先、距离衰减或其他手动权重。若后续要让这些事实改变总读数，必须另设具名、可审阅的派生层并写明输入、scope、recipe、状态和来源链；本条仍不是冻结公式、实现授权或验收完成。`.6e`设计、实现与验收继续未完成。
  **优先语义校正（2026-12-02，R51）：**用户明确“优先”应体现在高度权重。由此澄清：alignment表示目标与参照的同调程度；高度等几何事实进入显式参照作用量／权重，决定该关系对综合读数的影响，不能直接作为alignment奖励分。较高或更强参照的适配差会更强地拉低综合读数，适配好则更强地拉高综合读数。R50保留“不允许隐藏权重”的边界，但不再解释为排除高度作用；高度是作用量的主要候选输入，具体函数、共同量尺、缺失处理、长度／连续性／距离组合及墙／家具优先级仍未冻结，不手填阈值或系数。`.6e`实现、指定IFC验证、SPEC／QUALITY与验收仍未完成。
  **层级校正（2026-12-02，R52）：**R49的算术平均只定义未加权的`alignment_core`基础读数，回答方向上的平均同调程度；它不承担墙体、强实体或高参照的优先级。若要形成包含优先级的综合本地适配读数，应在逐对alignment之上使用显式参照作用量`I_ij`，由高度等可追溯事实产生。高度改变关系对综合读数的作用大小，不改变单条alignment的语义。`alignment_core`统计层与优先级综合层均未实现或验收，不能把R49等权平均写成最终墙体优先总分。`.6e`设计、实现、指定IFC验证、SPEC／QUALITY与验收仍未完成。
  **作用量工作候选（2026-12-02，R53；用户授权助手决定、未冻结）：**优先级综合层先采用可测高度与欧氏距离，不加入手填墙体系数、半径、阈值或最近K。对目标家具组的当前有效参照，用有效高度中位数`\tilde h_i`和有效距离中位数`\tilde d_i`形成`H_ij=h_j/\tilde h_i`、`P_ij=\tilde d_i/(\tilde d_i+d_ij)`，再取`I_ij=H_ij·P_ij`。家具组—家具组距离复用现有欧氏事实；家具组—墙体距离候选为目标组中心到保留墙段／面的欧氏最近距离，来源与跨类共同量尺仍待契约审阅。组高沿用R25的原成员自身物理高度算术平均，墙高必须有可追溯几何／IFC事实。A／B加权综合读数候选为`S_i^m=Σ_j(I_ij·a_ij^m)/Σ_j I_ij`；R49的等权`alignment_core`继续单独保留。长度、连续性和实体类别先作为独立事实。缺高度、缺距离、中位数不可用或方向退化不补零，关系保留raw与原因但不进入加权综合，并发布覆盖状态。该候选允许矮墙作用较弱，不保证墙体无条件压过家具组；公式、缺失传播和现实解释性仍未冻结。`.6e`实现、指定IFC验证、SPEC／QUALITY与验收仍未完成。
  **完整作用量候选扩展（2026-12-02，R54；用户要求进一步设计、候选未冻结）：**R53的高度×距离只是中间候选。完整结构仍以家具组为最小单位，在当前确认region内对全部其他家具组与全部合格墙体逐一形成无序关系；每条关系保存A／B alignment、距离、参照高度、长度、连续性、类别、状态、source refs、scope fingerprint和freshness。高度沿用R25组高，墙高来自可追溯几何／IFC；长度按同一分析平面和参照主轴投影，连续性候选为主轴投影并集长度／包络长度。对当前有效scope分别以中位数归一化：`F_h=h/median(h)`，`P=d_median/(d_median+d)`并再以`F_d=P/median(P)`，`F_l=L/median(L)`，`F_c=C/median(C)`；作用量候选为有效因子的几何平均`I_ij=geometric_mean({F_h,F_d,F_l,F_c})`。不填缺失，不设置半径、最近K、阈值或固定墙体倍数；部分因子发布向量、coverage和partial状态。R49的`alignment_core`与A／B加权节点`S_i^m=Σ_j(I_ij·a_ij^m)/Σ_jI_ij`并列，墙／组子读数使用同一处理器，综合直接全参照汇总。场景级摘要若采用优先级层，则对有效家具组的`S_i^m`等计求`G_S^m=Σ_iS_i^m/N_valid_groups`；`alignment_core`可另有`G_core^m`。`support_mass=ΣI`、有效关系数及因子覆盖只作诊断，不直接抬高适配分；A／B不平均，`I`不得反向使用alignment、节点分数或关系数量。长度／连续性跨类契约、组—墙距离、部分因子进入综合的规则、A／B函数、现实解释性及指定IFC验证仍未完成。`.6e`设计、实现、指定IFC验证、SPEC／QUALITY与验收继续未完成。
  - [ ] **设计契约审阅：**依据R55完整方案审阅输入 target/scope/query/plane、墙支撑与Axis、固定预算、双映射、距离测度、状态/覆盖/来源/依赖、核心raw publication与可选processed，以及与全局趋势/势的区分；缺证据不补方向，源unknown与合法输出not_available／partial分开。独立设计检查不等于SPEC／QUALITY或现实验收。
  - [ ] **实现与指定 IFC 验证：**只在设计契约通过后复用现有 package/output/freshness/cache 结构，实现包拥有的适配器和指定 IFC runner；核验真实源身份、局部参照、全部相关组、状态传播和来源链，不用合成局部趋势或旧缓存冒充当前结果。
  - [ ] **平面图与完成门：**为每个适配观察提供同一分析平面的可定位图层、manifest 和回放收据；完成门同时要求独立 SPEC/QUALITY、现实覆盖边界和用户/owner 审阅记录，未达到时整项保持未完成。
- [x] <a id="isovist-package"></a> **阶段 2B.6f　交付 Isovist 视域遮挡证据包（新增 2026-12-01）。** 从证据包入口取得自由空间眼点和原家具组的[直接视线联系覆盖率 §18](../../project/isovist_3d_visibility_research_note_20261208.md#isovist-unified-contact-field-20261215)。两个分量共用观察权重分母，能查回逐站位关系、命中来源和未决原因。[默认格心模式](../../project/isovist_3d_visibility_research_note_20261208.md#isovist-evidence-reuse)按域内格面积赋予自由格心代表权重；显式选用连通片模式时按自由片面积加权。

  按[项目工作流](../../../skills/verified-agent-workflow/SKILL.md)执行。主聊天维护本清单，按任务提供接口、判据和对应章节。实施前核对需求覆盖。由独立验证者对同一候选实际复跑，记录证据、审查结论和 jj 版本。库实验只回答选型问题。

  | 任务 | 需要查阅 | 验收依据 |
  |---|---|---|
  | [x] 1　定义输入与输出 | [EvidencePackage](../../../features/field_core.py#L965)、[自由空间包](../../../features/free_space_evidence_package.py#L399)、[组距离入口](../../../features/group_distance_evidence_package.py#L1021) | 明确目标身份、范围、平面、眼高、原始关系、输出区间和来源。核对 `occlusion_intersections`、距离包可见区间、`see_block`、视线图与径向代理的边界，注明完整 VGA、视域体积与感知校准的限制 |
  | [x] 2　验证三维查询 | [§33 候选库](../../project/isovist_3d_visibility_research_note_20261208.md#isovist-library-review) | 验证 pysovist 成员命中、t4gpd 互视和 Visilib 点对面查询。独立核验实墙、拼接、细缝、擦边、端点与身份，记录误差和代价。pysovist 与 Open3D 共用引擎 |
  | [x] 3　建立遮挡场景 | [BIM 读取清单](../specs/2026-12-18-bim-ifc-minimal-tags-design.md#ifc-visibility)、[§27–31](../../project/isovist_3d_visibility_research_note_20261208.md#isovist-optional-external-wall-exclusion-20261217) | 目标与遮挡按视域用途共用成员三维 `Analysis`，每件只入场一次。核验缝隙、缺失替身、外墙、出域再入、矮墙、扣洞一次、连续玻璃、局部例外及框玻璃未分。按 §29 验证花窗两条线，在交点判断处用英文注释引用 ASHRAE 189.1-2023 增补 t §8.12(c)，20% 仅用于观景窗评价。**适配和计算必须保持模型无关：不得写死当前 IFC 的 ID、坐标、楼层、数量或名称；缺失、冲突、未知和不支持的 IFC 表示必须走可审计的 `unknown`/`not_available`/失败原因路径。** 单产品普通异常须隔离到其稳定来源 ID，记录异常类型且不发布部分几何；单位、身份约定或稳定 ID 冲突等模型级契约错误须明确拒绝整次构建。仅对可从完整原生三角面集证明的有限世界 AABB 局部化缺失影响；表示 WCS 必须满足读取器支持的 identity-WCS 条件，变换后的坐标仍须有限；其他表示无 bounds 时按可能受影响的查询保守未知。 |
  | [x] 4　计算两个分量 | [§20–21 站位](../../project/isovist_3d_visibility_research_note_20261208.md#isovist-freespace-eligibility-20261215)、[§32 数值判据](../../project/isovist_3d_visibility_research_note_20261208.md#isovist-computation) | 核对边缘格分片、自视、条件布尔值和分母未知。确认同组前挡只计一次，采样漏检保留未决；无观察站位时保留明确原因。分别加密站位与目标面检查收敛。只改可供区时两个分量和分母均不变 |
  | [x] 4b　通用算法覆盖门 | 本节“通用算法门”及 [§30.1](../../project/isovist_3d_visibility_research_note_20261208.md#isovist-defaults) | 用不依赖指定 IFC 的中立场景改变源 ID、部件数量、刚体平移/旋转和几何细节；覆盖任意右手正交分析平面（含倾斜法向）、共同刚体变换下的结果不变、identity 与不支持的表示 WCS、有限坐标变换溢出、退化/缺失面、未知或冲突光学/开洞事实、空目标组、不同普通异常、无 bounds 与经证明 bounds 的缺失、零观察站位及缓存输入变化。逐项断言状态、原因、影响范围和几何不变式。未覆盖的 IFC 表示写成适配器范围，不以指定 IFC 运行代替本门 |
  | [x] 5　接入证据包并回读 | [共享存储](../../../features/evidence_package_storage.py)、[回读测试](../../../test/test_evidence_package_readback.py) | 从包入口计算、保存、读取两类目标。抽取一个自由格和一个原组，依据原始关系复算值或区间。核实相同输入复用、几何或玻璃规则改变时相关缓存失效、旧结果状态可辨 |
  | [x] 6　指定 IFC 整包验收 | [模型现状 §22](../../project/isovist_3d_visibility_research_note_20261208.md#isovist-ifc-occlusion-20261215)、§32.4 | 用指定 IFC 和确认域复跑，核查真实来源、两个分量的分布、饱和与未决范围。交付可定位的平面图与视线、manifest、状态审计和回放收据。记录现实覆盖限制、独立 SPEC/QUALITY 结论和用户或 owner 审阅，缺项保持开放 |

  首版 IFC 项见 [§28.2](../../project/isovist_3d_visibility_research_note_20261208.md#isovist-ifc-inputs)。墙和门窗取 `Body`，外墙查可选的 `Pset_WallCommon.IsExternal` 或可靠边界来源，洞口查 `IfcRelVoidsElement` 与 `IfcRelFillsElement`，玻璃查 `IfcMaterial` 或材料组成与 `IfcShapeAspect` 的对应。采用已有 IFC 事实，普通玻璃免填透射率，例外清单默认空。

  <a id="isovist-execution"></a>

  **.6f 复用已算证据（单项，需求与接口一致性评估）。** `isovist-6f` 位于 `D:/PROJECTS/understandOtherPackage/order_analyzer_isovist_6f`，起点和单一回退点 `4510d72e1c50d122db210342b4f1eb6ea049b356`。变更 `sznnstsuzpyxwzxxqqutukmlkonutwss`，实施前 `13f7bcf83edcc94868150bd36bdb5df317126329`。独立验收后由 `jj_steward` 统一记录候选与接收版本。

  1. 先在 `test/test_isovist*.py` 计数实际占用计算和视域积分。独立预热自由空间后只算视域，两层均热时均不算，换目标预算只算视域，换格网、模式或楼板绑定必须核对新请求。失效模型、过期会话和不符的逐格证据不能命中。
  2. `run_isovist_package` 经当前 owner 和 `adapters/free_space_isovist.py` 使用既有 `run_free_space_package`，核对同一支撑子场景、请求和来源。`features/isovist_cache.py` 按现有配方读写，命中时跳过三角面预处理。IFC 入口跨输出目录和加密算例共享模型旁缓存，显式 `--cache-dir` 使用平铺目录，`--no-cache` 禁用两层。命中与分段耗时只进运行收据。
  3. 用 `pixi run python -B -m pytest -q -p no:cacheprovider test -k isovist` 对照冷、热和禁用结果、来源与指纹，核查 CLI 和独立包互用。visual omitted，调用计数、指纹和逐格校验可直接判定复用。

  **.6f 复用核验。** [候选 02 独立审查](../../../../order_analyzer_isovist_6f/outputs/design/isovist_ifc/reuse-check/acceptance-02.md)为 SPEC PASS / QUALITY Approved，246 项相关测试与 5 项兼容配置检查通过，两项既有迁移失败保留。[同域 IFC 复跑](../../project/evidence/isovist-ifc-20261215.md#isovist-reuse-run04)两层均命中，占用计算、视域计算和三角面预处理均未调用，7 份产物与 run04 逐字节一致。

  **执行与本地回退。** 进度只勾上表。每项按下列顺序交付，编号同时标识拟议的 jj 提交。任务 2 可先在临时 Pixi 环境预检。共用工作区内一次只接收一个增量。实施者先写可失败的行为判据，再补最小实现并更新 `docs/software-architecture.md`。下列新增文件和命令是计划接口，实际入口由对应提交固定。

  | 顺序和拟提交标题 | 范围、交接及独立检查 | 前一可恢复点 |
  |---|---|---|
  | D1 `docs(isovist): define checks and recovery points` | 本表和研究笔记 §28.5。复核六项覆盖、链接、步骤和行尾。使用现有材料作一致性评估，未运行正式 Spec Kit 命令 | D0 |
  | 1 `feat(isovist): bind free cells and original targets` | `features/isovist_inputs.py`、`adapters/free_space_isovist.py`。从当前确认域、已验证的自由空间包及同源格网还原支持片、眼点、条件与两类目标身份。查下方输入检查 | D1 |
  | 2 `test(isovist): compare visibility queries on shared geometry` | `scripts/design/group_level/probe_isovist_backends.py` 与 §33 实测表。记录逐库版本、安装或编译结果、精度、耗时、内存、缺口与取舍。只有采用新依赖时才另提交 `pixi.toml` 和 `pixi.lock` 并复验锁定环境 | 1 |
  | 3a `feat(isovist): bind Analysis and Body parts to sources` | `adapters/ifc_isovist.py`、`features/isovist_scene.py` 及现有替身用途登记。由原模型和原组成员生成场景，逐件查 source、表示、部件、面和变换。目标与挡面共用几何 | 2 或已验证的依赖提交 |
  | 3b `feat(isovist): resolve finite sight lines and glass exceptions` | `features/isovist_visibility.py` 消费 3a 和 2 的查询，按交点还原 `visible / occluded / unknown`、来源与原因。复跑下方穿窗和越界反例 | 3a |
| 4 `feat(isovist): derive both fields from sight relations` | `features/isovist_field.py` 消费 1、3b。先保存逐片互视与片对原组关系，再用相同面积分母算两种目标。独立手算与加密检验见下 | 3b |
| 4b `test(isovist): verify model-agnostic status handling` | 扩展几何、身份、状态、原因与缓存失效的中立场景；不得从指定 IFC 抽取或硬编码夹具事实 | 4 |
| 5a `feat(isovist): publish current package channels` | `adapters/bonsai_confirmed_scope_owner.py`、`features/isovist_evidence_package.py`。`run_isovist_package(*, scene_id, current_owner, …)` 先经 `revalidate_entry_owner`，再由 `prepare_isovist_inputs(scope)` 取同一快照，注册来源、依赖和通道 | 4b |
| 5b `feat(isovist): validate cache and saved evidence` | 同一包入口复用 `features/evidence_package_storage.py`，回读复用 `scripts/design/group_level/replay_evidence_package_readback.py`。分别检验暖读、失效、篡改和独立复算；以通用模型输入变化证明缓存身份覆盖其真实依赖 | 5a |
  | 6a `test(isovist): run and locate both fields on the pinned IFC` | `scripts/design/group_level/run_isovist_ifc.py`。固定源、核实域、走 5a/5b，输出两图、视线及收据到新运行目录 | 5b |
  | 6b `docs(isovist): record whole-package evidence and limits` | 在 `docs/project/evidence/` 记录运行入口、结果摘要、文件位置和 SHA256。独立验收者复跑、检查图和现实覆盖。将仍未证实的部分保留在第 6 项 | 6a |

  **逐项检查。** 测试文件均在 `test/`。在隔离工作区运行 `python -B -m pytest -q -p no:cacheprovider test/<对应文件>`，解释器用 Pixi 锁定环境。隔离目录缺少被忽略的环境时，只借用主目录 `.pixi/envs/default/python.exe` 及其进程 PATH，PYTHONPATH 只补 `OCTA_toolbox-master`。先核对实际项目模块路径。1–5 的数值、来源和缓存检查用直接断言，visual omitted。6 需要定位图，visual required。

  **通用算法门（用户补充）：**指定 IFC 的真实运行只证明该模型的适配和运行收据。实现验收还必须覆盖模型无关的中立场景：不同部件数量、任意稳定源 ID、不同分析平面/放置、对整个场景与平面施加任意共同刚体变换、缺失或退化几何、未知或冲突材料/开洞、空目标组、无法定位缺失、无观察站位和缓存输入变化。测试不得依赖当前模型的产品号、楼层、坐标、数量或名称；算法只消费适配后的米制三角面、原生事实所支持的光学决策、组关系、当前自由空间和显式参数。无法满足通用查询契约的 IFC 表示应作为适配器未覆盖范围记录。未知不得填零、visible 或 occluded，且每个保守结果要带可回查原因。

  1. `test_isovist_inputs.py` 与 `test_package_analysis_context.py`。从 `free_space` 的 `value / raw_status / cell_locator` 回到 `decode_cell`，核对来源、域绑定、格网、平面和单位。独立解析来源平面再比较显式上下文，防止覆盖错误。底层无平面时要求同源请求的平面证明。接受正确的扩展 `normal / units`，拒绝错法向、错楼层、错单位、错格和错源。裁剪面积须等于 `domain_intersection_area`，多片分别取严格内部代表点。已占格权重为零，未决资格单列，已知片定位失败仍保留面积。`conditional` 保留布尔值和条件。默认眼高为当地地面以上 1.5 m。两种目标分别用既有格地址和准入原组 ID，重叠投影仍可分别查询。
  2. 用 `python -B scripts/design/group_level/probe_isovist_backends.py` 记录查询能力。对同一组坐标比对解析答案或独立双精度逐面参考。测试实墙、拼接、窄缝、擦边、两个端点、目标后方、同组前件、框玻璃交界和不确定部件。检验 `pysovist` 的成员 ID、`t4gpd` 的有限段及 `Visilib` 的点对面全挡判据。共享底层引擎的一致性只验证接线。未运行项写明障碍。仅采用能通过相应判据的能力，缺全挡证明时保留未决。`occlusion_intersections` 仅回答前向命中，距离包的转角净空、`see_block`、视线图和径向代理均不能给出这套逐面证据。范围不含完整 VGA、可见体积和感知校准。
  3. `test_isovist_scene.py`、`test_analysis_substitute_discovery.py` 和 `test_isovist_visibility.py`。用完整源查沿途遮挡，用准入原组确定发布目标。对照一件多组、替身缺失、组内缝隙和同源 Body 重复。查虚拟边界、外墙本身排除且不连带窗框、凹域外再入及模型缺失。矮墙等高可越过、斜视可受阻。核验宿主扣洞一次、未开洞墙、两层普通玻璃、局部例外及 §29 花窗的开孔、图案和未定位三种结果。确定挡面可裁定此前存在未知命中的线段。端点、等深、擦边按源精度复核。覆盖身份可用但几何/属性读取失败时单产品隔离；模型级身份冲突仍拒绝。保留原坐标和部件身份，不写入新 IFC 标签。Unsupported representation stays explicit and never silently drops into a favorable visibility result.
  4. `test_isovist_field.py`。两个面积为 1、3 m² 的片互挡时，各自仅自视，格读数应为 1/4、3/4。第一片见某组、第二片未决，则组区间为 [1/4, 1]，无单值。两片互见时都为 1。检查自视不发射、静态眼点仅算无序对、同组前件只计一次，正立体角可见、仅擦边或有限采样落空不能证全挡。单格多片按面积合并上下界。A 为零或资格未定时两类都不归一，并保留无站位原因。只改可供区时 A 和两个分量不变。固定面积分别将站位间距减半、加密目标面，记录未决面积、区间变化、耗时和峰值内存。
  4b. 以不依赖指定 IFC 的中立 fixture 改变 source ID、部件数量和放置；注入缺面、退化面、未知/冲突材料与开洞状态、空目标组和无 eye points。断言相同几何在刚体坐标变换后关系不变，跨来源身份不串用，任何无法定位的缺失均不被证明为 visible/occluded，零站位不能发布可用标量。缓存改动只按实际输入依赖失效。
  5. `test_isovist_evidence_package.py`、`test_isovist_readback.py` 与 `test_evidence_package_readback.py`。场景保留原始关系，格和组分别发布 `A / V / U`、上下界、可用单值和条件。量尺 0 表示没有联系面积，1 表示全部联系。三种输出直接追溯实际源。通过 `EvidencePackageDependency` 明确选择自由空间通道和完整依赖图。场景、模型、来源、平面、查询、配方、通道七类指纹覆盖原组、部件、几何、地面、眼高、例外、容差、采样、后端与版本。冷算、暖读、禁缓存结果一致。暖读仍重新确认，拒绝过期域。逐一改几何、玻璃规则和眼高应失效。篡改汇总或删关系须拒绝。缓存收据与 `serialize_evidence_package_output` 裸输出分存。用外部 SHA、当前合同与来源、精确选择、依赖图经 `consume_saved_evidence_package` 回读，独立从保存的关系重算一格一组。过期依赖不泄露读数，当前结果可为 partial。
  6. 从默认目录只读打开 `D:/PROJECTS/understandOtherPackage/order_analyzer/outputs/full-rhino-ifc-2026-09-23/live-rhino-10500-furniture-groups.ifc`，运行产物写入隔离目录，SHA256 `1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`。检查原始 37 组和组内 95 件、准入差异、真实眼高及缺失的材质和洞口事实。以当前 owner 核实确认域，历史 run07 仅可复核历史。重开保存结果并核对两张同坐标平面图、实际视线、来源 ID、单位、图例、manifest 和收据。分别按地面面积和组数报告分布、确定为 1 的比例、未决宽度及加密差异。若墙窗例子不在模型中，注明仅有构造检验。技术审查与用户或 owner 审阅分别记录。

  **实施记录。** 任务 3–5 及模型无关检查已通过，详见[原生运行和独立核验](../../project/evidence/isovist-ifc-20261215.md)。第 6 项经独立审查及 [Owner 对 run04 三图的复核](../../project/evidence/isovist-ifc-20261215.md#isovist-owner-reception)完成，勾选仅表示证据包技术验收，不含用户阅图或感知验证。下方拟提交顺序与实际版本分别记录。

  **接收记录。** 任务 2 `955817196ace` 两个 Pixi 环境实测 11 例，独立复核 33 个命中及三个端点判例。见 [§33「有限线段与目标面实验」](../../project/isovist_3d_visibility_research_note_20261208.md#isovist-library-review)。D1 `84753a3d7485` 复核了 16 个链接。任务 1 `345bbf8476da` 独立复跑 66 项通过，另用真实包验证格网原点偏移，修正小岛漏算。SPEC PASS，QUALITY Approved。

  **版本记录与恢复步骤。** 工作区 `isovist-6f` 位于 `D:/PROJECTS/understandOtherPackage/order_analyzer_isovist_6f`。从 `9856de2b89aff1699f51fd63eb19bc26fa2f8f38` 派生，D0 是 `mxtpxrkloxztrnqptyytutkuontqlorl / 8f2ea093ea1888a8e0d880dba02bea7699f4d420`。独立核验七份文件、四个既有模块 120 项通过，SPEC PASS、QUALITY Approved 仅覆盖设计存档。D1 起始 change 为 `xnvmltnyoovpukptomrwouoqzolusrxw`，初始空提交 `7492665d40e28560ed0aa17fa7d262880e64c0aa`。主聊天负责范围和接收，`jj_steward` 独占版本写入，实施者与验收者分开。

  1. 每次开工先核对 `jj --ignore-working-copy log -r '@ | @-'` 和磁盘实际内容。版本员在停写后记录父版本、change、候选 commit、逐文件 SHA256 和 `jj --ignore-working-copy diff --stat -r @`。本工作区父文件行尾混用，写操作用命令级 `jj --config 'working-copy.eol-conversion="none"'`，沿用每个父文件原行尾。只读视图不能代替磁盘检查。
  2. 独立验收者对冻结的字节重跑对应检查，留存 cwd、环境、命令、退出码、日志或图、SPEC 与 QUALITY 结论。变更后重验受影响项。版本员复核相同字节和路径后执行 `jj --config 'working-copy.eol-conversion="none"' commit -m '<表中标题>'`。核对新 `@-` 的树、父 ID 和新空 `@`，在下一次记录中写入接收的 change / commit。任务全部通过才勾上表，技术接收和用户审阅分开。
  3. 失败先保留候选及运行目录，在该 change 修复。需撤回整步时版本员先固定失败现场的 change、commit 和文件哈希，再用 `jj --config 'working-copy.eol-conversion="none"' new <上表已验收父提交的实际 ID>` 开出空变更。核对父树，复跑父版本对应检查。失败线保留供比较。多工作区共享仓库，不用全仓操作回退，不改默认工作区、不移动书签、不推送或合并。

- [ ] **BLOCKED — 资料和规则不足：**对指定 IFC 中可观测的三种对照读法做数值比较：全部当前证据同时使用；暂时移除用于提出候选的证据后再读归属；以及使用独立或留出的证据（若真实 IFC 中存在）。当前仍没有批准的唯一候选提议 recipe、归属读数映射或独立/留出归属证据，因此不能产生可辩护的数值比较；强度 `M` 保持未决。并行 geometry-only 候选诊断已完成，但它只比较提议形状，不构成 recipe 选择或归属读数。已完成可行性与来源重合审阅，证据见 [`group-attribution-readout-comparison-preflight-v1.md`](../../project/evidence/group-attribution-readout-comparison-preflight-v1.md) 和 [`group-candidate-recipe-diagnostic-v1.md`](../../project/evidence/group-candidate-recipe-diagnostic-v1.md)。不得使用合成预置读数估计膨胀效应。依赖此项的 recipe 决策、搜索成本和 profile 决策停止，直到规则或证据边界经用户审阅。
- [ ] 仅用指定 IFC 选择未参与规则设计、来源可追且可遮蔽 authored-group 名称的真实场景进行盲审；审阅材料及记录都由该 IFC 的平面图呈现，并记录证据链是否可理解、异议、缺失和冲突。场景不合适或无法盲化时，记录原因并保持现实解释性未决，不换用或构造其他场景。
- [ ] 形成基于指定 IFC 的 recipe 决策记录，附可定位全部相关读数的平面图；仅在审阅证据支持时固定 recipe 语义，否则保留并行 recipe 或未决，不选唯一候选。不得把构造 fixture 的成功写成现实有效性。
- [ ] recipe 语义稳定后，才新增搜索规模/时间/内存诊断，并复用 Stage A 的 37-node 基线；只测新增搜索行为，诊断结果映射回指定 IFC 平面图，预算截断明确标 `incomplete`。recipe 未稳定时保持此项未执行，不测成本。
- [ ] 若上述结果改变 spec 的边界或读数定义，先更新并重新审阅 spec；若没有改变，记录“spec 继续作为基线”的审阅结论。

**阶段 2 通过条件：**输入门通过；同源依赖结论有证据或明确保留未决；真实场景已经盲审，或已说明没有合适场景并将现实解释性明确记为未决；recipe 与搜索成本只在其前置条件满足时裁定。未决门必须记录对后续 E、M 和 profile 分别有什么影响；不得因未决而强行推进数值强度。**2026-12-01 用户明确将阶段 2 当前标为跳过、未完成；移除 `.6`/`.6d` 排列契约与实现作为阶段 2 完成必要条件，且新增 `.6e`/`.6f` 设计与完成任务也不构成阶段 2 恢复或通过条件。所有这些项仍以未勾选状态保留在 checklist，不以跳过或暂缓冒充完成。**

### 阶段 3：通过审阅门后实现证据场

**进入条件：**阶段 1 与阶段 1B 完成；阶段 2 当前适用的每项审阅门均已完成，或已将资料不足及未决结论、原因和影响记录清楚；计划/spec 如有变更已复审。2026-12-01 阶段 2 当前标为跳过、未完成；暂缓的 `.6`/`.6d` 与新增 `.6e`/`.6f` 保留在 checklist，但不作为阶段 2 完成或本阶段进入的必要条件，也不因此自动启动阶段 3。无合适真实场景时，将现实解释性明确保留为未决；缺少可辩护的数值映射时，只阻止标量 `M` 和数值 profile 的冻结。两种情况本身都不阻止按已审阅结构实现非数值证据场 `E`，但不得把其结果描述成现实验证通过或可解释强度。

- [ ] 按已审阅的 recipe 记录 `P=(recipe, scope, proposal_extent, closure_status, proposal_evidence)`；候选发现与 attribution 分开，闭包只在对应 recipe 的搜索完整时声明。无已批准 recipe 时不得暗选单一方案。
- [ ] 为每个候选和尺度/查询建立冻结作用域内全部合格 AuthoredGroup 的 `E(g,k,s)` 记录，含 proposal extent 内外的区分、逐家族观察/极性、状态与原因、source refs、依赖及 proposal exposure；scope 外实体另记原因，不造零值 cell。
- [ ] 将已核验的互斥只作为候选联合参与约束；无效、歧义、越界端点保留未决诊断。让 `search_status` 独立于 field cell 状态，截断搜索不可标为 closed。
- [ ] 仅基于指定 IFC 提供可复放的来源驱动验证，检查该源实际呈现的完整作用域覆盖、重叠候选、共享来源去依赖、状态传播、互斥端点、proposal 外读数和 incomplete 搜索；不得创建新 fixture、模拟场景或预置读数。不在 IFC 中出现的情形逐项记录为未覆盖。每个实际 field cell 和验证发现都须映射到 IFC 平面图及 manifest；不得把历史夹具通过作为现实校准结论。
- [ ] 将场作为内部设计/实现结果，不接 UI，不增加公共 API 或 `room_analysis_model` 字段；若消费者需要新输出形状，先更新 spec 并重新审阅。

### 阶段 4：可选强度投影与成员 profile

- [ ] 仅当阶段 2 提供可辩护的证据映射时，为有依据的证据家族派生非概率 `M_k(g,s)`；没有共同量尺时保留分家族向量，不生成合成标量。
- [ ] 只汇总可用的 proposal-extent 成员读数；保留均值、中位数、弱尾等并列 profile 视图及成员数、有效读数数、expected/observed family coverage、状态计数和缺失原因。具体生产统计量须经审阅，不得由本计划默认选定。
- [ ] 未知、缺失、invalid、冲突或 not_available 不填零；singleton 无内部关系证据时不得自动得满分；候选间不归一化，不生成 winner。
- [ ] 将每个可用 profile 读数、状态及成员覆盖投影到指定 IFC 平面图；完整结果通过图层/分幅和 manifest 逐项可查。无法由该 IFC 定位的 profile 结果不计为完成证据。
- [ ] 只有当 profile 读法通过独立审阅且平面图交付门通过后，才将这一阶段标为完成；否则将 M/profile 限制保持为 spec 中的未决事项。

## 当前 checklist 之外的远期规划（2026-11-23）

本节排在阶段 4 最后一项之后，不属于当前执行链，也不是完成当前其他任务的前置条件。

- [ ] **Grid／Frame 与 Scene Grid 的位置评价悬置。** 仅在用户明确要求恢复后继续。清单完成后也不自动重启研究、方案比较、实现或可视化。旋转／方向 D 已完成并独立保留。
  - 保留已有位置候选实现、真实 37 组结果、技术测试及历史反例；当前 v2 只测量给定 Grid 跨度／步长下的观测上下文复现差异，不能据此认定建筑学位置协调或独立性目标已完成。
  - 恢复时先对照[位置现状](../../project/grid-position-current-status.md)和[主设计](../../project/group-grid-spatial-association-design.md)，明确建筑学语义、可表达的现象／反例及验收方案，再决定内部算法与包内统一输出，最后重跑位置可视化。既有独立 D 输出保持。
  - 当前阶段不继续调整位置算法、输出函数、配色或重跑 IFC；不删除已有代码与产物，不将技术通过记录改写为最终语义验收。

## 停止条件与执行记录

- **2026-12-23**　指定 IFC 与全部原组身份、文件预检及任务登记已核对。[G5 后续](#g5-file-run-20261223)先做实模全包首次计算及重启读回，再按逐项索引验图。三面墙的局部高度仍未决，当前无预检红项。上次分包结果只作对照，G5 保持开放。
- 以下任一情况均停止依赖任务：输入资格仍有消费者分歧；互斥端点不能唯一解析；证据来源/依赖不可追；同源比较没有可辩护读数；真实场景不适合盲审；recipe 闭包未定义；搜索预算导致 incomplete；profile 需要未经审阅的权重或阈值。
- 停止时保留已计算的证据及其状态，不回退成硬分区，不删掉未知，不以“继续实现”为理由补默认值。
- **执行记录（2026-10-27）：**阶段 1 已完成：`eligibility` 透传 authored input completeness，IFC adapter 保留空 `IfcGroup`，完整阶段 1 回归 `221 passed`，architecture map 同步；详见阶段 1 checklist 的逐项证据。历史 IFC 关系实验在指定路径的旧字节版本上记录 37 组/666 组对、650 gap/10 contact/6 overlap，且全部 diagnostic-only；当前同路径文件的长度和 SHA-256 已变化，旧计数及图不能作为当前结果。此前 1B.1 RED 测试使用 `_neutral_scene()` 合成矩形几何，违反本阶段 IFC-only 数据边界，已撤下该测试。
- **执行记录（续，2026-10-27）：**按历史记录推断并暂锁定 IFC 源；1B.0 已通过：当前文件为 408618044 bytes、SHA-256 `1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`，IFC4，Project GlobalId `2uGd6yom9GZe5$z7LfbGW0`，长度单位 mm（0.001 m），37 个精确标记家具组、95 条唯一 IfcFurniture 成员引用均有 Body representation；核验前后 hash 一致。Source manifest：`docs/project/evidence/group-attribution-ifc-source-manifest.json`。Body 几何有效性、关系包、契约测试和平面图结果尚未完成；当前下一项为 1B.1，仅用此 IFC 编写契约测试。不得直接实现 trend、语义、自由空间、墙体或强度包。
- **执行记录（续，2026-10-27，阶段 2A）：**在不重新加载 IFC 的前提下，使用同一指纹运行产物生成 seed 关系剖面。`pixi run python -m scripts.design.group_level.run_seed_candidate_profile_experiment` 成功；脚本自检并外部审计确认 37 seed、666 组对、每 seed 36 条关系、完整 37 组 scope、37 张平面 SVG，全部 XML 可解析，source fingerprint 与 query plane 对齐。输出只保留 gap/contact/overlap 观察和相对排序；参与度、membership、support、strength、closure、winner 均未生成。阶段 2A 可勾选，但用户仍需审阅少量 seed SVG；正式 recipe、参与公式与强度决策保持未决。
- **jj 记录（2026-10-27，阶段 2A checkpoint）：**实验与证据文档已提交到本地 change `uovrnnxq`（bookmark `codex/group-attribution-seed-experiment`，message `experiment: complete seed relation profile diagnostic`）；当前工作区保留空的后续 change，未执行 push/merge。`jj status` 反复报告一个既有的未跟踪文件 `docs/project/evidence/d6-space-field-soft-field-boundary-repair-v1-empty-space.json`（约 1.3 MiB）超过默认新文件快照上限；本次未删除、未修改、未纳入该文件，也未让它阻断本实验 checkpoint。
- **用户审阅记录（2026-10-27，阶段 2A 距离表达）：**用户确认 seed 图作为“距离”表达是正确且有用的。该确认只通过几何距离的可视化表达门；尚未批准距离到软参与、候选闭包、势/强度或其他证据的映射。下一步先讨论距离在场中的保留与使用规则。
- **逐层可视化记录（2026-10-27，阶段 2A）：**按用户要求，对一个真实且含接触关系的 seed 生成距离、接触、正面积重叠、来源/状态四张同源平面图。选定 seed 覆盖 36 个组对，其中 1 个接触成员对、0 个正面积重叠成员对，36/36 关系有 source IDs；四个 SVG 均由同一指纹 IFC 的已保存投影几何生成并通过 XML 解析。证据：[`group-seed-evidence-layer-visualization-v1.md`](../../project/evidence/group-seed-evidence-layer-visualization-v1.md)。该图层交付只验证通道可分别呈现，不改变参与度、组合或强度未决状态。
- **用户计划补充（2026-10-27，证据结构渐进）：**用户确认将“先让证据包暴露结构需求，再逐步调整证据结构，最后裁定最小分辨率与组合规则”纳入当前计划。该原则已写入阶段 2 的固定工作规则；不得把当前几何包的结构试验提前宣称为最终 spec。
- **阶段 2B.1 执行记录（2026-10-27，势/趋势审计）：**现有代码已能产生组级四类趋势描述，但它们仍属于 `group_self_description` 的组几何描述，不属于当前组间几何关系证据包。历史 IFC 趋势结果绑定旧指纹，当前源不能直接复用；旧测试 monkeypatch 漂移已修复，焦点回归 `13 passed`。当前 IFC 样本重放确认 3 个完整组的 typed Analysis bindings 均 accepted、四类 estimand 均 computed；由于现有 runner 在前三个完整组后停止，这不是 37 组全量证据。下一项是讨论并冻结第二包的 target、通道和状态/来源承载，再决定是否写全量当前 IFC 诊断 runner。
- **阶段 2B.2–2B.3 执行记录（2026-10-27）：**用户同意第二包工作契约后，新增 `features/group_trend_alignment_field.py` 与只读 runner `scripts/design/group_level/run_group_trend_alignment_field_ifc.py`。runner 只从固定 IFC 提取 37 个精确家具组和 95 个成员的 Body/Analysis 表示，单次构造 NeutralScene 与描述，生成 37 个 group-target Envelope、四个并行通道及 148 个同一 `ifc-world-plan` 的 SVG；源文件前后指纹一致，所有 SVG XML 可解析。当前 IFC 全部四通道为 computed，但这只表示现有 descriptor 已计算，不代表势、强度、候选或归属已决定；partial/invalid/not_available 状态在本源未出现，仍未覆盖。证据：[`group-trend-alignment-field-package-v1.md`](../../project/evidence/group-trend-alignment-field-package-v1.md)。下一步仍是阶段 2 的真实读数比较、盲审和 recipe 决策门，不是合成趋势或强度。
- **阶段 2B.4 执行记录（2026-10-28）：**按用户“组作为最小公开单位、单体家具层暂时沉默”的决定，趋势包 active channel 已收缩为 `overall_group_axis` 与 `layout_axis`；`member_frame`、`member_axis` 及成员绑定改为 suppressed/audit。几何关系包仍保留组对 envelope，但把 member-pair 观察显式标为 `audit_only`，并写入组级聚合 `deferred` 以及历史 semantic/neighborhood/position/column-grid 对照 provenance。新增 `test/test_group_evidence_unit_boundary.py`，聚焦测试 `2 passed`。没有重新运行耗时的全 IFC v2 runner；旧 v1 产物保留，不能当作 v2 的现实验证。详见 [`group-relation-history-audit-v1.md`](../../project/evidence/group-relation-history-audit-v1.md)。
- **阶段 2B.5 协议记录（2026-10-28，历史状态）：**协议首次起草时为 docs-only，明确 package contract、cache snapshot 与 read-only freshness checker 的边界；该状态已由下方实现续记更新。未实现 automatic recomputation、cache storage 或 local dependency graph。
- **阶段 2B.5 实现续记（2026-10-28）：**按已授权范围实现共享 package contract/freshness checker 与 JSON-safe UI status payload，接入几何关系和趋势 runner，并新增 focused invalidation tests 及真实 pinned IFC 的 in-memory rotation visual diagnostic。未实现 UI、automatic recomputation、cache storage/eviction policy 或 target-level dependency graph。最终 real-IFC validation 与 focused regression 结果记录于交付说明；此前 docs-only 状态仅描述协议首次落地时的状态。
- **阶段 2B.5 实际重算补充验证（2026-10-28）：**在固定真实 IFC 的内存场景中旋转一个家具组 17°，另一个组作对照；组间几何关系包和趋势对齐包的 builder 均实际重新运行。报告显示旋转组相关几何读数及趋势读数变化，对照组趋势读数不变；IFC 文件前后 SHA-256 相同。证据：`outputs/design/group_evidence_actual_recompute_ifc/run_20261028T121537.640187Z/recompute_report.json`、`baseline_plan.svg`、`rotated_plan.svg` 及 before/after envelope JSON。范围仅为两个真实家具组的 IFC 子集，不是全 37 组重跑；当前没有势/强度 builder，因此不能声称势包已重算。下一项回到阶段 2 的三种对照读法；开始前先与用户澄清哪些证据用于提出候选、哪些证据用于读取归属，以及是否存在独立或留出证据。
- **阶段 2 读数比较可行性审阅（2026-10-28）：**只读检查固定 IFC 的几何关系包、趋势对齐包 v2 边界、seed 关系剖面和当前 `group_self_description`。结论是三种对照读法目前不能数值化：几何包的组级聚合和 formal membership edge 均 deferred/null，`candidate_views` 仍 deferred，seed profile 没有 participation/strength，趋势包只描述单组轴且没有组间相似度；AuthoredGroup 是输入事实，不是 ground truth；现有包共享固定 IFC 的来源/成员身份，没有真正独立或留出归属标签。未生成候选、归属、参与、势、强度或 comparison plot。报告：[`group-attribution-readout-comparison-preflight-v1.md`](../../project/evidence/group-attribution-readout-comparison-preflight-v1.md)。因此原数值比较项保持未勾选并标为 BLOCKED；下一步需用户先决定是否讨论候选提议/归属读数规则，或逐个讨论并加入一个新的证据包。
- **阶段 2 候选/读数规则草案（2026-10-28）：**新增 [`group-attribution-candidate-readout-draft-v1.md`](../../project/evidence/group-attribution-candidate-readout-draft-v1.md)，冻结 `P`/`E` 的记录边界和当前 seed 视图的诊断边界，但没有选择最近邻、接触、阈值、top-k 或并行 recipe，也没有选择闭包规则、参与度映射或强度公式。该草案供用户决定下一条设计路径；在决定前，阶段 2 数值比较仍保持 BLOCKED，不能进入生产候选/归属实现。
- **阶段 2 候选提议形状诊断（2026-10-28）：**在不加载 IFC、不创建模拟几何的前提下，复用同一真实 IFC 指纹的 seed profile 与 plan geometry，生成最近邻一步和直接接触一步两套并行 proposal 视图。结果覆盖 37 seed、666 组对、74 个完整 scope SVG；两套 proposal 都保持 `closure_status=not_evaluated`，没有 participation、membership、support、potential 或 winner。最近邻 extent 分布为 34 个 2 组、3 个 3 组；接触 extent 分布为 8 个 1 组、26 个 2 组、3 个 3 组。该诊断只让一阶 pair-expansion 形状可审阅，不选择 recipe，也不解除阶段 2 数值比较阻塞；它不能代表目标中的多组候选模型。证据：[`group-candidate-recipe-diagnostic-v1.md`](../../project/evidence/group-candidate-recipe-diagnostic-v1.md)。
- **阶段 2 方向修正（2026-10-28）：**用户明确指出系统不是做家具组两两配对。由此将 pair-expansion 诊断降级为结构性材料：保留其完整 scope、来源和图面，但禁止把 seed+neighbor 解释成候选分组。下一步先审计早期多组组织视图/整体候选算法，再设计以组集合为单位的 candidate proposal；组对 gap/contact/overlap 只能作为其中的证据通道。
- **阶段 2 多组候选历史审计（2026-10-28）：**历史 D6 与早期 2D 实现确认“先组对关系图、后多组 candidate”的分层；`connected-components` 仅作 chaining baseline，`complete-link`/最大组内间隙可作 set-level 比较，`position_grammar` 可提供多组排列证据但不是 candidate selector，`inferred_region_candidates` 与家具组候选属于不同层，旧 `_score_inter` 不是候选生成器。下一步据此设计 set-level candidate contract/诊断，不再把 pair-expansion 图当作候选方案。证据：[`group-set-candidate-historical-audit-v1.md`](../../project/evidence/group-set-candidate-historical-audit-v1.md)。
- **阶段 2 多组候选集合诊断（2026-10-28）：**复用同一真实 IFC 的 666 组对观察，构造两套仅用于结构比较的集合级图：最近邻关系图的连通分量、接触关系图的连通分量。结果分别为 14 个候选集合（8×2、3×3、3×4）和 21 个候选集合（8×1、11×2、1×3、1×4），每套覆盖全部 37 组；共 35 张同一分析平面 SVG，全部 XML 可解析。候选记录包含完整 scope、proposal extent、关系/来源引用和 `closure_status=not_evaluated`，不生成 authored membership、participation、potential、strength 或 winner。该诊断确认了多组候选的表示方向，但 connected-components 仍只是 chaining baseline，未选择正式 selector。证据：[`group-set-candidate-diagnostic-v1.md`](../../project/evidence/group-set-candidate-diagnostic-v1.md) 与 `outputs/design/group_set_candidate_diagnostic/run_20261028T_set_level_v1/`。
- **阶段 2 候选图面审阅（2026-10-28）：**用户选择先审阅两套候选图，再决定规则。对同一真实 IFC 平面的最近邻 seed-0003 与接触 seed-0003 代表图进行审阅：红色 seed、黄色 proposal extent、灰色完整 scope 的层次清楚；接触方案在无接触 seed 上保留 seed-only，不补造邻组。该审阅确认图面表达可继续使用，但不支持选择任一 recipe。证据：`group-candidate-recipe-diagnostic-v1.md` 的 Visual audit，以及运行目录中的两套 SVG/PNG 样本。
- **阶段 2B.6 方向修正（2026-10-28）：**用户明确说明排列模式的理论规则是“整个分析空间内的家具统一进入同一个排列标准”，不存在由实现自动产生的最小排查范围。由此，现有 `position scope` 只能作为旧代码中的技术分组名，不能直接升级为设计对象；下一步排列证据包应以同一分析平面内的全体合格家具组为输入。region 拆分、组内单体排列、OCTA ideal slot 映射、多个模式并存时的表达仍未决，未进入实现。当前未修改代码，阶段 2B.6 保持未勾选。
- **阶段 2B.6 契约审阅记录（2026-10-28）：**owner 审阅确认契约可进入 IFC-only runner，但补齐了现有 `FieldResultEnvelope` 必需的 `target.identity`。多模式的首版表达固定为同一全空间 query 下的独立 hypothesis 列表；hypothesis 可重叠或冲突，保留关系与状态，不合并、不选 winner。后续修正明确：统一排列标准不是绝对横向/纵向；排列方向必须来自已接入的势/趋势通道（`overall_group_axis`、`layout_axis`），缺失时保留 `not_available`/`partial`，不得用世界轴或分析平面轴语义补齐。该决定只冻结证据承载方式，不批准 OCTA ideal-slot、归属、势、参与度或强度。下一项为 2B.6a，只读生成指定 IFC 的 Envelope、完整平面图和 manifest。
- **阶段 2B.6 顺序修正（2026-10-28）：**用户要求先实现完整家具组势，再实现排列模式，因为排列方向应由势提供，不使用绝对横向/纵向。代码审计确认 `overall_group_axis` 和 `layout_axis` 只是两类几何趋势描述，并非完整势，也没有 inter-group potential similarity 或 higher-level channel mean/dispersion。排列契约因此保持未完成；下一项改为讨论并记录家具组势证据包细节。讨论笔记：[`group-potential-and-trend-design-note.md`](../../project/group-potential-and-trend-design-note.md)。
- **阶段 2B.6 规则收缩（2026-10-28）：**用户确认单体家具与整个家具组分属两层；当前只处理组级整体 PCA 轴，不启用单体轴/frame。用户进一步确认 axis-only 势只使用 `overall_group_axis`；`layout_axis` 保留为独立组级排布描述，不进入当前势。历史设计审计补证了三层结构：组自身 PCA 轴清晰度/strength、组间无向轴夹角/相似性、相似轴形成的上层方向合力及其离散度。当前代码已有第一层，但尚未实现后两层。Frame 是下一个家具组级新证据包，Form 与 Scale 合为独立几何特征包。代码核实：`overall_group_axis` 与 `layout_axis` 是两种组级协方差 PCA 描述，各自输出一个主轴（modulo 180°），不是同一次 PCA 输出的一对轴；组级公开结果不输出 PCA 次轴。故下一步是审阅既有强度语义，再讨论组间轴夹角/相似性和上层合力；Frame 规则由用户提供后再记录、审阅和实现。Form/Scale 包与排列包的相对先后未定。排列不得使用 Frame、Form、Scale 或绝对 world/plane 轴替代其已审阅的组轴势输入。
- **阶段 2B.6a.1 执行记录（2026-10-28）：**历史审计确认 `C = area_weighted_total_covariance_pca` 是组整体轴，方向为主特征向量 modulo 180°，`strength = (lambda_primary - lambda_secondary) / (lambda_primary + lambda_secondary)` 是确定性轴清晰度；退化/无效状态保持显式。当前 `_covariance_axis` 已实现该读数。历史设计同时保留了组间轴关系和上层平均/合力的语义，但没有在当前包中实现。后续只讨论后两层，不重复实现单组 PCA 强度。
- **阶段 2B.6a.2 设计增补（2026-10-28）：**用户确认组间证据不仅可以比较轴角度，也可以比较各组自身轴清晰度；同向但低清晰度的轴不应自动产生强合力。证据包可在内部组合角度关系、清晰度兼容和派生关系读数，但必须保留原子观察、组合规则、状态和来源，最终对外仍作为一层结构化证据输出。具体公式、权重和量尺保持待审阅。
- **阶段 2B.6a.2–.3 执行记录（2026-10-28）：**用户确认组间关系同时可读取轴间夹角和组自身清晰度；方向相同但自身轴不清楚时，关系/合力应被削弱。用户确认证据包可以在内部容纳多种几何计算和逻辑，保留可追溯的原始量与派生量，对外输出一层证据。相似映射、清晰度兼容方式、权重和 resultant 公式仍未决定。历史背景见 [`grouping-goal-alignment.md`](../../project/grouping-goal-alignment.md#用户澄清家具组势特征与上层组势2026-10-26) 与 [`d6-trend-estimand-owner-review.md`](../../project/evidence/d6-trend-estimand-owner-review.md)。
- **阶段 2B.6a.3.1 执行记录（2026-10-28）：**用户同意清晰度的两种作用并列保留：组间关系中作为可信度/支持证据，上层合力中作为方向贡献权重。具体 `min`、几何平均或其他映射仍未冻结。
- **阶段 2B.6a.3.2 执行记录（2026-10-28）：**用户同意低但有效的 clarity 保留角度作为弱证据；若 PCA 轴为 undefined/degenerate，则不算角关系、不填零、不造方向，在上层合力中不贡献方向并保留覆盖诊断。

**阶段 2B.6a.4 执行记录（2026-10-28）：**用户确认上层合力必须拆成独立的 `direction_coherence` 与 `resultant_strength`。因此同向但整体低清晰度的有效轴可以显示高方向一致性，同时显示低合力强度；退化轴仍不贡献方向并保留覆盖缺口。具体权重、归一化和离散度公式未冻结。

**阶段 2B.6a.4a 执行记录（2026-10-28）：**实现了内部 `EvidencePackageOutput` 输出契约，来源 envelopes 及原始渠道完整保留，派生输出独立存放，并带渠道来源引用、量尺元数据和输出函数版本身份；没有给几何/趋势包增加未审阅公式，也没有实现跨包融合。新增 contract-only 单元测试，不构造场景/几何/IFC 读数。验证：`$env:PYTHONPATH='.'; pixi run pytest test/test_evidence_package_output.py test/test_field_core.py test/test_space_field_visualization.py test/test_group_evidence_unit_boundary.py -q`，33 passed；`pixi run python -m compileall -q features/field_core.py test/test_evidence_package_output.py` 通过。直接运行 pytest 的初次收集因 `test/test_field_core.py` 使用顶层 `features` import、进程未含仓库根目录而失败；补入 `PYTHONPATH=.` 后同一组测试通过。

**阶段 2B.6a.4b 执行记录（2026-10-29）：**在共享核心增加必需输出函数的 `EvidencePackage` 执行模板；函数结果必须通过既有 `EvidencePackageOutput` 结构、状态/量尺、来源链和原始输入保留校验。spec、架构文档和架构记忆同步说明计算公式的科学正确性仍需包级审阅，且直接构造输出对象尚未被全局禁止。契约测试覆盖缺失/非 callable 函数、非 iterable/错误类型结果、来源链失效和输入通道保留。验证：`$env:PYTHONPATH='.'; pixi run pytest test/test_evidence_package_output.py test/test_field_core.py test/test_space_field_visualization.py test/test_group_evidence_unit_boundary.py -q`，35 passed。
指定 IFC 集成冒烟随后使用同一源文件的真实 2 个家具组和现有趋势包 envelope；输出函数只产生 `not_evaluated` 契约探针，不宣称趋势或势公式有效。结果为 2/2 envelope 通过、2/2 派生输出、两个源通道完整保留、JSON 序列化通过，IFC 408618044 bytes / SHA-256 `1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077` 前后一致。两个样本组映射到该指纹下既有的 4 张组级 plane SVG，全部 XML 解析通过。全量 37 组重提取未作为本项必要验证，避免重复昂贵 IFC 几何计算。

**阶段 2B.6a.6 执行记录（2026-10-29）：**用户确认全体家具组范围内每个无序组对都可查关系，组对不是配组；关系层分开保留无向夹角、方向相似度、清晰度相似和共同清晰度支持，不合成总分、不并入全场 resultant。设计已确认。

**阶段 2B.6a.7 执行记录（2026-10-29）：**复用固定 IFC 指纹下已保存的 37 组 axis Envelope 与同源平面几何，生成 `outputs/design/group_axis_relation_diagnostic/run_20261029T131057Z/`。结果覆盖 37 组、666 个无序组对；四个关系通道均为 `computed`；方向相似度与共同清晰度支持矩阵均为 37×37、对称、对角线不适用；中性平面图不画轴线、关系边或全场合力方向。所有 SVG XML 可解析，来源 SHA-256 为 `1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`，未重新提取 IFC、未生成组合关系分数。补充逻辑测试覆盖 0°/180°等价、正交轴和“方向不可用但清晰度关系仍可保留”（3 passed）。后续 `group-axis-potential` 包从保留的趋势 Envelope 重放并产生 2,664 个独立关系渠道输出，保留全部 37 个源 Envelope 及原有渠道；不生成组合分数，也不将组对读数作为全局 resultant 的额外投票。重放与当前实现测试记录见 `docs/project/evidence/group-axis-relation-diagnostic-v1.md` 与同目录 `group_axis_potential_ifc` 最新 replay report。

**阶段 2B.6a.11 执行记录（2026-10-30）：**owner 结合现有代码、势包 spec 和两次独立只读审查，冻结首版 `g→k` 契约：`k` 是外部组织视图身份；场轴是该视图的参考朝向，不是世界横纵轴，也不是当前全场 resultant 的改名；外部轴优先，候选内计算使用 leave-one-out；`group_clarity × cos²(delta)` 作为非概率、包内、[0,1] 支持读数。多个 `k` 可同时支持同一 `g`，不跨场归一、不选 winner。当前代码尚无 `g→k` builder，下一项只是在指定 IFC 上实现并可视化该接口；候选生成 recipe 仍由外部提供。

**阶段 2B.6a.11a 执行记录（2026-10-30）：**补齐“没有固定区域的场如何存在”的协议。场身份由 FieldProposal producer 提供；scope 固定为同一分析平面内全部合格家具组，proposal extent 只保留为提议线索。外部参考轴直接使用；由组轴派生时，提议必须提供参考基底，当前组计算支持时对基底做 leave-one-out。支持矩阵按 `(g,k)` 保存，允许重叠、不归一、不选 winner；场 profile 只汇总向量、覆盖和描述性均值，尚不新增弱尾或最终场强度公式。证据：[`2026-10-30-group-axis-potential-field-identity-and-generation-protocol.md`](../specs/2026-10-30-group-axis-potential-field-identity-and-generation-protocol.md)。该项为设计和文档落地，未声称自动 proposal recipe 或 IFC 实现已经完成。

**2026-10-30 owner supersession 续记：**上两条是早先 external-only owner 草案的历史记录，不是用户批准。当前推荐由全部实际可用组轴提供锚定参考，以完整 scope 响应形成可重叠场视图；不再等待外部身份，也不新增 proposal envelope 框架。non-self profile 排除 anchor；只读软视图方向按支持一次加权、包含自身并报告自身份额/anchor_only，不反向更新参考。完整 `E`、pair channels、来源与状态不丢失，此支持不等于最终通用 `M`。source-axis recipe 的用户审阅 .11a 与实现/IFC 子项 .12 全部保持未勾选；37 可用轴的 1,369-cell 规模只是保留来源清点，没有运行新 recipe。

**阶段 2B.6a.13 执行记录（2026-10-31）：**新增 [`group-field-merge-decision-note.md`](../../project/group-field-merge-decision-note.md)，记录基础场保留、自动多尺度 `FieldFamily`、complete-link 候选、小场 residual/persistence 生存和不使用固定 `K`/winner/硬 membership 的决策基线。该记录现为历史并由 .14 frozen spec supersede；未新增代码、未运行 IFC。

**阶段 2B.6a.14/.15 文档交接记录（2026-11-01）：**owner 接受并冻结圆周方向族 spec；implementation plan [`2026-11-01-group-axis-field-hierarchy-implementation.md`](2026-11-01-group-axis-field-hierarchy-implementation.md) 完成 self-check，覆盖四个独立任务、实际接口/路径、Pixi 命令、retained source/plane/manifest、freshness 独立 contract comparison 和 honest uncovered limits。`.14` 与 `.15` 可勾选仅表示设计/计划文档门通过；未运行 hierarchy code、tests、IFC replay、renderer 或 live/UI/edit-counter validation。下一项 `.16.1`，所有 .16 execution steps 未勾选。

**阶段 2B.6a.11a/.12.6 执行记录（2026-10-31）：**指定 IFC 保留来源回放已得到 37×37=1,369 个支持 cell；最终可视化为完整矩阵、同源平面图与同组跨场读数，目录 `outputs/design/group_axis_potential_visual_preview/run_20261031T174219Z/`。用户查看后答复“不错，我理解了，下一步是什么，检查你的设计”；owner 接受当前可重叠参考支持视图范围，完成 .11a/.12/.12.6 状态同步。证据：[回放记录](../../project/evidence/group-axis-source-axis-field-v1.md)、[可视化记录](../../project/evidence/group-axis-source-axis-visual-preview-v1.md)。这不代表现实空间分组、概率校准、归并、浏览器交互或全量测试已通过；不扩大原验证覆盖。下一项为 .14 归并 spec，审阅通过后才做 .15 实现计划，两项保持未勾选。

- [x] **阶段 2B.0a：记录包内内聚与结果保留边界（2026-11-01 用户确认）。**证据包自行拥有所需计算与解释，不要求其他证据包启用，不新增公共测量层；输入继续使用现有 envelope/evaluate 契约。保留纯轴及原始渠道，未来距离条件势、距离包和联合场只追加具名结果，不自动重复计票；数据变化仍正常检查失效、重算。证据：[最小规范](../specs/2026-10-30-evidence-package-minimal-standard.md)、[设计索引](../../project/group-evidence-design-index.md)及同步的架构图/记忆。本项只记录已确认设计；未批准距离量法、尺度、公式或实现。.14/.15 保持未勾选，执行中继续逐项维护本 checklist。

**阶段 2B.6a.16.4 初次 delegated 文档交接记录（2026-11-01，历史）：**已新增 [`group-axis-field-hierarchy-v1.md`](../../project/evidence/group-axis-field-hierarchy-v1.md)，同步 design index、历史 merge note、software architecture、architecture memory、frozen spec 与两个计划。复用当时 52 passed/4 passed 和 v1 证据，未改代码或重跑。acceptance review 当时发现 `JSON.parse` 大整数显示舍入，后续发现 frozen-contract 输出遗漏，`.16.4` 与总体 `.16` 保持未勾选等待修复/owner GO。此历史 pending 由最终接受续记 supersede；早期产物/失败保留。

**阶段 2B.6a.16.4 最终 owner 接受记录（2026-11-01）：**owner 明确最终 GO，独立 replay audit 已返回且无剩余 blocker；授权勾选 `.16.4`、全部 Task 4 子项和总体 `.16`。当前 replay `outputs/design/group_axis_field_hierarchy_ifc/replay_v2/`，preview `outputs/design/group_axis_field_hierarchy_preview/run_20261101T101331Z/`；source SHA-256 `1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`、project `2uGd6yom9GZe5$z7LfbGW0`、plane `ifc-world-plan` 与全量计数不变。package fresh/recompute_required=false；107 retained files 未变、17 artifact/14 input hashes 匹配、完整 indexes；browser rational pairs 用 decimal strings，原 machine integers 不变。independent audit 覆盖 314,167 actual source refs/1,332 residual summaries，retained S/J/topology 等于 v1。

实现已补 no-axis/zero-mass unavailable、canonical modulo endpoint、valid descriptor admission、anchor contribution mass/fraction/positive-contributor anchor_only、profile leaf-cell coverage/status、residual known mass/mean、actual original cell target refs。helper check 8 passed/42.33s；最后 summary/ref 改动后 invariant test 1 passed、7 deselected/22.40s，覆盖 actual DAG/lifespans/J/max/parent monotonicity/P\F residual/mass/n_eff/refs；renderer tests 3 passed/35.72s，含 exact strings/README/optional sample absence。compilation/exact replay/renderer CLI exit 0。旧 52+4 命令保留为当时范围证据，没有在本次文档更新重跑；验证收据为 `C:/Users/tianf/AppData/Local/Temp/hierarchy-preview-acceptance-t7pz7nfv/final-preview-validation.json`。

owner 已亲看最终 report/status/metadata/code/test changes 和三张离线 PNG：H204 的 G10/G12 两 anchors 仍展示全部 37 support rows，无硬成员；H159/H174 为重叠且不可比较的 tops，共享 27 refs，G06 0.227040/0.592176；H174 `[89.9999974008°,90°)` 的 narrow scale lifespan 不代表 robustness。同一 37-group geometry、0..1 color scale、orange anchors 已接受。实际 singleton subset 已测但原全场不是 singleton；missing/invalid/zero/cancellation/ties/其他 planes 仍未观察。浏览器 file-URL policy 阻止 local HTML，无 workaround，browser/live UI 未接受。这是 owner frozen axis-only 接受，不是 user review 或现实 cluster validity；不启动 Frame/geometry/fusion。本次只同步原 8 docs 并检查文档链接/编码/状态，不执行新 code/tests/replay/review/version operations。

## 计划自检

| 自检项 | 结果 | 计划依据 |
| --- | --- | --- |
| 遵守目标对齐文档：模糊、可重叠的归属场；AuthoredGroup 不是 ground truth | 通过 | 固定边界；阶段 3 |
| 不引入概率、默认 `M`、权重、阈值、winner 或跨候选归一化 | 通过 | 固定边界；阶段 2、4 的条件门 |
| 保留空/重复/失效/共享输入与 legacy/canonical 的能力边界 | 通过 | 阶段 1 与固定边界 |
| 区分 proposal、完整作用域 field、profile、下游消费者 | 通过 | 固定边界；阶段 3、4 |
| 无真实场景或量尺映射时分别保留解释性/M 未决，并允许按已审阅结构继续 E | 通过 | 阶段 2、3 的通过与进入条件 |
| 将诊断夹具与生产/现实证据分开，不重复已通过矩阵 | 通过 | 阶段 0、2 |
| 真实盲审、同源泄漏与 Stage A 37-node 成本都有前置条件和停止规则 | 通过 | 阶段 2 |
| checklist 有执行期维护、证据记录、失败阻断和范围变更规则 | 通过 | 文首“执行约束”与 checklist 维护协议 |
| 首个证据包只使用组间几何关系，且不生成强度/归属答案 | 通过 | 固定边界；阶段 1B |
| 证据包通过共享 FieldResultEnvelope 接入，不引入第二套 field kernel 或插件框架 | 通过 | 固定边界；阶段 1B.2—1B.3 |
| 公开证据以家具组为最小单位；单体成员通道仅保留为 audit/suppressed，不参与 active channel 或强度 | 通过（阶段 2B.4） | 本次代码边界、`group-relation-history-audit-v1.md`、聚焦契约测试 |
| 后续证据包逐个讨论后再接入，不能由首包隐式带入 trend/语义/free-space | 通过 | 阶段 1B 通过条件；执行记录 |
| 每个证据包都有最小声明模板，且复用现有 envelope/output/freshness 类型 | 通过（阶段 2B.0） | [`2026-10-30-evidence-package-minimal-standard.md`](../specs/2026-10-30-evidence-package-minimal-standard.md)；架构图与设计索引已同步 |
| 包内必需输出函数经共享结构契约校验；原始渠道/状态/来源完整保留；未审阅量尺不进入跨包融合 | 通过（阶段 2B.6a.4a–4b） | [`evidence-package-output-contract.md`](../specs/2026-10-28-evidence-package-output-contract.md)、35 项相关回归、指定 IFC 两组样本输出验证及 4 张同源 SVG 解析 |
| 组间 axis-relation 诊断覆盖完整 authored-group scope，关系只作查阅地址且不生成配组/总分 | 通过（阶段 2B.6a.7） | [`group-axis-relation-diagnostic-v1`](../../project/evidence/group-axis-relation-diagnostic-v1.md)、`../../outputs/design/group_axis_relation_diagnostic/run_20261029T131057Z/report.json`、666 对、对称矩阵、3 张 SVG |
| **历史记录：**当时只推进势包；`g→k` 支持映射完成审阅和指定 IFC 验证前，几何/Frame/Form+Scale/排列包不启动 | 通过（历史计划门） | 阶段 2B.6a.10–.12；后续 Grid/Frame 状态见 `.6b` |
| source-axis 参考、完整 scope 支持、non-self profile 与只读软视图方向分开；无固定 K/区域/winner，不替代 E/M 或声称真实簇 | 通过（owner 接受当前实现；用户于 2026-10-31 理解并认可所展示结果） | 阶段 2B.6a.11a/.12.6；identity/generation protocol、可视化记录 |
| 逻辑身份与规范化内容指纹分开，edit/undo 复用；source/anchor lineage 复用现有 envelope/output；不造 extent 或重复 clarity/票数 | 通过（保留来源回放与聚焦检查；未覆盖状态仍保留限制） | 阶段 2B.6a.12.1–.12.6；来源、self/non-self、缓存和图面子检查 |
| 基础场不会被大场简单吞并；保留小场、重叠家族、max union、P\F residual 和父场非新 anchor 规则 | 通过（owner frozen spec） | 阶段 2B.6a.14；[`2026-11-01-group-axis-field-hierarchy-design.md`](../specs/2026-11-01-group-axis-field-hierarchy-design.md) |
| 归并层已达到可执行计划门槛 | 通过（.15 plan self-check 是历史文档门；后续 .16.1-.16.3 已有实现证据） | 阶段 2B.6a.15/.16；[`hierarchy evidence`](../../project/evidence/group-axis-field-hierarchy-v1.md) |
| hierarchy execution remains evidence-gated and does not point directly to Frame | 通过（final v2/preview、independent audit 和 owner GO 完成；后续包未启动） | 阶段 2B.6a.16；hierarchy implementation plan .16.4 final acceptance record |
| 阶段 1 严守输入身份与状态语义范围；阶段 1B 只交付几何观察，没有提前实现后续证据或强度 | 通过 | 阶段 1 checklist、221 项回归；阶段 1B 当前源结项记录；用户审阅门及阶段 2–4 待执行项保持未勾选 |
| 阶段 1B–4 新运行只读取推断锁定的真实 IFC，源文件身份在运行前后可核验 | 通过（1B.0 当前源身份已核验；旧历史指纹下产物仍不可复用） | 固定边界；1B.0 manifest；执行记录 |
| 阶段 1B–4 不新建模拟家具/布局/关系/预置读数；现实覆盖缺项如实标未覆盖 | 通过（已提升为全阶段门） | 固定边界；阶段 1B.1、1B.4 与阶段 2–4 来源驱动条目 |
| 阶段 1B–4 每项新空间结果均能定位到同一 IFC 平面图，manifest 覆盖完整结果集 | 通过（已提升为全阶段门） | 固定边界；可视化门；阶段 1B.6 与阶段 2–4 |

**阶段 2B.6a.16.1/.16.2 执行记录（2026-11-01）：**已实现 exact Fraction circular hierarchy helper、namespace-bound additive package mode 与 hierarchy-aware freshness contract。指定 retained source 产生 703 families、30,156 个新增 hierarchy outputs；legacy package 保留 4,112 outputs。focused command `PYTHONPATH='.'; pixi run pytest test/test_group_field_hierarchy.py test/test_group_axis_potential_field.py test/test_group_axis_relation_diagnostic.py test/test_evidence_package_output.py test/test_evidence_package_freshness.py -q` 通过 52 tests。`.16.3` 与 `.16.4` 仍未勾选。

**阶段 2B.6a.16.3 执行记录（2026-11-01）：**新增 retained replay runner 与 hierarchy preview。命令 `$env:PYTHONPATH='.'; pixi run pytest test/test_group_field_hierarchy_ifc.py test/test_group_axis_potential_preview.py -q` 通过 4 tests（134.59s）；指定 runner 输出 `outputs/design/group_axis_field_hierarchy_ifc/replay_v1/`，renderer 输出 `outputs/design/group_axis_field_hierarchy_preview/run_20261101T010221Z/`。核验 pinned IFC SHA-256 `1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`、顶层 project GlobalId `2uGd6yom9GZe5$z7LfbGW0`、analysis plane `ifc-world-plan`、51 项 retained input hashes；原 37 leaves/1,369 cells/4,112 legacy outputs 完整保留，生成 703 families/26,011 family cells/1,332 residual edges/668 exact event pairs，all-target index 34,268 项，freshness `recompute_required=false`。SVG/XML 解析通过，leaf/family 矩阵分别有 1,369/26,011 cells；preview 输入与输出 hash mismatch 均为 0。HTML 检查一度受 Windows 默认 GBK 解码影响，显式 `encoding='utf-8'` 后确认 family selector 与 703 个 family IDs；查看 `representative_2.png` 和 `matrix.png`。本次结果仅有 computed 状态；singleton/two-anchor、missing/invalid axes、zero clarity、direction cancellation、exact event ties 与其他 analysis planes 未覆盖。首次 package status 检查误将 metadata dict 当文件引用，改为只展开 string/list-of-string 后通过；输出体积为 replay 1,495,656,871 bytes、preview 178,597,195 bytes。`.16.4` 与总体 `.16` 保持未勾选。

