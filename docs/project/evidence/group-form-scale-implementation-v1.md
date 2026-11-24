# Form + Scale v1 implementation evidence and ledger

Plan: [2026-11-24 implementation](../../superpowers/plans/2026-11-24-group-form-scale-implementation.md). Spec: [final contract](../../superpowers/specs/2026-11-24-group-form-scale-output-numerical-contract.md).

## Workline and authority

- Date: 2026-11-24, Europe/Berlin. User authorized readiness self-check, implementation design and code.
- Workspace: `form-scale-context-research-20261123`, `D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/form-scale-context-research-20261123`.
- Design base accepted locally: change `pxuwxzwpyyly`, commit `ffdd59815c78`.
- Implementation start: change `wruvwttlqlny`, commit `7a823f6a912b` (empty at start). Parent main integration: `e7650fa44b3a9426cddb02cccc318433b47884f7`.
- Version writer: root only. Existing task-owned workspace is suitable; no push/merge or deletion. jj installed help inspected. Read-only revision views use `--ignore-working-copy`; actual candidate files/hashes separately establish bytes.
- Environment confirmed through Pixi: SciPy 1.17.1, Shapely 2.1.2, NumPy 2.4.3; Python remains locked to 3.12.13.

## Readiness and coverage assessment

`form_scale_readiness`: PASS, no unresolved semantic/main-algorithm blocker. Form difference need not be labelled repeated/non-repeated. Finite sampling fidelity and real discrimination remain validation limits, not a reason to restart design.

This is an assessment against existing artifacts, not execution of formal Spec Kit commands.

| Task(s) | Shared boundary / self-consistency check | Result |
| --- | --- | --- |
| 1 | Tests and implementation both use mean Euclidean assignment, full balanced member mass, Body dimensions and independent quantities | Consistent; no hidden solver controls |
| 2 | Tests and files use the same Task 1 types and result keys; source adapter resolves facts without scoring | Consistent; no framework/model change |
| 3 | Real run consumes Task 2 entry and records explicit actual recipe, scope, hashes and view | Consistent; subset smoke is not whole-scene/aesthetic acceptance |
| 1→2 | MemberBody/FormScaleRecipe/calculate result keys declared before dispatch | Same signatures and ownership |
| 2→3 | run_group_form_scale_package and native neutral Body handoff | Same input/context/source responsibilities |
| 1→3 | Mathematical controls vs actual IFC proof | Kept distinct; real placement uses actual source view |

Root interpretation: user authorization supersedes generic skill pauses for another execution-method approval. Project workflow/jj guidance supersedes skill Git/worktree commands and automatic workspace deletion. Independent read-only explorers are not implementation writers.

## Task progress

