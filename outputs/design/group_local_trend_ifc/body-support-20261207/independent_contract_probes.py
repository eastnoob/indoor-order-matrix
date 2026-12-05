"""Probe Body support contracts independently of the implementation regression suite."""

from hashlib import file_digest
import json
from pathlib import Path
import sys

from shapely.geometry import Polygon, box

W = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(W))

from adapters.ifc_local_trend_geometry import prepare_wall_support_roster
from test.test_group_local_trend_wall_geometry import _height_handoff_record


def digest(path):
    """Bind each probe result to the exact candidate bytes inspected."""
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def prepare(record, domain):
    """Exercise the public adapter with one real source record."""
    wall, = prepare_wall_support_roster((record,), domain=domain, domain_ref="independent-room")
    return wall


def main():
    """Check exact rotated native endpoints and three established Body behaviors."""
    target = Path(sys.argv[1])
    paths = ("adapters/ifc_local_trend_geometry.py",
             "test/test_group_local_trend_wall_geometry.py",
             "test/test_group_local_trend_body_support.py")
    before = {path: digest(W / path) for path in paths}
    probes = []
    # Every coordinate is exactly representable; the axis is the pair of short
    # edge midpoints of this rectangle. A decimal tolerance is unnecessary.
    record = {"wall_id": "exact-rotated-native",
              "axis": {"kind": "line", "start": (-2., 1.5), "end": (4., 9.5)},
              "body_projection": {"source_ref": "body",
                                  "geometry": Polygon(((0., 0.), (6., 8.), (2., 11.), (-4., 3.)))}}
    wall = prepare(record, box(-10., -10., 20., 20.))
    probes.append({"name": "exact_rotated_native_axis_covers_rectangle",
                   "expected_support_status": "computed",
                   "actual_support_status": wall.coverage["support_status"],
                   "actual_length_m": wall.supported_length_m,
                   "pass": wall.coverage["support_status"] == "computed" and wall.supported_length_m == 10.})
    record = _height_handoff_record("native_axis", False)
    record["axis"] = {"kind": "line", "start": (2., .5), "end": (8., .5)}
    wall = prepare(record, box(-1., -1., 11., 2.))
    probes.append({"name": "short_native_axis_keeps_independent_height",
                   "pass": wall.coverage["support_status"] == "partial"
                   and wall.supported_length_m == 6. and wall.height_m == 4.5})
    record = _height_handoff_record("native_axis", False)
    record["physical_section"] = {"source_ref": "empty-window-cut", "geometry": Polygon()}
    wall = prepare(record, box(0., 1., 10., 5.))
    probes.append({"name": "body_boundary_survives_empty_window_cut",
                   "pass": wall.coverage["support_status"] == "computed"
                   and wall.supported_length_m == 10. and wall.height_m == 4.5})
    record = _height_handoff_record("strict_prism", False)
    record["axis"] = {"kind": "invalid-source-axis"}
    record["representation_failures"] = ({"reason": "axis_decode_failed"},)
    wall = prepare(record, box(-1., -1., 11., 2.))
    probes.append({"name": "body_fallback_does_not_inherit_axis_failure",
                   "pass": wall.coverage["support_status"] == "computed"
                   and wall.height_m == 4.5 and bool(wall.coverage["direction_source_diagnostics"])})
    after = {path: digest(W / path) for path in paths}
    report = {"schema": "independent-body-contract-probes/1", "candidate_hashes": before,
              "candidate_unchanged_during_probes": before == after, "probes": probes,
              "pass": before == after and all(probe["pass"] for probe in probes)}
    assert not target.exists()
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
