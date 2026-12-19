"""Finite 3D sight lines over shared target and blocker triangle geometry."""
from __future__ import annotations

from collections import defaultdict
import numpy as np
import shapely
import trimesh


class _FaceBounds:
    """Batch finite segment pruning against a hierarchy of padded world-space boxes."""

    def __init__(self, lo, hi, tolerance):
        """Pack nearby triangle boxes by spatial key without changing any vertex."""
        centers = .5 * lo + .5 * hi
        span = np.maximum(np.ptp(centers, axis=0), tolerance)
        cells = ((centers - centers.min(axis=0)) / span * 1023).astype(np.uint32)
        # Interleave the three coordinates for locality. Quantization affects
        # only traversal order. Every parent encloses the full precision bounds.
        keys = np.zeros(len(lo), dtype=np.uint32)
        for bit in range(10):
            for axis in range(3):
                keys |= ((cells[:, axis] >> bit) & 1) << (3 * bit + axis)
        self.order = np.argsort(keys, kind="stable")
        left, right = lo[self.order] - tolerance, hi[self.order] + tolerance
        self.levels = [(left, right)]
        while len(left) > 1:
            left = np.minimum.reduceat(left, np.arange(0, len(left), 4), axis=0)
            right = np.maximum.reduceat(right, np.arange(0, len(right), 4), axis=0)
            self.levels.append((left, right))

    def query(self, origins, ends):
        """Discard a box only when its three slab intervals have no common segment point."""
        delta = ends - origins
        ray, node = np.arange(len(origins)), np.zeros(len(origins), dtype=np.int64)
        for lo, hi in reversed(self.levels[:-1]):
            children = (4 * node[:, None] + np.arange(4)).ravel()
            valid = children < len(lo)
            node, ray = children[valid], np.repeat(ray, 4)[valid]
            entry, exit_at = np.zeros(len(ray)), np.ones(len(ray))
            for axis in range(3):
                direction = delta[ray, axis]
                a = lo[node, axis] - origins[ray, axis]
                b = hi[node, axis] - origins[ray, axis]
                parallel = direction == 0
                # Parallel rays must lie inside this slab. Other axes still
                # constrain the shared [0,1] parameter interval.
                entry[parallel & ((a > 0) | (b < 0))] = np.inf
                with np.errstate(over="ignore"):
                    a = np.divide(a, direction, out=np.full_like(a, -np.inf), where=~parallel)
                    b = np.divide(b, direction, out=np.full_like(b, np.inf), where=~parallel)
                np.maximum(entry, np.minimum(a, b), out=entry)
                np.minimum(exit_at, np.maximum(a, b), out=exit_at)
            keep = entry <= exit_at
            node, ray = node[keep], ray[keep]
            if not len(ray):
                break
        return ray, self.order[node]


def _optics(part, exceptions):
    """Resolve only exceptions that name this glass part, type or physical material."""
    # ASHRAE 189.1-2023 Addendum t §8.12(c) tests exterior views. A patterned
    # pane with VT .60 and open fraction .25 falls below .20, yet a ray through
    # its opening can pass. Only the actual opaque pattern blocks that ray.
    if part.optics == 'glass' and exceptions.intersection((part.part_id, part.type_id, *part.material_ids)):
        return 'opaque'
    return part.optics


