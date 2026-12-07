"""Exact-input, invocation-local projection reuse and diagnostic parity tests."""

from dataclasses import replace
import json
import re
from types import SimpleNamespace
import warnings

import pytest
from shapely.errors import GEOSException

from ..features import geometry_views as views
from ..features.geometry_substitutes import mass_patch_from_mesh
from ..features.scene_contract import AnalysisPlane
from .test_geometry_substitutes import _box_mesh


def _patch():
    """Return a small complete mesh including an authored degenerate face."""
    return mass_patch_from_mesh(_box_mesh(top=2.0))


def _serialized(result):
    """Compare the complete public payload without normalizing float values."""
    return json.dumps(result.to_dict(), separators=(",", ":"), allow_nan=False)


def _spy(monkeypatch):
    """Count actual algorithm invocations rather than trusting cache counters."""
    original = views._plan_projection_uncached
    calls = []

    def run(*args, **kwargs):
        """Delegate every uncached call to the original geometry algorithm."""
        calls.append((args, kwargs))
        return original(*args, **kwargs)

    monkeypatch.setattr(views, "_plan_projection_uncached", run)
    return calls


def test_default_and_explicit_reuse_reduce_only_algorithm_work(monkeypatch):
    """Default remains uncached and explicit contexts reduce repeated work."""
    calls = _spy(monkeypatch)
    patch = _patch()
    expected = _serialized(views.plan_projection(patch))
    assert _serialized(views.plan_projection(patch)) == expected
    with views._projection_reuse_context() as reuse:
        assert _serialized(views.plan_projection(patch)) == expected
        assert _serialized(views.plan_projection(replace(patch))) == expected
        assert reuse.stats()["hits"] == 1
    assert len(calls) == 3
    assert reuse.stats()["resident_bytes"] == 0


@pytest.mark.parametrize("case", ["box", "disconnected", "ring", "tiny_bend", "repeated", "empty", "unreferenced", "signed_zero", "thin_band", "outside_band", "rotated", "tilted", "translated", "open_band", "shell", "closed_fallback"])
def test_complete_serialization_parity_for_geometry_cases(case):
    """Caching preserves topology, uncertainty, ordering and binary float output."""
    patch = _patch()
    plane = None
    band = None
    if case == "disconnected":
        offset = len(patch.vertices)
        patch = replace(patch, vertices=patch.vertices + tuple((x + 5, y, z) for x, y, z in patch.vertices), triangle_indices=patch.triangle_indices + tuple(tuple(i + offset for i in t) for t in patch.triangle_indices))
    elif case == "ring":
        points = ((0, 0), (4, 0), (4, 4), (0, 4), (1, 1), (3, 1), (3, 3), (1, 3))
        patch = replace(patch, vertices=tuple((float(x), float(y), 0.0) for x, y in points), triangle_indices=((0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)))
    elif case == "tiny_bend":
        patch = replace(patch, vertices=((0., 0., 0.), (1., -1e-10, 0.), (2., 0., 0.), (2., 2., 0.), (0., 2., 0.)), triangle_indices=((0, 1, 2), (0, 2, 3), (0, 3, 4)))
    elif case == "repeated":
        patch = replace(patch, triangle_indices=patch.triangle_indices[::-1] + patch.triangle_indices)
    elif case == "empty":
        patch = replace(patch, triangle_indices=((0, 0, 0),))
    elif case == "unreferenced":
        patch = replace(patch, vertices=patch.vertices + ((33., 44., 55.),))
    elif case == "signed_zero":
        patch = replace(patch, vertices=((-0.0, 0.0, -0.0),) + patch.vertices[1:])
    elif case == "thin_band":
        band = (0.999999, 1.000001)
    elif case == "outside_band":
        band = (2.0, 3.0)
    elif case == "rotated":
        plane = AnalysisPlane("rotated", (0., 0., 0.), ((0., 1., 0.), (-1., 0., 0.), (0., 0., 1.)))
        band = (0.5, 0.6)
    elif case == "translated":
        plane = AnalysisPlane("translated", (3., -2., 0.1), ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.)))
    elif case == "tilted":
        plane = AnalysisPlane("tilted", (0., 0., 0.), ((0., 1., 0.), (0., 0., 1.), (1., 0., 0.)))
        band = (0.5, 0.6)
    elif case == "closed_fallback":
        patch = replace(patch, triangle_indices=patch.triangle_indices[:5])
        band = (0.5, 0.6)
    elif case in ("open_band", "shell"):
        patch = replace(patch, triangle_indices=patch.triangle_indices[5:], is_closed=case == "shell")
        band = (0.5, 0.6)
    expected = _serialized(views.plan_projection(patch, plane, band))
    with views._projection_reuse_context() as reuse:
        assert _serialized(views.plan_projection(patch, plane, band)) == expected
        assert _serialized(views.plan_projection(patch, plane, band)) == expected
        assert reuse.stats()["hits"] == 1
    if case == "ring":
        assert len(json.loads(expected)["components"][0]["holes"]) == 1
    if case == "closed_fallback":
        assert json.loads(expected)["uncertainty"] == "height_band_surface_projection_fallback"
    if case == "outside_band":
        assert json.loads(expected)["uncertainty"] == "no_positive_vertical_overlap_with_height_band"
    if case in ("empty", "open_band"):
        assert json.loads(expected)["uncertainty"] == "no_vertices_in_height_band"


