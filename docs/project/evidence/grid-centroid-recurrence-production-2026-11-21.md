# Grid centroid recurrence: production acceptance record

Date: 2026-11-21. Workspace: `order_analyzer_grid_scene_position_20261121`.
Status: **numerical prerequisite, pure solver and corrected processor/lifecycle
independently accepted; runner repair and actual delivery remain pending**.
This is an additive continuation of the [reference contract](grid-position-reference-contract-2026-11-21.json)
and [accepted pure atlas](grid-position-atlas-acceptance-2026-11-21.md).
Earlier numerical failures and their receipts remain unchanged.

## Meaning and output boundary

One indexed unit centroid per original furniture group is compared with one
fractional motif measure copied into every actual finite bay, including empty
bays. The atlas supplies the ordinal-bay-fraction L1 ruler; closed boundaries
retain copy multiplicity. The frozen objective is
`J=sum(l_i**2)+r**2/N`; per-group raw attribution is `e_i=l_i+r/N`.
Only processing converts it to `e_i/(1+e_i)` on the declared dimensionless
`grid-centroid-recurrence-discrepancy/1` scale, range `[0,1]`.
The channel is `centroid_recurrence_discrepancy`.

Lower means less attributed discrepancy from a fitted repeated-centroid family.
Zero does not require proximity to a structural axis or the centre of a bay.
One is an asymptotic ceiling. This is contextual, self-fitted centroid recurrence,
not architectural quality, design intent, physical displacement, confidence,
full-Body conformity or a calibrated numerical equivalent of direction D.
Complete Bodies, members and raw/PCA/Grid lineage remain available unchanged.
Each group derives from the actual top-level `layout_scene/scene_grid_relation`
raw output; there is no fictitious nested raw target or extra scalar component.

## Independently executed numerical prerequisite

The accepted implementation method reuses public persistent HiGHS 1.16.0 for
the unchanged LP oracle and a compact Wolfe correction for the balanced cost
profile. Only submitted objective units are multiplied by exact `2**20`;
actual public objectives and row duals are restored once before full corrected
bound scans in original units. No model, tolerance, dictionary or gate changed.

The candidate completed once: 18/18 tiny controls; fresh actual37 solve
`TARGET_REACHED`, 134 LP calls, corrected gap `1.3791634501103545e-11`,
measured primal residual `8.881784197001252e-16`, retained/transient support
27/28 and terminal inclusive real duration 166.4296789 seconds. The receipt's
earlier elapsed sample precedes its final serialized write.

Independent actual execution: **SPEC PASS / QUALITY PASS**.

| Check | Actual LP calls | Fresh independent cold gap | Measured primal residual | Parent through durable receipt |
|---|---:|---:|---:|---:|
| Original 37-group order | 134 persistent + 1 cold | 1.3795187214782345e-11 | 8.881784197001252e-16 | 195.3933518 s |
| Reversed rows, original IDs restored | 134 persistent + 1 cold | 1.375610736431554e-11 | 2.220446049250313e-16 | 191.1565254 s |

Both pass the unchanged per-solve 600-second/1000-actual-LP, gap `1e-10`,
primal `1e-9` and support gates. Full independent matrix/flow/profile/dual
reconstruction, exact unrounded dictionary, actual cold final certificates,
13 handoff-corruption controls and source exit authentication pass.
Original/reversed maximum raw difference is `3.894662370385049e-13`, below
the summed conditional error allowance `1.0497862776963301e-05`.
The independent tiny suite adds 101 persistent + 18 cold + 2 smoke LP calls;
its largest independent fresh gap is `4.966027589148325e-13`.

Scratch prefix: `.superpowers/sdd/grid-position-reference-contract-20261121/`.
Root rehashed these final bytes before releasing production writes:

| Artifact | SHA-256 |
|---|---|
| `objective-scaled-cost-profile-probe.json` | `9ed61412fe11f8d6ace74114fc7c6b87ab8074109a7fa1a75c8b9df801e4063d` |
| `objective-scaled-cost-profile-probe.md` | `1140a1833664b323591fe10558a5a1134d37529cf41ba8009072f846a28d682d` |
| `objective-scaled-exact-input-handoff.json` | `40d89356b9689035088e2017dce3dffb26726d1b63b4ac4fa10f1fa3755db8ef` |
| `objective-scaled-independent-verification.py` | `00f08f5dbaf6bbf57c15b156afde962d848ca9fe8f2c0c452e4d85c4ce45638f` |
| `objective-scaled-independent-verification.json` | `b61aa93e73071f1517d96c5f292383abc82ef2c3e2080e34928687ae0e9446d0` |
| `objective-scaled-independent-verification.md` | `4a2b0b73b63c84615aec47d62df7d642616dd05d8adc0dac74dd866b1411130d` |

