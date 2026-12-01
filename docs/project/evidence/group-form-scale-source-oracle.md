# Form + Scale: independent designated-source Body oracle

Executed: 2026-11-24 at `15:26:51.315969+00:00` (UTC), in the existing
`form-scale-context-research-20261123` workspace. This is a source-coordinate
oracle for the first two original stable-ID furniture groups. It does not
establish that the production runner, numerical kernel or package has passed.

## Actual source and runtime

- IFC: `D:/PROJECTS/understandOtherPackage/order_analyzer/outputs/full-rhino-ifc-2026-09-23/live-rhino-10500-furniture-groups.ifc`.
- Bytes: `408618044`.
- SHA256 before and after execution:
  `1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077`.
- Actual runtime stdout: Python `3.12.13`, packaged by conda-forge,
  `(main, Mar 5 2026, 16:36:12) [MSC v.1944 64 bit (AMD64)]`;
  IfcOpenShell `0.8.5`; NumPy `2.4.3`.
- Python executable:
  `D:/PROJECTS/understandOtherPackage/order_analyzer/.pixi/envs/default/python.exe`.
- Actual source inventory during this run: `37` furniture groups and `95`
  different direct members. Only the selected five members' coordinate arrays
  were resolved; no whole-scene geometry extraction was performed.
- Source length is explicit `IfcSIUnit #2`, `METRE` / `MILLI`, with
  `scale_to_metres=0.001`. This conversion is applied once after complete
  placement in source units, including placement translation.
- Caller supplies explicit `up=(0,0,1)`. The preceding actual metadata check
  found Model context `#8`, identity world placement, explicit Axis `(0,0,1)`
  and RefDirection `(1,0,0)`. The oracle independently checks each Body's
  representation context resolves to an identity world placement. These are
  this source's coordinate facts, not a new global world-Z default.

## Reproducible execution

The exact command was run in PowerShell with cwd:

```text
D:/PROJECTS/understandOtherPackage/order_analyzer/.worktrees/form-scale-context-research-20261123
```

```powershell
pixi run --manifest-path "D:/PROJECTS/understandOtherPackage/order_analyzer/pixi.toml" --frozen python -B outputs/design/group_form_scale_acceptance/source/source_body_oracle.py --source "D:/PROJECTS/understandOtherPackage/order_analyzer/outputs/full-rhino-ifc-2026-09-23/live-rhino-10500-furniture-groups.ifc" --output outputs/design/group_form_scale_acceptance/source/source_body_oracle.json --up 0 0 1 | Tee-Object -FilePath outputs/design/group_form_scale_acceptance/source/source_body_oracle_run.log
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
```

Result: exit `0`, stdout `status=verified`, `verified_member_count=5`.
The script refuses to overwrite an existing result. For a later independent
replay, choose a new result/log filename. The retained script and complete JSON
are under [source evidence](../../../outputs/design/group_form_scale_acceptance/source/).

The earlier metadata-only check was also executed, not inferred from an older
manifest: tool session `27662`, exit `0`, stdout chunk `857964`. Its entire
PowerShell command, including the Python stdin script and cwd, is retained as
data in
[`previous_metadata_probe_command.json`](../../../outputs/design/group_form_scale_acceptance/source/previous_metadata_probe_command.json).
It was archived without rerunning. That earlier command printed IfcOpenShell
`0.8.5` and source/inventory facts, but did not print Python's version. The Python
runtime above was emitted by this subsequent oracle, not retroactively added
to the earlier stdout.

## Independent method and actual coverage

The oracle imports neither the project kernel nor `_native_mesh_record`. It
never calls a tessellation backend or samples points. It reads each selected
Body's declared `IfcPolygonalFaceSet`, resolves every outer and void-loop index
through the optional `PnIndex`, and collects all actually referenced coordinates.
The retained JSON records the pool and referenced-coordinate hashes, resolved
face-loop hash, and the actual one-based coordinate inventory.

For every member it records all `IfcLocalPlacement` ancestors, each relative
axis placement and matrix, and the full composed matrix. Composition is checked
against `ifcopenshell.util.placement.get_local_placement`. For row-vector local
coordinates `p`, the independent world coordinates are:

```text
p_world_metres = (p @ placement_basis.T + placement_translation_source_units) * 0.001
H = max(p_world_metres · up) - min(p_world_metres · up)
```

