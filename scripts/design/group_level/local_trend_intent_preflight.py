"""Validate explicit spatial intent before a native model process is started."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import sys
from typing import Any

if __package__ and __package__.startswith("scripts."):
    # Blender executes the capture script with the repository root as a top-level path.
    from features.scene_contract import AnalysisPlane
else:
    from ....features.scene_contract import AnalysisPlane


PINNED_PIXI_MANIFEST = Path(
    "D:/PROJECTS/understandOtherPackage/order_analyzer/pixi.toml"
).resolve()


def runtime_code_provenance(code_root: Path) -> dict[str, Any]:
    """Freeze project sources and identify the project modules actually loaded here."""
    root = Path(code_root).resolve()
    directories = ("adapters", "features", "blender_addon", "scripts")
    sources = set(root.glob("*.py"))
    for directory in directories:
        sources.update((root / directory).rglob("*.py"))
    # Freeze lazy-imported sources too: importing a module later must not hide
    # an edit made after the native transaction started.
    files = {}
    for path in sorted(sources):
        resolved = path.resolve()
        if not resolved.is_relative_to(root):
            raise ValueError(f"project source outside selected code root: {path}")
        data = resolved.read_bytes()
        files[resolved.relative_to(root).as_posix()] = {
            "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    root_modules = {path.stem for path in root.glob("*.py")}
    modules = {}
    for name, module in tuple(sys.modules.items()):
        filename = getattr(module, "__file__", None)
        if not filename:
            continue
        path = Path(filename).resolve()
        local_name = name.removeprefix(root.name + ".")
        project_named = (local_name.split(".", 1)[0] in (*directories, *root_modules)
                         or local_name.startswith("group_local_trend_"))
        if project_named and not path.is_relative_to(root):
            raise ValueError(f"loaded project module outside selected code root: {name}: {path}")
        if path.is_relative_to(root):
            relative = path.relative_to(root).as_posix()
            if relative in files:
                modules[name] = {"file": str(path), **files[relative]}
    return {"code_root": str(root), "files": files, "modules": modules}


def checked_runtime_code_provenance(before: dict[str, Any]) -> dict[str, Any]:
    """Reject changed source bytes before retaining the final loaded-module identities."""
    after = runtime_code_provenance(Path(before["code_root"]))
    if after["files"] != before["files"]:
        raise ValueError("runtime code changed during native execution")
    return after


def validate_pixi_manifest(path: Path) -> Path:
    """Require this repository's locked Pixi environment, even from nested code roots."""
    manifest = Path(path).resolve()
    if manifest != PINNED_PIXI_MANIFEST.resolve():
        raise ValueError("only the authorized project Pixi manifest may run this capture")
    if not manifest.is_file() or not manifest.with_name("pixi.lock").is_file():
        raise ValueError("Pixi manifest and same-directory pixi.lock are required")
    import shutil
    if shutil.which("pixi") is None:
        raise ValueError("the installed Pixi executable is required")
    return manifest


