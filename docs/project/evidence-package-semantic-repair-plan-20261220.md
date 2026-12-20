# Evidence Package Semantic Repair Plan

Date: 2026-12-20
The earlier repair chain and all three follow-up fixes passed focused
acceptance in the local JJ workspace. The [verification record](#follow-up-verification)
describes which checks used real IFC geometry and which relied on fixtures.

This began as an owner implementation plan and is now the record of the
resulting local repair chain. The owner audit remains historical evidence of
the defects before repair; it is not evidence that all retained numeric values
were wrong.

The accepted semantic decisions are recorded in the
[group evidence design index](group-evidence-design-index.md). The
[owner audit](evidence/evidence-package-owner-audit-20261215.md) records the
reviewed package boundaries, probes, and performance observations.

## Accepted contract

- A package receives its own declared model inputs and calculates its own
  measure. A shared query record does not make package-specific parameters
  interchangeable.
- Unsupported query scope must be rejected or reported as unsupported; a
  package must not silently ignore a requested domain or height and publish an
  unrestricted result as current.
- Geometry Relation remains a furniture-group-pair audit package. It records
  member-pair gap, contact, and overlap observations with provenance; these
  observations are not aggregated into a whole-group relation. A future
  whole-group projection comparison would need a separate contract and must
  not silently change this package's role.
- Direction analysis uses the furniture group as the unit.
- Trend Alignment describes the whole group's direction in the model's
  analysis-plane coordinates. If the long axis is ambiguous, use the whole
  projected group's shape and arrangement as the fallback. If the whole group
  remains direction-insensitive, preserve an undefined direction. Axis
  Potential excludes it from direction support and records that exclusion.
  Grid / Frame compares the already-calculated group direction with authored
  grid axes and does not calculate the group direction again.
- Axis Potential and Hierarchy should reject mixed-plane inputs, even though
  normal owner flows are expected to supply one plane. This is a defensive
  contract with a synthetic rejection test.
- Isovist freshness is determined by the current model-linked upstream
  publication identity and matching cell inputs, not elapsed time. A mismatch
  is stale; inability to verify is unavailable. Neither may publish as a
  current computed result.
- Saved readback preserves both the original computation status and the
  current readback availability.
- Isovist occupied cells retain zero observer weight and remain readable.
  Domain-outside cells should retain an explicit not-evaluated state without
  fabricated values; adopt this only after focused save/readback tests pass.

## Repair sequence

### 1. Enforce package scope and plane contracts

**Packages:** Geometry Relation, Trend Alignment, Axis Potential, Hierarchy.

**Files:** `features/group_geometry_relation_field.py`,
`features/group_trend_alignment_field.py`,
`features/group_axis_potential_field.py`,
`features/group_field_hierarchy.py`.

**Change:** Geometry Relation and Trend Alignment currently validate the
analysis plane but do not apply requested domain or height-band filters. Reject
unsupported non-default query scopes unless a package implements them. Axis
Potential and Hierarchy must verify that every source direction uses the same
query plane before aggregation. Also correct Hierarchy's child-family IDs and
complete-profile status fields without changing accepted family support values.

**Acceptance:** A nonexistent domain and a disjoint height band cannot return
an unrestricted `computed/current` result. Synthetic mixed-plane source sets
are rejected. Same-plane inputs retain their existing values. Hierarchy
children reference child IDs, and complete profiles report complete.

**Checks:** Focused Geometry Relation, Trend Alignment/current-scope,
Axis Potential, and Hierarchy tests; package freshness and current-owner
contract tests.

### 2. Establish whole-group direction semantics

**Packages:** Trend Alignment, Grid / Frame, Axis Potential.

**Files:** `features/group_trend_alignment_field.py`,
`features/group_grid_alignment.py`,
`features/group_grid_alignment_evidence_package.py`,
`features/group_axis_potential_field.py`.

**Change:** Preserve Geometry Relation as a member-pair audit package; do not
add whole-group aggregation to it. Add a deterministic whole-group orientation
fallback for equal-axis cases; reuse the Trend result in Grid / Frame and Axis
Potential rather than recomputing it in consumers.

**Acceptance:** Geometry Relation continues to expose member-pair evidence
only and keeps its group-level aggregation explicitly deferred. A horizontal
square group and the same group at 45 degrees produce distinct orientations;
a directionally symmetric whole group remains undefined. A multi-member
arrangement can provide group direction when its combined footprint supports
one. Undefined direction is not converted to zero and is excluded from Axis
Potential with an explicit reason.

**Checks:** Focused Trend, Grid / Frame, and Axis Potential tests, plus a
Geometry Relation regression check that member-pair observations remain
audit-only and group-level aggregation remains deferred. Run synthetic
direction fixtures before any saved-model acceptance.

### 3. Repair current-owner handoffs and identity binding

**Packages:** Axis Potential distance modulation, Form + Scale.

**Files:** `features/group_trend_alignment_field.py`,
`features/group_axis_potential_field.py`,
`features/current_scope_entry.py`,
`features/group_form_scale_evidence_package.py`.

**Change:** Align the Trend producer's member-binding audit field with the
Axis Potential consumer's expected binding, validating exact group and member
identity on the current-owner path. Bind Form + Scale v7 categories to the
qualified namespace supplied by current scope instead of losing the namespace
between `id/current_scope` and `sha256/family_namespace`.

**Acceptance:** A rebuilt current Trend source with matching members passes
Axis Potential modulation; mismatched members or scope fail. Current-owner
Form + Scale v7 preserves qualified category identities and produces the same
stable cache identity on repeat evaluation. Retained-input evidence alone does
not satisfy acceptance.

**Checks:** `test_group_axis_potential_field.py`,
`test_group_form_scale_v7_identity.py`,
`test_group_form_scale_v7_cache.py`, and current-owner lifecycle tests.

### 4. Enforce Isovist dependency freshness

**Package:** Isovist.

**Files:** `features/isovist_evidence_package.py`, and shared dependency
handling in `features/field_core.py` only if the Isovist package callback
cannot consume the effective dependency state through the existing contract.

**Change:** Gate the reusable package template using freshness from the
dependency supplied to `EvidencePackage.evaluate`, rather than only the
freshness copied into the retained source envelope.

**Acceptance:** With a fresh retained source but an explicitly stale or
unavailable current dependency, every dependent output has no usable computed
observation and carries the correct status/reason. Fresh dependencies preserve
the existing output. The normal owner facade remains currentness-gated.

**Checks:** Focused Isovist package and lifecycle tests, including stale and
unavailable dependency fixtures.

### 5. Preserve saved-result status and Isovist cell-state readback

**Packages:** Generic saved readback, Isovist.

**Files:** `scripts/design/group_level/replay_evidence_package_readback.py`,
`features/field_core.py` only if needed for a stable two-status representation,
`features/isovist_cache.py`.

**Change:** Preserve original computed/partial status separately from current
readback availability. Let Isovist's saved numeric reader accept occupied
zero-weight cells and retain their explicit state. Add domain-outside
not-evaluated records without requiring observer pieces, subject to focused
tests; do not synthesize numeric visibility values.

**Acceptance:** Saved `computed` and `partial` channels remain distinguishable
when their source is currently unavailable. Occupied cells read back with zero
observer eligibility. Outside-domain cells read back as not evaluated with a
reason; if this test exposes ambiguity or breaks the saved contract, keep the
change gated and resolve that contract before adoption.

**Checks:** `test_evidence_package_readback.py`,
`test_isovist_readback.py`, and saved package lifecycle tests.

### 6. Verify current model-input acceptance boundaries

**Packages:** All current-owner evidence packages; especially Geometry
Relation, Trend Alignment, Axis Potential, Hierarchy, Form + Scale, Grid /
Frame, and Isovist.

**Files:** Existing package-specific current-owner lifecycle tests and the
focused tests listed above.

**Change:** Exercise the public current-owner path with its actual model input
and dependency declarations. Separate this from retained/offline replay
acceptance. Preserve the documented accepted scope for packages whose measures
are already sound; do not reopen Isovist's shared free-space observer domain,
area weighting, or zero occupied-cell weight.

**Acceptance:** Each repaired current path proves the input identity, query
scope, package-specific parameters, dependency freshness, and output status
that it claims. Saved evidence remains a separate check and is not used as a
substitute for current-owner validation.

### 7. Reduce repeated work after semantic repairs pass

These are efficiency tasks, not semantic defects. Preserve byte/value and
provenance equivalence before accepting performance changes.

- Compute each immutable package output identity once and index upstream
  channels by `(target, channel)` per batch. This targets Isovist dependency
  resolution and repeated references in Scene Grid, Grid processing, Axis
  ports, and Form + Scale.
- Split per-group covariance description from group-pair/member-pair
  construction so Trend does not build pair evidence it discards.
- Review compact current-scope fingerprints before broad adoption; schema and
  identity effects need their own acceptance.
- Reuse the first validated cache receipt in Distance and Axis Potential.
- Remove Local Trend's second validation of the same cache hit.
- Pass Scene Grid's computed group union/centroid into pair-distance
  calculation instead of rebuilding it.
- Prepare Grid / Frame direction facts once per group/reference, outside
  point integration.
- Measure Free Space occupancy indexing before adding a spatial index; retain
  exact intersection and unknown-support checks.
- Treat Distance observed/optimistic graph reuse as a measured candidate only;
  equal node/edge counts do not establish equivalent route rules.

**Acceptance:** Focused before/after checks prove identical outputs, statuses,
references, and provenance. Timing claims use repeatable runs with their model,
cache state, and hardware context recorded; one historical run is not
generalized into a speed promise.

## Package-level dispositions

| Package | Disposition |
| --- | --- |
| Free Space | Preserve cell eligibility and status semantics; a spatial index prunes disjoint occupancy candidates before unchanged exact predicates. |
| Grid / Frame | Preserve its finite authored-grid relationship measure; reuse Trend direction and prepare finite axes and angle gaps once per integration. |
| Geometry Relation | Retain member-pair gap/contact/overlap and provenance as audit evidence; keep group-level aggregation deferred. |
| Trend Alignment | Keep group axis and layout axis distinct; reject unsupported query filters; use a 90-degree-period orthogonal frame when the whole projected group has no unique major axis. |
| Distance | Preserve centroid and optional route meanings; cache receipt reuse is an efficiency task only. |
| Axis Potential | Preserve support formula; validate exact current member bindings and same-plane inputs; exclude undefined or orthogonal-frame-only directions with reasons. |
| Hierarchy | Preserve accepted family support values; reject mixed planes, publish child IDs, and report full-scope completeness. |
| Local Trend | Preserve its distinct discrete-node/group/wall streams; refuse to pick one side of an orthogonal frame and validate a warm publication once. |
| Form + Scale | Preserve category/form/scale meaning; bind v7 category evidence only to the namespace observed with the current source. |
| Scene Grid | Preserve raw scene and pair relation semantics; reuse the exact endpoint geometry used by distance calculation. |
| Isovist | Preserve the shared free-space observer domain and area weights; verify the effective Free Space dependency at evaluation and preserve computation/readback states. |

## Implementation and verification record

The owner committed the repair chain locally in JJ with the pre-repair audit
checkpoint retained at `codex/evidence-semantic-before` (`97e38f77`). The
current chain ends at `39933441` (Trend and Grid focused reuse). No remote push,
mainline merge, or Blender launch was performed.

| Area | Verified result |
| --- | --- |
| Query contracts | Geometry Relation and Trend reject unsupported domain and height filters on both retained and current-owner entries. |
| Direction | Trend uses group-level projection facts, distinguishes a unique 180-degree axis from a 90-degree orthogonal frame, and marks symmetric cancellation undefined. Grid consumes the Trend frame. Axis Potential, Hierarchy and Local Trend preserve exclusions rather than inventing a single axis. |
| Current ownership | A matching model-scoped Form + Scale v7 category is computed, cold/warm cache identity is stable, and a changed namespace no longer reuses the result. Current inputs without an independently observed namespace remain unclassified. |
| Isovist/readback | Current Free Space references, locators, raw state and Boolean value are checked. Stale or unverifiable dependencies do not publish observations. Redacted saved channels retain their original status/explanation; occupied and domain-outside cells remain readable without fabricated values. |
| Historical Free Space wire readback | The pinned real `/2` publication (24,442 cells) opens only as `historical`, including when a matching current observation is supplied; exact native receipt checks pass. Ordinary validation/listing remain `/3` only. The strict compatibility profile now pins the exact reviewed current bytes for the wire reader, `field_core`, `free_space_field`, and Axis Potential; its original-version fingerprints and unknown-byte rejection remain unchanged. |
| Relation/cache structure | Geometry Relation remains member-pair audit evidence with group aggregation deferred. Axis/Hierarchy reject mixed planes and preserve complete child/profile status. Validated port receipts and immutable output identities/channels are reused without weakening reference checks. |
| Free Space candidate pruning | Shapely `STRtree` only removes bounding-box-disjoint records; the original exact center-cover or positive-area intersection decides occupancy. A 100-record, 32×32 fixture produced identical complete-sample fingerprints before/after: cell-center `6f0184b84069de4a190e393577ced1b9f7c9ee83b659c7890115ff3e2657ac10`; free-component `945fe7a3a47685a0b9803ccf7d0ac732e8f857eca9d1e5bb6e8eb01a55238480`. Broad-phase candidates were 96 and 299, versus 102,400 full-scan occupancy predicate opportunities per mode. |
| Trend/Grid/Scene Grid performance | Trend no longer builds its unused 666 group-pair / 4,386 member-pair audit, and one-entry immutable description reuse is keyed by full scene content. Grid's 682-point fixture reduced repeated shape builds 2,728→0 and angle-gap calls 2,732→4. Scene Grid reused group endpoint unions, reducing union calculations 6→3 for three complete groups. Seven canonical output JSON hashes remained identical across the Grid/Scene Grid optimization. |
| Shared/cache performance | For 120 output targets, identity hashing fell 242→1 and target-address reads 36,420→360 while output values, identity and payload fingerprint stayed equal. Distance/Axis receipt loading fell from two store reads/decodes to one per cache hit; Local Trend hit validation fell from two passes to one. These are synthetic counter results, not large-model timing promises. |

Verification included a cross-package Pixi run with 1,002 passing tests and one
skip for absent historical S4 plane metadata; the pinned Geometry Relation IFC
contract/report test passed for 37 groups, 666 group pairs and 4,386 member-pair
observations. Its generated local report is under
`outputs/design/group_geometry_relation_field_ifc/run_20261220T134721Z_656024/`.
After that run, additional Free Space and version-guard tests passed in their
focused runs.

The historical-v2 readback follow-up then ran nine focused modules covering
Blender session serialization, request and legacy-cache guards, Free Space,
Isovist readback/owner/package, and whole-group Trend: **494 passed, 14
skipped, 0 failed**. The skips are confined to the absent saved Distance
bundle and actual v4 comparison described below. The exact real `/2` reader,
receipt binding, non-promotion, ordinary-validator/list rejection, and
malformed occupancy-mode cases passed.

The checked-in distance replay fixture is an older `planar-analysis-request/2`
publication. It now opens through the explicit historical path and remains
`historical`; even a matching current observation cannot promote it to current.
The synthetic v2 test also rejects ordinary current validation, occupancy-mode
fields absent from v2, and current reads. The actual native receipt and exact
adapter binding checks passed against all 24,442 saved cells. Fourteen tests in
the distance module remain skipped because its separate accepted distance
bundle and actual v4 comparison are absent; they are not counted as passes.
The run at
`outputs/design/group_geometry_relation_field_ifc/run_20261220T134721Z_656024/`
proves current IFC geometry-pair semantics, not missing/invalid-geometry
behavior: the pinned model has no such cases. No full suite, fresh Blender
capture, or newly authorized all-model replay was run. User-facing, browser,
SQLite-cache migration and full production performance acceptance remain
separate work.

## Follow-up implementation: three residual defects (2026-12-20)

The isolated JJ workspace `.worktrees/evidence-semantic-repairs-20261220`
starts at `99bd0113`. The owner committed the independent Trend change first
while the capture source regression was under review. Task 3 follows Trend
because both change `features/group_self_description.py`.

### Task 1: Form + Scale current IFC namespace handoff

`BonsaiConfirmedScopeOwner.prepare_form_scale_namespace()` reads the confirmed
capture's `identity.external_dependencies.linked_ifc`. It also accepts the
existing `sha256` and `family_namespace` fields. Every supplied declaration
must be valid and agree. An absent optional key is allowed. An explicit null,
a malformed fingerprint or conflicting sources leave the category unavailable.

The public v7 test confirms each synthetic capture before evaluation. With two
qualified chairs from the matching source the score is 1.0. The identical
request hits the cache. A changed IFC fingerprint misses and the old category
facts no longer qualify. Independent review found that null could fall through
to a valid top-level source. The corrected version passed all 84 checks across
confirmed scope, capture, v7 identity and cache. JJ `123270415570`.

### Task 2: Trend layout-axis dimensional consistency

The centroid covariance trace has units of squared length. `layout_axis`
requires `trace > geometry_tolerance ** 2` and a dimensionless relative
eigenvalue gap `delta / trace > 1e-10`. The whole-group direction and its
90° hull fallback are independent. The `+layout-axis/2` algorithm revision
invalidates earlier results and survives repeated handoffs without duplication.

The old code disagreed across units at 0.4 mm centre separation. Ten of the
18 new cases failed before repair. Independent verification passed 201 tests
covering metre and millimetre scenes, rotated axes, near-isotropy, coincident
centres, and consumption by Grid, Axis Potential and Local Trend. JJ `083086509de6`.

### Task 3: Geometry Relation overlap-area parameter and cache identity

`describe_group_relations`, `build_group_geometry_relation_envelopes` and
`build_group_geometry_relation_envelopes_from_retained_facts` accept the keyword
`overlap_area_tolerance_m2`. It defaults to `1e-6` m² (1 mm²), a project starting
value pending calibration. Pass a finite, non-negative number. Boolean and null
values are invalid. For example, to count every measurable positive area use
`describe_group_relations(scene, overlap_area_tolerance_m2=0)`.

The decision applies only to member pairs. Group aggregation stays `deferred`.
`features/_length_units.py` shares the existing Form + Scale conversion factors.
For a positive threshold, the decision uses square metres. Non-metre scenes
convert positive intersection vertices to metres before measuring for the
decision. This avoids magnifying cancellation in narrow translated overlaps.
An unknown scale leaves the observation unavailable with its reason and source references.
The measured area is retained even below threshold. Gap and contact retain the
length tolerance. Contact excludes classified overlaps. Polygon validity rules
and the Trend-only path are independent of the area threshold.

Overlap requires an area strictly above the threshold at coordinate precision.
For example, translating a 1 mm² sliver can move its measured area just above
1 mm². To estimate roundoff, add the cutoff to the sum of the coordinate
magnitudes times their perpendicular spans across the intersections in metres.
Multiply that entire sum by half machine epsilon. An excess within this
estimate counts as equality.
Zero bypasses the allowance. Tests cover 0.5, 1.0 and 1.5 mm², translated cases,
a nearby resolvable increase and a single coordinate step at zero threshold.
Separate metre and millimetre inputs exercise offsets from 0 to 1,000,000 m.

The existing `ParameterSpec` declares `m2`, `exposed=True` and
`RECOMPUTE_REQUIRED`. The default and an explicit equal value share the same
calculation identity. Their sources remain visible in `parameter_snapshot`.
The recipe binds the caller recipe and effective settings. A different threshold
invalidates the result even when a given pair stays separated. The IFC report
checks the description and every envelope before writing. Its package contract
retains the typed snapshot, effective recipe and producer version. The legacy
cache profile updates only the current parameter module's byte fingerprint.
JJ `299a6f86f83d`.

### Follow-up verification

The independent Geometry Relation review passed 155 tests in six modules
with the pinned IFC reserved for separate execution. The cross-package
review also checked 36 calls using nine geometries in metres and millimetres
with default and zero thresholds. All the known translated counterexamples
gave matching classifications across units.

The 17-module Pixi run passed 612 tests. It excluded the pinned IFC test for
separate execution. The focused runs above overlap this set. No live Blender
capture or full repository suite was run. The capture tests establish how
qualified facts are consumed, leaving their availability on new authoring
models unverified.

The initial area implementation passed the separate six-module run including
the pinned IFC (142 tests in 1,038.36 s). The report is in the isolated
workspace at `outputs/design/group_geometry_relation_field_ifc/run_20261220T161208Z_318d52/`.
It covers 37 groups, 95 members and 666 group pairs. The final revision
reused the saved polygons and holes, support areas and source manifest.
Replaying all 4,386 member pairs matched the report exactly across all
13,158 channel records, including gaps, classifications, areas and witnesses.
This replay did not reload the IFC.

Comparing that report with `run_20261220T134721Z_656024` from the main
workspace confirmed identical IFC and plan geometry hashes. All gaps, source
references and classifications agreed. Both runs found 16 contacts and zero
overlaps at the default settings. Five of those contacts had measured
intersection areas from 0.001435 to 0.302305 mm². The previous report recorded
zero in those five area fields. Passing `overlap_area_tolerance_m2=0` to
`describe_group_relations` on each of the five retained pairs classified all
five as overlaps and preserved their measured areas. The revised recipe
changed all 666 cache identities. The new report reads back as `fresh`.
The pinned model has no intersections above the default threshold, shared
members or invalid geometry. Synthetic cases cover these boundaries.

Local logs, file hashes and task diffs are under
`.superpowers/sdd/evidence-package-semantic-repair-plan-20261220/` in the
isolated workspace. The Pixi runner used a package-compatible junction
`order_analyzer_semantic_test_alias` pointing to that workspace and the
existing vendored OCTA directory on `PYTHONPATH`. The first line of each log
contains its full command. `final-cross-c.log` records the joint regression.
`task3-independent.log` records the IFC run. `task3c-independent-replay.json`,
`compare_pinned_reports.json` and `zero_threshold_replay.json` record the
final replay, the comparison with the earlier report and the five-pair check.
