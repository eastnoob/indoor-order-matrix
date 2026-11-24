# Form + Scale Task 1 implementation report

Date: 2026-11-24. Scope: implementation-plan Task 1 numerical kernel only.
Independent specification/quality acceptance remains owned by the root reviewer.
No furniture, IFC or architectural-validity acceptance is claimed.

## Owned files and frozen hashes

- `features/group_form_scale.py` SHA256
  `7708cdf30e1cd5d8c06cb8ccc336f2437a0c817856ce3e53887dcd2b5b6f239e`.
- `test/test_group_form_scale.py` SHA256
  `44c118626caf20ed119068dc976c3966cc628ca9e190a8bcc2978d6e5387193a`.
- This report is the only other task-owned write. Its hash is delivered separately
  because embedding its own hash would change it.

All command execution used the explicit working directory
`D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/form-scale-context-research-20261123`.
No jj/history operation, dependency installation, IFC read/extraction/write,
Blender operation, main-workspace edit or outside-owned-file edit was performed.

## Actual execution evidence

1. Before the kernel existed:
   `pixi run pytest test/test_group_form_scale.py -q` → exit **1**,
   collection error `ModuleNotFoundError: No module named 'features.group_form_scale'`;
   `1 error in 0.65s`. This is the initial RED run.
2. First kernel implementation, same command → exit **0**, `28 passed in 5.03s`.
3. Nonzero arithmetic, real solver-budget and missing-part controls, same command
   → exit **0**, `37 passed in 1.33s`.
4. Final count-mismatch/missing-source and nominal-no-shortcut controls, same command
   → exit **0**, **`39 passed in 1.11s`**. This is the final GREEN for the frozen hashes.
5. `pixi run python -c "import sys,numpy,scipy; from scipy.optimize._highspy import _core; print(sys.executable); print(sys.version); print('numpy',numpy.__version__); print('scipy',scipy.__version__); print('highs',_core.HIGHS_VERSION_MAJOR,_core.HIGHS_VERSION_MINOR,_core.HIGHS_VERSION_PATCH)"`
   → exit **0**. Interpreter is this workspace's
   `.pixi/envs/default/python.exe`; Python **3.12.13**, NumPy **2.4.3**,
   SciPy **1.17.1**, **SciPy-bundled HiGHS 1.12.0**.
   The separately installed `highspy` is not the solver called by this module.
6. SHA256 readback:
   `Get-FileHash features/group_form_scale.py,test/test_group_form_scale.py -Algorithm SHA256 | Format-List`
   → exit **0**, hashes above.
7. An AST check of both owned Python files using Pixi Python found
   `functions_missing_docstrings []` → exit **0**.

No full-suite or actual IFC numerical run was executed. Tests use explicit
triangular mathematical controls and a seeded arithmetic cost matrix; these are
formula/serialization checks, not substitute furniture data or reality evidence.

## Exact consumer interface

`FormScaleRecipe(sample_count, yaw_steps, sampling_seed,
point_validation_tolerance, transport_tolerance, transport_max_iterations,
rectangle_area_relative_tolerance, dimension_tolerance_m)` is a frozen dataclass.
All eight fields are required. K is integer >=2; M >=1; seed is integer >=0;
max iterations is integer >=1. Booleans do not qualify as integer controls.
Tolerances are finite nonnegative numbers, with **transport_tolerance >=1e-10**
because that is the actual HiGHS feasibility lower bound. Unsupported smaller
requests are rejected rather than silently replaced with backend defaults.

`MemberBody(member_id, meshes, type_ref, variant_ref, source_refs, complete,
provenance)` is frozen; mesh/source sequences are copied to tuples and metadata
is recursively frozen after finite-JSON validation. `meshes` contains existing
`MeshGeometry3D` records, not adapter/plugin objects. `type_ref`/`variant_ref`
are nullable caller-qualified nominal references; they never justify a geometric
zero or a ratio of one. The source handoff owns Body completeness/part selection,
common-frame qualification and the interpretation of those nominal references.

`calculate_group_form_scale(groups, members, *, up, recipe, pairs=None) -> dict`:

- `groups`: dictionary by original AuthoredGroup ID. Each description contains
  `group_id`, `member_ids` (sorted), `member_count`, `source_refs`, `provenance`,
  `members` (ordered list) and `type_counts`.
- Each member description contains `member_id`, `type_ref`, `variant_ref`,
  `source_refs`, `complete`, `provenance`, `route`, **`H`, `L`, `W`, `s`**,
  `rectangle`, `sampling`; supplied members also have `mesh_ids`.
  Every H/L/W/s is `{value,status,reason,scale_id,source_refs}`.
  Missing Body placeholders retain the original member ID as a source address.
- `pairs`: dictionary by canonical ID
  `json.dumps(sorted((a,b)),ensure_ascii=False,separators=(",",":"))`.
  Each record contains **`group_a`, `group_b`, `composition`, `form`, `relations`**.
- `composition`: `conclusion` (`same/different/unknown`), `count_a`, `count_b`,
  `type_counts_a`, `type_counts_b`, `route`, `reason`, `geometric_shortcut=False`.
  Counts preserve unknown entries. Known unequal original counts establish
  `different`; equal counts require all type/effective-variant references before
  the full nominal multiset can establish `same`/`different`.
- `form`: `value/status/reason/scale_id/source_refs`, `route`,
  `mass_a/mass_b`, `member_ids_a/member_ids_b`, `coverage`, `diagnostics`,
  `transport_plan` (matrix or null). Coverage keys are `requested_member_pairs`
  and `computed_member_pairs`. Missing required cF never changes the denominator.
