# Form + Scale Task 3 implementation evidence

Date: 2026-11-24. Status: **exact-source v2 repair implemented; implementer checks
PASS; independent Task 3 acceptance pending**. The earlier native-mesh candidate
was independently rejected for source-surface loss. Its files remain unchanged.
This report does not assert independent acceptance or user architectural approval.

Workspace: `form-scale-context-research-20261123`, absolute path
`D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/form-scale-context-research-20261123`.
Task 1 accepted base: `81b0c533`; Task 2 accepted parent: `2e9551c5`
(change `quxuoutu`); Task 3 working change: `kuuywysn`. Root is the sole version
writer. This worker has performed no jj/Git/history operation. Owned tracked files
are the runner, `test/test_group_form_scale_ifc.py`, and this report. Generated
receipts stay under ignored `outputs/design/group_form_scale_ifc/`.

## Corrected source handoff

The extraction/cache method is now `exact-body-source-triangles-world/v2`.
`read_exact_body_part` reads the selected Body's **original direct triangular
IfcPolygonalFaceSet**, without calling the native mesher. All Body representations
and all their parts are visited. Analysis and unnamed representations never
substitute for Body. Original member identities remain present on failure.

The retained surface and dimension input have separate exact rules:

1. Convert each original finite binary-float coordinate to its exact integer
   ratio. Its denominator is a power of two. Express coordinates on the largest
   common denominator and compute integer edge cross products. A face is zero
   only when all three exact cross components are zero, **before** metre or
   placement arithmetic. There is no area epsilon or welding tolerance.
2. For positive faces, sort the three exact coordinate tuples. Exactly identical
   unordered triangles alias to the first positive source face, regardless of
   winding or repeated coordinate-pool entries. Only these duplicates are removed.
3. Preserve every coordinate referenced by any source face, including zero and
   duplicate faces, for complete-Body H/L/W. Exclude coordinate-pool entries that
   are never referenced. Retained vertices follow original coordinate order.
4. Keep compact reconstructible provenance: 1-based exact-zero face numbers,
   positive duplicate aliases, unreferenced coordinate numbers, and the rules
   defining source-order output triangles/vertices. Do not replicate a 20,000-row
   source-to-triangle table throughout the evidence package.
5. Convert source coordinates to metres once; then apply the complete placement
   basis and its already-metre translation once:
   `world = (local * scale) @ basis.T + metre_translation`.
   `_native_world_transform` supplies the placement. Its error fallback cannot
   qualify geometry. A positive source triangle collapsed by finite world
   arithmetic is rejected rather than silently omitted.

The bounded reader supports identity source WCS (including a qualifying parent
context). Nonidentity/unresolved WCS, failed placement, mapped parts, PnIndex,
nontriangles and faces with holes become explicit incomplete Body input; no
native-mesh fallback is allowed. Unsupported parts and all original membership
remain visible. Multiple Body representations and multiple direct parts work.

Source conversion accounting, uncertified floating-point conversion error,
unknown original export error, and unknown finite-sampling error are separate
facts. IFC context precision is not promoted to a certified geometry/error bound.
Original source triangles are exact input **relative to that IFC**, not proof
that the export perfectly reproduces a manufacturer or CAD solid.

The CLI still requires all eight recipe controls, explicit unit up and its source,
and either stable-ID group limit or all groups. Source revision/bytes/SHA, all 13
parameter sources, input facts, raw publication, numerical diagnostics, requested
coverage and cache receipts are retained. The method/version change reaches the
package identity through actual Body qualification/provenance.

## Verification performed

All commands used the absolute workspace above as cwd and Pixi. No dependency
installation, source IFC write, Blender invocation or shared-code edit occurred.

The original runner RED was collection ImportError; its first candidate passed
17 lightweight tests. The exact-source repair's new RED was **10 failed / 12
passed in 3.08 s**, because `read_exact_body_part` was absent. After implementation
and the added critical controls, the final focused command was:

```powershell
pixi run pytest test/test_group_form_scale_ifc.py -q | Tee-Object -FilePath outputs/design/group_form_scale_ifc/task3_exact_body_v2_green.log
exit $LASTEXITCODE
```

