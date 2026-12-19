"""Geometric counterexamples for finite direct sight and positive-area witnesses."""
from types import SimpleNamespace

import numpy as np
import pytest

from ..features.isovist_visibility import Visibility
from ..features.isovist_scene import SceneCoverageDeclaration


def complete_coverage(bounds=((-100., -100., -10.), (100., 100., 100.))):
    """Certify a test-authored exhaustive query domain without relying on a model adapter."""
    return SceneCoverageDeclaration(
        bounds=bounds,
        completeness_basis="all synthetic test geometry is explicitly supplied",
        evidence_refs=("test:synthetic-scene-inventory",),
    )


def panel(key, x=2., lo=-2., hi=2., *, optics='opaque', height=3., owner=None):
    """Split a vertical panel at its diagonal so a ray can hit the seam."""
    v = np.array([[x,lo,0], [x,hi,0], [x,hi,height], [x,lo,height]], dtype=float)
    return SimpleNamespace(source_id=owner or key, part_id=key, triangles=v[[[0,1,2],[0,2,3]]],
                           optics=optics, material_ids=(key+'-material',), type_id=key+'-type')


def query(*parts, exceptions=(), missing=None, members=()):
    """Use analytic metre geometry independent of IFC parsing."""
    scene = SimpleNamespace(
        parts=parts,
        groups={'g': members},
        missing=missing or {},
        coverage=complete_coverage(),
    )
    return Visibility(scene, glass_exceptions=exceptions)


def test_located_unrelated_missing_geometry_does_not_pollute_sight():
    """A missing source with a disjoint bound leaves an otherwise complete ray visible."""
    scene = SimpleNamespace(
        parts=(),
        groups={},
        missing={'far': 'unlocated body'},
        missing_bounds={'far': ((10., 10., 0.), (11., 11., 3.))},
        coverage=complete_coverage(),
    )
    result = Visibility(scene).segments([[0, 0, 1.5]], [[4, 0, 1.5]])[0]
    assert result['status'] == 'visible'


def test_empty_hit_without_coverage_is_unknown():
    """A clear miss cannot prove visibility when the scene inventory has no certified domain."""
    scene = SimpleNamespace(parts=(), groups={}, missing={})
    result = Visibility(scene).segments([[0, 0, 1.5]], [[4, 0, 1.5]])[0]
    assert result['status'] == 'unknown'
    assert result['reason'] == 'scene_coverage_unproven'


def test_ray_outside_declared_coverage_is_unknown():
    """Coverage certifies only the declared query domain."""
    scene = SimpleNamespace(parts=(), groups={}, missing={}, coverage=complete_coverage(
        bounds=((0., -1., 0.), (2., 1., 3.))
    ))
    result = Visibility(scene).segments([[0, 0, 1.5]], [[4, 0, 1.5]])[0]
    assert result['status'] == 'unknown'
    assert result['reason'] == 'outside_scene_coverage'


def test_partial_missing_boundary_only_affects_crossing_ray_and_keeps_source_id():
    """A localized extraction failure taints only ray corridors that intersect its bounds."""
    scene = SimpleNamespace(
        parts=(),
        groups={},
        missing={'source-with-failed-geometry': 'geometry extraction failed'},
        missing_bounds={'source-with-failed-geometry': ((2., -.25, 0.), (2.5, .25, 3.))},
        coverage=complete_coverage(),
    )
    outside, crossing = Visibility(scene).segments(
        [[0., 1., 1.5], [0., 0., 1.5]],
        [[4., 1., 1.5], [4., 0., 1.5]],
    )
    assert outside['status'] == 'visible'
    assert crossing['status'] == 'unknown'
    assert crossing['reason'] == 'missing_geometry'
    assert crossing['affecting_sources'] == ['source-with-failed-geometry']


def test_unknown_segment_retains_every_cause_and_affected_source():
    """Unknown optics and unproven scene coverage remain separately auditable."""
    uncertain = panel('uncertain-panel', optics='unknown', owner='source-optics')
    scene = SimpleNamespace(
        parts=(uncertain,),
        groups={},
        missing={'source-missing': 'geometry read failed'},
        missing_bounds={'source-missing': ((10., 10., 0.), (11., 11., 3.))},
        coverage=complete_coverage(bounds=((0., -2., 0.), (2., 2., 3.))),
    )

    result = Visibility(scene).segments([[0., 0., 1.5]], [[4., 0., 1.5]])[0]

    assert result['status'] == 'unknown'
    assert result['reasons'] == ['unknown_optics', 'outside_scene_coverage']
    assert result['affecting_sources'] == ['source-optics']


