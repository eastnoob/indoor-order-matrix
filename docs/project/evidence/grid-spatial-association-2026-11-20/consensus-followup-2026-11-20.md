# 请以建筑学与空间统计的原始学术文献，帮助收敛一个家具布局—实际结构开间关联证据包的可实施设计。完整任务：1)建筑学上结构轴网/开间与室内家具组布局通常有哪些实际

**Question:** 在原研究基础上做一次针对最终工程收口的追问：1) 对“有限结构开间—完整家具组”的空间级描述，采用每个开间的源定义参考点/轴线局部参考，还是开间几何质心，哪一种更符合建筑学表达，哪些情况下会把家具在开间内的居中/偏置混入“开间关联”？2) 是否存在公开文献支持把绝对注册关系与组间距离结构放进同一个距离/结构畸变描述中（例如固定耦合的Gromov-Wasserstein/energy distance思想），请严格区分作者原方法与我们的工程推断。3) 若没有公认统一指标，请给出最小诚实的冻结条件和应发布的raw/processed字段。不要重复整篇综述，只回答这三个收口问题，并保留引用标记。

# 工程收口：**源参照优先，联合畸变须限定**

对“有限结构开间—完整家具组”，建议**以源定义轴线及局部参考系为主，几何质心为辅助字段；联合描述有数学依据，但没有经这些文献确立的建筑学通用统一指标**。以下分别回答参照、联合方法和冻结交付，不把工程选择冒充作者结论。

## 1. 开间参照的选择

