# Local Trend Owner Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking. Planning is complete; the user authorized the existing implementation chat to execute local integration on 2026-12-07. Record actual progress and evidence before checking execution steps.

**Goal:** 将受验的本地趋势适配、确认域门和完整依赖接入主目录，保留主仓当前工作及可核验的来源历史。

**Architecture:** 先以实际受验字节补齐 source 接受树，再建立独立 jj 集成候选。完整 adapter → current owner → package → kernel → storage/saved 链一起接入；共有文档逐段合并，历史结果继续在 source 按指纹引用。启动器显式区分代码根目录、IFC 来源和 Pixi manifest。

**Tech Stack:** 已安装 jj；现有 Pixi 锁定 Python 3.12；pytest。原生运行只使用 D:/Blender/BlenderPortableLTS5.2/App/Blender64/blender.exe。

**Spec:** [R55 完整设计](../specs/2026-12-02-group-local-trend-adaptation-design.md)、[确认域范围门](2026-12-02-confirmed-analysis-domain-scope-gate.md)。算法后续澄清以 source 的 2026-12-05 方向用途修正和 2026-12-07 Body 支撑修正为准。

## 当前讨论范围与结论（2026-12-07）

用户授权“可与小弟商量如何集成主线”。本轮与 chat「继续设计本地趋势适配包」（01a23ccc-ed2f-7a00-a486-61d30cb25eeb）进行只读讨论，生成方案和清单；没有实施接入、修改产品代码、运行测试、启动 Blender、合并或推送。

实现 chat 已同意：独立 jj 候选、outputs 保留 source 精确引用、共有文档语义合并、source-ifc/pixi-manifest 显式传参。双方独立发现相同的四文件接受树缺口，并更正“最新提交足以还原全部交付”的假定。

**执行授权更新（2026-12-07）：** 用户随后明确要求“让子chat来做集成工作”。指定原实现 chat「继续设计本地趋势适配包」（01a23ccc-ed2f-7a00-a486-61d30cb25eeb）执行 Task 1–5，包括 task-only source checkpoint、本地历史导入、隔离候选、launcher 修复、验证及通过门后的主目录本地接收。原 owner 负责监督和接收核对，不与执行者并发修改代码或版本。此前“仅讨论”说明保留为规划阶段历史，不再作为拒绝本地集成的理由。远端推送、发布、删除历史产物和新原生采集仍不在本次范围内。

- 主目录：D:/PROJECTS/understandOtherPackage/order_analyzer。
- 主目录记录点：698dc04686a8a825f045dad11857bae848a04bca；实际工作文档另有修改，执行前重新清点。
- source：.worktrees/local-trend-adaptation-jj-20261203，具有独立 jj 仓库。
- 已接受历史：c6ff7519809c8a55b358adf34eef75add31cda18（Body 修正）、e4db1d1e5ad8d846ec529518be1f6a0378d7ec7b（正式调用链回归保障）。
- 共同基线：9e4e5d36b990c4666ec5e34354e5904c9e69b85b。
- [逐路径规划清单](../../project/evidence/local-trend-owner-integration-20261207-planning-inventory.json)：96 个代码/测试路径，53 修改、43 新增。其中 49 个运行/adapter/design 脚本文件，47 个测试文件。当前主仓无这些生产路径的文本冲突或新路径碰撞。
- source 累计提交差异还包括 35 文档和 2,147 个 outputs 路径；此数量不包含未提交的证据及比较 CSV，不是整目录复制许可。

## Global Constraints

- jj 优先；只读命令使用 --ignore-working-copy。隔离优先 jj workspace；主仓历史 snapshot 权限问题需在执行时核实，不预设已解决，也不为此清理旧 scratch。
- 指定实现 chat 是本次 source/候选/主仓接收的唯一版本写入者；原 owner 仅监督核对。执行者可委派只读审查和独立验证，但不得并发安排其他版本写入者；保留 source、主仓现有工作、原 IFC 和 immutable run07。
- Pixi 管理环境，不安装新依赖或修改 pixi.toml/pixi.lock。
- 每个原家具组及全部原成员保持统计单位；正面积跨域组保留完整测量，点接触仅审计。
- 模型级当前运行必须先核验当前有效确认域和 current_owner；历史读回明确使用 retained/historical 入口，不能恢复旧确认。
- 墙向使用可用原生 Axis 优先；否则完整三维 Body。支撑与相关高度使用正式 adapter，墙原身份只计一次预算。
- 阶段 2 保持跳过、未完成；.6d 暂缓，.6f 和阶段 3 不启动，Grid 最终位置仍暂停。
- 本包只交付趋势适配。浏览器、持久生产 UI、感知标定、用户正式验收和原生运行内存成本保持开放。
- 当前任务不含远端推送、删除 source/outputs 或自动新原生采集。
- 新改项目代码保留英文 docstring，重要推导/来源交接写英文解释。

