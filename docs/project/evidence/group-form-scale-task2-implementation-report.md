# Form + Scale Task 2 implementation report

Date: 2026-11-24. Scope: Task 2 only, ready for independent acceptance. This report does **not** claim real IFC acceptance, perceptual calibration, architectural quality validation, or Task 3 completion.

Workspace: `D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/form-scale-context-research-20261123`.

Task 1 accepted base supplied by root: commit `81b0c533`, change `wruvwttl`. Root remains the sole version writer. This task issued no jj/Git commands, created no subagents, read/extracted no actual IFC, changed no kernel/shared/adapter/model file, and installed no dependencies.

## Delivered interface and architectural meaning

- `form_scale_scene_inputs(scene, *, body_qualification) -> (groups, members)` in `features/group_form_scale_scene_input.py`.
- `build_group_form_scale_evidence_package()` and `run_group_form_scale_package(groups, members, *, up, recipe, parameter_sources, query, source_identity, cache_path=None, spatial_context=None, analysis_context=None, package_planes=None, pairs=None)` in `features/group_form_scale_evidence_package.py`.
- Package `group_form_scale`, function `describe_group_form_scale`, version `1`; observation semantics `group-form-scale-observations/v1`, outer shared schema `evidence-package-output/v1`.
- Original authored furniture groups remain the public targets. Native role `furniture_group` and historical arithmetic role `furniture` are accepted; other group roles are excluded. Members remain nested and are never reattributed.
- Exactly five channels: `group_description`, `composition_comparison`, `group_member_form_difference`, `member_form_scale_relations`, `spatial_context`.
- DF is a scalar or null. Its full-member mass/coverage/numerical diagnostics/transport explanation are in provenance. The member relation channel preserves the complete requested n×m table, canonical A/B orientation and B/A ratios.
- Repetition, variation and difference use the same descriptive output; there is no similarity threshold, class winner, support, membership, functional matching, quality score, or additional scale transport optimization.

## Source handoff

Each actual supplied member Body uses `provenance.body_qualification` with these explicit facts:

```text
geometry_refs: exact selected mesh IDs
representation_refs: actual selected mesh.source_representation_id values
representation_identifier: Body
complete: boolean
coordinate_space: world
transform_applied: true
frame: explicit nonempty common frame matching query.frame
source_refs: original member references
method: nonempty qualification/extraction method
version: nonempty method version
geometry_error: nonempty mapping, allowed to state status=unknown with a reason
```

The neutral adapter additionally checks selected mesh ownership against the original object's geometry refs. Missing objects/qualification/Body or failed representation qualification preserve an incomplete original member placeholder with a reason. Every original shared/missing member remains in its original groups, preventing denominator shrinkage. Original member `type_ref` is retained. Name and broad IFC class do not become variants. A non-null `variant_ref` requires explicit `variant_qualified=true`, the same `variant_ref`, and nonempty `variant_evidence`; the default is unknown. This nominal check runs independently of mesh availability. A meshless input without that evidence is rejected; a meshless input with positive nominal evidence can establish composition while its form/dimensions remain unavailable. The neutral adapter preserves these independently qualified nominal facts when Body qualification fails.

`scene.context.world_coordinate_system` is retained as its **actual mapping**, not interpreted as a frame ID. Native WCS currently supplies method facts; the runner must explicitly declare qualification.frame/query.frame rather than fabricate an identity from that mapping. Full scene context and original source object/transform facts remain in provenance. Neutral mesh vertices and their analysis units are passed unchanged. Source IFC millimetres and SourceObject.world_transform are not reapplied. Actual tessellation settings and error qualification remain distinct from scene context precision; unknown geometry error remains unknown.

The kernel and runner trust the caller's explicit completeness/Body/frame qualification; they cannot discover omitted source parts. Unknown consistent mesh units can support qualified dimensionless form while metric dimensions retain their own availability. The direct runner rejects conflicting qualifications for supplied meshes. Missing member mappings produce explicit incomplete placeholders.