def test_confirmed_opaque_hit_proves_occlusion_even_without_complete_coverage():
    """A known interior blocker is sufficient evidence even if other sources are unlisted."""
    scene = SimpleNamespace(parts=(panel("known-blocker"),), groups={}, missing={"unknown": "failed read"})
    result = Visibility(scene).segments([[0., 0., 1.5]], [[4., 0., 1.5]])[0]
    assert result["status"] == "occluded"
    assert result["blocker"]["source_id"] == "known-blocker"


def test_unlocated_missing_geometry_remains_conservatively_unknown():
    """A source without a qualified bound cannot be assumed outside the ray corridor."""
    scene = SimpleNamespace(parts=(), groups={}, missing={'unknown-location': 'failed read'})
    result = Visibility(scene).segments([[0, 0, 1.5]], [[4, 0, 1.5]])[0]
    assert result['status'] == 'unknown'
    assert result['reason'] == 'missing_geometry'
    assert result['affecting_sources'] == ['unknown-location']


def test_mixed_missing_sources_use_actual_segment_intersection():
    """A diagonal misses a corner box even though both bounding boxes intersect."""
    scene = SimpleNamespace(parts=(), groups={}, coverage=complete_coverage(),
                            missing={'any': 'no placement', 'hit': 'failed', 'miss': 'failed'},
                            missing_bounds={'hit': ((1., 1., 0.), (2., 2., 2.)),
                                            'miss': ((2., 0., 0.), (3., .1, 2.))})
    result, = Visibility(scene).segments([[0., 0., 1.]], [[4., 4., 1.]])
    assert result['affecting_sources'] == ['any', 'hit']


def test_rotating_a_clear_coplanar_segment_preserves_visibility():
    """A diagonal outside a triangular panel can still cross its bounding box."""
    triangle = panel('flat')
    vertices = np.array([[[0., 0., 0.], [2., 0., 0.], [0., 2., 0.]]])
    for angle in (0., -np.pi / 4):
        c, s = np.cos(angle), np.sin(angle)
        matrix = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
        triangle.triangles = vertices @ matrix.T
        points = np.array([[1.5, 1.5, 0.], [1.9, 1.5, 0.]]) @ matrix.T
        line, = query(triangle).segments(points[:1], points[1:])
        assert line['status'] == 'visible'


@pytest.mark.parametrize('bounds', [
    {'absent': ((0., 0., 0.), (1., 1., 1.))},
    {'missing': ((1., 0., 0.), (0., 1., 1.))},
    {'missing': ((0., 0., 0.), (float('inf'), 1., 1.))},
])
def test_missing_bounds_require_valid_localized_source(bounds):
    """Only a missing source may carry finite ordered world-coordinate bounds."""
    from ..features.isovist_scene import IsovistScene
    with pytest.raises(ValueError):
        IsovistScene((), {}, missing={'missing': 'failed geometry'}, missing_bounds=bounds)


def test_witness_records_strict_interior_barycentric_coordinates():
    """A positive-area witness keeps the sampled face coordinates for replay."""
    target = panel('rear', x=4)
    result = query(target, members=('rear',)).groups([0, 0, 1.5], ['g'])['g']
    assert result['status'] == 'visible'
    assert sum(result['witness_barycentric']) == pytest.approx(1.)
    assert min(result['witness_barycentric']) > 0


@pytest.mark.parametrize('parts,expected', [
    ([panel('wall')], 'occluded'), ([panel('left', hi=0),panel('right',lo=0)], 'occluded'),
    ([panel('a',hi=-.001),panel('b',lo=.001)], 'visible'),
    ([panel('glass',optics='glass'),panel('glass2',3,optics='glass')], 'visible'),
    ([panel('behind',4.1)], 'visible'), ([panel('end',4)], 'unknown'),
    ([panel('edge',hi=0.)], 'unknown'), ([panel('low',height=1.)], 'visible'),
    ([panel('mixed',optics='unknown')], 'unknown'),
    ([panel('mixed',optics='unknown'),panel('wall',3)], 'occluded'),
    ([panel('glass',hi=0,optics='glass'),panel('frame',lo=0)], 'unknown'),
])
def test_finite_segments(parts,expected):
    """Reversing an eye pair must preserve visibility, including unresolved seams."""
    eyes = [[0,0,1.5],[4,0,1.5]]
    assert [r['status'] for r in query(*parts).segments(eyes,eyes[::-1])] == [expected]*2