## Review Focus

1. 四个受验 overlay 不在 e4db tree 中：Task 1 必须核对完整 96 路径，不能只验最后两次提交的局部文件。
2. 共有文档和新增同名文档在主仓有当前内容：Task 2 逐段合并，保护用户决定及原记录。
3. 固定父目录层数导致主仓 launcher 来源/Pixi 路径错位：Task 3 覆盖主仓与嵌套工作区，保留精确来源路径门和同目录 Pixi lock，启动宿主及创建输出前完成核验。
4. current_owner 是跨包行为变化：Task 4 验证缓存前拒绝、ABA/并发、完整原组及显式历史入口，不只测 .6e。
5. 保存结果及旧测试不能证明当前原生运行；旧 replay 还会强制导入 source：Task 4/5 分开报告代码接入、保留结果读回、当前代码保留几何重算、原生运行及用户验收。

## Task 1: 补齐可还原的 source 接受树

**Files:** 以下四个受验 overlay、docs/project/evidence/wall-direction-use-20261205.md，以及 source 的接收证据和完整 manifest。

| 未闭合路径 | 受验实际 SHA256 |
| --- | --- |
| adapters/ifc_wall_direction.py | 14e09b62be414bcc749f01892af358d9ff8650791f3fa7ab7d72217f51bf9f8e |
| features/group_local_trend_adaptation.py | afaacca8026ad52592ca9df562b735592ae40fc33df5aadbceb49067d8fce720 |
| test/test_group_local_trend_adaptation.py | 799b4871aaa79012803cba06886ba7ff089d35f5864537be366c61aee55369b0 |
| test/test_ifc_wall_surface_pca.py | 0dafb4574d44ba432736abd496fd0fdc32e981deac82c3b55283dd3c7fe979e1 |

**Interfaces:** 消费 e4db 接受树、四文件受验字节和来源证据；产生 SOURCE_CLOSURE_COMMIT 及其完整逐文件 manifest，供 Task 2 消费。这个提交值由完成收据提供，不以 source @ 或目录名替代。

- [x] 再核对四文件与 Dec5 RED/GREEN 159 项、Dec7 replay/code pin 及独立审查记录的身份。记录原提交 SHA 与实际 SHA；保留差异来源。
- [x] 在隔离候选中构造 e4db 加四文件精确 overlay，保护 source 当前 child 的全部原 dirty。核对受验 Body adapter、新增跨层测试与其余 92 路径，审查 Dec5 证据及必要的当前状态更正。
- [x] 由独立验证者在该冻结候选实际执行 test/test_group_local_trend_adaptation.py、test/test_ifc_wall_surface_pca.py、test/test_group_local_trend_wall_geometry.py、test/test_group_local_trend_body_support.py、test/test_group_local_trend_evidence_package.py、test/test_group_local_trend_saved_wall_carriers.py、test/test_group_local_trend_wall_package_integration.py。使用主仓既有 Pixi manifest；记录代码导入位置、环境、完整命令、退出码与结果。历史 159/133 通过不能替代此次独立执行。
- [x] 完整 manifest 每条记录 path、A/M、来源 commit 或 overlay、raw SHA256、主仓基线 hash、接收处理方式；如允许换行转换，另记 normalized 身份。独立 SPEC/QUALITY 核对候选及全部 96 hash 后，仅将四文件、Dec5 证据及必要接收记录固化为 e4db 的后继 checkpoint。manifest 自身 hash 存入外部接受收据，避免自引用。
- [x] 不把 source 当前 child 的全树或共享文档的无关 dirty 内容自动纳入接受；已有接受提交和结果 pin 不改写。
- [x] 从新提交读回所有 96 路径，要求逐字节等于规划清单 planned_delivery_sha256。独立核验 source 闭合收据，记录新增 checkpoint；若任何受验字节变化，先重新取得对应验证。

## Task 2: 独立 jj 候选与文档语义合并

**Files:** 规划清单中的 96 个代码/测试文件；source 中必要的设计/实施证据；主仓 memory、software-architecture、design-index、大 checklist。

