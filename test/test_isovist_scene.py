"""Exercise the source-facing isovist contract on authored IFC4 geometry."""

import numpy as np
import pytest

ifc = pytest.importorskip('ifcopenshell')
from ifcopenshell.api.context import add_context
from ifcopenshell.api.geometry import add_mesh_representation, assign_representation, edit_object_placement
from ifcopenshell.api.root import create_entity
from ifcopenshell.api.unit import add_si_unit, assign_unit

from adapters import ifc_isovist
from adapters.ifc_isovist import build_isovist_scene
from features.isovist_scene import IsovistScene, Part, SceneCoverageDeclaration


@pytest.fixture
def model():
    """Use millimetres to detect double scaling of world coordinates."""
    file = ifc.file(schema='IFC4')
    create_entity(file, ifc_class='IfcProject')
    assign_unit(file, units=[add_si_unit(file, unit_type='LENGTHUNIT', prefix='MILLI')])
    root = add_context(file, context_type='Model')
    for key in ('Body', 'Analysis'):
        add_context(file, context_type='Model', context_identifier=key, target_view='MODEL_VIEW', parent=root)
    return file


def _mesh(file, product, *xs, representation='Body'):
    """Place one vertical triangle per item, independent of its plan projection."""
    context = next(c for c in file.by_type('IfcGeometricRepresentationSubContext')
                   if c.ContextIdentifier == representation)
    rep = add_mesh_representation(file, context=context,
                                  vertices=[[(x, 0., 0.), (x, 1., 0.), (x, 0., 2.)] for x in xs],
                                  faces=[[[0, 1, 2]] for _ in xs])
    assign_representation(file, product=product, representation=rep)
    return rep


def _property(file, product, name, key, value):
    """Attach a typed property to an occurrence or its IFC type."""
    kind = 'IfcBoolean' if isinstance(value, bool) else 'IfcLabel'
    prop = file.createIfcPropertySingleValue(Name=key, NominalValue=file.create_entity(kind, value))
    pset = file.createIfcPropertySet(GlobalId=ifc.guid.new(), Name=name, HasProperties=[prop])
    if product.is_a('IfcTypeObject'):
        product.HasPropertySets = [pset]
    else:
        file.createIfcRelDefinesByProperties(RelatedObjects=[product], RelatingPropertyDefinition=pset)


def test_shared_members_use_once_in_world_metres_and_preserve_gaps(model):
    """The origin, placement and item are all needed to recover a surface point."""
    chair = create_entity(model, ifc_class='IfcFurniture')
    chair.Tag = 'source:17'
    _property(model, chair, 'OM_AnalysisRepresentation', 'OM_SourceGlobalId', chair.Tag)
    _mesh(model, chair, 9.)
    rep = _mesh(model, chair, 0., 2., representation='Analysis')
    edit_object_placement(model, product=chair, matrix=np.array([
        [0., -1., 0., 4.], [1., 0., 0., 5.], [0., 0., 1., 1.], [0., 0., 0., 1.]]))
    other = create_entity(model, ifc_class='IfcFurniture')
    _mesh(model, other, 12.)
    _mesh(model, other, 14., representation='Analysis')
    key = 'ifc-object:' + chair.GlobalId
    with pytest.raises(ValueError, match='mixed member identity'):
        build_isovist_scene(model, {'first': (chair.GlobalId,), 'second': (key,)})
    groups = {'A': (key,), 'B': (key,)}
    scene = build_isovist_scene(model, groups)
    assert scene.groups == groups and not scene.missing
    a, b = sorted((p for p in scene.parts if p.source_id == key), key=lambda p: p.triangles[0, 0, 1])
    assert all(p.representation == 'Analysis' and p.optics == 'opaque' for p in (a, b))
    assert a.provenance['item_id'] == rep.Items[0].id()
    assert a.provenance['source_global_id'] == chair.GlobalId
    assert a.triangles.dtype == np.float64 and not a.triangles.flags.writeable
    np.testing.assert_allclose(a.triangles, [[[4., 5., 1.], [3., 5., 1.], [4., 5., 3.]]], atol=1e-12)
    np.testing.assert_allclose(b.triangles, a.triangles + [0., 2., 0.], atol=1e-12)
    blocker, = [p for p in scene.parts if p.source_id != key]
    assert blocker.representation == 'Body' and blocker.triangles[0, 0, 0] == 12.