def test_sight_status_is_invariant_to_rigid_world_transform():
    """The geometry kernel depends on relative geometry, not one model's coordinates."""
    angle = np.deg2rad(37.)
    yaw = np.deg2rad(19.)
    rotate_y = np.array([[np.cos(angle), 0., np.sin(angle)],
                         [0., 1., 0.],
                         [-np.sin(angle), 0., np.cos(angle)]])
    rotate_z = np.array([[np.cos(yaw), -np.sin(yaw), 0.],
                         [np.sin(yaw), np.cos(yaw), 0.],
                         [0., 0., 1.]])
    rotation = rotate_z @ rotate_y
    translation = np.array([12., -8., 4.])
    blocker = panel('arbitrary-part', owner='unseen-global-id')
    blocker.triangles = blocker.triangles @ rotation.T + translation
    eyes = np.array([[0., 0., 1.5], [4., 0., 1.5]])
    moved = eyes @ rotation.T + translation
    result = query(blocker).segments(moved[:1], moved[1:])
    assert result[0]['status'] == 'occluded'
    assert result[0]['blocker']['source_id'] == 'unseen-global-id'


def test_hit_position_and_glass_exceptions():
    """Only a ray through the pattern hits it, regardless of average transmittance."""
    parts = (panel('feature',optics='glass'), panel('film',x=2.01,lo=0.))
    eyes, ends = [[0,0,1.5]]*2, [[4,-.5,1.5],[4,.5,1.5]]
    a,b = query(*parts).segments(eyes,ends)
    assert a['status']=='visible' and b['blocker']['part_id']=='film'
    assert query(*parts, exceptions=['feature-material']).segments(eyes,ends)[0]['status']=='occluded'
    assert query(panel('low',height=1.)).segments(eyes[:1],[[4,.15,.1]])[0]['status']=='occluded'


def test_group_cover_keeps_same_part_ids_separate_by_source(monkeypatch):
    """A repeated part ID from another source must not enter the occlusion proof candidates."""
    front = panel('wall', x=2, owner='source-a')
    unrelated = panel('wall', x=20, owner='source-b')
    target = panel('rear', x=4)
    vis = query(front, unrelated, target, members=('rear',))
    captured = []

    def capture(eye, ids, members, candidates):
        """Record the candidates selected for the full-target proof without changing its result."""
        captured.append([(vis.scene.parts[vis.owner[f]].source_id, vis.scene.parts[vis.owner[f]].part_id)
                         for f in candidates])
        return None

    monkeypatch.setattr(vis, '_cover', capture)
    result = vis.groups([0, 0, 1.5], ['g'], samples_per_group=1)['g']
    assert captured == [[('source-a', 'wall'), ('source-a', 'wall')]]
    assert result['sample_blockers'] == [{'source_id': 'source-a', 'part_id': 'wall'}]


def test_group_requires_area_and_whole_occlusion_proof():
    """One visible member suffices, and missed samples do not prove full occlusion."""
    target = panel('rear',x=4)
    def relation(*parts, members=('rear',), missing=None):
        """Aim at the same triangle for all occlusion controls."""
        vis = query(*parts,target,members=members,missing=missing)
        return vis.groups([0,0,1.5],['g'],samples_per_group=1)['g']
    assert relation(panel('front'),members=('rear','front'))['status']=='visible'
    assert relation(panel('wall'))['status']=='occluded'
    assert relation(panel('wall',hi=.99),panel('wall2',lo=.991))['status']=='unknown'
    assert relation(panel('wall',x=5))['status']=='visible'
    assert relation(missing={'lost':'absent Analysis'})['status']=='unknown'


def test_failure_to_union_projected_panels_affects_only_that_proof(monkeypatch):
    """A kernel topology failure cannot prove full occlusion or abort other relations."""
    import shapely

    def fail_union(*args, **kwargs):
        """Simulate a failed union on a dense projected panel."""
        raise shapely.errors.GEOSException("TopologyException: Ring edge missing")

    vis = query(panel('wall'), panel('rear', x=4), members=('rear',))
    monkeypatch.setattr(shapely, 'union_all', fail_union)
    failed = vis.groups([0, 0, 1.5], ['g'])['g']
    assert failed['status'] == 'unknown'
    assert 'projection_cover_failed:GEOSException' in failed['reasons']
    assert failed['sample_blockers'][0]['source_id'] == 'wall'
    assert vis.groups([3, 0, 1.5], ['g'])['g']['status'] == 'visible'


def test_dense_world_bounds_match_exhaustive_finite_box_queries():
    """Random translation, vertical, parallel and endpoint cases retain all box contacts."""
    from features.isovist_visibility import _FaceBounds

    rng = np.random.default_rng(576)
    lo = rng.uniform(-8., 9., (4313, 3))
    hi = lo + rng.uniform(0., 1., lo.shape)
    lo[0], hi[0] = [0., 0., 0.], [1., 1., 0.]
    starts = np.vstack([rng.uniform(-10., 10., (28, 3)), [0, 0, 1], [1, 1, -2], [1, 1, 0]])
    ends = np.vstack([rng.uniform(-10., 10., (28, 3)), [0, 0, -1], [1, 1, 0], [1, 1, 0]])
    rays, boxes = _FaceBounds(lo, hi, 1e-7).query(starts, ends)
    for i, (start, end) in enumerate(zip(starts, ends)):
        delta = end - start
        moving = delta != 0
        left = (lo[:, moving] - 1e-7 - start[moving]) / delta[moving]
        right = (hi[:, moving] + 1e-7 - start[moving]) / delta[moving]
        valid = np.all(np.maximum(start, end) >= lo - 1e-7, axis=1)
        valid &= np.all(np.minimum(start, end) <= hi + 1e-7, axis=1)
        if moving.any():
            valid &= np.minimum(left, right).max(axis=1) <= np.maximum(left, right).min(axis=1)
        np.testing.assert_array_equal(np.sort(boxes[rays == i]), np.flatnonzero(valid))


