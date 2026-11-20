# Grid Two-Channel Processing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publish exactly two independent normalized descriptive channels per original furniture group and deliver two full-IFC visualizations.

**Architecture:** Keep the six-channel raw producer unchanged. A package-owned processor reads its published U/V domains and paired deviations, returns existing EvidenceOutputChannel records, and uses existing processed storage and freshness. Extend the designated IFC runner to retain both publications and render each new channel separately.

**Tech Stack:** Pixi Python 3.12, existing Shapely constrained triangulation, pytest, Matplotlib, shared field_core and evidence_package_storage; jj workspace.

**Spec:** docs/project/group-grid-alignment-design-note.md, sections 26 and 26.1. Public contract: docs/superpowers/specs/2026-10-28-evidence-package-output-contract.md and 2026-10-30-evidence-package-minimal-standard.md.

## Global Constraints

- Work only in `D:/PROJECTS/understandOtherPackage/order_analyzer_grid_evidence_20261120`; preserve the original workspace.
- Root is sole jj version writer; workers edit assigned files and run Pixi, never commit, merge or push.
- Two processed channels: `axis_distance_imbalance` and `paired_direction_deviation`, each scalar/null with `[0,1]` range and `dimensionless` units.
- Scale IDs: `grid-axis-distance-imbalance/1` and `grid-paired-direction-deviation/1`; larger means more imbalance/deviation, never calibrated support or quality.
- Preserve raw outputs, raw identity/version, IFC, original PCA envelopes and exact original-source lineage. No new PCA, package framework, fusion engine or dependency.
- Validity, whole/covered scope, coverage, approximation and freshness remain separate. Missing is null, not zero; no epsilon, clipping, invented threshold or p_max multiplier.
- B uses the common valid U/V occupied domain, independent of direction/PCA; partial means divide by its covered domain only.
- D uses the same-domain existing main/companion means divided by 90; whole requires explicit raw whole means and complete coverage evidence.
- English docstrings on every new/modified function and why-comments for important geometry, scoring and handoff steps.
- Existing default Grid callers still receive `processed_output=None`; processing is explicit opt-in.
- New processing recipe and budget affect processed identity only, not raw identity/cache.

## Scope and compatibility

Task 1 creates `features/group_grid_alignment_processing.py` and `test/test_group_grid_alignment_processing.py`. Task 2 changes the Grid evidence package and adds focused integration tests. Task 3 changes the existing IFC runner and its tests, generates a new output directory, and updates the maintained note and two architecture maps. No room_analysis_model shape, source extraction, dependency/config or upstream package change is required. Existing raw-only callers and their test fixtures remain valid. No retained result directory is overwritten.

### Task 1: Package-owned B/D processor

**Files:**
- Create: `features/group_grid_alignment_processing.py`
- Create: `test/test_group_grid_alignment_processing.py`
- Read: `features/group_grid_alignment.py`, `features/field_core.py`
- Reuse fixture: `test/test_group_grid_alignment_package_contract.py:synthetic_frame_inputs`

**Interfaces:**
- Consumes: `EvidencePackageOutput` published by `build_group_grid_alignment_evidence_package().evaluate(...)`, or the existing runner without processing.
- Produces:

```python
def build_group_grid_alignment_processor(*, integration_max_triangles: int = 4096) -> EvidenceOutputProcessor:
    """Configure normalized descriptive summaries of an existing Grid publication."""
```

Processor id `grid_two_channel_summary`, version `grid-two-channel-summary/1`. The immutable parameters contain the positive integer integration budget. Validate booleans/nonpositive/noninteger budgets before execution. This is a separate budget from the raw direction budget.

- [x] Write tests using public raw processing; first fail for the missing builder, then run the intended assertions through the real processor.

```python
processor = build_group_grid_alignment_processor()
raw = run_group_grid_alignment_package(**synthetic_frame_inputs)["raw_output"]
processed = build_group_grid_alignment_evidence_package(
    output_processor=processor,
).process_output(raw, package_freshness="fresh")  # after Task 2; Task 1 may use dataclasses.replace(package, output_processor=processor)
assert processed.error_code is None
assert {item.channel for item in processed.outputs} == {
    "axis_distance_imbalance", "paired_direction_deviation",
}
```