Exit 0: **27 passed in 1.37 s**. The tests cover multi-Body and multi-part handoff,
no Analysis/native fallback, preserved missing/incomplete membership, exact-zero
and duplicate accounting with a tiny positive triangle, zero-face dimension
vertices versus unused pool vertices, translation and basis rotation exactly
once, unsupported source forms/WCS and failed placement, positive surface lost
by world rounding, required CLI controls, strict finite JSON, and cold/warm
cache replay with kernel counts 1/0. Arithmetic fixtures are controls, not
invented real-IFC evidence. The repair RED is kept in
`outputs/design/group_form_scale_ifc/task3_exact_body_v2_red.log`.

An AST scan of both owned Python files reported no function without a docstring
(exit 0). Previously executed CLI `--help` displayed all required controls.
Runtime: Python `3.12.13`, NumPy `2.4.3`, SciPy `1.17.1`, IfcOpenShell `0.8.5`,
SciPy-bundled HiGHS `1.12.0`; `.pixi/envs/default/python.exe`. Standalone highspy
is not substituted for SciPy's actual solver.

## New actual IFC execution

The old directory `outputs/design/group_form_scale_ifc/smoke-20261124/` is preserved.
The corrected run uses a new, initially empty directory:

```powershell
pixi run python scripts/design/group_level/run_group_form_scale_ifc.py --group-limit 2 --sample-count 128 --yaw-steps 36 --sampling-seed 20261124 --point-validation-tolerance 1e-10 --transport-tolerance 1e-9 --transport-max-iterations 10000 --rectangle-area-relative-tolerance 1e-10 --dimension-tolerance-m 1e-6 --up 0 0 1 --up-source "IFC Model context #8 Axis (0,0,1); explicit engineering smoke" --output-dir outputs/design/group_form_scale_ifc/smoke-20261124-exact-body-v2 | Tee-Object -FilePath outputs/design/group_form_scale_ifc/smoke-20261124-exact-body-v2_run.log
exit $LASTEXITCODE
```

Exit 0. Report UTC: `2026-11-24T16:25:02.402584+00:00`.
The designated source is 408618044 bytes. SHA256 before and after:
`1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`.
It remains unchanged. The run contains **2 original groups, 5 distinct members,
1 original group pair and all 6 member rows**. All five public channels occur in
six records; all member H/L/W and cF rows are computed. Missing external distance
remains `not_available`, with an explicit absent reason and no invented weighting.

The implementer compared the saved source-face accounting against the independent
Fraction-based `outputs/design/group_form_scale_acceptance/task3/exact-source-inventory.json`.
Every exact-zero index and every
duplicate alias matches, as does the source-order retained-face map hash:

| Member suffix | Original faces | Exact zero | Positive duplicate aliases | Retained distinct positive |
| --- | ---: | ---: | ---: | ---: |
| 3BK9K_jn5KqxOkE02_Vs5X | 23105 | 86 | 2 | 23017 |
| 3hQEaFtvjG092HW56vRYCV | 23105 | 85 | 2 | 23018 |
| 3zuGuBRlbTjvz0TmSAvDUi | 2744 | 0 | 0 | 2744 |
| 1acyT4JwbKp9$NF3I5PN6A | 23105 | 76 | 3 | 23026 |
| 1pkzGj36LQOgB7c8Dmn6hq | 2744 | 0 | 0 | 2744 |

Every coordinate-pool entry is referenced in these five actual Bodies. The
three chair meshes retain all 13130 vertices each; the two table meshes retain
all 1618 each. Names and these descriptive labels do not authorize a function
or equality shortcut. Actual nominal-type Names are not used as truth.

The new directory contains `check_exact_body_v2_receipt.py`, its log and
`exact_source_receipt_check.json`. Executing that script exited 0, **PASS**:

- Every saved zero/duplicate list, compact source-face map and retained count
  agrees with the independent exact inventory.
- World extrema and H agree with the separately generated source-coordinate
  oracle within `1e-12 m`: maximum extrema error `3.552713678800501e-15 m`, maximum
  H error `2.220446049250313e-16 m`.
- All five published sets contain 128 finite world/metre samples inside their
  complete Body bounds. All six runner JSON artifacts parse as strict finite
  JSON. This bounds check does not prove sample-to-surface distance.
