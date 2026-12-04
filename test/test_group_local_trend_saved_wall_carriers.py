"""Saved-view regressions using the runtime04 actual proved prism carrier."""

from copy import deepcopy
from dataclasses import replace
import json
from xml.etree import ElementTree

import pytest

from ..features import group_local_trend_evidence_package as package
from ..features.group_local_trend_wall_geometry import AnalyticLineCarrier, SupportInterval
from ..scripts.design.group_level import group_local_trend_saved as saved
from ..scripts.design.group_level import render_group_local_trend_preview as preview
from ..scripts.design.group_level import render_group_local_trend_real_summary as summary
from .test_group_local_trend_ifc_delivery import _control_owner, _save_control
from .test_group_local_trend_adaptation import _wall

# Copied without rounding from the independently retained runtime04 cache:
# c5a26aba3b57798af29304493789dfc42b9b05a8d1010f22c1a36c45751dcc66.
ACTUAL_CARRIER = {'end': [25.44999885559082, 6.0], 'kind': 'derived_prismatic_wall_longitudinal_axis', 'parameter_end': 5.399999976158142, 'parameter_sense': 1, 'parameter_start': 0.0, 'source_ref': 'ifc-object:2y0jvrcGTGLAbHHDu7RBOW:body-mesh', 'start': [25.44999885559082, 0.6000000238418579]}
ACTUAL_SUPPORT = {'carrier_ref': 'ifc-object:2y0jvrcGTGLAbHHDu7RBOW:body-mesh', 'contact_kind': 'positive_length_structural_contact', 'end': 5.399999976158142, 'ring_refs': ['selected:aed96059ac619140e4f7c9c563dddc87a2def9110247b5745ec73ff5740c8134:polygon-0:outer'], 'source_refs': ['ifc-object:2y0jvrcGTGLAbHHDu7RBOW:B4:C3:physical-section'], 'start': 0.0}


def _actual_carrier_owner():
    """Bind the actual source line/support to a controlled current-owner scene."""
    owner = _control_owner()

    def adjust(inputs):
        """Keep authentic carrier geometry while binding the controlled current scope."""
        carrier = AnalyticLineCarrier(**ACTUAL_CARRIER)
        wall = _wall(carrier, identity='ifc-object:2y0jvrcGTGLAbHHDu7RBOW')
        wall = replace(wall, height_m=4.5, support_intervals=(SupportInterval(**ACTUAL_SUPPORT),),
            proof_identities=('derived_prismatic_wall_longitudinal_axis',),
            coverage={**wall.coverage, 'scope_content_fingerprint': inputs.scope.content_fingerprint,
                'domain_ref': inputs.scope.analysis_domain.id,
                'analysis_plane': inputs.scope.original_scene.context.analysis_plane.to_dict()})
        return replace(inputs, walls=(wall,))

    owner.adjust = adjust
    return owner


def test_actual_prism_carrier_survives_saved_details_and_summary(tmp_path):
    """Save, reopen and render actual line evidence while retaining proof lineage."""
    directory = tmp_path / 'saved'
    _, pin = _save_control(directory, owner=_actual_carrier_owner())
    opened = saved.load_saved_local_trend(directory, manifest_sha256=pin)
    wall, = opened.plan['walls']
    assert wall['carriers'][0]['kind'] == 'line'
    expected = {**ACTUAL_CARRIER, 'kind': 'line'}
    assert wall['carriers'][0] == expected
    assert wall['support_intervals'] == [ACTUAL_SUPPORT]
    original, = opened.audit['walls']
    assert original['carriers'][0] == ACTUAL_CARRIER
    assert original['proof_identities'] == ['derived_prismatic_wall_longitudinal_axis']
    spans = list(preview._wall_spans(opened.plan))
    assert len(spans) == 1
    assert spans[0][1] == (tuple(ACTUAL_CARRIER['start']), tuple(ACTUAL_CARRIER['end']))
    detail = preview.render_preview(directory, tmp_path / 'detail', manifest_sha256=pin)
    assert detail['saved_output_identity'] == opened.manifest['output_identity']
    root = ElementTree.parse(tmp_path / 'detail' / 'mode_A.svg').getroot()
    assert root.tag.endswith('svg')
    summary_manifest = summary.render_summary(directory, tmp_path / 'summary', manifest_sha256=pin, dpi=30)
    assert summary_manifest['saved_output_identity'] == opened.manifest['output_identity']
    assert (tmp_path / 'summary' / 'group_AB.png').is_file()


