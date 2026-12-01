"""Regression checks for the v7 algorithm-version cache boundary."""

from features import group_form_scale_v7 as v7

from .test_group_form_scale import group
from .test_group_form_scale_evidence_package import run
from .test_group_form_scale_v7 import _model


def test_v1_receipt_is_recomputed_once_before_v2_warm_reuse(tmp_path, monkeypatch):
    """Separate v1 and v2 receipts, then reuse the current v2 result without evaluation."""
    groups = (group("A", "a"), group("B", "b"))
    members = {key: _model(key, "chair", "chair", has_geometry=False) for key in ("a", "b")}
    cache = tmp_path / "raw.json"

    # A historical producer writes a receipt with the previous algorithm identity.
    with monkeypatch.context() as legacy:
        legacy.setattr(v7, "ALGORITHM", "category-jaccard-and-matched-member-similarity/v2")
        legacy_result = run(groups=groups, members=members, cache_path=cache, version="7")

    calls = []
    original = v7.calculate_group_form_scale_v7

    def counted(*args, **kwargs):
        """Record the one expected cold v2 evaluation."""
        calls.append(True)
        return original(*args, **kwargs)

    monkeypatch.setattr(v7, "calculate_group_form_scale_v7", counted)
    current = run(groups=groups, members=members, cache_path=cache, version="7")
    assert legacy_result["cache_hit"] is False
    assert current["cache_hit"] is False
    assert current["cache_key"] != legacy_result["cache_key"]
    assert len(calls) == 1

    def forbidden(*args, **kwargs):
        """Fail if a valid warm receipt unexpectedly reaches the v7 evaluator."""
        raise AssertionError("v7 evaluator executed during a warm cache hit")

    monkeypatch.setattr(v7, "calculate_group_form_scale_v7", forbidden)
    warm = run(groups=groups, members=members, cache_path=cache, version="7")
    assert warm["cache_hit"] is True
    assert warm["raw_output"] == current["raw_output"]