Before Task 2 use the existing EvidencePackage constructor or `replace` to configure the callback; do not modify the package factory in Task 1. Mathematically controlled domain changes are fixtures, not claims about actual IFC extraction.

- [x] Implement the minimal processor and test the independent numerical oracles:

```text
b_f(p) = abs(d_f1-d_f2)/(d_f1+d_f2)
B = integral_J (b_U+b_V)/2 dA / area(J)
D = (mean_main_deg+mean_companion_deg)/90
```

For unit bay, occupied `[0,.2]^2 -> B=.8`, `[.4,.6]^2 -> .1`, full bay `-> .5`; midpoint refinement should approach the literal values (absolute 1e-3 is sufficient for budget4096 on these mathematical fixtures). For each axis family, equal-area side intervals `[.9,1]` and `[0,.1]` have mean imbalance .9; B=.9 requires both families to have that mean. Do not infer B from one family alone. D pair(0,30) and pair(15,15) both give 1/3; (0,0)->0, (45,45)->1.

Build J by geometric intersections of computed U/V entry domains, not cell-name equality. Group pieces with the same original finite-axis IDs and canonical geometries, union/normalize before CDT; reject positive-area overlap with incompatible references. Preserve holes. Use finite original axes, not extended lines. Reuse existing read_axis_position and triangle splitting where accurate, but do not alter raw direction integration. Validate complete triangulation coverage, canonical triangle order, full-domain rounds and budget. If initial whole-domain round exceeds budget, B is null; otherwise retain the latest completed round and diagnostics. Approximation is not physical partial. Catch domain computation failures per channel so valid D survives failed B.

Whole B requires explicit complete positive Body area, compatible complete U/V facts and geometric full coverage. Otherwise only covered/partial with J metadata. Empty J, zero-area group and double-zero distances cannot become a number. Validate raw D pairs as two finite nonnegative angles, each <=90 and total <=90; malformed pairs cannot be converted into a scalar. Require complete coverage plus explicit whole means for whole D; retain only covered means otherwise.

Each record has exact raw derived_from refs, source_ids, scale meaning/formula/endpoints and descriptive provenance including query/plane/reference, scope/domain/coverage and numerical diagnostics. D inherits actual raw integration diagnostics. Every original furniture_group receives two slots including unavailable cases. Non-computed states carry explanations. Do not turn ambiguity into a winner or downgrade invalid to a numeric partial.

- [x] Test mirrored/U-V-swapped/axis-reordered and same-reference split/merged domain variants; holes, differing family coverage, incompatible overlap, zero area, missing PCA (B survives), insufficient budget, malformed D and finite-segment endpoint distances.
- [x] Verify serialization roundtrip with exact processed lineage and two scale declarations. Verify stale raw prevents callback through existing process_output. Run:

```powershell
pixi run pytest test/test_group_grid_alignment_processing.py -q
```

- [x] Write the task report with failing/passing commands and counts; root checkpoints with jj and dispatches independent spec/quality review.

### Task 2: Opt-in package and processed-cache handoff

**Files:**
- Modify: `features/group_grid_alignment_evidence_package.py`
- Create: `test/test_group_grid_alignment_processing_lifecycle.py`
- Read/reuse: `features/evidence_package_storage.py`, existing distance package processed handoff.

**Interfaces:**
- Consumes: Task 1 builder and existing validated raw publication.
- Produces: keyword-only `output_processor: EvidenceOutputProcessor | None = None` on Grid factory and runner; new `processed_cache_hit` receipt when processing is configured (may consistently be False without it).
- Strict replay seam: keyword-only `require_raw_cache_hit=False` on the runner rejects a missing or incompatible raw receipt after current sources/contract checks and before evaluation, saving or processing. This preserves default behavior and lets Task 3 avoid duplicating the raw contract or cold-computing a comparison result.

- [x] First write failing integration tests for the new keyword and observe failure.

```python
processor = build_group_grid_alignment_processor()
first = run_group_grid_alignment_package(**inputs, cache_path=path, output_processor=processor)
second = run_group_grid_alignment_package(**inputs, cache_path=path, output_processor=processor)
assert first["processed_output"].error_code is None
assert second["cache_hit"] and second["processed_cache_hit"]
assert second["processed_output"] == first["processed_output"]
```

