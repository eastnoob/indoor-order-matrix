# Grid owner integration — 2026-11-23

**Local integration accepted by owner, 2026-11-23; independent SPEC PASS / QUALITY PASS.**
The [independent acceptance report](../../../.superpowers/sdd/grid-owner-integration-20261123/independent/acceptance-report.md)
records the verified frozen candidate. This is source-history integration,
not resumed position research. The Grid chat
`01a1f52e-dcd1-7611-bbc9-dd47d3f500d8` is the sole jj version writer; the owner
and independent reviewers are read-only. No remote push, shared `master` move,
workspace deletion or artifact cleanup is authorized.

## Scope and identities

- Main: `D:/PROJECTS/understandOtherPackage/order_analyzer`, workspace `default`.
  Original change `lwtwqvyylytrqtymlpnlwkkpzupnsrkk`, commit
  `f6eb2f597c82f70f74ca16f5c8af3e7249f280ea`, remains an unchanged ancestor.
  Its 22-path delta from `35967e7c72bf0865f4f710737d65a76a1d0fed38` is preserved.
- Source: `D:/PROJECTS/understandOtherPackage/order_analyzer_grid_scene_position_20261121`,
  workspace `grid-scene-position-20261121`, change
  `snsuunytvpzulqrxuvorsmpxmpmowqlt`. Its five pause documents are checkpointed at
  `b477d67fe227c60872e59e1de3f54d2a49ade85d`; retained bookmark
  `codex/grid-scene-position` now points there, after technically reviewed v2 parent
  `67380d6a06ea2b199b014d8732d1733cb9f62dfc`. That review did not establish final
  position-semantic acceptance.
- Accepted main workline: change `lnyrppzxyoursttkmrwtotxorzyxkkuu`, initial staging commit
  `96d4888d2fc9a4573f688bb1c9a881322e2754d9`, parent `b477d67f`.
  The staging commit bound no final documentation; the accepted checkpoint is
  named by `codex/grid-owner-integration-accepted`. Its exact commit and the
  clean default continuation are recorded in task-owned `final-receipt.json`,
  without rewriting the checkpoint to embed its own hash.
- The source is a verified linear descendant of original main. All 67 incoming
  paths were checked against source with checkout normalization; original
  byte hashes remain recorded separately. Full research history is retained.
