# G5 三项验证与适用范围

本轮接通轴网方向、形态尺度、路径距离三个入口。接口见[架构说明](../../software-architecture.md)，约束见[证据包通用规范](../../superpowers/specs/2026-10-30-evidence-package-minimal-standard.md#ifc-facts-and-tolerances)。以下实测数字只描述本次输入。

## 换模型时怎样用

- 采集时沿用 IFC 原生轴网读取。无声明、未采集、声明损坏与可用轴网分别记录。旧采集未携带轴网时需重采。单网可自动选择，多网要求明确选择。保留声明失败原因，拒收被修改的传输数据。只读方向，Scene Grid 位置评价悬置。
- 形态尺度使用原件的类别枚举、类型关系和已有的族属性。可提供经相同 IFC 摘要核实的族类别映射。此模型依赖已有映射，不能把桌椅分类直接移用到别的模型。类别冲突或缺失时保留原因。复用同一 Analysis 几何，按用途分别验证资格。切换确认区域后，旧事务不能再把资料写入当前缓存。
- 家具外接框候选长宽用 `FormScaleRecipe.dimension_tolerance_m` 比较，默认 1 mm，可显式覆盖。这个值是项目起点。它能容纳本例 3 张近方桌的亚微米差异，也可能使近方形单件的长轴不唯一。保留原始测量。整组方向由 Trend 提供。几何内核的拓扑重试、面积判断和来源校验均独立。
- 距离可接入当前 Free Space。使用同一模型存储位置或同一内容缓存目录，保持平面、确认区域、支撑、采样、占用模式、高度、容差一致。共享数值后再核验当前来源。拒收过期引用。保留直线距离、原始路径距离和各自的来源。

```python
from adapters.current_distance_source import CurrentFreeSpaceDistanceSource
from features.cache_store import CacheStore

# Use the same sampling and storage as the upstream Free Space computation.
source = CurrentFreeSpaceDistanceSource(
    sampling=sampling, support_binding=support_binding, store=CacheStore(distance_dir),
    cache_directory=free_space_dir,
)
owner.distance_source = source
runs = source.run_distance_ports(current_owner=owner)
```

## 实测范围

`live-rhino-10500-furniture-groups.ifc` 的 SHA-256 为 `1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`。B4 确认域 207.2409 m²，37 组、95 件成员与前次一致。重新采集产生新的相机标识。原点、基底和轴线端点与参照一致。使用 0.5 m 格距、中心点占用、全高投影及已核实的楼板支撑。

| 输出 | 真实模型结果 | 如何读 |
| --- | --- | --- |
| 轴网 | 1 套、U 向 3 条、V 向 6 条。37 组主轴偏角约 0.002°–38.259°。Scene Grid 逐组读数与上游一致 | 越小越贴近轴网方向 |
| 类别数量与配对形态尺度 | 各 666 对确定读数。两项整组重复度各 37 个值 | 整组读数越高，重复程度越高。配对原分数另存 |
| 距离 | 666 对直线距离和 666 对路径距离。逐对核实两端接入长度与格网段之和 | 路径是离散近似，含质心到接入点的偏移。图中另列到其余 36 组的算术平均值 |

成员对明细仍保留部分状态。2,298 个同类组合有尺度比和形态读数，2,088 个异类组合按规则不比较。232 对组的组成比较缺可靠类型或变体。此次未向 Form 提供可选的距离上下文，保留 `not_available`。这些明细各有独立语义。

历史 Isovist 的 1,025 格只用作对照。数值、状态、来源及说明与本次全部一致，576 格自由、243 格占用、206 格域外。按原值比较时，格子支撑记录均含不同的相机身份。仅在对照中分开比较相机身份，其余支撑内容 1,025 格均相同。生产校验保留完整身份。

## 缓存与验证边界

工作目录下的 `outputs/design/g5_repair/atlas/index.html` 为本轮交互图，同目录保留 `groups.csv`、`pairs.csv` 和 `manifest.json`。核验只比较可解释的输出、状态和来源，执行时间与命中标志单列。`run01` 是同一真实事务的两轮读取。确认后复用当前快照，每个包入口重新检查采集、模型和快照。第二轮重新构造距离来源。

两轮的组值、组对值和路径分段一致。轴网、场景关系、形态原始与加工输出、直线和路径均命中。占用与寻路计算各从 1 次降到 0 次。距离整段仍从约 590 秒降到约 411 秒，计时含准备、核验、读写及对照。尚未分解各部分耗时。

实模使用首轮集成版本。复审后追加了重复轴声明处理、切换范围时的并发保护、无支撑场景的顺序一致性及旧发布验证。这些分支使用独立小模型、并发和异常输入复测。实模有支撑且轴网有效，不能覆盖所有分支。历史层级重放的旧输出相等断言在未改动代码和本轮工作区均失败。未完成全仓验证。G5 继续保留真实域外、洞、跨界等未覆盖情况与整包验收。
