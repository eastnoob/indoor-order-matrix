"""Guard the fresh IFC transaction against replacing intent or reusing old inputs."""

import json

import pytest

from scripts.design.group_level import isovist_native_scope as native


def test_unconfirmed_outline_cannot_start_a_capture(tmp_path):
    """A geometrically plausible outline alone does not carry user intent."""
    model = tmp_path / "model.ifc"
    model.write_bytes(b"source")
    intent = tmp_path / "intent.json"
    intent.write_text(json.dumps({
        "source": native._pin(model),
        "analysis_plane": {"name": "plane", "origin": [0, 0, 0],
                           "basis": [[1, 0, 0], [0, 1, 0], [0, 0, 1]]},
        "outline": {"type": "Polygon", "coordinates": [[[0, 0], [2, 0], [0, 2], [0, 0]]]},
    }))
    with pytest.raises(ValueError, match="confirmed"):
        native.prepare_native_owner(source_ifc=model, intended_domain=intent,
                                    output=tmp_path / "new", spacing_m=1, authority="requested region")
    assert not (tmp_path / "new").exists()


def test_grid_covers_translated_edges_and_refines_about_same_origin():
    """Include the small edge fragments of an arbitrarily translated footprint."""
    coarse = native._sampling((-2.3, 7.5, 0.1, 10.6), 1.)
    fine = native._sampling((-2.3, 7.5, 0.1, 10.6), .5)
    assert coarse.origin == fine.origin == (-2.3, 7.5)
    assert (coarse.n_rows, coarse.n_cols) == (4, 3)
    assert (fine.n_rows, fine.n_cols) == (7, 5)
    for invalid in (True, 0, -1, float("inf"), float("nan")):
        with pytest.raises(ValueError):
            native._sampling((1, 1, 2, 2), invalid)


def test_capture_substitution_is_rejected_before_reopening_ifc(tmp_path):
    """A receipt and its linked capture must both match their independent pins."""
    capture = tmp_path / "capture.json"
    capture.write_text('{"id": 1}')
    source = {"path": "test.ifc"}
    receipt = tmp_path / "capture_receipt.json"
    receipt.write_text(json.dumps({"binary": str(native.BINARY), "source": source,
                                   "capture": native._pin(capture)}))
    sha = native._pin(receipt)["sha256"]
    capture.write_text('{"id": 2}')
    with pytest.raises(ValueError, match="capture bytes"):
        native._current_capture(source, receipt, sha)
    receipt.write_text("{}")
    with pytest.raises(ValueError, match="receipt digest"):
        native._current_capture(source, receipt, sha)
