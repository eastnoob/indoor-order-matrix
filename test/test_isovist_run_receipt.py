"""Verify the standalone IFC report from a real reducer, owner and IFC fixture."""

import hashlib
import json

from ..features.isovist_evidence_package import run_isovist_package
from ..scripts.design.group_level.isovist_run_receipt import publish
from .test_isovist_owner import model, observed


def test_publication_matches_raw_bytes_and_physical_areas(observed, tmp_path):
    """Check externally pinned targets and the separate area and group denominators."""
    owner, _ = observed
    result = run_isovist_package(scene_id="example", current_owner=owner)
    report = publish(tmp_path, result, 1., 8, 0.)
    assert report["cells"]["bounded_weight"] == 8.
    assert report["groups"]["bounded_weight"] == 1.
    assert report["occupied_area_m2"] == 1.
    replay = json.loads((tmp_path / "readback.json").read_bytes())
    assert len(replay["selected"]) == 2 and replay["freshness"] == "fresh"
    assert hashlib.sha256((tmp_path / "isovist.json").read_bytes()).hexdigest() == replay["sha256"]