Each per-group source envelope publishes `form_scale_input`: that original group/membership, its exact selected MemberBody mesh/type/variant/provenance facts, and common up/recipe/frame/plane/source identity/backend facts. Derived intrinsic channels cite only their true group input envelope(s), not sibling outputs. Unrelated group geometry and distance are absent from an A/B geometry identity. Publication scope and external context belong to the package parameters/dependencies. The whole raw cache changes with scope; A/B numerical values and geometry references remain identical when an unrelated group is added. No per-pair cache was added.

## Parameters, units and lifecycle

All **13** actual parameter values and their explicit source labels are required: the eight `FormScaleRecipe` fields plus `coordinate_context`, `body_qualification`, `scope`, `sampling_method`, `solver_methods`. Shared `ParameterSchema.capture_calculated` validates the complete source map; no implicit source label/default is inserted. All parameters are exposed and recompute-required. Calculated and effective values match. Body parameter context contains actual mesh/representation/unit/tessellation/placement/error facts; exact geometry vertices are bound by the source envelopes/model dependency rather than duplicated as parameter values.

The fixed mathematical implementation is disclosed rather than offered as fake method knobs: area-uniform Body sampling, finite yaw grid, SciPy exact finite point assignment, unregularized balanced HiGHS transport, and complete-Body horizontal rectangle dimensions. Runtime records actual NumPy/SciPy and **SciPy-bundled HiGHS** versions. In this locked environment these are NumPy 2.4.3, SciPy 1.17.1 and HiGHS 1.12.0; standalone highspy is not the invoked backend.

DF/cF advertise `[0,sqrt(2)]` and explicit endpoint meanings. Structured channels have their own semantic scale IDs and no fake common numeric range. A nested registry declares each named quantity's units/domain/direction. Ratios are finite positive B/A; metric zero stays a valid raw dimension and has an unavailable ratio. Individual unknown/ambiguous/invalid measurements do not erase other dimensions or full membership. A group description with known membership and unavailable geometry is partial; complete DF remains null when required form is missing.

The existing contract, freshness and raw receipt APIs own persistence. A cache hit requires current contract and exact immutable input envelopes and skips the kernel. Relevant source/recipe/scope/external-content changes invalidate reuse. Runner returns `raw_output`, `processed_output=None`, `contract`, `status`, `cache_key`, `cache_hit`, `cache_status`, `package_freshness`, `analysis_context`. This is intentionally raw-only v1; no new processor/cache framework was added.

## Distance support and limits

`spatial_context` accepts a tuple of existing typed `EvidencePackageDependency` records. No distance algorithm is called or copied by the new producer. This v1 authenticates the existing combined raw distance path only: package `group-walk-distance`, function `group_walk_distance`, version `group-walk-distance-output/2`, channels `euclidean_distance` and `path_distance`, original source channel `group_distance_observation`.

Authentication follows each actual distance output's `derived_from` to its actual source envelope, checks full revisioned source-identity fingerprint in cache identity and dependency provenance, checks original `group_ids` and exact original member identities, and requires the same full-Body frame/plane. Distance target IDs are source-specific, so they are **not** matched against this package's canonical pair ID. A fresh target name alone does not pass.

Actual source review: `scripts/design/group_level/run_group_distance_ifc.py:197` passes the original `declared_member_refs` into `GroupProjection.source_refs`. The new Body runner additionally retains member IDs, GlobalIds and STEP representation refs in its broad Body `source_refs`. Those are different provenance scopes. Membership is therefore checked against the complete original `AuthoredGroup.member_refs`, not against a union of every Body provenance reference. An alias is admitted only by an explicit member `provenance.source_object` whose `id` equals that original member ID and whose `source_id` registers the alias. Every distance reference must resolve uniquely to one original member, and the normalized list must retain every declared member exactly once. Unknown/extra identities, omitted members, duplicate aliases and ambiguous aliases are rejected. Geometry representation references do not become member aliases merely because they occur in Body `source_refs`. Binding audit records the original/normalized member lists and method. This is an exact identity mapping, not a relaxed subset check.

