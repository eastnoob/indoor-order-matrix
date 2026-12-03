"""Regression for native IFC scalar transport into strict local-trend snapshots."""

from dataclasses import replace
from hashlib import sha256
import json
from types import SimpleNamespace

import numpy as np
import pytest

from ..adapters.ifc_local_trend_geometry import read_ifc_wall_axis
from ..features import group_local_trend_evidence_package as package
from ..features.field_core import (
    _canonical_json, _json_value, deserialize_field_result_envelope,
    fingerprint_evidence_dependency,
)
from .test_group_local_trend_evidence_package import _FixtureOwner


def test_native_matrix_source_roundtrip_preserves_json_and_strict_reader():
    """Transport native binary64 audit values through JSON without weakening reads."""
    owner = _FixtureOwner(package)
    scope = owner.revalidate_current_scope()
    inputs = owner.prepare_local_trend_inputs(scope)
    matrix = np.eye(4)
    matrix[:3, 3] = (7.96128369140625, 8.75, 0.)
    # The actual native placement reader returns an ndarray. Axis absence still
    # retains its complete placement audit, exactly as for the observed IFC wall.
    axis = read_ifc_wall_axis(SimpleNamespace(Representation=None), wall_id=inputs.walls[0].wall_id,
        length_scale=1., world_transform=matrix, plane=inputs.trend_query.plane)
    assert type(axis['coverage']['axis_world_transform'][0][0]) is np.float64
    wall = replace(inputs.walls[0], coverage={**inputs.walls[0].coverage, **axis['coverage']})
    inputs = replace(inputs, walls=(wall,))
    original = package._source(package._target('layout_scene', 'fixture-scene'), inputs.trend_query,
        {package._wall_source_channel(wall.wall_id): wall.to_dict()}, wall.source_refs,
        wall.to_dict(), inputs.source_identity, {})
    encoded = _canonical_json(original)
    digest = sha256(encoded.encode('utf-8')).hexdigest()
    # Direct readers must keep rejecting Python-only values; only an actual
    # JSON transport may turn accepted numeric subclasses into builtin scalars.
    with pytest.raises(TypeError, match='JSON values only'):
        deserialize_field_result_envelope(_json_value(original))
    decoded = deserialize_field_result_envelope(json.loads(encoded))
    assert _canonical_json(decoded) == encoded
    assert fingerprint_evidence_dependency(decoded) == digest
    sources = package._source_envelopes('fixture-scene', inputs, {})
    address = package._wall_source_channel(wall.wall_id)
    saved = next(channel.observation for source in sources for channel in source.value['channels']
        if channel.channel == address)
    transported = saved['coverage']['axis_world_transform']
    assert all(type(value) is float for row in transported for value in row)
    assert tuple(tuple(row) for row in transported) == tuple(tuple(float(value) for value in row) for row in matrix)
    assert _canonical_json(saved) == _canonical_json(wall.to_dict())
