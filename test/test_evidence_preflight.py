"""Check the full-package gate independently of IFC parsing."""

import json
import pytest

from ..features.evidence_preflight import CheckItem, REQUIRED, build_report


def _complete():
    """Make one good observation for each required input."""
    return [CheckItem(rule, "green", "verified", packages) for rule, packages in REQUIRED.items()]


def test_all_packages_require_complete_checks():
    """Omitting even a single purpose must not produce a runnable report."""
    checks = _complete()
    assert build_report(checks).can_run
    for rows in ([], checks[:-1], checks[:-1] + checks[:1]):
        assert not build_report(rows).can_run
    assert not build_report(checks, complete=False).can_run
    checks[0] = CheckItem("identity", "green", "one job only", ("trend",))
    assert not build_report(checks).complete
    with pytest.raises(ValueError):
        CheckItem("x", "maybe", "unknown", ("trend",))


def test_yellow_remedy_red_precedence_and_copy():
    """UI consumers may filter and edit exported data without authorizing a run."""
    rows = _complete()
    rows.append(CheckItem("trend_geometry", "yellow", "坏替身", ("trend",), ("a",), "修复", "Body"))
    report = build_report(rows)
    assert report.can_run and report.level == "yellow"
    assert "Body" in report.to_text() and "修复" in report.to_text()
    rows.append(CheckItem("identity", "red", "重复", ("trend",), ("b",), "核实身份"))
    blocked = build_report(rows)
    payload = blocked.to_dict()
    assert json.loads(json.dumps(payload))["items"][0]["objects"] == ["b"]
    payload["items"].clear()
    assert not blocked.can_run and blocked.level == "red"
    assert blocked.to_dict()["counts"]["yellow"] == 1
    assert report.can_run


def test_compact_display_preserves_full_evidence():
    """Repeated findings stay traceable while presenting one line per shared cause."""
    rows = [CheckItem("occupancy", "yellow", "invalid substitute", ("free_space",),
                      (ref,), "repair", "Body") for ref in ("a", "b")]
    report = build_report(_complete() + rows)
    assert report.to_text().count("invalid substitute") == 1
    assert report.to_dict()["counts"]["yellow"] == 2
    assert report.to_dict()["groups"][0]["objects"] == ["a", "b"]