def test_estimated_body_axis_retains_estimation_identity_in_saved_audit(tmp_path):
    """A recognized estimate stays a drawable line without becoming strict proof."""
    owner = _actual_carrier_owner()
    original_adjust = owner.adjust

    def estimated(inputs):
        """Replace only the controlled direction method and its bound diagnostics."""
        prepared = original_adjust(inputs)
        wall, = prepared.walls
        kind = 'estimated_surface_pca_wall_longitudinal_axis'
        return replace(prepared, walls=(replace(wall,
            carriers=(replace(wall.carriers[0], kind=kind),), proof_identities=(kind,),
            coverage={**wall.coverage, 'direction_estimation': {
                'method': 'triangle_surface_area_weighted_3d_pca/1', 'status': 'estimated',
                'source_ref': wall.carriers[0].source_ref}}),))

    owner.adjust = estimated
    directory = tmp_path / 'estimate'
    _, pin = _save_control(directory, owner=owner)
    opened = saved.load_saved_local_trend(directory, manifest_sha256=pin)
    assert opened.plan['walls'][0]['carriers'][0]['kind'] == 'line'
    assert opened.audit['walls'][0]['carriers'][0]['kind'] == 'estimated_surface_pca_wall_longitudinal_axis'
    assert opened.audit['walls'][0]['coverage']['direction_estimation']['status'] == 'estimated'


def test_summary_does_not_label_direction_present_or_excluded_walls_axisless():
    """Direction, physical support and domain exclusion have separate visual states."""
    assert summary._wall_body_style({'scope_status': 'excluded', 'has_direction': False})['linestyle'] == '--'
    present = summary._wall_body_style({'scope_status': 'admitted', 'has_direction': True,
        'support_status': 'partial'})
    missing = summary._wall_body_style({'scope_status': 'admitted', 'has_direction': False,
        'support_status': 'partial'})
    assert present['linestyle'] == ':'
    assert missing['linestyle'] == '--'
    assert present['edgecolor'] != missing['edgecolor']


@pytest.mark.parametrize('change', ('unknown', 'nonfinite', 'extra', 'invalid_interval'))
def test_saved_wall_carriers_reject_unregistered_or_malformed_values(change):
    """Validate even unsupported-to-draw carriers through the typed line contract."""
    fact = {'wall_id': 'actual-wall', 'status': 'computed', 'carriers': [deepcopy(ACTUAL_CARRIER)],
        'support_intervals': [], 'source_refs': ['source'], 'failures': [],
        'coverage': {'domain_ref': 'domain', 'scope_content_fingerprint': 'scope', 'scope_status': 'excluded'}}
    if change == 'unknown':
        fact['carriers'][0]['kind'] = 'unregistered_line_alias'
    elif change == 'nonfinite':
        fact['carriers'][0]['start'][0] = float('inf')
    elif change == 'extra':
        fact['carriers'][0]['unregistered'] = True
    else:
        fact['support_intervals'] = [{**ACTUAL_SUPPORT, 'end': ACTUAL_SUPPORT['end'] + 1.}]
    with pytest.raises((TypeError, ValueError)):
        saved._wall_plan({'actual-wall': fact}, {}, {'domain': {'id': 'domain'}, 'content_fingerprint': 'scope'})
