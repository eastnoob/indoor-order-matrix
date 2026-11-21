# Architecture review: furniture-group relation to structural bays

**Date:** 2026-11-20  
**Scope:** read-only architectural literature review for the whole-space question: an indivisible furniture group, its individual location(s), and the group-to-group arrangement in relation to an actual finite structural grid/bay system. Existing direction visualization D is accepted and is not redesigned here. Existing mean axis-distance imbalance B is semantically rejected.

**Correction, 2026-11-21:** Original-source checks corrected the authors in sections 4/5 and the interpretation of the section 5 abstract. Only Turner et al. pp.103–104 and Mehaffy pp.1–2 were reread for those corrections; the other citations below were not reverified in this pass. The [latest per-group scalar grill](../per-group-position-scalar-grill-2026-11-21.md) supersedes historical scene-only and blanket independent-domain gates; no universal architectural score is inferred.

## Finding

The sources support a **descriptive, two-level relation** rather than a universal quality score:

1. **Within-group / per-cell placement:** retain the group footprint’s intersections, occupied area share, and source-bound distances to the finite bay/axis references that actually apply. These describe where the whole group sits in the structural field.
2. **Whole-space group arrangement:** retain group-to-group relations that can be justified by space use or configuration (accessibility, visibility, movement, adjacency, spacing, repeated or staggered organization). These describe how groups are arranged together.

A grid is a structural and organizational reference. Its correspondence to furniture is contingent: a group can span bays, occupy several cells, sit across a bay boundary, or be deliberately independent of the structural rhythm. The literature reviewed here does **not** identify an accepted architectural scalar in which this relation is universally compressed to one 0–1 “goodness” value. A bounded descriptive channel plus optional, explicitly named downstream interpretation is the defensible first release.

## Source-grounded claims and implications

### 1. Support/infill/furniture are different control and change layers