- Task 1: root accepts the frozen numerical kernel after [independent SPEC PASS / QUALITY PASS](group-form-scale-task1-independent-acceptance.md): 39 focused tests and 9 independent arithmetic controls passed. [Implementation report](form-scale-task1-implementation-report.md) records RED/GREEN, the exact downstream interface and limits. Root readback matches kernel `7708cdf30e1cd5d8c06cb8ccc336f2437a0c817856ce3e53887dcd2b5b6f239e`, tests `44c118626caf20ed119068dc976c3966cc628ca9e190a8bcc2978d6e5387193a`, and acceptance record `f884505e29cc28914e2f9801330cbcd0027ed22c9de787636c4314f7dbdbe8d9`. Actual SciPy-bundled HiGHS is 1.12.0; standalone highspy is not this path's solver. Local accepted commit is recorded after the root version operation.
- Task 1 accepted local version: change `wruvwttlqlny`, commit `81b0c533` (`feat(form-scale): add verified Body form and dimension kernel`). Root was the sole version writer.
- Task 2: root accepts the repaired frozen adapter/package after independent **SPEC PASS / QUALITY PASS**, 75 focused tests and six additional independent controls. Change `quxuoutu`, initial empty commit `dcc048fe`, parent accepted Task 1 `81b0c533`; root remains the version writer. The initial 63-test candidate was rejected: unqualified non-null `variant_ref` escaped validation without meshes, and broad Body provenance refs were incorrectly treated as distance member IDs. Both findings are closed in the revised candidate. A transient Windows `os.replace` WinError5 in the first revised suite is retained in the independent logs; the unchanged failed test passed on retry and the final full 75-test suite passed. See [independent acceptance](group-form-scale-task2-independent-acceptance.md) and [implementation report](group-form-scale-task2-implementation-report.md). Root readback matches scene adapter `18e12f2603806bd1b798f916a0cc8a59cc1e57d2237e8eb20a2e2d39563d999c`, package `a49a564f7539dcb39d29ba1ca1807b7233811a5760a92bbd257022fcfe577164`, tests `356358c87043f808b076750cd4ab4a964301e7501003f289fcfd2d15a94f8667` and report `d9a03ee125a8423628a4a2d7f6475ea51042af6ca69fb3bf6898c8ad38ba9fb2`. Visual omitted for this metadata/cache/serialization slice. No shared framework/kernel/model changes.
- Task 3 historical preparation: `form_scale_ifc_runner_impl` was preparing only its separate runner/tests/report against the settled Task 2 API while Task 2 finishes. Numerical/source acceptance and accepted versioning remain dependent on Task 2. Root will use selected jj paths so unaccepted Task 3 bytes cannot enter the Task 2 commit. This bounded overlap avoids idle time; implementation writers have disjoint file ownership. A different source reviewer is independently deriving the five actual members' complete-Body world extrema from original IFC face coordinates and placements, without the kernel/native mesh producer.
- Task 2 accepted local version: change `quxuoutu`, commit `2e9551c5` (`feat(form-scale): publish verified source-bound descriptive evidence`). Independent acceptance record SHA256 `a89e85f2cab6c86be19aeba4f4e0bd5c37be7a670630aca6dcf30cd53f4887a7` matched root readback. Selected-path commit kept all unfinished Task 3 code/report/source-oracle documentation in working child `kuuywysn` (initial commit `b9e12469`). Actual IFC runner execution was authorized to start only after this acceptance.

## Shared regression and environment

Root ran `pixi run pytest test/test_field_core.py test/test_evidence_package_output.py test/test_evidence_package_parameters.py test/test_evidence_package_freshness.py test/test_evidence_package_readback.py test/test_package_analysis_context.py -q` in the task workspace. Initial result was 185 passed / one failure: the existing two-namespace subprocess import test assumes the checkout directory is named `order_analyzer`; this jj workspace has a different name, so `import order_analyzer` was unavailable. No source/test changes were made for this environment issue.

A task-only junction `outputs/design/group_form_scale_acceptance/namespace/order_analyzer` points to this exact workspace. With its parent supplied as the subprocess-inherited `PYTHONPATH`, the same command passed **186 tests in 7.12s**, exit 0. The original environment variable was restored. The retained log is `outputs/design/group_form_scale_acceptance/shared-regression.log`. Both namespace imports therefore resolve the current workspace bytes, not the main checkout.

## Acceptance limits

At ledger creation no IFC extraction or numeric run had occurred. Tasks 1–3 are now independently accepted within the bounded implementation contract. The first real Task 3 run remains rejected for form-source fidelity despite matching extrema: native near-vertex merging lost unique positive-area facets in three members. Retained `smoke-20261124` artifacts and independent `surface-coverage-check.json`/`surface-weld-diagnostic.json` record that failure; its DF is not accepted. The accepted bounded repair directly reads saved triangular Body, preserves all referenced vertices and declares exact zero-area/duplicate treatment. `smoke-20261124-exact-body-v2` passed complete source-array comparison for the selected five members. No kernel, package or shared adapter change was required for this finding.

Finite sampling fidelity, recipe calibration, complete-scene performance and architectural interpretation remain open. Existing Grid D/final-position and arrangement boundaries stay unchanged.

## Task 3 corrected candidate and root readback