@pytest.mark.parametrize("field", ["id", "source_geometry_id", "vertices", "triangle_indices", "is_manifold", "is_closed", "provenance", "unreferenced", "signed_zero", "integer_vertex", "multiplicity", "face_order", "plane_name", "plane_identity", "plane_revision", "plane_origin", "plane_basis", "plane_none", "band", "tolerance", "tolerance_signed_zero"])
def test_every_complete_input_field_causes_a_miss(monkeypatch, field):
    """Identity metadata and otherwise unused source geometry remain key material."""
    patch = _patch()
    plane = AnalysisPlane("xy", (0., 0., 0.), ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.)))
    changed = patch
    changed_plane = plane
    band = changed_band = None
    tolerance = changed_tolerance = 0.0
    if field in ("id", "source_geometry_id"):
        changed = replace(patch, **{field: "different"})
    elif field == "vertices":
        changed = replace(patch, vertices=((0.1, 0., 0.),) + patch.vertices[1:])
    elif field == "triangle_indices":
        changed = replace(patch, triangle_indices=patch.triangle_indices[1:])
    elif field in ("is_manifold", "is_closed"):
        changed = replace(patch, **{field: False})
    elif field == "provenance":
        changed = replace(patch, provenance={"nested": {"revision": 2}})
    elif field == "unreferenced":
        changed = replace(patch, vertices=patch.vertices + ((100., 100., 100.),))
    elif field == "signed_zero":
        changed = replace(patch, vertices=((-0., 0., 0.),) + patch.vertices[1:])
    elif field == "integer_vertex":
        changed = replace(patch, vertices=((0, 0., 0.),) + patch.vertices[1:])
    elif field == "multiplicity":
        changed = replace(patch, triangle_indices=patch.triangle_indices + (patch.triangle_indices[0],))
    elif field == "face_order":
        changed = replace(patch, triangle_indices=patch.triangle_indices[::-1])
    elif field.startswith("plane_"):
        name = field[6:]
        value = {"name": "renamed", "identity": "other", "revision": 2, "origin": (1., 0., 0.), "basis": ((0., 1., 0.), (-1., 0., 0.), (0., 0., 1.))}.get(name)
        changed_plane = None if name == "none" else replace(plane, **{name: value})
    elif field == "band":
        changed_band = (0.5, 0.6)
    elif field == "tolerance":
        changed_tolerance = 1e-8
    else:
        changed_tolerance = -0.0
    calls = _spy(monkeypatch)
    with views._projection_reuse_context() as reuse:
        views.plan_projection(patch, plane, band, height_tolerance=tolerance)
        views.plan_projection(changed, changed_plane, changed_band, height_tolerance=changed_tolerance)
        assert reuse.stats()["hits"] == 0
    assert len(calls) == 2


