"""Bind a full IFC source to the shared isovist surfaces in world metres."""

from collections import defaultdict
from dataclasses import replace

import numpy as np

from .ifc_analysis_geometry import (
    MEMBER_SELECTION, _identity_context, analysis_owner_counts, check_analysis_owner, read_selected_analysis,
)
from .ifc_bonsai import (
    _is_scene_product, _native_container_type_facts, _native_group_records, _native_length_unit,
    _native_om_properties, _native_property_definition_sources, _native_property_value,
    _native_source_id, _native_world_transform,
)

if '.' in __package__:
    from ..features.isovist_scene import IsovistScene, Part, SceneCoverageDeclaration
    from ..features.substitute_contract import load_substitute_registry, resolve_substitute_contract
else:
    from features.isovist_scene import IsovistScene, Part, SceneCoverageDeclaration
    from features.substitute_contract import load_substitute_registry, resolve_substitute_contract


def _direct_view_optics(*, role, materials, aspect=None, conflict=None):
    """Map bound IFC material facts to the scene's neutral optical categories."""
    if conflict:
        return 'unknown', conflict
    if aspect in ('lining', 'framing'):
        return 'opaque', 'frame'
    if aspect == 'glazing':
        return 'glass', 'glazing_constituent'
    # A single whole-window association can describe the frame alone.
    if role in ('window', 'curtain_wall'):
        return 'unknown', 'unresolved_frame_and_glazing'
    # Glass wool and glass fibre are not panes. Accept an explicit material
    # class or name, never a substring of an unrelated product description.
    glazing = {'glass', 'glazing', '玻璃', 'clear glass', '透明玻璃'}
    glass = [any((value or '').strip().casefold() in glazing for value in (name, category))
             for _, name, category in materials]
    if any(glass):
        if role == 'door' or not all(glass):
            return 'unknown', 'unresolved_material_parts'
        return 'glass', 'glass_material'
    return 'opaque', 'physical_surface'


def _representations(product, name):
    """Do not let the geometry kernel silently choose another representation."""
    return tuple(rep for rep in getattr(product.Representation, 'Representations', ())
                 if rep.RepresentationIdentifier == name)


def _wall_status(product, boundary):
    """Resolve occurrence, inherited property and reliable boundary evidence in order."""
    facts = defaultdict(list)
    for pset, scope, _ in _native_property_definition_sources(product, 'Pset_WallCommon'):
        for prop in pset.HasProperties:
            if prop.Name == 'IsExternal':
                facts[scope].append(_native_property_value(prop))
    for scope in ('occurrence', 'type'):
        values = facts[scope]
        if values:
            if all(type(v) is bool and v is values[0] for v in values):
                return values[0], scope
            return None, 'conflicting_wall_property'
    if type(boundary) is bool:
        return boundary, 'boundary_source'
    return None, 'missing_wall_classification'


def _material_facts(product, item_id):
    """Bind constituent names to actual item IDs, ignoring rendering styles."""
    from ifcopenshell.util.element import get_materials

    # The standard helper returns only the first association. Detect conflicting
    # assignments at the winning scope before expanding a material set.
    assignments = [r.RelatingMaterial for r in product.HasAssociations if r.is_a('IfcRelAssociatesMaterial')]
    if not assignments:
        assignments = [r.RelatingMaterial for t in product.IsTypedBy for r in t.RelatingType.HasAssociations
                       if r.is_a('IfcRelAssociatesMaterial')]
    if not assignments:
        return (), None, None
    if len(assignments) != 1:
        return tuple((f'ifc-material:{_native_source_id(m)}', m.Name, m.Category)
                     for m in assignments if m.is_a('IfcMaterial')), None, 'conflicting_material_assignments'
    selection, = assignments
    aspect = conflict = None
    materials = get_materials(product)
    if selection.is_a('IfcMaterialConstituentSet'):
        aspects = {a.Name.strip().casefold() for a in product.Representation.HasShapeAspects if a.Name
                   for rep in a.ShapeRepresentations for item in rep.Items if item.id() == item_id}
        matches = [c for c in selection.MaterialConstituents or ()
                   if c.Name and c.Name.strip().casefold() in aspects]
        if len(aspects) == len(matches) == 1:
            aspect = next(iter(aspects))
            materials = [matches[0].Material]
        else:
            conflict = 'unresolved_constituent_binding'
    facts = tuple((f'ifc-material:{_native_source_id(m)}', m.Name, m.Category) for m in materials if m)
    if len(facts) != len(materials):
        conflict = 'missing_constituent_material'
    return facts, aspect, conflict


