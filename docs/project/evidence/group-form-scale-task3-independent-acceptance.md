# Form + Scale Task 3 independent acceptance

Date: 2026-11-24, Europe/Berlin. Independent reviewer: `form_scale_transport_grill`, separate from the implementer. Scope: final Task 3 and the completed implementation slice in the [plan](../../superpowers/plans/2026-11-24-group-form-scale-implementation.md), against the [numerical/output contract](../../superpowers/specs/2026-11-24-group-form-scale-output-numerical-contract.md). `stop-that-shit` was applied in review mode.

**Task 3: SPEC PASS; QUALITY PASS. Whole implementation slice, Tasks 1–3: SPEC PASS; QUALITY PASS**, combining this review with the unchanged, independently accepted Task 1 and Task 2 below. These verdicts cover the declared numerical, publication and supported-source handoff contract. They do not establish architectural/perceptual validity, recipe calibration, all-IFC support or completion of every item under master `.6c`.

通俗地说：最终包保留“这两组各有哪些成员”，再记录成员之间的形态差异和尺寸关系；组仍是对外最小单位。假设一组是三把椅子、另一组是一张桌子，就保留三条“椅子—桌子”比较，各椅子占本组的三分之一，桌子占另一组的全部。没有选出一把赢家椅子，也没有把三把椅子合成一个大轮廓去冒充一件家具。这只能描述成员形态分布有多不同，不能据此判断它们能否共同组成好的使用场景。尺寸关系独立保留，不能因为某条关系在形态汇总中权重为零就删除它。

## Frozen candidate and review ownership

Every command used cwd `D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/form-scale-context-research-20261123`. Root is the sole version writer. This reviewer changed no implementation, tests, IFC, other document, jj/Git state, Blender instance or other workspace. Allowed writes were this note and verifier artifacts under `outputs/design/group_form_scale_acceptance/task3/`.

The released inventory [task3_candidate_sha256_v2.json](../../../outputs/design/group_form_scale_ifc/task3_candidate_sha256_v2.json), SHA256 `8c440e28b59030758485fa9cdc8bea1a7462c1db07f5a330848c1bc7dc25ac60`, contains 16 files: three owned candidate files and thirteen retained artifacts. Every listed hash and byte count matched before and after the independent artifact check. Final direct hash readback again matched the three candidate files.

| Frozen file | SHA256 |
| --- | --- |
| `scripts/design/group_level/run_group_form_scale_ifc.py` | `8d22658aabecfa49a8f3a8903681825ec8a18e06e620f6f61c4ce2f80ac0ff91` |
| `test/test_group_form_scale_ifc.py` | `fa7292dbed3fe2c6ba69a4fbadb4500c257e71d1cbd4b3cc4f3cffa5e2dfb757` |
| `docs/project/evidence/group-form-scale-task3-implementation-report.md` | `438eebe4e4c530369f858ea3d6407436a0ec764303112683feb71af2517683f7` |

Accepted predecessor evidence is reused, rather than rerunning unchanged arithmetic:

- [Task 1 acceptance](group-form-scale-task1-independent-acceptance.md): 39 focused tests and nine independent numerical controls, SPEC/QUALITY PASS. Kernel SHA256 `7708cdf30e1cd5d8c06cb8ccc336f2437a0c817856ce3e53887dcd2b5b6f239e`; test SHA256 `44c118626caf20ed119068dc976c3966cc628ca9e190a8bcc2978d6e5387193a`.
- [Task 2 acceptance](group-form-scale-task2-independent-acceptance.md), SHA256 `a89e85f2cab6c86be19aeba4f4e0bd5c37be7a670630aca6dcf30cd53f4887a7`: final 75 focused tests and six independent controls, SPEC/QUALITY PASS; root accepted parent `2e9551c5`. The final artifact verifier checked the unchanged scene-input/package/test hashes against that record. Its corrected nominal-qualification and distance-member-binding findings remain resolved. The retained first full-suite Windows `os.replace`/WinError 5 failure was followed by a passing single-test rerun and a passing full suite with unchanged bytes; it is not represented as a clean first pass.

## Actually performed independent checks

Commands used the existing main Pixi manifest with `--frozen`; no dependency was installed. The actual Task 3 runner was executed by the implementer, whose receipts this reviewer independently checked. This reviewer did not claim a second complete runner execution or the root's regression suite as their own.

