# Grid scene relation — final implementation plan

Date: 2026-11-20 (Europe/Berlin)

Status: **descriptive scene relation v1 implemented and independently verified; numeric position estimator unresolved.** Task 1 accepted at `4a30284a03c2`: 157 passed / seven historical fixture skips. Task 2: 86 independent tests without skips and real strict Grid/scene cache replay; both tasks SPEC PASS / QUALITY PASS. Actual delivery retains 37 groups/666 pairs, a new descriptive position view and byte-identical accepted direction files; user visual acceptance pending. Computational contract consolidated on 2026-11-21 in the [owning design record](../../project/group-grid-spatial-association-design.md#executable-relation-algorithm-v1--frozen-2026-11-21); results and limits in [acceptance](../../project/evidence/scene-grid-relation-implementation-2026-11-21.md).

The later requirement is one continuous position scalar-or-null per original group, with independent D. This plan owns the accepted scene raw slice; its scene target and placeholder do not restrict future processed targets to scenes. See the [maintained per-group synthesis](../../project/evidence/per-group-position-scalar-grill-2026-11-21.md) for the completed upstream audit, corrected requirements and next semantic experiment.

## Goal

Publish a replayable scene-level raw relation describing one explicit collection of complete furniture groups against one authenticated finite structural Grid. The relation must retain each group's Grid-relative evidence and the relationships among groups. It must not claim design intent, quality, independence, or a calibrated 0–1 position score.

## Package boundary

Create a separate package rather than changing `group-grid-alignment`:

- target: `{"kind": "layout_scene", "identity": ...}`;
- raw channel: `scene_grid_relation`;
- scope: the runner's declared `group_role=furniture_group` inventory, with sorted group IDs and member IDs;
- estimand scope: `structural_descriptive`;
- `domain_binding`: explicit `authenticated` or `absent`. `absent` is valid for this raw structural relation and never means outside-room or zero opportunity;
- processing: off in the first slice. If the shared output contract exposes `space_grid_position_association`, its observation is `null` with `not_evaluated` or `not_available` and the exact missing reference/domain/estimand reason.

The existing group-level package remains unchanged. Its six raw channels and accepted PCA envelope are inputs to the scene relation, not targets to be re-published or merged.

## Raw observation schema

The single scene observation contains:

1. `source_scope`: original IFC identity, analysis plane, query, Grid identity, sorted group/member manifest and recipe/version.
2. `grid_reference`: finite source axes, cells, topology/status, axis identities and their lineage.
3. `groups`: one record per complete group containing Body fingerprint, area, centroid anchor, Body completeness, and nested references to `grid_reference`, `bay_overlap`, `axis_position_u`, `axis_position_v`, coverage and unknown reasons. A group crossing cells remains one group; intersections are evidence attached to it.
4. `edges`: one canonical record for every unordered pair. Each record contains sorted `group_ids`, both endpoint centroids, `delta_xy` in the analysis-plane frame, Euclidean distance in metres, the reused group-distance source-channel reference, and `measurement_scope={"centroid_anchor": true, "full_body_relation": false}`. The vector is required because a distance scalar cannot reconstruct orientation or layout order. `path_distance` is excluded.
5. `domain_binding`: the structural-only binding status and, when available, authenticated independent-domain identity. The current slice may leave the identity absent.
6. `lineage`: source IDs, plane/query identity, Grid/axis/cell fingerprints, member scope, upstream channel references, algorithm/schema versions and cache dependencies.

`placement_rule_profile` is a future prose proposal, not a field implemented by this raw object. If an actual authenticated source rule and consuming requirement are established later, a separate contract may retain scoped classes such as `centerline`, `grid_crossing`, `face`, `edge`, `grid_band`, `module_fit` or `functional_zone`, with source, applicability, scale and registration. This plan does not implement that contract. Missing project rules assert no placement preference and never imply a generic distance score.

The verified 2026-11-21 literature review distinguishes the structural Grid, a project-declared planning/furniture module and the actual complete groups. Keep all three separate. A declared module needs explicit scale and registration (origin/orientation or equivalent), provenance and applicability before a corresponding conformance evaluation can be designed; the publications do not authenticate these facts for the current IFC. The later upstream audit confirms the profile is prose-only; this corrects a capability implication, without adding module inference or changing the accepted raw-only slice. See the [primary-source and Zotero record](../../project/evidence/grid-spatial-association-2026-11-20/verified-primary-placement-rules-2026-11-21.md).

The pair table is one scene relation object. Its `N choose 2` rows are dependent edges, not independent observations and never votes for a scene score.

## Reuse and implementation order

1. Add a pure scene relation kernel that consumes existing `GroupProjection` facts and the existing group-level Grid raw outputs. Reuse `GroupProjection` Body unions, area/centroid audits, finite Grid/cell topology, bay shares and U/V readings. Supplement the existing Euclidean pair scalar with the canonical centroid displacement vector; do not alter `group_distance._shape` or its public output.
2. Add a scene evidence-package adapter using `field_core`'s existing target mapping, raw/processed separation, lineage and cache contracts. The cache identity must bind sorted membership, Grid/axes/cells, plane, query, source/PCA facts, Body fingerprints, domain-binding status and recipe version.
3. Add the scene runner/manifest. It must prove source preservation, deterministic group/edge ordering, cold calculation versus identical cache hit, and invalidation after source, Grid, plane, query, scope/member or recipe changes.
4. Add two independent renderers. Reuse existing Frame drawing primitives but do not change the historical `frame_overview`/`frame_focus` meaning.

## Visual contract

**Position scene view** shows finite U/V axes and cells, all complete Body footprints with holes retained, bay-share encoding, named local U/V position annotations, and all centroid displacement edges. Edges may use low alpha or a focus mode for legibility, but the raw manifest retains every edge. No good/bad color and no scene value painted onto groups.

**Direction scene view** reuses the accepted original PCA/paired-direction deviation semantics and renders them separately from position. It does not apply a new weight or produce a combined quality score.

Two scene views do not establish two scene-level numeric scores. The direction view shows existing group-level observations in scene context; no new whole-scene directional scalar is defined here. Output normalization remains separate from the relation kernel and cannot define the unresolved position estimand.

Both views must include a legend/manifest stating units, scope, missing/partial/unknown conventions, and that centroid anchors are descriptive displacement anchors rather than preferred locations.

## Acceptance matrix

### Raw relation

- one group and zero groups;
- one effective cell with two distant groups (must remain non-identifiable, never become a low score);
- same-cell versus multi-cell groups;
- multimodal/opposite-side/repeated bay shares;
- cross-cell whole groups;
- holed and disconnected Bodies;
- unequal-width and skew finite cells;
- failed/unresolved axes and partial/unknown coverage;
- missing, duplicate or conflicting members;
- deterministic `N choose 2` edge count and endpoint/delta orientation;
- `path_distance` absent;
- unchanged raw bytes and lineage on cache hit;
- cache miss after source, Grid, plane, query, scope/member, domain-binding or recipe change;
- joint rigid transform policy and groups-only translation policy are explicit in the manifest.

### Literature-informed semantic cases — added 2026-11-21

- One structural bay may contain several source-declared planning units: keep the finite bay, complete furniture groups and planning references distinct; do not split groups to fit the units.
- Different local U/V positions may participate in one declared coordinated planning system: preserve their coordinates without assigning a preference to one location.
- Internally repeated groups may be unregistered with the actual Grid/project rule: preserve both intergroup regularity and Grid-relative offsets; the first must not stand in for the second.
- A joint translation of all groups against a fixed Grid preserves pair displacement/distance while changing Grid-relative placement. Assert both facts without freezing a null distribution or numeric score.

These are raw geometry, lineage and interpretation obligations. No fixture may turn a literature example into a default project module, ideal phase or expected 0–1 result.

### Processed placeholder

For the current slice, assert `observation is None`, a non-computed status, and a blocker naming the absent source reference, independent domain, estimand or null. Assert no NaN, Inf, fabricated zero, fabricated one, `1-p`, or partial-as-complete scalar. Do not add expected numeric fixture values until a future estimator is separately frozen.

### Regression

Run the existing group Grid/Frame package tests and designated IFC replay unchanged. The new scene package must not alter the existing `37 × 6` group-level output contract, historical B/D replay, PCA source envelope, or IFC bytes.

## Future scalar gate

A future descriptive numeric position value requires source-defined structural references (or an explicitly versioned derivation), a frozen estimand, finite/nonorthogonal/multimodal/cross-bay rules, endpoint semantics, continuous per-group attribution, dependence handling and a common output ruler. An independent finite placement domain and justified null additionally apply to placement-opportunity, independence or significance claims; they are not universal prerequisites for a deterministic descriptive discrepancy. Joint rigid translation against a fixed Grid/domain remains only the historical statistical-null proposal. Its null rank is separate from effect size and must never be mapped with `1-p`. Authored ideal slots, equal group counts and closed/congruent comparison patches are not universal requirements for the latest per-group descriptor.

## Explicitly skipped in this slice

No new scalar formula, automatic multi-Grid chooser, inferred room domain, causal/design-intent claim, live UI integration, Form+Scale work, or dependency installation is included.