**Interfaces:** 消费 SOURCE_CLOSURE_COMMIT、主仓接收前记录点和实际文件清单；产生隔离候选及可核验 diff、主仓保护清单和回退收据。

- [x] 重新记录主仓当前 jj 身份、相关实际文件哈希和全部待保留 dirty 文档；在工作树外备份原 bytes/hash，登记 codex/ 前缀的回退引用。主仓有与本轮无关的不可读文件时记录，不能清理/改权限或强做全仓 snapshot。
- [x] 检查安装版本帮助，用 jj 导出/取回本地冻结引用，让隔离 repo 同时可见主仓基线和 source 闭合历史。限定本地引用；fetch/import 禁止误 abandon 无关提交，不向网络推送。
- [x] 在独立 jj workspace 构造候选，保留两侧历史。候选目录以 order_analyzer 结尾，建议 .worktrees/local-trend-owner-integration-20261207/order_analyzer，便于原双 namespace 测试按真实包名执行。若主仓 workspace 创建仍被无关 snapshot 阻断，按 AGENTS 使用独立 own-jj clone/本地引用恢复方案，记录原因。
- [x] 候选代码严格取 SOURCE_CLOSURE_COMMIT；核对 53 修改和 43 新增。不要只挑 c6/e4 两个末尾增量。
- [x] 候选 outputs 树保持主仓原有范围，保留源目录本身不动。历史结果通过 source 绝对地址/哈希/pin 引用；jj 本地历史对象传输与工作树结果复制分别计量，不能据工作树少复制宣称历史仓库体积不增长。
- [x] 四份主仓已有 dirty 公共文档按共同 base、source 冻结内容、主仓实际 dirty 逐段三方合并；三个 source 标新增但主仓已存在的 design-note、scope-gate 草案、R55 设计同样处理。source 的 architecture/memory 也有未冻结 dirty，不整文取磁盘内容。其余 28 份 source 文档按职责导入或精确引用，避免整目录覆盖。
- [x] 记录确认域门会使趋势、势、距离、Form + Scale、Grid、SceneGrid、几何关系等当前入口要求 keyword current_owner。更新调用说明，历史 runner 保持明确 retained/historical 语义，不宣称已接入生产 UI。

## Task 3: 修复 launcher 的代码/资源路径边界

**Files:** Modify scripts/design/group_level/run_group_local_trend_real_model.py；Modify scripts/design/group_level/capture_group_local_trend_real_model.py；Create test/test_group_local_trend_runtime_paths.py。

**Interfaces:** 外层新增 resolve_runtime_paths(code_root: Path, *, source_ifc: Path | None = None, pixi_manifest: Path | None = None) -> tuple[Path, Path]。run(output, *, intended_domain, authority, source_ifc=None, pixi_manifest=None) 及外层 CLI 传入这两个显式路径；capture CLI 接收必需的 --source-ifc 与 --pixi-manifest。

- [x] 先写无 Blender 的路径 resolver/命令构造回归，覆盖主仓、原嵌套工作线和集成候选、显式参数透传、wrong/missing source/manifest/lock、已有输出、固定 Blender 路径、worker cwd 以及精确来源门。只使用 tmp 文件、mock 指纹服务与 stub subprocess；生产校验不设测试旁路。
- [x] 省略外层参数时，以 code_root/pixi.toml 和 code_root/outputs/full-rhino-ifc-2026-09-23/live-rhino-10500-furniture-groups.ifc 为默认。嵌套工作线显式传入主仓来源与 manifest。解析到绝对路径，验证 manifest 及同目录 pixi.lock 存在且属于既有锁定环境，不扫描/猜测祖先目录，也不用其他 Python 替代。
- [x] 保留 run_group_local_trend_ifc._source_pin 的精确路径约束：只接受 D:/PROJECTS/understandOtherPackage/order_analyzer/outputs/full-rhino-ifc-2026-09-23/live-rhino-10500-furniture-groups.ifc，长度 408618044、SHA256 1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077、IFC4、project 2uGd6yom9GZe5$z7LfbGW0。新增参数不扩大为任意同 hash 副本或其他 IFC；文件迁址另作设计修改。
- [x] 启动 Blender 及创建输出目录前，核验 source pin、manifest/lock、intended-domain、authority 和新 output；错误必须提前拒绝。capture 直接调用时也必须在加载模型前拒绝无效资源，不仅依赖外层。
- [x] 移除 capture 的 MAIN=ROOT.parents[1] 及由它产生的 SOURCE。source_fingerprint(source_ifc: Path) 对同一显式来源执行精确路径/内容核验；模型加载、链接身份和宿主后检查均用该来源。外层完整透传解析后的绝对参数，Pixi --manifest-path 使用显式 manifest，worker cwd 仍为当前代码 ROOT。worker 继续校验 transport 来源的既有 _source_pin；模块 __file__ 与运行代码 hash 写入新收据。
- [x] 保留唯一 Blender binary、私有宿主能力、当前确认、原生后检查及源文件不写入约束。路径修复不改数值公式、政策或量尺。
- [x] 用现有 Pixi 环境运行新路径测试和 test/test_group_local_trend_ifc_delivery.py；独立审查测试与传参链，以单独 launcher 接收提交记录适配增量。重新冻结候选 manifest，新增 resolver/test 后路径总数相应变化，96 仅指基础交付。