@pytest.mark.parametrize('failure', ['missing', 'contradictory', 'duplicate'])
def test_no_member_body_fallback(model, failure):
    """An unreliable member remains in both the target and missing-source ledgers."""
    chair = create_entity(model, ifc_class='IfcFurniture')
    _mesh(model, chair, 0.)
    if failure != 'missing':
        _mesh(model, chair, 1., representation='Analysis')
        if failure == 'duplicate':
            _mesh(model, chair, 2., representation='Analysis')
        else:
            _property(model, chair, 'OM_AnalysisRepresentation', 'OM_SourceGlobalId', 'wrong-owner')
    scene = build_isovist_scene(model, {'A': (chair.GlobalId,)})
    assert scene.groups['A'] == (chair.GlobalId,) and chair.GlobalId in scene.missing
    assert not scene.parts


@pytest.mark.parametrize('kind, reader, failure', [
    ('IfcBuildingElementProxy', '_native_om_properties', KeyError),
    ('IfcWall', '_wall_status', IndexError),
    ('IfcPlate', '_material_facts', KeyError),
    ('IfcPlate', '_material_facts', ZeroDivisionError),
])
def test_product_read_failure_keeps_other_products(model, monkeypatch, kind, reader, failure):
    """A bad occurrence must neither hide its valid neighbor nor leak a partial mesh."""
    damaged = create_entity(model, ifc_class=kind)
    rep = _mesh(model, damaged, 1., 2.)
    valid = create_entity(model, ifc_class='IfcPlate')
    _mesh(model, valid, 3.)
    original = getattr(ifc_isovist, reader)

    def read(product, *args):
        """Fail on the second item for surface reads, after one triangle has been yielded."""
        if product == damaged and (reader != '_material_facts' or args[0] == rep.Items[1].id()):
            raise failure('broken occurrence')
        return original(product, *args)

    monkeypatch.setattr(ifc_isovist, reader, read)
    # Proxy preflight fails before member admission. The later missing-member
    # audit must not replace its more specific cause or lose the selected prefix.
    prefix = 'ifc-object:' if kind == 'IfcBuildingElementProxy' else ''
    key = prefix + damaged.GlobalId
    scene = build_isovist_scene(model, {'target': (key,)} if prefix else {})
    assert {p.source_id for p in scene.parts} == {prefix + valid.GlobalId}
    assert set(scene.missing) == {key}
    reason = scene.missing[key]
    assert reason.startswith(f'product_read_failed:{failure.__name__}:')
    assert 'broken occurrence' in reason
    if failure is ZeroDivisionError:
        assert scene.missing_bounds[key] == ((1., 0., 0.), (2., 1., 2.))
        from features.isovist_visibility import Visibility
        sight = Visibility(scene)
        outside, crossing = sight.segments([[1., 2., 1.], [0., 0.5, 0.5]],
                                           [[2., 2., 1.], [2.5, 0.5, 0.5]])
        # The adapter has no completeness evidence for this IFC scene. Preserve
        # that uncertainty while verifying the failed source is spatially localized.
        assert outside['status'] == 'unknown'
        assert outside['reason'] == 'scene_coverage_unproven'
        assert outside['affecting_sources'] == []
        assert crossing['status'] == 'unknown'
        assert crossing['reason'] == 'missing_geometry'
        assert crossing['affecting_sources'] == [key]


def test_duplicate_product_identity_precedes_proxy_exclusion(model):
    """A marked analysis proxy cannot hide a collision in source identity."""
    proxy = create_entity(model, ifc_class='IfcBuildingElementProxy')
    _property(model, proxy, 'OM_AnalysisProxy', 'OM_SourceGlobalId', 'original')
    product = create_entity(model, ifc_class='IfcPlate')
    product.GlobalId = proxy.GlobalId
    with pytest.raises(ValueError, match='duplicate product GlobalId'):
        build_isovist_scene(model, {})


