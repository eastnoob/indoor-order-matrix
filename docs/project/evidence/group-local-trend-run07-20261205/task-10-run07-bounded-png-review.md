# Run07 summary PNG appearance review

I viewed the four actual `live-run-07/summary` PNGs directly at
3,600 by 1,620 pixels. All four show side-by-side A/B panels with the
same room framing, readable group identifiers and displayed scores,
furniture footprints and axes, metre axes and 2 m scale bars, the
confirmed analysis boundary, differentiated wall markings, and the
0-to-1 color scale. Headings, panel labels, and partial-evidence
asterisks are visible. Both panels on each sheet show 37/37 observed
groups. The shared header reports complete support evidence for 3/11
walls, which is distinct from the observed-group count.

| Sheet | Visible A / B scene labels | Bytes | SHA-256 |
| --- | --- | ---: | --- |
| `combined_AB.png` | `0.716*` / `0.531*` | 719374 | `3c924122d298d086b7ea50ab4312c27291eaa4859cc13bdea34b08b6a068cead` |
| `group_AB.png` | `0.718*` / `0.535*` | 721261 | `26748a1d323bae3d69f54c8166821e61f278d3d93a3c3c85b8a8f6e1cf191126` |
| `wall_AB.png` | `0.675*` / `0.464*` | 710661 | `63db99811132e2e92fc1631957c20b7f7d798d91142636852058095ef6566a94` |
| `core_AB.png` | `0.685*` / `0.519*` | 738303 | `69a354528b7ca0e9590e11bc1dc29771675c7b4bf3e50fcb915250369b7a62e9` |

The wall sheet visibly renders both A/B scores and a range of filled
group colors. Its partial markers remain apparent, and the legend
distinguishes missing wall direction, incomplete support, out-of-domain
walls, proved support, and missing evidence. The core sheet's explanatory
note encroaches slightly on the first legend swatch; both the note and
legend remain identifiable at the exported resolution. This is a minor
layout limitation.

The supplied summary-manifest pin is
`8b6452985bdd31edbbc302d8bbb9952db8adc92dbf08da4c58d1397b0735a106`.
The four PNG hashes, file sizes, and image dimensions were measured
directly. This review covers the displayed appearance and labels. The
separate static binding check joins the PNGs and the lean details output
to numerical evidence. No saved geometry, object pool, IFC, summary
JSON, details output, or browser interaction was inspected in this step.