def test_unknown_group_samples_keep_target_cause_and_source_identity():
    """A group-level unknown explains which sampled target rays lacked evidence."""
    uncertain = panel('uncertain-panel', optics='unknown', owner='source-optics')
    target = panel('rear', x=4.)
    result = query(uncertain, target, members=('rear',)).groups(
        [0., 0., 1.5], ['g'], samples_per_group=1
    )['g']

    assert result['status'] == 'unknown'
    assert result['reasons'] == ['unknown_optics']
    assert result['affecting_sources'] == ['source-optics']
    sample, = result['unknown_samples']
    assert sample['target']['source_id'] == 'rear'
    assert sample['reasons'] == ['unknown_optics']
    assert sample['affecting_sources'] == ['source-optics']
    assert result['sample_blockers'] == []


def test_visible_group_keeps_unresolved_sample_evidence():
    """A visible witness must not erase unresolved samples from the same group."""
    target = panel('rear', x=4.)
    vis = query(target, members=('rear',))

    def fake_segments(starts, ends, *, targets=None):
        """Return one confirmed witness and one unresolved ray for the audit check."""
        return [
            {'status': 'visible'},
            {
                'status': 'unknown',
                'reason': 'unknown_optics',
                'reasons': ['unknown_optics'],
                'affecting_sources': ['uncertain-source'],
                'unresolved': [],
            },
        ]

    vis.segments = fake_segments
    result = vis.groups([0., 0., 1.5], ['g'], samples_per_group=2)['g']

    assert result['status'] == 'visible'
    assert result['unknown_reasons'] == ['unknown_optics']
    assert result['unknown_affecting_sources'] == ['uncertain-source']
    assert len(result['unknown_samples']) == 1


def test_group_unknown_sample_indexes_are_local_to_each_target():
    """Sample addresses remain stable when another target is added before a group."""
    scene = SimpleNamespace(
        parts=(
            panel('uncertain-panel', lo=-2., hi=12., optics='unknown', owner='source-optics'),
            panel('rear-a', x=4.),
            panel('rear-b', x=5., lo=3., hi=5.),
        ),
        groups={'group-a': ('rear-a',), 'group-b': ('rear-b',)},
        missing={},
        coverage=complete_coverage(),
    )

    results = Visibility(scene).groups(
        [0., 0., 1.5], ['group-a', 'group-b'], samples_per_group=1
    )

    assert results['group-a']['unknown_samples'][0]['sample_index'] == 0
    assert results['group-b']['unknown_samples'][0]['sample_index'] == 0


def test_empty_original_group_is_unknown_without_crashing():
    """A source group with no selected geometry stays an explicit unknown target."""
    result = query(members=()).groups([0, 0, 1.5], ['g'])['g']
    assert result['status'] == 'unknown'
    assert result['reason'] == 'missing_target_geometry'


def test_group_budget_refines_one_large_face():
    """A larger budget must test additional interior points on one target face."""
    target = SimpleNamespace(
        source_id='rear', part_id='rear',
        triangles=np.array([[[4., -2., 0.], [4., 2., 0.], [4., 0., 3.]]]),
        optics='opaque', material_ids=('rear-material',), type_id='rear-type')
    blocker = panel('pin', x=2., lo=-.14, hi=.14, height=1.4)
    vis = query(blocker, target, members=('rear',))
    one = vis.groups([0, 0, 1.5], ['g'], samples_per_group=1)['g']
    many = vis.groups([0, 0, 1.5], ['g'], samples_per_group=8)['g']
    assert one['status'] == 'unknown'
    assert many['status'] == 'visible'


def test_degenerate_body_preserves_local_face_number_and_vertical_ray():
    """A degenerate leading face does not renumber retained source-face references."""
    roof = panel('roof')
    roof.triangles = np.stack([np.zeros((3,3)), [[0,0,1],[2,0,1],[0,2,1]]])
    result = query(roof).segments([[.2,.2,0]],[[.2,.2,3]])[0]
    assert result['blocker']['face'] == 1
    assert query().segments([[0,0,0]], [[1,1,1]])[0]['status'] == 'visible'
