# Statistical review: SPACE-wide furniture-group / actual-bay association

Date: 2026-11-20

Scope: one complete, finite authored Grid and one analysis plane. The unit remains the whole furniture group. This note proposes a bounded **descriptive fit** for the complete scene; it is not a test of design intent, causal use of the Grid, or universal spatial independence.

## Recommendation

Use a **fixed-coupling, anchored Gromov-Wasserstein-style distortion** over one scene-level dissimilarity matrix. This is the fixed-coupling GW loss, not an unconstrained optimal transport assignment. The group-to-cell correspondence is fixed by each whole group’s observed finite-cell overlap shares; no transport coupling is optimized, so the method cannot silently relabel groups to manufacture a match. The same single distortion contains:

- group-to-reference distances, which retain each group’s registration to the authored Grid frame; and
- group-to-group distances, which retain the intergroup layout.

No separate own-location and intergroup scores are added. They are entries of one distance matrix and are normalized once. The approved direction `D` and original PCA source remain separate; this position descriptor consumes Body/`bay_overlap` geometry only and does not recompute or mix directional evidence.

### Inputs and identifiability gate

For groups `g=1..N` and admitted finite Grid cells `j=1..M`:

- `G_g` is the complete original Body union, including holes and disconnected pieces.
- `w_gj = area(G_g ∩ C_j) / area(G_g)`. A group is admitted only when the finite-cell union covers its complete Body and `sum_j w_gj = 1`; outside/unknown remainder makes the result `null`, never zero.
- `q_j` is a deterministic point attached to the authored cell (the cell centroid is the minimum implementation; a source-defined cell reference is preferable). Irregular and nonuniform cells use their actual coordinates.
- `p_g` is the Body-union centroid only for the observed group location. It is not used to replace the Body for coverage or to assign a group to one cell.
- `o` is a deterministic Grid-frame origin, preferably the area-weighted centroid of the admitted cell reference points. It is a comparison frame, not an invented room boundary.

Return `null` when the Grid/cell reference is not authenticated, any Body coverage is incomplete or unknown, a required coordinate is nonfinite, `N < 2` (no intergroup layout is identifiable), or the normalizing diameter below is zero. A numeric value with `N=1` would be location-only and violates this SPACE-wide contract.

### Metric construction

To avoid hard assignment of a straddling group to one bay, let each group’s Grid representation be the finite discrete measure

`Q_g = sum_j w_gj delta(q_j)`.

The observed group is the point measure `P_g = delta(p_g)`. For finite weighted measures define the standard half-energy distance

```text
E(P,Q) = E[||X-Y||] - 1/2 E[||X-X'||] - 1/2 E[||Y-Y'||].
```

For point masses, `E(delta(x), delta(y)) = ||x-y||`; for multimodal `Q_g`, the self-dispersion terms keep the measure intact instead of replacing it by a hard winner or one harmonic phase.

Construct two `(N+1) x (N+1)` distance matrices. Index `0` is the single Grid-frame anchor and indices `1..N` are whole groups:

```text
D_F[0,g] = ||p_g - o||
D_F[g,h] = ||p_g - p_h||

D_B[0,g] = sum_j w_gj ||q_j - o||
D_B[g,h] = E(Q_g, Q_h)
D_F[0,0] = D_B[0,0] = 0.
```

`D_F` describes the observed scene; `D_B` describes the same group identities after replacing each group by its observed Grid-cell overlap measure. Thus a rigid furniture translation against a fixed Grid leaves `D_F[g,h]` unchanged but changes the anchor row. Repeated or multimodal group/cell patterns remain in the pairwise energy distances. A group that regularly straddles bays stays one group with a soft measure; it is never split into votes.

The single fixed-coupling GW distortion uses equal mass for the `N` group nodes and the one anchor (`m_a = 1/(N+1)`):

```text
Delta = sqrt( sum_{a,b=0..N} m_a m_b (D_F[a,b] - D_B[a,b])^2 )
L = max(max(D_F), max(D_B))
position = 1 - Delta/L
```

When the gate passes, `0 <= position <= 1` because every matrix entry lies in `[0,L]`; `position=1` means exact agreement of the anchored whole-scene metric under the declared coupling, while `position=0` is the maximal bounded distortion under this normalization. The value is a fit descriptor. It must not be reversed to a quality score or interpreted as evidence that designers used the Grid.

This is a **single standard fixed-coupling GW loss**, with energy distance supplying the finite-measure dissimilarity for soft cell shares. The anchor row is a declared registration cost; the matrices need not be treated as certified room metrics. Equal node masses are part of the predeclared metric, not a second score or a fitted weight. No `N^2` edge votes or independent-group p-values are produced; the matrix is one scene-level object.

### Genuine blockers before any production freeze

The formula is implementable as a research probe, but the current Grid package cannot publish it yet:

- Raw finite cells currently carry geometry, area, and boundary-axis facts, but no authenticated `q_j` reference point. A polygon centroid is a new derived convention and may lie outside a concave cell. A source-defined cell reference or a different cell-only dissimilarity is required.
- `D_B[g,h] = E(Q_g,Q_h)` is zero for groups represented by the same single cell. That encodes the extra estimand “same-cell groups are coincident” and can penalize a legitimate within-bay arrangement. It must be accepted explicitly or replaced by a relation that retains within-cell group displacement.
- `L=max(D_F,D_B)` gives a bounded scene-local fit. It does not make `0` mean independence and is not cross-scene comparable; the endpoints remain metric endpoints only.
- Equal mass for one anchor and `N` groups means the registration row is diluted as `N` grows. Any change to that mass would create an explicit model parameter and must be predeclared, not tuned from the scene.
- `N>=2` is only a structural gate. If every group occupies one indistinguishable cell, the Grid has no scene-level identifying variation; the result should be `null` with a `grid_nonidentifying_for_scene` reason rather than a low or high score.