def _analysis_items(product, source_id, representation, scale, transform, registry, settings):
    """Check the authored owner and operation before transporting exact member triangles."""
    props = _native_om_properties(product)[0].get('OM_AnalysisRepresentation', {})
    # The Rhino exporter stores the source instance ID in both this OM field
    # and Tag. The IFC product's GlobalId remains the actual group reference.
    owner = props.get('OM_SourceGlobalId')
    if owner is not None and owner not in (product.GlobalId, product.Tag):
        raise ValueError('conflicting_analysis_owner')
    operation = registry['operations']['isovist']
    binding = {
        'source_object_id': source_id, 'substitute_id': source_id + ':analysis',
        'consumer': operation['consumer'], 'representation_identifier': representation.RepresentationIdentifier,
        'substitute_kind': props.get('OM_SubstituteKind', operation['substitute_kind']),
        'analysis_role': props.get('OM_AnalysisRole', operation['input']),
        'provenance': {'representation_identifier': 'Analysis', 'source_global_id': product.GlobalId,
                       'tag': product.Tag, 'authored_properties': props},
    }
    match = resolve_substitute_contract(binding, 'isovist', registry)
    if match['status'] != 'accepted':
        raise ValueError(match['reason_code'])
    # Preserve exact source triangle accounting on the project's Rhino export.
    # Other authored 3D representations can use the same explicit selection.
    if not all(item.is_a('IfcPolygonalFaceSet') for item in representation.Items):
        for item, triangles, audit in _surface_items(product, representation, settings, scale, transform):
            yield item, triangles, {'binding': binding, **audit}
        return
    meshes, records, failures, _, _, complete = read_selected_analysis(
        product, source_id=source_id, length_scale=scale, world_transform=transform)
    if not complete:
        raise ValueError(failures[0]['detail'])
    for item, mesh, record in zip(representation.Items, meshes, records, strict=True):
        triangles = np.asarray(mesh.vertices)[np.asarray(mesh.triangle_indices)]
        yield item.id(), triangles, {'binding': binding, 'surface_accounting': record['surface_accounting']}


def _direct_faces(item, scale, transform):
    """Keep authored triangle order and avoid remeshing existing source faces."""
    if item.is_a('IfcPolygonalFaceSet'):
        # Only a triangular outer loop can take this path. Polygons and holes
        # need the geometry kernel's triangulation and item attribution.
        indices = []
        for face in item.Faces:
            if len(face) != 1 or len(row := face.CoordIndex) != 3:
                return None
            indices.append(row)
    elif item.is_a('IfcTriangulatedFaceSet'):
        indices = item.CoordIndex
    else:
        return None
    if item.PnIndex is not None:
        return None
    local = np.asarray(item.Coordinates.CoordList, dtype=float) * scale
    faces = np.asarray(indices, dtype=np.int64) - 1
    if not len(faces) or faces.min() < 0 or faces.max() >= len(local):
        raise ValueError('invalid_source_indices')
    matrix = np.asarray(transform)
    world = local @ matrix[:3, :3].T + matrix[:3, 3]
    return world[faces]


def _surface_items(product, representation, settings, scale, transform):
    """Use one world-SI result per selected representation, subtracting native openings once."""
    import ifcopenshell.geom as geom
    from ifcopenshell.util.shape import get_faces, get_faces_representation_item_ids, get_vertices

    _identity_context(representation)
    if not getattr(product, 'HasOpenings', ()) and representation.Items:
        direct = [(i.id(), _direct_faces(i, scale, transform)) for i in representation.Items]
        if all(t is not None for _, t in direct):
            for item, triangles in direct:
                yield item, triangles, {'face_order': 'source', 'opening_subtraction': 'no_void_relations'}
            return

    shape = geom.create_shape(settings, product, representation)
    geometry = shape.geometry
    vertices, faces = get_vertices(geometry), get_faces(geometry)
    items = get_faces_representation_item_ids(geometry)
    if not len(faces) or len(items) != len(faces) or faces.min() < 0 or faces.max() >= len(vertices):
        raise ValueError('invalid_body_faces')
    for item_id in np.unique(items):
        indices = np.flatnonzero(items == item_id)
        # These are indices into the single native Body result, not material
        # indices. Preserve their order to resolve a subsequent ray hit.
        yield int(item_id), vertices[faces[indices]], {
            'geometry_id': geometry.id, 'disable_opening_subtractions': False,
            'face_indices': None if len(indices) == len(faces) else tuple(map(int, indices)),
        }


