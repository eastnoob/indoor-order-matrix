# 证据包如何输出场 · 2026-12-23

**先把每个包测到的事实读完整。** 固定场景、分析范围、目标类型和通道后，按目标身份取到数值、方向、区间或缺值原因。一个量一张场；两个有独立含义的量可以并排显示。改变选中对象只查记录。这里没有把各包合成布局分数。

## 全包检查与运行

[文件入口](../../../adapters/ifc_evidence_preflight.py)覆盖下表 11 类工作，距离拆为直线与路径，合计 12 项。任一红灯阻止**全部**计算和缓存读取。黄灯附建议，运行时保留实际使用的替代来源或未决原因。每项检查只对列出的对象和用途有效。灯色不参与场值。详见[设计](../../superpowers/specs/2026-12-23-ifc-evidence-preflight-design.md)和[实施记录](../../superpowers/plans/2026-12-23-ifc-evidence-preflight.md)。

在项目根目录运行以下命令。`--intended-domain` 指向这份 IFC 的确认清单，旁边需有 `confirmed_domain_result.json`。缺少确认区域时仍可查看源文件问题。若有多套轴网或多块候选支撑楼板，用 `--grid-id` 或 `--support-id` 指定相应的 GlobalId。

```powershell
pixi run --as-is python -X utf8 -m scripts.design.group_level.check_ifc_evidence room.ifc --intended-domain confirmed_domain_manifest.json --spacing-m 0.5 --eye-height-m 1.5 --text checklist.txt --json checklist.json
```

退出码 `0` 表示允许整批运行，`1` 表示检查完成且有红灯，`2` 表示检查或命令未完成。文本合并同类行。JSON 的 `items` 是原始明细，`groups` 是合并展示，`counts` 按原始记录计数。界面可按 `packages` 和 `objects` 筛选，整体状态始终取全量 `can_run`。文件命令只检查。实际执行使用同一套输入选项，每次重新核验文件。

```python
from adapters.ifc_evidence_preflight import run_ifc_batch

batch = run_ifc_batch("room.ifc", intended_domain="confirmed_domain_manifest.json",
                      cache_directory="outputs/ifc-batch", spacing_m=0.5, eye_height_m=1.5)
print(batch.report.to_text())
if batch.status == "completed":
    grid = batch.outputs["grid"]
    direction = grid["processed_output"]
elif batch.status == "failed":
    print(batch.error)
```

`blocked` 表示预检拦截，`failed` 表示启动后出错，两者都不交付部分场。Axis、Hierarchy、Form、Grid 和两种距离分别核对加工结果。缺少有效方向、只有一个组、两组不可达等测量结果仍保留包内的缺值原因。

[小型 IFC4](../../../test/test_ifc_evidence_jobs.py)实测经过两次完整调用，整高占用只计算一次，Isovist 和路径共用同一份 Free Space，49 个格心中 2 个占用，47 个站位。缺轴、弯折轴、缺 Scene Grid 执行函数或缺 Grid 方向加工函数时，所有包启动次数为零。成员同时属于两个组时，保留两份组关系，实体只计一次。独立占用替身与支撑板混合覆盖、几何误绑、原件回退和修复后恢复首选表示另有回归。

### 当前实模清单

本机 [可筛选清单](../../../outputs/design/ifc_preflight_20261223/checklist.html) · [文本](../../../outputs/design/ifc_preflight_20261223/checklist.txt) · [JSON](../../../outputs/design/ifc_preflight_20261223/checklist.json)。源文件 `outputs/full-rhino-ifc-2026-09-23/live-rhino-10500-furniture-groups.ifc`，确认记录 `../order_analyzer_group_distance/outputs/design/group_distance_ifc/domain_correction_inspection/confirmed_domain_manifest.json`。本次重验了 S3，面积约 207.241 m²，整高占用，格心间距 0.5 m，眼高 1.5 m。文件入口通过，0 红、22 黄、903 绿，共 925 条，按阶段与原因合并为 26 行。37 组、95 件家具、9 根轴线。95 份 Analysis 均通过 Trend、Form 和视域检查，354 份 Body 通过占用几何核对。站位的实际占用另排除作为支撑和边界的物件。