def test_broken_opening_read_is_attributed_to_its_host(model, monkeypatch):
    """An unreadable void prevents trust in its host, not in an independent product."""
    host = create_entity(model, ifc_class='IfcWall')
    opening = create_entity(model, ifc_class='IfcOpeningElement')
    neighbor = create_entity(model, ifc_class='IfcPlate')
    _mesh(model, host, 1.)
    _mesh(model, neighbor, 2.)
    model.createIfcRelVoidsElement(RelatingBuildingElement=host, RelatedOpeningElement=opening)
    original = ifc_isovist._representations

    def read(product, name):
        """Simulate an unavailable item referenced by the opening representation."""
        if product == opening:
            raise IndexError('broken opening')
        return original(product, name)

    monkeypatch.setattr(ifc_isovist, '_representations', read)
    scene = build_isovist_scene(model, {})
    assert {p.source_id for p in scene.parts} == {neighbor.GlobalId}
    assert scene.missing == {host.GlobalId: 'product_read_failed:IndexError:broken opening'}
    assert scene.missing_bounds[host.GlobalId] == ((1., 0., 0.), (1., 1., 2.))


def test_nonidentity_context_wcs_does_not_localize_failed_source(model):
    """An unsupported representation WCS keeps the failed source unbounded."""
    product = create_entity(model, ifc_class='IfcPlate')
    representation = _mesh(model, product, 1.)
    parent = representation.ContextOfItems.ParentContext
    parent.WorldCoordinateSystem = model.createIfcAxis2Placement3D(
        Location=model.createIfcCartesianPoint((100., 0., 0.)))

    scene = build_isovist_scene(model, {})

    assert not scene.parts
    assert product.GlobalId in scene.missing
    assert 'nonidentity source context WCS' in scene.missing[product.GlobalId]
    assert product.GlobalId not in scene.missing_bounds


def test_overflowed_native_bounds_remain_unlocated(monkeypatch):
    """Finite native coordinates that overflow after placement cannot localize uncertainty."""
    from types import SimpleNamespace
    from unittest.mock import Mock

    item = SimpleNamespace(
        Coordinates=SimpleNamespace(CoordList=((1e308, 0., 0.), (1e308, 1., 0.), (1e308, 0., 1.))),
        is_a=Mock(side_effect=[False, True]),
    )
    representation = SimpleNamespace(Items=(item,), RepresentationIdentifier='Body')
    product = SimpleNamespace(Representation=SimpleNamespace(Representations=(representation,)))
    transform = np.eye(4)
    transform[0, 3] = 1e308
    monkeypatch.setattr(ifc_isovist, '_representations', lambda product, name: (representation,))
    monkeypatch.setattr(ifc_isovist, '_identity_context', lambda representation: 'ifc-step:1')
    monkeypatch.setattr(ifc_isovist, '_native_world_transform', lambda product, scale, source: (transform, None))

    bounds = ifc_isovist._qualified_native_bounds(product, 'Body', 1., 'source:test')

    assert bounds is None


def test_type_classification_failure_isolated_by_stable_source(model, monkeypatch):
    """A source with a failing type read does not abort neighboring scene construction."""
    damaged = create_entity(model, ifc_class='IfcPlate')
    _mesh(model, damaged, 1.)
    valid = create_entity(model, ifc_class='IfcPlate')
    _mesh(model, valid, 3.)
    entity_type = type(damaged)
    original = entity_type.is_a

    def classify(entity, ifc_class=None):
        """Raise only for the product-level skip classification under test."""
        if entity == damaged and ifc_class == 'IfcFeatureElementSubtraction':
            raise IndexError('type classification failed')
        return original(entity) if ifc_class is None else original(entity, ifc_class)

    monkeypatch.setattr(entity_type, 'is_a', classify)
    scene = build_isovist_scene(model, {})

    assert {part.source_id for part in scene.parts} == {valid.GlobalId}
    assert scene.missing[damaged.GlobalId] == (
        'product_read_failed:IndexError:type classification failed')
    assert scene.missing_bounds[damaged.GlobalId] == ((1., 0., 0.), (1., 1., 2.))


