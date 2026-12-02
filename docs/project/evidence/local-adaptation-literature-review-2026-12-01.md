# 本地适配与空间有序感：研究证据核对

日期：2026-12-01。性质：定向文献检索与原始研究核读，不是系统综述，也不是 `.6e` 的设计批准或验收。

**同日后续：**用户要求继续寻找正面证据，新增的方向适配直接评分、场景朝向预期和
嵌套参照机制见[第二轮独立核读](local-adaptation-support-followup-2026-12-01.md)。
该增补与本轮反例／因变量边界并存，不把 fit 或朝向预期替换成已证实的 order 因果链。

## 1. 本轮问题和结论

用户要求先检验两个命题：A，墙体等建筑实体的参照作用强于附近家具群体；B，一个东西与附近更大他者的统一程度，会影响人对空间是否有序的预期。完整“本地适配”预期覆盖形态、款式、势；本轮当前通道仅限势。款式研究只能为完整预期提供背景，不能算作势通道已获验证。

**A 的支持是有条件的。**连续建筑边界在部分定位学习、迷失后重定向任务中具有特殊作用；但直接让房间轴与物体排列轴冲突的实验，没有发现墙轴总是优先。现有研究不足以将“实体高于群体”确立为普遍原则，更没有给出其在有序感中的固定贡献。[A1–A4]

**与 B 相关的方向组织效应获得直接支持，精确的本地适配命题仍有缺口。**受控货架实验直接发现方向组织影响整体有序评分；一项真实工作室研究还出现桌间方向统一、整体对墙方向改变时的有序评价差异。但前者没有分离墙体与组内对齐，后者存在多项混淆，均不足以证明“相对附近更大参照的统一程度”是独立因果来源。陈列组织与建筑背景统一感研究提供补充，不能拼接成完整命题已获验证。[B1、B3、B6–B7]

“预期有序”和观看完成后的有序评价还须区分。下列相关研究主要测后者、统一感、空间记忆或偏好；不能将它们一律转写为对有序的预期。

## 2. 检索路径与核读范围

三路独立子研究分别覆盖 A、B，以及反例/因变量混淆审查；根核对关键原始文献。支持材料和反例一并保留。

- **Consensus：**整项问题作为一次 Deep / literature-review 请求派发，包含两个命题、相反证据、原始研究、样本/操控/因变量和禁止手填权重的约束。最初一次提交因自动审批服务的并发/断流失败，未执行；后一次研究线程 `T8c4NJQ4ToC-LZnoNblPRQ` 已返回 `idle`，记录 55 个步骤、43 项带引文参考。[Consensus 研究文档](<Investigate two hypotheses for a research-only design of perceived spatial order.md>)保留生成正文、论文元数据和全部引文标记；参考文献中的长篇来源摘录已省略，所以不称逐字完整原始返回。工具自报的检索/纳入数量没有人工去重核验，不作为系统综述统计。本报告另以原始研究核读，尤其补核 Consensus 新找到的 B6/B7，不直接复制其结论或作者元数据。
- **ScanSci PDF：**会话未暴露该插件的 MCP 接口，因此使用已安装 `scansci-pdf` CLI；没有安装依赖、启用灰色来源、登录、导入 cookies 或改动访问配置。
- **ScanSci 四次检索：**`room geometry object layout intrinsic extrinsic reference frames`（12 条），`interior visual order furniture alignment organization`（12 条），`Spatial memories of virtual environments`（5 条），`Managing the visual environment of a fashion store`（5 条）。前两项相关度低，后两项核实了 Kelly 与 Jang 的题名/作者/DOI。返回条数只是检索上限，不是相关研究总数。
- CLI 的 `--out` 实际生成 DOI/channel 队列而非 JSON；已按实际格式保留为本目录四个 `local-adaptation-scansci-*-search-2026-12-01.tsv` 文件。队列的 `auto` 是尚未下载的路由占位，不代表使用了任何灰色渠道。
- **全文获取：**仅对关键方向冲突论文 A3 运行 `get ... --strategy legal_only --md`。ScanSci 已输出六页 PDF，来源回执为 `CrossrefPage` / `legal_only`；随后写工具自身用户目录缓存时 PermissionError，命令退出 1，自动 Markdown/BibTeX 后处理未完成。PDF 已独立核实题名、页数、方法和结论；正文由现有文档运行时提取，没有改变项目 Pixi 环境。不能把这次描述为整个下载/后处理流程成功。
- 根与子研究还使用出版社、作者库和原始研究全文。仅摘要核读的项目在表内标明，摘要没有样本数时不猜测。本文不以文献命中次数充当支持强度。

