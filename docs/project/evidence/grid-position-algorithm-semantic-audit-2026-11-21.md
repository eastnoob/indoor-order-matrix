# Grid position algorithm: semantic prerequisite audit

Date: 2026-11-21 (Europe/Berlin). Decision: **individual positional-deviation
semantics NOT CLEARED; normalization-only revision ON HOLD**.

The user requested algorithm validation before changing the output function.
The production implementation and numerical certificates continue to support
the frozen balanced contextual-cost model. They do not establish that each
attributed value is an individually interpretable positional departure. A
strict-interior, all-distinct counterexample below blocks that acceptance.
No replacement estimator or normalization has been accepted for production.

**Repair follow-up:** a separately reviewed
[location-constraint increment design](grid-position-location-constraint-repair-design-2026-11-21.md)
now has mathematical and bounded-control support. It compares a linear optimum
with the same problem retaining the target's mass but relaxing its location.
It has not entered production or actual37 acceptance and changes the meaning
of zero; it does not retroactively validate v1 or resolve the output-only hold.

## Scope and frozen model

The existing pure solver compares indexed unit centroids with a self-fitted
fractional motif copied into every actual finite bay, including empty bays:

```text
J = sum(l_i**2) + r**2/N
c = r/N
e_i = l_i + c
published_v1_i = e_i/(1+e_i)
gamma = 1
```

The atlas, full original-group/Body bindings, raw provenance, package/cache
boundaries and independent direction D are not changed by this audit. This is
not an architectural-quality or physical-displacement metric. The earlier
[production acceptance](grid-centroid-recurrence-production-2026-11-21.md)
remains technical evidence for its stated formula and lineage, not semantic
acceptance for the user's intended per-group diagnostic.

## Reproduced strict-interior witness

Use three contiguous unit bays and eleven distinct centroids. All centroids
are strictly inside their bays, with no boundary crossing. Only the last
centroid moves; the bay inventory and other ten groups stay fixed:

```python
from features.grid_position_recurrence import solve_centroid_recurrence

origins = [[0.0, 0.0], [1.0, 0.0], [2.0, 0.0]]
fixed = [[0.01 + 0.002*(i % 5), 0.01 + 0.002*(i // 5)] for i in range(10)]
before = solve_centroid_recurrence(fixed + [[2.99, 0.11]], origins)
after = solve_centroid_recurrence(fixed + [[2.99, 0.31]], origins)
```

Both global L1 distance and bay-local L1 distance from the moving group to
**each** fixed group increase by 0.2. The scene objective increases, yet the
moving group's local cost, raw attribution and published discrepancy decrease:

| Quantity | Before | After |
| --- | ---: | ---: |
| Global objective `J` | 5.0014830827196635 | 5.169132407282129 |
| Moving-group local cost `l_i` | 0.7806128946958516 | 0.671732664784261 |
| Shared deficit `c` | 0.398256805498778 | 0.41661162944649416 |
| Moving-group raw `e_i` | 1.1788697001946296 | 1.088344294230755 |
| Published v1 | 0.5410464426070664 | 0.5211517551188313 |
| Fresh corrected gap | 2.6432189770275727e-12 | 2.163602630389505e-12 |
| Measured primal residual | 4.440892098500626e-16 | 2.220446049250313e-16 |
| Actual LP calls | 50 | 41 |

Both solves return `TARGET_REACHED`. All ten unchanged groups' raw attributions
increase. The moving-group raw decrease, about 0.0905254, exceeds 20,000 times
the summed conditional raw error estimate, 4.379419075083859e-06. This is not a
claim of interval-arithmetic certification; it retains the production solver's
binary64 qualifications. Root and two independent numerical reviewers obtained
the same values with the unchanged production solver.

This demonstrates contextual burden redistribution, not numerical failure.
Increasing all ten moving-to-fixed distances and J does not establish
architectural worsening; the 45 fixed-to-fixed distances stay unchanged.
Contextual dependence alone is not a defect. Nevertheless, this behavior
fails the conservative retention check for the intended individual-departure
interpretation: one cannot infer that the moving group fits the observed
placement pattern better from its lower number. That interpretation needs a
new justification or a revised attribution before acceptance. This is not a
general impossibility result for continuous per-group position measures.

