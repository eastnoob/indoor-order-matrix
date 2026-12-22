# 证据包如何输出场 · 2026-12-23

**先把每个包测到的事实读完整。** 固定场景、分析范围、目标类型和通道后，按目标身份取到数值、方向、区间或缺值原因。一个量一张场；两个有独立含义的量可以并排显示。改变选中对象只查记录。这里没有把各包合成布局分数。

## 暂存的观察点问题

“可见一致度”是之前讨论时提出的设想，目前没有任何证据包发布它。它想问：人在某处能同时看到几组家具时，这些组之间的关系是否符合某种组织假设？例如，同样能看到三张桌子，三张平行和一张转了角度，**看到的数量**相同，**方向关系**不同。已有方向包能描述方向，但用谁作参照、只比较看得见的部分还是整组，以及只有一组可见时如何解释，这些问题都没有定论。直接把几个读数平均会加入额外假设。

Isovist 的 `direct_sight_coverage` 回答的是：**合格观察区域中有多大比例能看见目标 T**。它按观察位置的代表面积计算。若合格面积为 10 m²，其中看得见 6 m²，另有 2 m² 未决，则覆盖率在 0.6 至 0.8 之间。这不是目标表面被看见了多少，也不能倒过来当作从某一点看出去的全部内容。一组仅露一角和大面积露出都可能被判为可见。

“可见支持量”和“可见一致度”暂留[研究讨论](../grouping-goal-alignment.md)。如果以后需要，先明确观察域、首个可见表面、方向份额、共享成员去重、未决范围以及候选组织关系。Stage A–D 的候选证据与归属强度尚不能提供这套映射。本次不建观察点包，不改 Isovist 的 `F(T)`，不添加这两项主读数。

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

本机留存 `run_v4_eight_neighbor` 的历史选区为 **S3**。网格 202 × 121，间距约 0.10 米，路径使用八邻域。`input_bundle.json` 摘要前缀 `28e5304317ef`，Free Space 引用 `a22de58adc39`。对照前已核对分析平面、选区、原组投影和坐标偏移。直线和路径的 666 对读数分别与历史原始记录逐对核对，数值、单位、状态均一致。它与后续计划使用的 B4 选区不同，不能混用二者的路径、参照或缓存。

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
- 更大范围的回归在开发期间启动，不能替代冻结版本验收。截至已记录的 3,312 项进度，12 个失败用例在 `bad02393` 也能复现。恢复按原摘要核对的 19 份历史距离实验文件后，相关 3 项单独复测通过。其余涉及旧实现指纹、旧缓存迁移和层级回放；历史层级通道与旧存档的对比仍未通过。完整运行的日志与这些对照单独保存。
