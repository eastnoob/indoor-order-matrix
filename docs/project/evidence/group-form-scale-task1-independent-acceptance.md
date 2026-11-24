# Form + Scale Task 1 independent acceptance

Date: 2026-11-24, Europe/Berlin. Reviewer/verifier: `form_scale_readiness`, separate from the Task 1 implementer. Scope: [implementation plan Task 1](../../superpowers/plans/2026-11-24-group-form-scale-implementation.md), against the [final contract](../../superpowers/specs/2026-11-24-group-form-scale-output-numerical-contract.md). Task 2 source/publication work and Task 3 IFC/view acceptance are pending and are not claimed here.

**SPEC PASS. QUALITY PASS.** No substantive Task 1 finding remains. The result is mathematical-kernel acceptance, not furniture discrimination, perceptual calibration or architectural-validity acceptance.

## Frozen workline and bytes

- Cwd: `D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/form-scale-context-research-20261123`.
- Workspace: `form-scale-context-research-20261123`.
- Workline identities inherited from the existing ledger: design base change `pxuwxzwpyyly`, commit `ffdd59815c78`; implementation start change `wruvwttlqlny`, commit `7a823f6a912b`; root is the sole version writer. This verifier ran no jj/history operation.
- Candidate source, tests and implementation report were hashed before execution and after all acceptance commands. All three matched the root-supplied frozen values below.

| File | SHA256 before and after |
| --- | --- |
| `features/group_form_scale.py` | `7708cdf30e1cd5d8c06cb8ccc336f2437a0c817856ce3e53887dcd2b5b6f239e` |
| `test/test_group_form_scale.py` | `44c118626caf20ed119068dc976c3966cc628ca9e190a8bcc2978d6e5387193a` |
| `docs/project/evidence/form-scale-task1-implementation-report.md` | `a3c113227c001a0dc8f2e83b5732860d4825b46c66712204135a498394fd06fb` |

## Actually executed checks

All commands ran from the cwd above through Pixi. Interpreter: this workspace's `.pixi/envs/default/python.exe`. Actual versions: Python 3.12.13, NumPy 2.4.3, SciPy 1.17.1, SciPy-bundled HiGHS 1.12.0. The separate installed `highspy` package was not substituted for this backend.

| Command/check | Exit | Observed result |
| --- | --- | --- |
| `Get-FileHash features/group_form_scale.py,test/test_group_form_scale.py,docs/project/evidence/form-scale-task1-implementation-report.md -Algorithm SHA256` | 0 | Three hashes matched the frozen candidate |
| `pixi run python -c "import sys,numpy,scipy; from scipy.optimize._highspy import _core; print(sys.executable); print(sys.version); print('numpy',numpy.__version__); print('scipy',scipy.__version__); print('highs',_core.HIGHS_VERSION_MAJOR,_core.HIGHS_VERSION_MINOR,_core.HIGHS_VERSION_PATCH)"` | 0 | Interpreter and actual backend versions above |
| `pixi run pytest test/test_group_form_scale.py -q` | 0 | **39 passed in 1.49s**, no skips |
| `pixi run python outputs/design/group_form_scale_acceptance/task1/independent_controls.py` | 0 | **9 independent controls passed**; the script checks the three frozen hashes before and after its calculations |
| Pixi Python AST check over every function in both candidate Python files | 0 | `missing_docstrings []` |
| Final Pixi Python SHA256 readback plus independent-result JSON validation | 0 | All three candidate hashes unchanged; independent result status PASS and control_count=9 |

The first independent-control invocation completed successfully. It was invoked once more through a PowerShell capture wrapper to retain its raw output and explicit `independent_controls_exit=0`; no candidate changed between those runs. The unit suite was not repeated.

## Independent numerical basis

The ephemeral control script does not call another optimizer to establish the point-cost expectation. For K=5 it exhaustively enumerates all 120 point permutations at each of four explicit z-yaw matrices, using direct Euclidean norms and averaging by K. Group transport expectations use full permutation enumeration or exact uniform-mass arithmetic, separate from SciPy's LP result.