| 需要关注的事实 | 本次处理 |
|---|---|
| 11 面墙无明确 `IsExternal` | 保留受影响的视线未决。可补充实例或类型属性。 |
| 5 个门窗相关对象的框与玻璃对应不明确 | 保留局部光学状态未决。核对部件与材料绑定。 |
| 95 件家具原生类别未识别 | 按该文件版本已核实的族映射取得 58 把椅子、37 张桌子。文件变化需重验映射。 |
| 3 面参与围合的墙无法证明接触处的高度 | 原墙及接触段已核实，Local Trend 记录高度缺值。另有 3 面未用于此次围合，5 面局部高度有依据。 |

墙与门窗同时出现在源文件和视域输入中。黄灯数按检查记录统计。实模检查期间补充的直线参照与精确高度核验另对同一 IFC 全部 9 根轴线和 95 件家具复核，参照适用，源面高度与三角化高度逐件相等。实模仅做预检，整批计算由小型 IFC 验证。实现 `ab9ca91e` 的相关回归合并去重后 639 项通过，含在主目录和既有历史样本中补跑的 19 项。旧缓存指纹断言 `test_legacy_profile_pins_real_current_implementation_bytes` 在基线也失败，保留原有版本约束，未放宽历史缓存复用。

本轮决定将“可见一致度”仅留作研究笔记，暂不实现。观察侧按站位读取现有视线关系的设想也留在下节，Isovist 仍发布现有覆盖率。

实模核对使用 `outputs/design/g5_luna/formal_acceptance_v2/input_manifest.json` 指定的 IFC 和 `native_fresh2` 采集。源文件、采集回执和采集内容的 SHA-256 已逐级核对，前缀分别为 `1c97e93d5c6f`、`d7725951eb08`、`2d961f3369db`。

- [文件直读](../../../adapters/ifc_bonsai.py)还原了 `#17` 的一套轴网，U 轴为 3、2、1，V 轴为 F、E、D、C、B、A。每根轴线有两个端点，放置可靠，原始长度按 0.001 换算为米，轴网读取未报告未决项。
- Bonsai 的 `capture.json` 里有相同 GlobalId 的 `#17` 对象，状态为 `missing_geometry`。采集未保存 `authored_grids` 和 `authored_grid_axes`，[场景还原](../../../adapters/bonsai_live.py)也没有传入这两项。[当前 Grid 入口](../../../features/current_scope_entry.py)需要这些记录。此前 `group_ports/packages/cold` 下 Grid 未取得参照，Scene Grid 随之缺少上游结果。

