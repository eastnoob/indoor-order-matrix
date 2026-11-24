# 家具组 Form + Scale：输出与数值合同 v2

## 用户纠正：型号、名义组合与摆放实例（2026-11-25）

本次授权修正代码中的展示口径。`furniture_group` 仍指来源中的摆放组实例，
不是家具类别；其显示索引 Gxx 与源 ID 不参与类型判定。成员同样保留实例身份。
Txx 只根据同一保存来源的非空 `type_ref` 建立名义型号目录；Cxx 只根据完整
型号数量多重集建立名义组合目录。目录代码是展示索引，不替换公开 target 或原 ID。
缺少型号时不得把来源名称、空值或几何差值当作确认类型／组合的证据。

名义组合相同与完整型号／有效规格构成相同分别呈现。缺失 `variant_ref` 的
同型号实例仍可列入同一名义组合，但不能据此覆盖已发布的 `unknown` 或免算几何。
DF／cF 的连续读数、成员 H/L/W 和 B/A 保持原值／状态；它们不产生离散家具类别。
所有图页必须明确 T 型号／C 名义组合／G 摆放实例，并区分身份色、结论色和数值量尺。

计算口径修复：完整非空型号数量多重集不同，已足够证明构成 `different`，
不能因有效规格缺失退回 `unknown`。成员数不同的既有证据仍优先；名义型号多重集相同
但规格不明仍为 `unknown`；只有完整型号／有效规格多重集相同才能判 `same`。
本判断更新 package output function、observation schema 与 composition scale 至 v3，
使旧 raw 缓存失效；形态算法、采样器和几何量尺不变。保存源重放必须证明旧／新 DF、
cF、H/L/W、B/A 及其逐量状态完全一致，并记录构成结论的实际变更。

## 用户纠正：只采样既有替身（2026-11-24）

本节覆盖下文历史版本中以 Body 为输入的要求。形态采样只使用原成员已有的
IFC `Analysis`／MassPatch 替身，不采样 Body，不在替身缺失时回退 Body。
本次量的对象是**所保存替身表示下的形态差异**；不要求先证明它与精细本体等价。

按所有保留的正面积源三角面作面积均匀采样，沿用每个源部件内的精确零面积与精确重复三角面
记账。其余重叠面、内部面参与采样，固定策略为
`source-surfaces-retain-overlap/v1`。这不是体块并集的外皮，也不是占用体积。
体块拆法／重叠不同，即使外包轮廓相同，也可能改变点质量、中心、RMS 和 cF／DF；
不能声称影响很小。实际抽查替身 `Closed=None`、表面索引分离，索引连通片数
不能充当封闭体块数。本次不增加三维布尔或封闭体重建。

H／L／W 同样改用完整所选 Analysis 的全部被引用顶点测量，独立于 K／seed，
明确称为**替身范围**，不混用本体尺寸。保留原家具组／成员身份、型号事实、
等成员质量、全部 n×m 行、竖直轴旋转、点级指派、组级运输和五类输出。

当前接口改名为 `MemberGeometry`、`sample_member_surface`、
`form_scale_scene_inputs(..., geometry_qualification=...)`，不保留会掩盖来源的
Body 命名别名。资格除已有完整性／世界坐标／frame／mesh／representation／
method／version／error／source 字段外，显式声明 `representation_identifier=Analysis`、
`consumer=group_form_scale`、`substitute_kind=MassPatch`、
`analysis_role=analysis_geometry_substitute`、`original_member_id`、
`substitute_object_id` 和上述 `overlap_policy`。中立场景通过独立替身 owner 的
`OM_AnalysisRepresentation.OM_SourceGlobalId` 绑定原成员，不借用 `trend` 的用途资格。
缺失或不合格替身保留原成员槽位并说明不可用，不回退 Body。