PDF 与工具来源索引保留于 [local-adaptation-literature-2026-12-01](local-adaptation-literature-2026-12-01/)。
检索命令与访问状态见[来源回执](local-adaptation-research-provenance-2026-12-01.json)，
Consensus 检索步骤见[研究轨迹](local-adaptation-consensus-trace-2026-12-01.txt)。

## 3. 命题 A：建筑实体是否强于群体

| 编号 / 原始研究 | 实际操控与结果 | 对当前命题的支持及边界 | 阅读范围 |
| --- | --- | --- | --- |
| A1 Lee & Spelke (2008) | 四岁儿童迷失后重定向；低矮、可跨越的连续表面能提供几何参照，大而稳定的离散柱体及地面连接线没有同样效果。 | 支持连续三维表面布局的特殊作用；不支持按物体体量、稳定性或类别直接赋强度。儿童重定向不是成人室内有序感。 | 出版社摘要；未报告 N。 |
| A2 Doeller & Burgess (2008) | 132 名男性成人在虚拟环境学习物体位置；边界学习与地标学习对遮蔽、阻断的反应不同。 | 支持不同学习机制；不等于边界在所有行为指标中更好。圆形边界不提供唯一朝向，定向由远端线索提供，所以不能证明墙方向压过家具方向。 | 出版社全文，方法/结果。 |
| A3 Kelly & McNamara (2008) | 两实验各 24 人；虚拟房间墙轴与七个物体的阵列轴冲突或一致。冲突时，记忆更依赖首次观察方向，无论该方向对齐房间还是阵列；一致时共同结构轴起作用。 | 最接近方向竞争的反例：墙轴没有恒定优先，群体轴也没有恒定优先。测的是想象朝向下的指向记忆，不是 order。 | ScanSci PDF 六页正文核对，方法 pp.324/326、实验1结果 p.325、总讨论 pp.326–327。 |
| A4 Glöckner, Schuck & Li (2021) | 141 人，6–80 岁；虚拟导航中分别改变环境边界与场内线索。年龄组的相对依赖不同；部分组更依赖场内线索。 | 边界优先不能不加条件地跨人群外推。场内地标不是家具群体的完整替代，仍属间接限制。 | 出版社全文，方法/结果。 |
| A5 Mou & McNamara (2002) | 三实验 N=20、48、20；第三实验用圆形围幕去除矩形环境轴，物体排列的内在轴仍组织记忆。 | 支持群体自身可构成参照；学习轴受到明确指导，不能声称自然观看必自动采用它。 | 作者库全文，三实验。 |
| A6 Zhou & Mou (2019) | 比较边界与地标阵列；单位置编码与认知地图任务的相对优势不同，阵列放置也影响依赖。 | 进一步支持参照优势依任务和空间配置变化，而不是固定类别次序。不能把 placement 改写成已验证的距离或面积权重。 | 出版社原始摘要；不填未核实样本数。 |

这里的研究比较对象是“连续建筑边界”与“物体排列/地标阵列”，不是一切实体与一切群体。群体本身也由实体组成；把这些论文概括成整个实体类别天然高于群体，会超出实验操作。

Sluzenski & McNamara (2011，DOI `10.3758/s13423-011-0098-5`) 的摘要也报告房间几何记忆未优于物体布局，但 ScanSci 同时找到勘误 `10.3758/s13423-011-0145-2`。本轮未核清勘误具体改动，不将该项作为决定性反例。Palmer & Beck (2007，DOI `10.3758/BF03194454`) 的共同区域分组任务属于二维知觉分组，也不用于证明墙体方向优先。

