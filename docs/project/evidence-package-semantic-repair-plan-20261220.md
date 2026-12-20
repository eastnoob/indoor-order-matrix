# Evidence Package Semantic Repair Plan

Date: 2026-12-20

This is a plan only. It does not authorize implementation, large-model reruns,
Blender use, output regeneration, or commits. The owner audit is a set of
findings to verify against the current owner path; it is not evidence that all
retained numeric values are wrong.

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
| Free Space | Preserve cell eligibility and status semantics; performance indexing is optional and must preserve exact occupancy/unknown checks. |
| Grid / Frame | Preserve its finite authored-grid relationship measure; reuse group direction and hoist invariant direction calculations. |
| Geometry Relation | Retain member-pair gap/contact/overlap and provenance as audit evidence; keep group-level aggregation deferred. |
| Trend Alignment | Keep group axis and layout axis distinct; reject unsupported query filters and add the confirmed group-direction fallback. |
| Distance | Preserve centroid and optional route meanings; cache receipt reuse is an efficiency task only. |
| Axis Potential | Preserve support formula; validate current member bindings and same-plane inputs; exclude undefined group directions explicitly. |
| Hierarchy | Preserve accepted family support values; reject mixed planes and repair child identity/completeness audit fields. |
| Local Trend | Preserve its distinct discrete-node/group/wall streams; remove only duplicate cache-hit validation after equality checks. |
| Form + Scale | Preserve category/form/scale meaning; repair the current-owner v7 namespace handoff. |
| Scene Grid | Preserve raw scene and pair relation semantics; reuse already computed group geometry. |
| Isovist | Preserve the shared free-space observer domain and area weights; repair freshness propagation and complete saved cell-state readback. |