- Rotation/direction D is complete and independent. Final position semantics
  and its design/algorithm/output-function/visual iterations remain paused
  [after stage 4's last item](../../superpowers/plans/2026-10-26-group-attribution-evidence-field-implementation.md#当前-checklist-之外的远期规划2026-11-23).
  Technical position passes retain their historical scope. Overall `.6b`
  remains open; this task starts neither Form + Scale nor arrangement.

## Maintained gates

- [x] **G0 — actual-disk protection.** Verified exact-byte backups cover all 77
  affected/existing-work paths. Normalizing only UTF-8 BOM and CRLF isolates
  four substantive tracked-document drifts and eight incoming-add collisions.
  Original bytes are protected; superseded status is not reapplied over source.
- [x] **G1 — source pause checkpoint.** The five pause documents alone form
  `b477d67f`; `codex/grid-scene-position` advanced and the source workspace remains.
- [x] **G2 — main integration.** A new main child of that checkpoint retains the
  original main ancestor, its work and recovery inventory. All incoming paths
  match source under checkout normalization. No artificial merge was needed.
- [x] **G3 — documentation accepted.** This record, current index, architecture,
  position notes and master checklist record owner acceptance while preserving
  the pause, artifact locations and rollback.
- [x] **G4 — main regression.** Main Pixi environment: 359 existing tests passed,
  exit 0, no skips (131.03 s pytest time). Coverage includes raw/default lazy
  imports, processing, lifecycle, source contracts and scene relations. Retained
  D 5/5 and position v2 9/9 hashes match; no IFC analysis was rerun.
  Independent repetition also passed 359/359, exit 0, no skips (116.62 s).
- [x] **G5 — owner accepted after independent verification.** The frozen
  actual-byte manifest was authenticated before and after the independent run.
  Owner reviewed the report, receipt, log and manifest and authorized the local
  accepted checkpoint/bookmark plus clean default continuation. Exact final
  identities, statuses and hashes are recorded in `final-receipt.json`;
  only acceptance-status documentation changes follow the frozen review.

## Protection, rollback and source continuation

Recovery evidence is at
`D:/PROJECTS/understandOtherPackage/order_analyzer/.superpowers/sdd/grid-owner-integration-20261123/`.
`g0-protection.json` records paths, original existence, actual-main,
recorded-main and source hashes; `protection/main-disk/` retains exact actual
bytes, including the 22 existing-work paths and eight untracked originals.
`protection/main-recorded/`, `protection/source-recorded/`,
`displaced-untracked/` and `preintegration-file-inventory.json` preserve the
compared revisions, moved originals and original 13,226-file existence inventory.
`g0-checkout-preparation.json` records the four scoped document restorations
and eight relocations; `g2-main-checkout.json` records their completed checkout.

Rollback bookmark `codex/grid-owner-preintegration-20261123` points to the
unchanged original main commit. It supplements actual-byte backups; it does
not replace them. If rollback is requested, first preserve any later disk work
and candidate identity, protect the then-current revision from automatic
rewriting as in G2, then use `jj new codex/grid-owner-preintegration-20261123`
in **default only** to create a new continuation. Restore the original four
documents and eight untracked originals byte-for-byte from the protection
manifest, restoring original existence as well as content. Remove only
integration-added paths and the 13 rematerialized historical paths when
expressly executing rollback and after checking they contain no later changes.
Do not edit the old ancestor, restore a repository-wide operation, rewrite
other workspaces or remove the source branch.

Checkout rematerialized 13 previously absent tracked September output files
(1,710,649 bytes); they exactly match original repository content and are not
new IFC analysis. Fifty pre-existing unreadable temporary paths remain
untouched. The inventories retain these limits rather than claiming complete
readability of unrelated temporary files.

The source bookmark and workspace remain available for future work. Only
after the user explicitly resumes position work should a new source child be
created in the original Grid workspace on `codex/grid-scene-position`.
Before continuing research, synchronize that child with the main workspace's
then-accepted base updates, so development does not remain forked from the
old `b477d67f` baseline. This is a future resumption rule; no synchronization
or position work starts now. Do not edit the pause checkpoint directly or
assume integration resumed research. Source ignored outputs stay
in place. No branch, workspace or shared `master` is deleted or moved.

## Defaults, environment and retained visuals

Grid package factories/runners default to `output_processor=None` (raw only).
The scene IFC runner defaults to `process_position=False`; its position
processor is explicit opt-in. The **older group Grid IFC design runner explicitly
builds the processor emitting B and D**: B is the descriptive
`axis_distance_imbalance`, D is `paired_direction_deviation`. Old B is not the
paused final position metric. This integration does not change or run that
IFC design runner, disable existing channels or add a switch.

Source history already pins `scipy==1.17.1` and `highspy==1.16.0`.
Both `pixi.toml` and `pixi.lock` were carried unchanged; no lock resolution
or dependency redesign accompanies integration. The default raw-call
fresh-process tests verify numerical imports remain lazy.

Visual decision: **reuse**. No geometry, algorithm or image revision is made.
Accepted D originals remain in
`D:/PROJECTS/understandOtherPackage/order_analyzer_grid_evidence_20261120/outputs/design/group_grid_alignment_ifc/run_20261120_two_channel_budget16384/`.
That directory owns the accepted raw receipt, package publications and D PNG/SVG;
the five fixed hashes are checked against their original manifest.

All saved position runs remain in
`D:/PROJECTS/understandOtherPackage/order_analyzer_grid_scene_position_20261121/outputs/design/scene_grid_relation_ifc/`,
including
[latest v2 position PNG](../../../../order_analyzer_grid_scene_position_20261121/outputs/design/scene_grid_relation_ifc/run_20261122_rooted_gaussian_v2/grid_centroid_recurrence_discrepancy.png)
and its CSV/JSON evidence. These ignored artifacts were **not copied to main**.
The accepted [D PNG](../../../../order_analyzer_grid_evidence_20261120/outputs/design/group_grid_alignment_ifc/run_20261120_two_channel_budget16384/grid_direction_deviation.png)
remains independently located. Source hashes and artifact checks are recorded
at G4/G5; reusing their paths does not imply a fresh IFC run or position acceptance.

## G4 verification and G5 acceptance

The exact test command, main cwd, exit, counts, duration and hashed log/JUnit
receipt are in `g4-grid-integration-tests.json` under the recovery-evidence
directory. Its ten existing test files cover generic package processing,
group Grid contract/package/processing/lifecycle/runner/visualization, and
scene relation/package/runner. Both
`test_default_raw_callers_stay_lazy_in_a_fresh_process` and
`test_default_raw_lifecycle_never_enters_processed_work` passed in that run.
This is the affected integration regression, not a whole-project test claim.

Main's environment initially lacked locked `highspy`, causing collection exit 4.
An offline install first encountered shared-cache sandbox permissions; the
normally approved `pixi install --locked --offline --manifest-path pixi.toml`
then succeeded without changing either dependency file. A second focused run
hit pytest-created temporary-directory sandbox permissions (two setup errors,
exit 1); the approved ten-file run above passed. Original failed receipts
remain alongside the successful result. No tests or imports were changed to
hide these failures. `g4-main-environment.json` records Python 3.12.13,
SciPy 1.17.1, HiGHS 1.16.0 and module paths inside main's checkout.

`g4-retained-artifacts-review.json` records the independent read-only artifact
and identity checks: original D 5/5, retained v2 9/9 and 17/17 identity checks,
with all 38 workspaces retained. It is preparatory evidence, not owner acceptance.
`g2-main-checkout.json` lists the precise paths, lengths and SHA-256 values
of all 13 rematerialized historical files (1,710,649 bytes).

G5's retained `g5-candidate-manifest.json` binds the reviewed frozen main files, unchanged source
files, protection backups, test evidence and the complete incoming/local diff.
`candidate-from-main.diff` records the source-history delta plus this integration's
documentation; `candidate-to-source.diff` isolates the integration documentation.
The source checkpoint stays `b477d67f`; main's initial staging revision alone
did not represent its unsnapshotted documentation. Independent pre/post checks
authenticated 78 main files, 77 source files, 135 backups, 27 evidence files and
13 historical outputs without hash drift. All 41 documentation links resolved.
Owner accepted that frozen candidate after personally reading the independent
report, test receipt, log and manifest. The final seven-document delta records
this acceptance only; non-document and source hashes remain frozen. The
independent test command was unchanged apart from task-owned evidence/temp paths:
359 passed, 0 errors, 0 skips, exit 0, pytest time 116.62 s.

Independent evidence:
[SPEC / QUALITY report](../../../.superpowers/sdd/grid-owner-integration-20261123/independent/acceptance-report.md),
[exact test receipt](../../../.superpowers/sdd/grid-owner-integration-20261123/independent/grid-integration-tests.json),
[complete log](../../../.superpowers/sdd/grid-owner-integration-20261123/independent/grid-integration-tests.log),
[precheck](../../../.superpowers/sdd/grid-owner-integration-20261123/independent/g5-precheck.json) and
[postcheck](../../../.superpowers/sdd/grid-owner-integration-20261123/independent/g5-postcheck.json).
The task-owned `final-receipt.json` records the final local accepted commit/change,
clean default child, unchanged source checkpoint/bookmark, rollback and final
status/hash verification. Position-semantic acceptance remains outside this decision.