def require_authority(value: str) -> str:
    """Require a human-readable authority note without treating it as identity proof."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("a non-empty authority note is required")
    return value.strip()


def _load_json(path: Path) -> dict[str, Any]:
    """Load one strict JSON object and reject non-standard numeric constants."""
    def reject_constant(value: str) -> None:
        """Reject NaN and infinity, which JSON permits only as non-standard extensions."""
        raise ValueError(f"non-finite JSON number is not allowed: {value}")

    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"), parse_constant=reject_constant)
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError(f"cannot read valid intent JSON from {path}") from error
    if type(value) is not dict:
        raise ValueError(f"intent record must be a JSON object: {path}")
    return value


def _source_matches(record: object, expected: object) -> bool:
    """Compare the IFC path, byte count, and digest as one immutable source identity."""
    if type(record) is not dict or type(expected) is not dict:
        return False
    try:
        record_path = Path(record["path"]).resolve()
        expected_path = Path(expected["path"]).resolve()
    except (KeyError, TypeError, OSError, ValueError):
        return False
    return (record_path == expected_path
            and type(record.get("bytes")) is int
            and record.get("bytes") == expected.get("bytes")
            and isinstance(record.get("sha256"), str)
            and record["sha256"].lower() == str(expected.get("sha256", "")).lower())


def outline_from_payload(payload: dict[str, Any]) -> object:
    """Select an explicitly stored outline using the runtime worker's field order."""
    confirmed = payload.get("confirmed_domain")
    if type(confirmed) is dict and "outline" in confirmed:
        return confirmed["outline"]
    if payload.get("scope_polygon"):
        return payload["scope_polygon"]
    analysis_domain = payload.get("analysis_domain")
    if type(analysis_domain) is dict and analysis_domain.get("outline"):
        return analysis_domain["outline"]
    if "outline" in payload:
        return payload["outline"]
    domain = payload.get("domain")
    if type(domain) is dict and domain.get("outline"):
        return domain["outline"]
    raise ValueError("intended domain has no explicit recorded outline")


def _point(value: object, where: str) -> tuple[float, float]:
    """Validate one finite 2D position used by a GeoJSON ring."""
    if not isinstance(value, (list, tuple)) or len(value) < 2:
        raise ValueError(f"{where} must be a two-dimensional coordinate")
    try:
        x, y = float(value[0]), float(value[1])
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(f"{where} contains a non-numeric coordinate") from error
    if not math.isfinite(x) or not math.isfinite(y):
        raise ValueError(f"{where} contains a non-finite coordinate")
    return x, y


