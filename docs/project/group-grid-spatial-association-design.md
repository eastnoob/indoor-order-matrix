# Grid spatial-association redesign — research and decision record

Date: 2026-11-20 (Europe/Berlin).
Status: **DESIGN FROZEN AFTER GRILL — scene raw relation slice approved; production scalar intentionally blocked.**

## Authority and corrected question

The user clarified that an existing whole furniture group is the smallest indivisible observation unit, not necessarily the final evaluation target. The position question concerns the distribution of all furniture groups in an explicitly declared space relative to the actual structural bays. Both each group's grid-relative position and relationships between groups must participate in that description. The user delegates design decisions to the agent and requests academic research, subagent grilling, a final implementable proposal, and maintained notes.

The earlier processed B (`axis_distance_imbalance`) executes its published formula correctly but does not implement this clarified question. Its historical artifacts and technical acceptance remain historical; B must not be presented as the new spatial-association result. The accepted direction D and its visualization are not being redesigned by this work. Raw geometry, original axis identities, coverage, sources, and original PCA lineage remain useful.

## Work plan and ownership

1. [x] Record the corrected business target and preserve the existing implementation boundary.
2. [x] Research architectural mechanisms and quantitative methods; retain verified sources and distinguish full-text evidence from metadata.
3. [x] Compare bounded candidate designs against semantic counterexamples; grill independently and cross-examine proposed repairs.
4. [x] Specify the approved raw relation estimand, blocked scalar gates, reuse/source dependencies, state gates, visualization, and acceptance plan.
5. [x] Independently review the written design, resolve or explicitly bound objections, and synchronize the maintained Grid notes and architecture status.

Root is the sole version writer. Three independent reviews cover architectural sources, quantitative methods, and implementation/acceptance contracts. Their reports live in `evidence/grid-spatial-association-2026-11-20/`. No implementation, dependency installation, IFC/Blender edit, merge, or push is included.

## Settled constraints

- Preserve whole-group identities and full Body geometry, including holes and cross-bay portions. Fragments are reference-bound evidence, never additional groups or votes.
- Observe group-to-grid and group-to-group relationships jointly. Do not add two arbitrary position/distance scores or treat derived pair relations as independent evidence.
- Retain two separate position/direction main channels; no third combined quality score. The new position output needs a truthful scalar/null `[0,1]` contract, not an unexplained remapping.
- Raw computation and processed normalization remain separate responsibilities. Preserve current raw-only callers and the accepted D semantics.
- Describe geometric association, not the designer's intention or causation. Failure to find association is not proof of independence.
- Do not use `1-p` as effect size. Do not infer a room from a grid or furniture bounding box. Current free space containing the observed furniture is not an independent placement baseline.
- A shared numeric range does not establish calibrated support or cross-package semantic equivalence.

## Mandatory adversarial examples

- Small randomly located groups naturally fit inside large bays: complete containment alone cannot certify association.
- Repeated groups regularly straddle axes: crossing a bay cannot automatically mean weak association.
- Two or more repeated positions per bay must not cancel to a fictional central position or disappear in a first-harmonic average.
- A furniture array's own regularity is not automatically a match to actual bay scale/partition structure.
- Whole-layout translation preserves internal relationships but changes registration to named axes. Rhythm correspondence and specific phase must be distinguished.
- A joint rigid transform of furniture and grid preserves their relationship; names, ordering and equivalent geometry serialization cannot change it.
- Large/disconnected/holed groups remain one group; a centroid is not a replacement for their full occupancy.
- Finite, unequal, skew and unestablished bays cannot silently become an infinite orthogonal lattice.
- Shared walls and grid axes can be a common explanation; geometric association cannot identify which was intentional.
- One bay, few groups, missing bodies or uncertain scope require identifiability/coverage handling rather than fabricated zero or one.

## Research ledger

- Consensus Deep research dispatched with the entire architectural/statistical question. The returned document will be saved verbatim, with its citations preserved, as a research artifact rather than silently rewritten into our decision.
- ScanSci PDF skill loaded. No ScanSci MCP actions are exposed in this client; an already installed local `scansci-pdf` command exists and will be checked for equivalent legal-only access. No login, cookie import, configuration change, or gray-source access is authorized or needed.
- Architectural claims, standard mathematical properties, and our engineering choices will be labeled separately below after source verification.

## Current decision status

The design is frozen for the next implementation slice: publish one scene-level raw relation object and the two requested visual views, while leaving the new scene scalar as explicit null/not-evaluated until its reference and independent domain are authenticated. No replacement formula is frozen. A unified relationship representation is necessary but is not itself a defined `[0,1]` association measure. The package must state precisely what it measures and what it cannot establish.





## Final grill decision — 2026-11-20

The independent architecture, statistics, geometry, scope, acceptance and visualization reviews agree on this boundary.

### Claim and scope

The package describes the geometric relation between one explicitly scoped furniture-group collection and one authenticated finite structural Grid. The current designated IFC scope is the runner's `group_role=furniture_group` inventory (37 groups and 95 member references); it is not a claim about every object in the IFC. The package cannot infer design intent, structural causation, quality or independence from the Grid. A complete furniture group remains one observation unit; bay pieces remain evidence attached to that group.