def _qualified_native_bounds(product, name, scale, source):
    """Return a conservative world AABB only for fully readable native tessellations."""
    try:
        reps = _representations(product, name)
        if len(reps) != 1 or not reps[0].Items:
            return None
        # Bounds are useful only when the selected representation's coordinate
        # context is qualified by the same identity-WCS contract as its reader.
        _identity_context(reps[0])
        transform, error = _native_world_transform(product, scale, source)
        if error is not None:
            return None
        matrix = np.asarray(transform, dtype=float)
        if matrix.shape != (4, 4) or not np.isfinite(matrix).all():
            return None
        points = []
        for item in reps[0].Items:
            if not item.is_a('IfcPolygonalFaceSet') and not item.is_a('IfcTriangulatedFaceSet'):
                return None
            # Validate every face index before using any coordinates as a bound.
            with np.errstate(over='ignore', invalid='ignore'):
                triangles = _direct_faces(item, scale, matrix)
                if triangles is None or not np.isfinite(triangles).all():
                    return None
                cross = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
                if not np.isfinite(cross).all() or not np.any(cross):
                    return None
                points.append(triangles.reshape(-1, 3))
        world = np.concatenate(points)
        if not np.isfinite(world).all():
            return None
        return tuple(map(float, world.min(axis=0))), tuple(map(float, world.max(axis=0)))
    except Exception:
        # Failed optional localization must leave the missing source unbounded.
        return None


def _parts(product, source, name, scale, settings, registry, wall, opening_conflict):
    """Tie one representation's local faces to their source placement and material evidence."""
    reps = _representations(product, name)
    if len(reps) != 1:
        raise ValueError(('missing_' if not reps else 'ambiguous_') + name)
    rep, = reps
    transform, error = _native_world_transform(product, scale, source)
    if error is not None:
        raise ValueError('invalid_placement')
    type_id = _native_container_type_facts(product)[2]
    role = next((role for cls, role in [('IfcWindow', 'window'), ('IfcCurtainWall', 'curtain_wall'),
                                        ('IfcDoor', 'door')] if product.is_a(cls)), 'solid')
    if name == 'Analysis':
        items = _analysis_items(product, source, rep, scale, transform, registry, settings)
    else:
        items = _surface_items(product, rep, settings, scale, transform)
    for item, triangles, audit in items:
        materials, aspect, conflict = _material_facts(product, item)
        if wall and wall[0] is None:
            conflict = wall[1]
        if opening_conflict:
            conflict = 'unverified_opening_geometry'
        optics, reason = _direct_view_optics(role=role, materials=materials, aspect=aspect, conflict=conflict)
        yield Part(source, f'{source}/ifc-step:{item}', triangles, optics,
                   material_ids=tuple(m[0] for m in materials), type_id=type_id, representation=name,
                   reason=reason, provenance={
                       'source_global_id': product.GlobalId, 'product_id': product.id(), 'class': product.is_a(),
                       'representation_id': rep.id(), 'item_id': item, 'scale_to_metres': scale,
                       'world_transform': transform, 'wall_external': wall, 'shape_aspect': aspect,
                       'materials': materials, **audit})


def _isovist_registry():
    """Reject an inconsistent scene-wide selector before reading product-specific overrides."""
    registry = load_substitute_registry()
    operation = registry['operations']['isovist']
    if (operation['geometry_query'] != 'world_triangles' or operation['fallback'] != 'unresolved'
            or operation['consumer'] != 'isovist'):
        raise ValueError('invalid_isovist_selection_policy')
    for contract in registry['contracts'].values():
        identifiers = contract.get('accepted_representation_identifiers') or (
            contract.get('accepted_representation_identifier'),)
        if (contract['consumer'] == 'isovist' and 'Analysis' in identifiers
                and operation['input'] in contract['accepted_analysis_role']
                and operation['substitute_kind'] in contract['accepted_substitute_kind']):
            return registry
    raise ValueError('invalid_isovist_selection_policy')


