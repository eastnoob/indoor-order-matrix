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

- [x] Exercise the current owner, stale handling and shared cache in `test/test_group_field_hierarchy_processing.py`. Replay retained records separately. Expose the builder through `features/group_axis_potential_field.py` and use existing package processing and storage.
- [x] Run focused tests. Compare the 37 historical groups to the independent trial. Verify both output columns and update the figure, design note and `docs/software-architecture.md`.
- [x] Review and checkpoint the scoped changes in JJ. Leave unrelated edits in the working copy and keep the checkpoints local.
- [ ] Record the outcome of `pixi run --frozen pytest -q` separately from the final focused run.

## Verification record

- JJ `9e9a179d` contains the initial processor, six cases and this plan. Its parent `b5a35631` is the pre-implementation baseline.
- Independent review identified two failures. An incomplete Trend descriptor could be classified as geometric degeneracy. An empty support cell could discard other results or break lineage. The processor now verifies the source descriptor and locates cells by their published target. Six regression cases cover these failures. Follow-up assertions reproduced and corrected a misleading degeneracy explanation for the affected group itself.
- `pixi run --frozen pytest -q test/test_group_field_hierarchy_processing.py test/test_group_axis_current_owner.py` passed all 23 cases after the fixes. The directory and shared store paths both reused raw and processed results with their producers disabled. A recipe change kept the raw hit and produced a distinct processing identity.
- The retained run yielded [74 computed readings](../../project/evidence/hierarchy-global-fields.csv) on 37 distinct original groups. A separate check calculated cos² from raw angles, averaged active families on each of 667 intervals and normalized the 703 family lifetimes directly. Maximum absolute differences were `1.11e-16` for agreement and `1.33e-15` for effective count. The final retained replay produced 34,268 raw records and matched both CSV columns exactly. The [figure](../../project/evidence/hierarchy-global-fields.png) uses 95 retained outlines. No new IFC extraction was needed.