### Production decision

Do not freeze or implement the anchored fixed-coupling GW-style scalar as the production position score. Its adversarial failure is semantic: two distant groups in one large bay collapse to the same cell reference, so the fit introduces the hidden rule that groups sharing a bay should be near one another. Current cells also have no authored `reference_point`; a polygon centroid would be a versioned processor convention and can fall outside a concave cell. Equal node masses dilute the anchor as group count grows, and `L=max(...)` is scene-local. The current Grid query has no independent furniture-free placement domain, so no result can be called an independence or opportunity effect.

The candidate remains recorded in `evidence/grid-spatial-association-2026-11-20/statistical-review.md` and `stats-fixed-gw-probe.md` for future research only.

### Approved first implementation slice

Add one `layout_scene` raw relation object, reusing existing facts and publishing no new score:

- authenticated source IFC, Grid, finite axes/cells, analysis plane, cell topology/status and the explicit group/member manifest;
- every group's complete Body identity/fingerprint, area and centroid (centroid only for displacement anchoring);
- all positive-area Body/cell intersections and shares, with holes, disconnected pieces, partial and unknown coverage preserved;
- named U/V axis-position facts with their original source and status lineage;
- one canonical edge record per group pair containing existing Body-union Euclidean displacement/distance and only independently authenticated boundary relations; `path_distance` stays out;
- a dependency/lineage manifest proving one common source, plane, Grid and scope.

The edge table is one scene relation object. Its `N²` rows are not independent observations and must not become votes.

### Processed output and visual contract

Expose `space_grid_position_association` only as a scene target. For the current inputs its observation is `null` with `not_evaluated`/`not_available` and the exact blocker reason. `partial` can report coverage diagnostics but cannot masquerade as a complete association value; missing domain is never rewritten as `outside` and unknown is never filled with zero. The old `axis_distance_imbalance` remains historical/diagnostic, and the accepted paired-direction D remains unchanged.

The two requested visual outputs are:

1. **Position scene view:** real finite axes/cells, all whole-group Bodies, bay-share encodings, named local-position annotations and group-to-group displacement edges. It must not paint a scene scalar onto each group.
2. **Direction scene view:** the existing PCA/paired-direction deviation rendering, kept separate from position and without an arbitrary weighted merge.

### Future scalar gate

A numeric position value requires a source-defined structural reference (or an explicitly versioned derived reference), an independent finite room/placement domain, one frozen estimand/null model, finite/nonorthogonal/multimodal/cross-bay rules, endpoint semantics and dependence handling. The preferred future null is a joint rigid translation of the complete furniture collection that preserves Body shapes and every intergroup relation while holding the Grid/domain fixed. Its null rank must remain separate from any effect descriptor and must never be converted with `1-p`.

Acceptance fixtures must cover: one effective cell with two distant groups (non-identifiable, not low association), same-cell versus multi-cell layouts, multimodal shares, joint translation, rigid transform policy, holed/disconnected Bodies, unequal/skew cells, incomplete source/Body coverage, conflicting axes, non-identifying Grids and group-count changes. Cache hits must preserve raw relation and lineage; changes to source, Grid, plane, scope, members or recipe must invalidate it.

This freezes the engineering boundary and evidence-package shape. It does not claim that a universal architectural 0–1 furniture/Grid association metric exists.

## Final grill addendum — 2026-11-20

The last architecture, implementation and acceptance grill found one schema correction. A scene relation cannot retain only an unordered centroid distance: equal distances can represent different directions and different global layouts. Each canonical pair edge therefore retains both endpoints, a deterministic `delta_xy` in the analysis-plane frame, and the Euclidean distance. The existing `group_distance` Euclidean observation remains a reusable source reference for the distance measurement; the scene package adds the vector fact from the same authenticated group centroids. `path_distance` remains excluded.

The scene raw contract also separates structural description from placement opportunity. A structural-only run may publish `domain_binding={status: "absent"}` while declaring `estimand_scope="structural_descriptive"`; this records that the package relates furniture to the authenticated finite Grid without pretending to know the furniture-free room in which placement could have occurred. A future placement/opportunity estimator must require an authenticated independent finite domain, a frozen reference/null model and endpoint semantics before it may emit a numeric observation.

The final minimal package boundary is consequently:

- one `layout_scene` target and one scene relation channel;
- explicit sorted group/member scope, complete Body fingerprints, areas and centroid anchors;
- the existing group-level Grid channels as nested evidence, preserving all bay shares, local U/V readings, partial and unknown states;
- one internal canonical edge table containing `group_ids`, endpoint centroids, `delta_xy`, distance, source-channel references and measurement scope;
- source, Grid, axes, cells, plane, query, domain-binding and recipe lineage in the same raw object;
- no numeric position score in the first slice, and no conversion of pair rows into independent samples.

This addendum is the final design decision after the 2026-11-20 grill. It authorizes a separate scene package and two scene renderers as the next implementation slice; it does not authorize changes to the existing group-level Frame package or to the historical B/D outputs.
