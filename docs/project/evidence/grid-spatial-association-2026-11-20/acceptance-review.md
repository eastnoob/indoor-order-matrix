# Grid SPACE-level spatial-association acceptance review

Date: 2026-11-20 (Europe/Berlin).  
Role: independent acceptance-contract and adversarial-design review.  
Status: **design review only; no production implementation, cache rewrite, IFC edit, or version write**.

## Review result

The clarified question is a **space-level layout relation**:

> Given an explicitly declared space and its actual finite structural bays, does the complete set of whole furniture groups exhibit a specified geometric association with that bay structure, while retaining each group’s own grid-relative location and the displacement/arrangement among groups?

The current per-group B (`axis_distance_imbalance`) is mathematically implemented correctly but fails this estimand. It must remain readable as frozen historical evidence and must not be renamed or presented as the replacement. D (`paired_direction_deviation`) remains accepted and unchanged.

A unified relation representation is acceptable: nodes are the original whole groups; node facts retain finite-grid overlap and named-axis position; edge facts retain relative displacement and any declared arrangement relation. A graph or table is only an evidence representation. It is not an association score until one estimand and one normalization rule are frozen. The proposed scalar must therefore be a new named channel with a scalar or `null` observation in `[0, 1]`, never a weighted sum of “group position score” and “pair distance score”.

**Acceptance verdict:** the representation contract can proceed; the scalar estimator is **final-blocked** until its null/reference model, scene-domain authentication, and dependence handling are specified and tested. Existing B/D production and artifacts are preserved.

## Facts checked against the current code

- `features/group_grid_alignment.py` emits six raw channels per original `furniture_group` target. The raw package retains each `GroupProjection`, full Body geometry, finite source axes, coverage facts, and the original PCA source envelopes. A cell fragment is evidence for its source group, never a new group.
- `features/group_grid_alignment_processing.py` currently reduces each group’s U/V position channels to B and its direction channels to D. B is a local axis-distance imbalance; it does not encode bay identity, whole-scene distribution, or intergroup arrangement.
- `features/field_core.py` does **not** require a processed output target to have the same identity as its raw inputs. `EvidenceOutputChannel` accepts any explicit non-empty `kind/id/identity`; processed lineage must point to real channels in the same raw publication, cannot promote an unusable source, and cannot emit a scalar outside its declared range. This is sufficient for a scene target if the producer supplies the missing semantic facts.
- The generic package contract does not authenticate a scene target’s member set, completeness, or domain. `target_ids` and freshness are package-level identity checks; they do not prove that all groups in a declared space were supplied.
- Current Grid input records include the selected plane, Grid, axes, Body provenance, and group completeness. They do not carry an authenticated room/Space domain or a fixed-obstacle/free-placement domain. The current Grid run intentionally uses full-height Body projections and no domain/height crop.
- The existing Euclidean group distance is derived from the Body-union centroid. It is a displacement description only. `path_distance` describes obstacle-mediated routing and must not be substituted into a grid-registration estimand.
- Existing PCA must be reused by exact source reference. A new position computation must not re-run PCA, use a member-weighted self-description center in place of the Body-union geometry, or treat the companion axis as an independent PCA observation.

## Required observation contract

The producer must declare a single **space target** (for example, `furniture_group_set` with a stable identity derived from scene namespace, selected Grid, query/plane, domain identity, and sorted member IDs). The target is not inferred from a label or from whichever groups happened to arrive.

The target’s raw scope record must contain, at minimum:

- the complete sorted `member_group_ids` and one immutable source identity for every member;
- the selected Grid identity, finite-axis inventory, analysis plane, coordinate registration, and query identity;
- the authenticated spatial domain identity and geometry/provenance, including whether fixed structural obstacles are included and whether target furniture is excluded from the placement baseline;
- per-group records retaining the original group target, full Body geometry (including disconnected components and holes), bay intersections/shares, named finite-axis pairs, and coverage/state reasons;
- pair or arrangement records derived from the same group set, with deterministic pair keys and explicit dependence semantics; and
- a scope fingerprint included in the raw/cache identity.

Every group remains one observation unit. A group crossing several bays remains one node with several bay-bound facts. A group centroid may be retained as one displacement coordinate only when the estimator declares that reduction; it never replaces the Body for bay coverage or permits a large/disconnected/holed group to be silently collapsed.

The processed position channel should use a distinct name and version, such as `space_grid_position_association` / `grid-space-position-association/1`. It must publish exactly one finite scalar or `null` for the scene target, with `status`, `explanation`, `scale`, `derived_from`, `source_ids`, scope/coverage metadata, estimator/reference identity, and all numerical diagnostics. `[0,1]` is a range contract, not evidence that the value is calibrated or comparable to B, D, distance, or axis-potential support.