def _orientation(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
    """Return the signed 2D cross product used for segment topology checks."""
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_segment(a: tuple[float, float], b: tuple[float, float], point: tuple[float, float]) -> bool:
    """Check whether a collinear point lies within a closed segment."""
    return (min(a[0], b[0]) - 1e-12 <= point[0] <= max(a[0], b[0]) + 1e-12
            and min(a[1], b[1]) - 1e-12 <= point[1] <= max(a[1], b[1]) + 1e-12)


def _segments_intersect(a: tuple[float, float], b: tuple[float, float],
                        c: tuple[float, float], d: tuple[float, float]) -> bool:
    """Detect proper, endpoint, and collinear segment intersections."""
    ab_c, ab_d = _orientation(a, b, c), _orientation(a, b, d)
    cd_a, cd_b = _orientation(c, d, a), _orientation(c, d, b)
    if ((ab_c > 1e-12 and ab_d < -1e-12) or (ab_c < -1e-12 and ab_d > 1e-12)) \
            and ((cd_a > 1e-12 and cd_b < -1e-12) or (cd_a < -1e-12 and cd_b > 1e-12)):
        return True
    return ((abs(ab_c) <= 1e-12 and _on_segment(a, b, c))
            or (abs(ab_d) <= 1e-12 and _on_segment(a, b, d))
            or (abs(cd_a) <= 1e-12 and _on_segment(c, d, a))
            or (abs(cd_b) <= 1e-12 and _on_segment(c, d, b)))


def _ring(value: object, where: str) -> tuple[tuple[float, float], ...]:
    """Validate a closed, non-degenerate simple ring and return its 2D points."""
    if not isinstance(value, (list, tuple)) or len(value) < 4:
        raise ValueError(f"{where} must contain a closed ring with at least four coordinates")
    points = tuple(_point(item, f"{where}[{index}]") for index, item in enumerate(value))
    if points[0] != points[-1]:
        raise ValueError(f"{where} must be closed")
    open_points = points[:-1]
    if len(set(open_points)) < 3:
        raise ValueError(f"{where} must have at least three distinct vertices")
    if any(open_points[index] == open_points[(index + 1) % len(open_points)]
           for index in range(len(open_points))):
        raise ValueError(f"{where} has a zero-length edge")
    area2 = sum(points[index][0] * points[index + 1][1]
                - points[index + 1][0] * points[index][1] for index in range(len(points) - 1))
    if not math.isfinite(area2) or abs(area2) <= 1e-12:
        raise ValueError(f"{where} has zero or invalid area")
    segment_count = len(points) - 1
    for first in range(segment_count):
        for second in range(first + 1, segment_count):
            if second == first + 1 or (first == 0 and second == segment_count - 1):
                continue
            if _segments_intersect(points[first], points[first + 1],
                                   points[second], points[second + 1]):
                raise ValueError(f"{where} self-intersects")
    return points


def _point_in_ring(point: tuple[float, float], ring: tuple[tuple[float, float], ...]) -> bool:
    """Use ray crossing to test strict interior membership for a validated ring."""
    inside = False
    for index in range(len(ring) - 1):
        first, second = ring[index], ring[index + 1]
        if _segments_intersect(first, second, point, point):
            return False
        if (first[1] > point[1]) != (second[1] > point[1]):
            crossing_x = first[0] + (point[1] - first[1]) * (second[0] - first[0]) / (second[1] - first[1])
            if crossing_x > point[0]:
                inside = not inside
    return inside


def _rings_intersect(first: tuple[tuple[float, float], ...],
                     second: tuple[tuple[float, float], ...]) -> bool:
    """Check all edge pairs so holes and multipolygons cannot touch or cross."""
    return any(_segments_intersect(first[i], first[i + 1], second[j], second[j + 1])
               for i in range(len(first) - 1) for j in range(len(second) - 1))


def _polygon(rings_value: object, where: str) -> None:
    """Validate a Polygon's exterior and holes, including strict containment."""
    if not isinstance(rings_value, (list, tuple)) or not rings_value:
        raise ValueError(f"{where} must contain an exterior ring")
    rings = tuple(_ring(item, f"{where}.ring[{index}]") for index, item in enumerate(rings_value))
    exterior = rings[0]
    for index, hole in enumerate(rings[1:], start=1):
        if not _point_in_ring(hole[0], exterior) or _rings_intersect(hole, exterior):
            raise ValueError(f"{where}.ring[{index}] is not strictly inside the exterior")
        for previous in rings[1:index]:
            if (_rings_intersect(hole, previous) or _point_in_ring(hole[0], previous)
                    or _point_in_ring(previous[0], hole)):
                raise ValueError(f"{where} contains overlapping holes")


def validate_outline(value: object) -> dict[str, Any]:
    """Require a finite, valid, positive-area GeoJSON Polygon or MultiPolygon."""
    if type(value) is not dict:
        raise ValueError("intended outline must be a GeoJSON object")
    geometry_type = value.get("type")
    coordinates = value.get("coordinates")
    if geometry_type == "Polygon":
        _polygon(coordinates, "outline")
    elif geometry_type == "MultiPolygon":
        if not isinstance(coordinates, (list, tuple)) or not coordinates:
            raise ValueError("MultiPolygon must contain at least one polygon")
        polygons = []
        for index, polygon_coordinates in enumerate(coordinates):
            _polygon(polygon_coordinates, f"outline.polygon[{index}]")
            polygons.append(tuple(_ring(ring, f"outline.polygon[{index}].ring[{ring_index}]")
                                  for ring_index, ring in enumerate(polygon_coordinates)))
        for index, polygon in enumerate(polygons):
            for previous in polygons[:index]:
                if any(_rings_intersect(first, second) for first in polygon for second in previous):
                    raise ValueError("MultiPolygon components overlap or touch")
                # With disjoint boundaries, containment overlaps material only
                # outside all holes. A separate island inside a hole is valid.
                if ((_point_in_ring(polygon[0][0], previous[0])
                     and not any(_point_in_ring(polygon[0][0], hole) for hole in previous[1:]))
                        or (_point_in_ring(previous[0][0], polygon[0])
                            and not any(_point_in_ring(previous[0][0], hole) for hole in polygon[1:]))):
                    raise ValueError("MultiPolygon components overlap")
    else:
        raise ValueError("intended outline must be a GeoJSON Polygon or MultiPolygon")
    return value


def _validate_confirmed_manifest(payload: dict[str, Any], path: Path) -> tuple[object, str]:
    """Bind the selected geometry to a confirmed candidate and its accepted reducer result."""
    if payload.get("status") != "confirmed":
        raise ValueError("confirmed-domain manifest status is not confirmed")
    selected_version = payload.get("selected_candidate_version_id")
    binding = payload.get("confirmation_binding")
    confirmed_domain = payload.get("confirmed_domain")
    if not isinstance(selected_version, str) or not selected_version \
            or type(binding) is not dict or type(confirmed_domain) is not dict:
        raise ValueError("confirmed-domain manifest lacks its selected version or confirmation binding")
    result_path = path.with_name("confirmed_domain_result.json")
    result_bytes = result_path.read_bytes()
    try:
        result = json.loads(result_bytes.decode("utf-8"), parse_constant=lambda value: (_ for _ in ()).throw(
            ValueError(f"non-finite JSON number is not allowed: {value}")))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("confirmed-domain result is not valid JSON") from error
    if type(result) is not dict or result.get("status") != "active" \
            or type(result.get("attempt")) is not dict or result["attempt"].get("status") != "accepted":
        raise ValueError("confirmed-domain result is not an accepted active result")
    current = result.get("current")
    if type(current) is not dict or current.get("status") != "active" \
            or current.get("candidate_version_id") != selected_version:
        raise ValueError("selected intended candidate is not the current active candidate")
    matches = [candidate for candidate in result.get("candidates", [])
               if type(candidate) is dict and candidate.get("version_id") == selected_version]
    if len(matches) != 1:
        raise ValueError("selected intended candidate version is missing or ambiguous")
    candidate = matches[0]
    if (result.get("selected_candidate_id") != candidate.get("id")
            or candidate.get("status") != "confirmed"):
        raise ValueError("selected intended candidate identity/status differs from the reducer result")
    result_binding = result.get("confirmation_binding")
    result_provenance = result.get("provenance")
    domain_provenance = confirmed_domain.get("provenance")
    binding_keys = ("candidate_identity", "frame_id", "request_id", "source_revision")
    if (type(result_binding) is not dict or type(result_provenance) is not dict
            or type(domain_provenance) is not dict
            or any(not isinstance(binding.get(key), str) or not binding[key]
                   or result_binding.get(key) != binding[key] for key in binding_keys)
            or any(result_provenance.get(key) != binding[key] for key in binding_keys[1:])
            or any(domain_provenance.get(key) != binding[key] for key in ("request_id", "source_revision"))
            or candidate.get("identity") != binding.get("candidate_identity")):
        raise ValueError("confirmed-domain confirmation binding does not match the selected result")
    return candidate.get("outline"), hashlib.sha256(result_bytes).hexdigest()


def read_intended_domain(path: Path, *, expected_source: dict[str, Any] | None = None
                         ) -> tuple[dict[str, Any], dict[str, Any], str | None]:
    """Validate source-bound intent, confirmed result, outline topology, and analysis plane."""
    path = Path(path).resolve()
    payload = _load_json(path)
    if expected_source is not None and not _source_matches(payload.get("source"), expected_source):
        raise ValueError("recorded spatial intent belongs to a different pinned source")
    if payload.get("schema") == "confirmed-wall-domain/1":
        outline, result_sha256 = _validate_confirmed_manifest(payload, path)
    else:
        result_sha256 = None
        outline = outline_from_payload(payload)
    validated_outline = validate_outline(outline)
    try:
        AnalysisPlane.from_dict(payload["analysis_plane"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("intended domain must include a valid analysis plane") from error
    return payload, validated_outline, result_sha256
