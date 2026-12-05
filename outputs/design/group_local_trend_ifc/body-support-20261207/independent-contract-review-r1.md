# Independent Body contract review, r1

Verdict: **SPEC NOT YET PASS / QUALITY CHANGES REQUIRED** for the inspected
adapter SHA-256 `fc196cae9c7822b65dfeaa40b56ad1d7d240a091f7b60829c30f5db0e379ff31`.

## Blocking finding

**P1 — valid rotated native axes can still lose complete wall support through
floating-point projection roundoff.** `metric_line_parameter` computes stations
with a normalized binary64 tangent. `_line_contact_complete` protects PCA axes
only. The following exact-coordinate rectangle has a native axis joining the
midpoints of its short edges:

- Body: `(0,0), (6,8), (2,11), (-4,3)`
- Axis: `(-2,1.5)` to `(4,9.5)`, length 10
- Domain: `box(-10,-10,20,20)`

Actual result is `support_status=partial` because the projected lower station is
`-2.220446049250313e-16` instead of exact zero. Every supplied coordinate is exactly
representable and the axis is not short. This recreates the false-absence problem
for ordinary rotated walls. The independent adapter probe fails at this candidate.

Suggested repair: use an exact unnormalized dot-product parameter to determine
whether native contact coordinates lie between the finite axis endpoints. This
distinguishes arithmetic error from a truly short native axis, without assigning
all native inputs a broad ULP tolerance. Keep the existing nextafter short-axis
control. Root owns the production repair.

## Fresh verification

Executed using Pixi and the existing package-aware `run_pytest.py`, with
`PYTHONPATH=D:/PROJECTS/understandOtherPackage/order_analyzer/OCTA_toolbox-master`:

```text
pixi run --manifest-path D:/PROJECTS/understandOtherPackage/order_analyzer/pixi.toml python
  .superpowers/sdd/2026-12-02-group-local-trend-adaptation-implementation/run_pytest.py -q
  test/test_group_local_trend_wall_geometry.py test/test_group_local_trend_body_support.py
  test/test_ifc_wall_surface_pca.py test/test_group_local_trend_adaptation.py
  test/test_group_local_trend_saved_wall_carriers.py test/test_group_local_trend_inputs.py
```

Exit 0: **134 passed in 7.08 s**. This passes the selected tests but does not
supersede the independent counterexample.

`independent_contract_probes.py` produced `independent-contract-probes-r1.json`
with exit 1: rotated native coverage failed; independent-height-under-short-axis,
Body-boundary-under-empty-cut, and valid-Body-after-bad-Axis all passed. Candidate
hashes were unchanged across those probes.

## Code review observations

The candidate keeps authored Axis priority, makes Body fallback nonfatal after
unavailable Axis, adds full-height boundary contacts, unions station overlap
without filling true gaps, measures height on related original XY triangles,
and retains frame/unit/source/index/duplicate/degenerate validation. Curved and
mixed carrier mapping remains separate. New geometry policy is present and the
specification/architecture record the changed measurement semantics.

This review did not modify production code, source IFC or scoring artifacts.
Actual retained-model replay is a separate independent task.
