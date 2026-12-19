"""Geometric counterexamples for finite direct sight and positive-area witnesses."""
from types import SimpleNamespace

import numpy as np
import pytest

from ..features.isovist_visibility import Visibility


def panel(key, x=2., lo=-2., hi=2., *, optics='opaque', height=3., owner=None):
    """Split a vertical panel at its diagonal so a ray can hit the seam."""
    v = np.array([[x,lo,0], [x,hi,0], [x,hi,height], [x,lo,height]], dtype=float)
    return SimpleNamespace(source_id=owner or key, part_id=key, triangles=v[[[0,1,2],[0,2,3]]],
                           optics=optics, material_ids=(key+'-material',), type_id=key+'-type')


def query(*parts, exceptions=(), missing=None, members=()):
    """Use analytic metre geometry independent of IFC parsing."""
    scene = SimpleNamespace(parts=parts, groups={'g': members}, missing=missing or {})
    return Visibility(scene, glass_exceptions=exceptions)


def test_located_unrelated_missing_geometry_does_not_pollute_sight():
    """A missing source with a disjoint bound leaves an otherwise complete ray visible."""
    scene = SimpleNamespace(
        parts=(),
        groups={},
        missing={'far': 'unlocated body'},
        missing_bounds={'far': ((10., 10., 0.), (11., 11., 3.))},
    )
    result = Visibility(scene).segments([[0, 0, 1.5]], [[4, 0, 1.5]])[0]
    assert result['status'] == 'visible'


def test_unlocated_missing_geometry_remains_conservatively_unknown():
    """A source without a qualified bound cannot be assumed outside the ray corridor."""
    scene = SimpleNamespace(parts=(), groups={}, missing={'unknown-location': 'failed read'})
    result = Visibility(scene).segments([[0, 0, 1.5]], [[4, 0, 1.5]])[0]
    assert result['status'] == 'unknown'
    assert result['reason'] == 'missing_geometry'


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
    assert result['sample_blockers'] == ['wall']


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
    """The real model includes zero-area triangles before usable source faces."""
    roof = panel('roof')
    roof.triangles = np.stack([np.zeros((3,3)), [[0,0,1],[2,0,1],[0,2,1]]])
    result = query(roof).segments([[.2,.2,0]],[[.2,.2,3]])[0]
    assert result['blocker']['face'] == 1
    assert query().segments([[0,0,0]], [[1,1,1]])[0]['status'] == 'visible'