算法／sampler／尺寸量尺与方法／output／schema／parameter 版本更新，表示来源、
重叠和尺寸策略进入 method／source lineage 与缓存身份。旧 Body 产物和验收保留为
历史。更正后的验收包括来源选择、一次变换、原身份、重叠策略、缓存失效测试，
以及指定 IFC 新目录下的两组运行和独立核对。当前更正已通过 122 项专门测试、独立 SPEC／QUALITY，
所选五成员全部源数组及 640 采样点亦通过独立核对；详见
[新来源验收](../../project/evidence/group-form-scale-proxy-independent-acceptance.md)。
这些验收不证明重叠影响很小或完成参数／全场建筑学标定。

日期：2026-11-24（Europe/Berlin）。状态：**输出、数学定义、量尺、逐量状态及必填配方责任已定稿；后续授权的第一版代码和真实两组运行见[实施证据](../../project/evidence/group-form-scale-implementation-v1.md)。参数标定和全场建筑学验收仍未完成。**本合同优先于[研究笔记](../../project/group-form-scale-context-research-note.md)中的早期候选；笔记 §1.8 保留旧 DS\|F 审查，§1.9 保留语义推导。合同审查、代码验收与现实适用性分别记录。

## 1. 建筑学语义与范围

本包表达：**不同原组的家具形式呈现重复、重复中的变化，还是形式差异；具体家具的高度、水平长短范围相差多少；这些关系发生在哪些组之间。**例如“椅的形态接近，但 B 的椅更高”，也可以是“这两件家具形态不同，但高度相近”。只有相关具名量都支持时，才作这种文字解释。

**形式不重复也是本包要保留的结果。**重复关系看形式的延续及其变化；不重复关系看形式的差异程度，并同时看尺度是延续还是形成反差，最后保留它们的空间参照。两者使用同一份 cF／DF、具名尺寸／倍比和位置引用，没有先判“重复”才允许比较的门槛。

| 形式与尺寸的读法 | 可以表达的关系 |
| --- | --- |
| 形态接近，具名尺寸也接近 | 形式与尺度的延续／重复 |
| 形态接近，某些尺寸不同 | 重复形式中的尺度变化，例如同形椅一高一低 |
| 形态不同，某些尺寸接近 | 不同形式共享尺度联系，例如两件不同形态家具的高度接近；高度相近不代表所有尺寸相近 |
| 形态不同，某些尺寸也不同 | 形式与尺度的差异；差异明显时可作形式／尺度对比的描述 |

此表是解释方式，不是新增四分类器或阈值。按用户明确约束，本设计不人为设置“接近／明显”的判别线，输出连续数值和依据，不自动盖上“重复／不重复／强对比”的标签。整组 DF 较大仍可能有部分成员形态重复，须结合成员对照，不能给整组一刀切地贴“不重复”标签。“对比”描述已观察的差异及空间关系，不推定作者有意设计对比；不重复也不自动等于杂乱、失序或功能不互补。当前算法量化整体几何差异，**不能仅凭 cF／DF 自动解释差异来自靠背、扶手或腿部**；这类结构归因需要另有对应证据。

形态接近不代表设计更好，也不直接说明共同归属、用途相同或功能互补。单件形态消除平移、绕建筑竖直方向的转向和整体等比大小，保留立体比例与结构；相对摆位属于另一问题。原家具组始终是最小公开分析单元；成员行仅是原组／组对的嵌套解释。

论文支持与项目选择分开记录：

