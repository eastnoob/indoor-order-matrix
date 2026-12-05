# Independent Body contract review, r2

Verdict: **SPEC PASS / QUALITY Approved** for the adapter and focused regression
scope, on adapter SHA-256
`a362c11ef8b90226ed10f8110611f726377ec53f15de3f4cf9368c395389dfbc`.
No blocking findings remain in this review scope. This does not replace the
separate actual retained-model numerical and visual acceptance.

## P1 resolution

The exact rotated native rectangle from r1 now produces `support_status=computed`
and 10 m support. Native finite endpoint checks use exact Fraction dot products
before a bounded operation-level comparison. The calculation does not accept a
genuinely short native axis: independently supplying `nextafter(10,0)` as its end
still yields partial support while retaining independently measurable 4.5 m height.

## Fresh verification

With `PYTHONPATH=D:/PROJECTS/understandOtherPackage/order_analyzer/OCTA_toolbox-master`,
executed the existing package-aware runner in the worktree:

```text
pixi run --manifest-path D:/PROJECTS/understandOtherPackage/order_analyzer/pixi.toml python .superpowers/sdd/2026-12-02-group-local-trend-adaptation-implementation/run_pytest.py -q test/test_group_local_trend_wall_geometry.py test/test_group_local_trend_body_support.py test/test_ifc_wall_surface_pca.py test/test_group_local_trend_adaptation.py test/test_group_local_trend_saved_wall_carriers.py test/test_group_local_trend_inputs.py
```

Exit 0, **135 passed in 7.14 s**. This includes the short-native-axis control,
native priority and fallback, Body boundary windows, true full-height gaps,
projection union, source validation, curved/mixed mappings and kernel behavior.

Executed the independent public-adapter probes:

```text
pixi run --manifest-path D:/PROJECTS/understandOtherPackage/order_analyzer/pixi.toml python outputs/design/group_local_trend_ifc/body-support-20261207/independent_contract_probes.py outputs/design/group_local_trend_ifc/body-support-20261207/independent-contract-probes-r2.json
```

Exit 0, all four probes passed. Candidate hashes stayed unchanged during probes.
The separate one-ULP-short native-axis command also returned exit 0 and confirmed
partial support with independent 4.5 m height. The failing r1 evidence remains
preserved.

## Contract and quality assessment

- Usable native Axis remains first; unavailable/invalid Axis can use valid Body
  direction without poisoning support completeness. Source diagnostics remain.
- Single-line support uses related material station projections, including
  full-height Body boundary contact. Interval union prevents duplicate votes
  and preserves genuine longitudinal gaps.
- Height uses actual related source triangles in original XY/up coordinates,
  independent of support completeness and global solid convexity/closure.
  Mathematical vertex bounds contain interpolation roundoff.
- Plane, metric units, source binding, finite coordinates and valid referenced
  triangles remain checked. Domain-unrelated tall components do not supply height.
- True finite Axis truncation remains visible. Curved/mixed carriers retain their
  separate parameter mapping contracts.
- Versioned geometry policy and the updated specification/architecture identify
  the new measurement semantics; h/U/C/P and original-wall single budget remain.

Only independent probes and review artifacts were written by this reviewer. No
production source, IFC, frozen run07 artifact or score was changed by this review.