These are measured binary64 results with explicit floating-feasibility and
arithmetic guards, not interval-arithmetic certificates. Mathematical uniqueness
is for the cost profile; a reference measure or flow need not be unique.

## Production reach and remaining acceptance

The pure production solver has now independently passed **SPEC PASS / QUALITY
PASS**, with unchanged source SHA-256
`be4381411b97643d239d53f124ae0dd4bf70d85b9c096a19d0295cf39b6868e1`
and test SHA-256
`d6380ec9ec93deb40e776a33c0d7e1c3d20c98fced62aea55ef9800f96ee9c7d`.
Fresh reviewer execution of solver plus existing atlas tests passed **105 tests
in 1.62 seconds**. A separate independent probe passed **65 named checks**:
three scalar-loop original matrix/dictionary reconstructions, separate dense
constrained QP profiles, three cold SciPy final LPs, public nonzero objective/dual
restoration, exact near-atom/boundary multiplicity and resource failures.
Maximum independent cold corrected gap was `4.580780199603396e-13`; maximum
dense-QP profile difference was `6.683220643566301e-11`.
This review did not rerun the already accepted heavy37 research solves.

Reviewer artifacts under the scratch prefix above:

| Artifact | SHA-256 |
|---|---|
| `production-solver-independent-review.md` | `c0838ef94cb0c5770252679eac486b0e15e444ee2ccdd6ca65e8fcede5d6791a` |
| `production-solver-independent-probe.py` | `eea63792e07fb2a9323210d89e2df59a1019d775baac605981525df108f7d941` |
| `production-solver-independent-probe.json` | `a38339e9811043bd8e843e2ce299379dfacaddd9a48acf17ed96aeb5c1055dc8` |

The fixed 600-second deadline is enforced at computation/call boundaries and
rejects late results; it is not a hard interruption of a native LP call.

## Independently accepted processor and cache lifecycle

The first candidate failed independent adversarial review despite passing its
ordinary tests: a digest-consistent invented geometry-null publication could
be reused, and numerical nulls could omit actual runtime/call diagnostics.
The original failing report and result remain preserved. The corrective
candidate is independently **SPEC PASS / QUALITY PASS**: **178 focused tests**,
**148 adjacent tests plus seven existing missing-receipt fixture skips**, and
**50 independent checks** (27 original plus 23 null-boundary checks).
All 44 protected hashes were independently unchanged.

The single fresh/cached validator now reproduces actual geometric unavailability
only for null publications and requires the exact reason. Numerical nulls retain
their typed terminal reason, measured finite runtime and actual LP-call count;
an early failure need not have a final gap. Invented saved nulls cause a
processed-only miss; invalid fresh results are not saved. Computed validation
does not rebuild the atlas or rerun the solver. The raw-only default, original
raw producer identity, shared core/storage and model exports stay unchanged.

Corrective source hashes are processor
`0b7daaea2181fbd7e35537a1d01366236be82112f90aab8e12c55b0a03fdb74b`
and scene adapter
`dba2120386be0116b239b16a117c50fec8e1d3f728b97ec6bcd7951773adba94`.
The independent `production-processing-independent-review-v2.md` receipt has
SHA-256 `287be562307ade7c60ca25cd651f8181f5effc07268b6daaefd733168a11e36e`;
it records all five frozen source/test hashes and exact execution commands.
This accepts the package slice, not the final full-scene run or views.

The existing atlas stays unchanged. New pure numerical computation belongs in
`features/grid_position_recurrence.py`; package-owned conversion and its single
fresh/cached publication validator belong in
`features/scene_grid_position_processing.py`. Only the existing scene adapter
and scene IFC runner gain optional processing/strict retained-scene reuse.
Shared core/storage/model exports and the original Grid/PCA/raw/D producer stay
unchanged. Direct SciPy 1.17.1/highspy 1.16.0 dependencies are added through Pixi
only in this workspace. Actual dependency versions enter processing identity;
those versions alone do not pin every BLAS build.

Acceptance still requires independently reviewed production extraction,
full-target output/lineage/scale and raw-only compatibility tests, processed
miss/hit/invalid-cache/strict-miss tests, an actual retained replay yielding
37 computed groups/95 members/nine axes/ten bays/four empty bays, then technical
inspection of the new fixed0--1 position map and byte-identical copied D view.
On that replay Grid/scene/PCA kernels and raw saves are forbidden; the repeat
processed hit must also skip callback, solver and processed save. All-null
output and a numerical research pass alone cannot complete the delivery.
Root alone writes jj history; no push, merge or cleanup is part of this work.
