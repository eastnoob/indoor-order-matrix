"""Lossless content-addressed JSON for local-trend receipts and native capture."""

from hashlib import sha256
import json
from json.encoder import encode_basestring, encode_basestring_ascii
from math import isfinite
import os
from pathlib import Path
import re
import stat
import tempfile
import zlib


POINTER_SCHEMA = "local-trend-object-pointer/1"
OBJECT_SCHEMA = "local-trend-json-object/1"
MAX_LOGICAL_BYTES = 768 * 1024**2
MAX_OBJECT_BYTES = 768 * 1024**2
MAX_TOTAL_OBJECT_BYTES = 1024**3
MAX_POINTER_BYTES = 4096
MAX_MANIFEST_BYTES = 64 * 1024
MAX_REFERENCES = 100_000
MAX_DEPTH = 64
_IDENTITY = {"logical_sha256", "logical_bytes", "stored_sha256", "stored_bytes", "object_bytes"}
_DIGEST = re.compile("[0-9a-f]{64}", re.ASCII)
_SURROGATE = re.compile(r"[\ud800-\udfff]")
_ASCII_ESCAPE = re.compile(r'[\x00-\x1f\x7f"\\]')
_COLLECTIONS = frozenset({"vertices", "triangles", "triangle_indices", "faces", "coordinates", "derived_from",
                          "lineage", "source_refs", "source_ids", "source_collections"})


