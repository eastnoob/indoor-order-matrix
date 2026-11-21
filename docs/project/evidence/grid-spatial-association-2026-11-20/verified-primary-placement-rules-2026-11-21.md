# Verified primary sources: furniture modules and structural bays

Verified on 2026-11-21 (Europe/Berlin). Scope: another targeted literature pass requested by the user; no algorithm, package interface or scoring implementation change.

## Finding

There is direct architectural guidance for coordinating furniture/workplace modules with a planning grid and coordinating that planning grid with structural bays. This supports investigating the relation of the complete furniture-group collection to a declared planning/module system. It does not establish a universal preferred centroid position inside each structural bay or an axis-distance quality score. A bounded search that does not find a rule is not proof that the rule does not exist.

## A. Government Property Agency: workplace planning

**Source:** Government Property Agency, *Government Workplace Design Guide*, visible Version 3.0, printed/PDF pp. 17–18. Official [PDF](https://gpa.gov.uk/wp-content/uploads/2023/09/Government-Workplace-Design-Guide_V3.0.pdf).

**Verified text:** p. 17, “Modularity”: “Space will be designed around furniture modules”. The surrounding principle links modular furniture planning to exchanging space types with limited disruption. The page also identifies structural and planning grids as inputs to space planning.

**Verified rule:** p. 18 calls for a consistent project planning grid, normally 1.5 m square, commonly coordinated with 7.5 m or 9 m new-build structural grids. It also uses the module for room setting-out and circulation. A different host-building grid requires project-specific coordination; the established module should apply consistently across floor plates.

**Interpretation:** the cited structural bay spans five or six planning modules along a dimension. This is dimensional coordination, not a rule assigning every furniture-group centroid to a module centre or a structural axis. The document does not specify a universal phase, group-centroid target, tolerance, weighting or 0–1 metric.

**Applicability:** UK government workplace projects; not a universal requirement for every building type or movable furniture group. Do not import 1.5 m into the current IFC without an authenticated project rule.

**Verification receipt:** root and a separate research agent each downloaded the official PDF and extracted the relevant pages. Root used `Invoke-WebRequest` and existing `pdftotext`; 102 pages, 43,206,194 bytes, SHA-256 `12564e8e821bd2b2ef58f522b9cc82bd2c257f2b03a06af53a9442a8de6f0411`. Temporary original: `C:/Users/tianf/AppData/Local/Temp/grid-association-primary-20261121/gpa-workplace-v3.pdf`. The PDF metadata title still says draft v1.0; the cited pages visibly say Version 3.0. No claim of latest edition or publication date is made from the upload path or metadata.

## B. National Research Council: laboratory modules

**Source:** National Research Council (2000), *Laboratory Design, Construction, and Renovation: Participants, Process, and Product*. Washington, DC: The National Academies Press. DOI `10.17226/9799`.

**Verified text:** [chapter 3, “Technical Issues”](https://www.nationalacademies.org/read/9799/chapter/5), printed p. 81, subsection “Modular Approach to Laboratory Floor Layout”, explicitly describes laboratory-module size and grid configuration as mutually informing design decisions. Its worked example divides a 24 ft × 30 ft structural grid into a 12 ft × 30 ft laboratory module; a 6 ft peripheral corridor reduces module depth to 24 ft. [Chapter 2](https://www.nationalacademies.org/read/9799/chapter/4), printed p. 42, connects small-scale planning with benches, fume hoods, desks, equipment and storage.

**Interpretation:** structure, activity units and circulation are coordinated, and more than one activity module may occupy a structural bay. This does not prescribe arbitrary movable furniture-group centres, nor does it equate a laboratory module with an existing group in our model. Root independently fetched the official chapter HTML (HTTP 200) and located the p. 81 marker and the example; the other researcher checked the printed-page mapping.

**Applicability:** laboratory planning guidance. The dimensions and laboratory-specific rules are not defaults for ordinary furniture groups.

## C. Direct research candidate: metadata only

Francis M. Wong and Leon P. Tanner (June 1966), “Office Furniture Layouts and Space Requirements in Relation to Structural Grids”, *Architectural Science Review* 9(2), pp. 36–45. DOI `10.1080/00038628.1966.9696171`.

Root and the office-research agent verified the bibliographic record through Crossref. Publisher access returned HTTP 403 to the agent; no readable original was obtained. The title is relevant, but no substantive finding is inferred from it.

## Corrections to earlier research notes

- The first `fresh-literature-pass.md` version overstated UKMA furniture-module evidence, gave an incorrect Metric Handbook edition year and used an unattributed truncated Arup/Studylib URL. These claims are withdrawn; the corrected file retains the original as unreliable history. The actual second-edition copyright page says 1999, not 1981.
- The BOHS p. 61 / 300 mm / 3,600 mm claim is withdrawn as evidence: requests returned HTTP 403 and no original page was inspected in this audit.
- The Tucson PDF candidate returned HTTP 404. The earlier commentary that treated its workspace-grid quotation as verified was premature and has been corrected. It is not evidence for the design.
- The generic titles and unlocated rules in `second-literature-pass-placement-rules.md` are discovery leads, not verified design authority. Do not restore them without independently authenticating author, title, identifier and relevant original passage. The Merrell furniture-layout article is from 2011, not the 2018 date shown in that historical list.

## Consequence for this project's design

1. Preserve the distinction between the actual structural Grid, any source-declared planning/furniture module, and the complete observed furniture groups. A planning module is not a new furniture group.
2. Where an authenticated project rule exists, describe its scale, registration and application across the collection, including full group positions and group-to-group relations. Do not reduce this to the distance of each centroid from the nearest structural axis.
3. Where only structural geometry exists, retain the approved scene-level geometric relations and an explicit absence of a declared placement rule. Do not infer a 1.5 m grid or a preferred bay phase from these publications.
4. These sources strengthen the architectural interpretation; they do not freeze a new estimator, scoring endpoint or output scale. Existing position/direction separation and raw-scene implementation boundaries remain as recorded in the final plan.

## Design-impact review and acceptance — 2026-11-21

An independent read-only review by `module_design_impact` agreed that the sources affect the measurement interpretation and admissible reference system, not the approved package boundary. The business target remains the complete furniture-group collection against the actual structural Grid; a declared planning module is optional explanatory context and must not replace either object. A planning module is not a new group or an inferred furniture-group boundary.

The current scene relation already retains both individual positions and group-to-group displacement. Keep that design. If a project authenticates a planning module, its scale, origin/orientation or equivalent registration, provenance and applicable objects must be explicit before any corresponding conformance evaluation is designed. Literature dimensions alone cannot supply those project facts. Correction after the upstream audit: `placement_rule_profile` is only a proposed descriptive handoff; no runtime field, extraction/consumer or test currently implements it. This note introduces no runtime profile. The correction concerns project capability, not the verified publications or their architectural conclusions.

Add the following semantic cases to the implementation acceptance matrix. These are geometry/provenance checks for the raw relation, not numerical score fixtures:

- One structural bay contains several declared planning units: preserve the single bay, complete observed groups and separate planning references; never split groups to make them match modules.
- Groups occupy different local U/V positions while fitting a declared repeated planning system: retain those different coordinates without interpreting one position as better.
- Groups repeat among themselves but fail to register with the actual Grid/project rule: retain both the repeated intergroup displacement and the differing Grid-relative positions; self-regularity alone is not evidence of structural coordination.
- Translate the complete group collection while holding the Grid fixed: pair `delta_xy` and distances remain unchanged, while Grid-relative positions change. This is a distinction the relation must preserve, not a frozen scoring or significance procedure.

The new position scalar remains `null` with an explicit non-evaluated reason until the later estimator gate is satisfied. Existing PCA/paired-direction observations remain separate. No production code or existing IFC result was changed in this research/storage task.

## Zotero save receipt — 2026-11-21

Saved through the Zotero skill's Connector import route to the user-selected **`❤️_Project → 证据包与室内order → axis network`**, local library `1`, collection ID `425`, key `S689V4MD`. Both references were absent in the pre-import title searches. Connector returned HTTP 201; subsequent read-only item/children queries confirmed collection membership and each source's research note.

| Source | Zotero item key | Child note key | Verified note contents |
| --- | --- | --- | --- |
| GPA, *Government Workplace Design Guide*, visible V3.0 | `ETM524C2` | `YBVH53EM` | pp.17–18, source URL, module/Grid interpretation, project-specific applicability and prohibited score inference |
| NRC (2000), *Laboratory Design, Construction, and Renovation* | `Y7HUHMXE` | `MKYC9HJ6` | pp.42/81, DOI `10.17226/9799`, official chapter links, multiple modules per bay, design/acceptance implications and scope |

The saved content consists of bibliographic entries, official source URLs and the two substantive Chinese child notes; a PDF attachment was not imported. Reusable import text: [`zotero-verified-primary-sources-2026-11-21.ris`](zotero-verified-primary-sources-2026-11-21.ris). Machine readback receipt: [`zotero-save-receipt-2026-11-21.json`](zotero-save-receipt-2026-11-21.json). Do not re-import blindly: these item keys now exist.

The RIS access date `2026/11/21` is exposed by the local API as `2026-11-20`; the import date conversion was not separately audited. The notes explicitly record the actual verification date, **2026-11-21 Europe/Berlin**; this metadata quirk is not a publication date. Wong and Tanner was not imported as a verified primary conclusion because its original remains unread.

## Research service record

Consensus Deep thread `NlKk7gspQPKl-1vmDaJ9tw`, interaction `QNgwCnG1Tvi__Z0rr-SFLw`, completed during this pass. Its returned document is preserved under the tool-supplied Chinese filename in this directory, with all citation markers unchanged. It is a discovery/synthesis artifact, not a substitute for the primary verification above. Tool-reported search counts are not independently audited.

ScanSci MCP actions were not exposed in this session; the installed `scansci-pdf` launcher failed with `ModuleNotFoundError: scansci_pdf`. No package was installed or access configuration changed. Primary texts were instead checked directly at official public URLs using existing tools. No login, cookie import, model edit, merge or push was performed.