class Visibility:
    """Prune by a planar index or a dense 3D hierarchy, then test the original metric triangles."""

    def __init__(self, scene, *, glass_exceptions=(), tolerance_m=1e-7):
        """Resolve the visibility recipe without indexing faces on a warm read."""
        if not 0 < tolerance_m < np.inf:
            raise ValueError('positive finite length tolerance required')
        self.scene, self.tol = scene, tolerance_m
        if isinstance(glass_exceptions, str):
            raise ValueError("supply glass exception identities as a collection")
        self.glass_exceptions = frozenset(glass_exceptions)
        if any(not isinstance(key, str) or not key.strip() for key in self.glass_exceptions):
            raise ValueError("glass exceptions require nonempty identities")
        self.optics = [_optics(part, self.glass_exceptions) for part in scene.parts]
        self.targets = None

    def _ensure_faces(self):
        """Prepare triangle data once, on the first query requiring actual geometry."""
        if self.targets is not None:
            return
        scene = self.scene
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
            if len(self.active) > 4096:
                self.index = _FaceBounds(self.lo[self.active], self.hi[self.active], self.tol)
            else:
                self.index = shapely.STRtree(shapely.box(*(self.lo[self.active,:2]-self.tol).T,
                                                       *(self.hi[self.active,:2]+self.tol).T))
        if isinstance(self.index, _FaceBounds):
            ray, idx = self.index.query(origins, ends)
        else:
            lines = shapely.linestrings(np.stack([origins[:,:2], ends[:,:2]], axis=1))
            vertical = (origins[:,:2] == ends[:,:2]).all(axis=1)
            lines[vertical] = shapely.points(origins[vertical,:2])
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
        for r, f in zip(ray[~valid], face[~valid]):
            # Clip the full segment against the triangle's three edge half-planes.
            # A planar index hit alone is not a coplanar triangle contact.
            endpoints = np.stack((origins[r], ends[r]))
            distances = trimesh.triangles.points_to_barycentric(
                self.faces[[f, f]], endpoints, method='cross') * self.heights[f] + self.tol
            entry, exit_at = 0., 1.
            for a, b in distances.T:
                if a < 0 and b < 0:
                    break
                if a < 0:
                    entry = max(entry, a / (a - b))
                elif b < 0:
                    exit_at = min(exit_at, a / (a - b))
            else:
                if entry <= exit_at:
                    yield int(r), float(entry), int(f), 'coplanar'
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
        """Require both clear geometry and declared scene coverage to prove visibility."""
        missing_sources = self._missing_sources_affect(start, end)
        issues = ['missing_geometry'] if missing_sources else []
        passed, uncertain = [], []
        length = np.linalg.norm(end-start)
        if length <= self.tol:
            return {'status':'unknown', 'reason':'coincident_endpoints', 'reasons':['coincident_endpoints']}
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
        coverage_issue = self._coverage_issue(start, end)
        if coverage_issue is not None:
            issues.append(coverage_issue)
        if issues:
            affected = list(dict.fromkeys(
                [*missing_sources, *(item["source_id"] for item in uncertain)]
            ))
            coverage = getattr(self.scene, "coverage", None)
            return {
                'status':'unknown',
                'reason':issues[0],
                'reasons':list(dict.fromkeys(issues)),
                'unresolved':uncertain,
                'passed':passed,
                'affecting_sources':affected,
                'coverage_evidence_refs':[] if coverage is None else list(coverage.evidence_refs),
            }
        return {'status':'visible','passed':passed}

    def _missing_sources_affect(self, start, end, *, volume=False):
        """Intersect missing bounds with a segment or a conservative group query box."""
        missing = getattr(self.scene, "missing", {})
        if not missing:
            return ()
        bounds = getattr(self.scene, 'missing_bounds', {})
        affected = set(missing) - set(bounds)
        delta = end - start
        moving = delta != 0
        for key, bound in bounds.items():
            if key not in missing:
                continue
            lo, hi = np.asarray(bound[0]) - self.tol, np.asarray(bound[1]) + self.tol
            if np.any(np.maximum(start, end) < lo) or np.any(np.minimum(start, end) > hi):
                continue
            # Parallel axes already passed the bounds test. For a finite ray the
            # three slab intervals must share a single point within [0, 1].
            if not volume and moving.any():
                a = (lo - start)[moving] / delta[moving]
                b = (hi - start)[moving] / delta[moving]
                if max(0., np.minimum(a, b).max()) > min(1., np.maximum(a, b).min()):
                    continue
            affected.add(key)
        return tuple(sorted(affected))

    def _coverage_issue(self, start, end):
        """Require the complete finite sight segment to lie in a declared query domain."""
        coverage = getattr(self.scene, "coverage", None)
        if coverage is None:
            return "scene_coverage_unproven"
        bounds = np.asarray(getattr(coverage, "bounds", ()), dtype=float)
        if bounds.shape != (2, 3) or not np.isfinite(bounds).all() or np.any(bounds[0] > bounds[1]):
            return "scene_coverage_invalid"
        lo, hi = np.minimum(start, end), np.maximum(start, end)
        if np.any(lo < bounds[0] - self.tol) or np.any(hi > bounds[1] + self.tol):
            return "outside_scene_coverage"
        return None

    def segments(self, origins, ends, *, targets=None):
        """Trace a batch, exempting just the selected target face at its own endpoint."""
        a,b = np.asarray(origins, dtype=float), np.asarray(ends, dtype=float)
        if a.shape!=b.shape or a.ndim!=2 or a.shape[1]!=3 or not np.isfinite([a,b]).all():
            raise ValueError('finite equally shaped (N,3) coordinates required')
        self._ensure_faces()
        contacts = defaultdict(list)
        for r,t,f,kind in self._hits(a,b):
            contacts[r].append((t,f,kind))
        return [self._resolve(contacts[i], start, end, None if targets is None else targets[i])
                for i,(start,end) in enumerate(zip(a,b))]

    def _cover(self, eye, ids, members, candidates):
        """Certify total occlusion only if nearer opaque triangles cover every target direction."""
        # Use a view-aligned projection plane so a common world rotation cannot
        # remove a proof that was available in the original coordinate axes.
        target_points = self.faces[ids].reshape(-1, 3)
        direction = target_points.mean(axis=0) - eye
        direction_length = np.linalg.norm(direction)
        if direction_length <= self.tol:
            return None
        direction /= direction_length
        target_depths = (target_points - eye) @ direction
        nearest_target_depth = target_depths.min()
        if nearest_target_depth <= self.tol:
            return None
        reference = np.eye(3)[np.argmin(np.abs(direction))]
        horizontal = np.cross(direction, reference)
        horizontal /= np.linalg.norm(horizontal)
        vertical = np.cross(direction, horizontal)

        def project(points):
            """Map forward geometry onto a view-aligned unit-depth image plane."""
            delta = points-eye
            depth = delta @ direction
            return np.stack((delta @ horizontal / depth, delta @ vertical / depth), axis=-1)

        region = shapely.multipoints(project(target_points)).convex_hull
        if region.area <= 0:
            return None
        faces = np.array(sorted({f for f in candidates if self.scene.parts[self.owner[f]].source_id not in members}),dtype=int)
        if not len(faces):
            return None
        depths = (self.faces[faces] - eye) @ direction
        faces = faces[(depths.min(axis=1) > self.tol)
                      & (depths.max(axis=1) < nearest_target_depth - self.tol)]
        if not len(faces):
            return None
        min_depth = np.min((self.faces[faces] - eye) @ direction)
        required = region.buffer(self.tol/min_depth)
        projected = project(self.faces[faces])
        lo, hi = projected.min(axis=1), projected.max(axis=1)
        left, bottom, right, top = required.bounds
        # Only triangles intersecting the required footprint can contribute.
        # Reject impossible covers first to avoid unnecessary dense unions.
        near = (hi[:, 0] >= left) & (lo[:, 0] <= right) & (hi[:, 1] >= bottom) & (lo[:, 1] <= top)
        if (not near.any() or np.any(lo[near].min(axis=0) > [left, bottom])
                or np.any(hi[near].max(axis=0) < [right, top])):
            return None
        faces = faces[near]
        panels = shapely.polygons(projected[near])
        valid = shapely.is_valid(panels)
        mask = shapely.union_all(panels[valid])
        if mask.contains(required):
            return {'status':'occluded','reason':'opaque_projection_cover_convex_hull',
                    'cover':[self._ref(f) for f in faces[valid]]}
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
        # Refine on nested dyadic grids. Odd numerators avoid repeating any
        # previous grid point, even with a large single-face sampling budget.
        denominator = 8
        while len(out) < limit:
            for i in range(1, denominator - 1, 2):
                for j in range(1, denominator - i):
                    out.append((i / denominator, j / denominator, (denominator - i - j) / denominator))
                    if len(out) == limit:
                        return tuple(out)
            denominator *= 2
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
        self._ensure_faces()
        eye = np.asarray(eye_xyz,dtype=float)
        result, blockers, unknown_samples = {}, defaultdict(set), defaultdict(list)
        selected = []
        sample_counts = defaultdict(int)
        absent = {}
        for g in group_ids:
            ids = self.targets[g]
            absent[g] = {m: self.scene.missing.get(m, 'missing_target_geometry')
                         for m in self.scene.groups[g] if not self.members[m] or m in self.scene.missing}
            if not len(ids):
                result[g] = {'status': 'unknown', 'reason': 'missing_target_geometry',
                             'affecting_sources': sorted(absent[g]), 'missing_members': absent[g]}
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
                sample_index = sample_counts[g]
                sample_counts[g] += 1
                if line['status']=='visible' and g not in result:
                    result[g] = {**line,'witness':self._ref(f),'point':point.tolist(),
                                 'witness_point_world_m':point.tolist(),
                                 'witness_barycentric':list(bary)}
                if line['status']=='occluded':
                    # Proof candidates need source and part identity; part IDs may repeat across sources.
                    blocker = line['blocker']
                    blockers[g].add((blocker['source_id'], blocker['part_id']))
                if line['status']=='unknown':
                    unknown_samples[g].append({
                        'sample_index':sample_index,
                        'target':self._ref(f),
                        'point_world_m':point.tolist(),
                        'barycentric':list(bary),
                        'reasons':list(line.get('reasons', (line.get('reason', 'unresolved'),))),
                        'affecting_sources':list(line.get('affecting_sources', ())),
                        'unresolved':line.get('unresolved', []),
                        'coverage_evidence_refs':line.get('coverage_evidence_refs', []),
                    })
        for g in group_ids:
            if g in result:
                if absent[g]:
                    result[g]['missing_members'] = absent[g]
                # A confirmed visible witness makes the group visible, but it
                # does not erase other sampled rays that remain unresolved.
                # Keep those diagnostics so downstream consumers can bound
                # the evidence instead of mistaking a witness for full support.
                if unknown_samples[g]:
                    result[g]['unknown_samples'] = unknown_samples[g]
                    result[g]['unknown_reasons'] = list(dict.fromkeys(
                        reason
                        for sample in unknown_samples[g]
                        for reason in sample['reasons']
                    ))
                    result[g]['unknown_affecting_sources'] = list(dict.fromkeys(
                        source_id
                        for sample in unknown_samples[g]
                        for source_id in sample['affecting_sources']
                    ))
                if blockers[g]:
                    result[g]['sample_blockers'] = [
                        {'source_id': source_id, 'part_id': part_id}
                        for source_id, part_id in sorted(blockers[g])
                    ]
                continue
            members = self.scene.groups[g]
            complete = all(self.members[m] and m not in self.scene.missing for m in members)
            proof = None
            proof_error = None
            if complete and blockers[g]:
                # All faces of encountered parts may support a proof, including
                # the other triangle of a panel hit away from its diagonal.
                candidates = [f for i,p in enumerate(self.scene.parts)
                              if (p.source_id, p.part_id) in blockers[g] and self.optics[i] == "opaque"
                              for f in range(self.ranges[i],self.ranges[i+1])]
                try:
                    proof = self._cover(eye,self.targets[g],members,candidates)
                except shapely.errors.GEOSException as error:
                    # A topology failure in this optional proof cannot erase
                    # unrelated witnesses or turn sampled misses into certainty.
                    proof_error = f'projection_cover_failed:{type(error).__name__}'
            target_bbox = self.faces[self.targets[g]].reshape(-1, 3)
            target_lo, target_hi = target_bbox.min(axis=0), target_bbox.max(axis=0)
            missing_target = self._missing_sources_affect(
                np.minimum(eye, target_lo), np.maximum(eye, target_hi), volume=True)
            if proof is not None:
                result[g] = proof
                continue
            sources = tuple(sorted({
                source_id
                for sample in unknown_samples[g]
                for source_id in sample['affecting_sources']
            } | set(missing_target) | set(absent[g])))
            reasons = list(dict.fromkeys(
                [reason for sample in unknown_samples[g] for reason in sample['reasons']]
                + (['missing_geometry'] if not complete or missing_target else [])
                + ([proof_error] if proof_error else [])
            ))
            if not reasons:
                reasons.append('no_positive_area_witness_or_cover')
            result[g] = {
                'status':'unknown',
                'reason':reasons[0],
                'reasons':reasons,
                'affecting_sources':list(sources),
                'missing_members':absent[g],
                'unknown_samples':unknown_samples[g],
                'sample_blockers':[
                    {'source_id':source_id,'part_id':part_id}
                    for source_id,part_id in sorted(blockers[g])
                ],
            }
        return result
