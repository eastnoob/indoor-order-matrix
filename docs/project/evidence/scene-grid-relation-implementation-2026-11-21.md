# Scene Grid relation implementation and acceptance

Date: 2026-11-21, Europe/Berlin. Status: implementation and final independent technical acceptance complete; user visual acceptance pending.

## Workline and authority

- Workspace: `D:/PROJECTS/understandOtherPackage/order_analyzer_grid_scene_position_20261121`.
- jj bookmark: `codex/grid-scene-position`; baseline `5d61453f2f76` (accepted prior B/D delivery). Root is the sole version writer. No merge or push.
- Binding specification: [frozen descriptive relation v1](../group-grid-spatial-association-design.md#executable-relation-algorithm-v1--frozen-2026-11-21).
- [Execution plan](../../superpowers/plans/2026-11-20-grid-scene-relation-final-plan.md); persistent scratch ledger `.superpowers/sdd/2026-11-20-grid-scene-relation-final-plan/progress.md`.
- Workflow: project verified-agent-workflow, Superpowers subagent-driven-development and verification-before-completion; jj-native isolated changes replace Git-specific skill scripts. Existing-plan consistency assessment was used; no formal Spec Kit command or new feature artifact is claimed.

## Task 1 — raw scene kernel and package

Accepted local commit: `4a30284a03c2`, change `umxvooxx`.

`features/scene_grid_relation.py` reuses complete Body-union centroid audits and the existing Euclidean pair path. It publishes sorted whole-group nodes and exactly `N(N-1)/2` pairs, including unavailable/invalid pairs with null values and reasons. Every valid pair retains both endpoints, `delta_xy=c_j-c_i`, metres and lineage; `centroid_anchor=true`, `full_body_relation=false`. Full Bodies and all nested Grid channels survive; no route, inferred domain, PCA recomputation or numeric position estimator is added.

`features/scene_grid_relation_evidence_package.py` publishes one `layout_scene/scene_grid_relation` raw output through shared source/dependency/output/storage/freshness types. Explicit current Grid sources/contract are authenticated before cache lookup. Original envelopes remain unchanged; one scene-context envelope binds upstream payload/domain/recipe to raw identity. Valid exact hits skip the kernel and storage write. Processing is absent. The pure kernel handles empty scope; the adapter requires a real nonempty upstream Grid publication, matching existing contracts.

Implementer: 43 new tests passed; pertinent combined regression 279 passed / 12 pre-existing missing-fixture skips in 9.14s. Independent verifier: 157 passed / seven pre-existing missing-fixture skips in 6.10s, exit 0; SPEC PASS / QUALITY PASS, no findings. All four candidate SHA256 values matched before/after independent execution and before root accepted the change. Evidence is in `task-1-report.md`, `task-1-candidate.json`, `task-1-independent-tests.log`, `task-1-review.md` under the scratch ledger directory.

Covered assertions include 3-4-5 displacement, sign/order/count, holed/disconnected/cross-cell Bodies, missing/partial/invalid endpoints, missing direction with retained position, groups-only translation, joint 90-degree transform, source preservation/roundtrip, actual dependency changes, stale/mismatched pre-cache rejection and order-sensitive original PCA contracts. Current IFC authentication remains the caller's responsibility, established by strict authenticated replay in the scene runner.

## Protected baseline

Direction PNG SHA256: `f873ec24894dde64fa0e2ec674a31ee524d764cb98246db0ad552ecfeaffcc83`.

Direction SVG SHA256: `5c1d231e6d5e816aa829f09ef39ae8a5ed2b1f860b486ef2e7269a4fa483c48a`.

Original Grid raw receipt SHA256: `f3ab0036b20f51d39e4d0d4a05b07f7b8620f1963058967cbc410f9c3080889a`.

These are inputs from the prior accepted delivery. The new first view must not modify or relabel old B as a spatial-association result. The second view is copied byte-for-byte. Protected source file hashes are maintained in scratch `baseline.json`; original IFC and retained Body/PCA/registration are read-only.

## Task 2 — runner and two-image delivery

`scripts/design/group_level/run_scene_grid_relation_ifc.py` is a separate designated-source runner. It authenticates current IFC/Body/original-PCA/registration with the unchanged existing loader, copies the accepted raw receipt and requires two raw-only Grid cache hits. It then publishes the new scene package cold and on an identical cache hit. It never enables old B/D processing or falls back to a new Grid/PCA calculation. Existing output directories reject before work.

Delivery: `outputs/design/scene_grid_relation_ifc/run_20261121_scene_relations/`.

The successful real replay took 70.59 seconds: 37 original groups, 95 unique original members, nine finite axes, ten cells, all 666 canonical pairs computed and drawable. Upstream raw identity remains `692126c7951fd257f3a5f4c6cdb3dd93cd92d6140b80a005653cc3c0c8847c30`; the scene raw identity is `b27fe35a03555cd217f666e5831dcee5e4a63eacca22ff50b82915f321d25c4b`. Original IFC SHA256 remains `1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`.

The first result, `grid_position_relations.png/.svg`, shows complete Bodies with holes, all group labels, categorical bay colors, all centroid edges, per-group unrenormalized bay shares and named U/V occupied-domain rules. It neither evaluates a centroid as complete-group position nor assigns a preferred place. Exact overlap, local-axis domain and pair records are in `group_bay_readings`, `local_axis_readings` and `pair_relations` JSON/CSV. PNG SHA256: `a49c588764c9fb2eb52759bf583cbe7c3079901cb913dcc075301dd682f540e8`.

The second result, `grid_direction_deviation.png/.svg`, is the exact accepted original, with hashes above. The manifest binds all 15 payload files, source/query/plane/Grid/PCA/member scope, finite-axis/cell labels, all cache states, pair sign/units/scope, transform policy, missing/coverage conventions and non-evaluated scene scalars. `C` in the share panel denotes computed raw status; unknown remainder and physical coverage remain separate.

Implementer regression: 86 passed / no skips in 41.05s. Independent execution: 86 passed / no skips in 40.55s; SPEC PASS / QUALITY PASS, no actionable findings. A separate real-input harness confirmed strict Grid and scene cache hits while Grid kernel, PCA covariance, scene kernel, processing and saving were forbidden. Independent checks matched protected baseline/source/delivery hashes, exact nested raw, group/member/pair scope and geometry. SVG inspection matched 53 Body component paths, 761 interior rings and unique IDs. Root and independent verifier opened the first PNG and found its labels/shares/finite axes/complete Bodies legible. Reports, exact commands, candidate hashes and harness evidence are retained under the scratch ledger directory. Technical inspection does not claim user visual acceptance.

## Final integrated acceptance

A fresh whole-change reviewer assessed base `5d61453f2f76` through candidate `3cace2e48134`, the frozen specification, complete diff, architecture and actual independent acceptance evidence. Final verdict: **SPEC PASS / QUALITY PASS**, with no actionable Critical, Important or Minor findings. The review is retained in scratch `final-review.md`; no further implementation or repeat execution was required.

Root freshly verified all six frozen Python source/test hashes, four protected old source files, five accepted baseline artifacts, all 15 delivery payloads and the original IFC. Every hash matched. The local Task 2 change remains `pploulxq` on `codex/grid-scene-position`; its final accepted commit is recorded in the scratch progress ledger after this status-only documentation update. The workspace and evidence remain available, with no merge or push. Technical acceptance does not imply user visual acceptance or validate a numeric scene score.

## Limits

No scene position scalar or scene direction aggregate is defined. Bay shares and occupied-domain U/V ratios are descriptive readings, not placement preferences. Centroid edges do not describe all Body boundary relations; anchors may lie in holes or outside disconnected Bodies. The current slice does not validate curved grids, automatic multi-Grid selection, an inferred furniture-free domain, causal/design-intent claims or live UI integration. Technical visual inspection and future user acceptance are separate.