A scalar is permitted only when the estimator consumes both parts of the declared relation: group-to-grid registration and intergroup arrangement. If the chosen estimator cannot identify both from the available scope, the value is `null` with an explicit state. It must never fall back to B, a single group, a nearest axis, a nearest bay, a room inferred from the Grid, or `1-p`.

## Final-blocker gates

These gates block acceptance of a numeric scene scalar. They are not optional quality improvements.

### 1. Explicit complete scope and membership

**Gate:** The package receives one explicit scene target and sorted member list. Every declared group has exactly one current whole-Body source and every source is bound to the same plane/query/Grid registration. Duplicate IDs, conflicting member bindings, omitted groups, or hidden filtering fail the run.

**Failure state:** `ambiguous`, `invalid`, or `not_available` with `null`; never compute over the surviving subset and call it the space result.

**Test:** Remove one group, duplicate one group with conflicting members, reorder the input, and inject a stale source. The run must preserve diagnostics and emit no numeric scene value.

### 2. Authenticated space and fixed-structure domain

**Gate:** A numeric association claim that uses a placement baseline must bind to an explicit finite Space/domain and a source-proven fixed-structure inventory. The current Grid package does not supply this. A current furniture-containing free-space mask is not an independent placement baseline.

**Failure state:** `not_available`/`unknown` + `null` when the domain is missing, cropped, unregistered, or includes unresolved target furniture in the supposed baseline. A valid domain with a group outside it may use `outside` + `null`; absence of a domain must not be reclassified as outside.

**Bounded limit:** If the selected estimand is deliberately restricted to structural grid geometry and does not claim feasible placement, the missing room/obstacle domain is a documented scope limit. It remains a final blocker for any statement about “where furniture could have been placed” or chance placement.

**Test:** Same Grid and groups with no domain; with a furniture-containing mask; with a fixed-structure-only domain; and with a domain/query mismatch. Only the authenticated case may produce a numeric value.

### 3. One estimand and one normalization

**Gate:** The design names exactly what the scalar estimates, its reference/null arrangement, increasing meaning, and endpoint semantics. It must combine node and edge facts through one declared estimator. No arbitrary position-plus-pair weights, no post-hoc max/mean selection, and no (1-p) or (1-)p-value conversion.

**Failure state:** `not_evaluated`/`not_available` + `null` until the estimator is frozen.

**Test:** Formula review must show that two layouts with identical internal arrangement but different registration to the fixed Grid can differ when registration is part of the estimand; a rigid joint transform of both layout and Grid must preserve the result. Formula and semantic graders must be separate: a numerically exact B-like implementation is a semantic failure for this question.

### 4. Dependence and pair accounting

**Gate:** Pair relations are derived from the same finite group set and are not treated as (N(N-1)/2) independent observations. Any graph summary must state whether edges are descriptive, kernel inputs, or an estimator with a dependence correction. No hidden pair down-selection may occur.

**Test:** Replicate one group or duplicate a geometric pattern while holding the declared scene scope fixed. The scalar must follow the declared estimator and effective-sample rule, not increase merely because more correlated edges were emitted. A two-group scene must not be assigned an apparently precise effect from one edge.

### 5. Finite/nonorthogonal geometry and no infinite-lattice substitution

**Gate:** The estimator consumes the actual finite axis segments and valid bay polygons, including unequal lengths, skew/nonparallel U/V axes, split/intersecting lines, holes, and unestablished cells. It must preserve original-axis identities and never extend an axis or silently orthogonalize the Grid.

**Test:** Axis renaming, U/V label exchange where the declared estimator is symmetric, equivalent ring serialization, finite endpoint changes, skew cells, and a grid with unresolved/failed axes. Invalid or unestablished geometry yields retained raw facts plus scalar `null` where identifiability is lost.

### 6. Multimodal and repeated placement behavior

**Gate:** The estimator cannot collapse multiple repeated positions into a fictional center or let symmetric modes cancel. It must represent all declared group locations and all relevant displacement modes.

**Test:** Two equal repeated rows in one bay, two modes on opposite sides of an axis, repeated groups that straddle axes, and two identical patterns in different bays. The raw relation must show both modes; the scalar must follow the declared multi-modal estimand or be `null`, never silently report a central single mode.

### 7. Whole-group, rigid-transform, and translation semantics

