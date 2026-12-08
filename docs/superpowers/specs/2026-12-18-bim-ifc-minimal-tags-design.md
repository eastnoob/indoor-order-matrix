# 室内布局分析的 BIM 标注笔记

IFC4 ADD2 TC1 · 持续维护的设计稿。面向建模、导出和读取三端。下文区分现有能力与建议，未改变 IFC 文件或运行行为。

**一件事实只维护一次。** 先用 IFC 对象和关系表达身份与归属，用实际几何判断空间关系。只有这些信息回答不了问题时，才补有依据的属性。同型共性写在类型上，实例只写例外。视域新增 **0 个 OM 标签**，计算结果留在分析侧。

已有模型先保留原样。若只为视域补资料，先找出会影响结果的未决交点，再按下表和第 2 节补对应的构造或属性。同一型号的窗无需逐扇填写，视线碰不到的窗也无需为本次分析补材料。

## 1. 建模时最少要给什么

| 要回答的问题 | IFC 原生表达 | 还需人工说明什么 |
|---|---|---|
| 是哪一个物件，形状如何 | 具体产品类、`GlobalId`、放置、单位及 `IfcShapeRepresentation.RepresentationIdentifier='Body'`。按模型来源和 `GlobalId` 定位 | 一个物件保留一个实例。由合格的几何求高度、轮廓、占据和交点，缺面时保留不确定性 |
| 属于哪个型号，是否为桌椅 | `IfcFurniture` 经 `IfcRelDefinesByType` 关联 `IfcFurnitureType`。同型号共享类型，已知类别在类型的 `PredefinedType` 选 `TABLE`、`DESK`、`CHAIR` 等 | 只知道型号也能分族。展示名不用于补分类，实例无须重填类型已给出的类别 |
| 哪几件属于同一个摆放组 | `IfcGroup` 和 `IfcRelAssignsToGroup`。由 `RelatingGroup` 查组，合并各条关系的 `RelatedObjects` | 现有入口要求组的 `ObjectType='furniture_group'`。只标组一次，成员按身份去重。保留多组归属，不按相邻、同名或同型猜组 |
| 楼层、房间、轴网在哪里 | 用 `IfcRelContainedInSpatialStructure` 查构件所属的 `IfcBuildingStorey` 或 `IfcSpace`。轴网用 `IfcGrid`、`IfcGridAxis` | 分析范围可沿用已确认的选墙围合。无需补画一个房间或给轮廓线贴遮挡标记 |
| 墙中哪里有窗，哪部分能透光 | 见下节的洞口、部件和材料关系 | 按需提供可选外墙属性、确有依据的透射率。无须逐墙填写是否挡视线 |
| 哪块地面供使用家具 | `IfcRelReferencedInSpatialStructure` 的 `RelatingStructure` 指向有几何的 `IfcSpatialZone`，`RelatedElements` 引用所服务的 `IfcFurniture` | 仅在提供可供区时沿用 `PredefinedType=USERDEFINED`、`ObjectType='OM_AFFORDANCE_ZONE'` 和 `OM_Affordance.Purpose`。前两者共同辨认区域类别，最后一项说明具体用途 |
| 地面哪里有铺装或表面处理 | 铺装用 `IfcCovering` 的 `FLOORING`，局部涂层可用 `IfcSurfaceFeature` 的 `TREATMENT` | [当前表面入口](../../../adapters/ifc_bonsai.py#L1049)对 `IfcSurfaceFeature` 只认 `USERDEFINED` 配已有 `OM_` 值，如 `OM_COLOR_FIELD`。原生涂层仍待接入，勿为兼容重复建面 |

`ObjectType` 是 IFC 字段。`furniture_group`、`OM_AFFORDANCE_ZONE` 和 `OM_COLOR_FIELD` 是工程已用的值。`OM_*` 属性集也属项目扩展。缺少项目约定时，普通组仍是组，普通区域仍是区域。可以独立计算有证据支持的空间分量，无需强行凑出家具组。

<a id="ifc-visibility"></a>

## 2. 带窗墙和玻璃隔断怎样建

**先确定射线命中什么。** 从眼点到目标按距离检查真实构件面，只判断目标前的遮挡。

- **整片均质玻璃隔断**可直接用 `IfcRelAssociatesMaterial` 关联 `IfcMaterial`。已有独立板和框时分别取各自的 `Body` 与材料。若外幕墙 [`IfcCurtainWall`][curtain] 通过 `IfcRelAggregates` 分解，只取组成件的几何，保留所属幕墙的身份，避免重复求交或漏掉外墙排除规则。
- **墙中有窗或门**时，`IfcWall` 经 `IfcRelVoidsElement` 关联 `IfcOpeningElement`，再经 `IfcRelFillsElement` 关联 `IfcWindow` 或 `IfcDoor`。洞口 `Body` 按开洞关系扣一次，`Reference` 不用于扣洞。已有净墙几何直接使用。仅有壁龛或贴在墙上的窗时，射线仍会命中墙。
- **同一门窗内有多种材料**时，经 `IfcRelAssociatesMaterial` 查 `IfcMaterialConstituentSet`，用同构件内的 `IfcShapeAspect.Name` 匹配 `IfcMaterialConstituent.Name`，再取其 `Material`。按 [IFC4 窗][window]和[门][door]的约定，`Lining` 表示衬框，`Framing` 表示框架，`Glazing` 表示玻璃。框架与衬框同材时可省略 `Framing` 材料项。整扇门窗仅关联一种 `IfcMaterial` 时，它适用于衬框和框架，不能转给玻璃。

**按需读取三项标准属性。** 外墙属性可选。两项透射率按数据的实际适用范围选用，无须双填。

| 属性 | 给谁填写 | 项目读取规则 |
|---|---|---|
| [`Pset_WallCommon.IsExternal`][wall] | 墙或墙类型 | `TRUE` 按项目提案排除该墙自身，`FALSE` 正常求交。缺失时只接受能确认外墙身份的边界来源，否则保留待判。排除不改变占据、边界或独立门窗 |
| [`Pset_DoorWindowGlazingType.VisibleLightTransmittance`][glazing] | 门窗或其类型的玻璃系统 | `IfcNormalisedRatioMeasure`，0–1。只用于能够定位的玻璃部分。整套玻璃有对应数据时优先用该值，不延伸至框架 |
| [`Pset_MaterialOptical.VisibleTransmittance`][optical] | 通过 `IfcMaterialProperties` 写在实际材料上 | `IfcPositiveRatioMeasure` 要求正值，作为透射份额还须不超过 1。单层数据只说明该层，不能外推至整个复合构件 |

**两个自由格隔着凹口。** 分析轮廓和虚拟补线不遮挡，线段可出域再入域，域外不增加站位或目标。越过矮墙或穿过空洞时无需属性。若先后穿过两片内部玻璃，每片都需独立判断。有效的零透射率阻断，正值暂按可继续追踪处理，不累乘进场值。两片均通过且沿线覆盖完整、无其他障碍，才按此近似判互视。外墙排除是项目约定，可能忽略实际挡视线的墙。

**证据不足时保留未知。** 两个透射率都衡量法向入射的透光比例，磨砂玻璃也可能有正值。材质名、显示透明度和门窗开启方式无法证明直视。普通墙、家具或框架缺光学证据时同样保留未知。若目标前另有确定阻挡，整条线仍可判挡。

## 3. 一桌两椅怎样建

桌和两把同型号的椅子共 **3 个实例、2 个类型、1 个组**。`IfcGroup` 自身没有几何。移动一把椅子只改它的放置，移出该组只改成员关系。Rhino 来源只在外层 Block 写已有 `OM.Role=furniture_group`，由导出器生成组标记及成员关系。直接在 IFC 建模时只做 IFC 侧的操作。

如果椅子后方需要拉椅空间，就画一块有高度范围的可供区，引用该椅并说明用途。若确由两件家具共用，同一块区域可引用两件。普通 `Clearance` 还可能供维修或通风，不能自动视为人的使用区。缺几何、用途或有效家具引用时记录缺项，不按家具名称补画。

可供区的影响只在自由空间层计算一次。当前发布布尔值，未来重叠自由格衰减后仍为正，实际占用始终为 0，未知保留。视域只读最终格值，不读取可供区或再扣权重。地面眼点与家具组共享同一自由空间观察域和面积分母。一个站位能看见该组任何占正立体角的部分，就对该组计一次。组值显示在成员投影上，不累计可见表面积。

## 4. 已有 OM 怎样取舍

**方案取舍。** 仅靠 IFC 标准值无法区分普通组和作者指定的摆放组，也无法说明某块净空专供拉椅。逐项复制成 OM 又会让同一事实有两个版本。建议沿用少数已有的用途约定，兼容字段由导出器维护，核实读取依赖后再决定能否停写。

| 现有记录 | 何时使用 | 可以省下什么 |
|---|---|---|
| Rhino 的 `OM.Role`、`OM.IfcEntity`、`OM_TargetFamily` | 分别用于源端分组、[识别产品类和来源族](../../../test/bim/capture_rhino_mcp_source.py#L250) | 导出后直接查 IFC 组、产品和类型关系。旧采集器还参考名字和图层，不能视为已核实的 IFC 类别 |
| `OM_Layout` | `TypeFamilyId` 仍供[形态与尺度入口](../../../scripts/design/group_level/run_group_form_scale_ifc.py#L113)与类型关系交叉核实。原始来源可查导出报告 `source_map` | 无须手抄 `DisplayName`、`GroupRole`、`MemberCount`。`FunctionalRole` 和 `AnalysisParticipation` 不决定透光、占据或遮挡 |
| `OM_AnalysisRepresentation`、`OM_AnalysisProxy` | 前者说明同产品的 `Analysis` 替身，后者用于无法保留多表示的独立代理。由[导出器](../../../test/bim/export_rhino_source_ifc.py#L238)按需生成 | 同一替身只选一种路径。`OM_VisibilityPolicy=analysis_only` 只管表示用途。视线取实际产品 `Body`，不重复计入分析替身或其代理 |
| `OM_Affordance`、`OM_Surface` | 需要时取前述 `Purpose` 或表面事实 `Color`（兼容 `Colour`）、`Finish`、`Texture`、`Elevation`、`Slope` | 不要求两种颜色拼法并存。表面描述不代替物理光学数据 |
| `OM_AnalysisPlane` | 仅由 [Bonsai 管理的图纸](../../../adapters/bonsai_analysis_plane.py#L444)记录归属、角色、版本和项目 | 不复制到构件上，不用图纸高度代替眼高 |
| `OM_FunctionSubstitutes`、`OM_PhysicalOccupancy` | [分析场景内部](../../../features/analysis_substitute_discovery.py#L400)按用途绑定替身，核实其完整来源集合 | 不作为 IFC 填表项。占据或趋势用途的授权不转给视线 |

## 5. 读取和验收

1. **先核身份和范围。** 每项事实保留来源对象、类型或部件、原值和单位。对可继承的同一属性，实例明确值优先，缺项再查类型。无效覆盖、同级矛盾、部件对应不唯一时保留原因，不以名称或 OM 副本填空。来源标识、IFC `Tag` 和 `GlobalId` 只通过明确映射连接。
2. **再查现有入口。** [通用适配器](../../../adapters/ifc_bonsai.py#L52)只接收 `OM_Layout.Role` 这一项布局属性，组关系、表面和可供区另有专门逻辑。[现场采集](../../../adapters/blender_analysis_capture.py#L588)保留更完整的属性集。当前尚缺面到材料的可靠映射。先核对同一对象在两个入口的结果，再决定哪些自动导出项能退役。
3. **用指定 IFC4 回查。** 只读核对[项目源清单](../../project/evidence/group-attribution-ifc-source-manifest.json)对应的 `live-rhino-10500-furniture-groups.ifc`（SHA-256 前缀 `1c97e93d5c6f`）。`OM_Layout` 覆盖 354 个产品、37 个组，37 组成员数都能从关系复算。95 件组成员均有 `Body` 和 `Analysis`，其 `OM_AnalysisRepresentation.OM_SourceGlobalId` 全部等于 `Tag`，均与 IFC `GlobalId` 不同。三个族对应三个不同的类型，但类型都叫 `ChairType`，`PredefinedType` 都是 `NOTDEFINED`，37 件桌族的 `FunctionalRole` 也写成了 `chair`。可按类型身份分族，类别留待核实。文件未提供外墙标记、开洞关系、材料关联或可供区。
4. **后续验收。** 在副本去掉冗余组属性后，组身份、成员和件数应相同。保留关系但去掉项目组标记应只识别为一般组。穿过同一窗的玻璃与框架须分别归因。只改可供区时站位贡献可变，三维交点应相同。观察总量已知且为正时，未决视线仍留在分母里。下界只计确定可见，上界再计未决。优先补能缩小这个区间的材料或部件信息。

**维护规则。** 提议增加任何字段前，先指出缺它会导致哪个具体问题答错、哪条原生路径不能表达、哪个入口实际使用。能由原生关系、几何或上游唯一恢复的值，不另设标签。

**buildingSMART IFC4 手册** · [属性集][pset] · [形状][shape] · [类型关系][type] · [家具类别][furniture] · [组][group] · [轴网][grid] · [空间区域][zone] · [空间引用][ref] · [净空][clearance] · [铺装][floor] · [表面处理][finish] · [墙][wall] · [洞口][opening] · [窗][window] · [门][door] · [材料组成][part] · [门窗玻璃][glazing] · [材料光学][optical]

[pset]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifckernel/lexical/ifcpropertyset.htm
[shape]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifcrepresentationresource/lexical/ifcshaperepresentation.htm
[grid]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifcproductextension/lexical/ifcgrid.htm
[floor]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifcsharedbldgelements/lexical/ifccoveringtypeenum.htm
[finish]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifcstructuralelementsdomain/lexical/ifcsurfacefeaturetypeenum.htm
[type]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifckernel/lexical/ifcreldefinesbytype.htm
[furniture]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifcsharedfacilitieselements/lexical/ifcfurnituretypeenum.htm
[group]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifckernel/lexical/ifcgroup.htm
[zone]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifcproductextension/lexical/ifcspatialzone.htm
[ref]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifcproductextension/lexical/ifcrelreferencedinspatialstructure.htm
[clearance]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/templates/clearance-geometry.htm
[wall]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifcsharedbldgelements/pset/pset_wallcommon.htm
[opening]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifcproductextension/lexical/ifcopeningelement.htm
[curtain]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifcsharedbldgelements/lexical/ifccurtainwall.htm
[window]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifcsharedbldgelements/lexical/ifcwindow.htm
[door]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifcsharedbldgelements/lexical/ifcdoor.htm
[part]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifcmaterialresource/lexical/ifcmaterialconstituent.htm
[glazing]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifcsharedbldgelements/pset/pset_doorwindowglazingtype.htm
[optical]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifcmaterialresource/pset/pset_materialoptical.htm
