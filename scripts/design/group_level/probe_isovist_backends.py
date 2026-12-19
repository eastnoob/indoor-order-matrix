"""Probe raw 3D visibility queries; optional libraries are never imported if absent."""
import argparse
import json
import subprocess
import sys
from functools import partial
from importlib import metadata
from pathlib import Path
from time import perf_counter

import numpy as np
from trimesh.ray.ray_triangle import ray_triangle_id

EYE = np.array([0., 0., 1.5])
TARGET = np.array([[4., -1., .5], [4., 1., 1.5], [4., -1., 2.5]])
QUAD = np.array([[0, 1, 2], [0, 2, 3]])
REAR = ('rear', TARGET, np.array([[0, 1, 2]]))


def panel(name, lo=-2., hi=2., x=2.):
    """Build one vertical panel in metres; keep both triangles bound to one ID."""
    return name, np.array([[x, lo, 0.], [x, hi, 0.], [x, hi, 3.], [x, lo, 3.]]), QUAD


# At x=2, the projected target spans [-0.5, 0.5]. Its tip at +0.5 has zero area.
# Each case specifies a segment endpoint y, expected group and raw scene panels.
CASES = {
    'wall': (0., 'occluded', [panel('wall')]),
    'wall_off_diagonal': (.1, 'occluded', [panel('wall')]),
    'joined': (0., 'occluded', [panel('L', hi=0.), panel('R', lo=0.)]),
    'slit': (.802, 'visible', [panel('L', hi=.4), panel('R', lo=.402)]),
    'graze': (1., 'unknown', [panel('edge', hi=.5)]),
    'behind': (0., 'visible', [panel('back', x=5.)]),
    'same_group': (0., 'visible', [panel('front')]),
    'glass_frame': (0., 'visible', [panel('glass', hi=0.), panel('frame', lo=0.)]),
    'glass_then_frame': (0., 'occluded', [panel('glass', x=1.), panel('frame')]),
    'unknown': (0., 'unknown', [panel('unknown')]),
    'unknown_then_wall': (0., 'occluded', [panel('unknown', x=1.), panel('wall')]),
}


class AllFaces:
    """Supply every triangle to trimesh for tiny reference cases without rtree."""

    def __init__(self, triangles):
        """Keep a global box for trimesh's ray bounds calculation."""
        self.bounds = [triangles.min(axis=(0, 1)), triangles.max(axis=(0, 1))]
        self.ids = range(len(triangles))

    def intersection(self, bounds):
        """Bypass the spatial index to avoid dropping any candidate."""
        return self.ids


def triangles(parts):
    """Return triangle soup and the parallel source labels."""
    return (np.concatenate([v[f] for _, v, f in parts]),
            [name for name, _, f in parts for _ in f])


def trimesh_hits(parts, point, indexed):
    """Preserve co-located face hits; apply finite clipping outside trimesh."""
    tri, owners = triangles(parts)
    ids, _, xyz = ray_triangle_id(tri, [EYE], [point-EYE], tree=None if indexed else AllFaces(tri))
    return sorted((round(float(p[0]/4), 7), owners[i], int(i)) for i, p in zip(ids, xyz, strict=True))


def pysovist_hits(parts, point):
    """Compare one directed member hit with a sparse omnidirectional pass."""
    from pysovist import Mesh, view_volume
    mesh = Mesh.combine([Mesh(v, f) for _, v, f in parts])
    directed = view_volume(mesh, EYE, directions=[point-EYE], object_ids=True)
    sphere = view_volume(mesh, EYE, n_rays=1024, object_ids=True)
    return {'directed': parts[int(directed.object_ids[0])][0] if directed.hit[0] else None,
            'sphere': sorted(parts[i][0] for i in set(sphere.object_ids[sphere.hit]))}


def t4_query(parts):
    """Build one VTK tree and retain its mesh for repeated line tests."""
    import pyvista as pv
    from t4gpd.pyvista.commons.RayCastingIn3DLib import RayCastingIn3DLib as T4
    from vtkmodules.vtkFiltersGeneral import vtkOBBTree
    tri, _ = triangles(parts)
    tree = vtkOBBTree()
    mesh = pv.PolyData.from_regular_faces(tri.reshape(-1, 3), np.arange(3*len(tri)).reshape(-1, 3))
    tree.SetDataSet(mesh)
    tree.BuildLocator()

    def query(point):
        """Return the raw Boolean, without applying material rules."""
        return bool(T4.areCovisibleObbTree(tree, EYE, point))

    return query


