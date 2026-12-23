"""Check the Local Trend height against the actual selected source coordinates."""

import pytest

from ..adapters.ifc_evidence_preflight import inspect_ifc, run_ifc_batch
from ..adapters.ifc_preflight_consumers import prepare_checked_local_trend
from ..features.group_local_trend_evidence_package import GROUP_CHANNEL
from ..features.group_local_trend_inputs import build_group_local_trend_facts
from .test_ifc_evidence_jobs import _confirm, _write_room
from .test_isovist_scene import _mesh, model


def _height_room(model, tmp_path):
    """Keep a high referenced point, a higher unused point and a different vertical substitute."""
    source = tmp_path / "height.ifc"
    _write_room(model, source)
    first, second = model.by_type("IfcFurniture")
    item, = _mesh(model, first, 1., representation="Analysis").Items
    item.Coordinates.CoordList = [
        (1000., 1000., 0.), (1800., 1000., 0.), (1000., 1400., 1100.),
        (1500., 1500., 1200.), (1500., 1500., 2500.), (1500., 1500., 8000.),
        (1500., 1500., 99000.),
    ]
    item.Faces = (*item.Faces, model.createIfcIndexedPolygonalFace(CoordIndex=[4, 5, 6]))
    # This member's Analysis has height but no plan area. Only Trend switches to Body.
    _mesh(model, second, 3., representation="Analysis")
    model.write(str(source))
    return source, _confirm(source), f"ifc-object:{first.GlobalId}", f"ifc-object:{second.GlobalId}"


def test_height_respects_source_faces_without_switching_trend_projection(model, tmp_path):
    """Include degenerate-face vertices, exclude unused ones and preserve per-use choices."""
    source, manifest, first, second = _height_room(model, tmp_path)
    snapshot = inspect_ifc(source, intended_domain=manifest, spacing_m=1.)
    assert snapshot.report.can_run, snapshot.report.to_text()
    facts = build_group_local_trend_facts(snapshot.scope, selected_analysis=snapshot.selections)
    groups = {group.member_ids[0]: group for group in facts}
    assert groups[first].mean_own_height_m == pytest.approx(8.)
    assert groups[second].mean_own_height_m == pytest.approx(.9)
    assert snapshot.form[second]["representation_identifier"] == "Analysis"
    for key, name in ((first, "Analysis"), (second, "Body")):
        audit = groups[key].coverage["member_analysis"][key]
        assert audit["matches_bound_trend_meshes"]
        assert audit["representation"] == name
    # The same physical dimensions cannot attest a different occurrence or IFC revision.
    for foreign in (snapshot.form[second], {**snapshot.form[first], "source_sha256": "0" * 64}):
        with pytest.raises(ValueError):
            prepare_checked_local_trend(snapshot.scope, {**snapshot.form, first: foreign})


def test_exact_local_height_survives_batch_cache_readback(model, tmp_path):
    """Verify the actual published upstream facts on both a cold run and a cache hit."""
    source, manifest, first, second = _height_room(model, tmp_path)
    for cached in (False, True):
        batch = run_ifc_batch(source, intended_domain=manifest, cache_directory=tmp_path / "cache", spacing_m=1.)
        assert batch.status == "completed", batch.error
        local = batch.outputs["local_trend"]
        assert local["cache_hit"] is cached
        values = {record.observation["member_ids"][0]: record.observation["maximum_own_height_m"]
                  for envelope in local["raw_output"].source_envelopes
                  for record in (envelope.value or {}).get("channels", ()) if record.channel == GROUP_CHANNEL}
        assert values == pytest.approx({first: 8., second: .9})