def test_mutated_results_are_detached_from_cached_results():
    """Neither a miss result nor one hit can corrupt the privately stored value."""
    patch = _patch()
    with views._projection_reuse_context():
        first = views.plan_projection(patch)
        expected = _serialized(first)
        first.components[0]["exterior"] = ((99., 99.),)
        second = views.plan_projection(patch)
        assert _serialized(second) == expected
        second.components[0]["holes"] = (((99., 99.),),)
        assert _serialized(views.plan_projection(patch)) == expected


@pytest.mark.parametrize("kind", ["mutable_vertices", "mutable_indices", "custom_patch", "custom_plane", "custom_number", "custom_provenance", "mutable_band"])
def test_mutable_and_custom_inputs_bypass_reuse(monkeypatch, kind):
    """Duck types and frozen records with mutable internals keep uncached behavior."""
    patch = _patch()
    plane = None
    band = None
    if kind == "mutable_vertices":
        patch = replace(patch, vertices=list(patch.vertices))
    elif kind == "mutable_indices":
        patch = replace(patch, triangle_indices=tuple(list(face) for face in patch.triangle_indices))
    elif kind == "custom_patch":
        patch = SimpleNamespace(**{field: getattr(patch, field) for field in patch.__dataclass_fields__})
    elif kind == "custom_plane":
        plane = SimpleNamespace(origin=(0., 0., 0.), basis=((1., 0., 0.), (0., 1., 0.), (0., 0., 1.)))
    elif kind == "custom_number":
        class CustomFloat(float):
            """Supply a supported arithmetic value with a custom Python type."""
        patch = replace(patch, vertices=((CustomFloat(0), 0., 0.),) + patch.vertices[1:])
    elif kind == "custom_provenance":
        patch = replace(patch, provenance={"opaque": object()})
    else:
        band = [0.5, 0.6]
    calls = _spy(monkeypatch)
    with views._projection_reuse_context() as reuse:
        expected = _serialized(views.plan_projection(patch, plane, band))
        assert _serialized(views.plan_projection(patch, plane, band)) == expected
        assert reuse.stats()["bypasses"] == 2
    assert len(calls) == 2


def test_context_restoration_exception_cleanup_and_independent_phases(monkeypatch):
    """Nested and failed invocations restore their predecessor and release entries."""
    calls = _spy(monkeypatch)
    patch = _patch()
    with views._projection_reuse_context() as outer:
        views.plan_projection(patch)
        with pytest.raises(RuntimeError):
            with views._projection_reuse_context() as inner:
                views.plan_projection(patch)
                raise RuntimeError("abort")
        assert inner.stats()["resident_bytes"] == 0
        views.plan_projection(patch)
        assert outer.stats()["hits"] == 1
    for _phase in ("cold", "warm", "independent"):
        with views._projection_reuse_context() as phase:
            views.plan_projection(patch)
            assert phase.stats()["misses"] == 1
    views.plan_projection(patch)
    assert len(calls) == 6


def test_memory_bound_and_deterministic_eviction(monkeypatch):
    """Resident keys and detached results stay bounded and oldest entries leave first."""
    patch = _patch()
    with views._projection_reuse_context() as measured:
        views.plan_projection(patch)
        entry_bytes = measured.stats()["resident_bytes"]
    calls = _spy(monkeypatch)
    with views._projection_reuse_context(max_bytes=entry_bytes + 100) as reuse:
        views.plan_projection(patch)
        views.plan_projection(replace(patch, id="fox"))
        assert reuse.stats()["evictions"] == 1
        views.plan_projection(patch)
        assert reuse.stats()["evictions"] == 2
        assert reuse.stats()["resident_bytes"] <= entry_bytes + 100
    with views._projection_reuse_context(max_bytes=1) as tiny:
        views.plan_projection(patch)
        views.plan_projection(patch)
        assert tiny.stats()["stores"] == 0
    assert len(calls) == 5