def open3d_hits(parts, point):
    """Keep raw multilayer hits and face IDs from one geometry per part."""
    import open3d as o3d
    scene = o3d.t.geometry.RaycastingScene()
    owners = {scene.add_triangles(v.astype('f'), f.astype('uint32')): name for name, v, f in parts}
    hits = scene.list_intersections(np.array([np.r_[EYE, point-EYE]], dtype='f'))
    return sorted((round(float(t), 7), owners[g], int(p)) for t, g, p in zip(
        *(hits[key].numpy() for key in ('t_hit', 'geometry_ids', 'primitive_ids')), strict=True))


def visilib(parts, exe, face_eye=True):
    """Check whether external opaque panels hide the entire rear triangle."""
    panels = [v for name, v, _ in parts if name not in {'glass', 'front', 'unknown'}]
    if not panels:
        return {'result': 'NO_EXTERNAL_OPAQUE'}
    # The triangle's original +X normal points away from the eye.
    target = TARGET[::-1] if face_eye else TARGET
    data = np.concatenate([EYE, target.ravel(), np.ravel(panels)])
    result = subprocess.run([str(exe.resolve())], input=f'{len(panels)} ' + ' '.join(map(str, data)),
                            capture_output=True, text=True, check=True, timeout=5)
    *messages, line = result.stdout.strip().splitlines()
    label, us = line.split()
    return {'result': label, 'query_us': float(us), 'messages': messages}


def timings(versions):
    """Time five warm batches on the same tiny wall and target, excluding setup."""
    parts = [panel('wall'), REAR]
    points = np.tile([4., .1, 1.5], (1024, 1))
    origins = np.tile(EYE, (len(points), 1))
    directions = points - EYE
    tri, _ = triangles(parts)
    all_faces = AllFaces(tri)
    queries = {'trimesh_all': partial(ray_triangle_id, tri, origins, directions, tree=all_faces)}
    if versions['rtree']:
        from trimesh.triangles import bounds_tree
        index = bounds_tree(tri)
        queries['trimesh_rtree'] = partial(ray_triangle_id, tri, origins, directions, tree=index)
    if versions['open3d']:
        import open3d as o3d
        scene = o3d.t.geometry.RaycastingScene()
        for _, v, f in parts:
            scene.add_triangles(v.astype('f'), f.astype('uint32'))
        rays = np.column_stack([origins, directions]).astype('f')
        queries['open3d_all'] = partial(scene.list_intersections, rays)
    if versions['pysovist'] and versions['open3d']:
        from pysovist import Mesh, view_volume
        mesh = Mesh.combine([Mesh(v, f) for _, v, f in parts])
        queries['pysovist_first'] = partial(view_volume, mesh, EYE, directions=directions, object_ids=True)
    if versions['t4gpd'] and versions['pyvista']:
        segment = t4_query(parts)

        def batch():
            """The VTK wrapper exposes one Boolean per call."""
            return [segment(point) for point in points]

        queries['t4_boolean'] = batch
    times = {}
    for name, query in queries.items():
        query()
        samples = []
        for _ in range(5):
            start = perf_counter()
            query()
            samples.append(1000 * (perf_counter()-start))
        times[name] = round(float(np.median(samples)), 3)
    return times


def main():
    """Record raw backend observations alongside independent group expectations."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--visilib', type=Path, help='compiled probe_visilib executable')
    args = parser.parse_args()
    versions = {'python': sys.version.split()[0]}
    for name in ('trimesh', 'numpy', 'ifcopenshell', 'pysovist', 'open3d', 't4gpd', 'pyvista', 'vtk', 'rtree'):
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = None
    rows = {}
    start = perf_counter()
    for case, (y, expected, panels) in CASES.items():
        point = np.array([4., y, 1.5])
        raw = [*panels, REAR]
        # Only prefilter known clear glass for a first-hit or yes/no query.
        filtered = [p for p in raw if p[0] != 'glass']
        row = rows[case] = {'expected_group': expected, 'trimesh': trimesh_hits(raw, point, False)}
        if versions['rtree']:
            row['rtree_matches'] = row['trimesh'] == trimesh_hits(raw, point, True)
        if versions['pysovist'] and versions['open3d']:
            row['pysovist'] = pysovist_hits(filtered, point)
        if versions['open3d']:
            row['open3d'] = open3d_hits(raw, point)
        if versions['t4gpd'] and versions['pyvista']:
            row['t4_clear'] = t4_query(filtered)(point)
            row['t4_eye_pair_clear'] = t4_query(filtered[:-1])(point)
        if args.visilib:
            row['visilib'] = visilib(panels, args.visilib)
            if case == 'wall':
                row['reversed_winding'] = visilib(panels, args.visilib, face_eye=False)
    print(json.dumps({'versions': versions, 'cases': rows, 'median_1024_ms': timings(versions),
                      'seconds': perf_counter()-start}, indent=2))


if __name__ == '__main__':
    main()