**Gate:** The complete group Body is the unit of bay coverage; intergroup displacement is derived from the same coordinate registration. A common rigid transform of both Grid and groups preserves the result. A translation of the furniture set with Grid fixed preserves internal arrangement but changes registration; the output contract must say which part of the estimand changes.

**Test:** Apply joint rotation/translation to Grid and groups, translate groups only, rotate one group only, and compare a disconnected/holed group with its centroid surrogate. The first joint transform must be invariant; the second must change only if Grid registration is in the estimand; the centroid surrogate must not be accepted as equivalent Body evidence.

### 8. Finite values, status, and null discipline

**Gate:** No NaN/Inf, epsilon replacement, fabricated zero, or fabricated one. A scalar is `computed` only when all required scope, domain, geometry, and estimator gates pass. `partial` may preserve covered raw relations, but a partial scene must not be presented as a complete-space scalar unless the estimator explicitly defines a covered estimand and labels it.

**Test:** Empty scope, one-group scope, zero-area Body, zero-distance pairs, no positive valid bay area, missing PCA, failed axis source, budget exhaustion, and finite but non-identifiable one-bay scenes. Each output must have a meaningful status/explanation and a scalar only where defined.

### 9. Source lineage and versioned reuse

**Gate:** The scene output’s `derived_from` references every consumed raw channel or a single explicit scope channel that itself contains complete child references. `source_ids` include all groups, Grid axes, domain, and original PCA/Body sources. The scene identity includes sorted membership, domain, plane/query, estimator version, and parameters.

**Test:** Reorder groups, alter one member source, change domain geometry, change Grid axis inventory, change PCA source bytes, and alter estimator parameters. Each change must invalidate the appropriate raw/processed identity; an unchanged receipt must replay byte-identically without calling geometry/PCA again.

### 10. Migration compatibility for frozen B/D

**Gate:** Existing `group-grid-alignment` raw and processed B/D records remain readable with their old identities, formulas, statuses, and visual artifacts. The new scene channel has a distinct output/processor/schema version or an opt-in scene package. A scene target must not overwrite a `furniture_group` B/D row.

**Test:** Re-read the accepted historical B/D receipt; compare raw bytes and processed identities; run the legacy no-scene path; run the new scene path; verify the old records are unchanged and new scene records are additive. A current raw-only caller must still work without scene scope or a processor.

## Bounded limits that do not block the first structural implementation

These limits must be stated in the result, but they do not require a new framework:

- A single real layout supports geometric association evidence, not designer intention, causation, or proof of independence.
- A single chosen Grid is an analysis reference. Without native per-group Grid ownership, the result must not claim universal automatic multi-Grid applicability.
- Euclidean Body-union-centroid displacement is a valid descriptive relation if declared; it is not a route, clearance, or walkability relation. `path_distance` belongs to another estimand.
- A scalar cannot preserve all raw geometry. The raw relation table/graph and exact source lineage must remain available for inspection.
- Shared walls and Grid axes can explain the same placement. The output may report geometric association but cannot identify which structure caused it.
- Approximate numerical integration may retain a computed value only when a complete physical domain was covered and the estimator’s full round was completed; budget/ refinement differences are diagnostics, never error bounds.
- Shared `[0,1]` ranges do not make this scalar comparable to D, B, distance, or potential support without matching quantity, reference, direction, and calibration.

## Minimal implementation surface and call sites

The smallest complete implementation should reuse the current package and contracts while isolating the scene result from legacy B/D:

1. **Scene input and raw relation:** extend the Grid package entry (or add a narrow `group-grid-spatial-association` package that consumes the current raw publication) with an explicit scene scope record containing member IDs, domain identity/geometry, fixed-structure provenance, and estimator reference facts. Keep current per-group raw channels and PCA envelopes untouched.
2. **Kernel:** add one small relation helper beside `features/group_grid_alignment.py` that builds deterministic node/edge observations from the existing whole-group geometry, bay overlap, named-axis positions, and Body-union-centroid displacement. Do not create a second PCA, path solver, assignment framework, or generic graph framework.
3. **Processor:** add a new versioned processor channel for the scene target. Preserve `build_group_grid_alignment_processor()` legacy B/D behavior or provide a separate scene processor/package. The processor must return one scene scalar/null and preserve exact raw lineage.
4. **Package contract/cache:** include scene membership, domain/fixed-structure source, Grid/plane/query, estimator version, and parameters in the relevant package identity. Prefer a separate package ID if adding a scene target would otherwise churn accepted legacy raw identities. Existing whole-package freshness rules remain authoritative.
5. **Runner/export:** update `scripts/design/group_level/run_group_grid_alignment_ifc.py` only for opt-in scene execution. Export a scene relation JSON/CSV with member manifest, domain/coverage/state reasons, scalar/null, raw/processed identities, and lineage. Existing B/D CSV and maps stay byte-compatible for legacy runs.
6. **Tests/fixtures:** extend focused Grid contract, package, processing, lifecycle, runner, and visualization tests; add a small dedicated spatial-association test module if needed. Use synthetic fixtures for the gates below before any designated IFC run.
7. **Docs/exports:** synchronize the maintained Grid design note, architecture memory, and software-architecture map after implementation. No public `features/__init__.py` export is needed unless a caller-facing constructor is intentionally added; the existing package functions are module-level APIs.