## Task 4: 集成候选和主目录的验证门

**Files:** 47 个受影响测试模块（逐项见 manifest）、新增路径测试及下列原有包的邻接回归；.superpowers/sdd/local-trend-owner-integration-20261207/ 中的保留几何接收 probe、验证日志和接收收据。

**Interfaces:** 消费候选、冻结来源哈希及外部保留结果地址；产生按范围分开的通过/失败清单、导入来源和结果绑定收据。

**2026-12-08 候选验证结果：**48 模块实际运行 1359 passed / 23 failed / 14 skipped；
19 项缺失输入在保持原 fixture 的精确副本补齐后，相关 lifecycle／真实 IFC 几何 27 项通过。
邻接输入回归 20 项、freshness／readback／processing／migration-preflight 218 项通过；
距离并发在补上原合同必需 plane context 后 11 项通过。两项 migration 与两项 legacy-profile
在精确基线 `698dc046` 复现，按接收记录逐项延期，不称全库通过。历史 run07 全部 2127 文件
原 pin／长度一致，严格 `/2` cold 与 `/1` 兼容通过；候选保留 Body 重算逐字段相同。
最终修复检查点 `aa503295` 修正洞中岛、原生代码 provenance 和 SVG 角度单位，相关 56 项通过。
独立修复复验及真实主目录检查仍由 Task 5 门负责，完整日志位于外部 ledger。

- [x] 先 collection/preflight：用现有 Pixi manifest，确认候选代码从候选目录导入，OCTA 从既有 vendored 目录导入。对全部 47 个变更测试模块记录收集节点及输入需求，不为隔离目录添加隐蔽 namespace 别名。test/test_group_geometry_relation_field.py 会读取约 400 MB 真实 IFC；预检候选路径及输入，不把缺输入当通过，不修改旧 fixture 换取绿测。
- [x] 执行确认域、owner/current_scope、完整原组、缓存前拒绝、ABA/并发、无 Axis 窗洞/凹墙正预算、暖缓存零核调用及 policy-only 失效控制。
- [x] 执行 .6e 的数值核、PCA、支撑/高度、发布/存储、saved /1 与 /2、JSON、原墙 carrier、renderer 及新增路径回归。运行其余变更模块的受影响行为；需真实 IFC 或原生宿主的节点单列，不能悄悄省略或当作通过。
- [x] 回归邻接轴势/距离、Form + Scale（原已接受基础、v4/v5/v6/v7、v7 身份/缓存及 display semantics）、Grid/SceneGrid、package output/freshness/context、Blender session 和 cache migration/concurrency；含 test/test_package_analysis_context.py、test/test_field_core.py、test/test_analysis_requests.py。执行前固化去重的明确文件清单。原有 Grid 位置代码的合同回归不表示恢复其设计或验收。
- [x] 对历史 run07 及 Dec7 结果建立独立 manifest pin，原位只读回；核对 result/PNG/adapter/kernel 身份及 saved /1 兼容、/2 严格 CAS。/2 storage_root=self|parent，不能只复制 cold/warm 子目录而遗漏父 objects 池。旧 pin 不因 launcher 字节变化而改写；历史结果读回不恢复当前 authority 或升级其算法版本。
- [x] 新建保留几何接收 probe，显式指定 code-root，断言 adapter/kernel 等 __file__ 位于候选或主目录；从只读 retained 完整 Body、确认域几何和原组事实调用正式 adapter/kernel，输出到新的接收目录。旧 outputs/.../body-support-20261207/replay_wall_bodies.py 会从自身目录确定 source 并 sys.path.insert(0, W)，且固定写原目录，禁止把它当作主仓证明或用它覆盖旧证据。该 probe 不伪造当前 owner/确认；正式包链另由上面的跨层回归验证。
- [x] 当前代码重算逐项比较 Dec7 结果：37 原组、95 原成员、11 原墙、8 入域/3 域外身份、8 墙相关高度 4.5 m、296 关系正预算/分母，以及所有逐组 A/B、各流状态和界限；不能仅比较全场两个标量。相同 geometry/frame/读数可复用已验图，若重绘则新目录并检查标签、色阶及洞口。
- [x] 不自动重做原生 cold/warm/no-cache。历史 run07 原生三阶段采用旧策略，只有 1/8 墙进入完整加权；Dec7 最新墙算法证据是 retained 重算。两者不能拼成最新算法 fresh native 已通过。后续原生验收另获相应运行授权，采用新 source/launcher freeze、新目录和 host 后检查，保留原 198 文件 run07 freeze。
- [x] 历史全库 4264 passed / 58 skipped / 19 failed / 10 setup errors 是旧证据，不是本轮主仓全绿。Dec5 legacy-profile 两项、B3 缺 fixture、顺序相关 board 等失败尚未完成基线复现；候选若遇到，须在 698dc046 隔离基线实际对照后分类。新增失败必须定位，缺输入单列，不扩 allowlist 或重建旧输出强行绿测。