## 4. 命题 B：本地适配是否影响有序感

| 编号 / 原始研究 | 实际操控与结果 | 与本地适配的关系及边界 | 阅读范围 |
| --- | --- | --- | --- |
| B6 Ploydanai (2019)，博士论文 Chapter 3 | 306 名荷兰居民；24 个药店布局操控架长、方向和形状，每人评价八个布局。直接有序评分中，平行组织高于规则正交组织，二者均高于多角度组织。 | 比陈列联合操控更贴近当前势通道。平行条件同时顺墙与彼此平行，不能分离墙体贡献和组内规律。评价是整体商店有序程度，不是某个成员的适配读数。本轮未核到该章独立同行评议发表版本。 | 大学登记及原始章页索引/全文镜像交叉核读；§3.3.1 pp.92–96、量尺 p.98、§3.4.3 / Tables 3.3a–b pp.110–112。学校 PDF 直抓 403。 |
| B7 Yıldırım, Müezzinoğlu Başpınar & Şişman (2026) | 22 人在同一真实工作室先后评价正交与统一斜置的 20 张桌；保持网格位置，方法称全部桌子以同样方式改变对墙方向。有序评价在正交条件更好。 | 与用户“组内同调仍可对墙不适配”的场景很接近，但只是探索性关联：条件固定顺序且直接命名有序/无序，order 题主要属操控检查；匿名记录按录入顺序配对，间距/直通通道也变化，不能独立归因于对墙方向。 | 出版社原始全文 §2.3 / Table 1 与 Table 3；发表日期 2026-11-28，早于本轮 2026-12-01。图页截图失败，未声称视觉核验实际布置。 |
| B1 Jang, Baek & Choo (2018) | 188 人观看商店图像，复杂度三水平 × order 两水平。order 联合操控规则摆放、相似商品归组、清晰/混杂重叠；直接测有秩序、排列有规律、组织良好。高低条件的有序读数明显不同。 | 直接支持“室内组织方式可影响有序感”。没有单独操控墙轴、家具朝向或组内平行度，不能归因于势的本地适配，也不能把接近意愿当 order。 | 原始论文全文；§3.1 p.215、Fig.1 p.216、§3.3/§4.1、Table I p.217。机构记录核实书目信息。 |
| B2 Merrell et al. (2011) | 家具布局模型分别讨论组内对齐和家具相对附近墙体的对齐；18 名布局参与者与两位设计师评价整套系统的布局。 | 与用户的两种参照很贴近，但它是设计准则及整体质量/偏好证据。多种功能和美学准则同时变化，未隔离 alignment 的人体效果；论文的经验权重不能移植为认知规律。 | 作者库全文，§§2.2、4、5。 |
| B3 Chen et al. (2025) | Study 2 N=396，相同中式窗置于中式/西式背景；统一感量表复合包含 orderly/coherent。该刺激集中，不一致背景的统一感低于孤立窗基线，一致背景增益未显著。 | 为完整概念提供相关背景；每种款式仅一个背景，不能排除具体背景属性。孤立窗基线来自 Study 1，背景条件来自 Study 2，也不是同一批人的纯背景操控。款式、立面线稿和复合统一感不验证当前势通道或室内 order 单项。 | 出版社开放全文，§§4.1–4.6、6。 |
| B4 Coburn et al. (2020) | 对建筑室内图像进行心理评价，得到 coherence、fascination、hominess 等维度；organization 参与描述。 | 支持室内组织/连贯性可研究。没有随机操控与墙/群体的局部方向一致性，不能由此确定参考对象的贡献。 | 摘要与全文可检索方法/结果段，未逐页完整核读。 |
| B5 Van Geert & Wagemans (2021) | 对物体组织图像分别测有序、复杂、偏好、舒缓和兴趣等评价。 | 提醒有序程度、喜欢、舒缓和吸引兴趣不能互为标签；不能外推为家具与墙适配的效应。 | 作者研究页面与独立子研究核读；仅作因变量边界，不承担 B 的主要结论。 |