| Control | Independent expectation and observed result |
| --- | --- |
| Nonzero point assignment | Brute-force mean Euclidean oracle `0.5123343199379424`; candidate exactly the same |
| Allowed 90° grid yaw | Residual `2.2571199282542106e-16`, within the declared numerical precision |
| Tipping excluded | 90° x-tip remains nonzero: brute-force yaw-only oracle and candidate both `0.5223537705453146` |
| Uniform 3×3 transport | Enumerated permutation mean `0.3`; candidate `0.3` |
| Nonzero 3×1 transport | Exact mean of `.2,.5,.8` is `.5`; candidate `.5` and each transported mass is 1/3 |
| Uniform 2×3 transport | Exhaustive six-equal-atom enumeration `0.21666666666666665`; candidate `0.21666666666666667` |
| Acute scalene triangle ambiguity | Horizontal points `(0,0),(4,0),(1,2)` have minimum rectangle area 8 and joint side alternatives `(4,2)`, `(8/√5,√5)`, `(√13,8/√13)`. Candidate retains all three, marks L/W ambiguous and independently measures H=3 |
| Body dimensions versus sampling recipe | Changing K from 5 to 11 and seed from 23 to 91 leaves the complete dimension result identical |
| Equal-side rectangle axis ties | A 2×2 square retains computed L=W=2 with nonunique axes |

These are labelled arithmetic controls, not invented furniture or a surrogate reality dataset. No IFC was read, extracted or changed; no Blender operation or scene view was performed.

## Specification review

- Required immutable recipe fields, K≥2/M≥1, explicit unit up and actual HiGHS tolerance floor are checked; no implicit defaults or unusable advertised point iteration budget were introduced.
- Surface sampling uses triangle area probabilities and square-root barycentric sampling with an explicit seed. Per-part triangulation and positive finite area checks do not silently drop a required bad part. Whole-Body dimensions remain independent of sampling.
- Center/RMS normalization is uniform only. The point objective is average Euclidean distance, with only proper up-axis rotations. Canonical member-pair reuse shares the scalar and reverses explanatory assignment/yaw without independent reverse resampling.
- Outer transport uses all original members with 1/n and 1/m masses. Original counts and every member Cartesian row remain explicit; missing cF nulls complete DF without renormalizing. The actual LP budget and feasibility/duality diagnostics are applied.
- H comes from complete vertex extrema along up. Horizontal minimum boxes enumerate hull-edge candidates; equal-side axis ties and differing-side ties have separate behavior. Each ratio requires independently computed, strictly positive endpoint dimensions, with B/A direction and no Infinity.
- Unknown nominal types do not block geometry, nominal equality does not fabricate geometric zero, and size ownership survives the full relation table independently of the optimal shape plan.
- Finite JSON, per-quantity reasons, theoretical range validation, replay and independence from unrelated groups are exercised. No DS|F, threshold/classifier, support or second scale optimization appears.
- Point sampling error, Body tessellation error and solver error are not represented as the pure yaw-grid error bound. The code does not claim actual IFC or perceptual acceptance.

## Quality review and remaining scope

The functions have English docstrings and purpose comments for the nontrivial numerical and source boundaries. Geometry, sampling, measurement, point assignment, transport and quantity status are separate focused helpers; the public types use existing neutral meshes/groups. No shared framework, adapter, registry, model export or dependency was changed by Task 1.

No substantive quality finding was identified in these frozen files. The pinned private SciPy HiGHS version-readback dependency is documented and accurate for the locked environment; a future SciPy upgrade must review that binding. This is a known dependency boundary, not a defect in the current pinned candidate.

**Visual: omitted.** The acceptance question is numerical arithmetic and typed neutral-fact behavior, established by exact controls and source review. Actual source-to-mesh/sample placement belongs to Task 3's real IFC view. Source Body/variant qualification, actual source-envelope lineage, raw cache/freshness, distance references and five-channel publication remain Task 2 responsibilities.

## Retained verifier artifacts

- [Independent script](../../../outputs/design/group_form_scale_acceptance/task1/independent_controls.py), SHA256 `2c084e7d275d4451e945fa793103c966eb76e1ce4fc274ea6dc4efdcf339069c`.
- [Independent result](../../../outputs/design/group_form_scale_acceptance/task1/independent-controls.json), SHA256 `013655bbf3bdcfd438dd6084afd53acc0d9a44e1d2892d7165c2b4f96d7bb5d7`.
- [Raw independent-control log](../../../outputs/design/group_form_scale_acceptance/task1/independent-controls.log), SHA256 `013655bbf3bdcfd438dd6084afd53acc0d9a44e1d2892d7165c2b4f96d7bb5d7`.

No implementation/test/source/history edit was made by this verifier. Only this acceptance record and the explicitly allowed ignored verifier scripts/logs were written. Root remains responsible for checking these hashes before any accepted local version operation.
