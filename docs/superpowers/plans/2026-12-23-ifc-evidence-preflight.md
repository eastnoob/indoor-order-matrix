# IFC 全包预检实施计划

> 使用 Superpowers 的 subagent-driven-development 或 executing-plans，逐项核对测试、审查和接受记录。

**目标**　对全部证据包出具同一份逐项红黄绿清单，先检查完再启动。任一红灯拦住整批。黄灯使用经过核验的替代输入并说明修复方法。

**架构**　文件和现场入口共用 IFC 事实规则。中立层负责核对必需项并给出检查结论。同一轮检查保存各用途选定的原件或替身，批量入口复验有效性后交给现有计算入口。文本和 JSON 只展示结果。首版不开发 Blender 界面。

**技术栈**　Pixi、Python 3.12、IfcOpenShell、项目现有几何和证据包接口、pytest。

**依据**　[全包检查设计](../specs/2026-12-23-ifc-evidence-preflight-design.md) · [输出清单](../../project/evidence/field-output-chain-next-steps-20261223.md) · [事实交接](../specs/2026-10-30-evidence-package-minimal-standard.md#ifc-facts-and-tolerances)。

## 实施记录

设计 `dd2e2aa7`、计划 `12837a52`。代码和回归在 `ifc-preflight-20261223` 工作区的 `znvsxuku` 变更中共同核验。下方为原计划，路径调整及验收结果以此处和[运行笔记](../../project/evidence/field-output-chain-next-steps-20261223.md)为准。

| 工作 | 实际落点与复查 |
|---|---|
| 清单与整批判断 | `features/evidence_preflight.py` 和 `features/evidence_batch.py`。校验完整覆盖、空清单、漏登记、检查中断、来源失效及启动次数。 |
| 文件、选区与轴网 | `adapters/ifc_preflight_facts.py`、`ifc_preflight_scope.py` 和 `ifc_bonsai.py`。复用现有范围确认规则，核对原件及成员，识别缺轴、同数目错轴、弯折轴和交接缺项。 |
| 几何 | `features/evidence_geometry_selection.py` 和 `adapters/ifc_preflight_proxies.py`。严格模式区分物理实体和非实体，保留每件家具的全部组归属。共享替身跨越支撑板与家具时按原件重新核对占用。 |
| 包输入 | `adapters/ifc_form_facts.py`、`ifc_preflight_consumers.py` 和 `ifc_preflight_route.py`。验证源面高度、类别版本、同一物件的目标及遮挡、域外遮挡、支撑和实际路径样本。 |
| 整批交付 | `adapters/ifc_evidence_preflight.py`、`ifc_evidence_jobs.py` 和 `scripts/design/group_level/check_ifc_evidence.py`。两组 IFC 冷启动和再读均跑通。缺少最后一包或加工函数时零启动。数值加工返回错误时停止，保留本次失败。 |

独立复核发现并补测了多组归属、混合占用、非实体误报、局部高度、轴线资格及嵌套加工失败。共享占用的列表声明用构造样本验证。当前发布限 IFC4 文件和已确认的墙围范围，未做现场面板或正式 G5 全量计算。

## 共用约束

- 主目录 `D:\PROJECTS\understandOtherPackage\order_analyzer`。实施工作区位于 `.worktrees/ifc_preflight_20261223/order_analyzer`。主代理只提交本次文件，保留无关文档。检查 `jj --ignore-working-copy status`，另验磁盘内容。
- 沿用原件身份、确认区域、各用途的原有单位和容差。保留缺失、冲突、未决、条件性和不适用原因。所有代码函数应有英文 docstring，关键判定解释原因。读取源 IFC 不改写。
- 每个测试文件的运行命令均为 `pixi run --as-is python -m pytest -q --tb=short <文件>`。先运行新增断言验证缺少的行为，实施后复验，最后由独立审查者运行对应测试和实际样本。清单和调用次数用记录验收。几何对照优先核对原件坐标、三角面、投影和结果，数值不足以判断错位时再画局部图。

## 重点复核

| 易遗漏的情形 | 必须得到的结果 | 任务 |
|---|---|---|
| 被遗漏的包刚好没有检查行 | 整批未通过，不能用其他绿项补齐 | 1 |
| 文件有轴但采集漏了一根 | 定位轴线和交接位置，不误报源模型缺轴 | 2 |
| 有替身声明但指错对象，或共享替身仅部分可回退 | 核对每个原件，禁止漏算和双算 | 3 |
| IFC 版本变化仍传入旧类别映射 | 拒用旧映射，不能猜类别 | 4 |
| 检查后改模型、切区域或更换选择，缓存仍有旧结果 | 重新检查，旧清单不能启动新批次 | 5 |

## 1　清单与整批判断

文件 `features/evidence_preflight.py`、`test/test_evidence_preflight.py`，同步 `docs/software-architecture.md`。

- [x] 新增测试。混合红黄绿、全部黄绿、重复根因、空清单、缺包、未完成、非法灯色和取消都要有确定结果。用调用计数断言红灯时加载计算缓存、运行 Free Space 和其余计算的次数都为零。
- [x] 运行新增测试并确认失败原因。
- [x] 定义不可变的 `CheckItem`、`PreflightReport` 和 `build_report`。逐行保留规则、阶段、问题对象、适用包、灯色、依据、选用来源、修复动作。检查范围按设计表中的 11 项工作逐项登记，包括两种距离和成员审计。对照预期规则集合找漏项。按红黄绿排序，给出全量明细、计数及 `can_run`。展示分组不能改变原始计数。
- [x] 在同一模块提供文本和结构化输出。序列化不包含现场引用或几何大数组，修改返回字典不改变运行许可。
- [x] 复验本项，独立核对清单中每个用途均可追溯。统一记录在本次工作区变更中。

## 2　文件、选区与轴网

文件 `adapters/ifc_evidence_preflight.py`、`adapters/ifc_bonsai.py`、`features/confirmed_analysis_scope.py`、`features/current_scope_entry.py`、`test/test_ifc_evidence_preflight.py`。复用 `adapters/blender_analysis_session.py` 的确认规则。

- [x] 对没有确认区域、重复对象、未知单位、缺失成员、过期确认、域外原组、真实轴线丢失、同数目错轴和合法空缓存写测试。先运行 `test/test_ifc_evidence_preflight.py`。
- [x] 以 `inspect_ifc` 读当前源和有效范围，保留文件版本、项目、平面与选区标识。先列出文件可查项。通过 `prepare_confirmed_analysis_scope` 验证同源确认和原件投影。取不到有效确认时明确阻止运行。禁止自动采用外包盒、历史结果或任意候选区域。
- [x] 用 `_native_group_records` 与 `_native_grid_records` 读取声明和实际记录，按原组成员、轴线身份、分支、方向、世界坐标逐一比对。沿用已选轴网，只有一个可用轴网时可由原入口确定。旧采集可用于单独对照，不替当前文件决定是否放行。
- [x] 复验本项及 `test/test_ifc_grid_source_provenance.py`、`test/test_confirmed_analysis_scope.py`。核对源中没有 `IfcSpace` 时可沿用有效的围合域。统一记录在本次工作区变更中。

## 3　逐件核验和选择几何

文件 `features/analysis_substitute_discovery.py`、`features/evidence_geometry_selection.py`、`adapters/ifc_analysis_geometry.py`、`features/analysis_requests.py`、`features/neutral_scene_views.py`、`test/test_evidence_geometry_selection.py`。

- [x] 测试合格替身、缺失、损坏、所有者错绑、多份候选、失效引用、原件也不可用和部分共享失败。加入一件有三维三角面但无有效平面投影的物件。先运行 `test/test_evidence_geometry_selection.py`。
- [x] 生成 `GeometryChoice`，标明用途、原件、覆盖清单、实际表示、几何引用、拒绝原因和版本。按 `resolve_function_substitute` 的用途校验归属，按真实用途校验原件。满足替代条件时选 `Body`，保留被拒用的替身及诊断。禁止以原件伪造替身身份。断言同一件可对不同用途得到不同结论。
- [x] 将共享占用绑定与反向声明对齐。整体核对原件集合后选择单份替身或全部真实原件。在 `analysis_requests` 和 `neutral_scene_views` 使用同一选择，验证零重复、零遗漏。无绑定要求且原本使用 `Body` 的情况保持绿色。
- [x] 复验本项和 `test/test_analysis_substitute_discovery.py`、`test/test_geometry_substitutes.py`，检查共享集合改变和切换回替身后旧选择失效。统一记录在本次工作区变更中。

## 4　各包使用实际选中的输入

文件 `features/group_self_description.py`、`features/group_local_trend_inputs.py`、`adapters/ifc_local_trend_geometry.py`、`adapters/ifc_isovist.py`、`features/group_form_scale_scene_input.py`、`features/group_form_scale_evidence_package.py`、`features/group_form_scale_v7.py`、`test/test_ifc_preflight_consumers.py`。

- [x] 分包测试黄灯时的实际几何。用原件与替身产生不同方向、遮挡、尺寸的场景验证结果及每条引用。先运行 `test/test_ifc_preflight_consumers.py`。
- [x] Trend、Local Trend 的构造和读回同时验证 `GeometryChoice`，方向输入按实际投影。保留原始墙体和支撑范围。拒绝外来成员、错位记录和假替身。Axis、Hierarchy、Grid 继承同一份 Trend 来源。
- [x] Isovist 在 `build_isovist_scene` 中按成员选取同一份目标和遮挡，核对几何和归属。复用 `_wall_status` 的实例、类型、边界次序。墙体属性缺失但可保留局部未决时黄灯，不能凭外观判断外墙。覆盖普通窗、玻璃、开洞和来源不明的光学状态。
- [x] Form 复用 `scripts/design/group_level/run_group_form_scale_ifc.py` 中的类型与类别核验。将共用读取逻辑放入适配器。验证模型版本映射、冲突和同数目错绑，验证原件几何不改变原成员与类别。实际选择写入计算和读回依据。
- [x] 复验本项和 `test/test_group_local_trend_inputs.py`、`test/test_isovist_scene.py`、`test/test_group_form_scale_v7_identity.py`、`test/test_group_form_scale_v7_cache.py`。未选择新路径时保留历史读法。统一记录在本次工作区变更中。

## 5　运行前阻断与整批交付

文件 `features/evidence_batch.py`、`adapters/ifc_evidence_preflight.py`、`scripts/design/group_level/check_ifc_evidence.py`、`test/test_evidence_batch.py`、[架构图](../../software-architecture.md)、[使用笔记](../../project/evidence/field-output-chain-next-steps-20261223.md)。

- [x] 先运行 `test/test_evidence_batch.py`。覆盖红项出现在最后一包、整批仅黄、全部绿、旧授权跨模型、运行中修改范围、新增未登记包和上游失败。
- [x] `run_evidence_batch` 检查当前输入、全量用途与放行条件，再把本次选择交给实际执行入口。缺失任何必需输入或执行能力就列红。不得在放行前调用会启动 Trend 或 Free Space 的准备方法。预检时验证上游可生产条件，空缓存合法。
- [x] 放行后按真实依赖运行，校验 Free Space → Isovist / 路径距离、Trend → Axis / Local Trend / Grid、Grid → Scene Grid。独立处理 Form、直线距离和几何审计。路径核对 `prepare_distance_inputs` 中的当前发布。任一执行失败或现场变化均不得发布整批成功标记。
- [x] 首版命令输出清单与 JSON，返回码 `0` 表示可运行，`1` 表示有红项，`2` 表示命令或检查未完成。文件模式不依赖 Blender。检查旧采集时明确其来源，不能用历史数据替当前文件放行。
- [x] 用真实 IFC 和小场景对照检查。确认 37 组、95 件、9 轴、11 面墙只出现在实模对照中。故意移除轴线后所有包调用为零。有效黄灯下对照实际原件读数及重启读数。对全清单、报告和运行入口做独立规格与质量复核，说明未覆盖场景，记录本地版本。