def _canonical(value):
    """Use deterministic ASCII JSON, preserving Python's exact JSON scalar types."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


_ENVELOPE_FRAME_BYTES = len(_canonical({"schema": OBJECT_SCHEMA, "value": None, "refs": []})) - 6


def _unique_object(items):
    """Reject duplicate keys instead of silently authenticating only the last value."""
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("local trend storage has duplicate JSON keys")
    return result


def _nonfinite(text):
    """Reject nonfinite JSON constants or overflowing float exponents."""
    raise ValueError(f"local trend storage has nonfinite JSON: {text}")


def _finite_float(text):
    """Decode a finite IEEE 754 value without normalizing its sign or type."""
    value = float(text)
    return value if isfinite(value) else _nonfinite(text)


def _decode(payload):
    """Read strict JSON and convert decoder stack exhaustion into refusal."""
    try:
        return json.loads(payload.decode("utf-8"), object_pairs_hook=_unique_object,
                          parse_constant=_nonfinite, parse_float=_finite_float)
    except (UnicodeError, RecursionError) as error:
        raise ValueError("invalid local trend storage JSON") from error


def _encoded_size(value, limit, *, label, depth=0, ascii_only=True):
    """Validate exact JSON types and count wire bytes before allocating a document."""
    remaining = limit
    encode_string = encode_basestring_ascii if ascii_only else encode_basestring

    def charge(size):
        """Stop at the first part that exceeds the remaining byte budget."""
        nonlocal remaining
        remaining -= size
        if remaining < 0:
            raise ValueError(f"local trend storage exceeds the {label} byte limit")

    def string(text):
        """Count escaping in bounded chunks and exclude non-scalar Unicode."""
        charge(len(text) + 2)
        if text.isascii() and not _ASCII_ESCAPE.search(text):
            return
        for start in range(0, len(text), 4096):
            chunk = text[start:start + 4096]
            if _SURROGATE.search(chunk):
                raise ValueError("local trend storage forbids Unicode surrogate code points")
            encoded = encode_string(chunk)
            size = len(encoded) if ascii_only else len(encoded.encode("utf-8"))
            charge(size - 2 - len(chunk))

    def visit(item, level):
        """Count literals, separators and containers using the canonical encoder rules."""
        if level > MAX_DEPTH:
            raise ValueError("local trend storage exceeds the JSON depth limit")
        kind = type(item)
        if kind is dict:
            charge(2 + len(item) + max(0, len(item) - 1))
            for key, child in item.items():
                if type(key) is not str:
                    raise ValueError("local trend storage requires string JSON keys")
                string(key)
                visit(child, level + 1)
        elif kind is list:
            charge(2 + max(0, len(item) - 1))
            for child in item:
                visit(child, level + 1)
        elif kind is str:
            string(item)
        elif kind is int:
            bits = item.bit_length()
            if bits > 64:
                # 1233/4096 is below log10(2), so refusing on this
                # lower bound never rejects a decimal representation that fits.
                minimum = 1 + ((bits - 1) * 1233 >> 12) + (item < 0)
                if minimum > remaining:
                    charge(minimum)
            charge(len(str(item)))
        elif kind is float and isfinite(item):
            charge(len(repr(item)))
        elif item is None or kind is bool:
            charge(5 if item is False else 4)
        else:
            raise ValueError("local trend storage requires finite JSON values")

    charge(0)
    visit(value, depth)
    return limit - remaining


def _absolute(path):
    """Normalize an explicit path without following any links."""
    return Path(os.path.abspath(path))


def _checked_path(path):
    """Reject symlinks, Windows junctions and other reparse points in a path."""
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            break
        if (stat.S_ISLNK(info.st_mode) or
                getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError(f"local trend storage path contains a link: {part}")
    return path


def _read_bytes(path, limit, *, exact=None):
    """Read only a regular file and never read beyond its declared bound."""
    path = _checked_path(path)
    status = path.stat()
    if not stat.S_ISREG(status.st_mode) or status.st_size > limit or (exact is not None and status.st_size != exact):
        raise ValueError(f"local trend storage file type or size differs: {path.name}")
    with path.open("rb") as stream:
        payload = stream.read(status.st_size + 1)
    if len(payload) != status.st_size:
        raise ValueError(f"local trend storage file changed while reading: {path.name}")
    return payload


def _atomic_write(path, payload, *, replace):
    """Publish complete bytes atomically, using create-if-absent for immutable objects."""
    _checked_path(path).parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".staged-", delete=False) as stream:
        staged = Path(stream.name)
        try:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            staged.unlink()
            raise
    try:
        _checked_path(path)
        if replace:
            os.replace(staged, path)
        else:
            # A link installs the fully written file without overwriting a
            # competing publication, on both NTFS and POSIX filesystems.
            os.link(staged, path)
    finally:
        staged.unlink(missing_ok=True)


def _descriptor(value):
    """Validate an exact, bounded object identity before using any disk path."""
    if type(value) is not dict or set(value) != _IDENTITY:
        raise ValueError("invalid local trend object descriptor")
    for key in ("logical_sha256", "stored_sha256"):
        if type(value[key]) is not str or not _DIGEST.fullmatch(value[key]):
            raise ValueError("invalid local trend object SHA-256")
    for key, limit in (("logical_bytes", MAX_LOGICAL_BYTES), ("stored_bytes", MAX_OBJECT_BYTES),
                       ("object_bytes", MAX_OBJECT_BYTES)):
        if type(value[key]) is not int or not 0 < value[key] <= limit:
            raise ValueError("invalid local trend object byte count")
    return value


def _ref_slot(value, path):
    """Resolve typed keys or indices only to an explicit null placeholder."""
    if type(path) is not list or not 0 < len(path) <= MAX_DEPTH:
        raise ValueError("invalid local trend reference path")
    for step in path:
        if ((type(value) is dict and type(step) is str and step in value) or
                (type(value) is list and type(step) is int and 0 <= step < len(value))):
            parent, value = value, value[step]
        else:
            raise ValueError("unresolved local trend reference path")
    if value is not None:
        raise ValueError("local trend reference must replace a null placeholder")
    return parent, path[-1]


class LocalTrendObjectStore:
    """Persist immutable, compressed JSON trees under one explicit root."""

    def __init__(self, root):
        """Check the root without creating it or reading a receipt prematurely."""
        self.root = _checked_path(_absolute(root))

    def _blob(self, digest):
        """Map a validated SHA-256 identifier to its sole allowed object file."""
        return self.root / "objects" / (digest + ".zlib")

    def _put_object(self, original, skeleton, refs, logical_bytes, logical_sha):
        """Create one immutable envelope, or read its existing bytes to prove reuse."""
        # Each extracted child replaces exactly four wire bytes (null) in the
        # skeleton. Only count small ref metadata again, not the numeric Body.
        skeleton_bytes = logical_bytes - sum(ref["object"]["logical_bytes"] - 4 for ref in refs)
        _encoded_size(refs, MAX_OBJECT_BYTES - _ENVELOPE_FRAME_BYTES - skeleton_bytes, label="object")
        if logical_sha is None:
            _, logical_sha = self._logical_identity(original)
        envelope = _canonical({"schema": OBJECT_SCHEMA, "value": skeleton, "refs": refs})
        payload = zlib.compress(envelope, level=6)
        descriptor = _descriptor({"logical_bytes": logical_bytes, "logical_sha256": logical_sha,
            "stored_bytes": len(payload), "stored_sha256": sha256(payload).hexdigest(),
            "object_bytes": len(envelope)})
        path = _checked_path(self._blob(descriptor["stored_sha256"]))
        try:
            if not path.exists():
                _atomic_write(path, payload, replace=False)
                return descriptor
        except FileExistsError:
            pass
        # The candidate was built from validated logical data and verified
        # children. Byte-for-byte comparison also binds any reused envelope.
        if _read_bytes(path, MAX_OBJECT_BYTES, exact=len(payload)) != payload:
            raise ValueError("existing local trend object differs from its content address")
        return descriptor

    @staticmethod
    def _logical_identity(value):
        """Digest admitted logical JSON independently of references and compression."""
        payload = _canonical(value)
        return len(payload), sha256(payload).hexdigest()

    def write_document(self, value):
        """Normalize sizeable known collections, retaining all other JSON verbatim."""
        logical_bytes = _encoded_size(value, MAX_LOGICAL_BYTES, label="logical")
        verified = {}

        def write(current, size, digest=None):
            """Encode one JSON root with separately located extraction slots."""
            refs = []
            visits, children_bytes = 1, 0

            def normalize(part, path):
                """Walk containers and extract geometry and lineage under known keys."""
                nonlocal visits, children_bytes
                if type(part) is dict:
                    result = {}
                    for key in sorted(part):
                        child = part[key]
                        child_path = path + (key,)
                        if key in _COLLECTIONS and type(child) is list and len(child) >= 4:
                            identity = self._logical_identity(child)
                            if identity not in verified:
                                verified[identity] = write(child, *identity)
                            descriptor, child_visits, child_bytes = verified[identity]
                            visits += child_visits
                            children_bytes += child_bytes
                            # A repeated subtree still visits all of its child
                            # slots on read, even when it has one physical blob.
                            if visits > MAX_REFERENCES or children_bytes > MAX_TOTAL_OBJECT_BYTES:
                                raise ValueError("local trend storage exceeds the expanded object limits")
                            refs.append({"path": list(child_path), "object": descriptor})
                            result[key] = None
                        else:
                            result[key] = normalize(child, child_path)
                    return result
                if type(part) is list:
                    return [normalize(item, path + (i,)) for i, item in enumerate(part)]
                return part

            descriptor = self._put_object(current, normalize(current, ()), refs, size, digest)
            total = children_bytes + descriptor["object_bytes"]
            if total > MAX_TOTAL_OBJECT_BYTES:
                raise ValueError("local trend storage exceeds the expanded object byte limit")
            return descriptor, visits, total

        descriptor, _, _ = write(value, logical_bytes)
        return descriptor

    def read_document(self, descriptor):
        """Expand an authenticated object tree with limits checked before expansion."""
        visits = 0
        object_bytes = 0
        active = set()

        def read(identity, base):
            """Verify the stored envelope and the independently expanded logical identity."""
            nonlocal visits, object_bytes
            identity = _descriptor(identity)
            name = identity["stored_sha256"]
            visits += 1
            object_bytes += identity["object_bytes"]
            if visits > MAX_REFERENCES or object_bytes > MAX_TOTAL_OBJECT_BYTES or base > MAX_DEPTH or name in active:
                raise ValueError("local trend object graph is cyclic or exceeds storage limits")
            active.add(name)
            try:
                try:
                    payload = _read_bytes(self._blob(name), MAX_OBJECT_BYTES, exact=identity["stored_bytes"])
                except OSError as error:
                    raise ValueError(f"local trend object unavailable: {name}") from error
                if sha256(payload).hexdigest() != name:
                    raise ValueError("local trend object stored SHA-256 differs")
                inflater = zlib.decompressobj()
                try:
                    encoded = inflater.decompress(payload, identity["object_bytes"] + 1)
                except zlib.error as error:
                    raise ValueError("invalid local trend object compression") from error
                if (len(encoded) != identity["object_bytes"] or not inflater.eof or
                        inflater.unused_data or inflater.unconsumed_tail):
                    raise ValueError("local trend object inflated byte count or stream differs")
                envelope = _decode(encoded)
                del payload, encoded
                if (type(envelope) is not dict or set(envelope) != {"schema", "value", "refs"} or
                        envelope["schema"] != OBJECT_SCHEMA or type(envelope["refs"]) is not list):
                    raise ValueError("invalid local trend object schema")
                value = envelope["value"]
                refs = envelope["refs"]
                size = _encoded_size(value, MAX_OBJECT_BYTES if refs else MAX_LOGICAL_BYTES,
                                     label="object" if refs else "logical", depth=base)
                if len(refs) >= MAX_REFERENCES:
                    raise ValueError("local trend storage exceeds the reference limit")
                if refs:
                    slots, paths = [], set()
                    # Account for every occurrence before following any child,
                    # so a tiny repeated object cannot expand past the budget.
                    for ref in refs:
                        if type(ref) is not dict or set(ref) != {"path", "object"}:
                            raise ValueError("invalid local trend object reference")
                        parent, end = _ref_slot(value, ref["path"])
                        path = tuple(ref["path"])
                        child = _descriptor(ref["object"])
                        if path in paths:
                            raise ValueError("duplicate local trend reference path")
                        paths.add(path)
                        size += child["logical_bytes"] - 4  # Replace the canonical bytes of null.
                        slots.append((parent, end, child, len(path)))
                    if size != identity["logical_bytes"]:
                        raise ValueError("local trend object expanded byte count differs")
                    for parent, end, child, depth in slots:
                        parent[end] = read(child, base + depth)
                if self._logical_identity(value) != (identity["logical_bytes"], identity["logical_sha256"]):
                    raise ValueError("local trend object logical identity differs")
                return value
            finally:
                active.remove(name)

        return read(descriptor, 0)

    def _pointer_path(self, path):
        """Keep explicit pointer paths under the store, including existing ancestry."""
        path = _absolute(path)
        if not path.is_relative_to(self.root) or path == self.root or path.is_relative_to(self.root / "objects"):
            raise ValueError("local trend pointer escapes its publication root")
        return _checked_path(path)

    def write_pointer(self, path, value):
        """Publish a movable pointer only after all objects are complete."""
        path = self._pointer_path(path)
        descriptor = self.write_document(value)
        _atomic_write(path, _canonical({"schema": POINTER_SCHEMA, "document": descriptor}), replace=True)
        return descriptor

    def read_pointer(self, path, *, sha256_pin=None):
        """Read a strict versioned pointer and verify its complete transitive tree."""
        encoded = _read_bytes(self._pointer_path(path), MAX_POINTER_BYTES)
        if sha256_pin is not None and sha256(encoded).hexdigest() != sha256_pin:
            raise ValueError("local trend pointer bytes differ from the independent pin")
        pointer = _decode(encoded)
        if (type(pointer) is not dict or set(pointer) != {"schema", "document"} or
                pointer["schema"] != POINTER_SCHEMA):
            raise ValueError("invalid local trend pointer schema")
        return self.read_document(pointer["document"])

    def publish_manifest(self, path, payload):
        """Publish one prevalidated saved manifest as an immutable completion marker."""
        if len(payload) > MAX_MANIFEST_BYTES:
            raise ValueError("local trend manifest size exceeds the byte limit")
        _atomic_write(self._pointer_path(path), payload, replace=False)


class LocalTrendReceiptStore:
    """Store the shared raw and optional processed receipts as distinct pointers."""

    def __init__(self, store):
        """Use the run root's fixed cache pointer."""
        self.store = store
        self.path = store.root / "cache.json"

    def load_raw_entry(self, *, cache_key, contract, package):
        """Run the unchanged shared receipt validator only after checked decoding."""
        from .evidence_package_storage import _load_raw_receipt

        try:
            return _load_raw_receipt(self.store.read_pointer(self.path),
                cache_key=cache_key, contract=contract, package=package)
        except (OSError, ValueError, TypeError, KeyError, IndexError):
            return None

    def save_raw_output(self, *, cache_key, contract, raw_output):
        """Share the same logical receipt as the compact saved publication."""
        from .evidence_package_storage import serialize_raw_output_bytes

        receipt = _decode(serialize_raw_output_bytes(cache_key=cache_key, contract=contract, raw_output=raw_output))
        self.store.write_pointer(self.path, receipt)

    def load_processed_entry(self, *, raw_output, processor):
        """Require both a verified object tree and a current raw and recipe binding."""
        from .evidence_package_storage import _read_processed_payload, processed_cache_key

        path = self.store.root / f"processed-{processed_cache_key(raw_output, processor)}.json"
        try:
            return _read_processed_payload(self.store.read_pointer(path), raw_output=raw_output, processor=processor)
        except (OSError, ValueError, TypeError, KeyError, IndexError):
            return None

    def save_processed_output(self, output):
        """Publish successful processing under its own raw-content and recipe identity."""
        from .evidence_package_storage import serialize_processed_output_bytes

        payload = serialize_processed_output_bytes(output)
        if payload is not None:
            path = self.store.root / f"processed-{output.processing_identity}.json"
            self.store.write_pointer(path, _decode(payload))
