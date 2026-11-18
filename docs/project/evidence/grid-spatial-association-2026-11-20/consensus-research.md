# 请以建筑学与空间统计的原始学术文献，帮助收敛一个家具布局—实际结构开间关联证据包的可实施设计。完整任务：1)建筑学上结构轴网/开间与室内家具组布局通常有哪些实际

**Question:** 请以建筑学与空间统计的原始学术文献，帮助收敛一个家具布局—实际结构开间关联证据包的可实施设计。完整任务：1)建筑学上结构轴网/开间与室内家具组布局通常有哪些实际关系（结构/空间/家具尺度层级、模数协调、节律/重复/对齐、使用/通行约束、家具布局的相对自主性）；不要先假设靠轴或居中越好。2)我们以完整家具组为最小不可拆观测单位，最终描述一个空间的整体家具组布局与实际有限开间分布的几何关联，同时保留每组相对开间的位置及组间位移/间隔，区分几何关联与设计者因果意图。调研可以共同处理绝对位置与组间排布的标准方法，优先已有公开算法/代码。3)严格比较：简单开间集中度、组ID×开间ID NMI/AMI、圆相位/多峰节律、空间点/面模式随机化检验、条件生成模型/点过程等，说明每法量的真正含义、零模型/空间约束、多峰、有限/不等宽/斜交开间、大组跨开间、小组自然全落单开间、沿墙与轴线共线等反例。4)我们需要一个位置0–1描述性主值（另有方向维度，不在本研究重做），原始事实与不确定性保留；不可把1-p当关联强度，不可将位置分+距离分任意加权。若没有建筑学通用且有依据的统一度量，请明确，推荐可验收的最小限定方案及不能声称之处。5)列出最相关原始研究、DOI、方法/公式、全文可得性与有用公开实现链接；区分作者结论、综述推断、我们的工程建议。尽可能读取关键全文，不仅依赖摘要。不限制年份或研究类型。中文回答。

# 家具组—结构开间关联：**限定主值与完整证据包**

家具布局—实际结构开间的关联可以形成可实施证据包，但**现有给定文献不足以支持一个建筑学通用、同时完整表达绝对位置与组间排布的0–1统一指标**。建议收敛为：**完整家具组几何档案＋一个明确限定含义的位置主值＋受约束的整体模式检验**，分别回答“在哪里”“呈现什么规律”“是否超出指定基准”，不推断设计者意图。

以下区分三类陈述：**原文结论**、**数学推导**、**工程建议**。全文判断限于提供的可见全文片段；只有摘要的研究不视为已核查全文，DOI与公开实现也不作超出材料的可得性保证。

## 1. 建筑关系与解释边界