Shelton & McNamara (2001，DOI `10.1006/cogp.2001.0758`) 的七个空间记忆实验涉及局部垫子与整体房间参照，可补充多层参照机制；测的仍是记忆。本轮不将记忆准确率、导航表现、偏好或处理流畅性替代有序感。

## 5. 对用户原则的研究解释

用户最新要求是：**永远不要手动定义任何参数、阈值或权重；先说明思想，让评分自然体现思想。**这是本项目明确约束，不是待选默认值。当前没有设置实体/群体系数、邻域半径、最近 K、分类阈值或评分公式。

文献没有推导出唯一的无人工参数评分。取消手填系数仍需要公开说明如何形成参照、比较什么、如何处理冲突与缺失；等权、按面积汇集、取最大或按测得可靠性整合也各有建模假设。此段是方法判断，不是上述论文验证过的 `.6e` 方案。本轮不会以“文献支持”为名填入这些选择。

用户提出的“成员相对群体高，而群体相对墙低”在关系语义上可以并存。主体、参照和维度不同，不构成逻辑矛盾；这属于定义层判断，不是某项人类实验已验证的评分事实。群体的对墙结论也不能无证据地复制给每个成员。

建议保留的研究表述是：**建筑边界与物体组织都可能形成参照，其相对作用具有条件性；方向组织影响整体室内有序评价已有实验支持，但当前“势”的本地适配定义、对墙与组内关系的独立作用，以及有序预期仍须区分和验证。**这是本轮证据综合后的有界推论，不把用户的实体优先设想宣布为已证实定律。

## 6. 原始参考与定位

以下 DOI 与来源地址便于复查；A/B 编号只属于本独立核读记录，不替换 Consensus 原文的引文标记。