def test_candidate_type_failure_isolated_after_source_identity(model, monkeypatch):
    """A product-classification failure is retained under its stable IFC identity."""
    damaged = create_entity(model, ifc_class='IfcFurniture')
    _mesh(model, damaged, 1.)
    _mesh(model, damaged, 1.5, representation='Analysis')
    valid = create_entity(model, ifc_class='IfcPlate')
    _mesh(model, valid, 3.)
    original = ifc_isovist._is_scene_product

    def classify(product):
        """Fail classification for one known product while preserving neighboring reads."""
        if product == damaged:
            raise IndexError('candidate type classification failed')
        return original(product)

    monkeypatch.setattr(ifc_isovist, '_is_scene_product', classify)
    key = 'ifc-object:' + damaged.GlobalId
    scene = build_isovist_scene(model, {'target': (key,)})

    assert scene.groups == {'target': (key,)}
    assert {part.source_id for part in scene.parts} == {'ifc-object:' + valid.GlobalId}
    assert scene.missing[key] == (
        'product_read_failed:IndexError:candidate type classification failed')
    assert scene.missing_bounds[key] == ((1.5, 0., 0.), (1.5, 1., 2.))


def test_unlocated_non_target_classification_failure_remains_scene_wide_unknown(model, monkeypatch):
    """Unclassified product geometry without bounds cannot be excluded from any ray."""
    space = create_entity(model, ifc_class='IfcSpace')
    valid = create_entity(model, ifc_class='IfcPlate')
    _mesh(model, valid, 3.)
    original = ifc_isovist._is_scene_product

    def classify(product):
        """Leave one product's physical role unknown while reading the rest normally."""
        if product == space:
            raise IndexError('space type classification failed')
        return original(product)

    monkeypatch.setattr(ifc_isovist, '_is_scene_product', classify)
    scene = build_isovist_scene(model, {})

    assert {part.source_id for part in scene.parts} == {valid.GlobalId}
    assert scene.missing == {
        space.GlobalId: 'product_read_failed:IndexError:space type classification failed'}
    assert not scene.missing_bounds
    from features.isovist_visibility import Visibility
    result = Visibility(scene).segments([[0., 0., 1.], [100., 0., 1.]],
                                        [[1., 0., 1.], [101., 0., 1.]])
    assert [item['status'] for item in result] == ['unknown', 'unknown']
    assert [item['reason'] for item in result] == ['missing_geometry', 'missing_geometry']


def test_blank_product_identity_cannot_be_replaced_by_step_position(model):
    """A file-local STEP index cannot bind a missing product to a stable source."""
    product = create_entity(model, ifc_class='IfcPlate')
    product.GlobalId = ''
    with pytest.raises(ValueError, match='product GlobalId'):
        build_isovist_scene(model, {})


@pytest.mark.parametrize('field', ['fallback', 'input'])
def test_invalid_selection_policy_rejects_scene(model, monkeypatch, field):
    """The scene's common geometry policy is not a defect in an individual member."""
    member = create_entity(model, ifc_class='IfcFurniture')
    _mesh(model, member, 1., representation='Analysis')
    registry = ifc_isovist.load_substitute_registry()
    registry['operations']['isovist'][field] = 'Body'
    monkeypatch.setattr(ifc_isovist, 'load_substitute_registry', lambda: registry)
    with pytest.raises(ValueError, match='invalid_isovist_selection_policy'):
        build_isovist_scene(model, {'target': (member.GlobalId,)})