def _force_retry(monkeypatch):
    """Force the ordinary union to fail while allowing its original grid retry."""
    import shapely.ops
    calls = []

    def fail(_faces):
        """Record each actual union call and reproduce the known GEOS exception."""
        calls.append(1)
        raise GEOSException("TopologyException: controlled test overlay")

    monkeypatch.setattr(shapely.ops, "unary_union", fail)
    return calls


@pytest.mark.parametrize("policy,expected", [("always", 2), ("default", 1), ("module", 1), ("once", 1), ("ignore", 0)])
def test_warning_replay_preserves_filters_registry_and_source(monkeypatch, policy, expected):
    """Hits repeat warning attempts at the original location under current policy."""
    calls = _force_retry(monkeypatch)
    patch = _patch()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter(policy, RuntimeWarning)
        with views._projection_reuse_context() as reuse:
            first = views.plan_projection(patch)
            second = views.plan_projection(patch)
            assert _serialized(first) == _serialized(second)
            assert reuse.stats()["hits"] == 1
    assert len(calls) == 1
    assert len(caught) == expected
    if caught:
        assert caught[0].category is RuntimeWarning
        assert str(caught[0].message) == "Plan face union topology retry on a 1e-12 plane-unit grid"
        assert caught[0].filename == views.__file__
        if expected == 2:
            assert caught[0].lineno == caught[1].lineno


@pytest.mark.parametrize("next_policy", ["always", "error"])
def test_warning_ignored_miss_replays_under_changed_filter(monkeypatch, next_policy):
    """Suppressed attempts remain available when later filters display or raise."""
    calls = _force_retry(monkeypatch)
    with warnings.catch_warnings(record=True) as caught:
        with views._projection_reuse_context():
            warnings.simplefilter("ignore", RuntimeWarning)
            views.plan_projection(_patch())
            warnings.simplefilter(next_policy, RuntimeWarning)
            if next_policy == "error":
                with pytest.raises(RuntimeWarning, match="1e-12"):
                    views.plan_projection(_patch())
            else:
                views.plan_projection(_patch())
                assert len(caught) == 1
    assert len(calls) == 1


def test_failed_retry_and_warning_error_are_never_stored(monkeypatch):
    """Both pre-retry warning exceptions and GEOS failures abort cache publication."""
    import shapely
    calls = _force_retry(monkeypatch)
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        with views._projection_reuse_context() as reuse:
            for _ in range(2):
                with pytest.raises(RuntimeWarning):
                    views.plan_projection(_patch())
            assert reuse.stats()["stores"] == 0
    assert len(calls) == 2

    def failed_retry(*args, **kwargs):
        """Keep the precision retry failing rather than returning fabricated emptiness."""
        raise GEOSException("TopologyException: failed retry")

    monkeypatch.setattr(shapely, "union_all", failed_retry)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        with views._projection_reuse_context() as reuse:
            for _ in range(2):
                with pytest.raises(GEOSException, match="failed retry"):
                    views.plan_projection(_patch())
            assert reuse.stats()["stores"] == 0


@pytest.mark.parametrize("tolerance", [-1.0, float("nan"), float("inf")])
def test_tolerance_validation_precedes_lookup(tolerance):
    """The existing numerical guard cannot be bypassed by a resident projection."""
    with views._projection_reuse_context() as reuse:
        views.plan_projection(_patch())
        with pytest.raises(ValueError, match="finite and non-negative"):
            views.plan_projection(_patch(), height_tolerance=tolerance)
        assert reuse.stats()["hits"] == 0


