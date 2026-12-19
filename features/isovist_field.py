"""Direct sight coverage of free eye locations and original furniture groups, in m²."""

from collections import defaultdict
import json
from math import fsum, isclose, isfinite

import numpy as np

from .field_core import _json_value


def _station(piece):
    """Keep the support of failed locations without sending invalid points to the backend."""
    eye, reason = piece.eye_xyz, piece.reason
    if eye is None or len(eye) != 3 or not all(map(isfinite, eye)):
        eye, reason = None, reason or "eye_unavailable"
    return dict(piece_id=piece.piece_id, target_id=piece.target_id, area_m2=piece.area_m2,
                xy=_json_value(piece.xy), eye_xyz=_json_value(eye), reason=reason)


def _query_rows(stations, group_ids, visibility, samples_per_group):
    """Query one observer at a time and intern the complete evidence behind each decision."""
    records, indices, pair_rows, group_rows = [], {}, [], []

    def intern(record):
        """Share repeated clear paths without merging distinct blockers or witnesses."""
        key = json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False)
        if key not in indices:
            indices[key] = len(records)
            records.append(_json_value(record))
        return indices[key]

    eyes = [item["eye_xyz"] for item in stations]
    failed = [intern(dict(status="unknown", reason=item["reason"])) if eye is None else None
              for item, eye in zip(stations, eyes)]
    for i, eye in enumerate(eyes):
        # Entries start at the diagonal. A failed eye cannot even certify its own contact.
        if eye is None:
            pair_rows.append([failed[i]] * (len(eyes) - i))
            group_rows.append([failed[i]] * len(group_ids))
            continue
        row = failed[i:]
        row[0] = intern(dict(status="visible", reason="self"))
        pending = [j for j in range(i + 1, len(eyes)) if eyes[j] is not None]
        if pending:
            ends = np.asarray([eyes[j] for j in pending], dtype=float)
            rays = visibility.segments(np.broadcast_to(eye, ends.shape), ends)
            for j, ray in zip(pending, rays, strict=True):
                row[j - i] = intern(ray)
        pair_rows.append(row)
        hits = visibility.groups(eye, group_ids, samples_per_group=samples_per_group) if group_ids else {}
        if hits.keys() != set(group_ids):
            raise ValueError("expected one decision for each original group")
        group_rows.append([intern(hits[key]) for key in group_ids])
    return dict(records=records, pair_rows=pair_rows, group_rows=group_rows)


def sight_relation(relations, observer_index, *, piece_index=None, group_id=None):
    """Look up a decision. Pair witnesses use the direction from lower to higher index."""
    if (piece_index is None) == (group_id is None):
        raise ValueError("specify exactly one piece or group")
    if observer_index < 0 or (piece_index is not None and piece_index < 0):
        raise IndexError("station indices must be nonnegative")
    if group_id is None:
        i, j = sorted((observer_index, piece_index))
        code = relations["pair_rows"][i][j - i]
    else:
        code = relations["group_rows"][observer_index][relations["group_ids"].index(group_id)]
    return relations["records"][code]


def relation_context(inputs, samples_per_group):
    """Rebuild the station and target addresses needed to validate cached rows without rays."""
    if type(samples_per_group) is not int or samples_per_group < 1:
        raise ValueError("a positive integral group sampling budget is required")
    stations = [_station(piece) for piece in inputs.pieces]
    cells = [dict(target_id=c.target_id, row=c.row, column=c.column, value=c.value,
                  raw_status=c.raw_status, area_m2=c.area_m2, explanation=c.explanation)
             for c in inputs.cells]
    return dict(cells=cells, pieces=stations, group_ids=list(inputs.group_ids),
                samples_per_group=samples_per_group, plane=_json_value(inputs.plane),
                observation_sampling_mode=inputs.observation_sampling_mode,
                result_ref=_json_value(inputs.result_ref), conditions=list(inputs.conditions),
                known_area_m2=inputs.known_area_m2, unknown_area_m2=inputs.unknown_area_m2)


def calculate_isovist_field(inputs, visibility, *, samples_per_group=8):
    """Save all contact evidence before integrating either kind of target."""
    raw = relation_context(inputs, samples_per_group)
    raw.update(_query_rows(raw["pieces"], inputs.group_ids, visibility, samples_per_group))
    return recompute_isovist_field(raw)


def recompute_isovist_field(relations):
    """Integrate saved relations without geometry, visibility queries or published summaries."""
    pieces, group_ids = relations["pieces"], relations["group_ids"]
    pairs, hits = relations["pair_rows"], relations["group_rows"]
    areas = [p["area_m2"] for p in pieces]
    n = len(areas)
    if (len(pairs) != n or len(hits) != n or len(set(group_ids)) != len(group_ids)
            or len({p["piece_id"] for p in pieces}) != n
            or any(len(row) != n - i for i, row in enumerate(pairs))
            or any(len(row) != len(group_ids) for row in hits)):
        raise ValueError("incomplete or ambiguous sight relations")
    known, unknown = relations["known_area_m2"], relations["unknown_area_m2"]
    if (not isfinite(unknown) or unknown < 0 or any(a <= 0 or not isfinite(a) for a in areas)
            or not isclose(fsum(areas), known, rel_tol=1e-10)):
        raise ValueError("invalid observer area")
    denominator = None if unknown else known
    statuses = [r["status"] for r in relations["records"]]
    if not set(statuses) <= {"visible", "unknown", "occluded"}:
        raise ValueError("unsupported sight status")

    def coverage(visible, unresolved):
        """Unknown eligibility prevents normalization, unlike unresolved sight over known area."""
        lower = min(1.0, visible / denominator) if denominator else None
        upper = min(1.0, (visible + unresolved) / denominator) if denominator else None
        result = dict(A=denominator, V=visible, U=unresolved, lower=lower, upper=upper,
                      value=None if unresolved else lower, known_area_m2=known, unknown_area_m2=unknown,
                      conditions=list(relations["conditions"]))
        if not areas:
            # Preserve the zero-area numeric shape while explaining why no scalar can be observed.
            result["reason"] = "no_eye_points"
        return result

    def integrate(codes):
        """Every observer contributes its full area once, regardless of hit multiplicity."""
        visible, unresolved = [], []
        for area, code in zip(areas, codes, strict=True):
            if type(code) is not int or not 0 <= code < len(statuses):
                raise ValueError("invalid sight record index")
            if statuses[code] == "visible":
                visible.append(area)
            elif statuses[code] == "unknown":
                unresolved.append(area)
        return coverage(fsum(visible), fsum(unresolved))

    by_cell = defaultdict(dict)
    for i, piece in enumerate(pieces):
        # Mirror the strict upper triangle to recover all observers of this target.
        codes = [pairs[j][i - j] for j in range(i)]
        codes.extend(pairs[i])
        item = integrate(codes)
        by_cell[piece["target_id"]][piece["piece_id"]] = dict(item, area_m2=areas[i])
    cells = {}
    for key, parts in by_cell.items():
        # Average over target area too. A disconnected sliver gets no extra vote.
        area = fsum(p["area_m2"] for p in parts.values())
        v, u = (fsum(p[q] * p["area_m2"] for p in parts.values()) / area for q in ("V", "U"))
        cells[key] = dict(coverage(v, u), area_m2=area, pieces=parts)
    groups = {key: integrate(row[j] for row in hits) for j, key in enumerate(group_ids)}
    return dict(relations=relations, cells=cells, groups=groups)