Fresh, verified channels are consumed through typed external lineage and keep their own readings/scales/statuses. Absent, stale, unavailable or unbound channels carry no usable distance value and no consumed external lineage, while compact references/history/reasons remain audit-only. Intrinsic channels are independent of this gate. Independent semantic distance ports that lose document revision in project/id-only registration are intentionally unsupported for current numeric consumption here; they remain unavailable audit references. This task did not modify their source registration or shared readback. No radius, neighborhood weighting or proximity normalization is inferred.

## Verification actually run

Working directory for each command was the workspace above; environment was project Pixi/Python 3.12.13.

1. RED: `pixi run pytest test/test_group_form_scale_evidence_package.py -q` failed at collection because the package module did not exist. This established the new publication seam was absent before implementation.
2. Intermediate GREEN: 16 publication/adapter controls passed, then actual distance-producer controls and source invalidation/missing-count controls were added.
3. Initial candidate: `pixi run pytest test/test_group_form_scale.py test/test_group_form_scale_evidence_package.py -q` → 63 passed in 3.14s.
4. Independent acceptance found a nominal-qualification blocker and a real distance/member-provenance mismatch. New tests first reproduced both failures: **2 failed, 29 passed**. The repair moved variant qualification outside the meshes branch, preserved independent nominal facts in the adapter, and replaced broad provenance-reference equality with exact original member identity/explicit alias mapping.
5. Final repaired candidate: `pixi run pytest test/test_group_form_scale.py test/test_group_form_scale_evidence_package.py -q` → **75 passed in 3.67s** (39 accepted kernel controls + 36 Task 2 controls).
6. SHA256 of accepted Task 1 files checked unchanged using `Get-FileHash`.

The 36 controls cover exact channels/public target kinds/scalar DF/full rows/canonical ratios; per-quantity finite JSON; preserved missing/shared members/counts; explicit 13-parameter provenance; full-Body query/frame/plane guards; Body/world/metre handoff without source-mm replay; no Name-derived variant; rejection of unqualified representations; absent/fresh/stale/unavailable distance, wrong source revision/member refs; cache warm-hit skip, recipe/source invalidation; unrelated-scope numerical/source isolation; meshless nominal evidence rejection/retention; real-style member+GlobalId+STEP Body provenance; and exact, missing, extra, duplicated, ambiguous and geometry-only member identity controls. Distance tests use the **actual existing producer** on tiny arithmetic polygons and do not claim a real furniture layout.

Visual evidence omitted for this task: metadata/cache/serialization/finite-state claims have direct executable controls. Actual IFC Body/source/sample placement and architectural/perceptual applicability require Task 3 and later calibration. No actual IFC test was run by this task.

## Frozen candidate files

| Path | SHA256 |
| --- | --- |
| `features/group_form_scale_scene_input.py` | `18e12f2603806bd1b798f916a0cc8a59cc1e57d2237e8eb20a2e2d39563d999c` |
| `features/group_form_scale_evidence_package.py` | `a49a564f7539dcb39d29ba1ca1807b7233811a5760a92bbd257022fcfe577164` |
| `test/test_group_form_scale_evidence_package.py` | `356358c87043f808b076750cd4ab4a964301e7501003f289fcfd2d15a94f8667` |

Accepted files unchanged: `features/group_form_scale.py` = `7708cdf30e1cd5d8c06cb8ccc336f2437a0c817856ce3e53887dcd2b5b6f239e`; `test/test_group_form_scale.py` = `44c118626caf20ed119068dc976c3966cc628ca9e190a8bcc2978d6e5387193a`.

- [x] Task 2 RED → implementation → GREEN, owned report and candidate hashes.
- [ ] Independent spec/quality acceptance by a different verifier.
- [ ] Root selected-path jj acceptance checkpoint.
- [ ] Task 3 designated IFC smoke/view/replay and exact-scope acceptance.

Implementation freezes at these candidate bytes. Root owns subsequent acceptance/status/history updates; this report does not mark the wider `.6c` complete.
