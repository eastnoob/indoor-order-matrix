# Form + Scale Task 2 independent acceptance

Date: 2026-11-24, Europe/Berlin. Verifier/reviewer: `form_scale_readiness`, separate from the Task 2 implementer. Scope: neutral Body handoff, five-channel publication, parameter/source identity, raw storage/reuse and optional distance readback in [plan Task 2](../../superpowers/plans/2026-11-24-group-form-scale-implementation.md), against the [final output/numerical contract](../../superpowers/specs/2026-11-24-group-form-scale-output-numerical-contract.md). This record applies to the final frozen bytes below.

**SPEC PASS. QUALITY PASS.** Both substantive review findings were corrected and independently checked. No unresolved Task 2 implementation blocker remains. Real IFC extraction/placement, architectural discrimination, perceptual calibration and Task 3 acceptance are outside this verdict.

## Workline and frozen candidate

- Cwd for all commands: `D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/form-scale-context-research-20261123`.
- Workspace: `form-scale-context-research-20261123`. Accepted Task 1 parent supplied by root: change `wruvwttlqlny`, commit `81b0c533`. Task 2 initial workline identity from the root ledger: change `quxuoutu`, initial commit `dcc048fe`. These are workline references, not substitutes for the actual frozen byte hashes.
- Root is the sole version writer. This verifier performed no jj/Git operation and modified no production code, test, shared implementation, model, IFC or other workspace. Allowed writes were this record and ignored scripts/logs under `outputs/design/group_form_scale_acceptance/task2/`.
- Root froze the revised candidate after fixing the findings. All four hashes matched before the final executions, inside the independent-control script before/after, and in final `Get-FileHash` readback.

| File | SHA256 before and after final acceptance |
| --- | --- |
| `features/group_form_scale_scene_input.py` | `18e12f2603806bd1b798f916a0cc8a59cc1e57d2237e8eb20a2e2d39563d999c` |
| `features/group_form_scale_evidence_package.py` | `a49a564f7539dcb39d29ba1ca1807b7233811a5760a92bbd257022fcfe577164` |
| `test/test_group_form_scale_evidence_package.py` | `356358c87043f808b076750cd4ab4a964301e7501003f289fcfd2d15a94f8667` |
| `docs/project/evidence/group-form-scale-task2-implementation-report.md` | `d9a03ee125a8423628a4a2d7f6475ea51042af6ca69fb3bf6898c8ad38ba9fb2` |

Accepted Task 1 bytes remained unchanged: kernel `7708cdf30e1cd5d8c06cb8ccc336f2437a0c817856ce3e53887dcd2b5b6f239e`; its tests `44c118626caf20ed119068dc976c3966cc628ca9e190a8bcc2978d6e5387193a`.

## Actually executed acceptance

Interpreter: this workspace's `.pixi/envs/default/python.exe`. Actual environment readback: Python 3.12.13, NumPy 2.4.3, SciPy 1.17.1, SciPy-bundled HiGHS 1.12.0. The separate installed highspy package was not substituted for the invoked backend. No dependency was installed.

| Execution | Exit | Observed result |
| --- | --- | --- |
| Initial frozen candidate: `pixi run pytest test/test_group_form_scale.py test/test_group_form_scale_evidence_package.py -q` | 0 | 63 passed in 3.69s; subsequent independent review found the nominal-qualification defect despite these passing tests |
| Final frozen candidate: same focused command, first execution | 1 | 74 passed, 1 failed in 5.66s; failure was `test_source_revision_change_invalidates_cached_readings` at shared `os.replace(partial, raw.json)` with Windows `PermissionError: [WinError 5] Access is denied` |
| `pixi run pytest test/test_group_form_scale_evidence_package.py::test_source_revision_change_invalidates_cached_readings -q` | 0 | 1 passed in 2.03s, with unchanged candidate bytes |
| Final focused command, necessary complete rerun | 0 | **75 passed in 3.33s**, no skips |
| `pixi run python outputs/design/group_form_scale_acceptance/task2/independent_controls.py` | 0 | **6 independent controls passed**; candidate hashes unchanged before/after |
| Environment version readback and final `Get-FileHash` | 0 | Environment above; final four candidate and accepted Task 1 hashes unchanged |