def test_wall_type_occurrence_and_boundary_precedence(model):
    """A confirmed exterior wall can be removed without removing its window frame."""
    exterior, interior, unbound, bound = [create_entity(model, ifc_class='IfcWall') for _ in range(4)]
    for index, wall in enumerate((exterior, interior, unbound, bound)):
        _mesh(model, wall, float(index))
    kind = create_entity(model, ifc_class='IfcWallType')
    model.createIfcRelDefinesByType(RelatingType=kind, RelatedObjects=[exterior, interior])
    _property(model, kind, 'Pset_WallCommon', 'IsExternal', True)
    _property(model, interior, 'Pset_WallCommon', 'IsExternal', False)
    window = create_entity(model, ifc_class='IfcWindow')
    _mesh(model, window, 0.)
    scene = build_isovist_scene(model, {}, wall_external={bound.GlobalId: True, interior.GlobalId: True})
    assert set(scene.excluded) == {exterior.GlobalId, bound.GlobalId}
    assert {p.source_id: p.optics for p in scene.parts} == {
        interior.GlobalId: 'opaque', window.GlobalId: 'unknown', unbound.GlobalId: 'unknown'}


def test_window_constituents_root_material_and_type(model):
    """Per-item correspondence controls glass exceptions even on a single product."""
    window = create_entity(model, ifc_class='IfcWindow')
    kind = create_entity(model, ifc_class='IfcWindowType')
    model.createIfcRelDefinesByType(RelatingType=kind, RelatedObjects=[window])
    rep = _mesh(model, window, 0., 1., 2.)
    glass = model.createIfcMaterial(Name='Pane 12', Category='Glass')
    frame = model.createIfcMaterial(Name='Aluminium')
    constituents = []
    for item, name, mat in zip(rep.Items, ('Glazing', 'Lining'), (glass, frame)):
        subset = model.createIfcShapeRepresentation(ContextOfItems=rep.ContextOfItems, Items=[item])
        model.createIfcShapeAspect(Name=name, ShapeRepresentations=[subset],
                                   PartOfProductDefinitionShape=window.Representation)
        constituents.append(model.createIfcMaterialConstituent(Name=name, Material=mat))
    materials = model.createIfcMaterialConstituentSet(MaterialConstituents=constituents)
    model.createIfcRelAssociatesMaterial(RelatedObjects=[kind], RelatingMaterial=materials)
    plate, mixed = (create_entity(model, ifc_class=cls) for cls in ('IfcPlate', 'IfcWindow'))
    _mesh(model, plate, 3.)
    _mesh(model, mixed, 4.)
    model.createIfcRelAssociatesMaterial(RelatedObjects=[plate, mixed], RelatingMaterial=glass)
    parts = sorted(build_isovist_scene(model, {}).parts, key=lambda p: p.triangles[0, 0, 0])
    assert [p.optics for p in parts] == ['glass', 'opaque', 'unknown', 'glass', 'unknown']
    assert parts[0].material_ids == parts[3].material_ids == (f'ifc-material:ifc-step:{glass.id()}',)
    assert parts[0].type_id == 'ifc-type:' + kind.GlobalId
    assert parts[0].part_id != parts[1].part_id and parts[2].reason


def test_host_opening_is_subtracted_once_and_fill_kept(model):
    """Compare a known 8 m² opening-cut elevation with its uncut 12 m² neighbor."""
    from ifcopenshell.api.geometry import add_wall_representation
    context = next(c for c in model.by_type('IfcGeometricRepresentationSubContext')
                   if c.ContextIdentifier == 'Body')
    host, solid, opening, door = [create_entity(model, ifc_class=cls) for cls in
                                  ('IfcWall', 'IfcWall', 'IfcOpeningElement', 'IfcDoor')]
    for product in (host, solid, opening):
        length, height, depth = (2., 2., .6) if product == opening else (4., 3., .2)
        rep = add_wall_representation(model, context=context, length=length, height=height, thickness=depth)
        assign_representation(model, product=product, representation=rep)
        placement = np.eye(4)
        if product == opening:
            placement[:3, 3] = (1., -.2, 0.)
        edit_object_placement(model, product=product, matrix=placement)
    _mesh(model, door, 1.)
    model.createIfcRelVoidsElement(RelatingBuildingElement=host, RelatedOpeningElement=opening)
    model.createIfcRelFillsElement(RelatingOpeningElement=opening, RelatedBuildingElement=door)
    scene = build_isovist_scene(model, {}, wall_external={host.GlobalId: False, solid.GlobalId: False})
    by_id = {p.source_id: p for p in scene.parts}
    assert set(by_id) == {host.GlobalId, solid.GlobalId, door.GlobalId}
    assert not scene.missing and by_id[door.GlobalId].optics == 'opaque'
    for product, expected in ((host, 8.), (solid, 12.)):
        triangles = by_id[product.GlobalId].triangles
        a, b, c = triangles[np.isclose(triangles[:, :, 1], 0).all(axis=1)].transpose(1, 0, 2)
        assert np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() / 2 == pytest.approx(expected)
    assert scene.openings[opening.GlobalId] == (host.GlobalId, (door.GlobalId,))