The frozen candidate is `exact-body-source-triangles-world/v2`: runner
`8d22658aabecfa49a8f3a8903681825ec8a18e06e620f6f61c4ce2f80ac0ff91`,
tests `fa7292dbed3fe2c6ba69a4fbadb4500c257e71d1cbd4b3cc4f3cffa5e2dfb757`,
implementation report `438eebe4e4c530369f858ea3d6407436a0ec764303112683feb71af2517683f7`.
See [Task 3 report](group-form-scale-task3-implementation-report.md) for the exact
CLI, supported geometry, retained original-face accounting, before/after source
SHA and the old rejected candidate. Its frozen manifest is
`outputs/design/group_form_scale_ifc/task3_candidate_sha256_v2.json`.

Root ran `pixi run pytest test/test_group_form_scale.py test/test_group_form_scale_evidence_package.py test/test_group_form_scale_ifc.py -q`
in this workspace: **102 passed in 5.02s**, exit 0. Log:
`outputs/design/group_form_scale_acceptance/focused-final-v2-regression.log`.
The accepted Task 1/2 files and tests still match their original hashes; no shared
code changed after the 186-test shared regression, so its evidence is reused.

The corrected real run is
`outputs/design/group_form_scale_ifc/smoke-20261124-exact-body-v2/`:
2 original groups / 5 distinct members / 1 group pair / 6 member rows, all H/L/W
and cF computed. DF=`0.08965590589812986` is one uncalibrated descriptive reading,
not a repeated/nonrepeated judgement. Original member mass is 1/3 versus 1/2;
missing distance remains unavailable. K=128, M=36, seed=20261124 and all tolerances
are explicit engineering inputs. The fixed-point yaw-grid bound excludes
sampling, original export and solver error.

Single-run parse/extraction: 16.9118078s; cold package/cache: 6.0625760s with
kernel count 1; warm package/cache: 4.0845472s with kernel count 0, raw hit and
identical payload. Package times exclude extraction, hashing and plotting. They
establish the tested cache behavior, not a general speed factor.

Root directly viewed the new plan/side PNG: the first group visibly contains
two chair-shaped members and a round-table-shaped member; the second one of
each. Original IDs, sample overlays, explicit vertical range and metre H/L/W
table are legible. This verifies the depicted source/sample placement, not
surface coverage by sight or semantic function from shape. PNG SHA256:
`f51c718e66c86f0bb74f2918641cc518f7d5181be6a65a34c8a117fe8878f482`.

## Final independent acceptance and local version

[Final independent acceptance](group-form-scale-task3-independent-acceptance.md)
returns **Task 3 and Tasks 1–3 whole bounded implementation SPEC PASS / QUALITY PASS**.
The reviewer actually ran 27 runner tests; independently derived exact source
surface accounting with Fraction arithmetic; compared every saved full world
vertex and retained triangle; checked all six rows, dimensions/ratios, full member
mass, DF objective, finite JSON, source identity, raw replay and the actual new PNG.
It reuses unchanged Task 1/2 acceptance rather than claiming new arithmetic proof.
Acceptance record SHA256:
`3a4032a3649bc90f9b17ef2305af5b3e0c58b913a734998f91b67966f9268441`.
The first verifier manifest-key error and old native failure remain in separate
retained logs; successful artifact verification is `exact-body-v2-artifact-check-final.log`.

Root's immediate precommit readback matched all 18 candidate/evidence/artifact
hashes. Accepted Task 3: change `kuuywysn`, commit
`5fd6bc645b643200bfd1f75dbdb371948d04b683`
(`feat(form-scale): verify exact IFC Body source and executable runner`).
Selected-path commit preserved the eight root status/design documents in child
`sxwvnoor` (initial commit `ab863381`) for this final convergence checkpoint.
No push, merge, shared-master change, other-workspace write or deletion occurred.

The architecture map/memory, index, existing master `.6c`, plan and research §8
now distinguish this accepted first implementation from calibration/full-scene
architectural acceptance. Master `.6c` stays open; arrangement and Grid position
remain paused. Newly added local implementation links resolve. A wider scan found
four historical artifact links absent from this isolated workspace; root confirmed
all four already occur in the accepted parent and did not rewrite their history.

No in-scope implementation blocker remains. Next work, if selected by the owner,
is actual-source sampling/yaw sensitivity and 37-group architectural interpretation,
not a restart of algorithm design or automatic implementation of another package.