- **A1** Lee, S. A., & Spelke, E. S. (2008). *Children’s use of geometry for reorientation*. Developmental Science, 11, 743–749. DOI `10.1111/j.1467-7687.2008.00724.x`。出版社：`https://onlinelibrary.wiley.com/doi/10.1111/j.1467-7687.2008.00724.x`。
- **A2** Doeller, C. F., & Burgess, N. (2008). *Distinct error-correcting and incidental learning of location relative to landmarks and boundaries*. PNAS, 105, 5909–5914. DOI `10.1073/pnas.0711433105`。出版社：`https://www.pnas.org/doi/10.1073/pnas.0711433105`。
- **A3** Kelly, J. W., & McNamara, T. P. (2008). *Spatial memories of virtual environments: How egocentric experience, intrinsic structure, and extrinsic structure interact*. Psychonomic Bulletin & Review, 15, 322–327. DOI `10.3758/PBR.15.2.322`。出版社：`https://link.springer.com/article/10.3758/PBR.15.2.322`。本地 PDF：[Kelly2008_Spatial.pdf](local-adaptation-literature-2026-12-01/Kelly2008_Spatial.pdf)。
- **A4** Glöckner, F., Schuck, N. W., & Li, S.-C. (2021). *Differential prioritization of intramaze cue and boundary information during spatial navigation across the human lifespan*. Scientific Reports, 11, Article 15257. DOI `10.1038/s41598-021-94530-9`。出版社：`https://www.nature.com/articles/s41598-021-94530-9`。
- **A5** Mou, W., & McNamara, T. P. (2002). *Intrinsic frames of reference in spatial memory*. Journal of Experimental Psychology: Learning, Memory, and Cognition, 28, 162–170. DOI `10.1037/0278-7393.28.1.162`。作者库：`https://sites.ualberta.ca/~wmou/lab/documents/JEPLMC%20intrinsic.pdf`。
- **A6** Zhou, R., & Mou, W. (2019). *The effects of cue placement on the relative dominance of boundaries and landmark arrays in goal localization*. Quarterly Journal of Experimental Psychology. DOI `10.1177/1747021819855354`。出版社：`https://journals.sagepub.com/doi/10.1177/1747021819855354`。
- **B1** Jang, J. Y., Baek, E., & Choo, H. J. (2018). *Managing the visual environment of a fashion store: Effects of visual complexity and order on sensation-seeking consumers*. International Journal of Retail & Distribution Management, 46(2), 210–231. DOI `10.1108/IJRDM-03-2017-0050`。机构记录：`https://research.polyu.edu.hk/en/publications/managing-the-visual-environment-of-a-fashion-store-effects-of-vis/`；本轮所读原始论文全文镜像：`https://www.academia.edu/93448392/Managing_the_visual_environment_of_a_fashion_store`。
- **B2** Merrell, P., Schkufza, E., Li, Z., Agrawala, M., & Koltun, V. (2011). *Interactive Furniture Layout Using Interior Design Guidelines*. ACM Transactions on Graphics, 30(4), Article 87. DOI `10.1145/1964921.1964982`。作者库：`https://paulmerrell.org/wp-content/uploads/2021/06/furnitureLayout2.pdf`。
- **B3** Chen, S., Hu, Y., Wang, Y., Chen, Y., Whitfield, A., Suhaimi, S. N., & Zahari, Z. A. (2025). *Unity and Variety in Architecture: Investigation from Elements to Compositions in Aesthetic Preferences*. Buildings, 15(24), 4557. DOI `10.3390/buildings15244557`。开放全文：`https://www.mdpi.com/2075-5309/15/24/4557`。
- **B4** Coburn, A., et al. (2020). *Psychological and neural responses to architectural interiors*. Cortex, 126, 217–241. DOI `10.1016/j.cortex.2020.01.009`。PubMed 原始摘要：`https://pubmed.ncbi.nlm.nih.gov/32092492/`；作者库：`https://neuroaesthetics.med.upenn.edu/assets/user-content/documents/publications/coburn-vartanian-kenett-nadal-hartung-hayn-leichsenring-navarrete-gonzalez-mora-chatterjee-2020-01.pdf`。
- **B5** Van Geert, E., & Wagemans, J. (2021). *Order, complexity, and aesthetic preferences for neatly organized compositions*. Psychology of Aesthetics, Creativity, and the Arts, 15(3), 484–504. DOI `10.1037/aca0000276`。作者页面：`https://elinevg.github.io/publications/2021_PACA_NeatlyOrganized.html`。
- **B6** Ploydanai, K. (2019). *Designing attractive stores: How the spatial layout of physical stores affects consumers’ responses*. Doctoral thesis, Wageningen University. DOI `10.18174/476192`。大学登记：`https://research.wur.nl/en/publications/designing-attractive-stores-how-the-spatial-layout-of-physical-st/`；学校全文：`https://edepot.wur.nl/476192`；本轮全文交叉核读镜像：`https://www.academia.edu/75689670/Designing_attractive_stores_How_the_spatial_layout_of_physical_stores_affects_consumers_responses`。核心章 *The role of store-layout complexity and orderliness in determining intention to visit stores*，章首署 prepared by Ploydanai、van Herpen、van der Lans、van Trijp；不冒称该章已为期刊发表。
- **B7** Yıldırım, K., Müezzinoğlu Başpınar, K., & Şişman, B. (2026). *Drawing Desk Arrangement and Students’ Spatial Perception in Design Studios: A Comparative Study*. International Journal of Architectural Engineering Technology. DOI `10.15377/2409-9821.2026.13.19`。出版社原始文章：`https://www.avantipublishers.com/index.php/ijaet/article/view/1876`。本记录已按正式署名纠正 Consensus 中第二作者的旧名元数据。

## 7. 项目状态

结果回写[持续讨论笔记](../group-local-trend-adaptation-design-note.md)和[设计索引](../group-evidence-design-index.md)。本次仅研究及维护笔记；没有新增模型层、运行评分、改动 exported room model、计算 IFC、运行产品缓存或冻结量法。阶段 2 继续跳过且未完成；`.6e` 未批准实现/验收，`.6d` 继续暂缓，`.6f` 未启动。
