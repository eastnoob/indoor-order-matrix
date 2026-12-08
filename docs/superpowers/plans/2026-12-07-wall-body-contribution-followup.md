# Wall Body Contribution Follow-up

> **For agentic workers:** Use the existing Superpowers debugging, test-driven development and independent verification workflow. This continues the accepted local-trend workline.

**Goal:** Use available native wall axes or full-3D Body directions, and measure actual related Body support and height without unnecessary convexity or axis-contact gates.

**Architecture:** Keep direction priority and the numerical h/U/C/P formula. In the IFC adapter, a single straight wall direction receives the longitudinal projection union of actual domain-related Body contacts, including full-height boundary contacts. Measure related height independently in the common XY/up frame. Curved and mixed-direction mappings retain their separate contracts.

**Tech Stack:** Existing Pixi Python 3.12, Shapely, NumPy, pytest; no new dependency.

**Spec:** `docs/superpowers/specs/2026-12-02-group-local-trend-adaptation-design.md`, with the user's 2026-12-07 clarification superseding convex-body and physical-to-axis connection qualification.

## Workline and constraints

- Workspace: `D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/local-trend-adaptation-jj-20261203`.
- Inspected base: `mtlqvuwvpqlk / 4dd4c249ef78`; current change: `mkpknpsqwrwl / 4444b0ac52c5`. Root is the sole version writer.
- Preserve unrelated dirty outputs, immutable run07, source IFC, original groups, domain and formula. No push/merge is part of this correction.
- Actual retained-model replay is a new numerical computation on pinned source geometry, not a fresh native capture or domain confirmation.
- Visual: required; one compact actual plan should resolve whether repaired walls contribute over the expected retained Body support. Reuse source plan geometry, do not copy meshes/CAS.

## Review focus

Window material above/below a cut must remain usable; actual full-height gaps remain gaps. Nonconvex and laterally offset Body must not lose direction/support. Scope-related height must exclude unrelated tall geometry. Invalid units/frames/indices remain unavailable. Repeated contacts or components must not multiply one original-wall budget.

## Task 1: Adapter and regression correction

- [x] Add failing behavior checks for nonconvex support, full-height boundary windows, independent related height, and Body fallback after unavailable Axis.
- [x] Implement the adapter changes in `adapters/ifc_local_trend_geometry.py`; add explicit versioned geometry policy to published facts for cache invalidation.
- [x] Update superseded proof-oriented tests, retaining invalid-source and genuine short-axis controls.
- [x] Run affected geometry, numerical, publication/cache and saved-view checks; independent reviewer runs acceptance against frozen file hashes.

## Task 2: Actual retained-model computation and delivery

- [x] Authenticate only the eleven selected retained Body meshes; do not expand whole saved geometry.
- [x] Rebuild wall inputs from full Body and the pinned domain; record prechange false absence and postchange support/height/contributions.
- [x] Run the current numerical kernel and check all expected wall budgets, actual gaps, original identities and combined arithmetic.
- [x] Generate the smallest useful actual scored plan and independently inspect its numerical bindings.
- [x] Synchronize specification and architecture, and report observed results and remaining limits.

## Observed verification

- The initial behavior regressions failed as expected before the adapter correction.
  The independent reviewer also found a rotated-native-axis endpoint-roundoff bug;
  its new regression failed before the precise native-bound correction.
- Frozen adapter SHA-256:
  `a362c11ef8b90226ed10f8110611f726377ec53f15de3f4cf9368c395389dfbc`.
  Root: 61 geometry/support checks and 158 affected tests, exit 0. Independent:
  135 affected tests and four behavior probes, exit 0; a separate one-ULP-short
  native control still reports partial. SPEC PASS / QUALITY Approved for code.
- Retained replay selects eleven wall Bodies through 22 authenticated mesh-array
  children. It preserves 37 groups, 95 original members and the same 8/3 wall
  admission identities. All eight admitted walls have complete support measurements and 4.5 m
  related height; all 296 group-wall rows have positive budget and denominator.
- Current-kernel combined A/B: `0.6492832534959965 / 0.5184297540321795`;
  wall A/B: `0.5088009125623036 / 0.48228531135821434`. All are computed/bounded.
  Independent geometry checks and 1491 arithmetic comparisons passed; maximum
  absolute arithmetic difference is `6.653454454053076e-09`.
- Historical 1/8 availability comes from the immutable task12/run07 baseline.
  `before-wall-summary.json` is an intermediate preparation made during editing,
  not a pristine old-implementation baseline. No fresh native capture or new
  domain confirmation occurred. The numerical kernel/formula is unchanged.
- Actual outputs and review receipts:
  `outputs/design/group_local_trend_ifc/body-support-20261207/`.
- Root viewed the actual scored A/B PNG: all eight admitted walls are marked
  W01–W08, with the original 95 member footprints, 37 group axes and node scores.
  W03/W05 gaps are absent material in the complete Body; W04's 0.15 m gap instead
  comes from the retained confirmed domain, with only endpoint contacts. Its Body
  is continuous. The view and explanation preserve this remaining scope limit.
- Independent delivery checking passed 123 identity, positive-weight, numerical
  binding and file-hash assertions. Final graph wording says positive weights,
  without asserting every directional numerator is positive. Code and numerical
  scope are technically verified; no user visual acceptance is inferred.
- Complete support measurement does not mean occupancy equals one: W03, W04 and
  W05 retain occupancy approximately 0.907216, 0.981250 and 0.936170 respectively.
- Final gap assessment: the user's native-Axis/3D-Body fallback and actual wall
  contribution requirements are met for this retained model. New native capture,
  domain revision, remote push and merge are outside this correction. A local
  task-only jj acceptance is recorded separately under the operation directory.

## Persistence assurance follow-up

- [x] Trace formal adapter → current owner → public package → numerical kernel,
  and verify the retained replay uses those modules without replacement values.
- [x] Verify full wall facts and versioned geometry/height/core policies enter
  publication and cache identity before reuse.
- [x] Add three cross-layer tests for native-axis-free window/concave Bodies,
  positive package weights, warm reuse and policy-only invalidation. Root's
  affected suite passes 133 tests; fixtures do not constitute a fresh native run.
- [x] Record the main-integration boundary and capture-launcher relocation issue
  separately from algorithm durability in the
  [persistence record](../../project/evidence/local-trend-wall-package-persistence-20261207.md).
