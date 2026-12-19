"""Bind a full IFC source to the shared isovist surfaces in world metres."""

from collections import defaultdict

import numpy as np

from .ifc_analysis_geometry import _identity_context, read_selected_analysis
from .ifc_bonsai import (
    _native_container_type_facts, _native_group_records, _native_length_unit,
    _native_om_properties, _native_property_definition_sources, _native_property_value,
    _native_source_id, _native_world_transform,
)

if '.' in __package__:
    from ..features.isovist_scene import IsovistScene, Part, direct_view_optics
    from ..features.substitute_contract import load_substitute_registry, resolve_substitute_contract
else:
    from features.isovist_scene import IsovistScene, Part, direct_view_optics
    from features.substitute_contract import load_substitute_registry, resolve_substitute_contract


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
        optics, reason = direct_view_optics(role=role, materials=materials, aspect=aspect, conflict=conflict)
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


def build_isovist_scene(model, groups, *, wall_external=None):
    """Read full IFC geometry, limiting only publication to admitted original groups.

    ``groups`` maps original group IDs to member refs (bare GUID or ifc-object:GUID).
    ``wall_external`` accepts only prequalified boundary bindings keyed by wall ref.
    """
    import ifcopenshell.geom as geom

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
    for void in model.by_type('IfcRelVoidsElement'):
        voids[reference(void.RelatingBuildingElement)].append(void)
    settings = geom.settings()
    settings.set('use-world-coords', True)
    settings.set('disable-opening-subtractions', False)
    registry = _isovist_registry()

    # Validate identity before any product can be skipped or marked missing.
    products = {}
    for product in model.by_type('IfcProduct'):
        if not (product.is_a('IfcElement') or product.is_a('IfcProxy')):
            continue
        source = reference(product)
        if source in products:
            raise ValueError(f'duplicate product GlobalId: {product.GlobalId}')
        products[source] = product

    parts, excluded, missing, openings = [], {}, {}, {}
    seen = set()
    for source, product in products.items():
        if product.is_a('IfcFeatureElementSubtraction') or product.is_a('IfcVirtualElement'):
            continue
        guid = product.GlobalId
        try:
            unverified = False
            for void in voids.get(source, ()):
                opening = void.RelatedOpeningElement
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
            name = 'Analysis' if guid in members else 'Body'
            # An aggregate without its own geometry is represented by the child elements.
            if name == 'Body' and product.Representation is None and product.IsDecomposedBy:
                continue
            # Publish only complete products, even if a later item fails to decode.
            selected = tuple(_parts(product, source, name, scale, settings, registry, wall, unverified))
            parts.extend(selected)
        except (ValueError, RuntimeError, TypeError, AttributeError, OverflowError, KeyError, IndexError) as error:
            missing[source] = f'product_read_failed:{type(error).__name__}:{error}'
    for guid in members - seen:
        missing.setdefault(aliases.get(guid, prefix + guid), 'missing_member_product')
    return IsovistScene(tuple(parts), groups, missing, excluded, openings)