Until these gates are resolved, the production recommendation is to retain raw group/cell shares and the complete scene relation record, and return `position=null` with the blocker reason. The bounded formula remains a candidate for a future source-defined cell-reference contract.
## Scope and limits

The result is valid only for a finite, source-authenticated Grid comparison. It does not invent a room/wall domain from the Grid outer hull and does not use furniture-containing free space as a null. If an independent admissible placement domain and finite translation family are later authenticated, a random-shift analysis can be added as a **null diagnostic**: jointly translate all groups, preserve Body shapes and intergroup relations, and compare the observed fit with that finite family. The random-shift rank is not the position scalar and should not be converted with `1-p`.

The score cannot distinguish intentional Grid use from accidental agreement of a self-regular furniture pattern. That is an identification limit, not a reason to claim independence. It also cannot estimate a population effect from one scene. A scene-level descriptive fit is the narrow claim supported here.

## Adversarial probes (temporary Pixi/NumPy, no production edits)

A compact in-memory probe used the exact formula above with an irregular five-cell reference and four groups. It checked:

| Probe | Expected behavior | Observed |
|---|---|---|
| Joint group permutation | Labels are not independent observations; permuting complete group rows leaves the scene metric unchanged | unchanged (`0.8641414092`) |
| Rigid translation `+0.8` in x | Pair rhythm is preserved while Grid registration changes through the anchor row | fit decreased (`0.8621856703`) |
| Larger rigid translation `+2.0` in x | Further registration displacement lowers the fit in this example | fit decreased (`0.8441329770`) |
| One group with two nonzero cell shares | The group remains one soft measure; no hard `p_max` assignment or discontinuity is introduced | finite value; no split group record |
| One-group scene | No intergroup layout exists | production gate returns `null` (probe value is intentionally not published) |

These numbers are behavior probes, not calibration, significance, or error bounds. The probe also exposed a limit: replacing each `Q_g` by a single barycentric cell is not equivalent for multimodal support and can inflate fit. The production representation must retain every nonzero `w_gj` in `Q_g`.

A second limit remains: `D_F[g,h]` uses observed Body centroids while `D_B[g,h]` uses cell-share measures. If within-cell placement is not part of the intended association, the source-defined cell reference must be used consistently; otherwise the result partly measures centering. This contract must be resolved before implementation.

## Rejected alternatives

### 1. Circular phase / `circvar` / one harmonic

SciPy's circular variance is `1 - |mean(exp(i*theta))|`; pycircstat exposes the same resultant-vector family. These are standard and bounded, but they are first-order phase concentration statistics. Two or more equally weighted modes can cancel to a low resultant even when the repeated layout is strongly structured. The modulus is also unchanged by a global phase translation, so it cannot detect a rhythm-preserving registration change. They have no natural representation for irregular finite cells, Body holes, or intergroup distances. They may remain a diagnostic for one declared axis family, never the SPACE-wide position scalar.

### 2. `group_id x cell_id` MI/AMI

Mutual information is degenerate when each group occupies one or a few cells: the group identifier nearly labels the cell observation, and a one-scene table has no independent replicate units. It discards cell geometry, finite-axis distances, holes, and pairwise layout; adjusted MI's chance correction is a clustering-label model, not a building-bay registration model. It also forces a hard assignment or an arbitrary expansion of area shares into pseudo-observations. It cannot be the position scalar.

## Library reuse and blockers

- **POT (Python Optimal Transport, MIT license)** contains GW distance/loss implementations and distance helpers. Its documented solver minimizes over a transport coupling `T`; that is unsuitable here because the observed group-to-cell overlap shares are the required coupling. Its fused variant also exposes an explicit trade-off `alpha`, which this design intentionally avoids. Reuse is limited to its tested loss/distance patterns or a fixed-coupling call path; a tiny local adapter may be needed.
- **spatstat.random `R/rshift.R` (GPL-2-or-later)** is useful only for a later jointly translated finite-pattern null. Its `torus` mode assumes a rectangular observation window, and `erode`/`none` require an authenticated window; the current Grid has no such independent room/wall domain. It cannot be reused as the current scalar.
- **SciPy `circvar` (BSD-3-Clause) and pycircstat (`descriptive.py`)** are valid circular diagnostics, with the multimodal and registration limits above. No new dependency is justified for the proposed formula; NumPy/Shapely are already available.

Primary references:

- SciPy circular variance: https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.circvar.html
- SciPy license: https://github.com/scipy/scipy/blob/main/LICENSE.txt
- pycircstat descriptive source: https://github.com/circstat/pycircstat/blob/master/pycircstat/descriptive.py
- pycircstat license: https://github.com/circstat/pycircstat/blob/master/LICENSE
- POT source: https://github.com/PythonOT/POT
- POT license: https://github.com/PythonOT/POT/blob/master/LICENSE
- spatstat random shifts: https://github.com/spatstat/spatstat.random/blob/master/R/rshift.R
- spatstat.random package metadata/license: https://github.com/spatstat/spatstat.random/blob/master/DESCRIPTION
- Random-shift boundary review: https://doi.org/10.1016/j.spasta.2020.100430

## Decision

The anchored fixed-coupling GW descriptor is the smallest concrete research candidate that jointly represents own Grid registration and intergroup layout without independent-group assumptions, hard bay assignment, a second main score, or phase cancellation. It must not be frozen as a production scalar until the blockers above are resolved and the four probes are reproduced with actual Body intersections. Under the current package, publish `position=null` with the blocker reason and retain the raw cell shares.