- The 3-by-2 transport plan retains the original 3:2 member populations, with
  row mass 1/3 and column mass 1/2. It does not remove unmatched members.

The saved receipt/map comparison is an implementer check. It does not replace
the independent reviewer's forthcoming comparison of actual production vertex
and triangle arrays against the original-source inventory. No independent L/W
oracle or architectural calibration is claimed.

DF is `0.08965590589812986`, descriptive only. HiGHS terminated optimal in one
iteration; maximum marginal residual `5.551115123125783e-17`, duality gap and
objective residual `0`, maximum dual violation `9.107298248878237e-18`. Plan
uniqueness is `not_assessed`. The fixed-point yaw discretization bound
`0.087238774730672` excludes sampling, original export and solver error.
No repeat/nonrepeat threshold, score, winner or architectural truth is inferred.

Parse plus exact selected-source extraction took `16.9118078 s`. Cold package
publication/cache took `6.0625760 s` with kernel count 1; warm took `4.0845472 s`,
cache hit true, kernel count 0 and identical raw payload fingerprint. These are
single-run observations. Package timings exclude extraction, hashing and plotting;
there is no general speed factor claim. Cache key:
`886f176c63ba646b5c6f6ce2b63b7e4b87eb0cf3c854b0613e10765c0fa77dcd`.

The implementer opened the new `body_samples_plan_side.png`: all five source
members, their world samples, plan/side placement, IDs and metre H/L/W table are
legible. G1 shows two chairs plus a round table; G2 shows one chair plus a round
table. The view is a placement/sample sanity check, not proof of full surface
coverage or architectural interpretation. PNG SHA256:
`f51c718e66c86f0bb74f2918641cc518f7d5181be6a65a34c8a117fe8878f482`.

## Earlier rejected candidate, retained as history

The native candidate (`exact-body-native-world/v1`) ran successfully at
`2026-11-24T15:54:16.946191+00:00` and passed its implementer extrema/H checks.
The independent reviewer then proved loss/replacement of distinct positive
source faces, beyond exact-zero/duplicate removal. Its `complete=True` handoff
was therefore invalid as complete original Body surface evidence. That candidate
is **FAIL**, not a pending unexplained triangle-count difference.

Its old artifacts, old comparison script/result, native diagnostics and candidate
hash inventory remain unchanged. The old DF `0.1577991642471444` is historical
output from disqualified input and is not used for acceptance. The v1/v2 DF
difference cannot be attributed solely to missing faces: changing input face order
also changes a fixed-seed finite sampling realization. Extrema/H agreement alone
never established source-surface fidelity. The v2 method/version invalidates the
old input/cache identity and addresses that concrete source-handoff failure.

## Candidate freeze and remaining acceptance

Runner SHA256:
`8d22658aabecfa49a8f3a8903681825ec8a18e06e620f6f61c4ce2f80ac0ff91`.
Test SHA256:
`fa7292dbed3fe2c6ba69a4fbadb4500c257e71d1cbd4b3cc4f3cffa5e2dfb757`.
This report's hash and a new v2 artifact inventory are supplied after saving it.
The worker pauses tracked-file writes at that handoff; root alone performs
acceptance/checkpoint operations. Earlier v1 frozen inventories are preserved.

- [x] Explicit CLI, original membership and all direct Body parts.
- [x] Exact original-coordinate zero/duplicate rules and compact reconstructible mapping.
- [x] All source-face-referenced vertices for dimensions; scale/placement once.
- [x] RED/GREEN: 27 focused tests; strict JSON and warm kernel skip.
- [x] New designated two-group IFC run; unchanged source SHA before/after.
- [x] Saved accounting matches independent Fraction inventory; extrema/H oracle comparison.
- [x] New actual-source plan/side view generated and inspected.
- [ ] Independent full production-mesh/source comparison and Task 3 SPEC/QUALITY acceptance.
- [ ] Root-owned accepted local checkpoint and overall workline convergence.

No kernel, package, shared scene contract, adapter, architecture, ledger, Grid,
arrangement, IFC or live Blender file was changed by this worker. Architectural
interpretation, calibrated recipe choice and whole-scene performance remain
outside this two-group entry-path smoke.
