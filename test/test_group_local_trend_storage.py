"""Exercise the compact object pool using complete, repeated indexed Body geometry."""

from copy import deepcopy
from hashlib import sha256
import json
import math
import os
import tracemalloc
import zlib

import pytest


def _store(tmp_path):
    """Fail RED explicitly until the package-local storage port exists."""
    from ..features import group_local_trend_evidence_package as package

    path = package.__file__.replace("group_local_trend_evidence_package.py", "group_local_trend_storage.py")
    assert os.path.isfile(path), "the local-trend object store has not been implemented"
    from ..features.group_local_trend_storage import LocalTrendObjectStore

    return LocalTrendObjectStore(tmp_path)


def _canonical(value):
    """Independently encode the store's documented logical JSON bytes."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _body():
    """Generate an indexed triangular strip with nonuniform measured coordinates."""
    vertices = [[i / 13, j, math.sin(i / 17 + j)] for i in range(512) for j in range(2)]
    triangles = [[i, i + 1, i + 2] for i in range(len(vertices) - 2)]
    return {"vertices": vertices, "triangles": triangles, "kind": "IfcBody"}


def _pool(root):
    """Snapshot the actual immutable pool's file identities and sizes."""
    return {file.name: file.stat().st_size for file in (root / "objects").rglob("*.zlib")}


def _blob(root, descriptor):
    """Locate one addressed blob without asking the implementation to find it."""
    return root / "objects" / (descriptor["stored_sha256"] + ".zlib")


def _forge(root, descriptor, change):
    """Replace a normalized object's stored identity while retaining its logical claim."""
    envelope = json.loads(zlib.decompress(_blob(root, descriptor).read_bytes()))
    change(envelope)
    encoded = _canonical(envelope)
    payload = zlib.compress(encoded, level=6)
    modified = {**descriptor, "stored_sha256": sha256(payload).hexdigest(), "stored_bytes": len(payload),
                "object_bytes": len(encoded)}
    _blob(root, modified).write_bytes(payload)
    return modified


def test_roundtrip_preserves_values_and_reference_lookalikes(tmp_path):
    """Round trip exact types, escaped keys and arbitrary user data beside real refs."""
    store = _store(tmp_path)
    one_body = _body()
    document = {"original": one_body, "metric": deepcopy(one_body),
                "types": [1, 1.0, True, False, None, -0.0, 5e-324, "温度"],
                "path~0/": {"value": None, "refs": [{"path": ["x"], "object": "ordinary user data"}]}}
    descriptor = store.write_pointer(tmp_path / "capture.json", document)
    assert descriptor["logical_sha256"] == sha256(_canonical(document)).hexdigest()
    assert descriptor["logical_bytes"] == len(_canonical(document))
    opened = store.read_pointer(tmp_path / "capture.json")
    assert _canonical(opened) == _canonical(document)
    assert [type(value) for value in opened["types"]] == [int, float, bool, bool, type(None), float, float, str]
    assert math.copysign(1, opened["types"][5]) == -1
    opened["original"]["vertices"][0][0] = 99
    assert opened["metric"]["vertices"][0][0] == 0
    assert store.read_document(descriptor)["original"]["vertices"][0][0] == 0


def test_geometry_and_large_lineage_are_shared_across_documents(tmp_path):
    """Different scene and group wrappers share one set of physical Body blobs."""
    store = _store(tmp_path)
    lineage = [{"source": f"IfcRepresentation:{i}", "transform": [1, 0, 0, i]} for i in range(120)]
    document = {"scene": "original", "geometry": _body(), "lineage": lineage}
    descriptor = store.write_document(document)
    first = _pool(tmp_path)
    assert len(first) >= 4
    other = {"group": "retained", "geometry": _body(), "lineage": deepcopy(lineage)}
    other_descriptor = store.write_document(other)
    second = _pool(tmp_path)
    assert second.keys() - first.keys() == {other_descriptor["stored_sha256"] + ".zlib"}
    assert sum(second.values()) - sum(first.values()) < 1_024
    assert store.write_document(dict(reversed(list(document.items())))) == descriptor
    assert _pool(tmp_path) == second
    assert store.read_document(other_descriptor) == other


@pytest.mark.parametrize("bad", ([float("nan")], [float("inf")], {"tuple": (1,)}, {1: "non-JSON key"}))
def test_invalid_value_leaves_existing_pointer_intact(tmp_path, bad):
    """An invalid attempted publication cannot replace a complete pointer."""
    store = _store(tmp_path)
    pointer = tmp_path / "cache.json"
    store.write_pointer(pointer, {"valid": True})
    before = pointer.read_bytes()
    with pytest.raises(ValueError):
        store.write_pointer(pointer, bad)
    assert pointer.read_bytes() == before
    assert store.read_pointer(pointer) == {"valid": True}


