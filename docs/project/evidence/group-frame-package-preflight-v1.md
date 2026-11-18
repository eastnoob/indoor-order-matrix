# Group Frame package preflight v1

## Current business target — user clarification 2026-11-18

The user means **whole furniture group alignment to the IFC's authored structural
grid/net** by the next "Frame" package. The net need not be orthogonal. This
supersedes the orthogonal furniture-group-frame target in the historical preflight
below; existing `group_frame`/4θ code retains its original meaning and is not the
approved algorithm for this new target. Whole furniture groups remain the units.

The user's follow-up confirms that Frame denotes the grid's net as the building
reference, and the evidence concerns a furniture group's alignment to that net.
The user explicitly retains two independent dimensions: direction coordination
and position coordination (axis/intersection/bay offsets or centering). Their
specific references, observations and output rules still require design.
Preserve the actual net/axis-family structure; a nearest-axis match alone must not
silently stand for the whole system. No overall score or design-quality judgment
is frozen by this semantic clarification.

Read-only inspection of the designated IFC (SHA-256
`1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`)
found `IfcGrid #17`, GlobalId `3SfDJ3y2TTRf8uUxI9YjK7`, name `VisualARQ Grid`:
3 U axes tagged 1–3, 6 V axes tagged A–F, no W axes. All 9 curves are explicit
two-point `IfcPolyline`s. The existing `_native_grid_records` adapter extracted
all 9 with no uncertainties, including placement and millimetre-to-metre
conversion; the IFC hash was unchanged after inspection. On the retained
`ifc-world-plan`, these axes have 18 geometric crossings and this particular net
is orthogonal. That observation does not limit future supported nets to 90°.

Exact world/projected coordinates, source identity and image hashes:
`outputs/design/ifc_grid_readback/run_20261118T123350531727Z/readback.json`;
the adjacent `ifc_grid.png`/`.svg` show the actual net without inferred axes.
Existing `features/column_grid.py` is reusable context, but its current four-angle
frame scoring and straight-line bay assumptions are not general nonorthogonal
grid alignment. Inputs/outputs, alignment rules and visualization of group-to-net
relations still require design. No new package, score or fusion rule is approved
or implemented by this inspection. Historical-file cleanup is separately owned
by chat `01a1eea3-cdc6-7851-801e-bf86567a2db0`; its first phase is a read-only
deletion-candidate report.

The maintained [grid-alignment design note](../group-grid-alignment-design-note.md)
owns subsequent decisions. IFC4 schema and the actual source were checked:
`IfcGridPlacement` is an independent placement entity, not a Grid-specific
attribute; this model uses `IfcLocalPlacement` and has no grid placements.
Existing bay geometry yields 10 validated 5×6 m bays with corners/centers/area.
Those are derived geometry, not IFC room entities or a completed alignment package.

## Historical preflight — 2026-10-29

Date: 2026-10-29

This is a read-only design preflight for the next furniture-group evidence
package. It does not activate a package, run IFC extraction, or create test
geometry.

## Confirmed boundary

- The public unit remains one authored furniture group.
- `features/furniture_frame.py:infer_furniture_frame` is a single-furniture
  MassPatch PCA function. It remains suppressed/audit-only for this work.
- The active axis package continues to use the whole-group
  `overall_group_axis`; Frame is a separate package and must not change axis
  semantics.

## Reusable group-level inputs

Existing group descriptions expose the whole-group support area, center,
within-member covariance, between-member covariance, total covariance,
analysis plane, units, status, and source references. These are sufficient to
design a group-level Frame adapter without reusing the single-furniture frame
function.

## Historical distinction

The code and older design notes distinguish an undirected group axis (`2θ`,
0°/180° equivalent) from an orthogonal group frame (`4θ`, 0°/90° equivalent).
They must remain separate observations. Existing member-frame aggregation is
not evidence that the group Frame package is implemented.

## Rules still requiring review

1. Use whole-group total covariance as the Frame source, or explicitly approve
   a different group-level construction.
2. Decide whether Frame outputs only the two orthogonal axes or also extents,
   `λ1`, `λ2`, and support/clarity observations.
3. Define undefined/degenerate/partial status propagation.
4. Decide whether group-to-group Frame comparison is relation-only, with no
   pairing, membership, threshold, or winner.
5. Define overlap/union handling if the source group geometry is incomplete.
6. Define the plane-local visualization: group footprint plus frame axes, or a
   neutral footprint with axes available through query overlays.

No rule above is frozen by this preflight. Implementation begins only after
the user reviews the Frame contract and the plan checklist is updated.