| 文献（沿用研究笔记来源号） | 对设计有何依据 | 不据此声称什么 |
| --- | --- | --- |
| S7 Nan et al. (2011), *Conjoining Gestalt Rules for Abstraction of Architectural Drawings* | 建筑线图中分别考察形状、大小和近接等组织线索；因此本包保留形式关系及独立空间参照 | 不直接给出家具评价指标、唯一成员对应或本项目权重 |
| S8 Nasar & Stamps (2009), *Infill McMansions: Style and the psychophysics of size* | 相对周边的大小、具名高度／宽度值得分别看；因此保留具体参照和方向尺寸 | 住宅立面结果不标定家具，不证明表面 RMS 是通用建筑尺度 |
| S9 Beder et al. (2024), *Influence of Complexity and Gestalt Principles on Aesthetic Preferences for Building Façades: An Eye Tracking Study* | 评价与刺激和任务条件有关；因此几何描述不直接改名为审美质量 | 不把“越相似越好”作为普适结论 |
| S14 Rubner, Tomasi & Guibas (2000), *The Earth Mover's Distance as a Metric for Image Retrieval*；S15 Fan, Su & Guibas (2017), *A Point Set Generation Network for 3D Object Reconstruction from a Single Image* | 分别提供运输比较及点集欧氏指派的数学基础 | 原组单元、成员均分、RMS 归一化、竖直约束和尺寸对照均是本项目选择 |

