# Audited correction: furniture, planning grids and structural bays

Audit date: 2026-11-21 (Europe/Berlin).

## Correction and admissibility

The initial record below overstated several sources without primary-text verification. It is retained as history, **not as admissible architectural evidence**. The following corrections supersede it:

- **UKMA PDF:** withdraw the claim that this is “Building Metrication News 14, pp. 14–15,” and withdraw the asserted distinction between a planning module and a furniture module. The actual downloaded PDF is a 12-page scanned extract headed *Building*, 14 March 1969; printed page labels begin at `11/145`. Inspection of PDF pages 1–4 (printed pp. 145–148) found Eric Corker's “Metric office building — Components,” not the alleged furniture-module discussion. PDF page 2 / printed p. 146 describes a 900 mm planning grid, 300 mm controlling grid and 100 mm basic-module grid for columns, partitions and cladding. This does not verify the earlier furniture claim. The remaining scanned pages have not been fully read; absence across the complete document is not asserted.
- **Metric Handbook:** the downloaded copyright page (PDF page 4) explicitly says the second edition as *Metric Handbook* is **1999**, ISBN `0 7506 0899 4`. “Revised reprint 1981” concerns the earlier *New Metric Handbook*. The initial `2nd ed. (1981)` citation was wrong. PDF page 18 / printed p. 1-10 does distinguish structural axial-control and planning face-control grids, but this is general component coordination, not an independently verified furniture-position rule. It is not used below to support a furniture score.
- **Arup / Studylib:** withdraw the unattributed “Arup Journal / high-rise” item as evidence. Its URL was truncated, author/publication/page were not established, and the alleged statements were not verified against an Arup original.
- **BOHS:** the stated official PDF currently returns HTTP 403 to the verification request. No local PDF was obtained, and the initial p. 61 / 300 mm furniture-module / 3,600 mm structural-grid statements remain **unverified and withdrawn as evidence**. They may be restored only after the actual page is inspected. Do not cite the initial organizational attribution as verified either.
- **Consensus-only items:** the initial Anderson, Yoon and Sani summaries were based on search records/excerpts, not independently read page-located originals. They are discovery leads only and do not repair the withdrawn direct evidence.

## Primary text verified in this audit

### National Research Council (2000)

*Laboratory Design, Construction, and Renovation: Participants, Process, and Product*. Washington, DC: The National Academies Press. DOI: `10.17226/9799`.