The independent script was first executed with five controls, then once with the sixth exact-membership control added. All executed controls passed. The focused suite was repeated only after the observed failure. Its OS-level cause was not isolated; successful reruns support the current acceptance, and the failed execution remains retained rather than being reported as a clean first run. No shared storage fix or speculative retry mechanism was added.

## Findings and corrections

1. **Missing Body bypassed nominal qualification.** The initial runner checked `variant_ref` evidence only inside `if body.meshes`. An explicit empty-geometry `MemberBody` carrying only `type_ref='chair'`, `variant_ref='same-spec'` and empty provenance made composition publish `computed/same` and claim a complete effective-variant multiset. DF was correctly null, but the nominal claim was unsupported. The revised runner validates variant evidence independently of mesh presence. The adapter also preserves independently qualified nominal facts when Body qualification fails. Independent execution now rejects an unsupported specification label, accepts an explicitly evidenced nominal specification, and retains DF=null when Body is absent.
2. **Broad geometry references were mistaken for complete original membership.** Root identified the initial real-run seam mismatch: Body source references include original member IDs, GlobalIds and STEP representation/part references, while the existing distance runner publishes declared original member refs. Equality with every Body provenance reference would reject legitimate distance results. The correction normalizes the complete distance list to `group.member_refs`, allowing only the original ID or an alias explicitly bound by matching `source_object.id/source_id`. It requires each original member exactly once, rejecting missing, additional, duplicated, ambiguous or representation-only references. Independent execution exercised both valid identity routes and the missing/representation/duplicate failures.

Both corrections remain at the input/readback boundary. Neither changes the accepted mathematical kernel, distance algorithm, shared classes or public room model.

## Independent controls and numerical basis

The script imports existing arithmetic input builders, but its assertions, cache call counting, source/membership cases and analytic geometry expectations were written by this verifier. These are arithmetic and publication controls, not invented furniture observations.

| Control | Independent expectation and observed result |
| --- | --- |
| Canonical pair identity, explicit selection and scale direction | Groups with Unicode, quotes and commas retain JSON-safe canonical identity. An explicit reversed/duplicated request publishes one pair. Three original groups plus four pair channels give seven outputs; both original A members remain as two rows. Direct complete-Body arithmetic gives B/A ratios 3 and 1.5, observed for H/L/W |
| Independent per-quantity ambiguity | A prism over `(0,0),(4,0),(1,2)` has H=3 and equal-area horizontal rectangles with different side lengths. The publisher retains ambiguous L/W and unavailable horizontal ratios while H=3, rH=1 and DF=0 remain computed; the table is partial, DF is computed |
| Cache and external freshness | Instrumented kernel executions are exactly two across cold/fresh, warm/fresh and stale requests. Warm reuse executes no kernel. Freshness change changes the receipt identity, strips current distance values and external consumed lineage, and leaves intrinsic observations and their source references identical |
| Nominal facts with no Body | Unqualified non-null variant is rejected. Independently evidenced matching nominal composition is `same`; missing Body still yields DF=null |
| Parameters, source identity and geometry invalidation | All 13 parameter specs are required, exposed and recompute-required; all actual source labels are nonempty, effective/calculated values agree. Actual group input envelopes exist. Changing B's complete Body invalidates warm reuse and gives rH=rL=rW=4. AST check found no missing function docstrings in the two production modules |
| Complete original membership with rich Body references | Complete original member IDs and complete explicitly bound GlobalId aliases pass. An omitted original member, a STEP representation used as a member, or both aliases for one original member fail; rejected rows carry no usable distance value |

## Specification and quality review

