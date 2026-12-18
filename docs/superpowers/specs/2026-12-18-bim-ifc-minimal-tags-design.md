# 室内布局分析的 BIM 标注笔记

IFC4 ADD2 TC1 · 持续维护的设计稿。面向建模、导出和读取三端。下文区分现有能力与建议，未改变 IFC 文件或运行行为。

**一件事实只维护一次。** 先用 IFC 对象和关系表达身份与归属，用实际几何判断空间关系。只有这些信息回答不了问题时，才补有依据的属性。同型共性写在类型上，实例只写例外。视域新增 **0 个 OM 标签**，计算结果留在分析侧。

**[Isovist 的常规情况免填，例外才说明](../../project/isovist_3d_visibility_research_note_20261208.md#isovist-defaults)。** 已知是玻璃就默认放行，门按模型姿态计算，自由格直接作为站位。建模者只补充现有信息无法表达、又会改变判断的例外。若连命中的是窗框还是玻璃都无法确认，相关判断保留未知。

## 1. 建模时最少要给什么

| 要回答的问题 | IFC 原生表达 | 还需人工说明什么 |
|---|---|---|
| 是哪一个物件，形状如何 | 具体产品类、`GlobalId`、放置、单位和 `IfcShapeRepresentation`。按模型来源和 `GlobalId` 定位 | 一个物件保留一个实例。视域中家具组目标与遮挡共用成员的 `Analysis`，墙和门窗等用 `Body` |
| 属于哪个型号，是否为桌椅 | `IfcFurniture` 经 `IfcRelDefinesByType` 关联 `IfcFurnitureType`。同型号共享类型，已知类别在类型的 `PredefinedType` 选 `TABLE`、`DESK`、`CHAIR` 等 | 只知道型号也能分族。展示名不用于补分类，实例无须重填类型已给出的类别 |
| 哪几件属于同一个摆放组 | `IfcGroup` 和 `IfcRelAssignsToGroup`。由 `RelatingGroup` 查组，合并各条关系的 `RelatedObjects` | 现有入口要求组的 `ObjectType='furniture_group'`。只标组一次，成员按身份去重。保留多组归属，不按相邻、同名或同型猜组 |
| 楼层、房间、轴网在哪里 | 用 `IfcRelContainedInSpatialStructure` 查构件所属的 `IfcBuildingStorey` 或 `IfcSpace`。轴网用 `IfcGrid`、`IfcGridAxis` | 分析范围可沿用已确认的选墙围合。无需补画一个房间或给轮廓线贴遮挡标记 |
| 视线穿过哪里 | 真实洞口、玻璃部件或其材料，见第 2 节 | 外墙属性可选。普通玻璃不需额外标注 |
| 哪块地面供使用家具 | `IfcRelReferencedInSpatialStructure` 的 `RelatingStructure` 指向有几何的 `IfcSpatialZone`，`RelatedElements` 引用所服务的 `IfcFurniture` | 仅在提供可供区时沿用 `PredefinedType=USERDEFINED`、`ObjectType='OM_AFFORDANCE_ZONE'` 和 `OM_Affordance.Purpose`。前两者共同辨认区域类别，最后一项说明具体用途 |
| 地面哪里有铺装或表面处理 | 铺装用 `IfcCovering` 的 `FLOORING`，局部涂层可用 `IfcSurfaceFeature` 的 `TREATMENT` | [当前表面入口](../../../adapters/ifc_bonsai.py#L1049)对 `IfcSurfaceFeature` 只认 `USERDEFINED` 配已有 `OM_` 值，如 `OM_COLOR_FIELD`。原生涂层仍待接入，勿为兼容重复建面 |

`ObjectType` 是 IFC 字段。`furniture_group`、`OM_AFFORDANCE_ZONE` 和 `OM_COLOR_FIELD` 是工程已用的值。`OM_*` 属性集也属项目扩展。缺少项目约定时，普通组仍是组，普通区域仍是区域。可以独立计算有证据支持的空间分量，无需强行凑出家具组。

<a id="ifc-visibility"></a>

## 2. 玻璃默认放行，例外才遮挡

从眼点到目标按顺序检查三维交点。墙和门窗取 `Body`，家具组取成员的三维替身。穿过空洞、越过矮墙或连续穿过两片普通玻璃，视线都能继续。命中窗框、实墙或家具替身的不透明部分则阻断。门窗混在一个网格里且无法分清框和玻璃时，受影响的视线保留未知。

| 建模情况 | 足够用的 IFC 信息 |
|---|---|
| 独立玻璃板或均质隔断 | `IfcRelAssociatesMaterial` 关联的 [`IfcMaterial`][material]。`Category` 或 `Name` 已明确是玻璃即可。二者是模型文本，无须改名或双填。分解的[幕墙][curtain]按实际板和框求交 |
| 同一[窗][window]或[门][door]有框和玻璃 | `IfcMaterialConstituentSet` 内的 `IfcMaterialConstituent.Name` 与 `IfcShapeAspect.Name` 对应。`Glazing` 对应玻璃，`Lining` 和 `Framing` 对应框。整窗单一材料适用于框，不能据此放行整窗 |
| 墙里开窗 | `IfcRelVoidsElement` 连接墙和 `IfcOpeningElement`，`IfcRelFillsElement` 连接洞口与门窗。墙体已经开洞就直接使用，不能重复扣洞 |

**花窗按实际构造处理。** 花格有几何时，格条挡，空隙通。仅有颜色且能看清对面的玻璃照常放行。确认妨碍直视的磨砂或压花玻璃，按已有 IFC 材料、类型或具体玻璃部件加入分析侧排除清单，清单默认空。同一扇窗仅下半片磨砂时，只排除下半片。局部排除需要模型能区分上下片。

**透射率无需填报。** IFC4 的 [`Pset_DoorWindowGlazingType.VisibleLightTransmittance`][glazing] 和 [`Pset_MaterialOptical.VisibleTransmittance`][optical] 描述法向入射时的透光比例。这两个属性集未提供雾度或磨砂开关。首版不按透射率、色调或镀膜自动阻断，未列出的特殊玻璃会按普通玻璃处理。

**[同一扇花窗，两条视线](../../project/isovist_3d_visibility_research_note_20261208.md#isovist-patterned-glass-case)。** 玻璃中心透射率 60% × 图案膜开孔率 25% = 15%，低于 ASHRAE 189.1-2023 §8.12(c) 的室外观景要求。射线穿过开孔仍可继续，碰到不透明图案才阻断。若已知有图案却无法定位开孔，相关命中保留未知。[标准原文和两项实验](../../project/isovist_3d_visibility_research_note_20261208.md#isovist-glass-threshold)说明了这条规则的适用范围。

**边界沿用已有约定。** 分析轮廓和虚拟补线不挡，线段可出域再入域。可选的 [`Pset_WallCommon.IsExternal`][wall] 为真时按项目约定排除墙体自身，为假时正常求交。缺失时仅凭可靠边界来源确认外墙。排除不改变占据、观察域或独立门窗。

## 3. 一桌两椅怎样建

桌和两把同型号的椅子共 **3 个实例、2 个类型、1 个组**。`IfcGroup` 自身没有几何。移动一把椅子只改它的放置，移出该组只改成员关系。Rhino 来源只在外层 Block 写已有 `OM.Role=furniture_group`，由导出器生成组标记及成员关系。直接在 IFC 建模时只做 IFC 侧的操作。

如果椅子后方需要拉椅空间，就画一块有高度范围的可供区，引用该椅并说明用途。若确由两件家具共用，同一块区域可引用两件。普通 `Clearance` 还可能供维修或通风，不能自动视为人的使用区。缺几何、用途或有效家具引用时记录缺项，不按家具名称补画。

**Isovist 默认与可供区无关。** 只取基础自由空间，全部自由格按实际面积计入，拉椅区也一样。占用格为 0，未知保留。仅预留上游权重接口，除非用户明确要求，否则不启用。即便模型已有可供区或上游另有衰减值，也不自动使用。

**[家具目标与遮挡共用三维替身](../../project/isovist_3d_visibility_research_note_20261208.md#isovist-group-substitutes)。** 一桌两椅各用自己已有的 `Analysis`，不叠加原件 `Body`，不另包整组凸包。瞄准桌面时先看见同组椅背，只要椅背可见部分占正立体角，该组就计一次。组值显示在成员投影上，与地面眼点共用自由面积分母。[计算方法](../../project/isovist_3d_visibility_research_note_20261208.md#isovist-computation)由分析侧负责，无需为目标另建几何或标签。

## 4. 已有 OM 怎样取舍

**方案取舍。** 仅靠 IFC 标准值无法区分普通组和作者指定的摆放组，也无法说明某块净空专供拉椅。逐项复制成 OM 又会让同一事实有两个版本。建议沿用少数已有的用途约定，兼容字段由导出器维护，核实读取依赖后再决定能否停写。

| 现有记录 | 何时使用 | 可以省下什么 |
|---|---|---|
| Rhino 的 `OM.Role`、`OM.IfcEntity`、`OM_TargetFamily` | 分别用于源端分组、[识别产品类和来源族](../../../test/bim/capture_rhino_mcp_source.py#L250) | 导出后直接查 IFC 组、产品和类型关系。旧采集器还参考名字和图层，不能视为已核实的 IFC 类别 |
| `OM_Layout` | `TypeFamilyId` 仍供[形态与尺度入口](../../../scripts/design/group_level/run_group_form_scale_ifc.py#L113)与类型关系交叉核实。原始来源可查导出报告 `source_map` | 无须手抄 `DisplayName`、`GroupRole`、`MemberCount`。`FunctionalRole` 和 `AnalysisParticipation` 不决定透光、占据或遮挡 |
| `OM_AnalysisRepresentation`、`OM_AnalysisProxy` | 前者说明同产品的 `Analysis` 替身，后者用于无法保留多表示的独立代理。由[导出器](../../../test/bim/export_rhino_source_ifc.py#L238)按需生成 | 家具组遮挡按原成员绑定三维替身，每件只选一种路径。`OM_VisibilityPolicy=analysis_only` 只管表示用途，不表示透明 |
| `OM_Affordance`、`OM_Surface` | 需要时取前述 `Purpose` 或表面事实 `Color`（兼容 `Colour`）、`Finish`、`Texture`、`Elevation`、`Slope` | 不要求两种颜色拼法并存。表面描述不代替物理光学数据 |
| `OM_AnalysisPlane` | 仅由 [Bonsai 管理的图纸](../../../adapters/bonsai_analysis_plane.py#L444)记录归属、角色、版本和项目 | 不复制到构件上，不用图纸高度代替眼高 |
| `OM_FunctionSubstitutes`、`OM_PhysicalOccupancy` | [分析场景内部](../../../features/analysis_substitute_discovery.py#L400)按用途绑定替身，核实其完整来源集合 | 不作为 IFC 填表项。占据或趋势用途的授权不转给视线 |

## 5. 读取和验收

1. **先核身份和范围。** 每项事实保留来源对象、类型或部件、原值和单位。对可继承的同一属性，实例明确值优先，缺项再查类型。无效覆盖、同级矛盾、部件对应不唯一时保留原因，不以名称或 OM 副本填空。来源标识、IFC `Tag` 和 `GlobalId` 只通过明确映射连接。
2. **再查现有入口。** [通用适配器](../../../adapters/ifc_bonsai.py#L52)只接收 `OM_Layout.Role` 这一项布局属性，组关系、表面和可供区另有专门逻辑。[现场采集](../../../adapters/blender_analysis_capture.py#L588)保留更完整的属性集。当前尚缺面到材料的可靠映射。先核对同一对象在两个入口的结果，再决定哪些自动导出项能退役。
3. **用指定 IFC4 回查。** 只读核对[项目源清单](../../project/evidence/group-attribution-ifc-source-manifest.json)对应的 `live-rhino-10500-furniture-groups.ifc`（SHA-256 前缀 `1c97e93d5c6f`）。`OM_Layout` 覆盖 354 个产品、37 个组，37 组成员数都能从关系复算。95 件组成员均有 `Body` 和 `Analysis`，其 `OM_AnalysisRepresentation.OM_SourceGlobalId` 全部等于 `Tag`，均与 IFC `GlobalId` 不同。三个族对应三个不同的类型，但类型都叫 `ChairType`，`PredefinedType` 都是 `NOTDEFINED`，37 件桌族的 `FunctionalRole` 也写成了 `chair`。可按类型身份分族，类别留待核实。文件未提供外墙标记、开洞关系、材料关联或可供区。
4. **后续验收。** 去掉冗余组属性后，组身份、成员和件数应相同。去掉项目组标记后应只识别为一般组。没有透射率的玻璃也能看穿，加入排除清单后只挡命中的那一片。只改可供区域时，默认站位、交点、分母与两个分量应完全相同。观察总量已知且为正时，未决视线仍留在分母里。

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
[material]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifcmaterialresource/lexical/ifcmaterial.htm
[glazing]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifcsharedbldgelements/pset/pset_doorwindowglazingtype.htm
[optical]: https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/schema/ifcmaterialresource/pset/pset_materialoptical.htm