- [x] Implement opt-in factory wiring and runner handoff using `processed_cache_key`, `load_processed_entry`, `save_processed_output` and `package.process_output(..., package_freshness=...)`. Use current raw lifecycle receipt for freshness. Use sibling `processed-<identity>.json` path, matching existing packages. Do not change raw recipe, contract or defaults. Errors are not cached. No implicit raw fallback if processing fails.
- [x] Prove no-processor backwards compatibility; exact repeat skips kernel/callback/save; changing only processed budget skips raw kernel and leaves raw bytes/identity unchanged; changed actual raw dependencies invalidate both appropriately; corrupted processed cache recomputes processing only. Exercise a JSON readback bound to raw and exact original PCA.
- [x] Run new tests and existing Grid/package/shared output/storage/freshness tests with Pixi; report red/green evidence, root jj checkpoint, independent review.

### Task 3: Full designated IFC export and the two final views

**Files:**
- Modify: `scripts/design/group_level/run_group_grid_alignment_ifc.py`
- Modify/create focused tests: `test/test_group_grid_alignment_runner_contract.py`, `test/test_group_grid_alignment_visualization.py`
- Update: `docs/project/group-grid-alignment-design-note.md`, `docs/software-architecture.md`, `docs/indoor_layout_evaluation_matrix_architecture_memory.md`

**Interfaces:**
- Consumes: Task 1 processor and Task 2 opt-in run receipt.
- Produces: `package_processed.json`, processed readings CSV, `grid_position_imbalance.png/svg`, `grid_direction_deviation.png/svg`, and manifest with raw/processed identities, status counts, cache-hit checks, artifacts and numeric diagnostics.

- [x] First write a failing test against a real rendered small fixture: two separate images, all targets represented, fixed Normalize(0,1), explicit null/partial presentation and meaningful labels. Test exports by running the helper against real package results, not source-text checks.
- [x] Extend the existing runner to explicitly configure processing; retain existing raw views and CSV as compatibility artifacts. New views use the same full-scene extent, original Body geometry (including holes), all group labels and the actual finite grid axes; separate colorbars state each metric and increasing meaning. Missing stays neutral/hatch, partial is visibly distinct; never color null as zero. No scene min/max rescaling or good/bad thresholds. Existing wall/context geometry is reused if available rather than re-extracted.
- [x] Add explicit `--reuse-raw-cache PATH` replay: authenticate current inputs and require the supplied accepted raw receipt to match before processing; a mismatch must reject rather than silently cold-compute. Copy an authenticated raw receipt to the new output directory for processed siblings, preserving source bytes and audit provenance. The default cold runner remains compatible. During acceptance forbid the raw numerical kernel in replay mode and prove identical raw payloads.
- [x] Add optional `--processing-integration-max-triangles` with default 4096, independent of raw budget. Keep numerical diagnostics in processed JSON and manifest. On actual 37-group replay, evaluate higher budgets as a diagnostic if baseline only completes one round or shows material refinement differences; publish the actual chosen recipe. A refinement difference is not a certified error bound.
- [x] Run the designated existing IFC via Pixi into a NEW output directory, prove repeat raw and processed cache hits, raw equality with the accepted publication, all 37 groups/74 processed slots, [0,1]/null/status semantics, source/PCA lineage and unchanged IFC hash. Generate exactly two final metric views (PNG/SVG formats are the same two views).
- [x] Root independently reads processed JSON, CSV, manifest/hash bindings, runs targeted suites, and inspects both actual PNGs. Fix clipping/holes/labels/colorbar or state mistakes in the helper and regenerate; do not claim user visual approval.
- [x] Synchronize note checklist/current status and both architecture maps with actual implementation and verification, retaining limitations. Independent Task 3 review is SPEC PASS / QUALITY PASS; the 32-test SVG delta review and final artifact/source hash checks passed. Root checkpoints with jj. No merge/push/workspace deletion.

## Completion evidence

The final report links both actual images and the processed publication, names fresh test counts, confirms the two ranges and increasing meanings, and states remaining approximation/unsupported-grid limitations. A passing prototype or reviewer report alone is not completion.