**原文依据：建筑定位首先依赖参考框架，而非区域质心。** 模数协调研究以参考平面构成框架，通过构件自身的对齐线／面对其定位；其示范明确采用结构构件的轴向布置，但没有规定家具必须沿轴或居中 [[1.1]](https://consensus.app/papers/singh-sawhney-modular-coordination-and-bim-development-of-rule/w:6b0eecff-08a4-454e-99d7-6537e0632f51/) [[1.2]](https://consensus.app/papers/singh-sawhney-modular-coordination-and-bim-development-of-rule/w:6b0eecff-08a4-454e-99d7-6537e0632f51/)。历史建筑研究进一步说明，轴线可能对应柱头而非柱脚，且轴线交点不一定实际有柱，因此“实测构件中心”“重建轴线”“开间几何中心”不能混为一谈 [[2.1]](https://consensus.app/papers/wang-wu-generating-the-regular-axis-from-irregular-column/w:44a63b1d-6afa-460e-9541-06737c2aac1f/) [[2.2]](https://consensus.app/papers/wang-wu-generating-the-regular-axis-from-irregular-column/w:44a63b1d-6afa-460e-9541-06737c2aac1f/)。

**工程判断：源定义局部参考更符合本任务的建筑语义，但不是任何指定参考点都天然正确。** 每个开间应保存原始轴线ID、参考点来源及局部基底；“源定义”指图纸、模型或测绘规则能够追溯，而不是事后选择一个使结果更好的原点。对重建轴网，应同时保留实测几何与重建结果，不能把拟合理想网格当作无误差事实。

**参照选择与测量含义**

| 选择 | 实际回答的问题 | 容易混入的假设 |
|---|---|---|
| 源轴线＋局部坐标 | 家具组在实际结构区间中的什么位置 | 仅记录坐标不设优劣，惩罚离原点距离则偏爱该原点 |
| 开间几何质心 | 家具组离该区域面积中心多远 | 将“开间关联”改写为“居中程度” |
| 局部位置＋开间ID | 位于哪一间、间内如何偏置 | 若丢弃开间ID，就只剩模数内相位 |

**Figure 1:** 开间 参考方式 测量含义 与 潜在 居中 假设

此表是**工程语义分析，不是文献中的既有评价规范**。建筑布局研究确实显示，平面形状的作用受到布局生成原则调节；同一建筑几何不能脱离组织规则解释为单一布局优劣 [[3.1]](https://consensus.app/papers/shpuza-peponis-the-effect-of-floorplate-shape-upon-office-layout/w:decc6541-bd67-4c86-8295-44b101d09f4e/)。

具体而言，混淆发生在**评分映射**，不只是选点：

- 把家具锚点到开间质心的距离直接转为高低分，测到的是居中吻合。
- 改用轴线交点后仍奖励“距离越小”，只是将居中偏好换成靠轴交点偏好。
- 对被房间边界裁切的开间重新求质心，质心变化会混入房间裁切效应，而不只是结构变化。

这些是定义带来的数学后果。相反，保存
q_ij=E_j⁻¹(x_i-o_j)
只是记录组锚点相对开间原点 o_j 与基底 E_j 的位置，**并未规定 q=0 最好**。斜交坐标用于定位，物理距离仍应在原始欧氏坐标中计算；不等宽开间同时发布米制坐标和比例坐标，不能混称同一种尺度。

最后，开间质心可以作为**明确命名的辅助诊断**。不规则开间、跨间大组和多组共享一间尤其不宜强制“一组—一个质心”对应；完整组几何与其各开间交叠关系必须继续保留。

## 2. 联合距离的文献边界

**有公开方法支持共同处理特征与关系结构，但“固定耦合联合畸变”不是原作者已经验证的家具—开间指标。** FGW明确将共同特征空间中的差异与内部成对距离的差异放入一个最优传输框架，并通过同一个耦合联合处理二者 [[4.1]](https://consensus.app/papers/vayer-chapel-fused-gromovwasserstein-distance-for-structured/w:4d5aed1d-37ab-45bd-8c3e-6b933b8e1f27/) [[4.2]](https://consensus.app/papers/vayer-chapel-fused-gromovwasserstein-distance-for-structured/w:4d5aed1d-37ab-45bd-8c3e-6b933b8e1f27/)。

为避免符号掩盖选择，可用常见平方损失形式说明其思想：

\[
\min_{\pi\in\Pi(a,b)}
(1-\alpha)\underbrace{\sum_{ij}\|x_i-r_j\|^2\pi_{ij}}_{\text{共同坐标中的注册差异}}
+\alpha\underbrace{\sum_{ikjl}
\big(d_X(i,k)-d_R(j,l)\big)^2\pi_{ij}\pi_{kl}}_{\text{内部距离结构畸变}} .
\]

**作者原方法：**优化耦合 π，以参数协调特征与结构；原文明确将该参数定义为权衡项，而不是由建筑学推导出的常数 [[4.3]](https://consensus.app/papers/vayer-chapel-fused-gromovwasserstein-distance-for-structured/w:4d5aed1d-37ab-45bd-8c3e-6b933b8e1f27/)。将特征专门设为建筑共同坐标、将参考对象设为有限开间参考点，则是**本任务的工程实例化**。

**不同方法不能互换**

| 方法 | 文献实际支持 | 本任务不能直接声称 |
|---|---|---|
| FGW | 特征和内部结构联合最优匹配 | 权重具有建筑学通用意义 |
| 固定耦合畸变 | 在指定对应下评价距离保持 | 等同于最优GW距离 |
| Energy distance | 比较坐标分布差异 | 保留每组ID与逐对对应 |
| 受约束GW | 用应用约束限制距离畸变 | 自动给出家具组正确归属 |

**Figure 2:** 联合 方法 的 原始 支持 与 工程 外推 边界

固定耦合的“畸变”本身有数学文献依据：相关研究先定义某个耦合的 p-畸变，再讨论最优化及距离性质 [[5.1]](https://consensus.app/papers/chhoa-ivanitskiy-metric-properties-of-partial-and-robust/w:7aa8266c-53b3-4be1-9818-0f14457282df/)。但如果使用预先冻结的 π₀，准确名称应为**“指定耦合下的注册／结构畸变”**；不应继承最优GW或FGW的名称及全部度量性质，部分GW变体的研究也表明，改变约束后距离公理需要重新证明 [[5.2]](https://consensus.app/papers/chhoa-ivanitskiy-metric-properties-of-partial-and-robust/w:7aa8266c-53b3-4be1-9818-0f14457282df/)。

**工程上，固定什么比用什么算法更重要。** 若家具组与开间并无天然一一对应，π₀必须明确来自锚点归属、交叠比例还是人工语义。交叠比例只是一个组的派生对应权重，不应被解释为把组拆成独立观测；其开间边际也不自动等于等权或面积权重，不能随后悄悄替换。

还需防止两个“看似解决问题”的步骤：

**第一，不要优化掉待测的绝对注册。** Wasserstein–Procrustes研究的目标包含估计注册映射，点云GW应用也刻意追求任意刚体变换下的匹配能力；这与保留家具相对实际轴网的平移、旋转关系不是同一个任务 [[6.1]](https://consensus.app/papers/zemel-panaretos-fréchet-means-and-procrustes-analysis-in/w:0576e90e-9fd2-4f56-a15e-d34f62d20666/) [[7.1]](https://consensus.app/papers/wang-mei-fullygeometric-crossattention-for-point-cloud/w:2089793b-aa27-40bd-8ab3-1535bbb32e45/)。本任务可对整张图共同换坐标，但不能只移动家具再报告“最佳吻合”。

**第二，不要把energy distance中的组内距离项叫作逐组结构保持。** Energy distance比较的是分布，分布相同即可为零，不要求组ID对应一致 [[8.1]](https://consensus.app/papers/rizzo-székely-energy-distance/w:45f0e332-07f3-4857-903f-8e5e9e1e7c15/)。公开注册研究确实用它作为匹配损失，但还另外构造并正则化形变流；这不证明energy distance单独保存了逐对间隔 [[9.1]](https://consensus.app/papers/boufadène-vialard-fast-large-deformation-matching-with-the-energy/w:90d50aa2-388e-4eef-8eb6-1c7681f85439/) [[9.2]](https://consensus.app/papers/boufadène-vialard-fast-large-deformation-matching-with-the-energy/w:90d50aa2-388e-4eef-8eb6-1c7681f85439/)。

**建议的最小收口：冻结 π₀，分别发布注册差异 A(π₀) 与结构畸变 B(π₀)，暂不合成。** 若一定需要单一量，必须另行冻结相对尺度与聚合规则，并承认它是工程定义，而不是消除了权衡。受监督GW提供了另一条有依据的路径：用应用规定的距离保持约束代替纯软惩罚，但约束阈值同样需要任务依据 [[10.1]](https://consensus.app/papers/cang-wu-supervised-gromov–wasserstein-optimal-transport/w:b25e844e-bafb-458d-a504-a3c517f54ba3/)；其公开实现为 [supervisedGW](https://github.com/zcang/supervisedGW) [[10.2]](https://consensus.app/papers/cang-wu-supervised-gromov–wasserstein-optimal-transport/w:b25e844e-bafb-458d-a504-a3c517f54ba3/)。

## 3. 冻结条件与发布字段

**这些文献没有确立本任务的公认统一指标；首版应冻结“测量契约”，而不是冻结一个解释过度的分数。** 家具性填充相对建筑支撑具有适应与自主空间，这也不支持把某种固定注册方式天然当成设计质量标准 [[11.1]](https://consensus.app/papers/priemus-supportinfill-revisited-the-increasing-say-of/w:ae5b9c39-7899-448c-83d9-41a66ff9714a/)。

建议将以下内容写入不可随结果调整的配置文件：

**第一，冻结对象与参照。** 完整组的成员清单、占地／使用包络、锚点算法、实际轴线来源、有限开间边界、裁切规则、局部坐标基底与跨间处理必须确定。点过程允许对象值标记，说明以点作索引并不要求舍弃对象几何 [[12.1]](https://consensus.app/papers/eckardt-moradi-marked-spatial-point-processes-current-state-and/w:33e186a2-b5db-4d40-b872-9eaa408ae567/)。

**第二，冻结比较契约。** 明确参考对象究竟是轴线、参考点还是区域；冻结组权重、耦合及其边际、距离类型、单位、尺度与缺失规则。特别注明“参考点不是家具理想落点”，否则点对点注册项仍会把靠近该点作为吻合。

**第三，冻结解释范围。** 方向作为已有输入，不重新评分；主值只描述规定对象和基准下的几何差异。墙、门、通行等变量若未控制，不能宣称发现了独立结构关联：空间统计研究明确警告，点、标记和协变量间的其他依赖会影响目标依赖判断 [[13.1]](https://consensus.app/papers/dvořák-mrkvička-nonparametric-testing-of-the-dependence-structure/w:249d16a1-481e-43e3-8086-c974e44cd01e/)。

**最小公开数据包**

| 文件层 | 必发字段 | 可复核目标 |
|---|---|---|
| Raw：来源与结构 | 源图／模型版本、单位、坐标变换、轴线ID及几何、实测／重建标记、来源误差 | 参照是否被替换 |
| Raw：空间与家具组 | 原始边界、障碍、组ID、成员ID、构件几何、组定义与方向输入 | 组是否被拆分或遗漏 |
| Processed：开间与位置 | 开间多边形、源参考与质心、局部基底、组锚点、米制／比例坐标、全部交叠比例 | 居中与归属是否混同 |
| Processed：对应与关系 | 完整 π₀、边际、组间位移、中心距离、边界间隔、采用的距离矩阵 | 对应与间隔是否保留 |
| Processed：输出与审计 | A,B、可选主值及映射、配置、代码版本、扰动结果、失败／不可辨识标记 | 分数能否重算及解释 |

**Figure 3:** 工程 数据包 的 原始 字段 派生 字段 与 审计 目标

此表是**建议发布规范，不是作者现成的数据标准**。应另附三类敏感性结果：源参考与质心替换、轴线／边界测量扰动、跨间对应规则替换；这些范围应命名为“敏感性范围”，除非建立了概率误差模型，否则不称置信区间。

对于0–1位置主值，最诚实的冻结选择有两个：**保留上一轮的受基准位置分布差异，结构畸变另报；或将新主值明确改名为“指定参考／耦合下的吻合度”并重新验证。** 后者不能仍笼统叫“开间关联强度”，也不能声称一个值完整保存全部组间排布。

最重要的转变是：**从寻找天然统一分数，转向发布可追溯的参考—对应—畸变契约。** 最大未决问题不是如何把公式压到0–1，而是：家具组与有限开间之间，什么对应关系具有独立于结果的建筑学依据。
 
_These search results were found and analyzed using Consensus, an AI-powered search engine for research. Try it at https://consensus.app. © 2026 Consensus NLP, Inc. Personal, non-commercial use only; redistribution requires copyright holders’ consent._
 
## References
 
`1.` Singh MM, Sawhney A, Borrmann A. Modular Coordination and BIM: Development of Rule Based Smart Building Components. *Procedia Engineering.* 2015;123:519-527. doi:10.1016/j.proeng.2015.10.104
 
> [1.1] As explained in figure 2, rules for placing building components can be incorporated by creating modular reference frame and creating aligning planes or lines associated with objects. (Methods)
 
> [1.2] In this study, axial placement of structural elements has been taken into consideration to place them. (Methods)
 
`2.` Wang X, Wu CS, Bai C. Generating the Regular Axis from Irregular Column Grids through Genetic Algorithm. *Applied Sciences.* 2022;12:2109-2109. doi:10.3390/app12042109
 
> [2.1] Different from modern architecture, in Chinese traditional architecture, the axis is designed for locating column heads, rather than column feet. (Introduction)
 
> [2.2] Not all axis intersections have columns; therefore, the corresponding column has to be removed from the algorithm. (Conclusion)
 
`3.` Shpuza E, Peponis J. The Effect of Floorplate Shape upon Office Layout Integration. *Environment and Planning B Planning and Design.* 2007;35:318-336. doi:10.1068/b32139
 
> [3.1] Thus, the interaction between the spatial structure of layouts and the characteristics of shape is mediated by the principles used to generate the layouts. (Abstract)
 
`4.` Vayer T, Chapel L, Flamary R, Tavenard R, Courty N. Fused Gromov-Wasserstein Distance for Structured Objects. *Algorithms.* 2020;13:212-212. doi:10.3390/a13090212
 
> [4.1] Unifying both distances, the Fused Gromov-Wasserstein distance was proposed in [34] and used in the discrete setting to encode, in a single OT formulation, both feature and structure information of structured objects. (Introduction)
 
> [4.2] In this way, the convex combination of both terms leads to the use of both information in a single formalism resulting on a single map p that behaves as the optimal map with respect to the structure and the feature costs in order to 'move' the mass from the one joint probability measure to the other. (Methods)
 
> [4.3] a acts as a trade-off parameter between the structure term represented by L ( x , y , x ′ , y ′ ) and the feature term d ( a , b ) . (Methods)
 
`5.` Chhoa JF, Ivanitskiy M, Jiang F, et al. Metric properties of partial and robust Gromov-Wasserstein distances. *Analysis and Geometry in Metric Spaces.* 2026;14. doi:10.1515/agms-2025-0041
 
> [5.1] For p ∈ [1 , ∞ ] and pmm-spaces X and Y , we define the p -distortion of a coupling 𝜋 ∈ ( X × Y ) to be Lemma 2.12. (Methods)
 
> [5.2] While the relaxed problem fails to induce a metric, we derive precise characterizations of how it fails the axioms of non-degeneracy and triangle inequality. (Abstract)
 
`6.` Zemel Y, Panaretos VM. Fréchet means and Procrustes analysis in Wasserstein space. *Bernoulli.* 2019;25:932-976. doi:10.3150/17-bej1009
 
> [6.1] We show that this is equivalent to a Procrustes analysis for the registration maps, thus only requiring successive solutions to pairwise optimal coupling problems. (Abstract)
 
`7.` Wang W, Mei G, Zhang J, Sebe N, Lepri B, Poiesi F. Fully-Geometric Cross-Attention for Point Cloud Registration. *International Conference on 3D Vision (3DV).* 2025. doi:10.1109/3dv66043.2025.00037
 
> [7.1] By doing so, points from two distinct point clouds can attend to each other under arbitrary rigid transformations. (Abstract)
 
`8.` Rizzo ML, Székely GJ. Energy distance. *Wiley Interdisciplinary Reviews Computational Statistics.* 2015;8:27-38. doi:10.1002/wics.1375
 
> [8.1] Energy distance is zero if and only if the distributions are identical, thus it characterizes equality of distributions and provides a theoretical foundation for statistical inference and analysis. (Abstract)
 
`9.` Boufadène S, Vialard F, Feydy J. Fast Large Deformation Matching with the Energy Distance Kernel. *arXiv (Cornell University).* 2025. doi:10.48550/arxiv.2505.03342
 
> [9.1] Main contribution: The first contribution of this article is to provide a simple computational framework for point clouds and measures registration in the LDMM framework with the EnergyDistance (ED) kernel. (Introduction)
 
> [9.2] We propose two parameterizations, retaining the lightweight cost of the kernel, which guarantee that the resulting deformation is a bi-Lipschitz homeomorphism. (Introduction)
 
`10.` Cang Z, Wu Y, Zhao Y. Supervised Gromov–Wasserstein Optimal Transport with Metric-Preserving Constraints. *SIAM Journal on Mathematics of Data Science.* 2025;7:301-328. doi:10.1137/24m1630499
 
> [10.1] These infinity entries enable sGW to enforce application-induced constraints on preserving pairwise distance to a certain extent. (Abstract)
 
> [10.2] The codes for sGW and for reproducing the results are available on Github [https://github.com/zcang/supervisedGW]. (Abstract)
 
`11.` Priemus H. Support-Infill Revisited: The increasing say of occupants. *Proceedings of the Future of Open Building Conference.* 2015. doi:10.3929/ethz-a-010578851
 
> [11.1] 'Infill' is defined as a product of industry and as a matter of individual decision--making; 'support' is defined as a product of the construction industry and a matter of collective decision--making.I challenge this distinction and amend it: the distinction should be between support, indeed as a product of the building industry and tied to a fixed location, and infill as a piece of home furniture, owned by the occupant.A support could be the property of an owner--occupier, the property of a social or commercial landlord.They rent the support out to tenants who make use of it.Infill is owned by the owner--occupier or by the tenant, and is indeed a product of an industry of home furniture.Beds, cupboards, kitchens equipment and bathroom equipment have moved or are moving from construction to furniture, from the dwelling to the properties of the occupant.This has to go together with an increasing neutrality, flexibility and adaptivity of the support, which is composed of floors, structural walls, facades and roofs.It can go together with differences of finance and life--time between support and infill.As far as governments see reasons to stimulate the supply of housing and/or to make housing affordable, this relates to the land and the support.Infill, like traditional furniture, is a matter of demand and supply on a free market, which includes also the second--hand market.In this paper I shall elaborate this view, which follows the spirit of John Habraken, but is based on different definitions and institutions. (Abstract)
 
`12.` Eckardt M, Moradi M. Marked Spatial Point Processes: Current State and Extensions to Point Processes on Linear Networks. *Journal of Agricultural Biological and Environmental Statistics.* 2024;29:346-378. doi:10.1007/s13253-024-00605-1
 
> [12.1] In this paper, we first consider marked spatial point processes in\mathbb {R}^2, where marks are either integer-valued, real-valued, or object-valued, and review the state-of-the-art to analyze the spatial structure and type of interaction/correlation between marks. (Abstract)
 
`13.` Dvořák J, Mrkvička T, Mateu J, González JA. Nonparametric Testing of the Dependence Structure Among Points–Marks–Covariates in Spatial Point Patterns. *International Statistical Review.* 2022;90:592-621. doi:10.1111/insr.12503
 
> [13.1] In practice, however, such an assumption is questionable and possible dependence between the point process and the covariate or the marks may lead to incorrect conclusions. (Abstract)