def test_other_groups_still_block_and_virtual_products_do_not(model):
    """An excluded group's substitution survives target admission without publishing it."""
    member = create_entity(model, ifc_class='IfcFurniture')
    group = create_entity(model, ifc_class='IfcGroup')
    group.ObjectType = 'furniture_group'
    model.createIfcRelAssignsToGroup(RelatingGroup=group, RelatedObjects=[member])
    _mesh(model, member, 0.)
    _mesh(model, member, 2., representation='Analysis')
    _mesh(model, create_entity(model, ifc_class='IfcVirtualElement'), 3.)
    _mesh(model, create_entity(model, ifc_class='IfcSpace'), 4.)
    scene = build_isovist_scene(model, {})
    blocker, = scene.parts
    assert not scene.groups and blocker.source_id == member.GlobalId
    assert blocker.representation == 'Analysis'


def test_ambiguous_material_and_no_opening_geometry_stay_local(model):
    """A missing material or void correspondence need not affect distant sight lines."""
    plate = create_entity(model, ifc_class='IfcPlate')
    _mesh(model, plate, 4.)
    for name in ('Glass', 'Metal'):
        material = model.createIfcMaterial(Name=name)
        model.createIfcRelAssociatesMaterial(RelatedObjects=[plate], RelatingMaterial=material)
    host = create_entity(model, ifc_class='IfcWall')
    _mesh(model, host, 1.)
    opening = create_entity(model, ifc_class='IfcOpeningElement')
    model.createIfcRelVoidsElement(RelatingBuildingElement=host, RelatedOpeningElement=opening)
    scene = build_isovist_scene(model, {}, wall_external={host.GlobalId: False})
    assert len(scene.parts) == 2 and not scene.missing
    assert all(p.optics == 'unknown' for p in scene.parts)


def test_snapshot_ownership_and_ambiguous_surfaces():
    """Native buffers must be independent of the shape's lifetime and mutation."""
    vertices = np.eye(3)[None, :, :]
    triangle = Part('chair', 'surface', vertices, 'opaque')
    assert triangle.representation is None
    vertices.fill(0.)
    np.testing.assert_array_equal(triangle.triangles[0], np.eye(3))
    with pytest.raises(ValueError, match='duplicate'):
        IsovistScene((triangle, triangle), {})


def test_invalid_face_address_cannot_certify_missing_extent(model):
    """Readable vertices alone do not locate a corrupted physical surface."""
    product = create_entity(model, ifc_class='IfcPlate')
    rep = _mesh(model, product, 1.)
    rep.Items[0].Faces[0].CoordIndex = (1, 2, 9999)
    scene = build_isovist_scene(model, {})
    assert product.GlobalId in scene.missing and not scene.missing_bounds


def test_multiple_length_units_rejected_before_reading(model):
    """The first unit in a conflicting IFC set cannot choose the model scale."""
    assignment = model.by_type('IfcProject')[0].UnitsInContext
    assignment.Units = [*assignment.Units, add_si_unit(model, unit_type='LENGTHUNIT')]
    with pytest.raises(ValueError, match='length unit'):
        build_isovist_scene(model, {})