def _member_parts(product, source, scale, settings, registry, wall, unverified, owners, source_sha256):
    """Select one complete product once for both its target and its blocker role."""
    rejected = None
    for name in ('Analysis', 'Body'):
        try:
            if name == 'Analysis':
                check_analysis_owner(product, owners)
            # Materialize before committing any one part. A failed second item
            # invalidates the entire selection, including its first item.
            parts = tuple(_parts(product, source, name, scale, settings, registry, wall, unverified))
            if not parts or len({part.part_id for part in parts}) != len(parts):
                raise ValueError(f'empty_or_duplicate_{name}_parts')
            rep, = _representations(product, name)
            if not any(item.is_a('IfcMappedItem') for item in rep.Items):
                if {item.id() for item in rep.Items} != {p.provenance['item_id'] for p in parts}:
                    raise ValueError(f'incomplete_{name}_items')
        except Exception as error:
            if name == 'Body':
                raise ValueError(f'Analysis: {rejected}; Body: {error}') from error
            rejected = str(error) or type(error).__name__
            continue
        return tuple(replace(part, provenance={**part.provenance, 'selection_policy': MEMBER_SELECTION,
                                               'source_sha256': source_sha256, 'rejected_analysis': rejected})
                     for part in parts)


def build_isovist_scene(model, groups, *, wall_external=None, source_scope_identity=None,
                        world_frame_identity=None, coverage=None, member_body_fallback=False, source_sha256=None):
    """Read full IFC geometry, limiting only publication to admitted original groups.

    ``groups`` maps original group IDs to member refs (bare GUID or ifc-object:GUID).
    ``wall_external`` accepts only prequalified boundary bindings keyed by wall ref.
    ``member_body_fallback`` opts into the preflight selection policy for all
    furniture, including groups outside the target set that may still block rays.
    Scope/frame identities and coverage are opaque caller-owned evidence; this adapter
    does not infer scene completeness from IFC extents or object counts.
    """
    import ifcopenshell.geom as geom

    identities = (source_scope_identity, world_frame_identity)
    if any(value is not None for value in identities) and any(
        not isinstance(value, str) or not value.strip() for value in identities
    ):
        raise ValueError('source-scope and world-frame identities must be supplied together')
    if coverage is not None and not isinstance(coverage, SceneCoverageDeclaration):
        raise TypeError('coverage must be a SceneCoverageDeclaration or None')
    projects = model.by_type('IfcProject')
    if len(projects) != 1 or len([unit for unit in getattr(projects[0].UnitsInContext, 'Units', ())
                                  if getattr(unit, 'UnitType', None) == 'LENGTHUNIT']) != 1:
        raise ValueError('isovist requires one project with exactly one declared IFC length unit')
    _, scale, declared, _ = _native_length_unit(model)
    if not declared:
        raise ValueError('isovist requires a declared IFC length unit')
    groups = {group: tuple(ids) for group, ids in groups.items()}
    if len({ref.startswith('ifc-object:') for ids in groups.values() for ref in ids}) > 1:
        raise ValueError('mixed member identity conventions')
    aliases = {ref.removeprefix('ifc-object:'): ref for ids in groups.values() for ref in ids}
    prefix = 'ifc-object:' if any(v.startswith('ifc-object:') for v in aliases.values()) else ''

    def reference(product):
        """Use one naming convention for all products, including non-target blockers."""
        guid = product.GlobalId
        if not isinstance(guid, str) or not guid.strip():
            raise ValueError('missing stable product GlobalId')
        return aliases.get(guid, prefix + guid)

    # The admission filter affects which groups are reported, never which physical
    # objects outside a concavity can intercept a finite segment.
    members = set(aliases) | {ref.removeprefix('ifc-object:') for group in _native_group_records(model)
                              if group.group_role == 'furniture_group' for ref in group.member_refs}
    boundary = {key.removeprefix('ifc-object:'): value for key, value in (wall_external or {}).items()}
    if len(boundary) != len(wall_external or {}) or any(type(value) is not bool for value in boundary.values()):
        raise ValueError('ambiguous external wall binding')
    # An unidentified host cannot be quarantined. Defer the void's own reads
    # until a host is known so a broken opening can be charged to that product.
    voids = defaultdict(list)
    opening_hosts = defaultdict(list)
    broken_voids = {}
    for void in model.by_type('IfcRelVoidsElement'):
        host = reference(void.RelatingBuildingElement)
        voids[host].append(void)
        try:
            opening_hosts[reference(void.RelatedOpeningElement)].append(host)
        except Exception as error:
            broken_voids[host] = error
    settings = geom.settings()
    settings.set('use-world-coords', True)
    settings.set('disable-opening-subtractions', False)
    registry = _isovist_registry()
    if type(member_body_fallback) is not bool:
        raise TypeError('member_body_fallback must be boolean')

    # Resolve stable identity before type inspection so a malformed product can
    # be isolated without guessing which source its missing geometry belongs to.
    products, classification_failures, identities = {}, {}, {}
    inventory = model.by_type('IfcProduct')
    for product in inventory:
        source = reference(product)
        if source in identities:
            raise ValueError(f'duplicate product GlobalId: {product.GlobalId}')
        identities[source] = product.GlobalId
        try:
            if _is_scene_product(product):
                products[source] = product
        except Exception as error:
            # An unreadable type cannot prove that the product is irrelevant to
            # sight. Keep it as a missing source with conservative bounds.
            products[source] = product
            classification_failures[source] = error

    owners = analysis_owner_counts(inventory) if member_body_fallback else None
    parts, excluded, missing, openings, missing_bounds = [], {}, {}, {}, {}
    seen = set()
    for source, product in products.items():
        guid = identities[source]
        name = 'Analysis' if guid in members else 'Body'
        if source in classification_failures:
            error = classification_failures[source]
            seen.add(guid)
            missing[source] = f'product_read_failed:{type(error).__name__}:{error}'
            bounds = _qualified_native_bounds(product, name, scale, source)
            if bounds is not None:
                missing_bounds[source] = bounds
            continue
        try:
            # Classification happens after stable identity is known, so a bad
            # per-product type read can be isolated to this source.
            if product.is_a('IfcFeatureElementSubtraction') or product.is_a('IfcVirtualElement'):
                continue
            if source in broken_voids:
                raise broken_voids[source]
            unverified = False
            for void in voids.get(source, ()):
                opening = void.RelatedOpeningElement
                if len(opening_hosts[reference(opening)]) != 1 or len(opening.HasFillings) > 1:
                    # A cut through the wrong host can create empty space that
                    # no optical rule on the remaining faces will ever detect.
                    raise ValueError('conflicting_opening_relationships:' + reference(opening))
                fills = tuple(reference(rel.RelatedBuildingElement) for rel in opening.HasFillings)
                openings[reference(opening)] = (source, fills)
                if len(_representations(opening, 'Body')) != 1:
                    unverified = True
            if product.is_a('IfcBuildingElementProxy') and 'OM_AnalysisProxy' in _native_om_properties(product)[0]:
                continue
            seen.add(guid)
            wall = _wall_status(product, boundary.get(guid)) if product.is_a('IfcWall') else None
            if wall and wall[0] is True:
                excluded[source] = 'external_boundary_excluded:' + wall[1]
                continue
            # An aggregate without its own geometry is represented by the child elements.
            if name == 'Body' and product.Representation is None and product.IsDecomposedBy:
                continue
            # Publish only complete products, even if a later item fails to decode.
            if name == 'Analysis' and member_body_fallback:
                selected = _member_parts(product, source, scale, settings, registry, wall, unverified,
                                         owners, source_sha256)
            else:
                selected = tuple(_parts(product, source, name, scale, settings, registry, wall, unverified))
                if member_body_fallback and not selected:
                    raise ValueError('empty_body_geometry')
            parts.extend(selected)
        except Exception as error:
            # IFC and geometry kernels may raise different exception classes for
            # malformed products. Keep that failure at its stable source boundary;
            # scene-wide identity and unit failures occur before this loop.
            missing[source] = f'product_read_failed:{type(error).__name__}:{error}'
            # A failed alternative may extend beyond the rejected substitute.
            bounds = (None if member_body_fallback and name == 'Analysis' else
                      _qualified_native_bounds(product, name, scale, source))
            if bounds is not None:
                missing_bounds[source] = bounds
    for guid in members - seen:
        missing.setdefault(aliases.get(guid, prefix + guid), 'missing_member_product')
    return IsovistScene(tuple(parts), groups, missing, excluded, openings, missing_bounds,
                        source_scope_identity, world_frame_identity, coverage)
