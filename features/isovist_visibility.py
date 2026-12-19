"""Finite 3D sight lines over the shared IFC part and furniture scene."""
from __future__ import annotations

from collections import defaultdict
import numpy as np
import shapely
import trimesh


def _optics(part, exceptions):
    """Resolve only exceptions that name this glass part, type or physical material."""
    # ASHRAE 189.1-2023 Addendum t §8.12(c) tests exterior views. A patterned
    # pane with VT .60 and open fraction .25 falls below .20, yet a ray through
    # its opening can pass. Only the actual opaque pattern blocks that ray.
    if part.optics == 'glass' and exceptions.intersection((part.part_id, part.type_id, *part.material_ids)):
        return 'opaque'
    return part.optics


class Visibility:
    """Use a planar index only for pruning, then test original 3D triangles in metres."""

    def __init__(self, scene, *, glass_exceptions=(), tolerance_m=1e-7):
        """Index each source triangle once, retaining local face indices for audit."""
        if not 0 < tolerance_m < np.inf:
            raise ValueError('positive finite length tolerance required')
        self.scene, self.tol = scene, tolerance_m
        self.optics = [_optics(part, set(glass_exceptions)) for part in scene.parts]
        counts = [len(part.triangles) for part in scene.parts]
        self.starts = np.cumsum([0, *counts])
        owners = np.repeat(np.arange(len(counts)), counts)
        self.faces = (np.concatenate([p.triangles for p in scene.parts]) if counts
                      else np.empty((0, 3, 3)))
        # Degenerate source triangles have no area. Preserve original face IDs
        # instead of renumbering the remaining faces in the source audit.
        cross = trimesh.triangles.cross(self.faces)
        good = np.linalg.norm(cross,axis=1)>0
        self.source_faces = np.flatnonzero(good)
        self.owner = owners[good]
        self.faces = self.faces[good]
        self.centers = self.faces.mean(axis=1)
        cross = trimesh.triangles.cross(self.faces)
        self.area2 = np.linalg.norm(cross, axis=1)
        self.normals = cross / self.area2[:,None]
        self.heights = self.area2[:, None] / np.linalg.norm(
            self.faces[:, [1,2,0]] - self.faces[:, [2,0,1]], axis=2)
        self.lo, self.hi = self.faces.min(axis=1), self.faces.max(axis=1)
        # Pad zero-width projections so vertical walls and grazing events survive pruning.
        self.index = None
        self.band = None
        self.members = defaultdict(list)
        self.ranges = np.searchsorted(self.source_faces, self.starts)
        for i, part in enumerate(scene.parts):
            self.members[part.source_id].extend(range(self.ranges[i], self.ranges[i+1]))
        self.targets = {g: np.array([i for member in ids for i in self.members[member]], dtype=int)
                        for g, ids in scene.groups.items()}

    def _ref(self, face):
        """Retain the part and its original local triangle address."""
        owner = self.owner[face]
        part = self.scene.parts[owner]
        return {'source_id': part.source_id, 'part_id': part.part_id, 'face': int(self.source_faces[face]-self.starts[owner])}

    def _hits(self, origins, ends):
        """Find candidate pairs and compute finite intersections with trimesh in float64."""
        lines = shapely.linestrings(np.stack([origins[:,:2], ends[:,:2]], axis=1))
        vertical = (origins[:,:2] == ends[:,:2]).all(axis=1)
        lines[vertical] = shapely.points(origins[vertical,:2])
        if not len(self.faces) or not len(origins):
            return
        zmin, zmax = min(origins[:,2].min(),ends[:,2].min()), max(origins[:,2].max(),ends[:,2].max())
        if self.band is None or zmin < self.band[0] or zmax > self.band[1]:
            # Exclude overhead detail only when the entire query batch is below it.
            # Expand to include the full range of target elevations to avoid rebuilding per eye.
            ids = [ids for ids in self.targets.values() if ids.size]
            if ids:
                all_ids = np.concatenate(ids)
                zmin = min(zmin, self.lo[all_ids,2].min())
                zmax = max(zmax, self.hi[all_ids,2].max())
            if self.band is not None:
                zmin, zmax = min(zmin,self.band[0]), max(zmax,self.band[1])
            self.band = zmin,zmax
            self.active = np.flatnonzero((self.hi[:,2]>=zmin-self.tol)&(self.lo[:,2]<=zmax+self.tol))
            self.index = shapely.STRtree(shapely.box(*(self.lo[self.active,:2]-self.tol).T,
                                                  *(self.hi[self.active,:2]+self.tol).T))
        ray, idx = self.index.query(lines, predicate='intersects')
        face = self.active[idx]
        if not len(ray):
            return
        delta = ends-origins
        # Test the Z slab as well. Ray endpoints can be low on a furniture member.
        mask = ((np.maximum(origins[ray,2],ends[ray,2]) >= self.lo[face,2]-self.tol) &
                (np.minimum(origins[ray,2],ends[ray,2]) <= self.hi[face,2]+self.tol))
        ray, face = ray[mask], face[mask]
        if not len(ray):
            return
        n = self.normals[face]
        start = origins[ray]
        offset = np.einsum('ij,ij->i', self.faces[face,0]-start, n)
        denom = np.einsum('ij,ij->i', delta[ray], n)
        crosses = (np.minimum(offset,offset-denom) <= self.tol) & (np.maximum(offset,offset-denom) >= -self.tol)
        ray, face = ray[crosses], face[crosses]
        if not len(ray):
            return
        # Scaling a direction leaves the line fixed and avoids the library's
        # absolute 1e-5 near-parallel cut-off. Restore t in units of the segment.
        scale = 1 / np.maximum(np.abs(denom[crosses]), self.tol)
        points, valid, t = trimesh.intersections.planes_lines(
            self.faces[face,0], self.normals[face], origins[ray], delta[ray]*scale[:,None], return_distance=True)
        for r, f in zip(ray[~valid],face[~valid]):
            yield int(r), 0., int(f), 'coplanar'
        ray, face, t = ray[valid], face[valid], t*scale[valid]
        if not len(ray):
            return
        bary = trimesh.triangles.points_to_barycentric(self.faces[face], points, method='cross')
        distances = bary*self.heights[face]
        margin = np.min(distances, axis=1)
        span = np.linalg.norm(delta[ray],axis=1)
        close = np.minimum(t,1-t)*span
        for k in np.flatnonzero((close >= -self.tol) & (margin >= -self.tol)):
            kind = 'endpoint' if close[k] <= self.tol else 'interior'
            if kind == 'interior' and margin[k] <= self.tol:
                kind = 'edge' if np.count_nonzero(distances[k] <= self.tol)==1 else 'vertex'
            yield int(ray[k]), float(t[k]), int(face[k]), kind

    def _resolve(self, hits, start, end, target):
        """Keep uncertain contacts unless a definite opaque hit settles this segment."""
        issues = ['missing_geometry'] if self._missing_affects(start, end) else []
        passed, uncertain = [], []
        length = np.linalg.norm(end-start)
        if length <= self.tol:
            return {'status':'unknown', 'reason':'coincident_endpoints'}
        ordered = sorted(hits)
        for t, face, kind in ordered:
            if target == face and kind == 'endpoint' and t > .5:
                continue
            optics = self.optics[self.owner[face]]
            if optics == 'glass':
                passed.append(self._ref(face))
                continue
            if kind == 'edge' and optics == 'opaque':
                # Opposite open half-planes across a shared coplanar edge form a
                # solid patch. A lone edge or a frame/glass boundary stays unresolved.
                for u, other, other_kind in ordered:
                    if (other == face or other_kind != 'edge' or abs(t-u)*length > self.tol or
                            self.optics[self.owner[other]] != 'opaque'):
                        continue
                    a,b = self.faces[face], self.faces[other]
                    common = [p for p in a if (p==b).all(axis=1).any()]
                    if len(common)==2 and abs(self.normals[face] @ self.normals[other]) > 1-1e-12:
                        normal = np.cross(common[1]-common[0], self.normals[face])
                        if ((self.centers[face]-common[0])@normal)*((self.centers[other]-common[0])@normal)<0:
                            kind = 'interior'
                            break
            if kind == 'interior' and optics == 'opaque':
                return {'status':'occluded','blocker':self._ref(face),'t':t,'passed':passed}
            issues.append('unknown_optics' if optics=='unknown' else kind)
            uncertain.append(self._ref(face))
        if issues:
            return {'status':'unknown','reason':issues[0], 'unresolved':uncertain, 'passed':passed}
        return {'status':'visible','passed':passed}

    def _missing_affects(self, start, end, *, target_ids=()):
        """Limit missing geometry to a supplied bound; otherwise remain conservatively unknown."""
        if not self.scene.missing:
            return False
        bounds = getattr(self.scene, 'missing_bounds', {})
        if set(bounds) < set(self.scene.missing):
            return True
        lo = np.minimum(start, end) - self.tol
        hi = np.maximum(start, end) + self.tol
        for key, bound in bounds.items():
            if key not in self.scene.missing:
                continue
            blo, bhi = np.asarray(bound[0], dtype=float), np.asarray(bound[1], dtype=float)
            if np.all(hi >= blo) and np.all(lo <= bhi):
                return True
        return False

    def segments(self, origins, ends, *, targets=None):
        """Trace a batch, exempting just the selected target face at its own endpoint."""
        a,b = np.asarray(origins, dtype=float), np.asarray(ends, dtype=float)
        if a.shape!=b.shape or a.ndim!=2 or a.shape[1]!=3 or not np.isfinite([a,b]).all():
            raise ValueError('finite equally shaped (N,3) coordinates required')
        contacts = defaultdict(list)
        for r,t,f,kind in self._hits(a,b):
            contacts[r].append((t,f,kind))
        return [self._resolve(contacts[i], start, end, None if targets is None else targets[i])
                for i,(start,end) in enumerate(zip(a,b))]

    def _cover(self, eye, ids, members, candidates):
        """Certify total occlusion only if nearer opaque triangles cover every target direction."""
        # Project onto a plane normal to a separating coordinate axis. A strict
        # gap in depth makes the shadow union sufficient without a depth guess.
        lo, hi = self.lo[ids].min(axis=0)-eye, self.hi[ids].max(axis=0)-eye
        gap = np.maximum(lo,-hi)
        axis = int(gap.argmax())
        if gap[axis] <= self.tol:
            return None
        sign = 1 if lo[axis]>0 else -1
        def project(points):
            """Map the selected positive half-space to a unit-depth image plane."""
            d = points-eye
            return np.delete(d,axis,axis=-1)/(sign*d[...,axis,None])
        region = shapely.multipoints(project(self.faces[ids].reshape(-1,3))).convex_hull
        if region.area <= 0:
            return None
        faces = np.array(sorted({f for f in candidates if self.scene.parts[self.owner[f]].source_id not in members}),dtype=int)
        if not len(faces):
            return None
        depths = (self.faces[faces,:,axis]-eye[axis])*sign
        faces = faces[(depths.min(axis=1)>self.tol) & (depths.max(axis=1)<gap[axis]-self.tol)]
        if not len(faces):
            return None
        panels = shapely.polygons(project(self.faces[faces]))
        mask = shapely.union_all(panels[shapely.is_valid(panels)])
        min_depth = np.min((self.faces[faces,:,axis]-eye[axis])*sign)
        if mask.contains(region.buffer(self.tol/min_depth)):
            return {'status':'occluded','reason':'opaque_projection_cover_convex_hull',
                    'cover':[self._ref(f) for f in faces]}
        return None

    @staticmethod
    def _barycentric_samples(limit):
        """Return deterministic strictly interior barycentric coordinates."""
        base = (
            (1 / 3, 1 / 3, 1 / 3), (3 / 5, 1 / 5, 1 / 5),
            (1 / 5, 3 / 5, 1 / 5), (1 / 5, 1 / 5, 3 / 5),
            (1 / 2, 1 / 4, 1 / 4), (1 / 4, 1 / 2, 1 / 4),
            (1 / 4, 1 / 4, 1 / 2), (2 / 5, 2 / 5, 1 / 5),
            (2 / 5, 1 / 5, 2 / 5), (1 / 5, 2 / 5, 2 / 5),
        )
        if limit < 1:
            return ()
        out = list(base[:limit])
        k = 1
        while len(out) < limit:
            a = ((k * 2) % 7 + 1) / 10
            b = ((k * 3) % 7 + 1) / 10
            c = 1 - a - b
            if c > 0:
                out.append((a, b, c))
            k += 1
        return tuple(out)

    def _target_samples(self, ordered_faces, budget):
        """Allocate a nested budget across faces and refine the same face."""
        if budget < 1:
            return []
        points = []
        coords = self._barycentric_samples(budget)
        for face in ordered_faces[:budget]:
            points.append((face, coords[0], np.asarray(coords[0]) @ self.faces[face]))
        for level in range(1, len(coords)):
            for face in ordered_faces:
                if len(points) >= budget:
                    return points
                points.append((face, coords[level], np.asarray(coords[level]) @ self.faces[face]))
        return points

    def groups(self, eye_xyz, group_ids, *, samples_per_group=8):
        """Seek a strict interior witness, retaining ambiguity whenever coverage is unproven."""
        eye = np.asarray(eye_xyz,dtype=float)
        result, blockers = {}, defaultdict(set)
        selected = []
        for g in group_ids:
            ids = self.targets[g]
            if not len(ids):
                result[g] = {'status': 'unknown', 'reason': 'missing_target_geometry'}
                continue
            # Prefer larger projected triangles. Ranking never changes the observer weight.
            directions = self.centers[ids]-eye
            depth = np.abs(np.einsum('ij,ij->i',self.normals[ids],directions))
            weight = self.area2[ids]*depth/np.maximum(np.linalg.norm(directions,axis=1),self.tol)**3
            order = np.argsort(-weight,kind='stable')
            order = order[(depth[order]>self.tol) & (self.heights[ids[order]].min(axis=1)>3*self.tol)]
            selected.extend((g, face, bary, point) for face, bary, point in self._target_samples(
                ids[order].tolist(), samples_per_group))
        if selected:
            faces = np.array([face for _, face, _, _ in selected])
            points = np.array([point for _, _, _, point in selected])
            lines = self.segments(np.broadcast_to(eye,(len(points),3)),points,targets=faces)
            for (g,f,bary,point),line in zip(selected,lines):
                if line['status']=='visible' and g not in result:
                    result[g] = {**line,'witness':self._ref(f),'point':point.tolist(),
                                 'witness_point_world_m':point.tolist(),
                                 'witness_barycentric':list(bary)}
                if line['status']=='occluded':
                    # Proof candidates need the full source/part identity; part IDs may repeat across IFC sources.
                    blocker = line['blocker']
                    blockers[g].add((blocker['source_id'], blocker['part_id']))
        for g in group_ids:
            if g in result:
                continue
            members = self.scene.groups[g]
            complete = all(self.members[m] and m not in self.scene.missing for m in members)
            proof = None
            if complete and blockers[g]:
                # All faces of encountered parts may support a proof, including
                # the other triangle of a panel hit away from its diagonal.
                candidates = [f for i,p in enumerate(self.scene.parts)
                              if (p.source_id, p.part_id) in blockers[g] and self.optics[i] == "opaque"
                              for f in range(self.ranges[i],self.ranges[i+1])]
                proof = self._cover(eye,self.targets[g],members,candidates)
            target_bbox = self.faces[self.targets[g]].reshape(-1, 3)
            target_lo, target_hi = target_bbox.min(axis=0), target_bbox.max(axis=0)
            missing_target = self._missing_affects(
                np.minimum(eye, target_lo), np.maximum(eye, target_hi))
            result[g] = proof or {'status':'unknown','reason':('missing_geometry' if not complete or missing_target
                                                              else 'no_positive_area_witness_or_cover'),
                                  'sample_blockers':sorted(part_id for _, part_id in blockers[g])}
        return result