## Task 5: 主目录提升、状态维护与回退

**Files:** 通过审查的候选产品/文档增量、主 checklist、architecture/memory、接收与回退记录。

**Interfaces:** 消费已通过的独立候选和 Task 4 收据；产生主目录身份、精确受验文件 manifest 及有限的本地接收结论。

- [x] 主目录提升前再比较保护清单；若出现新并发修改，先重做受影响合并。只落已审核增量，避免覆盖当前无关工作。
- [x] 在真实主目录重跑导入/路径与原 namespace 敏感测试、关键 scope/package/cache 控制，并用主目录代码执行 Task 4 保留几何接收 probe，输出到另一新目录。其余已验证且字节不变的检查复用，新增差异再针对性重验。
- [x] 独立 SPEC/QUALITY 通过后保存本地 accepted 身份及干净后继。收据同时记录 source 闭合提交、候选、主目录前后身份、实际字节、launcher 适配增量与回退路径。
- [x] checklist 分开记录设计已交付、实现/保留模型技术验证、主目录代码接入。G0–G4 逐个依据本轮代码及相应测试裁定；G5 不能因 .6e 单一样本或 fixture 通过而整体勾完。
- [x] .6e 的平面图/完成门保留独立技术图面、owner 接收与用户正式验收的区别；整项不能据此次代码集成自动关闭。Stage 2/.6d/.6f/Stage 3 维持 Global Constraints。
- [x] 回退按接收 hunks/manifest 作反向补丁或新纠正 change，保留其他 dirty 工作、后来编辑及全部 source 产物；不用整仓 reset、递归删除或历史改写。jj op undo/restore 仅在无并发且已确认作用范围时使用，不能全局回滚多 workspace 的共享 oplog。

## 规划验收说明

此方案的第一个执行门是 source 四路径与证据闭合。规划完成时五项执行任务均未开始；后续以执行 chat 的实际日志、checkpoint、测试和接收收据更新状态。2026-12-07 的新指令已授权本计划内主目录本地集成；不扩展为远端推送、发布或新原生运行授权。


## 2026-12-08 最终本地接收

source 闭合 `7e7466ab`；修复代码 `aa503295`；文档候选 `f31671bb`；接收树 `62d47da9`（保留 `85dae85e` owner 与 source 祖先），主目录首次接收 `97c20115`。最终 accepted/checkpoint 身份见外部 `final-receipt.json`，避免自引用。独立最终修复 SPEC PASS／QUALITY APPROVED，56 项及实际 worker 2 项通过。主目录 339 项通过；独立 code-root 保留 Body probe 的 37 组／95 成员／11 墙／296 关系及全量值、状态和界限一致。140 接收路径（79 新增、61 修改、0 删除）与 98 产品路径一致；25 无关 dirty 文件原样，8 文档按审查合并。接收前 555 保护项及 2148 历史产物哈希全部核验。四项明确基线缓存限制延期处理，不称全库通过。未启动新 Blender、未推远端、未删除 source／outputs；G5、`.6e` 整体与用户正式验收仍开放。阶段 2 跳过、`.6d` 暂缓、`.6f`／阶段 3 不启动、Grid 最终位置暂停。