| Independent execution/check | Result |
| --- | --- |
| `pixi run --manifest-path "D:/PROJECTS/understandOtherPackage/order_analyzer/pixi.toml" --frozen python -B -m pytest test/test_group_form_scale_ifc.py -q -p no:cacheprovider` | Exit 0; **27 passed in 1.99s**, no skips. Retained `task3/focused-pytest-exact-body-v2.log`. |
| `exact_source_inventory.py`, executed through the same Pixi Python against the immutable designated IFC | Exit 0; independent exact Fraction cross products establish source vertices, exact-zero faces, positive duplicate aliases and retained source-order triangles for all five selected members; source hash unchanged. |
| Final `verify_exact_body_artifacts.py` invocation below | Exit 0, **PASS**; source/array/accounting, outputs, identities, finite JSON, cache and all frozen hashes verified. |
| Pixi Python AST/documentation and row-objective readback | Exit 0, **PASS**; all 17 runner and 19 test functions have docstrings; the independent sum of all six `cF × transported mass` terms equals published DF exactly in the recorded floating computation. |
| `tools.view_image` opened the actual new `body_samples_plan_side.png` | All five original members, world placement/samples, metre axes, IDs and H/L/W table are legible in plan and side views. The viewed file has SHA256 `f51c718e66c86f0bb74f2918641cc518f7d5181be6a65a34c8a117fe8878f482`. |
| Final `Get-FileHash` readback | Frozen candidate and verifier artifacts match the hashes retained here. |

Successful final artifact command:

```powershell
pixi run --manifest-path "D:/PROJECTS/understandOtherPackage/order_analyzer/pixi.toml" --frozen python -B outputs/design/group_form_scale_acceptance/task3/verify_exact_body_artifacts.py --run-dir outputs/design/group_form_scale_ifc/smoke-20261124-exact-body-v2 --freeze-manifest outputs/design/group_form_scale_ifc/task3_candidate_sha256_v2.json --output outputs/design/group_form_scale_acceptance/task3/exact-body-v2-artifact-check.json 2>&1 | Tee-Object -FilePath outputs/design/group_form_scale_acceptance/task3/exact-body-v2-artifact-check-final.log
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
```

The first verifier invocation stopped on its own outdated freeze-inventory assumption, `KeyError: 'owned_files'`, before substantive checks. Only the verifier was corrected to read v2's `files` list. The failed [first log](../../../outputs/design/group_form_scale_acceptance/task3/exact-body-v2-artifact-check.log) is preserved. The successful [final log](../../../outputs/design/group_form_scale_acceptance/task3/exact-body-v2-artifact-check-final.log) and [PASS JSON](../../../outputs/design/group_form_scale_acceptance/task3/exact-body-v2-artifact-check.json) are distinct files. This tool error is not a production finding and was not concealed by overwriting its log.

## Actual source and complete-surface comparison

Designated immutable IFC: `D:/PROJECTS/understandOtherPackage/order_analyzer/outputs/full-rhino-ifc-2026-09-23/live-rhino-10500-furniture-groups.ifc`, 408618044 bytes, SHA256 `1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`. This hash was checked directly and matches the source hash before/after extraction and independent inventory generation. No source was rewritten.

Selected original groups are A=`ifc-group:0$9EwHOwDKmu25$icFA5wm` and B=`ifc-group:02Kyw_DsPG5BC3j07wct$4`, respectively three and two original members. This actual sample visually contains two chairs plus a round table, and one chair plus a round table; it is not the hypothetical three-chairs-versus-one-table example above. Their complete original member identities survive through input, raw outputs, all six relation rows and provenance.

The independent source inventory uses `fractions.Fraction.from_float` cross products, separate from the producer's common-integer-lattice algorithm. The final verifier compared the **actual saved full vertex and triangle arrays**, not merely counts, extrema or a producer-declared hash. Exact zeros and positive duplicate aliases were also compared individually, converting the baseline's zero-based indices to the producer's one-based audit numbers.

| Original member suffix | Source faces | Exact zero | Positive duplicate aliases | Retained distinct positive | Retained coordinates |
| --- | ---: | ---: | ---: | ---: | ---: |
| `3BK9K_jn5KqxOkE02_Vs5X` | 23105 | 86 | 2 | 23017 | 13130 |
| `3hQEaFtvjG092HW56vRYCV` | 23105 | 85 | 2 | 23018 | 13130 |
| `3zuGuBRlbTjvz0TmSAvDUi` | 2744 | 0 | 0 | 2744 | 1618 |
| `1acyT4JwbKp9$NF3I5PN6A` | 23105 | 76 | 3 | 23026 | 13130 |
| `1pkzGj36LQOgB7c8Dmn6hq` | 2744 | 0 | 0 | 2744 | 1618 |

