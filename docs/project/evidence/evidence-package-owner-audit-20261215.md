# Evidence Package Owner Audit

Date: 2026-12-15  
Scope: Read-only review of implemented evidence-package semantics, shared package
contracts, field scope, reuse, repeated work, and existing library use. No code,
cache, saved evidence, or version history was changed.

## Owner conclusion

The shared evidence-package structure is established and most packages retain
their declared meanings. This does not establish that every current-owner path
works end to end. Several current paths have reproducible contract or semantic
defects, and some accepted results cover retained/offline evidence rather than
the current owner path.

Isovist is the one reviewed package that currently publishes a common
area-weighted observer field for both ground cells and furniture groups. Other
packages measure group-node, reference-conditioned, pairwise, or scene
relations. They should share the package envelope and provenance rules without
being described as one free-space field.

## What the implemented packages measure

| Package | Actual support and meaning | Acceptance boundary |
| --- | --- | --- |
| Free Space | Grid-cell Boolean eligibility and status from declared physical occupancy. `cell_center` and `free_component` are different sampling policies. | Does not establish walking clearance or exact free area. |
| Grid / Frame | Each admitted group measured against the same finite, authored frame; incomplete overlap limits the measured region. | Grid direction work is accepted for its recorded scope; final position remains paused. |
| Geometry Relation | Unordered original-group pairs; member boundary gap, contact and positive-area overlap are retained as pair evidence. | Pair example is accepted; group-level support or attribution is not established. |
| Trend Alignment | Per-group total-body and between-member covariance axes and clarity. | The current two-channel contract has focused evidence; current query handling has a defect below. |
| Distance | Original-group centroid Euclidean distance and optional free-space route distance with access offsets. | The accepted pair report does not prove continuous-space shortest paths or current path-input availability. |
| Axis Potential | Group-to-axis support and scene direction summaries, with optional separate distance modulation. | Pure-axis evidence is accepted for its recorded scope; current modulation has a broken member-binding handoff. |
| Hierarchy | Overlapping families of same-plane group axes and family support profiles. | Offline owner evidence exists; mixed query planes and some hierarchy audit fields are defective. |
| Local Trend | A discrete field at original group nodes, with group and wall reference streams and separate A/B readings. | G0–G4 evidence exists; latest algorithm native acceptance and user acceptance remain open. |
| Form + Scale | Group-pair category composition and matched substitute geometry/scale readings. | Static v7 evidence exists; the current-owner v7 namespace handoff is broken. |
| Scene Grid | Scene-level structure, group/grid relations, centroids and pair displacement records. | Raw relation is accepted for its recorded scope; optional position processors remain candidates. |
| Isovist | One observer-area field over known free-space samples, evaluated against ground-cell and original furniture-group targets. | Run04 has technical owner acceptance, not user visual or perceptual acceptance. |

The exact package boundaries and historical acceptance limits remain in the
[group evidence index](../group-evidence-design-index.md).

## Isovist single-field check

The ground and furniture outputs use the same observer locations, representative
areas, eye height, visibility rules, and area denominator. A ground target asks
what share of the observer area can see that target eye point. A furniture
target asks what share can see any accepted sampled part of the group's 3D
`Analysis` substitute; it does not weight the result by visible surface area.
The group footprint only locates the result on the plan.

The accepted `cell_center` discretization assigns each cell its confirmed
domain-intersection area when its center qualifies. This is an area-weighted
discrete estimate, not exact continuous free area. Occupied cells have zero
observer eligibility; uncertain sight relations remain intervals, and unknown
observer eligibility prevents a fabricated denominator.

An independent recomputation of the saved run04 relations matched all 613
ground/group outputs. It confirmed a 142.700886 m² shared denominator, 557
samples of 0.25 m², and 19 clipped edge cells. This verifies the saved
calculation, not its continuous-geometry error bound.

## Findings that block broad sign-off