def test_conflicting_opening_hosts_are_quarantined_before_subtraction(model):
    """An impossible double host must not manufacture a clear line through two holes."""
    opening = create_entity(model, ifc_class='IfcOpeningElement')
    _mesh(model, opening, 1.)
    hosts = [create_entity(model, ifc_class='IfcWall') for _ in range(2)]
    for index, host in enumerate(hosts):
        _mesh(model, host, 1. + index)
        model.createIfcRelVoidsElement(RelatingBuildingElement=host, RelatedOpeningElement=opening)
    scene = build_isovist_scene(model, {})
    assert not scene.openings and not scene.parts
    assert set(scene.missing) == {item.GlobalId for item in hosts}
    assert all('conflicting_opening' in reason for reason in scene.missing.values())


@pytest.mark.parametrize('name', ['Glass wool', '玻璃棉', 'Fibreglass', 'glass fiber'])
def test_insulation_is_not_clear_glass(name):
    """Insulation names must not become affirmative glazing evidence."""
    optics, _ = ifc_isovist._direct_view_optics(role='solid', materials=[('sheet', name, 'Insulation')])
    assert optics != 'glass'


def test_entirely_degenerate_part_cannot_vanish_from_occlusion():
    """A zero-area tessellation is not evidence of empty space."""
    with pytest.raises(ValueError, match='degenerate'):
        Part('source', 'zero', np.zeros((1, 3, 3)), 'opaque')


@pytest.mark.parametrize('overrides', [
    {'source_id': 7},
    {'part_id': '   '},
    {'material_ids': (None,)},
    {'type_id': '   '},
    {'reason': None},
])
def test_neutral_part_rejects_unstable_source_facts(overrides):
    """Adapters must establish valid identities and text before query construction."""
    values = {'source_id': 'source-A', 'part_id': 'surface-A', 'optics': 'opaque'}
    values.update(overrides)

    with pytest.raises((TypeError, ValueError)):
        Part(**values, triangles=np.eye(3)[None, :, :])


def test_neutral_scene_rejects_invalid_group_member_identities():
    """Group topology uses stable string references for every model format."""
    with pytest.raises(ValueError, match='group'):
        IsovistScene((), {7: ('member-A',)})
    with pytest.raises(ValueError, match='member'):
        IsovistScene((), {'group-A': (' ',)})


def test_ifc_scene_adapter_preserves_explicit_neutral_package_binding(model):
    """The IFC boundary passes caller-owned scope, frame, and coverage evidence through."""
    coverage = SceneCoverageDeclaration(
        bounds=((-1., -1., -1.), (1., 1., 1.)),
        completeness_basis='caller-verified exhaustive inventory',
        evidence_refs=('inventory:scene-A',),
    )

    scene = build_isovist_scene(
        model,
        {},
        source_scope_identity='scope:caller-owned',
        world_frame_identity='frame:caller-owned',
        coverage=coverage,
    )

    assert scene.source_scope_identity == 'scope:caller-owned'
    assert scene.world_frame_identity == 'frame:caller-owned'
    assert scene.coverage is coverage


def test_registered_isovist_use_accepts_a_vertical_surface(model):
    """A 3D representative can block sight despite its empty horizontal projection."""
    from dataclasses import replace
    from adapters.ifc_bonsai import load_ifc_neutral_scene
    from features.analysis_substitute_discovery import resolve_source_representation

    member = create_entity(model, ifc_class='IfcFurniture')
    _mesh(model, member, 0.)
    _mesh(model, member, 1., representation='Analysis')
    original = load_ifc_neutral_scene(model)
    owner, target = original.source_objects
    assert resolve_source_representation(original, owner.id, 'isovist')['status'] == 'unresolved'
    part, = build_isovist_scene(model, {'A': (owner.id,)}).parts
    binding = part.provenance['binding']
    owner = replace(owner, factual_properties={'OM_FunctionSubstitutes': [binding]})
    qualified = replace(original, source_objects=(owner, target))
    result = resolve_source_representation(qualified, owner.id, 'isovist')
    assert result['status'] == 'accepted' and result['selected_geometry'] == target.geometry_refs