The actual five Body representations each contain one direct polygonal part.
All five have no `IfcMappedItem` or nonuniform mapping operator in their Body
forward graph, and each complete placement basis has singular values `(1,1,1)`
and determinant `1`. Their placement chains each contain one LocalPlacement
with no parent. Thus no mapped transformation, nonuniform scale or ancestor
placement has been omitted. Different input item classes or a nonidentity world
context would remain explicitly unverified by this bounded script.

All coordinate-pool entries are actually referenced in these five parts:
`unreferenced_coordinate_count=0`, `inner_loop_count=0`, and `pn_index_count=0`.
Every declared source polygon has three outer references. No source coordinate,
face, loop or required part is discarded by the oracle. `Closed` is unspecified
for every part; closed-volume validity is not required for this surface-extent
oracle, and no closed-volume claim is made.

Original groups, in exact string ordering:

- A: `ifc-group:0$9EwHOwDKmu25$icFA5wm`, three members.
- B: `ifc-group:02Kyw_DsPG5BC3j07wct$4`, two members.

| Original member source ID | Body representation / part STEP ID | Referenced coordinates / faces | Placement STEP ID | H in metres |
| --- | --- | --- | --- | --- |
| `3BK9K_jn5KqxOkE02_Vs5X` | `999164` / `999163` | `13130` / `23105` | `999170` | `0.6872220659255981` |
| `3hQEaFtvjG092HW56vRYCV` | `1022294` / `1022293` | `13130` / `23105` | `1022300` | `0.6872986650466919` |
| `3zuGuBRlbTjvz0TmSAvDUi` | `1025063` / `1025062` | `1618` / `2744` | `1025069` | `0.7120469853878023` |
| `1acyT4JwbKp9$NF3I5PN6A` | `424403` / `424402` | `13130` / `23105` | `424409` | `0.6872210674285887` |
| `1pkzGj36LQOgB7c8Dmn6hq` | `401273` / `401272` | `1618` / `2744` | `401279` | `0.7120469970819541` |

For each member and each part, the retained JSON includes complete local and
world XYZ bounding extrema in source units, world extrema in metres, the up
projection extrema, and H. These are complete referenced-source extrema,
independent of any later sampling count, seed or subset of sampled points.
The AABB X/Y extents are world-axis extents; they are not the contract's
minimum-area-rectangle L/W and must not be substituted for those quantities.

The two nominal type references are preserved in the JSON. Shared nominal type
does not establish identical effective geometry: source instances have distinct
coordinate arrays and slightly different heights. The two table-named instances
also have different world-axis AABBs, which can reflect orientation as well as
geometry. No form/size shortcut follows from those names or type references.

## Later runner acceptance use

The actual runner must retain these same two original groups, five identities
and six member rows, then compare its full Body world extrema and H with this
source-bound oracle under a declared numerical tolerance. It must account for
every Body part and preserve unit/placement provenance. The independent
coordinate hashes and step inventories allow a reviewer to check that the
oracle and runner refer to the same source representations.

This evidence does not validate triangulation completeness, positive triangle
surface area, numerical transport, full Body versus sampled form fidelity,
L/W rectangle ambiguity, cache replay, a source/sample image, or architectural
calibration. Those remain the actual Task 3 runner/package checks. No runner,
kernel or package was invoked here. No source IFC, production module or test
was written, and no version operation was performed.

## Frozen artifact integrity

The source directory is covered by the repository's existing local
`outputs/` exclusion. The following SHA256 values were read after the actual
execution; the structured inventory is
[`artifact_sha256.json`](../../../outputs/design/group_form_scale_acceptance/source/artifact_sha256.json).

| Artifact | SHA256 |
| --- | --- |
| `source_body_oracle.py` | `40fd63e09110eaab800287183fa3fc6018f52807d7502d96a2976849856c0a46` |
| `source_body_oracle.json` | `8348470ce47e7f120231ce24ad4d178fd11983187efe46a0d9a1ccf1292c7fe6` |
| `source_body_oracle_run.log` | `fe16c2981cb6ae0c602ee83b69d8e8f85538d1c99ce171730c5167f8dbed53f8` |
| `previous_metadata_probe_command.json` | `f95e893cceaa841f14b013b1f9c86dd16116bf961f7360a1fd930f03fd978535` |