**Hugo Priemus, “Support-Infill Revisited: The increasing say of occupants” (2015), Proceedings of the Future of Open Building Conference, DOI: [10.3929/ethz-a-010578851](https://doi.org/10.3929/ethz-a-010578851), ETH Zurich record: [hdl:20.500.11850/110607](http://hdl.handle.net/20.500.11850/110607).**

The abstract restates Habraken’s support/infill distinction: support is tied to a fixed location and belongs to collective decision-making; infill is a product of individual decision-making. It then places furniture, beds, cupboards, kitchens, and equipment on the occupant side, while the support is composed of floors, structural walls, facades, and roofs. The abstract also links the separation to neutrality, flexibility, and adaptability.

**Supported architectural meaning:** structural bays and furniture are related layers with different change/control regimes. A furniture group’s conformity to a bay is therefore an observation of coordination, not proof that the group ought to coincide with the bay or that a mismatch is defective.

**Algorithm implication (inference):** keep structural reference facts and furniture-group facts separate in the record. Do not silently turn bay alignment into support, assignment, quality, or a target pattern. The smallest scored/observed subject remains the complete furniture group, not its members or clipped cell pieces.

### 2. A grid can create repetition/order while still containing distinct spaces

**Li-wen Sung, “Grid Structure and Space” (1999), Virginia Polytechnic Institute and State University thesis, Virginia Tech repository: [hdl:10919/31598](http://hdl.handle.net/10919/31598).**

The repository abstract says structural grids gained importance because of steel construction and notes advantages including lower cost through repetition of components across similar bays, reduced construction time, and an inherent order useful for plan and section. It also states that the work studies relations between structural space and searches for distinct spaces within a grid.

**Supported architectural meaning:** structural repetition/order and interior differentiation coexist. “Same bay rhythm” is a property of the structural system; it is not an obligation for all furniture groups to be centered, equal, or identically oriented in each bay.

**Concrete counterexamples:**

- Groups repeated in every bay may be structurally legible yet functionally wrong if they block a door, service route, window, or required clearance.
- A single group spanning two bays can be intentional when its use, scale, or circulation requires it.
- A staggered arrangement can preserve the grid as a datum while creating differentiated zones and movement paths.
- A group placed off-axis can be correct when the usable room boundary, opening, or equipment dictates that location.

**Algorithm implication (inference):** measure a group’s distribution over finite cells and source-relative offsets; do not reward centering or penalize boundary crossing by default. If a downstream consumer wants “regularity,” it must name the separate pattern criterion and its functional context.

### 3. Furniture-layout research uses functional and density guidelines, not structural-grid conformity

**Paul C. Merrell, Eric Schkufza, Zeyang Li, Maneesh Agrawala, Vladlen Koltun, “Interactive furniture layout using interior design guidelines,” ACM Transactions on Graphics 30(4), 2011, DOI: [10.1145/1964921.1964982](https://doi.org/10.1145/1964921.1964982).**

The author/institution metadata and abstract are indexed by OpenAlex/Semantic Scholar; the DOI is the primary publication record. The abstract describes an interactive system that suggests furniture arrangements based on interior-design guidelines, incorporates those guidelines as terms in a density/function objective, and samples arrangements with a Monte Carlo method. User studies report improved quality of produced suggestions.

**Supported computational-design meaning:** furniture-group arrangement is evaluated through explicit layout guidelines and function/density terms. The work is a suggestion system over arrangements, not a claim that structural-grid alignment is a universal quality axis.

**Algorithm implication (inference):** the accepted group-wide relation should expose geometry and arrangement evidence (cell shares, distances, pair/group relations, status and coverage). It should not claim that high alignment is “better” unless a separately specified functional or design rule supplies that interpretation.

### 4. Space-wide arrangement is tied to accessibility, visibility, movement, and use

**Alasdair Turner, Maria Doxa, David O'Sullivan, Alan Penn, “From Isovists to Visibility Graphs: A Methodology for the Analysis of Architectural Space,” Environment and Planning B: Planning and Design 28(1), 2001, pp.103–121, DOI: [10.1068/b2684](https://doi.org/10.1068/b2684).** Original-source check: [official UCL PDF](https://discovery.ucl.ac.uk/id/eprint/160/1/turner-doxa-osullivan-penn-2001.pdf), pp.103–104. Hillier and Hanson are cited prior theorists, not authors of this paper.

The abstract defines an isovist as the area directly visible from a location, shows how isovists generate mutual-visibility graphs, and says that graph-based analysis describes local and global configuration with accessibility and visibility; it relates these properties to perception, way-finding, movement, and use.

**Supported architectural meaning:** the whole-space arrangement of groups has relational consequences that are not captured by distance to a structural axis. Two layouts with identical bay-distance summaries can have different visibility, circulation, or use because the group-to-group configuration differs.

**Concrete counterexamples:**

- Two groups can be equally close to their bay axes while one blocks the only visible route or creates a dead-end path.
- A staggered set of groups can improve mutual visibility and movement while reducing axis-centering.
- A symmetric arrangement can still create poor access if doors, obstacles, or room edges break the usable path.

**Algorithm implication (inference):** preserve group-to-group arrangement as a distinct descriptive layer. If circulation/function is later added, use explicit visibility/path/clearance evidence rather than treating grid conformity as a proxy.

### 5. Symmetry and visual order have mixed, context-dependent effects

**Michael W. Mehaffy, “The Impacts of Symmetry in Architecture and Urbanism: Toward a New Research Agenda,” Buildings 10(12), 2020, article 249, DOI: [10.3390/buildings10120249](https://doi.org/10.3390/buildings10120249), open access.** Original-source check: [official MDPI PDF](https://mdpi-res.com/d_attachment/buildings/buildings-10-00249/article_deploy/buildings-10-00249.pdf), pp.1–2. Salingaros is discussed in the article, not listed as coauthor.

The article's abstract says the contemporary application of symmetry theories in architecture is immature. It contrasts reported benefits of natural environments with deleterious effects in many built environments and says the responsible geometric factors remain uncertain. The earlier paraphrase replacing those environments with “natural symmetry” versus built symmetry is withdrawn; that stronger claim is not established by the abstract.

**Supported research meaning:** symmetry is not a settled universal quality rule in built environments; even the review calls for a research agenda and unresolved geometric explanations.

**Algorithm implication (inference):** repeated, symmetric, or staggered group organizations may be retained as descriptive pattern observations. No one should be promoted to a universal “better” result, and no fixed 0–1 symmetry/alignment score should be presented as accepted architectural truth.

### 6. Canonical free-plan precedent intentionally separates structure from interior distribution

**Fondation Le Corbusier, “Le Corbusier and Pierre Jeanneret: the Villa Savoye, 1928–1931,” official project record: [fondationlecorbusier.fr](https://www.fondationlecorbusier.fr/en/work-architecture/achievements-villa-savoye-and-gardeners-lodge-poissy-france-1928-1931/).** The related official “Corbusean vocabulary” page states that the Dom-Ino post/slab structure removes load-bearing walls, freeing the horizontal layout and facades; it describes the free plan as allowing freedom of interior arrangement and independent distribution.

**Supported architectural meaning:** a structurally regular frame can intentionally permit non-identical interior arrangements. A group’s distance from an axis, or whether it is centered in a bay, cannot be treated as an intrinsic measure of design success.

**Algorithm implication (inference):** use the actual finite grid as a reference field and retain the complete group’s local placement evidence, while allowing the relation to remain descriptive/partial/unknown when geometry or reference applicability is unresolved. Do not add a nearest-axis fallback or infer interior directions from bay boundaries.

## Answer to the scalar question

I found **no accepted architectural scalar 0–1** that claims to measure the complete relation “all indivisible furniture groups, their individual locations, and their group-to-group arrangement against the actual finite structural bays.” The closest sources are:

- structural-grid studies describing repetition/order and distinct spaces;
- open-building theory separating support from infill/furniture;
- furniture-layout systems optimizing explicit density/function guidelines;
- spatial-configuration methods measuring visibility/accessibility/movement;
- symmetry reviews reporting mixed effects and unresolved geometric causes.

Those sources support a **multi-channel descriptive evidence contract**, not a canonical scalar. A scalar can exist later only as a declared, purpose-specific model whose target (e.g., circulation, bay regularity, or a user-selected guideline) and calibration are explicit. It should not be introduced as “architectural quality” or “grid relation” by default.

## Bounded acceptance/design recommendation

Accept the following as the smallest source-consistent design:

- Whole furniture group remains the indivisible observation unit.
- One established applicable finite Grid is the reference for the whole group; source applicability and geometry status remain explicit.
- Publish per-cell occupied-area shares and source-identified local distances/ratios to actual finite axes/boundaries; retain validity and coverage independently.
- Publish group-to-group arrangement evidence separately when available (e.g., pair distances, adjacency, visibility/path or explicit pattern descriptors); do not replace it with mean axis-distance imbalance.
- Treat repeated, symmetric, centered, and staggered organizations as observations or named patterns, not as universal goodness.
- Keep direction D separate from position/distribution; do not infer direction from bay boundaries.
- Do not aggregate distances from different reference pairs into one signed group average; equal distances do not establish centering.
- Do not classify an unestablished remainder as outside versus missing without finite-reference evidence.
- Keep raw relation facts and status/coverage for future task-specific interpretation; no default 0–1 score is justified by the reviewed sources.

**Skipped/check limits:** I did not claim exhaustive architectural literature coverage, real-world validation, or a calibrated scalar. Merrell’s ACM paper is paywalled; the DOI and indexed abstract were checked, while the full text was not reproduced. Structural-grid and free-plan claims are supported by the cited repository/official institutional records; algorithm implications are explicitly marked as inference.