def test_noncanonical_pointer_and_deep_or_cyclic_values_refuse(tmp_path):
    """Reject duplicate keys, overflowing finite syntax and unsafe input depth."""
    store = _store(tmp_path)
    pointer = tmp_path / "capture.json"
    for payload in (b'{"schema":"first","schema":"last"}', b'{"schema":1e9000}'):
        pointer.write_bytes(payload)
        with pytest.raises(ValueError):
            store.read_pointer(pointer)
    deep = []
    for _ in range(90):
        deep = [deep]
    cyclic = []
    cyclic.append(cyclic)
    for invalid in (deep, cyclic):
        with pytest.raises(ValueError):
            store.write_document(invalid)


def test_missing_and_tampered_objects_never_open_or_get_overwritten(tmp_path):
    """Reusing a filename requires verified content and all transitive references."""
    store = _store(tmp_path)
    value = {"body": _body()}
    descriptor = store.write_document(value)
    object_path = _blob(tmp_path, descriptor)
    replacement = b"corrupt"
    object_path.write_bytes(replacement)
    with pytest.raises(ValueError):
        store.read_document(descriptor)
    with pytest.raises(ValueError):
        store.write_document(value)
    assert object_path.read_bytes() == replacement
    object_path.unlink()
    descriptor = store.write_document(value)
    child = next(path for path in object_path.parent.glob("*.zlib") if path != object_path)
    child.unlink()
    with pytest.raises(ValueError):
        store.read_document(descriptor)


@pytest.mark.parametrize("change", ("logical hash", "oversized", "unknown", "escape", "non-null", "duplicate-path"))
def test_rehashed_descriptor_or_reference_tamper_remains_invalid(tmp_path, change):
    """Rehashing the physical blob cannot waive logical identity or ref checks."""
    store = _store(tmp_path)
    desc = store.write_document({"body": _body()})
    if change == "logical hash":
        desc["logical_sha256"] = "0" * 64
    elif change == "oversized":
        desc["logical_bytes"] = 2**40
    elif change == "unknown":
        desc = _forge(tmp_path, desc, lambda envelope: envelope.update(extra=1))
    elif change == "escape":
        desc = _forge(tmp_path, desc, lambda envelope: envelope["refs"][0]["object"].update(
            stored_sha256="../" + "a" * 61))
    elif change == "non-null":
        desc = _forge(tmp_path, desc, lambda envelope: envelope["value"]["body"].update(vertices=[42]))
    else:
        desc = _forge(tmp_path, desc, lambda envelope: envelope["refs"].append(envelope["refs"][0]))
    with pytest.raises(ValueError):
        store.read_document(desc)


def test_pointer_stays_within_root(tmp_path):
    """A pointer cannot read or publish outside the explicit store directory."""
    root = tmp_path / "root"
    store = _store(root)
    outside = tmp_path / "outside.json"
    with pytest.raises(ValueError):
        store.write_pointer(outside, {"value": True})
    with pytest.raises(ValueError):
        store.read_pointer(outside)
    assert not outside.exists()


def test_symlinked_content_cannot_be_used_even_if_hash_matches(tmp_path):
    """Physical content addresses must terminate inside the rooted pool."""
    store = _store(tmp_path / "pool")
    descriptor = store.write_document({"valid": True})
    blob = _blob(store.root, descriptor)
    outside = tmp_path / "outside.zlib"
    blob.replace(outside)
    try:
        blob.symlink_to(outside)
    except OSError as error:
        pytest.skip(f"symlinks unavailable in this process: {error}")
    with pytest.raises(ValueError):
        store.read_document(descriptor)
    with pytest.raises(ValueError):
        store.write_document({"valid": True})


def test_expansion_budget_counts_repeated_references(tmp_path, monkeypatch):
    """One small shared blob cannot be multiplied beyond the logical byte limit."""
    from ..features import group_local_trend_evidence_package as package

    store = _store(tmp_path)
    from ..features import group_local_trend_storage as storage

    assert package.__package__ == storage.__package__
    repeated = {"lineage": ["retained-source-" + ("x" * 100)] * 48}
    descriptor = store.write_document({"can": repeated, "recur": repeated})
    monkeypatch.setattr(storage, "MAX_LOGICAL_BYTES", descriptor["logical_bytes"] - 1)
    forged = {**descriptor, "logical_bytes": descriptor["logical_bytes"] - 1}
    with pytest.raises(ValueError):
        store.read_document(forged)


