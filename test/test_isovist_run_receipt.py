"""Verify the standalone IFC report from a real reducer, owner and IFC fixture."""

from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sys

from scripts.design.group_level import isovist_run_receipt, run_isovist_ifc

from ..features.isovist_evidence_package import run_isovist_package
from ..scripts.design.group_level.isovist_run_receipt import publish
from .test_isovist_owner import computations, model, observed


def test_publication_matches_raw_bytes_and_physical_areas(observed, tmp_path):
    """Check externally pinned targets and the separate area and group denominators."""
    owner, _ = observed
    result = run_isovist_package(scene_id="example", current_owner=owner)
    report = publish(tmp_path, result, 1., 8, 0.)
    assert report["free_space_cache_hit"] is report["visibility_cache_hit"] is False
    assert all(report[name + "_seconds"] >= 0
               for name in ("scope", "free_space", "scene", "visibility", "publication"))
    assert report["cells"]["bounded_weight"] == 8.
    assert report["groups"]["bounded_weight"] == 1.
    assert report["occupied_area_m2"] == 1.
    replay = json.loads((tmp_path / "readback.json").read_bytes())
    assert len(replay["selected"]) == 2 and replay["freshness"] == "fresh"
    assert hashlib.sha256((tmp_path / "isovist.json").read_bytes()).hexdigest() == replay["sha256"]


def test_cli_reuses_across_outputs_and_refinements(observed, tmp_path, monkeypatch, computations):
    """Drive CLI options through the real owner, using a fixture instead of opening Blender."""
    owner, _ = observed
    source = tmp_path / "fixture.ifc"
    receipt = {"source": {"path": str(source), "sha256": "fixture"}, "eye_height_m": 1.5}

    def native(*, output, **options):
        """Use the fixture's current capture with a fresh session in every output folder."""
        Path(output).mkdir()
        return type(owner)(capture_current=owner.capture_current,
                           session=type(owner.session)(owner.session.domain_session)), receipt

    def publish_status(folder, result, spacing, budget, elapsed):
        """Observe both actual cache decisions without rendering all the map variants."""
        return [result.free_space_cache_hit, result.cache_hit]

    def finer_grid(base, *, spacing_m, eye_height_m):
        """Keep the three metre fixture extent and increase its sampling density."""
        observed = base.capture_current()
        grid = type(observed.isovist.sampling)((0, 0), spacing_m, 6, 6)
        updated = replace(observed, isovist=replace(observed.isovist, sampling=grid))
        return type(base)(capture_current=lambda: updated, session=base.session)

    def invoke(label, *extra):
        """Read the calculation status returned to a new CLI output directory."""
        out = tmp_path / label
        monkeypatch.setattr(sys, "argv", [
            "run_isovist_ifc", "--source-ifc", str(source), "--output", str(out),
            "--intended-domain", "fixture", "--authority", "fixture", *extra])
        run_isovist_ifc.main()
        manifest = json.loads((out / "manifest.json").read_bytes())
        assert manifest["owner_preparation_seconds"] >= 0
        assert "owner_preparation_seconds" not in manifest["owner"]
        return manifest["cases"]

    # CLI modules use absolute imports. Bind the same package module as the
    # owner fixture so class identities and kernel counters refer to one load.
    monkeypatch.setattr(run_isovist_ifc, "run_isovist_package", run_isovist_package)
    monkeypatch.setattr(run_isovist_ifc, "prepare_native_owner", native)
    monkeypatch.setattr(run_isovist_ifc, "owner_for_sampling", finer_grid)
    monkeypatch.setattr(isovist_run_receipt, "publish", publish_status)
    assert invoke("first") == {"base": [False, False]}
    assert source.with_suffix(".order_analyzer").is_dir()
    assert invoke("second", "--refine") == {
        "base": [True, True], "more-targets": [True, False], "finer-grid": [False, False]}
    assert computations() == (2, 3)
    flat = str(tmp_path / "shared")
    assert invoke("third", "--cache-dir", flat) == {"base": [False, False]}
    assert invoke("fourth", "--cache-dir", flat) == {"base": [True, True]}
    assert invoke("disabled", "--cache-dir", flat, "--no-cache") == {"base": [False, False]}
    assert computations() == (4, 5)