1. **P1 — Current distance-modulation handoff rejects rebuilt trend sources.**
   The [current trend producer](../../features/group_trend_alignment_field.py#L129)
   writes `member_bindings_audit`; the
   [modulation validator](../../features/group_axis_potential_field.py#L179)
   reads `member_bindings`. A two-group current-owner probe with matching
   members fails binding validation. The retained-input success path does not
   cover this current path.
2. **P1 — Current Form + Scale v7 loses its qualified category namespace.**
   The [current scope identity](../../features/current_scope_entry.py#L63)
   carries `id/current_scope`, while the
   [v7 package entry](../../features/group_form_scale_evidence_package.py#L919)
   takes its category namespace earlier from `sha256/family_namespace`. With the
   current identity, qualified categories become unavailable. Existing v7 IFC
   evidence follows the retained path and therefore does not prove current-owner
   v7 works.
3. **P1 — Geometry and trend accept unsupported domain/height query labels.**
   The [geometry](../../features/group_geometry_relation_field.py#L59) and
   [trend](../../features/group_trend_alignment_field.py#L68) entry points check
   the analysis plane but do not apply the requested domain or height band. A
   probe using a nonexistent domain and a disjoint height band still publishes
   the unrestricted result as `computed/current`.
4. **P1 — Axis-potential and hierarchy inputs can mix query planes.**
   The [axis-potential package](../../features/group_axis_potential_field.py#L1121)
   and [hierarchy](../../features/group_field_hierarchy.py#L218) do not establish
   that all input queries use the same plane. Package-level probes supplied
   valid sources from two planes; outputs were still published as computed/fresh.
   The hierarchy code also copies parent IDs into a child-family field and
   reports complete profiles as incomplete. The saved topological family and
   support values are not thereby disproved.
5. **P1 — Isovist's reusable public template can ignore the freshness supplied
   for the current upstream dependency.** Its output callback reads the old
   [source-envelope freshness summary](../../features/isovist_evidence_package.py#L522).
   With a fresh retained source and an explicitly stale dependency passed to
   `EvidencePackage.evaluate`, the callback still emits computed values. The
   [normal Isovist facade](../../features/isovist_evidence_package.py#L672)
   correctly gates stale dependencies; the issue is limited to this template
   route.
6. **P2 — A length tolerance is compared with area and covariance quantities.**
   [Group overlap](../../features/group_self_description.py#L548) and
   [covariance direction](../../features/group_self_description.py#L443)
   decisions can change under scale changes because the compared quantities
   have different dimensions. The specified IFC's effect has not been measured.
7. **P2 — Generic saved readback drops the original channel status when a
   source is unavailable.** The
   [readback publisher](../../scripts/design/group_level/replay_evidence_package_readback.py#L195)
   omits original status even though the
   [shared reader](../../features/field_core.py#L1403) retains it. Distinct saved
   `computed` and `partial` channels can produce identical unavailable records,
   contrary to the [minimal-package standard](../../superpowers/specs/2026-10-30-evidence-package-minimal-standard.md#L196).
8. **P2 — Isovist saved reading rejects occupied and outside cell records.**
   The [numeric reader](../../features/isovist_cache.py#L131) requires observer
   pieces for a ground target. This does not affect the selected run04 free
   cells, but it prevents complete status readback for all grid addresses.

These are package-path findings, not evidence that every saved value is wrong.
The probes used in-memory package fixtures unless a saved run is explicitly
named above.

## Reuse, repeated work, and library use

The geometry-heavy packages already use established numerical libraries:

- Isovist batches ray candidates with NumPy and uses Shapely spatial indexing
  plus Trimesh triangle-plane/barycentric routines. Its custom intersection and
  coverage checks encode finite-segment, target identity, missing-geometry and
  conservative-occlusion rules. The prior library comparison is documented in
  research-note §33; no drop-in replacement was established for this contract.
- Distance uses NetworkX Dijkstra and Shapely `STRtree`/union operations. The
  route kernel explicitly batches by source and avoids a second Dijkstra.
- Form + Scale uses SciPy's `linear_sum_assignment` and linear programming.

The following are specific repeated-work patterns, with the first two affecting
multiple packages:

- **Whole-output identity and channel lookup repeat per reference.** For each
  selected Free Space cell,
  [Isovist dependency construction](../../features/isovist_evidence_package.py#L347)
  reads `upstream.output_identity`. The property
  [serializes and hashes the full output declaration](../../features/field_core.py#L747)
  each time. During resolution, the shared
  [channel reader](../../features/field_core.py#L1348) recalculates that identity
  and linearly scans all upstream outputs again. Run04 has 887 selected Isovist
  cell addresses and about 1,025 upstream cell outputs. The two identity paths
  therefore perform about 1,774 whole-output identity calculations, before
  counting the linear address searches. This is derived from the call path, not
  timed. Scene Grid, Grid processing, Axis ports, and Form + Scale also create
  many references by repeatedly reading an output identity. Calculate it once
  per immutable publication and build one `(target, channel)` index per batch.
- **Trend computes relationships it discards.** The
  [trend producer](../../features/group_trend_alignment_field.py#L73) calls
  `describe_group_relations()`, which builds both per-group covariance
  descriptors and all group-pair/member-pair relations. Trend publishes only
  the per-group descriptors. In the 37-group, 95-member IFC this also constructs
  666 group pairs and 4,386 cross-group member pairs. Geometry Relation needs
  those pair records; Trend does not. Splitting the per-group description from
  pair construction removes this work from Trend without changing its measure.
- **Current scope snapshots are repeated in every envelope.**
  [The default scope binding](../../features/current_scope_entry.py#L44)
  contains a full metric-scene serialization.
  [Envelope marking](../../features/current_scope_entry.py#L86) fingerprints
  that complete binding and copies it into every envelope. A scene with many
  per-group envelopes therefore serializes, hashes and retains the same large
  scene repeatedly. The existing `compact_scope=True` seam used by Local Trend
  shows a content-fingerprint approach, but broad adoption would need its
  identity/schema effects reviewed.
- **Distance and Axis cache hits fetch and decode the same receipt twice.**
  Their runners call `store.get(...validator=...)`, then call
  [`load_raw_port`](../../features/output_port_cache.py#L386), which calls
  `store.get` again. This repeats file reading, decoding and validation on a
  hit. Return or pass the first validated publication through the shared cache
  loader; keep the same byte and upstream-reference checks.
- **Local Trend validates a cache hit twice.** Its runner validates a hit
  [inside the hit branch](../../features/group_local_trend_evidence_package.py#L290)
  and then validates the same `raw` again after choosing the hit or cold result.
  The publication validator reconstructs the complete outputs and bindings.
  One validation can serve the warm path.
- **Scene Grid recomputes group union geometry.** It computes each group's
  union and centroid for scene anchors, then
  [`calculate_euclidean_pairs`](../../features/group_distance.py#L365)
  computes the same group geometry again. Pass the already computed geometry
  through the pair calculation.
- **Grid / Frame rebuilds invariant axis facts inside point integration.**
  [`_direction_values`](../../features/group_grid_alignment.py#L322) converts
  the same axis geometry and recalculates the same angle gaps for every sample
  point. Prepare those facts once per group/reference.
- **Free Space scans all occupancy shapes for every grid cell.**
  [`FreeSpaceField.evaluate`](../../features/free_space_field.py#L435) loops
  through all occupancy shapes and local unknown supports per query. A Shapely
  spatial index can prune candidates before the existing exact intersection
  and unknown checks. This is a code-level scaling concern; the saved evidence
  does not isolate its elapsed time.

The distance package also runs source searches in both observed and optimistic
graphs. In one historical run both graphs had 13,800 nodes, 51,293 edges, and
36 source searches. Reuse may be possible when the actual graph contents and
route rules match, but equal counts alone do not prove equivalence. Keep this
as a measured candidate, not a confirmed duplicate.

Cache evidence is mixed and should not be generalized:

- Isovist's run04 warm read skipped free-space calculation, Isovist field
  calculation and face preparation. Package-stage time fell from 910.313 s to
  397.506 s (56.3%) in those two runs. Warm processing still spent 212.678 s
  confirming the domain and 104.233 s reading/validating Free Space. The
  [comparison record](isovist-ifc-20261215.md#isovist-reuse-run04) is not a
  general speed factor.
- Local Trend run07 reported 1666.015 s cold, 1611.203 s warm and 1483.344 s
  without cache, over 431,262 integration panels. It preserves equal results
  but does not show a net runtime benefit for that run. These timings used the
  earlier wall policy, so they are not a performance receipt for the latest
  algorithm. See the [run07 record](group-local-trend-adaptation-implementation.md#run07-final-closeout)
  and [owner boundary](local-trend-owner-acceptance-20261208.md#L112).
- Form + Scale measured one cold run at 23.168 s and an identical warm hit at
  35.368 s with zero kernel calls; a later run shows the opposite. The same
  evidence reports 1.194 s for no-reuse numeric work, a narrower phase that
  should not be compared as end-to-end time. These single-run results do not
  establish a stable speedup or regression. See the
  [v7 run record](group-form-scale-implementation-v1.md#v7-algorithm-v3-real-replay-20261201).
- Distance's historical v4 run measured 165.226 s for its first kernel and
  480.299 s for the complete runner, including both kernels, validation and
  publication. The identical graph counts make search reuse worth checking,
  but do not prove route-rule equivalence. See the
  [v4 record](group-distance-ifc-v1.md#actual-execution-unchanged-inputs-and-complete-comparison).
- Free Space's historical retained-source publication took 30.188 s, including
  23.448 s for authenticated projection. This supports checking its
  per-cell/all-shapes scan, but does not measure the current IFC cold path.
  See the [publication record](free-space-evidence-package-2026-11-07.md#L82).

Current-owner, domain, IFC and dependency checks protect whether old evidence
still applies. They can remain necessary when they are separated from reusable
numerical work. The prior Isovist backend probe found Open3D promising in a
small timing test, but it also found endpoint and hit-semantics differences;
the research note records the
[finite-ray tests and limits](../isovist_3d_visibility_research_note_20261208.md#33.3-有限线段与目标面实验).
It does not justify a backend switch by itself. The clearest gains to pursue
first are repeated package identity calculation, unnecessary pair construction,
duplicate cache reads, and repeated geometry.

## Recommended review order

First repair the current-owner semantic handoffs and query/plane validation,
then the Isovist stale-dependency path and readback status preservation. Next
fix dimensional tolerances. For performance, first compute package identity
once and index batch channel reads, split Trend's group descriptors from pair
relations, and remove duplicate receipt reads and geometry work. Measure the
latest Local Trend algorithm before changing its cache policy.

No implementation or new benchmark was run as part of this audit.