**原文结论：结构、空间与家具不是单向决定关系。** 办公平面研究发现，同一种楼板边界对网格式与鱼骨式布局整合度的影响方向相反，说明建筑几何的作用受到布局生成原则调节 [[1.1]](https://consensus.app/papers/shpuza-peponis-the-effect-of-floorplate-shape-upon-office-layout/w:decc6541-bd67-4c86-8295-44b101d09f4e/)。支撑体—填充体论述则将固定建筑支撑与住户家具性填充分开，强调支撑的中性、灵活性与适应性 [[2.1]](https://consensus.app/papers/priemus-supportinfill-revisited-the-increasing-say-of/w:ae5b9c39-7899-448c-83d9-41a66ff9714a/)。

### 尺度与约束

| 关系 | 文献支持的实际含义 | 对本研究的限制 | Citations |
|---|---|---|---|
| 尺度层级 | 建筑模数、室内空间与人体家具尺度相互衔接 | 不等于家具中心必须落轴 | [[3.1]](https://consensus.app/papers/cao-qian-dimensional-hierarchies-in-traditional-chinese/w:41f1c35b-5314-4c3c-8aa0-28539846f35b/) |
| 模数协调 | 工作台、桌具尺寸可以反向参与网格选定 | 不能预设结构先于家具需求 | [[4.1]](https://consensus.app/papers/wang-feng-criteria-and-ranges-a-study-on-modular-selection/w:d4753211-254f-41a4-9597-406661a2d759/) [[4.2]](https://consensus.app/papers/wang-feng-criteria-and-ranges-a-study-on-modular-selection/w:d4753211-254f-41a4-9597-406661a2d759/) |
| 重复与变化 | 网格既组织结构，也容纳空间变化 | 重复、错位、跨间都应允许 | [[5.1]](https://consensus.app/papers/daglio-ginelli-housing-design-furniture-or-fixtures-accommodating/w:3fea1fe3-0242-4a1e-af11-92016b1a48f9/) [[5.2]](https://consensus.app/papers/daglio-ginelli-housing-design-furniture-or-fixtures-accommodating/w:3fea1fe3-0242-4a1e-af11-92016b1a48f9/) |
| 使用与通行 | 家具尺寸、活动距离与交通面积共同约束布局 | 空余地面不等于可行放置域 | [[6.1]](https://consensus.app/papers/bielefeld-basics-office-design/w:7cedcdd2-5cae-45ce-abff-69ceba6c2de9/) [[6.2]](https://consensus.app/papers/bielefeld-basics-office-design/w:7cedcdd2-5cae-45ce-abff-69ceba6c2de9/) |
| 相对自主性 | 固定网格可以结合轻质隔墙和多种内部组织 | 几何关联不是唯一布局解释 | [[7.1]](https://consensus.app/papers/djukanovic-alegre-prefabricated-solutions-for-housing-modular/w:5d95cd99-225f-436a-83d0-dc7a37ed10a3/) [[7.2]](https://consensus.app/papers/djukanovic-alegre-prefabricated-solutions-for-housing-modular/w:5d95cd99-225f-436a-83d0-dc7a37ed10a3/) |

**Figure 1:** 结构 模数 空间 家具 使用 之间的关系

建筑适应性研究将标准化组件与空间可重组性联系起来，但这是适应策略，不是“越靠轴越好”的位置评价规则 [[8.1]](https://consensus.app/papers/askar-bragança-adaptability-of-buildings-a-critical-review-on-the/w:8422643f-b928-4029-9275-4222068e100d/)。FLEX 4.0评估的是建筑适应能力，其加权指标不能直接移植为家具—开间关联度 [[9.1]](https://consensus.app/papers/geraedts-flex-40-a-practical-instrument-to-assess-the/w:142e18e8-83db-4807-bb6f-0d2b134f98e9/)。可变住宅原型也展示了可移动隔断与空间需求变化的关系，而非固定家具位置的最优相位 [[10.1]](https://consensus.app/papers/friedman-life-cycle-homes-for-adaptability-circularity-and/w:91c9f5ca-70a0-42c9-b248-e779dd6ae7db/)。

**综述推断：**靠轴、居中、沿边、隔间重复、跨间组合、与轴网无明显同步，都应当是可报告结果，而不是预先排列的优劣等级。模块化办公室生成研究的直接目标之一是组织交通与工作站配置，同样不能替代结构开间关联的测量 [[11.1]](https://consensus.app/papers/sheijani-momenaei-automating-modular-openplan-office-layouts-with/w:8aece843-b90d-4cd0-a3fa-92a4db6bcd30/)。

**因果边界：**文献已经区分点的位置、对象标记与外部空间协变量之间的多种依赖，忽略其中一条关系会造成错误判断 [[12.1]](https://consensus.app/papers/dvořák-mrkvička-nonparametric-testing-of-the-dependence-structure/w:249d16a1-481e-43e3-8086-c974e44cd01e/)。因此，“家具沿墙，而墙恰好与结构轴共线”至多首先构成共同几何关系；是否存在独立的开间关联，需要进一步控制墙距等变量。

## 2. 不可拆家具组的数据设计

**工程建议：以完整家具组为唯一观测实体，采用“锚点＋原始组几何＋关系图”。** 标记点过程允许对象值标记，为保留形状、功能与尺度提供方法框架，而不要求将组内家具拆成独立样本 [[13.1]](https://consensus.app/papers/eckardt-moradi-marked-spatial-point-processes-current-state-and/w:33e186a2-b5db-4d40-b872-9eaa408ae567/)。HSM的全文实现明确要求桌椅、床与床头柜等紧密空间组合不被拆成不同母题，可作为组级建模的直接先例，但不是家具组划分的通用标准 [[14.1]](https://consensus.app/papers/pun-tam-hsm-hierarchical-scene-motifs-for-multiscale/w:cd06c72a-1dac-4e4f-bd79-f9f00e56f752/)。

建议保存：

D={W,B, (ID_i,x_i,G_i,m_i)\_(i=1)^n, (Δ_ij,g_ij)\_(i\<j)}.

其中，W为实际房间与障碍边界，B={B_j}为有限实际开间；G_i是完整组几何，x_i是预先规定的锚点；Δ_ij=x_j-x_i，g_ij为组边界最短间隔。方向作为固定输入保留，本研究不重新评分。

### 几何档案字段

| 层级 | 必存字段 | 主要用途 | Citations |
|---|---|---|---|
| 房间 | 边界、柱、门窗、固定禁入区 | 定义实际可行域 | [[15.1]](https://consensus.app/papers/rodionov-cvejić-architectant-editable-automatic-furnishing-of/w:223ac3ee-fa0c-47a8-bbb3-43dd644b19bd/) |
| 开间 | 轴线、有限区段、实际宽度、来源置信度 | 避免把计算网格当结构网格 | [[7.3]](https://consensus.app/papers/djukanovic-alegre-prefabricated-solutions-for-housing-modular/w:5d95cd99-225f-436a-83d0-dc7a37ed10a3/) |
| 家具组 | 原始构件集合、联合占地、使用包络、锚点 | 保留不可拆实体与可用性 | [[15.2]](https://consensus.app/papers/rodionov-cvejić-architectant-editable-automatic-furnishing-of/w:223ac3ee-fa0c-47a8-bbb3-43dd644b19bd/) |
| 组—开间 | 开间ID、局部坐标、交叠面积比例 | 保留跨间与相对位置 | [[13.2]](https://consensus.app/papers/eckardt-moradi-marked-spatial-point-processes-current-state-and/w:33e186a2-b5db-4d40-b872-9eaa408ae567/) |
| 组—组 | 位移向量、中心距离、边界间隔 | 保留排布而不只保留位置直方图 | [[16.1]](https://consensus.app/papers/wu-kong-caslayout-cascaded-3d-layout-diffusion-for-indoor/w:c6079643-6825-4ef3-83ba-db037459e1ae/) |

**Figure 2:** 完整 家具组 有限 开间 与关系 数据档案

表中的字段组合是工程设计，并非某篇论文已验证的统一数据规范。尤其应同时保留**实际家具占地**与**组使用包络**，不能未经说明以凸包填满所有内部空隙。

对跨开间关系，建议计算：

a_ij=(|G_i∩ B_j|)/|G_i|.

这只是一个组的派生属性，不将交叠碎片变成新样本。若开间不能完整覆盖分析区域，应显式增加“未归属区”，不要默默重新归一化。

**绝对位置与相互作用可以共同建模。** Gibbs型空间模型可同时纳入空间趋势、点间作用、协变量与标记 [[17.1]](https://consensus.app/papers/baddeley-turner-practical-maximum-pseudolikelihood-for-spatial/w:ee791a96-d183-4c90-932a-3902d3837291/)；残差分析也明确覆盖空间异质性、点间相互作用和协变量依赖 [[18.1]](https://consensus.app/papers/baddeley-turner-residual-analysis-for-spatial-point-processes-with/w:41773eef-74d2-4570-b22c-882d45154758/)。但“可共同建模”不等于“存在无需选择的统一分数”。

## 3. 候选方法的严格比较

### 方法适配性

| 方法 | 真正测量什么 | 关键反例或零模型 | 建议定位 | Citations |
|---|---|---|---|---|
| 开间集中度 | 每组占地被开间边界分割的程度 | 小组天然完整落入单间，大组天然跨间 | 原始描述副值 | [[19.1]](https://consensus.app/papers/lieshout-nonparametric-indices-of-dependence-between/w:3f09a838-5491-40ec-9916-456a5d6d173e/) |
| 组ID×开间ID NMI/AMI | 同一对象集合的两种分类一致性 | 唯一组ID造成单例分类退化 | 排除作主值 | [[20.1]](https://consensus.app/papers/vinh-epps-information-theoretic-measures-for-clusterings/w:902e64f6-ceb3-4aa8-9b1b-ae01a76de7e7/) [[21.1]](https://consensus.app/papers/romano-xuan-adjusting-for-chance-clustering-comparison/w:82b0bcba-fd0d-469b-be31-ee26ac807c1a/) |
| 圆相位／谐波 | 模数内位置重复及多峰节律 | 折叠后丢失开间ID与跳间数量 | 节律诊断 | [[22.1]](https://consensus.app/papers/landler-ruxton-the-hermans–rasson-test-as-a-powerful-alternative/w:aeea6f32-2174-4918-bce2-3492f77a226d/) [[23.1]](https://consensus.app/papers/jammalamadaka-meintanis-on-sobolev-tests-of-uniformity-on-the-circle-with/w:92fa01ff-2808-4362-b769-46ee03c9fd33/) |
| 空间随机化检验 | 相对指定零模型的异常程度 | 约束、边界、交换性决定有效性 | 推断层首选 | [[24.1]](https://consensus.app/papers/mrkvička-dvořák-revisiting-the-random-shift-approach-for-testing/w:cd4de5cb-1772-4182-871a-deebd881072c/) |
| 条件点过程／生成模型 | 条件布局分布及相互作用 | 模型错设、训练偏差、数据不足 | 二阶段扩展 | [[25.1]](https://consensus.app/papers/møller-waagepetersen-modern-statistics-for-spatial-point-processes/w:78f0e88e-8e9c-4406-b0a8-0a4de1f385dc/) [[26.1]](https://consensus.app/papers/para-guerrero-cofs-controllable-furniture-layout-synthesis/w:a779a449-5edc-48b3-b4e1-beae173cca02/) |
| FGW等结构距离 | 两个结构对象的特征与关系差异 | 需要比较对象、代价尺度与权衡 | 布局比较工具 | [[27.1]](https://consensus.app/papers/vayer-chapel-fused-gromovwasserstein-distance-for-structured/w:4d5aed1d-37ab-45bd-8c3e-6b933b8e1f27/) |

**Figure 3:** 候选 方法 的测量对象 假设 反例 与用途

**集中度。** 可定义 C=n⁻¹∑\_imax_j a_ij。数学上，C=1只表示每组完全位于某个单开间；一批随机小组也能达到1，故它既不证明重复节律，也不证明结构关联。跨间大组得分较低，更不能解释为设计较差。

**NMI/AMI。** 若每组只有一个锚点，组ID就是单例分类 U，开间分类为 V，则数学上 H(V|U)=0、I(U;V)=H(V)：它反映的是分类构造，不是几何关联。若改用像素或面积样本，测量对象已变成面积分区，而且普通聚类机会校正不保留空间连续性。原始方法研究强调小样本、多分类下的机会偏差；后续研究进一步指出NMI归一化与列联表信息的偏差 [[20.2]](https://consensus.app/papers/vinh-epps-information-theoretic-measures-for-clusterings/w:902e64f6-ceb3-4aa8-9b1b-ae01a76de7e7/) [[28.1]](https://consensus.app/papers/jerdee-kirkley-normalized-mutual-information-is-a-biased-measure/w:d4218fd4-bbed-41f9-9666-ebf9f0da51cd/)。其他校正方案处理的是聚类选择偏差，不能自动修复空间零模型 [[29.1]](https://consensus.app/papers/amelio-pizzuti-correction-for-closeness-adjusting-normalized/w:93c781b6-cbb2-4a49-972d-b9a667dc77f6/) [[21.2]](https://consensus.app/papers/romano-xuan-adjusting-for-chance-clustering-comparison/w:82b0bcba-fd0d-469b-be31-ee26ac807c1a/)。

**相位与多峰。** 对真实平行轴族，可在各实际区间内定义 u_i=(x_i-a_j)/(a\_(j+1)-a_j)、φ_i=2π u_i，并报告

R_k=|1/n∑\_i e^(ikφ_i)|.

这是位置相位，不是家具朝向。等量双峰可以使 R₁=0，因此不能把低一阶合向量解释为没有规律；原始模拟显示Rayleigh对对跖双峰表现较差，HR更适合单峰／双峰，更多峰仍需要充分样本 [[22.2]](https://consensus.app/papers/landler-ruxton-the-hermans–rasson-test-as-a-powerful-alternative/w:aeea6f32-2174-4918-bce2-3492f77a226d/) [[22.3]](https://consensus.app/papers/landler-ruxton-the-hermans–rasson-test-as-a-powerful-alternative/w:aeea6f32-2174-4918-bce2-3492f77a226d/)。Sobolev及NNTS方法提供多峰替代，但前者仍需选择统计构造，后者存在非正则参数边界，临界值依赖模拟 [[23.2]](https://consensus.app/papers/jammalamadaka-meintanis-on-sobolev-tests-of-uniformity-on-the-circle-with/w:92fa01ff-2808-4362-b769-46ee03c9fd33/) [[30.1]](https://consensus.app/papers/fernándezdurán-gregoriodomínguez-sums-of-independent-circular-random-variables-and/w:e0eb0e97-8127-4d2d-a9e9-2e325622fed5/) [[30.2]](https://consensus.app/papers/fernándezdurán-gregoriodomínguez-sums-of-independent-circular-random-variables-and/w:e0eb0e97-8127-4d2d-a9e9-2e325622fed5/)。

**几何限制。** 不等宽开间的局部归一化表达“比例位置相似”，不是物理间距相同；斜交两轴族应采用局部仿射坐标，距离仍在原平面计算。非平行或拓扑不规则开间不能硬套全局周期；有限末端也不能自动首尾相接。单一径向 K函数并不唯一确定模式，保留位移向量与原始图形仍然必要 [[31.1]](https://consensus.app/papers/gonzález-dvořák-a-nonparametric-test-of-independence-between-the/w:8b5bd08b-3620-4172-b091-ff8c99540c5f/)。

**联合方法。** 一阶核嵌入比较针对的是位置密度差异，不直接覆盖组间作用 [[32.1]](https://consensus.app/papers/rustamov-klosowski-kernel-mean-embedding-based-hypothesis-tests-for/w:ca1a5ad1-8cc3-4975-90d9-7cf30ba0c5ab/)；另一项一阶比较研究也明确将事件位置密度作为对象 [[33.1]](https://consensus.app/papers/fuentes‐santos-gonzález–manteiga-a-nonparametric-test-for-the-comparison-of/w:f318318c-a39f-4508-8a0d-57d605a8a9f7/)。MMD提供分布比较框架，距离统计与核统计之间存在理论对应，但核、尺度和样本单位仍需指定 [[34.1]](https://consensus.app/papers/gretton-borgwardt-a-kernel-method-for-the-twosampleproblem/w:5730d01b-1397-4a43-a7a7-c2372f8e8bf9/) [[35.1]](https://consensus.app/papers/sejdinović-sriperumbudur-equivalence-of-distancebased-and-rkhsbased/w:951a1de3-0a07-4ca6-81f9-8374fe81d397/)。FGW联合特征与关系结构，却不能因此免除位置代价与关系代价的取舍；切片FGW解决的是计算与不变性问题，部分FGW解决的是质量匹配限制，不是建筑意义的自动标定 [[36.1]](https://consensus.app/papers/piening-beinert-a-novel-sliced-fused-gromovwasserstein-distance/w:b29ff3ba-a666-48bf-b2d1-eb4c5983df54/) [[36.2]](https://consensus.app/papers/piening-beinert-a-novel-sliced-fused-gromovwasserstein-distance/w:b29ff3ba-a666-48bf-b2d1-eb4c5983df54/) [[37.1]](https://consensus.app/papers/bai-shuang-fused-partial-gromovwasserstein-for-structured/w:f255e6c5-3364-4b3c-a222-273790399a53/)。

## 4. 推荐的最小限定方案

**工程建议：接受一个位置主值，但明确它不完整编码整体布局。** 最稳妥的首版名称是：

> **给定空间约束下的开间内位置分布偏离度**，而非“结构决定家具的强度”。

### 主值的操作定义

预先固定局部位置分箱 z=1,…,K，允许轴边、中部和其他相位，不偏爱任何位置。每组锚点只贡献一次：

P_z=1/n∑\_i1{z(x_i)=z}, S_pos=1/2∑\_z|P_z-Q_z|∈[0,1].

Q是**预先指定受约束基准**产生的期望位置分布。这里采用总变差距离作为有界分布差异；相关原始研究给出了总变差与Jensen–Shannon散度的关系，但并未验证其家具—开间用途 [[38.1]](https://consensus.app/papers/corander-remes-on-the-jensenshannon-divergence-and-the-variation/w:5e71c6c2-9dfd-4932-bf24-3c87e28370aa/)。

**数学解释：**0表示所选分箱下 P=Q，不表示没有任何几何关联；1表示两者支持完全分离，不表示设计完美。多峰可以得到高值，不要求靠轴或居中。单次布局的小样本经验分布本身存在波动，因此必须同时显示同样本量模拟的主值参考分布，不能把正值自动视为真实效应。

该主值**主动牺牲开间ID与完整组间关系**，由原始档案补回；若要求一个数值本身完整保留这些信息，则首版方案不能满足，应停止宣称统一测量。

### 零模型分工

| 基准 | 固定内容 | 改变内容与回答问题 | 主要限制 | Citations |
|---|---|---|---|---|
| 刚性整体平移 | 全部组形状、方向、组间位移 | 改变整套布局相对轴网的配准 | 可行平移域可能极小 | [[31.2]](https://consensus.app/papers/gonzález-dvořák-a-nonparametric-test-of-independence-between-the/w:8b5bd08b-3620-4172-b091-ff8c99540c5f/) |
| 受约束组级重排 | 组数、组几何、方向、房间障碍 | 改变位置及组间排布 | 必须说明抽样概率与碰撞约束 | [[39.1]](https://consensus.app/papers/friedrich-göbel-sampling-repulsive-gibbs-point-processes-using/w:1ae6172e-b512-4c92-83ee-b3769a80f66c/) |
| 条件模型模拟 | 墙距、功能、形状等条件 | 检查新增开间变量的解释增量 | 共线与错设仍然存在 | [[40.1]](https://consensus.app/papers/dvořák-mrkvička-nonparametric-testing-of-the-covariate/w:5eb4ddfc-d2ab-45ab-b3a3-4316fd734e95/) |

**Figure 4:** 三类 零模型 固定条件 问题 与失效边界

不要将三种基准混成一个分数。整体平移可以保留组间排布，但有限房间中“只接受可行平移”是新的条件基准，并不自动具有精确随机化检验所需的交换性。环面校正可能破坏空间相关结构，方差校正也依赖具体统计量，不能机械移植 [[24.2]](https://consensus.app/papers/mrkvička-dvořák-revisiting-the-random-shift-approach-for-testing/w:cd4de5cb-1772-4182-871a-deebd881072c/) [[31.3]](https://consensus.app/papers/gonzález-dvořák-a-nonparametric-test-of-independence-between-the/w:8b5bd08b-3620-4172-b091-ff8c99540c5f/)。

**墙—轴共线处理：**同时输出未控制与控制墙距的结果，并检查剩余可辨识变化；若两者在可行域内无法分离，结论写“无法区分墙关联与轴网关联”。原始非参数残差方法支持控制干扰协变量，但作者指出残留干扰受平滑带宽影响 [[40.2]](https://consensus.app/papers/dvořák-mrkvička-nonparametric-testing-of-the-covariate/w:5eb4ddfc-d2ab-45ab-b3a3-4316fd734e95/) [[40.3]](https://consensus.app/papers/dvořák-mrkvička-nonparametric-testing-of-the-covariate/w:5eb4ddfc-d2ab-45ab-b3a3-4316fd734e95/)。一阶强度估计本身也有一致性与信息量限制，不能期待一个小房间靠高度灵活平滑解决全部混杂 [[41.1]](https://consensus.app/papers/guan-on-consistent-nonparametric-intensity-estimation/w:de428c4a-77ce-4e03-88c8-67d82e7c9eb1/) [[42.1]](https://consensus.app/papers/giordano-kirichenko-nonparametric-bayesian-intensity-estimation-for/w:77854614-12c1-459f-b1ab-e205862a0757/)。

### 可验收输出

建议交付四个关联文件，而不是一个孤立数值：

1. **几何事实档案**：组ID、原始占地、开间交叠、局部位置、全部组间位移和间隔。
2. **主值说明卡**：S_pos、分箱、Q、适用轴族、样本量及分箱敏感性。
3. **整体检验图**：预注册位置与间隔统计向量，采用同一批组级模拟生成全局包络。
4. **不确定性记录**：轴线定位、家具组边界、分组方案和锚点扰动下的结果范围。

上述为工程交付建议。全局包络方法能够控制跨距离区间的总体错误率，GET还支持一般多维统计向量，因此无需把位置分与距离分加权相加 [[43.1]](https://consensus.app/papers/myllymäki-mrkvička-global-envelope-tests-for-spatial-processes/w:572850bc-2342-4512-bf91-edbbd0f954c1/) [[44.1]](https://consensus.app/papers/myllymäki-mrkvička-get-global-envelopes-in-r/w:3858786c-a9be-4c00-a597-e667765961ac/)。多统计函数也可以共同检验，但仍然输出显著性而非统一关联强度 [[45.1]](https://consensus.app/papers/mrkvička-myllymäki-multiple-monte-carlo-testing-with-applications-in/w:4eae0952-f3ed-451e-9a9a-df978ebf00b9/) [[45.2]](https://consensus.app/papers/mrkvička-myllymäki-multiple-monte-carlo-testing-with-applications-in/w:4eae0952-f3ed-451e-9a9a-df978ebf00b9/)。p值必须结合样本量与实质效应解释，**禁止以 1-p作主值** [[46.1]](https://consensus.app/papers/betensky-the-p-value-requires-context-not-a-threshold/w:a80dbcbc-c10d-485f-ac2c-0a2f14968e4d/)。

验收至少包含随机小组、跨间大组、双峰重复、同相位不同跳间、墙轴共线和几乎无可行重排六种合成案例；这属于工程测试集，不是已有建筑通用阈值。

## 5. 关键原始研究与实现

下表优先列直接决定方案取舍的原始研究。**“有全文片段”不等于已经阅读全文；“摘要”不保证全文开放。**

### 核心证据与可复现入口

| 原始研究 | DOI | 方法与用途 | 全文／实现状态 | Citations |
|---|---|---|---|---|
| Shpuza、Peponis：楼板形状与办公布局 | `10.1068/b32139` | 控制生成原则，比较边界作用 | 有全文片段；代码未核实 | [[1.2]](https://consensus.app/papers/shpuza-peponis-the-effect-of-floorplate-shape-upon-office-layout/w:decc6541-bd67-4c86-8295-44b101d09f4e/) |
| Priemus：Support-Infill Revisited | `10.3929/ethz-a-010578851` | 支撑与家具性填充的自主性 | 摘要；[机构PDF](https://www.researchcollection.ethz.ch/bitstream/handle/20.500.11850/110607/eth-48493-01.pdf)入口 | [[2.2]](https://consensus.app/papers/priemus-supportinfill-revisited-the-increasing-say-of/w:ae5b9c39-7899-448c-83d9-41a66ff9714a/) |
| Vinh等：聚类信息论比较 | `10.5555/1756006.1953024` | NMI归一化及机会校正 | 本次仅摘要；实现未核实 | [[20.3]](https://consensus.app/papers/vinh-epps-information-theoretic-measures-for-clusterings/w:902e64f6-ceb3-4aa8-9b1b-ae01a76de7e7/) |
| Landler等：HR与Rayleigh比较 | `10.1186/s12898-019-0246-8` | 多峰圆均匀性模拟比较 | 开放全文；[补充材料入口](https://doi.org/10.1186/s12898-019-0246-8)含R代码 | [[22.4]](https://consensus.app/papers/landler-ruxton-the-hermans–rasson-test-as-a-powerful-alternative/w:aeea6f32-2174-4918-bce2-3492f77a226d/) |
| Mrkvička等：随机平移再检视 | `10.1016/j.spasta.2020.100430` | 环面、交换性、方差校正 | 本次摘要；实现未核实 | [[24.3]](https://consensus.app/papers/mrkvička-dvořák-revisiting-the-random-shift-approach-for-testing/w:cd4de5cb-1772-4182-871a-deebd881072c/) |
| Dvořák等：点—标记—协变量 | `10.1111/insr.12503` | 区分三类依赖关系 | 本次摘要；实现未核实 | [[12.2]](https://consensus.app/papers/dvořák-mrkvička-nonparametric-testing-of-the-dependence-structure/w:249d16a1-481e-43e3-8086-c974e44cd01e/) |
| Dvořák、Mrkvička：干扰协变量控制 | `10.1080/10618600.2024.2357626` | 残差与偏关联 | 有全文片段；补充材料在线 | [[40.4]](https://consensus.app/papers/dvořák-mrkvička-nonparametric-testing-of-the-covariate/w:5eb4ddfc-d2ab-45ab-b3a3-4316fd734e95/) |
| González等：二阶结构—协变量 | `10.1007/s11222-025-10669-9` | 局部 K/L函数与协变量关联 | 开放全文；[SOIRSTest](https://github.com/jagm03/SOIRSTest) | [[31.4]](https://consensus.app/papers/gonzález-dvořák-a-nonparametric-test-of-independence-between-the/w:8b5bd08b-3620-4172-b091-ff8c99540c5f/) |
| Myllymäki等：全局包络 | `10.1111/rssb.12172` | 多尺度总体检验 | 本次摘要；GET承接实现 | [[43.2]](https://consensus.app/papers/myllymäki-mrkvička-global-envelope-tests-for-spatial-processes/w:572850bc-2342-4512-bf91-edbbd0f954c1/) |
| Myllymäki、Mrkvička：GET | `10.18637/jss.v111.i03` | 多维与函数统计全局包络 | 有全文片段；[CRAN](https://cran.r-project.org/package=GET)、[GitHub](https://github.com/myllym/GET) | [[44.2]](https://consensus.app/papers/myllymäki-mrkvička-get-global-envelopes-in-r/w:3858786c-a9be-4c00-a597-e667765961ac/) |
| Baddeley、Turner：实用最大伪似然 | `10.1017/s000186780004698x` | 条件强度积分的数值近似 | 本次摘要；[spatstat](https://spatstat.org/)为工具入口 | [[17.2]](https://consensus.app/papers/baddeley-turner-practical-maximum-pseudolikelihood-for-spatial/w:ee791a96-d183-4c90-932a-3902d3837291/) |
| Vayer等：FGW | `10.3390/a13090212` | 同时比较特征与关系结构 | 有全文片段；作者实现链接未核实 | [[27.2]](https://consensus.app/papers/vayer-chapel-fused-gromovwasserstein-distance-for-structured/w:4d5aed1d-37ab-45bd-8c3e-6b933b8e1f27/) |

**Figure 5:** 关键 原始研究 DOI 全文状态 与实现 入口

**实施优先级：**先用GET建立多统计向量检验，再实现透明的组级几何随机化；需要拟合时再引入spatstat式点过程。原始残差研究提供了空间趋势与点间作用的模型诊断依据 [[18.2]](https://consensus.app/papers/baddeley-turner-residual-analysis-for-spatial-point-processes-with/w:41773eef-74d2-4570-b22c-882d45154758/) [[18.3]](https://consensus.app/papers/baddeley-turner-residual-analysis-for-spatial-point-processes-with/w:41773eef-74d2-4570-b22c-882d45154758/)。非均匀相互作用研究则提供了强度重加权的基础，不应将房间功能区造成的密度差直接当作家具间吸引 [[47.1]](https://consensus.app/papers/baddeley-møller-non‐-and-semi‐parametric-estimation-of-interaction/w:2abb2089-594b-49be-ac14-ba3f87eb4af1/)。

**条件生成模型暂不作首版零模型。** ATISS支持以房型和平面为条件生成无序对象集，COFS支持固定部分对象属性，DiffuScene支持给定家具集合后的重新布置，说明绝对位置与联合布局可以通过生成分布处理 [[48.1]](https://consensus.app/papers/paschalidou-amlan-atiss-autoregressive-transformers-for-indoor-scene/w:ec08d74e-d1e7-4883-910e-707263d0e384/) [[26.2]](https://consensus.app/papers/para-guerrero-cofs-controllable-furniture-layout-synthesis/w:a779a449-5edc-48b3-b4e1-beae173cca02/) [[49.1]](https://consensus.app/papers/tang-nie-diffuscene-denoising-diffusion-models-for/w:24f728da-413f-455d-bd63-6a75bb97c2fe/)。但这些能力不证明模型正确学习了实际结构开间；生成指标常测类别分布、图像相似性、越界和碰撞，而非本任务关联 [[50.1]](https://consensus.app/papers/hu-arroyo-mixed-diffusion-for-3d-indoor-scene-synthesis/w:732af9ee-5237-4178-a902-64ec2473a162/) [[50.2]](https://consensus.app/papers/hu-arroyo-mixed-diffusion-for-3d-indoor-scene-synthesis/w:732af9ee-5237-4178-a902-64ec2473a162/)。CasLayout还明确承认成对关系没有覆盖高阶组关系，不能将家具级生成模型原样当成完整家具组模型 [[16.2]](https://consensus.app/papers/wu-kong-caslayout-cascaded-3d-layout-diffusion-for-indoor/w:c6079643-6825-4ef3-83ba-db037459e1ae/)。

**资料审查也必须进入证据包。** COFS指出训练布局中仍存在相交、阻挡及朝向错误，模型会继承数据错误 [[26.3]](https://consensus.app/papers/para-guerrero-cofs-controllable-furniture-layout-synthesis/w:a779a449-5edc-48b3-b4e1-beae173cca02/)。FloorplanQA进一步记录了公共家具平面数据的访问、标注与复用限制，真实结构轴网与家具组联合标注尤其不能由现有场景数据自动替代 [[51.1]](https://consensus.app/papers/rodionov-eldesokey-floorplanqa-a-benchmark-for-spatial-reasoning-in/w:40737bc1-870a-4109-963d-87a85038f46a/) [[51.2]](https://consensus.app/papers/rodionov-eldesokey-floorplanqa-a-benchmark-for-spatial-reasoning-in/w:40737bc1-870a-4109-963d-87a85038f46a/)。给定POT条目实际对应软件发布记录，不能当作已经核对的2021年原始方法论文；其摘要只说明发布包变化 [[52.1]](https://consensus.app/papers/flamary-cédric-pot-python-optimal-transport/w:ac468bfa-9e9c-4712-994f-5b23e78fdc5b/)。

**最终建议：**验收“一个含义受限、基准透明的0–1位置偏离主值”，同时强制交付完整组级几何与整体检验。不能声称该主值完整表达全部排布、代表建筑质量，或证明设计者遵循结构轴网的因果意图。
 
_These search results were found and analyzed using Consensus, an AI-powered search engine for research. Try it at https://consensus.app. © 2026 Consensus NLP, Inc. Personal, non-commercial use only; redistribution requires copyright holders’ consent._
 
## References
 
`1.` Shpuza E, Peponis J. The Effect of Floorplate Shape upon Office Layout Integration. *Environment and Planning B Planning and Design.* 2007;35:318-336. doi:10.1068/b32139
 
> [1.1] Third, the paper suggests that the relationship between a floorplate shape and its interior layout is mediated by the generative principle to the generation of the layout. (Discussion)
 
> [1.2] To control for other variables, the effect of floorplate shape is assessed by inserting consistently generated theoretical layouts into theoretical, as well as actual, floorplates. (Abstract)
 
`2.` Priemus H. Support-Infill Revisited: The increasing say of occupants. *Proceedings of the Future of Open Building Conference.* 2015. doi:10.3929/ethz-a-010578851
 
> [2.1] 'Infill' is defined as a product of industry and as a matter of individual decision--making; 'support' is defined as a product of the construction industry and a matter of collective decision--making.I challenge this distinction and amend it: the distinction should be between support, indeed as a product of the building industry and tied to a fixed location, and infill as a piece of home furniture, owned by the occupant.A support could be the property of an owner--occupier, the property of a social or commercial landlord.They rent the support out to tenants who make use of it.Infill is owned by the owner--occupier or by the tenant, and is indeed a product of an industry of home furniture.Beds, cupboards, kitchens equipment and bathroom equipment have moved or are moving from construction to furniture, from the dwelling to the properties of the occupant.This has to go together with an increasing neutrality, flexibility and adaptivity of the support, which is composed of floors, structural walls, facades and roofs.It can go together with differences of finance and life--time between support and infill.As far as governments see reasons to stimulate the supply of housing and/or to make housing affordable, this relates to the land and the support.Infill, like traditional furniture, is a matter of demand and supply on a free market, which includes also the second--hand market.In this paper I shall elaborate this view, which follows the spirit of John Habraken, but is based on different definitions and institutions. (Abstract)
 
> [2.2] In his book 'De dragers en de mensen' (Support and people) John Habraken (1961) launched his idea to make a distinction between support ('drager') and infill ('inbouwpakket'). (Abstract)
 
`3.` Cao Y, Qian D. Dimensional Hierarchies in Traditional Chinese Architecture from Cosmic Order to Human Experience. *Tribelon..* 2025;2:76-87. doi:10.36253/tribelon-3857
 
> [3.1] This paper aims to systematically reveal the hierarchical dimensional control methods from overall planning to interior details and their inherent logic, constructing a "macro-meso-micro" analytical framework through interdisciplinary research methods of architectural history, archaeological discoveries, Literature review, philosophy, and anthropology. (Abstract)
 
`4.` Wang Y, Feng G, Chen F. Criteria and Ranges: A Study on Modular Selection in Grid-Type University Campuses. *Buildings.* 2025;15:3357-3357. doi:10.3390/buildings15183357
 
> [4.1] This modular dimension was derived from the standard sizes and spatial arrangement of desks, drawing tables, and laboratory workbenches, and it represents the minimum modular scale identified in [29] (Figure 7). (Results)
 
> [4.2] The campus features a 72 m × 72 m square grid module derived from a laboratory bench length of 3.6 m. (Results)
 
`5.` Daglio L, Ginelli E, Vignati G. Housing Design: Furniture or Fixtures? Accommodating Change through Technological and Typological Innovation. *Buildings.* 2023;13:1862-1862. doi:10.3390/buildings13071862
 
> [5.1] Arelated idea in the continuous concept of architecture and furniture can be rooted in the application of the grid as a common design ratio to establish relationships, define principles, and generate form [54]. (Body)
 
> [5.2] 'The grid is not only an organizational principle and a tectonic structural device, but also entails a frame that absorbs variation, where multiplicity, heterogeneity, and diversity are resources capable of yielding singularity.' [54] (ibidem, p. 2). (Body)
 
`6.` Bielefeld B. Basics Office Design. *De Gruyter eBooks.* 2018. doi:10.1515/9783035613940
 
> [6.1] The dimensions of the core elements of office workplaces – desk and chair – together with the necessary circulation areas determine the design of office buildings. (Abstract)
 
> [6.2] In addition to the space required for desk and chair, it is necessary to provide the required distances as well as floor area for cupboards, movement, and circulation routes within the office rooms. (Abstract)
 
`7.` Djukanovic M, Alegre A, Bastos FT. Prefabricated Solutions for Housing: Modular Architecture and Flexible Living Spaces. *Buildings.* 2025;15:862-862. doi:10.3390/buildings15060862
 
> [7.1] (a) a construction system combining panel/slab and pillar/beam, offering greater flexibility for different organizational layouts and enhanced f unctional flexibility; (Body)
 
> [7.2] (d) interior compartmentalization of apartments using lightweight walls (e.g., drywall) for interior apartment divisions, enabling customization to meet the specific needs of each family or resident; (Body)
 
> [7.3] Dimension (structural grid): shows the distance between structural elements. (Methods)
 
`8.` Askar R, Bragança L, Gervásio H. Adaptability of Buildings: A Critical Review on the Concept Evolution. *Applied Sciences.* 2021;11:4483-4483. doi:10.3390/app11104483
 
> [8.1] | Commonality | Using the same component sizes and construction details throughout a building; commonality reduces uncertainty | Repetition of the same components and details facilitates replacement, adaptation, and systematic reuse | Physical modification, deconstruction, refurbishment, reconfiguration, repurpose, and/or expansion | General | [2] | | Modularity/Standardization | The standardization of components sizes and interfaces | Facilitates reconfiguration of spaces, reuse and replacement of components | Changeable components; spatial configurability | Common in office cubicles, production of modular rooms | [2] | | Convertibility | Determines the ability of buildings to shift between different uses/functions | Adaptable use of space | Change of use/purpose/function | General | [1,3,30,36,48] | | Versatility | Represents the physical change of space (i.e., spatial layout) | Versatility is a branch of flexibility that is a strategy of adaptability | Change of space and layout | General | [30,36] | (Body)
 
`9.` Geraedts R. FLEX 4.0, A Practical Instrument to Assess the Adaptive Capacity of Buildings. *Energy Procedia.* 2016;96:568-579. doi:10.1016/j.egypro.2016.09.102
 
> [9.1] The last version FLEX 4.0, amongst others based on the support and infill theory of Habraken [1], is described in detail in this paper, including all flexibility key performance indicators, the different default weighting factors, their assessment values and some examples to determine the flexibility class of buildings. (Abstract)
 
`10.` Friedman A. Life Cycle Homes for Adaptability, Circularity, and Sustainability. *Architecture.* 2025;5:22-22. doi:10.3390/architecture5020022
 
> [10.1] The design uses recently introduced technologies in the realm of industrial design (e.g., movable partitions) and prefabrication (e.g., automated production). (Discussion)
 
`11.` Sheijani SS, Momenaei A, Hassanzade H. Automating modular open-plan office layouts with performance-based generative design. *Automation in Construction.* 2024;167:105692-105692. doi:10.1016/j.autcon.2024.105692
 
> [11.1] This paper fills gaps in automated space planning for office buildings, presenting a generative algorithm for robust circulation in multi-story modular geometries. (Abstract)
 
`12.` Dvořák J, Mrkvička T, Mateu J, González JA. Nonparametric Testing of the Dependence Structure Among Points–Marks–Covariates in Spatial Point Patterns. *International Statistical Review.* 2022;90:592-621. doi:10.1111/insr.12503
 
> [12.1] Therefore, we propose to investigate the complete dependence structure in the triangle points–marks–covariates together. (Abstract)
 
> [12.2] We take advantage of the recent development of the nonparametric random shift methods, namely, the new variance correction approach, and propose tests of the null hypothesis of independence between the marks and the covariate and between the points and the covariate. (Abstract)
 
`13.` Eckardt M, Moradi M. Marked Spatial Point Processes: Current State and Extensions to Point Processes on Linear Networks. *Journal of Agricultural Biological and Environmental Statistics.* 2024;29:346-378. doi:10.1007/s13253-024-00605-1
 
> [13.1] In this paper, we first consider marked spatial point processes in\mathbb {R}^2, where marks are either integer-valued, real-valued, or object-valued, and review the state-of-the-art to analyze the spatial structure and type of interaction/correlation between marks. (Abstract)
 
> [13.2] Within the applications of spatial point processes, it is increasingly becoming common that events are labelled by marks, prompting an exploration beyond the spatial distribution of events by incorporating the marks in the undertaken analysis. (Abstract)
 
`14.` Pun HID, Tam HII, Wang AT, Huo X, Chang AX, Savva M. HSM: Hierarchical Scene Motifs for Multi-Scale Indoor Scene Generation. *International Conference on 3D Vision (3DV).* 2026. doi:10.1109/3dv69130.2026.00131
 
> [14.1] 1. One or multiple large objects according to the room type, you should minimize the number of large objects in each motif ↪ → 2. A clear description of the spatial relationships between the large objects, including the relative positions and orientations and specific alignment details (e.g. flush with the wall) ↪ → ↪ → ↪ → 3. Total footprint dimensions [width, height, depth] of the arrangement ↪ → 4. Required clearance space in meters Motif guidelines: -Only reference the large objects provided in the list -Only group multiple large objects into a single motif if explicitly mentioned in the description ↪ → - Group large objects that have tight spatial relationships into a single motif, rugs are always a single motif ↪ → - Never split spatially related large objects into separate motifs (e.g. table and chairs, bed and nightstands) ↪ → -Each large object can only be used once in each motif Respond with JSON with the following format: ``` json { "arrangements": [ { "rationale": "concise explanation of arrangement functionality", ↪ → "id": "unique arrangement identifier (be specific (Methods)
 
`15.` Rodionov F, Cvejić A, Birsak M, Femiani JC, Wonka P. Architect-Ant: Editable Automatic Furnishing of Architectural Floor Plans. *arXiv (Cornell University).* 2026;abs/2606.10953. doi:10.48550/arxiv.2606.10953
 
> [15.1] Collision, containment, clearance, door obstruction, reachability, wall affinity, and pairwise object relations can be evaluated directly over structured geometry and labels. (Introduction)
 
> [15.2] A layout must place objects of appropriate type, size, and position inside a room boundary while keeping them accessible, visible, and usable. (Introduction)
 
`16.` Wu Y, Kong Y, Zhao M, Quan W, Yan D, Liu Y. CasLayout: Cascaded 3D Layout Diffusion for Indoor Scene Synthesis with Implicit Relation Modeling. *ACM Transactions on Graphics.* 2026;45:1-16. doi:10.1145/3811347
 
> [16.1] As illustrated in Fig. 3, the spatial relations are categorized into direction, distance, alignment, and symmetry between furniture items, as well as distance relations between furniture and architectural elements. (Methods)
 
> [16.2] In addition, our relational modeling currently focuses on pairwise interactions and does not capture higher-order or group relations commonly used in professional design workflows. (Conclusion)
 
`17.` Baddeley AJ, Turner R. Practical maximum pseudolikelihood for spatial point patterns. *Advances in Applied Probability.* 1998;30:273-273. doi:10.1017/s000186780004698x
 
> [17.1] Using this approach a wide variety of spatial point process models of Gibbs type can be fitted rapidly, incorporating spatial trends, interaction between points, dependence on spatial covariates, and mark information. (Abstract)
 
> [17.2] Approximation of this integral by a finite sum in a special way yields an approximate pseudolikelihood which is formally equivalent to the (weighted) likelihood of a loglinear model with Poisson responses. (Abstract)
 
`18.` Baddeley AJ, Turner R, Møller J, Hazelton ML. Residual Analysis for Spatial Point Processes (with Discussion). *Journal of the Royal Statistical Society Series B (Statistical Methodology).* 2005;67:617-666. doi:10.1111/j.1467-9868.2005.00519.x
 
> [18.1] The residuals apply to any point process model that has a conditional intensity; the model may exhibit spatial heterogeneity, interpoint interaction and dependence on spatial covariates. (Abstract)
 
> [18.2] A plot of smoothed residuals against spatial location, or against a spatial covariate, is effective in diagnosing spatial trend or co-variate effects. (Abstract)
 
> [18.3] Q–Q-plots of the residuals are effective in diagnosing interpoint interaction. (Abstract)
 
`19.` Van Lieshout MNM. Nonparametric indices of dependence between components for inhomogeneous multivariate random measures and marked sets. *Scandinavian Journal of Statistics.* 2018;45:985-1015. doi:10.1111/sjos.12331
 
> [19.1] We propose new summary statistics to quantify the association between the components in coverage‐reweighted moment stationary multivariate random sets and measures. (Abstract)
 
`20.` Vinh NX, Epps J, Bailey J. Information Theoretic Measures for Clusterings Comparison: Variants, Properties, Normalization and Correction for Chance. *Minerva Access (University of Melbourne).* 2010;11:2837-2854. doi:10.5555/1756006.1953024
 
> [20.1] We then highlight to the clustering community the importance of correcting information theoretic measures for chance, especially when the data size is small compared to the number of clusters present therein. (Abstract)
 
> [20.2] Of the available information theoretic based measures, we advocate the normalized information distance (NID) as a general measure of choice, for it possesses concurrently several important properties, such as being both a metric and a normalized measure, admitting an exact analytical adjusted-for-chance form, and using the nominal [0,1] range better than other normalized variants. (Abstract)
 
> [20.3] In this paper, we perform an organized study of information theoretic measures for clustering comparison, including several existing popular measures in the literature, as well as some newly proposed ones. (Abstract)
 
`21.` Romano S, Xuan VN, Bailey J, Verspoor KM. Adjusting for Chance Clustering Comparison Measures. *arXiv (Cornell University).* 2015;17:4635-4666. doi:10.48550/arxiv.1512.01286
 
> [21.1] Adjusted for chance measures are widely used to compare partitions/clusterings of the same data set. (Abstract)
 
> [21.2] This allows us to propose adjustments of generalized IT measures, which reduce to well known adjusted clustering comparison measures as special cases. (Abstract)
 
`22.` Landler L, Ruxton GD, Malkemper EP. The Hermans–Rasson test as a powerful alternative to the Rayleigh test for circular statistics in biology. *BMC Ecology.* 2019;19:30-30. doi:10.1186/s12898-019-0246-8
 
> [22.1] However, this test is known to be less reliable when the deviation from uniformity is multi-modal, specifically its power to reject the null hypothesis when the deviation from uniform - ity involves more than one mode can be concerningly low even for substantial sample sizes [1, 17]. (Introduction)
 
> [22.2] In a multimodal situation with a combination of two identical von Mises distributions placed symmetrically opposite each other on the circle, the Rayleigh test per - formed poorly, while all the other tests performed well (Fig. 3a). (Results)
 
> [22.3] Essentially, our results demonstrate that detect - ing departures from uniformity is very challenging in this case even at large sample size (n = 60), with only the Pycke test showing useful levels of power and then only for the trimodal case when the constituent distributions are very concentrated (Fig. 5a). (Results)
 
> [22.4] BMC Ecol (2019) 19:30 definitions of each test, and in the additional information we encode each of these definitions within R functions for data in radians as well as in degrees (see Additional file 2). (Methods)
 
`23.` Jammalamadaka RS, Meintanis SG, Verdebout T. On Sobolev tests of uniformity on the circle with an extension to the sphere. *Bernoulli.* 2020;26:2226-2252. doi:10.3150/19-bej1191
 
> [23.1] The new tests detect particularly well multimodal alternatives such as mixtures of von Mises distributions. (Abstract)
 
> [23.2] Our tests are motivated by the shape of locally and asymptotically maximin tests of uniformity against generalized von Mises distributions. (Abstract)
 
`24.` Mrkvička T, Dvořák J, González JA, Mateu J. Revisiting the random shift approach for testing in spatial statistics. *Spatial Statistics.* 2020;42:100430-100430. doi:10.1016/j.spasta.2020.100430
 
> [24.1] This indeed causes that the assumption of exchangability, which is essential for the Monte Carlo test to be exact, is not fulfilled. (Abstract)
 
> [24.2] However, this method has a problem of liberality caused by breaking the marginal spatial correlation structure due to the toroidal correction. (Abstract)
 
> [24.3] We present a number of permutation strategies and show that the random shift with the variance correction brings a suitable improvement compared to the torus correction in the random field case. (Abstract)
 
`25.` Møller J, Waagepetersen RP. Modern Statistics for Spatial Point Processes*. *Scandinavian Journal of Statistics.* 2007;34:643-684. doi:10.1111/j.1467-9469.2007.00569.x
 
> [25.1] In particular, we consider Poisson, Gibbs and Cox process models, diagnostic tools and model checking, Markov chain Monte Carlo algorithms, computational methods for likelihood‐based inference, and quick non‐likelihood approaches to inference. (Abstract)
 
`26.` Para WR, Guerrero P, Mitra NJ, Wonka P. COFS: COntrollable Furniture layout Synthesis. *ACM SIGGRAPH Conference (SIGGRAPH).* 2023. doi:10.1145/3588432.3591561
 
> [26.1] Thus, any errors in the ground-truth data itself would also show up in the sampled layouts. (Body)
 
> [26.2] For example, COFS allows specifying only the scale and type of objects that should be placed in the scene and the generator chooses their positions and orientations; or the position that should be occupied by objects can be specified and the generator chooses their type, scale, orientation, etc. (Abstract)
 
> [26.3] We mention a fewnightstands intersecting their nearest beds, nightstands obstructing wardrobes, chairs intersecting their closest tables, and chairs that face in the wrong directions. (Body)
 
`27.` Vayer T, Chapel L, Flamary R, Tavenard R, Courty N. Fused Gromov-Wasserstein Distance for Structured Objects. *Algorithms.* 2020;13:212-212. doi:10.3390/a13090212
 
> [27.1] In this paper, we study the Fused Gromov-Wasserstein distance that extends the Wasserstein and Gromov–Wasserstein distances in order to encode simultaneously both the feature and structure information. (Abstract)
 
> [27.2] We provide the mathematical framework for this distance in the continuous setting, prove its metric and interpolation properties, and provide a concentration result for the convergence of finite samples. (Abstract)
 
`28.` Jerdee M, Kirkley A, Newman MEJ. Normalized mutual information is a biased measure for classification and community detection. *Nature Communications.* 2025;16:11268-11268. doi:10.1038/s41467-025-66150-8
 
> [28.1] In this paper, we argue that results returned by the normalized mutual information are biased for two reasons: first, because they ignore the information content of the contingency table and, second, because their symmetric normalization introduces spurious dependence on algorithm output. (Abstract)
 
`29.` Amelio A, Pizzuti C. Correction for Closeness: Adjusting Normalized Mutual Information Measure for Clustering Comparison. *Computational Intelligence.* 2016;33:579-601. doi:10.1111/coin.12100
 
> [29.1] Recently, however, the need of adjustment for information theory‐based measures has been argued because of the so‐called selection bias problem, that is, they show the tendency in choosing clustering solutions with more communities. (Abstract)
 
`30.` Fernández-Durán JJ, Gregorio-Domínguez MM. Sums of Independent Circular Random Variables and Maximum Likelihood Circular Uniformity Tests Based on Nonnegative Trigonometric Sums Distributions. *AppliedMath.* 2024;4:495-516. doi:10.3390/appliedmath4020026
 
> [30.1] The circular uniform distribution is a member of the NNTS family, but in the NNTS parameter space, it corresponds to a point on the boundary of the parameter space, implying that the regularity conditions are not satisfied when the parameters are estimated by using the maximum likelihood method. (Abstract)
 
> [30.2] Given the nonregularity condition, the critical values of the proposed NNTS circular uniformity tests were obtained via simulation and interpolated for any sample size by the fitting of regression models. (Abstract)
 
`31.` González JA, Dvořák J, Mrkvička T, Mateu J. A nonparametric test of independence between the second-order structure of point patterns and covariates. *Statistics and Computing.* 2025;35. doi:10.1007/s11222-025-10669-9
 
> [31.1] It is important to note that different point process models may have the same K -function and that the K -function is invariant under independent thinning of the point process (Baddeley et al. 2000). (Methods)
 
> [31.2] It involves randomly translating one of the spatial pro- cesses while keeping the other fixed, preserving the marginal distributions and generating a test statistic distribution under the null hypothesis. (Methods)
 
> [31.3] Note that this factor does not necessarily work for every type of test statistic. (Methods)
 
> [31.4] The code for reproducing the procedures employed in this paper is available at https://github.com/jagm03/SOIRSTest. (Discussion)
 
`32.` Rustamov RM, Klosowski JT. Kernel mean embedding based hypothesis tests for comparing spatial point patterns. *Spatial Statistics.* 2020;38:100459-100459. doi:10.1016/j.spasta.2020.100459
 
> [32.1] This paper introduces an approach for detecting differences in the first-order structures of spatial point patterns. (Abstract)
 
`33.` Fuentes‐Santos I, González–Manteiga W, Mateu J. A nonparametric test for the comparison of first-order structures of spatial point processes. *Spatial Statistics.* 2017;22:240-260. doi:10.1016/j.spasta.2017.02.007
 
> [33.1] This work proposes testing the similarity between two spatial point patterns through the comparison of their densities of event locations. (Abstract)
 
`34.` Gretton A, Borgwardt KM, Rasch MJ, Schölkopf B, Smola AJ. A Kernel Method for the Two-Sample-Problem. *The MIT Press eBooks.* 2007;abs/0805.2368:513-520. doi:10.7551/mitpress/7503.003.0069
 
> [34.1] Our test statistic is the largest difference in expectations over functions in the unit ball of a reproducing kernel Hilbert space (RKHS). (Abstract)
 
`35.` Sejdinović D, Sriperumbudur BK, Gretton A, Fukumizu K. Equivalence of distance-based and RKHS-based statistics in hypothesis testing. *The Annals of Statistics.* 2013;41:2263-2291. doi:10.1214/13-aos1140
 
> [35.1] We provide a unifying framework linking two classes of statistics used in two-sample and independence testing: on the one hand, the energy distances and distance covariances from the statistics literature; on the other, maximum mean discrepancies (MMD), that is, distances between embeddings of distributions to reproducing kernel Hilbert spaces (RKHS), as established in machine learning. (Abstract)
 
`36.` Piening M, Beinert R. A Novel Sliced Fused Gromov-Wasserstein Distance. *2159-5399.* 2025;abs/2508.02364. doi:10.48550/arxiv.2508.02364
 
> [36.1] Their computation is, however, challenging since both distances are based on non-convex, quadratic optimal transport (OT) problems. (Abstract)
 
> [36.2] We show that our new distance actually defines a pseudo-metric for structured spaces that bounds FGW from below and study its interpolation properties between sliced Wasserstein and GW. (Abstract)
 
`37.` Bai Y, Shuang W, Huy T, Du H, Wang J, Kolouri S. Fused Partial Gromov-Wasserstein for Structured Objects. *arXiv (Cornell University).* 2025;abs/2502.09934. doi:10.48550/arxiv.2502.09934
 
> [37.1] In this work, we relax this mass constraint and propose the Fused Partial Gromov-Wasserstein (FPGW) framework, which extends FGW to accommodate unbalanced data. (Abstract)
 
`38.` Corander J, Remes U, Koski T. On the Jensen-Shannon divergence and the variation distance for categorical probability distributions. *Kybernetika.* 2022;57:879-907. doi:10.14736/kyb-2021-6-0879
 
> [38.1] Upper and lower bounds for the Jensen–Shannon divergence are then found in terms of the squared (total) variation distance. (Abstract)
 
`39.` Friedrich T, Göbel A, Katzmann M, Krejca MS, Pappik M. Sampling repulsive Gibbs point processes using random graphs. *Combinatorics Probability Computing.* 2024;34:63-89. doi:10.1017/s0963548324000282
 
> [39.1] We study computational aspects of repulsive Gibbs point processes, which are probabilistic models of interacting particles in a finite-volume region of space. (Abstract)
 
`40.` Dvořák J, Mrkvička T. Nonparametric Testing of the Covariate Significance for Spatial Point Patterns under the Presence of Nuisance Covariates. *Journal of Computational and Graphical Statistics.* 2024;33:1434-1445. doi:10.1080/10618600.2024.2357626
 
> [40.1] We also define a correlation coefficient between a point process and a covariate and a partial correlation coefficient quantifying the dependence between a point process and a covariate of interest while removing the influence of nuisance covariates. (Abstract)
 
> [40.2] When several possibly correlated covariates are available, one might be interested in assessing the strength of dependence between the point process X and the covariate of interest Cm + 1 after removing the possible influence of the remaining (nuisance) covariates C 1, . . . , Cm , in the spirit of the partial correlation coefficient. (Methods)
 
> [40.3] However, in our pilot experiments with a single nuisance covariate C 1, we observed that the influence of C 1 was usually not completely removed from X during the construction of the smoothed residual field ˜ s ( u ) , in the sense that the empirical Kendall's correlation coefficient of { ( ˜ s ( yj ) , C 1 ( yj )) , j = 1, . . . , n } was nonzero. (Methods)
 
> [40.4] The proposed methods rely on Monte Carlo testing and take advantage of the newly introduced concepts: the covariate-weighted residual measure and nonparametric residuals. (Abstract)
 
`41.` Guan Y. On Consistent Nonparametric Intensity Estimation for Inhomogeneous Spatial Point Processes. *Journal of the American Statistical Association.* 2008;103:1238-1247. doi:10.1198/016214508000000526
 
> [41.1] But the resulting estimator often is inconsistent, because the number of events in a fixed set is of order 1 for spatial point processes. (Abstract)
 
`42.` Giordano M, Kirichenko A, Rousseau J. Nonparametric Bayesian intensity estimation for covariate-driven inhomogeneous point processes. *Bernoulli.* 2026;32:1020-1044. doi:10.3150/25-bej1890
 
> [42.1] It is shown how the presence of covariates allows to borrow information from far away locations in the observation window, enabling consistent inference in the growing domain asymptotics. (Abstract)
 
`43.` Myllymäki M, Mrkvička T, Grabarnik P, Seijo H, Hahn U. Global Envelope Tests for Spatial Processes. *Journal of the Royal Statistical Society Series B (Statistical Methodology).* 2016;79:381-404. doi:10.1111/rssb.12172
 
> [43.1] However, the type I error probability α is conventionally controlled for a fixed distance r only, whereas the functions are inspected on an interval of distances I. (Abstract)
 
> [43.2] In this study, we propose two approaches related to Barnard's Monte Carlo test for building global envelope tests on I: ordering the empirical and simulated functions on the basis of their r-wise ranks among each other, and the construction of envelopes for a deviation test. (Abstract)
 
`44.` Myllymäki M, Mrkvička T. GET: Global Envelopes in R. *Journal of Statistical Software.* 2024;111. doi:10.18637/jss.v111.i03
 
> [44.1] Global means that the probability is controlled simultaneously for all the $d$ elements of the vectors. (Abstract)
 
> [44.2] A development version of the package is available via the repository https://github.com/myllym/GET . (Introduction)
 
`45.` Mrkvička T, Myllymäki M, Hahn U. Multiple Monte Carlo testing, with applications in spatial point processes. *Statistics and Computing.* 2016;27:1239-1255. doi:10.1007/s11222-016-9683-9
 
> [45.1] Three different situations are recognized: (1) a few univariate Monte Carlo tests, (2) a Monte Carlo test with a function as the test statistic, (3) several Monte Carlo tests with functions as test statistics. (Abstract)
 
> [45.2] The rank test has correct (global) type I error in each case and it is accompanied with a p-value and with a graphical interpretation which determines subtests and distances of the used test function(s) which lead to the rejection at the prescribed significance level of the test. (Abstract)
 
`46.` Betensky RA. The p -Value Requires Context, Not a Threshold. *The American Statistician.* 2019;73:115-117. doi:10.1080/00031305.2018.1529624
 
> [46.1] Abstract It is widely recognized by statisticians, though not as widely by other researchers, that the p-value cannot be interpreted in isolation, but rather must be considered in the context of certain features of the design and substantive application, such as sample size and meaningful effect size. (Abstract)
 
`47.` Baddeley AJ, Møller J, Waagepetersen RP. Non‐ and semi‐parametric estimation of interaction in inhomogeneous point patterns. *Statistica Neerlandica.* 2000;54:329-350. doi:10.1111/1467-9574.00144
 
> [47.1] We develop methods for analysing the ‘interaction’ or dependence between points in a spatial point pattern, when the pattern is spatially inhomogeneous. (Abstract)
 
`48.` Paschalidou D, Amlan K, Shugrina M, Kreis K, Geiger A, Fidler S. ATISS: Autoregressive Transformers for Indoor Scene Synthesis. *arXiv (Cornell University).* 2021;34. doi:10.48550/arxiv.2110.03675
 
> [48.1] In this paper, we present ATISS, a novel autoregressive transformer architecture for creating diverse and plausible synthetic indoor environments, given only the room type and its floor plan. (Abstract)
 
`49.` Tang J, Nie Y, Markhasin L, Dai A, Thies J, Nießner M. DiffuScene: Denoising Diffusion Models for Generative Indoor Scene Synthesis. *IEEE Computer Society Conference on Computer Vision and Pattern Recognition/Proceedings - IEEE Computer Society Conference on Computer Vision and Pattern Recognition/Proceedings.* 2024;abs/2303.14207:20507-20518. doi:10.1109/cvpr52733.2024.01938
 
> [49.1] Given a collection of objects as inputs, we predict their locations and orientations to obtain object placements. (Results)
 
`50.` Hu S, Arroyo DM, Debats SR, Manhardt F, Carlone L, Tombari F. Mixed Diffusion for 3D Indoor Scene Synthesis. *IEEE Winter Conference on Applications of Computer Vision.* 2026. doi:10.1109/wacv61042.2026.00129
 
> [50.1] We randomly select 1000 floor plans from the test set as input and evaluate all models using common metrics from prior works [32, 46, 49]: KL divergence of object label distributions (KL × 0 . 01 ), Fréchet inception distance (FID), Kernel inception distance (KID × 0 . 001 ), and classification accuracy (CA%) following the implementation by ATISS. (Methods)
 
> [50.2] We also compute additional metrics, averaged over all scenes to further evaluate object placement, including the number of generated objects (Obj), percentage of out-of-boundary objects (OOB %), and bounding box intersection over union (IoU %). (Methods)
 
`51.` Rodionov F, Eldesokey A, Birsak M, Femiani JC, Ghanem B, Wonka P. FloorplanQA: A Benchmark for Spatial Reasoning in LLMs using Structured Representations. *arXiv (Cornell University).* 2025. doi:10.48550/arxiv.2507.07644
 
> [51.1] In practice, we were unable to find a dataset that meets these requirements, as several prominent datasets, such as SUNCG (Song et al., 2016) and HouseExpo (Li et al., 2019), are not accessible due to unresolved copyright claims. (Methods)
 
> [51.2] Datasets like CubiCasa5K (Kalervo et al., 2019) and Rent3D (Liu et al., 2015) offer fixed architectural plans from real environments but lack furnishing annotations. (Methods)
 
`52.` Flamary R, Cédric V, Courty N, et al. POT Python Optimal Transport. *Journal of Machine Learning Research, 2021.* 2025;22:78:1-78:8. doi:10.5281/zenodo.17161062
 
> [52.1] This release is identical to 0.9.7 but will allow the upload of a source distribution to PyPI and release on conda-forge (that requires a source distribution). (Abstract)