完整作者、出处、链接及实际阅读范围见[研究笔记 §3](../../project/group-form-scale-context-research-note.md#3-可检索研究及迁移界限)。不得把项目推论写成论文规定。

## 2. 身份、方向与五个输出

以下名称是冻结的设计合同；第一版已由 `features/group_form_scale_evidence_package.py` 提供可调用接口，实际验收范围见实施证据：

- `package_id=group_form_scale`；`output_function=describe_group_form_scale`；`output_function_version=2`。
- 内部 observation 语义版本 `group-form-scale-observations/v2`；主算法 `analysis-source-surface-member-emd/v2`；尺寸方法 `analysis-substitute-up-min-area-extents/v2`。
- 外层沿用实际共享 schema `evidence-package-output/v1`，不新增框架或修改 `room_analysis_model`。

原组自述 target 为 `kind=furniture_group`，id/identity 沿用原组。组对 target 为 `kind=furniture_group_pair`。同一来源命名空间内，以原组 ID 的既有字符串排序固定 A、B，A 在前；pair id/identity 沿用 `json.dumps(sorted((group_a,group_b)),ensure_ascii=False,separators=(",",":"))`。来源命名空间／版本进入包输入身份，不能跨来源混认同名组。

所有成员行同时保留 `group_a/group_b/member_a/member_b` 及各自源引用，按组内稳定成员 ID 排序。倍比统一 **B/A**；反向查阅交换原值、转置 cF 矩阵并取倒数，不独立重算出另一个正反结果。公开组对只发布一次。

| 稳定渠道名 | target | 输出内容 | observation 量尺身份 |
| --- | --- | --- | --- |
| `group_description` | 原组 | 完整成员及件数、型号／有效变体事实、逐成员替身 H/L/W 与状态；可选 RMS s 诊断 | `group-form-scale.group-description/v2`（结构化描述） |
| `composition_comparison` | 原组对 | 两侧完整型号数量表、n:m、`same/different/unknown` 构成结论及依据、各量计算／复用路径 | `group-form-scale.composition-comparison/v2`（类别事实） |
| `group_member_form_difference` | 原组对 | 完整组 DF、cF 表引用、成员质量、覆盖、数值诊断及运输解释 | `group-form-scale.member-form-emd/v2`（DF 标量） |
| `member_form_scale_relations` | 原组对 | 原成员笛卡尔积 n×m 的具名关系：cF、两端 H/L/W、rH/rL/rW，各量独立状态／来源 | `group-form-scale.member-form-scale-relations/v2`（结构化描述） |
| `spatial_context` | 原组对 | 前述关系引用、原组位置／坐标来源引用，并列既有欧氏距离；合格时另列自由空间路径距离及各自来源／状态 | `group-form-scale.spatial-context/v2`（上下文引用） |

渠道 1、2、4、5 为结构化量，不给整个表假造一个共同数轴；嵌套量按 §4 单独声明 scale。渠道 3 的 `observation` 是 DF 或 null，覆盖／诊断／运输解释放在既有 provenance，不把 null 包装成有效标量。

对显式声明的 scope，默认覆盖全部不同原组的无序组对；若输入限定一份 pair 清单，完整保留该清单及其选择来源，不由形态阈值、最优 T、距离圈或展示筛选删除结果。每个请求组对内部必须保留全部 n×m 成员关系（含缺项占位）。相同有效变体可以压缩展示，仍能还原每个成员 ID、原数量和质量。

前四类不依赖距离，第五类只引用现有合格结果，不重新测距或生成新近接支持。空间引用缺失时前四类仍可用。无相关位置／距离来源时，不声称可见、近邻或相对周边偏大。不增加邻域加权均值、总分、membership 或赢家。

**2026-11-24 场目标及无阈值约束：**用户指出证据包的目的是场，并明确不人为设置任何阈值。[研究笔记 §10](../../project/group-form-scale-context-research-note.md#10-按场目标重写的设计提案2026-11-24)提出以真实原组为参照、以全部原组为定义域的结构化场，保留连续形态差异、完整具名尺寸关系和原始欧氏米数；此前 ℓ／距离衰减核提案撤回，不选择邻域半径、最近 K、相似判线或距离权重。数值容差只用于计算有效性，不转为建筑学分类。场结构及发布合同仍待审阅，未定义标量支持；本合同五个 raw 渠道、形态／尺度算法和版本保持。semantic raw 来源／成员／平面准入及实际距离接入也尚未实施。

**2026-11-24 输出／缓存设计补充（尚未实施）：**对照现行证据包最小规范、输出合同、生命周期及模型侧缓存设计后，[研究笔记 §10.6](../../project/group-form-scale-context-research-note.md#106-正式输出及证据包缓存落点规范核对2026-11-24)建议新增核心 raw `reference_field`（暂名）：target 为真实参照原组 k，observation 保存 field_id／scope／完整 cells[g]／逐量状态及来源；原五渠道完整保留。它不是必须启用 processed 才可用的后处理。新增字段语义和 semantic-output／CacheStore 存储绑定须在实施前冻结本包新版本；当前五渠道版本及普通 raw receipt 的实际能力不变，不能把旧缓存当成已包含新场。

## 3. 唯一主算法

### 3.1 分类控制计算路径

先认可靠组原型／完整型号规格多重集，再复用合格成员事实，最后对仍需补充的几何计算。构成 `same` 必须有完整且不冲突的构成依据；完整依据证明不同才记 `different`，资料不足记 `unknown`。宽泛 `IfcFurniture`、chair/table 标签或相同 Name 不证明几何相同。

同型号只可短路名义身份。免算某个几何量还须证明该量依赖的实际表示、实例变换／有效变体及配方等价，并引用合格结果；各量分别复用。不测量、也没有合格结果时记 `not_evaluated`，不能仅凭标签给 cF/DF=0 或倍比=1。未知分类不扣分，也不阻止合格几何。完整组运输中共同型号成员仍保留原质量，不能删掉后改变分母。

### 3.2 几何依据与坐标

输入显式提供共同坐标框架、变换链、单位／可换算性和建筑单位竖直向量 up；不暗用 world-Z。归一化形态需要同件内部一致的长度比例；米制原值另外需要可信 SI 换算。未知单位时可保留合格无量纲形态，米制尺寸及倍比按其实际资格判定。

形态依据为完整、显式选择的 Analysis 替身源表面，包括声明的部件和已应用的实例变换。表面不必构成闭合体积，但须具有有限正面积，所有必需部件均可追溯；不静默丢坏面／缺部件。精确零面积与重复三角面处理和几何误差显式记录。既有 trend 用途不自动成为本包用途；本包自己绑定原成员与替身。重叠／内部源面保留，数值不冒充并集外皮。

实际计算用 Analysis 替身源表面派生的有界三维点集；替身范围用完整 Analysis 几何，二者共享来源但测量方法不同。同有效几何和配方复用同一份采样表示，或其已声明等价变换，不独立重采样后又承诺严格自比零。来源、有效变体、采样和算法变化进入实际受影响结果身份。

### 3.3 单件归一化与形态差异 cF

每件按声明的表面积均匀采样法取得相同 K 个点，K 为必填整数且 K≥2；不按网格顶点密度加权。对每件：

`c = mean(p_k)`；`s = sqrt(mean(||p_k-c||²))`；`x_k=(p_k-c)/s`。

s 必须有限且严格正。只作整体等比归一化，不能独立拉伸 XYZ。样本 x 的均值为 0，RMS 为 1。c、s 是采样表示的中心／展开诊断，不是体积中心、人体尺度或真实尺寸的替代品。

精确目标为：

`cF(i,j) = min_{θ∈[0,2π), σ∈S_K} (1/K) Σ_k ||x_i,k − R_up(θ)x_j,σ(k)||`。

点级成本为**平均欧氏距离**，不使用平方距离或未经除 K 的总和。R_up 为绕显式 up 的 proper rotation；不允许翻倒、镜像或非刚性变形。σ 是采样点指派，不是实体家具对应。

v1 数值姿态使用均匀网格 `Q_M={2πk/M | k=0,…,M−1}`，M 为必填正整数；角单位为 rad。Q 含 0 且对取负封闭，固定点集的正反比较复用同一成本。点级求解为无正则的最小代价指派；求解器及版本、容差、停止规则必填，不把熵正则运输默认为同一算法。

连续姿态目标与网格近似须分开披露。仅对固定单位 RMS 点集、点级精确求解，网格目标 cF_Q 满足 `0≤cF_Q−cF≤2 sin(π/(2M))`：最近网格角误差≤π/M，旋转点的平均位移受单位 RMS 约束。该界不包含 替身源面表达、表面采样和求解器误差，也不标定人眼相似度。有限 M 不保证任意实际水平转角下数值完全不变。

### 3.4 原组形态差异 DF

A、B 的原完整成员数为 n、m，必须均为正。全部成员分别占 1/n、1/m；给全部 cF 构造非负运输 T：

`DF = min_T Σ_ij T_ij cF(i,j)`；`Σ_j T_ij=1/n`；`Σ_i T_ij=1/m`。

组级求解为无正则的平衡最小代价运输，禁止部分质量匹配；方法／容差／停止规则必填。T 总质量为 1，可分摊到多个成员，是形式构成的数值解释，不是家具替换概率或唯一身份配对。可保留一个有求解器来源的最优计划用于回放，但不得宣称其唯一；未验证唯一性就记 `uniqueness=not_assessed`。T 多解不使 DF 标量自动 ambiguous。

精确定义对称：cF(i,j)=cF(j,i)，DF(A,B)=DF(B,A)。数值层复用／转置成本矩阵，不独立正反随机计算。归一化表示完全相同且可零转角指派时 cF=0；相同完整分布可使 DF=0。分别独立采样的同形替身 不保证恰好零。

任一必需成员形态不可用时，完整 DF=null；保留全部覆盖事实和可用成员行，不发布删项重归一化的“partial DF”。空组没有本定义的 DF。预算耗尽也不能把非最优 incumbent 冒充已完成目标；已算估计／界只留诊断和原因。DF_Q 的纯姿态离散误差上界同为 `2 sin(π/(2M))`，数值求解误差另列。

### 3.5 替身 H/L/W 范围与具名倍比

**从完整所选 Analysis 替身测范围，不从 K 个采样点估计。**对源面全部被引用的替身顶点 v（或声明误差下的完整几何极值）：

`H=max_v(v·up)−min_v(v·up)`。

沿 up 投影到水平面，求投影凸包的最小面积包围矩形；排序边长记 L≥W。它们叫“水平长边范围／短边范围”，不冒称产品前后／左右轴、净占地或体积。水平坐标基仅是表示，不得决定物理长短边。H/L/W 受已声明替身几何／源面精度限制，但不随 K 或 seed 改变。

最小面积矩形有多个同优解时逐量判定：若排序边长相同，L/W 可 computed，轴不唯一另记；若某个边长有不同同优值，该量 ambiguous，value=null，并保留成对候选 (L,W)／范围及同优判定依据，不能任意挑一个赢家。两者保持联合候选，不能把互不对应的端点拼成新矩形。H、s、cF 不因此失效。退化线／点投影有明确的长短范围时可保留 L≥0、W=0。

数值实现必须提供同优面积判定及边长分辨精度；只有能在声明精度下确认共同数值时才 computed，并保留误差／候选范围，否则 ambiguous。容差不能被隐藏成形态阈值或家具配对规则。

每个原成员对无条件保留：

`{member_a,member_b,cF,H_A,L_A,W_A,H_B,L_B,W_B,rH,rL,rW}`，其中 `rD=D_B/D_A`。

每项具名尺寸两端均唯一、有限、严格正且单位可换算，才输出有限正倍比。r=1 等大，r>1 是 B 的该范围更大，r<1 更小；交换端点取倒数。测得的零范围保留为有效原值，该倍比 not_available，不输出 0、Infinity 或 NaN。倍比溢出也不发布非有限 JSON；保留原值及数值失败原因。

关系表不经 Form 最优 T、形态阈值或型号对应筛选。不同形态也能比较高度／水平范围，但不能据此称“同一形式缩放”。不输出严格条件 DS|F、不再解第二个尺度 LP，也不以独立形态／尺寸边际或一个均值代替这张表。

## 4. 量尺与逐量状态

| 量 | scale_id | 单位／域 | 端点、增大方向与实际声明 |
| --- | --- | --- | --- |
| n、m、型号数量 | `group-form-scale.member-count/v1` | 件数；非负整数；参与 DF 的组须非空 | 0 表示确实无成员，不替缺失数量；无固定上界，value_range=None |
| cF、DF | `group-form-scale.member-form-emd/v2` | dimensionless；精确范围 [0,√2] | 0 为归一化有限表示／分布不可区分；增大为形态差异增大；√2 是普遍理论上界，不是建筑“最不同”。value_range=(0,sqrt(2))，附这两个端点含义 |
| H | `group-form-scale.analysis-substitute-height/v2` | m；有限非负 | 越大表示沿 up 的高度范围更大，0 可为有效几何范围；无固定上界，value_range=None |
| L、W | `group-form-scale.analysis-substitute-horizontal-extents/v2` | m；有限非负，唯一时 L≥W | 越大表示对应水平长／短范围更大；无固定上界，value_range=None |
| rH、rL、rW | `group-form-scale.directed-dimension-ratio/v1` | dimensionless；有限正，理论域 (0,∞) | 1 等大；方向固定 B/A；无有限上界，value_range=None，不向边界字段写 Infinity |
| 可选 RMS s | `group-form-scale.analysis-source-sample-rms-spread/v2` | SI 可知时为 m；形态合格需 s>0 | 表面样本展开诊断；无固定上界，value_range=None |
| 成员质量、T | `group-form-scale.form-transport-mass/v1` | dimensionless；每项 [0,1] | 0 无运输质量，1 全质量；不是置信度或 support |
| 外部距离／位置 | 沿用实际源量尺及版本 | 沿用源单位／测量参照／状态 | 不重新归一化，不伪装为本包新测值 |

范围证明：零均值、单位 RMS 的两个点分布独立耦合时，`E||X−RY||²=2`；Jensen 给平均欧氏距离≤√2。最优指派不劣于全部排列的平均，水平姿态最小化不增界；组运输总质量 1，故 cF、DF≤√2。该界适用于精确的固定点集计算，不是实测误差结论。超界或未达数值准则不能静默夹值；估计和残差留诊断，未合格标量为 null 并解释。

嵌套每个 cF、两端每个 H/L/W、每个倍比分别采用 `{value,status,reason,scale_id,source_refs}`；来源和量尺可通过同 observation 内显式键引用避免重复。非 computed 必须有原因；共享外层类型不会代替本包验证嵌套数值。某项缺失不能抹掉整行其他合格量。

| 状态 | 本包使用规则 |
| --- | --- |
| computed | 该项按声明配方完成且数值／来源资格通过；可来自本次计算或合格复用，另记 route |
| partial | 结构化渠道保留了部分可用量与全部缺项；完整 DF 此时仍为 null。求解未完成也可保留诊断，但不能给出假装最终的标量 |
| not_evaluated | 按声明路径未触发／未执行，或缺必填执行配方；仅标签短路而未测几何属此类 |
| not_available | 需要的源量、可信单位、几何／距离结果缺失，或该倍比要求的正值条件不成立 |
| invalid | 输入违反已声明资格（非有限数、坏变换、退化 s、空组求 DF 等），或数值结果违反合同；保留具体原因 |
| ambiguous | 现有证据存在影响该量的多种有效解释，例如同优矩形给不同 L/W；不暗选赢家 |
| outside | 仅用于显式适用域声明排除的请求；不同类型／不同件数不属于 outside |

结构化渠道先保留所有子项状态；全项合格才 computed，有可用项但未全则 partial。无可用项且原因同类时沿用该类状态，混合原因用 partial 并逐项解释。通用渠道状态不得覆盖嵌套原因。freshness 与这些状态分开；外部 stale/unavailable 的当前有效读取为 not_available，同时保留历史状态用于审计。

## 5. 必填执行配方与可复算性

冻结的是参数化算法及填写责任，**不是编造未标定的 K、M 或误差常数**。执行者必须提交下表全部适用实际值及来源；无默认的必填项缺失时不得开始相应数值计算。采样器／求解器 backend 可由实现选择，但必须满足上述唯一数学目标并声明版本，不能借 backend 切换算法语义。

| 配方项 | 类型、单位与合法值 | 必填／默认与来源 |
| --- | --- | --- |
| 坐标／up／变换／单位绑定 | 有版本的 request_context；up 有限、单位长，变换及单位资格可追溯 | 必填，无隐藏 world-Z／米制默认；实际 adapter／分析上下文引用 |
| Analysis 替身与有效变体资格、三角化精度 | request_context；表示／部件清单、完整性、变换、方法版本、实际误差 | 必填，无默认；实际源及几何 producer |
| K | integer，dimensionless，K≥2 | 必填，无默认；调用方显式配方 |
| 采样／复算说明 | request_context；非空 sampler ID/version、表面积均匀规则、点集身份／指纹和复算依据 | 必填，无默认；实际 sampler。随机法 seed 必填；确定性法明确 seed 不适用，不伪造 seed |
| M | integer，dimensionless，M≥1；Q_M 的角值单位 rad | 必填，无默认；调用方显式配方，记录纯角离散界 |
| 点级指派与组级运输求解说明 | request_context；各 backend ID/version、有限非负容差、约束残差准则、合法正预算／停止规则 | 必填，无默认；实际 solver，记录完成量、停止原因及可用误差界，未知误差明确未知 |
| 最小矩形同优面积精度 | 有限非负 dimensionless 相对面积容差；退化投影规则由尺寸方法版本约束 | 必填，无默认；实际几何精度依据，不能用未声明世界方向解决多解 |
| 边长分辨精度 | 有限非负实数，m；同时保留替身几何精度 | 必填，无默认；实际测量／数值配方。精度不足以确认共同数值时 ambiguous |
| scope／pair 清单及上下文选择 | request_context；原始 ID 全集／请求清单、选择来源及引用的距离口／版本 | 必填；距离无来源时显式未提供，不推导邻域默认 |

这些参数对调用方可见（exposed=true），实际影响的相关参数标 `RECOMPUTE_REQUIRED`；固定方法名称属于算法版本，配方中的 ID/version 也是可复算身份。使用现有 ParameterSpec／参数快照机制，单位沿用现有 `m/rad/dimensionless/request_context`；不新建参数框架。必填值／来源及其 fingerprint 随结果保存。

身份至少包括实际 source revision／fingerprint、原组成员、Analysis 替身／实例有效变体及重叠策略、坐标／up、相关 SI 换算、算法／schema／函数版本及有效参数快照。derived_from 必须指向真正使用的 source envelope/channel；跨包使用真实 package/output/target/channel 与 freshness，不拿文献、Name 或占位引用代替几何血缘。实现时几何 producer 负责提供实际中立来源事实，算法不塞入 builder。

内禀 cF、DF、尺寸和倍比只依赖相应 A/B 的事实及相关配方。K／采样影响形态及 s，不应改变完整替身范围；测量精度影响尺寸及倍比。改变无关远组、距离显示或距离 scope 不改变这对自身读数；作用于发布范围／空间上下文的身份应按现有契约单独投影，不伪装成形态变化。复用仍使用现有 cache/freshness，不新增缓存框架。

raw 保留源事实、派生描述及真实状态／血缘；中心化和 RMS 归一化属于形态算法本身。processed 默认关闭。本合同不选择通用 0–1 映射、阈值、support、邻域权重或融合；五种读法共享来源，不因渠道多而增加独立证据票。

## 6. 解析自检与验收边界

下表核对公式与语义，不是生成的场景数值或 IFC 实验。

| 反例／条件 | 合同结果 |
| --- | --- |
| 三椅对一圆桌 | n:m=3:1；三项质量各 1/3，DF=(cF_1+cF_2+cF_3)/3；保留三条尺寸对照，不把椅子拼成桌 |
| 三把同形同规格椅对一把同形同规格椅 | 合格相同表示可使 DF=0、各倍比=1；数量仍 3:1，不能说组相同 |
| 小椅＋大桌，对大椅＋小桌 | 椅—椅、桌—桌等全部行保留身份与相反尺寸变化；不被两个边际相同或均值抵消 |
| 同一表示等比放大 α>0 | 归一化形态相同；完整替身范围乘 α、相应 B/A=α；独立采样／离散姿态误差另披露 |
| 同样家具摆紧或摆散 | 本合同成员形态／尺寸不变，空间引用按实际变化；不偷换成整组组合外形 |
| 型号未知、几何合格 | 几何照算；构成身份未知不变成惩罚分 |
| 缺一成员几何、其尺寸仍可测 | 完整 DF=null；保留全部成员及可用尺寸／其他 cF，不改分母 |
| 最小矩形轴多解／尺寸多解 | 前者若排序边长相同不使尺寸失效；后者只使受影响 L/W 与倍比 ambiguous |
| 一项高度／水平范围为 0 或单位未知 | 合格原值独立保留；相关倍比不伪造有限正值，其他量不受牵连 |

自检覆盖：[公共最小规范](2026-10-30-evidence-package-minimal-standard.md)的目标／渠道／版本、量尺端点、显式坐标、必填配方、逐量缺失、全质量分母和来源／失效责任；核对实际 `EvidenceOutputScale`、`EvidenceOutputChannel`、参数单位及原组对地址规则。既有文档与本合同同步。

2026-11-24 定稿读回：`form_scale_identity_review` 对输出地址／方向、逐量状态及参数／来源责任给出 PASS，确认先前三项 blocker 关闭；`form_scale_transport_grill` 对 cF／DF 范围、均匀角网格误差界、Body 尺寸／多解和数值状态给出 PASS。两者只读，无新增实验；该结论是本设计合同审查，不覆盖代码实现或 IFC 验收。

设计定稿时，Body／变体资格、有限采样区分力、实际误差与预算、求解精度、指定 IFC 的可解释性及首次／复用开销尚待实施验证；本文解析检查不代替这些验收。当时仅改文档。后续明确授权后的代码、独立数值／来源检查、真实两组图面和单次开销统一记入实施证据；有限采样保真、参数标定与全场建筑学解释仍开放。未修改 IFC 或模型导出；排列 `.6d` 与 Grid final position 保持暂停，D 不变。
