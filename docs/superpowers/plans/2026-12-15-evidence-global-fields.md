# 第三项复核 · 全场读数实施计划

> **For agentic workers** — use `superpowers:executing-plans` or `superpowers:subagent-driven-development` to implement one task at a time. Track progress with the checkboxes below.

**Goal** — 修正两处容易误读的结果，给 Distance、Form + Scale v7、Axis Potential 增加四个逐组可读的全场指标。

**Architecture** — 每个包保留原始证据。新增指标只通过 `EvidencePackage.process_output` 调用显式配置的 `EvidenceOutputProcessor`，从同一次发布读取原始记录，按原家具组输出。每项都能单独验收和回退。

**Tech Stack** — Pixi 锁定的 Python 3.12、标准库、现有 `field_core` 与缓存、pytest、JJ。

**Spec** — [逐场定义、算例及缺证规则](../../project/evidence/global-single-field-design.md) · [第三项复核的两个反例](../../project/group-evidence-design-index.md#第三项复核--换一个目标参照和权重会变吗) · [证据包标准](../../project/evidence/evidence-package-structure.md)

## 本地验收结果

三包的四个场已通过独立复核。主目录两批定向测试分别通过 411 项和 24 项，共 435 项。三组受控场景通过正式入口取得 12 条读数，切换目标与缓存读回保持一致。[37 组历史回放](../../project/evidence/global-single-field-design.md#四场的接入与验证)的 148 条读数逐一复算，最大绝对差 `1.11e-16`。本轮未重提 IFC，未运行全库测试。

| 工作 | 已确定的语义 | 已接入的处理 |
|---|---|---|
| Axis 支持者 | 只有参考组自身提供正支持才标 `anchor_only` | 修正身份判断和精确垂直的浮点残值，隔离旧缓存 |
| Local Trend | 保留已有局部适配值，缺失参照时显式报告范围 | 从已有诊断补全图面和摘要，保留 A、B 现有公式 |
| Distance | 到其余所有组的平均质心直线距离，单位 m | 输出一个均值，验证组对转为单组后能安全保存、读回 |
| Form + Scale | 区分构成重复与整套重复，空桌只重复整套的一部分 | 同一处理器分别发布 `mean(J)` 和 `mean(J × P)`，保留 v7 试验量尺 |
| Axis Potential | 方向图体现全场重复规模，角差连续起作用 | 采用 `mean(1 − sin δ)`，保留清晰度说明及原有支持矩阵 |

用户已确认各指标要表达的现象。`J × P` 和 `1 − sin δ` 是本轮选用的工程量尺，已验证算例，尚无感知标定结论。两个 Hierarchy 场沿用[已验收方案](2026-12-15-hierarchy-global-fields.md)。[轴网位置评价悬置](2026-10-26-group-attribution-evidence-field-implementation.md#当前-checklist-之外的远期规划2026-11-23)。Grid 方向 D 和 Geometry Relation 审计维持原范围。第四项重复计算、性能和库复用另行复核。

JJ 基线为 `codex/global-fields-before`（`b2eaecc3`）。按下列任务顺序，主目录的独立提交为 `b7ee1171`、`b3db76cf`、`96470952`、`ef042b45`、`828de2f2`，跨包验收为 `a1ecfa04`。如需回退，先处理跨包测试及依赖原始版本的方向重复，再撤对应功能。原有索引笔记未纳入。

## Global Constraints

- 固定当前确认域、平面、原组清单、指标及参数。按 `(target.identity, channel)` 查询，切换目标只改变读取。一个场允许多处同值。工程内的标签只用于计算结果，不写入 IFC。
- 处理器默认关闭。保留各包现有入口与关闭行为，显式启用时只从 `processed_output` 读新增场。原始证据、既有处理器及其读数继续可用。加工仅引用本次 raw 内的 `EvidencePackageChannelReference`，记录单位、状态、来源、分母和覆盖。
- 对每组固定应比较的其他组数，排除自身。优先使用发布中的完整清单，不能从幸存的组对反推。每个无序组对只读一次，分别计入两端。重复、外来端点、自配对和跨平面输入拒绝。缺测仅影响依赖它的读数。共享原成员保留身份和依赖说明，无法分离时不能声称独立复现。
- 既有核心校验禁止把缺失的 raw 引用加工成可用数值。缺证时 `observation=None`，仅将可证明的 `[lower_bound, upper_bound]` 放入 `provenance`，保留 `partial` 或缺值原因。无比较对象为 `not_available`，不补零、取中点或缩小分母。参照缺失与已知零分开。
- 执行前读项目记忆、架构和开发标准，核对本机 `jj help`、`jj --ignore-working-copy status` 与父提交。使用独立 JJ 工作区或逐路径提交，记录每步父提交和验收提交。保留既有笔记及其他未提交改动。各任务同步 `docs/software-architecture.md` 与设计笔记，按 `AGENTS.md` 写英文文档字符串和关键步骤说明。回退时只撤对应变更，依赖项逆序处理。

## Review Focus

1. 唯一正贡献者是其他组，或者只差极小角度才垂直。两者都不能误报仅自身支持。见任务 1。
2. 参照缺测和已知零权重会让同一个均值有不同解释。见任务 2。
3. 原始目标是组对，加工目标是单组。缓存必须拒绝伪造组、错连的组对和缺行。见任务 3。
4. 同款空桌、无共同类别、类别未知、配对不唯一应给出可区分的结果。见任务 4。
5. 只有正交框架、清晰度为零、记录缺失是三种情况。方向票数不能因选中不同参照而改变。见任务 5。

### 任务 1 · Axis 支持者与精确垂直

**文件** — `features/group_axis_potential_field.py`、`features/group_field_hierarchy.py`、`features/legacy_cache_compatibility.json`。复核 `features/group_axis_output_ports.py` 的版本传递。

**接口** — 保留 `_soft_view_result(cells)`、`build_axis_relation_records(observations)` 与所有公开签名。两个角度计算点共用 `_direction_alignment(delta_degrees: float) -> float`。

- [x] 在 `test/test_group_axis_potential_field.py` 与 `test/test_group_axis_current_owner.py` 加反例。自身权重 0、只有另一组正支持时方向可用且不标 `anchor_only`。仅自身有正支持时应标记。精确 90° 在关系、支持矩阵及正贡献计数中均为零，89.999999° 保持正值。零总支持、抵消和缺轴保留原状态。
- [x] 运行 `pixi run --frozen python -m pytest -q test/test_group_axis_potential_field.py test/test_group_axis_current_owner.py`，先确认两个已复现的误判。
- [x] 在 `_soft_view_result` 核对唯一正贡献对应 `self_reference`。仅对精确 90° 返回零，其余沿用 `cos²`。保留方向抵消的既有数值处理。Hierarchy 的多个参考组仍按原族定义判别。
- [x] 基础发布升级至 `axis-with-relations-v2`，含层级发布升级至 `axis-with-hierarchy-v3`。验证普通、分端口、距离调制及带命名空间路径均拒绝误用旧值。保留历史回执原字节。仅在核实兼容范围后更新当前代码指纹，不改历史指纹，不把旧结果直接标为新版本。
- [x] 上述用例转绿后运行 `pixi run --frozen python -m pytest -q test/test_group_axis_port_reuse.py test/test_group_field_hierarchy.py test/test_group_field_hierarchy_processing.py test/test_analysis_requests.py -k "axis or hierarchy or legacy_profile"`。补测同输入旧回执失效、新回执暖命中及两场读回。核对 37 组历史对照中的方向族成员、出生与消失角不变，单列精确垂直影响。
- [x] JJ 单独记录 `fix(axis): identify the sole positive contributor and zero exact orthogonal support`。

### 任务 2 · Local Trend 缺失参照与均值

**文件** — `scripts/design/group_level/render_group_local_trend_real_summary.py`、`test/test_group_local_trend_real_summary.py`。核对 `render_group_local_trend_preview.py` 已有显示。

**接口** — `summary_data(saved) -> dict` 以原组 ID 和参照类型保存 `node_diagnostics` 中的 `coverage`。场景读数从 `scene_*` 的 `provenance.numerical_receipt` 读取。保留原值、状态和解释。

- [x] 用 `test/test_group_local_trend_adaptation.py` 的三组夹具重放 0°、0°、90°，横坐标 0、1、3 m。完整时 A 的场景均值约 0.350，第三组方向缺失后约 1.000，只有 2/3 组有值且均为 `partial`。先验证新摘要需显示缺失组、受影响组和原因。
- [x] 运行 `pixi run --frozen python -m pytest -q test/test_group_local_trend_real_summary.py`，验证旧摘要缺少逐组的参照明细。
- [x] 在图上区分“可用组均值”和完整均值，标明有值组数、部分组数及缺失组数。仅在已有诊断支持时显示各组的 `observed_sources / expected_sources`、`omitted_sources`、`partial_sources` 与 `zero_mass_sources`。零权重算已观测。数值精度等其他 `partial` 原因单列，旧记录缺诊断时显示未知。
- [x] 运行 `pixi run --frozen python -m pytest -q test/test_group_local_trend_real_summary.py test/test_group_local_trend_adaptation.py test/test_group_local_trend_evidence_package.py`。核对保存读回、六种顺序、图上说明与原记录一致，明确禁止绘图重新评分。
- [x] JJ 单独记录 `fix(local-trend): show the observed reference scope beside partial means`。

### 任务 3 · Distance 逐组平均距离

**文件** — 新建 `features/group_distance_processing.py`、`test/test_group_distance_processing.py`。修改 `features/output_port_cache.py` 的 `_validated_processed_port` 目标校验、`features/group_distance_output_ports.py` 的独立欧氏入口以及 `test/test_group_distance_output_ports.py`。

**接口** — `build_group_mean_distance_processor() -> EvidenceOutputProcessor`，`function_id="group_mean_euclidean_distance"`，`version="group-mean-euclidean-distance/1"`。传给 `run_euclidean_processed_port(..., processor=...)`，从 `run.publication.processed_output` 读 `mean_euclidean_distance_m`。

**已修复的限制** — 原缓存只接受组对 ID，合法的单组均值无法保存。现在均值配方根据 `geometry_registration.members` 和注册指纹核对原组及其全部关联组对。复审还发现组 ID 与组对 ID 同名时其他配方可能误收单组。保存与读回均已增加目标类型检查。

- [x] 先在 `test/test_group_distance_output_ports.py` 复现组对转原组时写入被拒。覆盖合法组、陌生组、漏组、错误组对来源、同名冒充的其他处理器和历史接近度配方。运行 `pixi run --frozen python -m pytest -q test/test_group_distance_output_ports.py -k mean_distance`，确认现行限制。
- [x] 在新测试文件验证三角形边长 3、4、5 m 时三组均值为 3.5、4、4.5 m。另测五个距离 1、11、11、11、11 得 9 m，重合质心为 0。先运行 `pixi run --frozen python -m pytest -q test/test_group_distance_processing.py`，确认缺少新处理器。
- [x] 只读 `euclidean_distance.observation` 的 `group_ids`、`value`、`raw_status` 和 `units`，核对通道状态、米制和非负有限值。从原始 `geometry_registration.members` 确定名单，核对其指纹与端口合同 `input_fingerprints["registration"]`。按组累加并除以 `N−1`。一条距离记录缺值仅使两端无完整均值，完整清单中缺少应发布的整条记录视为结构损坏。单组利用现有空组对记录解释无同伴。零组由入口报告空范围，不创建虚构家具组。
- [x] 将单组目标合法性校验放在 `group_distance_processing.py`，写入和解码走同一规则。仅对 `group-walk-distance` 的 `euclidean_distance`、`group-distance-semantic/v1`、本处理器 ID 与版本启用。按配方先选择校验规则，即使有组 ID 恰好与组对 ID 同名也要核对目标类型。校验完整组清单、唯一通道、每组精确关联的所有组对引用。单组仅允许空组对引用及无值。其他配方继续使用原有目标限制。不能依赖由加工结果自报的范围。
- [x] 运行 `pixi run --frozen python -m pytest -q test/test_group_distance_processing.py test/test_group_distance_output_ports.py test/test_output_port_cache.py test/test_group_axis_port_reuse.py`。验证 current owner 冷算、原始命中、加工命中、拒绝错组及破损回执。禁用路径、自由空间和重复质心计算，读回仍成功。原接近度调制入口应拒绝将平均距离当接近度。
- [x] JJ 单独记录 `feat(distance): publish mean centroid distances on verified group endpoints`。

### 任务 4 · Form + Scale v7 的两个场

**文件** — 新建 `features/group_form_scale_processing.py`、`test/test_group_form_scale_processing.py`。复用 `features/group_form_scale_evidence_package.py` 的 `version="7"` 入口，保留 `features/group_form_scale_v7.py` 的分类、形态、尺寸与配对算法。

**接口** — `build_group_form_scale_repetition_processor() -> EvidenceOutputProcessor`，`function_id="group_form_scale_repetition"`，`version="group-form-scale-repetition/1"`。一份 `processed_output` 同时发布 `category_count_repetition` 与 `whole_group_form_scale_repetition`，范围均为 `[0,1]`。

- [x] 先验证一桌四椅对同款空桌 `J=1/5`、`P=1`，两个场贡献均为 0.2。对同款整套均为 1。换成件数相同但配对相似度 0.4 的整套，贡献分别为 1 和 0.4。空桌和这套 0.4 的整套各一组时，原组两场分别读 0.6、0.3。运行 `pixi run --frozen python -m pytest -q test/test_group_form_scale_processing.py`，确认缺少新处理器。
- [x] 以 `group_description` 的原始目标和成员清单为准，用 `composition_comparison` 的 `group_a/group_b` 对接 `group_category_count_similarity` 的 J 和 `group_paired_furniture_similarity` 的 P。全场模式要求完整的无序组对清单，拒绝将有意筛选的子集当全场。两个场分别为 `ΣJ/(N−1)`、`Σ(J×P)/(N−1)`。不再次匹配或重复计入覆盖。
- [x] 已证明无共同类别时用 J 的已知零证据证明整组贡献为零，保留 P 不适用的原因和查阅地址，不能引用无值 P 来证明数值。缺几何用 v7 已发布的 `paired_furniture_similarity` 上下界乘 J，未测时最多 `[0,J]`。缺类别最多 `[0,1]`，无效组对单列，配对并列保留 `assignment_unique`。同一实体被两个原组引用时单列共享 ID 与解释限制。
- [x] 运行 `pixi run --frozen python -m pytest -q test/test_group_form_scale_processing.py test/test_group_form_scale_v7.py test/test_group_form_scale_v7_cache.py test/test_group_form_scale_evidence_package.py`。在 `run_group_form_scale_package` 当前入口验证 v7 来源、上下界、部分记录读回、拒绝旧版本、缓存复用且不再求解匹配。
- [x] JJ 单独记录 `feat(form-scale): report composition and whole-group repetition from v7`。

### 任务 5 · Axis Potential 全场方向重复

**文件** — 新建 `features/group_axis_repetition_processing.py`、`test/test_group_axis_repetition_processing.py`。任务 1 验收后使用 `run_group_axis_potential_package` 的 `output_processor`。

**接口** — `build_group_axis_repetition_processor() -> EvidenceOutputProcessor`，`function_id="group_axis_repetition"`，`version="group-axis-repetition/1"`，输出 `axis_direction_repetition`。已有带 `scene_namespace` 的发布也可加工，分别以各自处理器身份缓存方向重复与 Hierarchy 两场。

- [x] 先测试十组横摆、两组竖摆分别得 `9/11`、`1/11`。0°、30°、90° 的单对贡献为 1、0.5、0。179° 与 1° 按 2° 比较。对照[六组试算](../../project/evidence/global-single-field-design.md)中三种布局约 0.4000、0.3072、0.2536。运行 `pixi run --frozen python -m pytest -q test/test_group_axis_repetition_processing.py`，确认缺少新处理器。
- [x] 从 `raw.source_envelopes` 和 `coverage`、`excluded_axis_diagnostics` 核对原组范围。复用 `axis_angle_gap` 中的端点与无向角差，每对读一次。`1−sin δ` 用等价的 `cos²δ/(1+sin δ)` 保留近垂直小量，精确垂直为 0。按固定同伴数取均值，不手设角度阈值。
- [x] 仅有正交框架、已确认无法辨向或退化的组保留原因并排除。目标方向未知时无值。其他组方向缺测时保留其潜在票数并传播 `[0,1]`，不缩分母。沿用笔记的零清晰度特例，方向有效且清晰度为零的**同伴**贡献为零，其他有效同伴各一票。正清晰度的大小不改变票数。此规则与 Hierarchy 的两场分开测试。
- [x] 运行 `pixi run --frozen python -m pytest -q test/test_group_axis_repetition_processing.py test/test_group_axis_current_owner.py test/test_group_field_hierarchy_processing.py`。覆盖整场旋转、清晰度调整、顺序置换、未知方向、零票、仅一组、两个处理器交替启用、无重复建族和从缓存读回。
- [x] JJ 单独记录 `feat(axis): publish continuous direction repetition on original groups`。

## 交付与复核

- [x] 每个新配方测试默认关闭、过期拒绝、处理失败无残留、配方变化只重做加工。对固定场景重排输入、调换组对端点、仅读取子集，按原组核对读数、状态、分母和来源。新场生成过程不得读取图上选中的组。
- [x] 在 `test/test_group_global_fields_acceptance.py` 以小场景验证三包正式入口。分别核对原始发布和四组加工读数。运行 `pixi run --frozen python -m pytest -q test/test_group_global_fields_acceptance.py`。如有同源且可核验的 37 组历史记录，另做回放，逐组对照独立求和并记录缺证。历史回放不替代当前模型验收。
- [x] 在 `docs/project/evidence/global-single-field-design.md` 逐项写明实现版本、调用方法、测试结果和未验收范围。将有依据的回放表和四张同坐标图保存到 `docs/project/evidence/`，图面只读正式加工输出。缺少合格历史材料时记录具体缺口，使用明确标记的受控示例。完成后再转入第四项重复计算、性能及库复用复核。