No change to `features/field_core.py` is required for the basic scene target because its generic target and processed-lineage rules already permit it. A shared-contract change becomes necessary only if the implementation wants the core to authenticate memberships/domains globally; that would exceed this slice.

## Required fixtures and independent grading

Use two independent grades for every candidate:

| Grade | Pass condition | Typical failure that must be caught |
|---|---|---|
| Semantic fit | The result answers complete-set spatial association with actual bays, retaining group locations and arrangement, and states its limits | B formula passes arithmetic but answers per-group bilateral distance imbalance |
| Formula/contract accuracy | The implementation is deterministic, finite, invariant as specified, correctly versioned, and exactly traceable | A plausible scene score silently drops a group, double-counts pairs, or reuses stale domain/PCA |

Minimum synthetic fixture matrix:

- one bay/one group and one bay/two groups (identifiability/null behavior);
- complete finite orthogonal bays and unequal bays;
- finite skew/nonparallel axes and unresolved/failed axes;
- groups crossing multiple bays, disconnected components, and holed Bodies;
- repeated positions in one bay, mirrored modes, and multimodal rows/columns;
- arbitrary whole-layout translation with Grid fixed;
- joint rigid transformation of Grid and all groups;
- one-group rotation and pair displacement changes;
- duplicate/missing/conflicting membership and stale source identities;
- missing domain, domain containing target furniture, fixed-structure-only domain, and domain/query mismatch;
- `euclidean` Body-union-centroid displacement versus `path_distance` to ensure the latter is not consumed;
- budget exhaustion/complete-round and finite/null edge cases;
- exact raw replay, cache hit, parameter change, domain change, and old B/D receipt replay.

For the designated IFC, display the full set of group Bodies, finite axes/bays, per-group bay shares, and a separate intergroup relation layer. Do not color individual groups as “good/bad” from a scene scalar; the scalar belongs to the scene target and must be accompanied by its member/domain/state manifest. A null scene value should be visibly labeled with its reason, while D remains available in its accepted direction map.

## Questions requiring root/statistics decision

1. What single estimand will define the `[0,1]` scene scalar: a conditional registration effect, a declared arrangement-kernel contrast, or another standard quantity? What is its explicit null/reference arrangement?
2. Can the first release require an authenticated fixed-structure Space/domain, or should the structural-only mode be published as a bounded descriptive relation with no placement-baseline claim?
3. What is the declared dependence/effective-sample rule for edge relations? How will the scalar avoid gaining apparent evidence from (N^2) correlated pairs?
4. Is a one-group or one-bay scene always `null` for this question, or is a separate group-to-grid-only descriptive channel wanted? The acceptance review recommends `null` for the combined scene scalar.
5. Should migration use a separate `group-grid-spatial-association` package ID, or an opt-in scene target within the current package with a versioned contract? The review recommends isolation if legacy cache identity would otherwise change.
6. What endpoint meanings are defensible for 0 and 1? The scale must not advertise “no association” or “perfect association” until the estimator and reference model prove those endpoints.

## Final status labels

- **FINAL-BLOCKER:** no explicit complete membership; no authenticated domain when the estimand claims feasible placement; no frozen single estimand/reference; pairwise pseudo-replication; hidden group dropping; unbounded/infinite-grid substitution; stale or incomplete lineage; or any migration that overwrites frozen B/D evidence.
- **BOUNDED-LIMIT:** geometric association cannot establish intention/causation; selected Grid may be a declared analysis reference rather than native ownership; Euclidean centroid displacement is not routing; approximate refinement is not an error bound; shared `[0,1]` is not cross-package calibration; and raw relation evidence cannot be replaced by the scalar.

Until the final-blocker items are answered, the design should remain in research status and publish only explicit raw relation evidence or `null` scene output, while preserving the accepted D channel and historical B artifacts.