当前文件入口已接通轴网、Form 类型与替身、同范围 Free Space 交接。未来接入 Blender 现场时要在现场采集及场景还原中逐项核验，避免磁盘版本覆盖未保存的修改。之后的[实模验收 G5](../../superpowers/plans/2026-10-26-group-attribution-evidence-field-implementation.md#confirmed-region-scope-gate-20261202)仍需在指定范围核对每个场的首次计算、重启读取、缺值原因与原始引用。

### 实模验收前的范围和墙高复核

B4 是围合流程，S3 是该流程给出的候选区域。本次预检所用的确认记录、[G5 保存的确认记录](../../../outputs/design/g5_luna/formal_acceptance_v2/cold/owner/domain_confirm.json)和[先前的墙高对照](../../../outputs/design/evidence_reuse_ifc/scope03/current/domain_confirm.json)均选中 S3。三者的平面原点与基向量一致，轮廓对称差面积为 0，面积均为 207.24092382549588 m²。相机标识和确认记录不同，仍须分别核对来源、请求和缓存。

[八面墙的对照记录](../../../outputs/design/ifc_preflight_20261223/wall-contact-audit.json)把本次 IFC 原件的整高投影与[历史记录](../../../outputs/design/evidence_reuse_ifc/scope03/wall_facts.json)中同一原墙的 B4 实体剖面接触线逐一比对。该次历史测量在八面墙上均取得 4.5 m。当前五面绿灯墙与各自的历史接触线均有正长度相交。另三面黄灯墙均无交段，最小间隙分别约为 0.000012、0.000095、0.000763 mm。这与确认轮廓和原件坐标的存储精度差异相符。历史接触线只用于诊断，不能据此补写当前高度或改变灯色。

三处原墙面的横向坐标分别是 0.3、5.15 和 25.3 m。分别转为单精度后与 S3 边界坐标逐一相等。对照试算固定历史剖面接触段的纵向区间，用当前 IFC 原件三角面和 `_triangle_height_extrema` 测量。沿 S3 边界均取不到高度，仅把横向坐标换回原墙面后三者均为 4.5 m。另将接触线向墙外移动 1 mm 作反例，三者均取不到高度。1 mm 只用于生成反例。此项试算没有核验当前全链条的逐段对应，未改预检和测量规则。

下一步在文件入口按原墙身份和当前剖面追溯每一段接触线，验证可否从保存的坐标还原到唯一的原墙面。存在真实间隙、多个可能对应面或证据不足时保留未决。黄灯允许整批运行。用独立目录运行 12 项，重启后逐场核对目标、单位、值或区间、缺值原因及来源，在同一底图上按各自目标展示。单独记录黄灯实际影响的读数。

## 暂存的观察点问题

“可见一致度”是之前讨论时提出的设想，目前没有任何证据包发布它。它想问：人在某处能同时看到几组家具时，这些组之间的关系是否符合某种组织假设？例如，同样能看到三张桌子，三张平行和一张转了角度，**看到的数量**相同，**方向关系**不同。已有方向包能描述方向，但用谁作参照、只比较看得见的部分还是整组，以及只有一组可见时如何解释，这些问题都没有定论。直接把几个读数平均会加入额外假设。

Isovist 的 `direct_sight_coverage` 回答的是：**合格观察区域中有多大比例能看见目标 T**。它按观察位置的代表面积计算。若合格面积为 10 m²，其中看得见 6 m²，另有 2 m² 未决，则覆盖率在 0.6 至 0.8 之间。这不是目标表面被看见了多少，也不能倒过来当作从某一点看出去的全部内容。一组仅露一角和大面积露出都可能被判为可见。

“可见支持量”和“可见一致度”暂留[研究讨论](../grouping-goal-alignment.md)。如果以后需要，先明确观察域、首个可见表面、方向份额、共享成员去重、未决范围以及候选组织关系。Stage A–D 的候选证据与归属强度尚不能提供这套映射。本次不建观察点包，不改 Isovist 的 `F(T)`，不添加这两项主读数。

### 哪些关系值得按站位补充

**建议把“同一站位能同时看见哪些组”放在 Isovist（`.6f`）的观察侧查询里。** 固定目标查覆盖率用现有 `direct_sight_coverage`，固定站位查可见组用同一份 `sight_relations`。要看方向时，由下游查询按可见组对读取 Axis Potential（`group-axis-potential`）已有的 `axis_angle_gap`。如果将来要判断某个候选组织是否与所见关系相符，判据由该组织的评价规则提供。仅查询共视无需引入方向包或新证据包。

**建议在观察点场里保留从同一站位可以看见哪些组，以及这些组之间已有的几何关系。** 只看覆盖率和可见组数会丢失这个区别。以下是用现有函数核算的合成对照，两个站位各代表 1 m²，A、B 的整组主轴均为 0°，C、D 均为 90°，视线状态全部确定。

| 视线记录 | 站位 1 可见 | 站位 2 可见 | 四组各自的覆盖率 | 两个站位的组对主轴夹角 |
|---|---|---|---|---|
| 甲 | A、B | C、D | 均为 50% | 0°、0° |
| 乙 | A、C | B、D | 均为 50% | 90°、90° |

计算用的是合成视线表，未模拟房间遮挡。核算时用 [`recompute_isovist_field` 和 `sight_relation`](../../../features/isovist_field.py) 分别读取目标覆盖率和逐站位视线，再从 [`build_axis_relation_records`](../../../features/group_axis_potential_field.py) 取出相应组对的 `axis_angle_gap`。若只要求平行，甲符合、乙不符合。若允许平行或正交，两者都符合。夹角可以直接报告，“一致”取决于具体的组织假设。

现有 [Isovist 原始发布](../../../features/isovist_evidence_package.py)已在 `sight_relations` 的 `observation.relations` 内保留逐站位记录。建议按同一场景、选区、原组成员和测量条件核对来源，在每个采样站位查询两端均确认可见的无序组对，每对保留一次。可以按组对单独查看它在哪些位置同时可见，点选位置则列出组对和各自的夹角。一个格子内的不同站位要分别查，以免把在两处各看见一组误报为同处可见两组。

有一角可见就可能得到该组的可见记录，因此夹角描述两组的整体几何，不能证明观察者看清了方向。同一站位确认可见的组不足两组时标明“暂无确认可比较的组对”，视线未决和主轴未定义分别保留原因。这个查询无需先估算可见面积或指定角域份额。以上为设计建议，尚未发布逐站位的组对场或综合评分。

## 现有两种出口怎样连到场

直接场：原始发布 → 按目标类型和通道读取。加工场：原始发布 → 显式选择加工配方 → 用同一原始发布核对后读取。`field` 是对已有记录的读取方式。`derived_from` 可以逐条回到原始记录，多个场可共用证据。只有包声明了真实依赖才跨包读取，例如 Free Space → 路径，Trend → Axis，Grid → Scene Grid。

| 项目 | 入口与输出 | 场如何解释 |
|---|---|---|
| Free Space | `run_free_space_package` → `free_space` | 直接取格子的自由、占用、未知和域外状态。自由不等于可通行。 |
| Isovist | `run_isovist_package` → `direct_sight_coverage` | 按 `free_space_cell` 和 `furniture_group` 分别读取覆盖率及界限。 |
| Trend Alignment | `run_group_trend_alignment_package` → `overall_group_axis`、`layout_axis` | 整组方向与成员排列方向各自保留角度、周期和未定义状态。 |
| Local Trend | `run_group_local_trend_package` → `combined_A`、`combined_B` | 局部平行与局部平行或正交分开读；家具、墙体等参照仍能回查。 |
| Distance | `run_distance_fields` → `mean`，按需 `relative` | 直线和路径各选一次。完整均值以米表示；相对值按本端口的全组中位数换算。 |
| Axis Potential | `run_group_axis_potential_package` + `build_group_axis_repetition_processor()` | 方向重复 `axis_direction_repetition`，原始轴支持另查。 |
| Hierarchy | 同一 Axis 入口指定 `scene_namespace` + `build_group_field_hierarchy_processor()` | `mean_family_alignment` 与 `effective_family_count` 是两个场。 |
| Form + Scale | `run_group_form_scale_package` v7 + `build_group_form_scale_repetition_processor()` | `category_count_repetition` 与 `whole_group_form_scale_repetition` 分开读。 |
| Grid / Frame | `run_group_grid_alignment_package` + `build_group_grid_alignment_processor()` | `paired_direction_deviation` 是双偏角偏差，越小越对齐。保留局部覆盖与单独的位置描述量。 |
| Scene Grid | `run_scene_grid_relation_package` → `scene_grid_relation` | 场景关系追到 Grid 的角度和覆盖，方向场只读同一份 Grid 结果。位置评价悬置。 |
| Geometry Relation | `build_group_geometry_relation_envelopes` | 成员间距、接触与交叠的审计入口。没有独立组级场。 |

[共用读取函数](../../../features/evidence_field_reader.py)一次取一个通道、一个目标类型。传入的 `freshness` 必须来自已核验的包结果。加工失败、原始内容错配、请求不存在的场都会报错。过期时只有审计信息，`channel` 为空。不要把 `target.id` 当作跨类型通用键，Isovist 两类目标即使同名也有不同的 `target.identity`。

```python
from features.evidence_field_reader import read_evidence_field

# 已核验的 Isovist 原始发布；取地面时只需更换目标类型。
groups = read_evidence_field(isovist.raw_output, channel="direct_sight_coverage",
    target_kind="furniture_group", package_freshness=freshness)

# 对已启用双场的 Form v7，读另一层时只替换通道名。
shapes = read_evidence_field(form["raw_output"], processed_output=form["processed_output"],
    channel="whole_group_form_scale_repetition", target_kind="furniture_group",
    package_freshness=form_freshness)
reading = shapes[group_identity]
# 读取 reading.effective_status；若 reading.channel 可用，再看 observation、scale 和 derived_from。
```

## 距离的四种读法

[原始入口与复用](../../../features/group_distance_output_ports.py)按 `port` 选择 `euclidean_distance` 或 `path_distance`。路径是两端质心接入偏移加所选离散自由空间路线的长度。只读直线不请求寻路。读取路径时核对采样、通行参数和所依赖的确切 Free Space 发布；当前场景另由 owner 核验范围与输入。旧数据回放不等于当前模型验收。

1. `include_mean=True` 默认得到 `mean_euclidean_distance_m` 或 `mean_path_distance_m`。每组到其余原组的距离取平均，分母固定 `N−1`。每对只给两端各贡献一次。单组无同伴，保留无值原因。缺测、不可达或只有条件性距离时两端均值为空，其他组仍可能有值。已测零米保留为零。
2. `include_relative=True` 另取 `group_relative_euclidean_proximity` 或 `group_relative_path_proximity`。全部组均值完整时，以它们的中位数 M 为共同参照，取 `M/(M+Dᵢ)`。三对距离 2、4、6 米得到 3、4、5 米和 `4/7、1/2、4/9`。中位数为零或不完整时，全场相对值留空。单独请求相对值可传 `include_mean=False`。这与 Axis 使用的组对接近度是两套不同读数。

均值引用本组所有相关组对，换算后的相对值引用该端口所有组对。两种读法共用一份原始发布和一次按需汇总，不把上一次的加工值当成原始事实。两种缓存独立；读取时核对确切来源。相对值按 `group-relative-proximity-shared-lineage/v1` 保存一份共同引用和成员来源，恢复后逐行仍能查询全部依据。

## 实例：S3 的两层距离

本机留存 `run_v4_eight_neighbor` 的历史选区为 **S3**。网格 202 × 121，间距约 0.10 米，路径使用八邻域。`input_bundle.json` 摘要前缀 `28e5304317ef`，Free Space 引用 `a22de58adc39`。对照前已核对分析平面、选区、原组投影和坐标偏移。直线和路径的 666 对读数分别与历史原始记录逐对核对，数值、单位、状态均一致。本次预检使用 0.5 米格距，确认记录和采样条件须按本次输入核对，不能直接沿用历史路径、参照或缓存。

| 到其余 36 组的平均距离 | G01 | 最小值 G19 | 中位数 | 最大值 G06 |
|---|---:|---:|---:|---:|
| 直线（米） | 6.288 | 5.200 | 6.746 | 9.277 |
| 路径（米） | 6.802 | 5.577 | 7.263 | 9.805 |

G01 两个平均距离相差约 0.514 米。相对值的 0.5 则分别指 6.746 和 7.263 米。要看绕行差异，直接比较米值。图号只在这批数据内按原组 ID 排序，跨批次对照需重新核对原组、完整成员、选区和测量条件。

本机回放目录 `outputs/design/field_chain_20261223/`：

- [逐组表](../../../outputs/design/field_chain_20261223/group-distances.csv)和[图面](../../../outputs/design/field_chain_20261223/distance-fields.png)使用同一份图号映射。逐组表按原组分别列出直线和路径的均值、相对值及状态。
- 在[原始组对表](../../../outputs/design/field_chain_20261223/pairs.csv)按组 A **或**组 B 筛选图号，能找出该组全部 36 对。相对值的参照须保留全体 666 对。各列的原始发布、加工身份、单位和摘要可从[来源记录](../../../outputs/design/field_chain_20261223/group-distances-evidence.json)查到。
- 打开整场要做来源核验，尤其是这份历史路径原始记录有 229,650,534 字节。应用应在范围及来源有效期间持有 `read_evidence_field` 返回的映射，点选只用 `field[identity]`。切换场景或改变测量条件后重新走当前入口。不要为每次点选重开整份历史发布。

## 验收记录

- 现有[全场定义](global-single-field-design.md)和逐包合同作为需求依据。本轮复核出口含义、来源、缺测、重启读取与目标切换；同一实模的 G5 图册和现场选区是后续验收，不能用小场景代替。
- [直接场](../../../test/test_evidence_field_direct.py)、[加工场与 Scene Grid 引用](../../../test/test_evidence_field_processed.py)、[按目标读取与过期处理](../../../test/test_evidence_field_reader.py)均使用真实包的类型和发布入口。Geometry Relation 保留成员级审计。
- [4×4 房间](../../../test/test_group_distance_path_field_source.py)使用实际选区确认、采样及寻路。障碍物切到格角时，按格心和按自由连通片判断，A–B 分别为 3 米和 5 米。错引用、上游缺失、错绑组对时拒收。全高度旧版与当前登记均需覆盖。
- [共享计算](../../../test/test_distance_shared_registration.py)和[存储回读](../../../test/test_group_distance_relative_storage.py)核对两端口、未决状态、单项损坏、独立引用和旧组对格式。合成 37 组共用少量成员、666 对的单次试算中，直线相对值的视图 JSON 为 181,413 字节，展开后为 5,194,436 字节。仅比较该视图，不代表实际 IFC 整包体积。
- 工作区 `default`，`D:\PROJECTS\understandOtherPackage\order_analyzer`，基线 `bad02393`，开始时 `vtnyqwrq / 38737a02`，由主代理负责本地版本。原版本对照工作区 `.worktrees/field_chain_baseline/order_analyzer`，`ymkonptx / 21a5e611`。本机 `outputs/design/field_chain_20261223/` 保存变更、文件摘要及独立验收记录。
- 独立复核对冻结的 14 份实现和测试文件核对摘要，10 个测试文件 239 项通过。额外交换两个路径来源，旧版在加工时拒收，当前版在原始解码时即拒收。原始值、未知、部分、过期分别核对。图面对照使用同一原组投影和同一米制色标，独立复核检查两图中共 74 处编号和填色，不为原组之间的空间插值。
- 另开进程从四份已保存的加工发布取数，核对 148 条读数、状态和每条组对引用。均值与独立复算的最大绝对差为 `1.78 × 10⁻¹⁵ m`，相对值为 `1.12 × 10⁻¹⁶` 以内。来源表保留发布的中位数。交付图与由历史组对独立复算的对照图像素一致（`delivery-check.log`、`draft-independent.log`、`delivery.sha256`）。
- 同一次历史样本，双配方入口首次运行直线约 68 秒、路径约 1,407 秒，另开进程禁止重新生产原始记录和求均值后，分别约 39 和 739 秒。计时仅含 `run_distance_fields_from_retained_facts`，不含后续展开、逐条验证或导出；本机同时运行回归测试，不能据此推断当前版实模速度。
- 更大范围的回归在开发期间启动，共 5,227 项通过，43 项跳过，14 项失败。14 项在 `bad02393` 均能复现，包括围合区域的孔洞计数和内嵌墙环面积。恢复按原摘要核对的 19 份历史距离实验文件后，相关 3 项单独复测通过。其余涉及旧实现指纹、旧缓存迁移、层级回放和围合区域。完整运行和基线对照见本机交付目录的 `order-field-suite-20261223.log` 与 `order-field-baseline*.log`。这次运行不能替代冻结版本验收。
