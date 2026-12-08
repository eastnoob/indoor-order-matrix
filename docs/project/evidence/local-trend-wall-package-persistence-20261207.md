# Wall fixes belong to the evidence-package algorithm

Date: 2026-12-07. Requirement: wall corrections must apply to future package
calculations, rather than only to one retained-model result or drawing.

## Owning workline and outcome

The authoritative workline is
`D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/local-trend-adaptation-jj-20261203`.
The accepted Body correction is commit
`c6ff7519809c8a55b358adf34eef75add31cda18`. This assurance task starts from
working change `zsztmupmvqqw` / commit `0265ad8b8803`; root is the sole version
writer. It adds regression coverage and this audit, with no production algorithm
change. Unrelated dirty work is preserved.

The fixes already belong to the formal IFC adapter, owner and evidence-package
path. No missing production connection was found. The main checkout does not
yet contain these package modules: workline acceptance must not be described as
main integration or release. The owner must integrate the adapter, owner,
numerical kernel, package and their tests together.

## Formal algorithm path

1. [`run_group_local_trend_package`](../../../features/group_local_trend_evidence_package.py)
   revalidates the current scope and asks its owner to prepare current inputs
   before looking up a saved result.
2. [`BonsaiConfirmedScopeOwner.prepare_local_trend_inputs`](../../../adapters/bonsai_confirmed_scope_owner.py)
   invokes `prepare_confirmed_wall_support_roster` with that same scope and
   current source directions.
3. [`ifc_local_trend_geometry`](../../../adapters/ifc_local_trend_geometry.py)
   prepares source Body/mesh/domain facts, then runs `prepare_wall_support_roster`.
   Direction uses native Axis first, then a sourced longitudinal surface, a
   strict prismatic special case, or full 3D triangle-surface PCA. Successful
   Body fallback retains the unavailable Axis reason as diagnostic evidence.
4. The same adapter projects actual domain-related Body contacts onto a straight
   wall's longitudinal direction, including boundary material above/below a
   window cut. It measures related triangle-surface height independently of
   support completeness and publishes the complete `OriginalWallFact`. True
   full-height material gaps remain gaps; wall identity/budget is not multiplied.
5. The package passes these wall facts to the formal
   `calculate_local_trend_adaptation` kernel and validates the publication.
   The retained replay calls the same adapter and kernel; it contains no
   alternative PCA, forced height or score adjustment.

This is reusable source/domain-dependent inference, with no per-wall GUID
exceptions. It does not promise a direction for genuinely degenerate or
ambiguous geometry, nor invent missing physical measurements.

## Cache binding

The adapter publishes
`wall_geometry_policy=related_body_longitudinal_projection_surface_up/1` and
`height_scalar_policy=proved_finite_builtin_float/1`, together with direction
estimation/proof, support and height. `OriginalWallFact.to_dict()` retains these
fields. The package's `_source_envelopes`, `_input_payload` and `_contract` bind
the complete facts into publication and cache identity; the numerical recipe
also binds the core direction policy. Changing the wall policy therefore
invalidates the old result even if the measured geometry and height coincide.
Warm lookup still prepares and authenticates current facts first.

## Regression evidence

New file:
[`test_group_local_trend_wall_package_integration.py`](../../../test/test_group_local_trend_wall_package_integration.py).
It uses synthetic Body geometry and the existing fixture owner, while invoking
the real wall adapter and public package entry. Its three test cases establish:

- No-Axis through-window and concave Bodies obtain PCA direction, measured
  support and 4.5 m height; every fixture group receives positive wall budget
  and denominator, with computed wall and combined A/B channels.
- A warm invocation reuses the validated saved publication while the numerical
  kernel is forbidden from executing.
- A policy-only change, with identical support and height, causes a cold result;
  the following unchanged invocation reuses its new cache.

Root verification completed with **133 passed in 12.36 s, exit 0**:

```powershell
$env:PYTHONPATH='D:/PROJECTS/understandOtherPackage/order_analyzer/OCTA_toolbox-master'
pixi run --manifest-path 'D:/PROJECTS/understandOtherPackage/order_analyzer/pixi.toml' python .superpowers/sdd/2026-12-02-group-local-trend-adaptation-implementation/run_pytest.py test/test_group_local_trend_wall_package_integration.py test/test_group_local_trend_body_support.py test/test_ifc_wall_surface_pca.py test/test_group_local_trend_evidence_package.py test/test_group_local_trend_wall_geometry.py -q --disable-warnings
```

The bootstrap is required by the hyphenated workspace package name; OCTA is
loaded from the main checkout's vendored source. No dependency was installed.

Independent verifier `/root/wall_policy_cache_audit` reviewed the tests and
four documentation files: **SPEC PASS / QUALITY Approved**. It separately ran
the new test file using the same environment/bootstrap: **3 passed in 3.38 s,
exit 0**. The test SHA-256 before and after that run was
`9e44ad553b98453eb62c8febb66047a21870e90854ecc927ef6f65ece22f519e`.

Visual: omitted for this audit. Call-path, positive-weight, cache and identity
assertions answer the persistence question; source geometry, domain and scored
values are unchanged. Existing retained-model verification remains documented
in the [Body contribution follow-up](../../superpowers/plans/2026-12-07-wall-body-contribution-followup.md).
This task does not constitute a new native capture, domain confirmation, model
rerun, run07 rewrite or user visual acceptance.

## Separate owner integration concern

The diagnostic native capture launcher currently derives `MAIN = ROOT.parents[1]`
in `scripts/design/group_level/capture_group_local_trend_real_model.py`. That
layout assumption fits this `.worktrees/<name>` location; copying the launcher
unchanged to the main checkout would misresolve its source/Pixi paths. This is
a launcher relocation issue, separate from wall inference. It remains for the
owner's integration step; relocation support is not claimed by this audit.
