# Three-dimensional Body direction fallback — 2026-12-04

User requested an else branch after the strict rectangular-wall algorithm and
authorized selection of a fast method using three-dimensional Body geometry.
The existing native Axis, source-bound patch and strict prism paths retain
priority. `adapters/ifc_wall_direction.py` adds continuous triangle-surface,
area-weighted 3D PCA; `ifc_local_trend_geometry.py` invokes it only after strict
proof fails. No new dependencies or room-model shape are introduced.

The covariance integrates each full triangle analytically, with barycentric
second moments 1/6 and 1/12. The smallest eigenvector estimates a thickness
normal; crossing common up yields the plan longitudinal direction. Choosing the
largest 3D eigenvector would misclassify a tall, short wall. Vertex sampling is
not used. Finite source station extremes and transverse midrange position the
line. Winding and triangle subdivision do not change the continuous surface.
The implementation uses the project's existing NumPy.

This is a global direction estimate, not recovered authored IFC Axis or proof of
straightness. `estimated_surface_pca_wall_longitudinal_axis` and coverage retain
the method/version, source, 3D normal, covariance, eigenvalues, surface area,
thickness RMS, finite extents and qualification ratio. A fixed λ0/λ1 ≤ 0.1 gate
limits applicability to thin surfaces; it is not statistical confidence or a
score weight. Nonfinite/invalid/degenerate/duplicate/open mesh data, unused
vertices, ambiguous thickness and normals parallel to common up are refused.
Exact equal seam coordinates can share topology identity; no tolerant welding,
snapping, repair or source movement occurs.

Physical support mapping, related height and domain admission remain independent
of direction. Complete wall facts already participate in existing package cache
identity; a method-only change invalidates old cache entries. Saved plans register
the estimated line kind, normalize drawing geometry only, and retain estimation
identity in raw/audit. The summary now separates absent direction, incomplete
support and excluded walls instead of labeling all three “missing direction”.

Actual-model retained replay is in
`outputs/design/group_local_trend_ifc/real-model-20261204/wall-direction-3d-20261204/`.
Its input joins all eleven complete captured meshes, the saved B4 plane, complete
Body projections, qualified physical sections and the same domain. The accepted
parent adapter reproduces all eleven old facts exactly from these inputs. The
new production adapter gives 11/11 directions: three unchanged strict results
and eight estimates. All eight admitted walls have direction, including the
seven previously missing. Three admitted walls have complete support evidence,
one has qualified related height and a computed fact. The complete eleven-wall
roster preparation took 0.447 s on this run. Old scores are not recalculated or
relabelled. This is retained source geometry replay, not a new native/current
capture. Source IFC and run05 outputs remain untouched.

The plan and 3D sheet shows all eleven wall Bodies and 37 original groups,
separates exact/estimated/excluded axes and reports direction/support/height
counts independently. Its mid-height 3D lines are viewing glyphs. Root inspected
the PNG; technical verification does not imply user acceptance.

RED evidence, actual comparison/inputs/replay, candidate byte freeze and final
independent verdict are under the existing implementation directory:
`.superpowers/sdd/2026-12-02-group-local-trend-adaptation-implementation/task-9-*`.
Root ran 125 affected geometry, saved-carrier, package and numerical tests under
the locked Main Pixi environment with the Main vendored OCTA source on
`PYTHONPATH`. The task checkout does not contain that vendored directory; no
package was installed as a workaround.

Workline: `local-trend-adaptation-jj-20261203`, base
`2411016e545859ccbdaaeedf0bbea5faf9f6d7ff`; initial change `kpnotrkktzrn`,
commit `a43bee2e65934c0d0410fdb3cf1b0fa4a88518a2`. Root is sole version writer.
The local checkpoint includes only frozen operational paths and this new note.
Shared architecture/plan files contain older unrelated dirty work, so their
synchronized Task 9 additions remain outside the operational checkpoint.
No integration, push, merge, source write or cleanup is performed.

Independent acceptance and exact checkpoint receipts are recorded separately
after byte freeze; absence of those receipts is not an acceptance claim.