- Official [chapter 2, “Process Issues,” printed p. 42](https://www.nationalacademies.org/read/9799/chapter/4): the small-scale design discussion explicitly includes the arrangement of laboratory benches, fume hoods, desks, equipment and storage units. It recommends dimensional modular design and generic laboratory planning for new laboratories, while acknowledging that existing structure can constrain renovations. This connects furniture/equipment arrangement to a planned modular system; it does not prescribe a structural-axis attraction score.
- Official [chapter 3, “Technical Issues,” printed p. 81](https://www.nationalacademies.org/read/9799/chapter/5), subsection **“Modular Approach to Laboratory Floor Layout”**: “The size of the laboratory module and the grid configuration are often determined at the same time—one typically informs the other.” The following example relates a 24 ft × 30 ft structural grid to a 12 ft × 30 ft laboratory module, then reduces the usable module depth to 24 ft when a 6 ft peripheral circulation corridor is included.

**Supported statement:** for the laboratory type described, modular floor planning explicitly coordinates structural-grid configuration with laboratory modules and their furniture/equipment arrangement. The source supports a source-declared dimensional/functional coordination relation.

**Not supported:** a universal rule that movable furniture-group centroids should be at a structural axis, axis crossing or bay centre; an axis-distance quality score; or transfer of the laboratory dimensions to arbitrary rooms. This is design guidance with a laboratory-specific scope.

## Verification artifacts

The verification downloaded or saved the following originals without changing project implementation:

- `C:/Users/tianf/AppData/Local/Temp/grid-research-verify-pho0vval/ukma.pdf` — downloaded successfully, 16,233,344 bytes; PDF pages 1–4 viewed as images; text layer empty.
- `C:/Users/tianf/AppData/Local/Temp/grid-research-verify-pho0vval/metric.pdf` — downloaded successfully, 20,550,324 bytes; copyright and printed p. 1-10 checked through extracted text.
- `C:/Users/tianf/AppData/Local/Temp/grid-research-verify-pho0vval/nap-chapter4.html` — official chapter text, printed p. 42 located.
- `C:/Users/tianf/AppData/Local/Temp/grid-research-verify-pho0vval/nap-chapter5.html` — official chapter text, printed p. 81 located in the page-labelled body and embedded page map.
- No BOHS PDF was downloaded. The URL returned HTTP 403, so no page-level BOHS assertion is accepted by this audit.

These temporary paths are audit traces, not durable package inputs. If retained as final project evidence, the original files and their hashes should be copied into the evidence archive by the coordinating agent.

## Superseded initial record — unreliable, retained for history

Everything below is the initial, insufficiently verified record. Its quotations, bibliography, page numbers and inferred “direct evidence” must not be used without the corrections above and fresh primary verification.

---

# Historical fresh literature pass: furniture, planning grids and structural bays

Date: 2026-11-21 (Europe/Berlin)

## Finding

This pass found stronger evidence for a **two-layer interpretation**:

1. Building/structural grids organize the building and its dimensional coordination.
2. Furniture is coordinated through a planning/furniture module, reference lines, interfaces, clearances and functional relationships.

The sources do **not** establish a universal rule that a movable furniture group should be centered on a structural axis, placed at a bay center, or scored higher merely because it is closer to an axis.

## Direct sources

### 1. UK Metrication Board, *Building Metrication News* 14 (1969), pp. 14–15

Source: [PDF](https://ukma.org.uk/wp-content/uploads/2020/02/building-metrication-news-19690314.pdf).

The article distinguishes a **planning module** from a **furniture module**. The planning module is the dimensional basis for spaces and building components; the furniture module is dimensioned so furniture fits the building. It explicitly says the furniture module need not be identical to the building/planning module. The article also presents furniture dimensions as a coordination problem with building dimensions rather than as a preferred location at structural axes.

**Use in the package:** supports `module_fit` or `planning_grid` registration when a source declares a furniture/planning module.

**Boundary:** this is a metrication/coordination note, not evidence for a universal movable-furniture bay-centre preference.

### 2. Arup Journal / high-rise design discussion, structural grid versus planning grid

Source: [*Tall Building Design & Construction* excerpt](https://studylib.net/doc/26239340/tall-the-design-and-construction-of-high-rise-architectur...).

The excerpt states that a basic module can be related to laboratory furniture dimensions, and separately discusses a structural grid that may be deliberately non-coincident with the planning grid so that the structure does not clash with partitions. This is direct evidence that structural and furniture/planning coordination systems can be related without being identical.

**Use in the package:** supports keeping structural bay geometry and furniture registration as separate evidence layers; a declared planning/furniture module can be compared to the structural grid without converting the comparison into an axis-distance score.

**Boundary:** the excerpt is a high-rise/laboratory planning discussion; it does not prescribe locations for arbitrary movable furniture groups.

### 3. Adler (ed.), *Metric Handbook: Planning and Design Data*, 2nd ed. (1981), office-planning chapter

Source: [PDF excerpt](https://fenix.tecnico.ulisboa.pt/downloadFile/282093452092531/The-Metric-Handbook-Architecture-must-have.pdf).

The office-planning material distinguishes structural grids from planning grids and treats bay dimensions, partitions and office planning as coordinated but separable decisions. It gives practical bay dimensions and planning relationships rather than a furniture-centre rule.

**Use in the package:** supports recording the source's declared grid type and whether the evidence concerns structural bays, planning bays or furniture fit.

**Boundary:** handbook data are design guidance and dimensional examples, not a statistical law for movable furniture-group positions.

### 4. Building Services Research and Information Association / BOHS, *Laboratory Design Issues*, Technical Guidance 10 (1992; reprint 1996), p. 61

Source: [PDF](https://www.bohs.org/app/uploads/2022/09/10-TG-Laboratory-Design-Issues-1992-reprint-1996-Part-2.pdf).

The laboratory-planning guidance gives a concrete coordination example: laboratory furniture is organized around a 300 mm furniture module, while structural dimensions are discussed in relation to a 3,600 mm grid. It also emphasizes service zones, access and clearances. This is a clear instance of furniture-module/structural-grid coordination, but the furniture rule is dimensional and interface-based.

**Use in the package:** supports a project/profile rule such as `module_fit`, `face` or `functional_zone` for fixed laboratory furniture, with explicit source scope.

**Boundary:** laboratory case only; do not generalize the 300 mm or 3,600 mm values to ordinary furniture groups.

## Peer-reviewed and computational corroboration

### 5. Anderson et al. (2018), “Augmented space planning: Using procedural generation to automate desk layouts,” *International Journal of Architectural Computing*, DOI `10.1177/1478077118778586`

Consensus record: [paper](https://consensus.app/papers/details/w:c0143724-4275-4da1-ada5-ea6a6182667e/).

The study benchmarks procedural office layouts against 13,000 architect-designed offices and reports that the algorithms follow office space standards. The governing rules are space standards and functional planning, not proximity to structural axes.

**Use:** supports treating office furniture placement as a standards/functional rule profile rather than a generic structural-axis preference.

### 6. Yoon et al. (2025), “OID-PPO: Optimal Interior Design using Proximal Policy Optimization by Transforming Design Guidelines into Reward Functions,” arXiv preprint, DOI `10.48550/arxiv.2508.00364`

Consensus record: [paper](https://consensus.app/papers/details/w:7809305f-fbef-40eb-bf43-2cb475508367/).

The paper formalizes furniture guidelines as pairwise relationships, reachable paths, visual balance, and alignment to the nearest wall. It is useful evidence that location rules are usually expressed relative to walls, openings, circulation and other furniture, not structural-bay axes.

**Boundary:** this is a 2025 preprint and a computational formalization, not a normative architectural standard. Its “visual balance” term must not be imported into the Grid package as an unstated ideal.

### 7. Sani (2020), “The Influence of the Grid Structure on the Function of Architectural Space,” DOI `10.31848/ijobes.v2i1.558`

Consensus record: [paper](https://consensus.app/papers/details/w:1d53d4aa-d312-4b63-9288-d9de522dbfdf/).

The case study links structural-grid selection to room subdivision, capacity and functional efficiency. This supports measuring grid-to-space compatibility, but it concerns room organization rather than the preferred position of movable furniture groups.

## Decision for the Grid package

The strongest defensible architectural definition is:

> **Grid–furniture spatial registration** measures how a furniture-group collection relates to a declared structural/planning grid, furniture module, reference plane, interface face, band or functional zone. The relation is descriptive unless a project/source explicitly declares a placement rule.

The package should therefore:

- preserve structural bay geometry separately from furniture/group geometry;
- publish bay overlap shares, local U/V position, group centroids and group-to-group relations;
- accept source-declared profiles such as `centerline`, `grid_crossing`, `face`, `edge`, `grid_band`, `module_fit` and `functional_zone`;
- attach each profile to its source, scope and furniture class (fixed/embedded versus movable);
- never infer “closer to an axis = better” from these sources;
- avoid turning furniture-module dimensions into a generic score when no profile is declared.

## What this pass still does not establish

No source found here gives a universal architectural recommendation that arbitrary movable furniture groups belong at a structural axis, bay center or a particular normalized offset. The evidence supports coordination and functional constraints, not an axis-distance quality metric.