All five coordinate pools happen to be fully face-referenced. Every expected retained triangle matches the saved production triangle array in source order. Every saved world vertex matches the independent source-coordinate/placement baseline within `1e-12 m`; observed maximum coordinate error is `3.552713678800501e-15 m`. Independent full-source extrema/H comparison gives maximum H error `2.220446049250313e-16 m`. Millimetres are converted once, placement is applied once and explicit up is `[0,0,1]`. Actual placements in this subset have identity bases; rotation/multiple-part behavior is exercised by the focused controls, not established as a new real-source observation.

The source types for chair and table have different stable type IDs but both type Names are `ChairType`. All five members correctly retain `variant_ref=null` and `route=computed_geometry`; this ambiguous name does not fabricate functional identity or geometric equality.

## Published behavior and numerical result

- Five channel types appear in six raw records: two `group_description` records, and one each of `composition_comparison`, `group_member_form_difference`, `member_form_scale_relations`, `spatial_context`. Targets remain original groups or their canonical original-group pair.
- All five member H/L/W values and every one of the six `cF` values are computed. Every relation row carries the actual endpoint dimensions and explicit B/A ratios. The independent check recalculated those ratios from the published endpoints. No second size transport, size threshold, winner or aesthetic score is published.
- The 3×2 balanced transport retains masses `[1/3,1/3,1/3]` and `[1/2,1/2]`, all original members and all explanatory rows. Its cost matrix is `[[0.016978205607029444,0.4985742637105389],[0.002037813905427945,0.49875553140487666],[0.49904865837681917,0.0091536691301775]]`. The published feasible plan has rows `[1/6,1/6]`, `[1/3,0]`, `[0,1/3]` up to floating arithmetic. Independently summing row costs with this plan gives **DF=`0.08965590589812986`**, exactly the published result. Plan uniqueness is not assessed.
- Composition correctly reports different original counts, 3 versus 2, without treating that difference as poor organization. The shape scalar describes centered, uniformly RMS-normalized 3D member Body surfaces after allowed yaw. It does not encode internal arrangement or semantic complementarity.
- No external distance was supplied. `spatial_context=not_available`, its distance list and consumed dependencies are empty, and intrinsic observations remain computed. This actual run does not establish successful real-distance integration; the qualified optional readback and stale/identity failures are covered by unchanged Task 2 acceptance.
- All six runner JSON files pass strict finite parsing, including nested values. The saved raw payload fingerprint was independently recalculated; `raw_cache.raw_output` equals the raw artifact. Cold execution count is 1; warm count is 0, freshness is fresh and payload fingerprint is identical. All thirteen parameter-source strings are explicit.

Recorded implementer timings, independently read from the frozen receipt, are extraction `16.9118078s`, cold package publication/cache `6.0625760s` and warm `4.0845472s`. Package timings exclude IFC extraction, hashing and plotting. These single observations do not establish general 2D/3D/proxy speed ratios or whole-scene performance.

## Resolved substantive failure and support limits

The earlier `exact-body-native-world/v1` candidate is **FAIL**. Independent [surface coverage evidence](../../../outputs/design/group_form_scale_acceptance/task3/surface-coverage-check.json) and [weld diagnosis](../../../outputs/design/group_form_scale_acceptance/task3/surface-weld-diagnostic.json) proved positive source-face loss/replacement beyond exact-zero/duplicate removal. The three chair meshes each had 22991 native triangles, missing 50/51/59 unique positive geometric source faces and adding/replacing 24 each; some source vertices moved by about `5e-5m`. Matching extrema/H therefore did not prove complete-surface fidelity. Historical DF `0.1577991642471444` is disqualified; the v1/v2 DF change cannot be attributed solely to those faces because face ordering also changes finite fixed-seed samples.

Final v2 repairs that concrete handoff by reading direct original triangular `IfcPolygonalFaceSet` Body parts. It removes only exact-zero source faces and exact positive duplicate triangles, before placement/scale arithmetic, retains all source-face-referenced coordinates for dimensions and records reconstructible accounting. It neither welds nor remeshes nor substitutes native meshes. A positive source face collapsed by world floating arithmetic causes rejection. The changed extraction method/version participates in input/cache identity.