- `relations`: complete original-member Cartesian product ordered by stable IDs.
  Each row contains `group_a/group_b/member_a/member_b`,
  `source_refs_a/source_refs_b`, **`cF`, `H_A/L_A/W_A`, `H_B/L_B/W_B`,
  `rH/rL/rW`**. Every named numerical entry is an independent quantity object.
  cF additionally has `route` and successful computation diagnostics. Ratios are
  always B/A. Shape transport never filters this table.
- `recipe`: actual recipe fields from `dataclasses.asdict`.
- `diagnostics`: algorithm/dimension/sampler IDs, NumPy/SciPy/actual HiGHS
  versions, normalized `up`, `input_up`, `pair_selection`, `requested_pairs`.
  Up must already be unit within 1e-12; accepted floating-length roundoff is
  removed before Rodrigues rotation, and both forms are recorded.

`sample_body_surface(body, *, recipe) -> dict` is an additional public read-only
inspection helper. It does not require up because sampling normalization is
intrinsic. Successful sampling contains finite-list `points`, `normalized_points`,
`centroid`, `rms`, `coordinate_units`, `sample_count`, `surface_area`,
`normalization_residual`, `normalization_valid`, `fingerprint`, `sampler`,
`numpy_version`, `seed`, `status/reason`. The same dictionary is available in
each member's `sampling`. It is suitable for the later actual source/sample view;
it does not measure H/L/W from points. All returned data pass strict finite JSON.

## Algorithms, status and control coverage

- Triangle selection uses actual area probabilities and square-root barycentric
  uniform sampling from a seeded NumPy generator. Open positive-area surfaces
  work. Missing triangulation of any required part and nonpositive triangle area
  make form invalid; no bad part is silently discarded. Full vertex dimensions
  can remain independently available when surface sampling fails.
- Complete Body vertices supply H along explicit up and the projected convex
  hull. All hull-edge minimum-area boxes are enumerated with the required
  relative-area tolerance. Joint `(L,W)` alternatives and axes are retained.
  Each side is computed only when its candidate range fits the declared metre
  resolution; otherwise that side and its dependent ratio are ambiguous. Square
  axis ties preserve computed side lengths. Degenerate line/point projections
  have declared zero-range behavior. Dimension calculations never use K/seed.
- Sample centering/RMS normalization is uniform-scale normalization only. The
  required point tolerance actually validates zero-mean/unit-RMS residuals and
  feasible assignment objective bounds. Zero tolerance can therefore reject
  normal floating residuals, as tested. It is not a hidden solver iteration budget.
- Every yaw-grid point uses proper Rodrigues rotation and
  `linear_sum_assignment` on **Euclidean**, not squared, distances. Objective
  is divided by K. Its completion rule is the backend's fixed finite complete
  assignment at each of M steps. Permutations, finite objectives, feasible-bound
  checks and theoretical range are validated. Identical representation self-zero,
  replay, uniform scaling and grid-aligned yaw are covered.
- Member cF is cached only within the request using stable canonical member
  identities. Reverse rows share the scalar and invert point assignment/yaw;
  no independent reverse sampling/solve is used. All pairs use the same up/recipe.
- Group DF uses `linprog(method="highs")`, balanced 1/n and 1/m masses,
  nonnegative bounds and unregularized linear objective. The actual required
  iteration budget is passed as `maxiter`; primal/dual feasibility and IPM
  optimality tolerances are explicitly passed. Diagnostics record real backend
  options/version/status/message/iterations and independent marginal, objective,
  dual-feasibility and primal-dual-gap residuals. A real 12×13 LP with maxiter=1
  stops with status 1 and null DF; the larger declared budget completes it.
- Every required cF must be available for complete DF. Empty groups have invalid
  DF. Missing/invalid form retains all original rows, masses and usable dimensions.
  T is one optimal plan with `uniqueness=not_assessed`. No partial-mass substitute,
  fabricated zero, scalar clipping, threshold, DS|F or second scale LP exists.
- cF/DF retain the declared [0,sqrt(2)] identity. The fixed-point yaw-grid error
  bound `2*sin(pi/(2*M))` is recorded separately from unknown sampling,
  tessellation and solver error. These uncertainties are not falsely bounded by
  the yaw formula.
- Known mesh units are converted once, with native metre meshes unchanged.
  Placements/transforms are never applied by the kernel. Single unknown units
  permit dimensionless shape but do not manufacture metre dimensions or ratios.
  Unrelated groups or pair-selection changes do not alter intrinsic pair readings.

## Limits and remaining ownership

This task implements the numerical kernel only. Source Body/variant qualification,
coordinate/geometry error provenance, parameter sources, source-envelope lineage,
package publication, existing raw cache/freshness, optional existing distance
readback and actual IFC/view acceptance belong to subsequent tasks. There is no
new dependency, registry, cache framework, model export, Grid or arrangement work.

Nominal references must be qualified by the caller: a Name or broad IFC/class
label must not be passed as a reliable model/effective-variant identity. Numeric
computation is never skipped on nominal equality, including inconsistent supplied
nominal metadata. This report does not claim an IFC classifier was implemented.

The actual HiGHS version is read from SciPy's bundled `_highspy._core` constants;
this deliberately uses the project's pinned SciPy 1.17.1 backend and should be
reviewed if that dependency changes. Finite samples are tessellation/order/seed
dependent; grid yaw is approximate between grid angles. Same physical shapes
independently represented/sampled are not guaranteed exact zero. All arithmetic
controls are implementation evidence only, with independent review still pending.

**Task 1 implementation frozen:** parent/root may now review these exact bytes;
the implementer will not mutate them further unless the root supplies a finding.
