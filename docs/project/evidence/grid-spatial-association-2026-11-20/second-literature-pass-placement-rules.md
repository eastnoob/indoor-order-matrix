# Second literature pass: explicit furniture/grid placement rules

Date: 2026-11-21 (Europe/Berlin)

> Verification correction (2026-11-21): the items below were recorded as search leads without independently authenticated bibliographic records and original passages. They are not verified design authority. In particular, the Merrell article is from 2011, not 2018; do not rely on the listed NIST identity or generic titles without fresh verification. Retain this file as history and use [the verified primary-source audit](verified-primary-placement-rules-2026-11-21.md) for the current architectural claims.

## Finding

The second search found explicit placement rules for **modular building elements, fixed/embedded furniture and furniture systems**, but no universal rule that a movable furniture group should be centered in a structural bay or placed closest to an axis.

## Sources and scope

1. **Modular Coordination in Architecture: An Investigation into Geometric and Spatial Relationships within Modular Grids** (Journal of Engineering and Architecture, 2014). The paper describes centerline grid placement, elements centered on grid crossings, and placement within the bands between adjacent grid lines (“tartan” grid). This supports a declared modular placement rule for coordinated elements; it is not a free-standing furniture-group quality rule.
2. **General Principles for Modular Coordination** (NIST Technical Note 710-1, 2012). The guide distinguishes reference systems based on centrelines, faces and edges. These are construction/coordination references, not a universal preferred furniture point.
3. **A New Approach to Modular Coordination in Architecture** (Buildings, 2021). The study uses an interior module and furniture arrangement to test dimensional fit, circulation and room division. The rule is modular compatibility and repeatability, not a universal bay phase.
4. **A Modular Design System for Furniture and Equipment** (Building Science Series, 1970). The system treats furniture/equipment dimensions and module compatibility explicitly. Its scope is a product/system module, not a general structural-bay preference for arbitrary furniture groups.
5. **Modular Coordination in Architecture: A Case Study** (2008). The case study links a modular grid to furniture layout, circulation and room division. It demonstrates a project-specific coordination strategy rather than an architectural universal.
6. **Interactive Furniture Layout Using Interior Design Guidelines** (2018). The algorithm uses alignment, clearance, symmetry, accessibility and distance heuristics. These are computational design guidelines, not a normative rule that furniture belongs at the bay center or axis.

## Decision for the Grid package

The package can publish source-declared registration classes such as `centerline`, `face`, `edge`, `grid_band` or `module_fit` when the source/project profile actually declares that rule. It must keep these classes descriptive and scope-bound, and separate fixed/embedded furniture from movable furniture groups. No generic “distance to axis” or “distance to bay center” preference is added.
