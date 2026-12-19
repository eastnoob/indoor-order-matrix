"""Check map locators against retained judgments and the confirmed owner frame."""

import json

from PIL import Image
import pytest

from ..features.isovist_evidence_package import evaluate_isovist_evidence_package
from ..features.isovist_visibility import Visibility
from ..scripts.design.group_level.isovist_maps import render_isovist_maps
from .test_isovist_owner import model, observed


@pytest.mark.parametrize("observed", ["floor", None], indirect=True)
def test_map_examples_are_saved_segments_or_explicitly_absent(observed, tmp_path):
    """A floor without support permission must yield no fictional sight lines."""
    owner, _ = observed
    scope = owner.revalidate_current_scope()
    inputs, scene, free = owner.prepare_isovist_inputs(scope)
    output = evaluate_isovist_evidence_package(inputs, scene, Visibility(scene), free_space_output=free)
    *maps, index = render_isovist_maps(tmp_path, scope, inputs, scene, output)
    assert len(maps) == 3
    for path in maps:
        with Image.open(path) as image:
            assert image.format == "PNG" and image.width > 1000
            image.verify()
    data = json.loads(index.read_text(encoding="utf-8"))
    raw = output.source_envelopes[0].value["channels"][0].observation
    assert {item["id"] for item in data["groups"]} == set(scope.admitted_group_ids)
    assert bool(inputs.pieces) == bool(data["rays"])
    if not inputs.pieces:
        assert all(item["lower"] is None and item["upper"] is None for item in data["groups"])
    for ray in data["rays"]:
        relation = raw["relations"]["records"][ray["record_index"]]
        assert relation["status"] == ray["status"]
        assert ray["start_world_m"] == list(inputs.pieces[ray["observer_index"]].eye_xyz)
        if ray["group_id"] is not None:
            assert ray["end_world_m"] == list(relation["witness_point_world_m"])
        else:
            assert ray["end_world_m"] == list(inputs.pieces[ray["target_index"]].eye_xyz)