This reader deliberately remains bounded: direct triangular parts and identity source WCS only. Mapped/non-PolygonalFaceSet parts, nontriangles, holes, any PnIndex, nonidentity/unresolved source WCS, failed placement and no-positive-surface cases remain explicitly incomplete/unavailable, without deleting original membership or silently substituting Analysis/proxy geometry. Multiple direct parts and Body representations are supported; this is not whole IFC-schema support.

The review establishes the two selected groups/five members/one pair, not all 37 source groups/95 members. Complete source triangles are fidelity relative to the supplied IFC, not a certified manufacturer/CAD/export truth. Finite-sampling, original-export and floating-conversion errors remain unknown separately; the pure fixed-point yaw bound `2 sin(π/(2M))` excludes them and solver error. K=128 and M=36 are explicit engineering settings, not calibrated furniture thresholds. The view is a placement/sample sanity check; real sample-to-surface distances and a separate real L/W rectangle oracle were not computed. Unchanged Task 1 numerical controls cover the sampler and dimensions algorithm.

No unresolved implementation blocker remains within this frozen contract. Architectural interpretation/calibration and broader-source evaluation remain separate. Grid position, arrangement, processed strengths, membership decisions and other paused work receive no authorization or completion claim from this verdict.

## Retained independent artifacts

Paths below are relative to `outputs/design/group_form_scale_acceptance/task3/`.

| Artifact | SHA256 |
| --- | --- |
| `exact_source_inventory.py` | `47b6d37cf93373f4f845e248df665e6435aaf47a64e4837591f987c281dc4d3e` |
| `exact-source-inventory.json` | `8055da3f178d25821384edce5d5306aaf88076e62c205ffa04e30c4fc22129a2` |
| `exact-source-inventory.log` | `71e1f2fa7d9c90a8aa1479dc3f5eb33d6d5a80bf390bbe9ae441961ab4dca072` |
| `verify_exact_body_artifacts.py` | `33b1c7feb27e7d5c3796f2eec893893fc18a9531af89c6ebff032b388dfbcd6f` |
| `exact-body-v2-artifact-check.json` | `c27531d420cad1fcdc22ea5658b9585398674a7c0e2fbde0cb2dd831e721342b` |
| `exact-body-v2-artifact-check-final.log` | `9ef4fc8d2d60b0988d27924a287c53974c206a4fb2e6354a7acd8cf8d7a7e80b` |
| `exact-body-v2-artifact-check.log` (preserved verifier schema error) | `5bd79b459fcf59153775a363127aab875d0cb7f5be3639b4de39641773d4a1d9` |
| `focused-pytest-exact-body-v2.log` | `eb4359e10162ef45da2e1cde437c0ba4e562ed134544b563724e00b98ab31fb4` |
| `final-ast-objective-check-compact.json` | `d355c4b9cfeb9264756f2a5ec9f6863b93e15650076556f616db1ed7f9d0fc0b` |
| `surface-coverage-check.json` (preserved v1 FAIL) | `21e4fbcdda1fff245eba80901457d85850ba78e9dd53d4eadf46d4a9cafd7d99` |
| `surface-weld-diagnostic.json` | `531c7950988cee02426dbe20aff7a0e13131dc61e5922a776987677fa7cdd330` |

The original [source oracle](group-form-scale-source-oracle.md) and `outputs/design/group_form_scale_acceptance/source/source_body_oracle.json` remain unchanged; the latter SHA256 is `8348470ce47e7f120231ce24ad4d178fd11983187efe46a0d9a1ccf1292c7fe6`. The complete original AST/objective command output also remains in `final-ast-objective-check.log`; the compact JSON preserves its relevant result without the repeated large cache contract.

- [x] Frozen final candidate hashes and full retained real-output inventory checked.
- [x] Independent original-source arrays, face accounting, units/placement, identities and all rows checked.
- [x] Final focused tests, finite JSON, objective, cache and actual new image checked.
- [x] Previous native-source failure and verifier schema error preserved with separate successful evidence.
- [x] Task 3 and whole bounded implementation SPEC/QUALITY verdicts recorded.
- [ ] Root-owned final accepted checkpoint and documentation/status convergence; this reviewer performs no version operation.