- The public unit is the original authored group; nested original members explain the original group/pair. Requested membership, counts and every n×m member row survive missing geometry. There is no new winner, membership assignment, form threshold, aesthetic score, neighborhood weighting or scale transport.
- The five stable channels have their declared targets and semantic scales. DF is a scalar or null with `[0,sqrt(2)]`, endpoint meanings and diagnostics/provenance. Structured tables have no fake common numerical axis. Nested quantities retain individual status, reason, scale and source references; one unavailable dimension does not erase a valid height or form reading.
- Geometry input requires explicit selected Body, exact mesh/representation identities, completeness, frame, already-applied transform, extraction method/version and actual geometry-error facts. Neutral world-space vertices/analysis units are passed unchanged; source millimetres and placements are not replayed. Analysis proxy geometry is not an implicit fallback. Caller completeness assertions remain a documented trust boundary, not a claim that omitted source parts can be discovered here.
- All 13 effective parameters and explicit source labels use the existing snapshot contract. Actual sampler/backend versions and source facts are recorded. Actual input envelopes bind exact group/member geometry, context and recipe; intrinsic channels cite those real inputs, rather than sibling outputs or literature placeholders.
- Optional distance consumption uses typed existing package/output/target/channel references and source lineage, a full revisioned source fingerprint, the exact frame/plane and complete normalized original membership. Freshness and channel status remain distinct. Stale/unavailable or unbound values are audit-only; intrinsic outputs remain available. The original distance algorithm is never invoked or copied.
- V1 deliberately supports the existing combined raw distance path. Independent semantic distance ports whose registration lacks the full revision binding remain audit-only. This explicit boundary is not an unfinished Task 2 requirement and is not claimed as numerical consumption support.
- Existing evidence templates, parameter schema, contract/freshness and raw storage own lifecycle behavior. Warm reuse skips the numerical kernel; relevant recipe/source/geometry/scope/context changes invalidate the receipt. Processing is absent by explicit raw-only design. No duplicate registry/cache framework, shared model/export change or new dependency was introduced.
- English function docstrings and purpose comments cover the nontrivial geometry/source handoffs. The adapter, input binding, numerical kernel, publication and storage boundaries remain separate. No substantive quality finding remains in this frozen Task 2 candidate.

**Visual: omitted.** The Task 2 correctness questions are metadata, source/membership identity, finite serialization, status, freshness and executable cache behavior. A scene image cannot prove those properties. Real IFC Body/source/sample placement and architectural applicability belong to Task 3 and later calibration; this verifier did not read/extract the designated IFC or operate Blender for Task 2.

## Retained evidence

All paths below are inside the allowed ignored `outputs/design/group_form_scale_acceptance/task2/` directory.

| Artifact | SHA256 |
| --- | --- |
| `independent_controls.py` | `7f4575a3effee164d840463acda17a83855f1bc9ad64801f1739154a9c1abe84` |
| `independent-controls.json` | `9ffb3a45e80527805781b644155fc11fba7485ee55692fb4dd45bd82a7a8bb83` |
| `independent-controls.log` | `3d40e7a2eb29c42cd524b0614873f223de4c335cedc339570e7d79845689c52f` |
| `focused-pytest.log` (initial candidate, 63 pass) | `84a7115790de71f2de01aa38f8eacc8394a92e12a7d97458c1647fb65fa24176` |
| `focused-pytest-final.log` (final candidate, retained OS failure) | `e9e93fd66020dd8cf5b2a2cc7d8e026b54d961649f17dd5b18fe3cd3c0545346` |
| `source-invalidation-rerun.log` | `47c409c0d02c9c3d4ce4277b37dce9be7871f9cfb9f76779df0f45d96404f315` |
| `focused-pytest-final-rerun.log` (75 pass) | `e917578ff95a869177b1853bdf6a658d8813fc52b4b7a4b61ef660f62157cb32` |

Root remains responsible for checking the accepted byte hashes immediately before its local jj checkpoint. This record neither performs that version operation nor marks the whole `.6c`, Task 3, Grid final position or arrangement work complete.