def test_writer_bounds_each_reference_occurrence_before_installing_pointer(tmp_path, monkeypatch):
    """Repeated nested collections cannot produce a pointer the reader will reject."""
    store = _store(tmp_path)
    from ..features import group_local_trend_storage as storage

    shared = [{"source_refs": ["a", "b", "c", "d"]} for _ in range(4)]
    monkeypatch.setattr(storage, "MAX_REFERENCES", 9)
    pointer = tmp_path / "cache.json"
    with pytest.raises(ValueError):
        store.write_pointer(pointer, {"first": {"lineage": shared}, "second": {"lineage": shared}})
    assert not pointer.exists()


@pytest.mark.parametrize("value", ({"text": "\ud83e\uddea"}, {"\ud800": "value"},
                                   {"\U0001f9ea": 1, "\ud83e\uddea": 2}, {"text": "\udfff"}))
def test_unicode_scalar_admission_prevents_collisions_before_publication(tmp_path, value):
    """A real astral scalar keeps its canonical identity; Python surrogates cannot alias it."""
    store = _store(tmp_path)
    scalar = {"\U0001f9ea": "\U0001f9ea"}
    path = tmp_path / "cache.json"
    descriptor = store.write_pointer(path, scalar)
    original = path.read_bytes()
    before = _pool(tmp_path)
    assert descriptor["logical_sha256"] == sha256(_canonical(scalar)).hexdigest()
    assert store.read_pointer(path) == scalar
    with pytest.raises(ValueError, match="surrogate"):
        store.write_pointer(path, value)
    assert path.read_bytes() == original and _pool(tmp_path) == before


@pytest.mark.parametrize("value", ({"text": "\udfff"}, {"\ud800": "value"}))
def test_signed_object_with_unpaired_escape_does_not_decode(tmp_path, value):
    """Refuse a non-scalar decoded value even when both digest claims are correct."""
    store = _store(tmp_path)
    desc = store.write_document(None)
    modified = _forge(tmp_path, desc, lambda envelope: envelope.update(value=value))
    logical = _canonical(value)
    modified.update(logical_bytes=len(logical), logical_sha256=sha256(logical).hexdigest())
    with pytest.raises(ValueError, match="surrogate"):
        store.read_document(modified)


@pytest.mark.parametrize(("document", "limit_name", "limit"), (
    ({"text": "q" * (4 * 1024**2)}, "MAX_LOGICAL_BYTES", 64 * 1024),
    ({"text": "\U0001f9ea" * (48 * 1024)}, "MAX_LOGICAL_BYTES", 96 * 1024),
    (["abcdefgh" * 256] * 2048, "MAX_LOGICAL_BYTES", 64 * 1024),
    ({"text": "q" * (4 * 1024**2)}, "MAX_OBJECT_BYTES", 64 * 1024),
))
def test_oversized_encoding_refuses_without_allocating_a_full_image(tmp_path, monkeypatch, document, limit_name, limit):
    """Count bytes before constructing either canonical logical text or envelope bytes."""
    store = _store(tmp_path)
    from ..features import group_local_trend_storage as storage

    monkeypatch.setattr(storage, limit_name, limit)
    with pytest.raises(ValueError, match="byte limit"):
        tracemalloc.start()
        try:
            store.write_document(document)
        finally:
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
    assert peak < 512 * 1024
    assert not (tmp_path / "objects").exists()


def test_canonical_byte_boundary_preserves_exact_escaping_and_scalar_widths(tmp_path, monkeypatch):
    """An exact fit preserves canonical bytes, and one byte less refuses the same value."""
    store = _store(tmp_path)
    from ..features import group_local_trend_storage as storage

    value = ["\x7f", "\x00\n\t", '"\\', "\u4e2d", "\U0001f9ea", True, False, None, -0.0, 5e-324, -10**99]
    encoded = _canonical(value)
    monkeypatch.setattr(storage, "MAX_LOGICAL_BYTES", len(encoded))
    descriptor = store.write_document(value)
    assert descriptor["logical_bytes"] == len(encoded)
    assert descriptor["logical_sha256"] == sha256(encoded).hexdigest()
    assert store.read_document(descriptor) == value
    monkeypatch.setattr(storage, "MAX_LOGICAL_BYTES", len(encoded) - 1)
    with pytest.raises(ValueError, match="byte limit"):
        store.write_document(value)
