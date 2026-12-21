# Hierarchy global fields implementation plan

> **For agentic workers** — use superpowers:executing-plans with the package tests below.

**Goal** — Publish one mean family alignment and one effective family count per original group, without clarity weighting.

**Architecture** — Use an explicit `EvidenceOutputProcessor` on the existing namespace-bound Axis Potential publication. Reuse raw cells, exact family endpoints, original targets and the standard processing lifecycle.

**Tech Stack** — Pixi, Python 3.12, `fractions.Fraction`, pytest, JJ.

**Spec** — [Confirmed field definitions](../../project/evidence/global-single-field-design.md#hierarchy-fields).

## Global constraints

Keep raw identity and all existing channels, including weighted support. Use `[0°,90°)`, self reference, singletons and overlapping families. No manual angular threshold or scene-specific classification. Retain original exclusions, coverage and raw references.

## Review focus

- Identical angles and different valid clarity values give identical readings.
- Exact simultaneous births and deaths preserve every surviving family.
- A missing direction or family cannot silently shrink the reference set.
- A missing cell affects the corresponding alignment only.
- Stale data, a different processing recipe or a disabled processor cannot yield a false hit.

### Task 1 — Two fields on the original groups

- [x] In `test/test_group_field_hierarchy_processing.py` exercise `build_group_field_hierarchy_processor()` via `build_group_axis_potential_package`. Run `pixi run --frozen pytest -q test/test_group_field_hierarchy_processing.py` and confirm failure before implementation.
- [x] In `features/group_field_hierarchy_processing.py` use a shared sweep of exact endpoints to integrate reciprocal active counts. For each group take the weighted sum of family maxima of `direction_alignment`. For its own families compute squared total width divided by sum of squared widths. Supply `mean_family_alignment` and `effective_family_count` as separate processed scalars.
- [x] Verify `0°,45°,90°` gives counts `2,3,2`, singleton and parallel cases, permutation, weak axes, incomplete evidence and lineage. Checkpoint the processor and focused tests with path-limited JJ.

### Task 2 — Lifecycle and acceptance

- [x] Exercise the current owner, stale handling and shared cache in `test/test_group_field_hierarchy_processing.py`. Replay retained records separately. Import the builder from `features/group_field_hierarchy_processing.py` and pass it to the existing Axis Potential runner.
- [x] Run focused tests. Compare the 37 historical groups to the independent trial. Verify both output columns and update the figure, design note and `docs/software-architecture.md`.
- [x] Review and checkpoint the scoped changes in JJ. Leave unrelated edits in the working copy and keep the checkpoints local.
- [x] Record the outcome of `pixi run --frozen pytest -q` separately from the final focused run.

## Verification record

- JJ `9e9a179d` contains the initial processor, six cases and this plan. Its parent `b5a35631` is the pre-implementation baseline.
- Independent review identified two failures. An incomplete Trend descriptor could be classified as geometric degeneracy. An empty support cell could discard other results or break lineage. The processor now verifies the source descriptor and locates cells by their published target. Six regression cases cover these failures. Follow-up assertions reproduced and corrected a misleading degeneracy explanation for the affected group itself.
- `pixi run --frozen pytest -q test/test_group_field_hierarchy_processing.py test/test_group_axis_current_owner.py` passed all 23 cases after the fixes. The directory and shared store paths both reused raw and processed results with their producers disabled. A recipe change kept the raw hit and produced a distinct processing identity.
- The retained run yielded [74 computed readings](../../project/evidence/hierarchy-global-fields.csv) on 37 distinct original groups. A separate check calculated cos² from raw angles, averaged active families on each of 667 intervals and normalized the 703 family lifetimes directly. Maximum absolute differences were `1.11e-16` for agreement and `1.33e-15` for effective count. The final retained replay produced 34,268 raw records and matched both CSV columns exactly. The [figure](../../project/evidence/hierarchy-global-fields.png) uses 95 retained outlines. No new IFC extraction was needed.

### Repository regression and final integration

The repository run started before the last review fixes. Of 4,952 tests, 4,899 passed, 43 were skipped and 10 failed. All 18 Hierarchy cases collected by that run passed. The final dedicated run used `pixi run --frozen python -m pytest -q test/test_group_field_hierarchy_processing.py test/test_group_axis_current_owner.py` and passed 23 cases, including the changes made after collection.

`db61d8fb` added a convenience import in the original Axis Potential publisher. `71a4959f` removes it so that existing code need not load the new processor and the publisher matches `b5a35631`. The only new production module is the explicitly imported processor. A separate integration fix below updates one entry in the existing cache compatibility profile.

All ten failures reproduced when rerun together with the original publisher and without importing the new processor. The failing cases are recorded here for separate follow-up.

| Area | Failures | Observation |
| --- | ---: | --- |
| Legacy profile | 1 | Resolved in `c6cb37d4`. The registered file predated the Trend cache handoff in `c8f4a1b5`. |
| Cache migration and preflight | 4 | Two historical receipt reads and two process restart checks for Free Space and Blender failed. The cause of these four failures has not been isolated. |
| Distance decay | 3 | Two pinned `decay_rows.json` files and one `owner-baseline.json` were absent in the local historical outputs. |
| Private enclosure | 2 | The hole count was 0 instead of 1. The nested outer area was 116.25 instead of 116.09. |

### Local acceptance

The local line descends directly from the published acceptance `3b399068` through structure acceptance `2d12ba0e`, the pre-implementation checkpoint `b5a35631` and the two-field implementation `71a4959f`. Local bookmarks `codex/hierarchy-main-before` and `codex/hierarchy-main-accepted` mark the rollback point and the accepted tip. The historical release bookmarks stay fixed.

An isolated JJ workspace at `3b399068` reproduced nine of the ten failures. The comparison used the same Pixi environment and OCTA dependency. Three files required their recorded line endings after checkout. Their text was identical after newline normalization and all 32 physical file pins matched before testing.

The additional failure was a stale current-file pin. The reviewed Axis Potential diff only changes how the current runner obtains cached Trend directions and when it rejects unsupported modulation. `c6cb37d4` updates that one current entry. The original profile, executor checks and numerical dependency checks are unchanged. All 32 current files match their registered bytes.

The final candidate passed 203 tests across analysis requests, Trend Alignment, current Axis Potential and the Hierarchy processor. A separate repeat of the ten failing cases passed the file-pin test and reproduced the same nine failures seen at `3b399068` with matching failure symptoms. These nine remain open. The entire repository suite was not rerun after the fix.