## Why changing only the output function is insufficient

Every strictly increasing scalar conversion preserves `e_after < e_before`.
A nondecreasing conversion can flatten this to a tie but cannot restore the
opposite ordering. Therefore
changing v1's rational conversion to a fixed linear normalization cannot repair
this reversal. Removing the equal shared term `c` is insufficient too: `l_i`
itself decreases in the witness. Scene min/max stretching or rank colours would
also obscure the shared fixed ruler rather than validate the metric.

The earlier saved-scene diagnosis remains true: the raw span 0.2483210851 is
compressed to 0.0840777246 by v1's rational conversion. It explains part of the
weak colour contrast, but is not the whole issue.

The independent mathematical audit also proves the conservative exact-optimum
bound `0 <= e_i <= ((2+sqrt(3))/2)*gamma`. A fixed linear map against this bound
would avoid extra nonlinear compression, but is **on hold** because the semantic
prerequisite failed. The bound is not claimed sharp, architectural severity,
or calibration to D; approximate solutions must not be silently clipped.
The all-unmatched `e_i=gamma` is an anchor, not a universal upper bound.

## Evidence and verification

Scratch evidence is retained under
`.superpowers/sdd/grid-position-reference-contract-20261121/` in the isolated
`order_analyzer_grid_scene_position_20261121` workspace:

| Evidence | SHA-256 |
| --- | --- |
| Production `features/grid_position_recurrence.py` | `be4381411b97643d239d53f124ae0dd4bf70d85b9c096a19d0295cf39b6868e1` |
| Production `features/scene_grid_position_processing.py` | `0b7daaea2181fbd7e35537a1d01366236be82112f90aab8e12c55b0a03fdb74b` |
| `normalization-strict-interior-semantic-witness.py` | `b8071bc50a23f64e1bee44cb7b8d0cf288eae8f71d5d5fdc3547a98cbb1537a0` |
| Root `normalization-strict-interior-semantic-witness.json` | `cf33d9c0b3eb2b2a57a8d3a7f882b9d3fb9e84b9a29065bb6d7965834ad67fff` |
| Independent `normalization-algorithm-audit-interior-distinct-counterexample.json` | `e05eb0208aebf07881f28bdf2b53402e57604ec349383cacc783e9f19fd1c7d0` |
| Independent `normalization-algorithm-audit-report.md` | `86cd7d2ce20da1c3e657754b184040f6ee00587f22f00f32d51e315a153f9fa1` |

The root witness command exited 0 and recorded
`SEMANTIC_ORDERING_WITNESS_REPRODUCED`; its script deliberately refuses to
overwrite its receipt. The self-contained fixture above can be replayed without
editing the solver or replacing historical receipts. Fresh focused regression:

```powershell
pixi run --as-is --manifest-path pixi.toml python -B -m pytest -q test/test_grid_position_recurrence.py test/test_grid_position_atlas.py
```

Result: **105 passed**. Those tests verify the existing computational contract;
they do not assert the newly challenged individual-departure interpretation.

The earlier relayed witness initially omitted its bay count. The four-bay
version did not reproduce a reversal; that failed prediction and its results
remain preserved. Restoring the original three-bay inventory reproduced the
boundary witness, then the distinct strict-interior witness above removed the
boundary/coincident-point concerns. No optimizer discrepancy is inferred from
different bay inventories. Ordinary controls that increase correctly remain
valid; not every movement produces a reversal.

## Next gate and retained boundaries

Revisit the self-fitted reference and individual cost attribution together,
using explicit individual-sensitivity contrasts before choosing a replacement.
Do not redefine the user's intended output as whatever the current optimizer
allocates, or claim a normalization-only fix. No replacement design is frozen
by this audit. Keep accepted atlas/geometry, raw/PCA/IFC lineage, package
structure and independent D available for reuse.

This investigation changes maintained documentation only. It does not rerun
the 37-group production solve, change production source/config/exports,
regenerate images, alter old receipts, push or merge. Original harness exit 1
and separately accepted saved-only recovery remain unchanged. Existing
position images are retained technical artifacts, not newly accepted semantics.