def test_warning_line_filter_and_current_module_registry(monkeypatch):
    """A hit consults current line/module policy and a replaced module registry."""
    calls = _force_retry(monkeypatch)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", RuntimeWarning)
        with views._projection_reuse_context():
            views.plan_projection(_patch())
            event = caught[0]
            warnings.filterwarnings("error", category=RuntimeWarning,
                                    module=re.escape(views.__name__), lineno=event.lineno)
            with pytest.raises(RuntimeWarning):
                views.plan_projection(_patch())
            with pytest.raises(RuntimeWarning):
                views._plan_projection_uncached(_patch())
            warnings.simplefilter("default", RuntimeWarning)
            views.plan_projection(_patch())
            assert len(caught) == 2
            views.plan_projection(_patch())
            assert len(caught) == 2
            monkeypatch.setattr(views, "__warningregistry__", {})
            views.plan_projection(_patch())
            assert len(caught) == 3
    assert len(calls) == 2


def test_multiple_warning_attempts_replay_in_original_order(monkeypatch):
    """Two successful retry branches retain their ordered warning source sites."""
    calls = _force_retry(monkeypatch)
    original = views._plan_projection_uncached

    def two_projections(patch, plane=None, band=None, *, height_tolerance=1e-9):
        """Exercise two ordinary successful retry branches in one controlled miss."""
        first = original(patch, plane, band, height_tolerance=height_tolerance)
        original(patch, plane, (0.0, 2.0), height_tolerance=height_tolerance)
        return first

    monkeypatch.setattr(views, "_plan_projection_uncached", two_projections)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", RuntimeWarning)
        with views._projection_reuse_context():
            views.plan_projection(_patch())
            views.plan_projection(_patch())
    sources = [(str(event.message), event.category, event.filename, event.lineno) for event in caught]
    assert len(sources) == 4
    assert sources[:2] == sources[2:]
    assert sources[0][3] != sources[1][3]
    assert len(calls) == 2


def test_non_topology_errors_propagate_without_cache_entries(monkeypatch):
    """The cache never converts an unrelated GEOS failure into a successful result."""
    import shapely.ops

    def fail(_faces):
        """Reproduce an exception outside the narrowly authorized topology retry."""
        raise GEOSException("unrelated failure")

    monkeypatch.setattr(shapely.ops, "unary_union", fail)
    with views._projection_reuse_context() as reuse:
        for _ in range(2):
            with pytest.raises(GEOSException, match="unrelated failure"):
                views.plan_projection(_patch())
        assert reuse.stats()["stores"] == 0


def test_mutating_bypassed_vertices_recomputes_current_values():
    """Mutable source geometry continues to be read on every unsupported call."""
    patch = replace(_patch(), vertices=list(_patch().vertices))
    with views._projection_reuse_context() as reuse:
        first = _serialized(views.plan_projection(patch))
        patch.vertices[:] = [(x + 5.0, y, z) for x, y, z in patch.vertices]
        assert _serialized(views.plan_projection(patch)) != first
        assert reuse.stats()["bypasses"] == 2


def test_provenance_nested_values_types_lengths_and_large_integers_are_exact(monkeypatch):
    """Metadata encoding preserves recursive values and all scalar boundaries."""
    calls = _spy(monkeypatch)
    values = [None, False, 0, 0.0, -0.0, "0", b"0", ("ab", "c"), ("a", "bc"), {"nested": (1, 2)}, 1 << 20000]
    with views._projection_reuse_context() as reuse:
        for value in values:
            patch = replace(_patch(), provenance={"value": value})
            views.plan_projection(patch)
            views.plan_projection(patch)
        assert reuse.stats()["hits"] == len(values)
        assert reuse.stats()["misses"] == len(values)
    assert len(calls) == len(values)


@pytest.mark.parametrize("maximum", [-1, 0.5, True])
def test_invalid_memory_budgets_are_rejected(maximum):
    """An invalid operational budget cannot silently create an unbounded cache."""
    with pytest.raises(ValueError, match="non-negative integer"):
        with views._projection_reuse_context(max_bytes=maximum):
            pytest.fail("invalid budget entered")
