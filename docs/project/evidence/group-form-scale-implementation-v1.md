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
- Task 3: `form_scale_ifc_runner_impl` is preparing only its separate runner/tests/report against the settled Task 2 API while Task 2 finishes. Numerical/source acceptance and accepted versioning remain dependent on Task 2. Root will use selected jj paths so unaccepted Task 3 bytes cannot enter the Task 2 commit. This bounded overlap avoids idle time; implementation writers have disjoint file ownership. A different source reviewer is independently deriving the five actual members' complete-Body world extrema from original IFC face coordinates and placements, without the kernel/native mesh producer.

## Shared regression and environment

Root ran `pixi run pytest test/test_field_core.py test/test_evidence_package_output.py test/test_evidence_package_parameters.py test/test_evidence_package_freshness.py test/test_evidence_package_readback.py test/test_package_analysis_context.py -q` in the task workspace. Initial result was 185 passed / one failure: the existing two-namespace subprocess import test assumes the checkout directory is named `order_analyzer`; this jj workspace has a different name, so `import order_analyzer` was unavailable. No source/test changes were made for this environment issue.

A task-only junction `outputs/design/group_form_scale_acceptance/namespace/order_analyzer` points to this exact workspace. With its parent supplied as the subprocess-inherited `PYTHONPATH`, the same command passed **186 tests in 7.12s**, exit 0. The original environment variable was restored. The retained log is `outputs/design/group_form_scale_acceptance/shared-regression.log`. Both namespace imports therefore resolve the current workspace bytes, not the main checkout.

## Acceptance limits

Implementation and reality acceptance are not yet claimed. No new IFC extraction, numeric run or performance measurement has occurred at this ledger's creation. Existing Grid D/final-position and arrangement boundaries stay unchanged.
