"""Immutable core contracts for exact, auditable field lookups."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable, Mapping
from dataclasses import MISSING, dataclass, field, fields, is_dataclass, replace
from enum import Enum
import hashlib
import json
from math import isfinite
from types import MappingProxyType
from typing import Any, Callable, Generic, TypeVar

from .evidence_package_parameters import (
    ParameterSchema,
    ParameterSnapshot,
    compare_parameter_snapshots,
)
from .package_analysis_context import PackageAnalysisContext, resolve_package_analysis_context
from .scene_contract import AnalysisContext, AnalysisPlane


Target = TypeVar("Target")
Value = TypeVar("Value")


class FieldStatus(str, Enum):
    """The six unordered outcome states shared by field samples."""

    ESTABLISHED = "established"
    CONDITIONAL = "conditional"
    UNKNOWN = "unknown"
    OUTSIDE = "outside"
    INVALID = "invalid"
    NOT_AVAILABLE = "not_available"


class FieldResultStatus(str, Enum):
    """Raw computation states retained by a field result envelope."""

    COMPUTED = "computed"
    PARTIAL = "partial"
    NOT_EVALUATED = "not_evaluated"
    NOT_AVAILABLE = "not_available"
    INVALID = "invalid"
    OUTSIDE = "outside"
    AMBIGUOUS = "ambiguous"


def _freeze(value: Any) -> Any:
    """Return a JSON-safe immutable representation of a nested value."""
    if type(value) is _MetadataOverlay:
        return value.mapping
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if is_dataclass(value):
        params = getattr(value, "__dataclass_params__", None)
        if params is None or not params.frozen:
            raise TypeError(f"mutable dataclass {type(value).__name__} is not JSON-safe")
        frozen_fields = {}
        for field in fields(value):
            nested = getattr(value, field.name)
            frozen = _freeze(nested)
            if frozen is not nested:
                if not field.init:
                    raise TypeError(
                        f"frozen dataclass {type(value).__name__} has an unsafe non-init field"
                    )
                frozen_fields[field.name] = frozen
        if not frozen_fields:
            return value
        try:
            # Rebuild the same dataclass type so contract records retain their API.
            return replace(value, **frozen_fields)
        except (TypeError, ValueError) as exc:
            raise TypeError(
                f"frozen dataclass {type(value).__name__} cannot be safely frozen"
            ) from exc
    if isinstance(value, float):
        if not isfinite(value):
            raise ValueError("JSON-safe values cannot contain non-finite floats")
        return value
    if isinstance(value, Mapping):
        if any(not isinstance(key, str) for key in value):
            raise TypeError("mapping keys must be strings")
        # Deep freezing preserves audit data without exposing mutable containers.
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    if isinstance(value, (set, frozenset)):
        return tuple(sorted((_freeze(item) for item in value), key=repr))
    raise TypeError(f"value of type {type(value).__name__} is not JSON-safe")


@dataclass(frozen=True, slots=True, init=False)
class _MetadataOverlay:
    """Reuse privately validated audit values while freezing only local metadata."""

    mapping: Mapping[str, Any]

    def __init__(self, base: Mapping[str, Any] | _MetadataOverlay,
                 local: Mapping[str, Any] | _MetadataOverlay | None = None) -> None:
        """Detach caller mappings; only this private exact type may reuse frozen data."""
        # An exact private overlay already contains deeply frozen values. Reuse
        # its immutable mapping directly so shared request audit records retain
        # identity across per-sample overlays instead of being copied per cell.
        shared = base.mapping if type(base) is _MetadataOverlay else _freeze(base)
        changes = (local.mapping if type(local) is _MetadataOverlay else
                   _freeze({} if local is None else local))
        if not isinstance(shared, Mapping) or not isinstance(changes, Mapping):
            raise TypeError("metadata must be a mapping")
        # Sharing the immutable base avoids copying large per-cell audit payloads.
        object.__setattr__(self, "mapping", MappingProxyType({**shared, **changes}))


def _json_value(value: Any) -> Any:
    """Convert frozen JSON-safe values into deterministic JSON structures."""
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, EvidencePackageChannelReference):
        reference = {name: getattr(value, name) for name in
                     ("package_id", "output_identity", "target_identity", "channel")}
        # Historical raw addresses must keep their exact serialized identity.
        if value.port == "processed":
            reference.update(port=value.port, processing_identity=value.processing_identity)
        return reference
    if isinstance(value, EvidencePackageDependency):
        return {
            "package_id": value.package_id,
            "output_identity": value.output_identity,
            "package_freshness": value.package_freshness,
            "channels": _json_value(value.channels),
        }
    if is_dataclass(value):
        return {field.name: _json_value(getattr(value, field.name)) for field in fields(value)}
    if isinstance(value, Mapping):
        return {str(key): _json_value(item) for key, item in sorted(value.items())}
    if isinstance(value, (tuple, list)):
        return [_json_value(item) for item in value]
    return value


def _canonical_json(value: Any) -> str:
    """Serialize a JSON-safe value with stable key and separator ordering."""
    return json.dumps(_json_value(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


@dataclass(frozen=True, slots=True)
class FieldQuery:
    """Immutable request context retained by every field sample."""

    domain_id: str | None = None
    frame: str | None = None
    plane: Any = None
    height_band: Any = None
    demand: Any = None
    tolerance: float = 0.0
    revision: str = ""

    def __post_init__(self) -> None:
        """Validate scalar query fields and deep-freeze optional context."""
        if self.domain_id is not None and not isinstance(self.domain_id, str):
            raise TypeError("domain_id must be a string or None")
        if self.frame is not None and not isinstance(self.frame, str):
            raise TypeError("frame must be a string or None")
        if not isinstance(self.revision, str):
            raise TypeError("revision must be a string")
        if isinstance(self.tolerance, bool) or not isinstance(self.tolerance, (int, float)):
            raise TypeError("tolerance must be a real number")
        if not isfinite(float(self.tolerance)) or self.tolerance < 0:
            raise ValueError("tolerance must be finite and non-negative")
        object.__setattr__(self, "tolerance", float(self.tolerance))
        for name in ("plane", "height_band", "demand"):
            object.__setattr__(self, name, _freeze(getattr(self, name)))


@dataclass(frozen=True, slots=True)
class FieldSample(Generic[Value]):
    """Immutable value/status result with query, support, and provenance."""

    value: Value | None
    status: FieldStatus
    query: FieldQuery
    support: Any = None
    source_ids: tuple[str, ...] = ()
    provenance: Mapping[str, Any] = MappingProxyType({})
    explanation: str = ""

    def __post_init__(self) -> None:
        """Enforce status-gated values and freeze all audit payloads."""
        try:
            status = self.status if isinstance(self.status, FieldStatus) else FieldStatus(self.status)
        except (TypeError, ValueError) as exc:
            raise ValueError("status must be a valid FieldStatus") from exc
        if not isinstance(self.query, FieldQuery):
            raise TypeError("query must be a FieldQuery")
        if status in {
            FieldStatus.INVALID,
            FieldStatus.NOT_AVAILABLE,
            FieldStatus.OUTSIDE,
            FieldStatus.UNKNOWN,
        } and self.value is not None:
            raise ValueError(f"{status.value} samples cannot carry a value")
        if status in {FieldStatus.CONDITIONAL, FieldStatus.ESTABLISHED} and self.value is None:
            raise ValueError(f"{status.value} samples require a value")
        if not isinstance(self.explanation, str):
            raise TypeError("explanation must be a string")
        if status is FieldStatus.CONDITIONAL and not self.explanation.strip():
            raise ValueError("conditional samples require a scope explanation")
        source_ids = tuple(self.source_ids)
        if any(not isinstance(source_id, str) for source_id in source_ids):
            raise TypeError("source_ids must contain strings")
        provenance = (self.provenance.mapping if type(self.provenance) is _MetadataOverlay
                      else _freeze(self.provenance))
        if not isinstance(provenance, Mapping):
            raise TypeError("provenance must be a mapping")
        if "algorithm_version" not in provenance or "schema_version" not in provenance:
            raise ValueError("provenance requires algorithm_version and schema_version")
        object.__setattr__(self, "status", status)
        object.__setattr__(self, "value", _freeze(self.value))
        object.__setattr__(self, "support", _freeze(self.support))
        object.__setattr__(self, "source_ids", source_ids)
        object.__setattr__(self, "provenance", provenance)


@dataclass(frozen=True, slots=True)
class EvidenceChannelRecord:
    """Immutable, status-bearing observation for one admitted evidence channel."""

    channel: str
    required: bool
    polarity: str
    observation: Any = None
    support: Any = None
    units: str | None = None
    status: FieldResultStatus = FieldResultStatus.COMPUTED
    source_ids: tuple[str, ...] = ()
    provenance: Mapping[str, Any] = MappingProxyType({})
    explanation: str = ""

    def __post_init__(self) -> None:
        """Validate and deeply freeze channel evidence and audit metadata."""
        if not isinstance(self.channel, str) or not self.channel.strip():
            raise ValueError("channel must be a non-empty string")
        if not isinstance(self.required, bool):
            raise TypeError("required must be a boolean")
        if self.polarity not in {"positive", "negative", "conflict", "descriptive"}:
            raise ValueError("polarity must be positive, negative, conflict, or descriptive")
        if self.units is not None and not isinstance(self.units, str):
            raise TypeError("units must be a string or None")
        try:
            status = self.status if isinstance(self.status, FieldResultStatus) else FieldResultStatus(self.status)
        except (TypeError, ValueError) as exc:
            raise ValueError("status must be a valid FieldResultStatus") from exc
        if not isinstance(self.explanation, str):
            raise TypeError("explanation must be a string")
        source_ids = tuple(self.source_ids)
        if any(not isinstance(source_id, str) for source_id in source_ids):
            raise TypeError("source_ids must contain strings")
        provenance = _freeze(self.provenance)
        if not isinstance(provenance, Mapping):
            raise TypeError("provenance must be a mapping")
        if "algorithm_version" not in provenance and provenance.get("inherits_top_level") is not True:
            raise ValueError("channel provenance requires algorithm_version/schema_version or inherits_top_level")
        if "algorithm_version" in provenance and "schema_version" not in provenance:
            raise ValueError("channel provenance requires algorithm_version and schema_version")
        object.__setattr__(self, "status", status)
        object.__setattr__(self, "observation", _freeze(self.observation))
        object.__setattr__(self, "support", _freeze(self.support))
        object.__setattr__(self, "source_ids", source_ids)
        object.__setattr__(self, "provenance", provenance)


@dataclass(frozen=True, slots=True)
class FieldResultEnvelope:
    """Canonical immutable result and audit boundary for field computations."""

    target: Mapping[str, str]
    query: FieldQuery
    raw_status: FieldResultStatus
    channel_set: tuple[str, ...]
    value: Any = None
    support: Any = None
    field_projection: Mapping[str, Any] | None = None
    source_ids: tuple[str, ...] = ()
    provenance: Mapping[str, Any] = MappingProxyType({})
    cache_identity: Mapping[str, str] = MappingProxyType({})
    visualization_ref: Mapping[str, Any] | None = None
    explanation: str = ""
    schema: str = "field-result-envelope/v1"

    def __post_init__(self) -> None:
        """Normalize channel records and enforce envelope freshness invariants."""
        if not isinstance(self.target, Mapping):
            raise TypeError("target must be a mapping")
        if self.schema != "field-result-envelope/v1":
            raise ValueError("schema must be field-result-envelope/v1")
        target = _freeze(self.target)
        if any(not isinstance(target.get(key), str) or not target[key].strip() for key in ("kind", "id", "identity")):
            raise ValueError("target requires non-empty kind, id, and identity")
        if not isinstance(self.query, FieldQuery):
            raise TypeError("query must be a FieldQuery")
        try:
            raw_status = self.raw_status if isinstance(self.raw_status, FieldResultStatus) else FieldResultStatus(self.raw_status)
        except (TypeError, ValueError) as exc:
            raise ValueError("raw_status must be a valid FieldResultStatus") from exc
        channels = tuple(self.channel_set)
        if any(not isinstance(channel, str) or not channel.strip() for channel in channels):
            raise ValueError("channel_set entries must be non-empty strings")
        if len(set(channels)) != len(channels):
            raise ValueError("channel_set cannot contain duplicates")
        channels = tuple(sorted(channels))
        records = ()
        if channels and self.value is None:
            raise ValueError("non-empty channel_set requires channel records")
        if self.value is not None:
            if not isinstance(self.value, Mapping) or "channels" not in self.value:
                raise TypeError("value must be a mapping containing channels")
            records = tuple(self.value["channels"])
            if any(not isinstance(record, EvidenceChannelRecord) for record in records):
                raise TypeError("value.channels must contain EvidenceChannelRecord values")
            keys = [(record.channel, record.polarity) for record in records]
            if len(set(keys)) != len(keys):
                raise ValueError("channel records cannot duplicate channel/polarity keys")
            names = [record.channel for record in records]
            if any(record.channel not in channels for record in records):
                raise ValueError("channel record is outside channel_set")
            if set(names) != set(channels):
                raise ValueError("value.channels must represent every admitted channel")
            records = tuple(sorted(records, key=lambda record: (record.channel, record.polarity)))
        if raw_status is FieldResultStatus.COMPUTED and (not channels or self.value is None):
            raise ValueError("computed results require channel evidence")
        if raw_status is not FieldResultStatus.COMPUTED and not isinstance(self.explanation, str):
            raise TypeError("non-computed results require a string explanation")
        if raw_status is not FieldResultStatus.COMPUTED and not self.explanation.strip():
            raise ValueError("non-computed results require an explanation")
        provenance = _freeze(self.provenance)
        if not isinstance(provenance, Mapping) or "algorithm_version" not in provenance or "schema_version" not in provenance:
            raise ValueError("provenance requires algorithm_version and schema_version")
        cache_identity = _freeze(self.cache_identity)
        if not isinstance(cache_identity, Mapping):
            raise TypeError("cache_identity must be a mapping")
        required_identity = {"input_fingerprint", "source_fingerprint", "query_fingerprint", "channel_fingerprint", "recipe_fingerprint", "algorithm_version", "schema_version", "identity"}
        if required_identity - set(cache_identity) or any(not isinstance(cache_identity[key], str) or not cache_identity[key] for key in required_identity):
            raise ValueError("cache_identity is incomplete")
        source_ids = tuple(self.source_ids)
        if any(not isinstance(source_id, str) for source_id in source_ids):
            raise TypeError("source_ids must contain strings")
        projection = None if self.field_projection is None else _freeze(self.field_projection)
        if projection is not None:
            if projection.get("status") not in {status.value for status in FieldStatus}:
                raise ValueError("field_projection.status must be a valid FieldStatus")
            if not isinstance(projection.get("mapping_reason"), str) or not projection["mapping_reason"].strip():
                raise ValueError("field_projection requires a mapping_reason")
        object.__setattr__(self, "target", target)
        object.__setattr__(self, "raw_status", raw_status)
        object.__setattr__(self, "channel_set", channels)
        object.__setattr__(self, "value", None if self.value is None else MappingProxyType({"channels": records}))
        object.__setattr__(self, "support", _freeze(self.support))
        object.__setattr__(self, "field_projection", projection)
        object.__setattr__(self, "source_ids", source_ids)
        object.__setattr__(self, "provenance", provenance)
        object.__setattr__(self, "cache_identity", cache_identity)
        object.__setattr__(self, "visualization_ref", None if self.visualization_ref is None else _freeze(self.visualization_ref))


@dataclass(frozen=True, slots=True)
class EvidenceChannelReference:
    """Identify one input channel within an immutable field result."""

    result_identity: str
    target_identity: str
    channel: str

    def __post_init__(self) -> None:
        """Reject incomplete references so package outputs remain traceable."""
        for name in ("result_identity", "target_identity", "channel"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")

    @classmethod
    def from_envelope(cls, envelope: FieldResultEnvelope, channel: str) -> EvidenceChannelReference:
        """Create a stable reference to an admitted channel on an envelope."""
        if not isinstance(envelope, FieldResultEnvelope):
            raise TypeError("envelope must be a FieldResultEnvelope")
        if channel not in envelope.channel_set:
            raise ValueError("channel must be admitted by the envelope")
        return cls(
            result_identity=envelope.cache_identity["identity"],
            target_identity=envelope.target["identity"],
            channel=channel,
        )


@dataclass(frozen=True, slots=True)
class EvidencePackageChannelReference:
    """Identify one channel published by an already evaluated evidence package."""

    package_id: str
    output_identity: str
    target_identity: str
    channel: str
    port: str = field(default="raw", kw_only=True)
    processing_identity: str | None = field(default=None, kw_only=True)

    def __post_init__(self) -> None:
        """Reject incomplete external references before they enter lineage data."""
        for name in ("package_id", "output_identity", "target_identity", "channel"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        object.__setattr__(self, "package_id", self.package_id.strip())
        object.__setattr__(self, "output_identity", self.output_identity.strip())
        object.__setattr__(self, "target_identity", self.target_identity.strip())
        object.__setattr__(self, "channel", self.channel.strip())
        if self.port not in {"raw", "processed"}:
            raise ValueError("port must be raw or processed")
        if self.port == "raw" and self.processing_identity is not None:
            raise ValueError("raw references cannot declare processing_identity")
        if self.port == "processed":
            if not isinstance(self.processing_identity, str) or not self.processing_identity.strip():
                raise ValueError("processed references require processing_identity")
            object.__setattr__(self, "processing_identity", self.processing_identity.strip())


@dataclass(frozen=True, slots=True)
class EvidencePackageDependency:
    """Declare the published channels consumed from one upstream package output."""

    package_id: str
    output_identity: str
    channels: tuple[EvidencePackageChannelReference, ...]
    source_output: EvidencePackageOutput | None = None
    package_freshness: str = "unavailable"
    source_processed_output: EvidenceProcessedOutput | None = field(default=None, kw_only=True)

    def __post_init__(self) -> None:
        """Require every declared channel to belong to this package output exactly once."""
        for name in ("package_id", "output_identity"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        package_id = self.package_id.strip()
        output_identity = self.output_identity.strip()
        channels = tuple(self.channels)
        if not channels or any(not isinstance(item, EvidencePackageChannelReference) for item in channels):
            raise ValueError("channels must contain EvidencePackageChannelReference values")
        if any(item.package_id != package_id for item in channels):
            raise ValueError("dependency channels must use the same package_id")
        if any(item.output_identity != output_identity for item in channels):
            raise ValueError("dependency channels must use the same output_identity")
        if len(set(channels)) != len(channels):
            raise ValueError("dependency channels must be unique")
        if self.package_freshness not in {"fresh", "stale", "unavailable"}:
            raise ValueError("package_freshness must be fresh, stale, or unavailable")
        if self.source_output is not None:
            if not isinstance(self.source_output, EvidencePackageOutput):
                raise TypeError("source_output must be an EvidencePackageOutput or None")
            if self.source_output.package_id != package_id or self.source_output.output_identity != output_identity:
                raise ValueError("source_output identity must match dependency package and output")
        if self.source_processed_output is not None:
            if not isinstance(self.source_processed_output, EvidenceProcessedOutput):
                raise TypeError("source_processed_output must be an EvidenceProcessedOutput or None")
            if (self.source_processed_output.package_id != package_id
                    or self.source_processed_output.raw_output_identity != output_identity):
                raise ValueError("source_processed_output identity must match dependency package and output")
        object.__setattr__(self, "package_id", package_id)
        object.__setattr__(self, "output_identity", output_identity)
        object.__setattr__(self, "channels", tuple(sorted(channels, key=lambda item: (
            item.target_identity, item.channel, item.port, item.processing_identity or ""))))


@dataclass(frozen=True, slots=True)
class EvidencePackageResolvedDependency:
    """Separate a freshness-gated channel from its audit-only source record."""

    ref: EvidencePackageChannelReference
    channel: EvidenceOutputChannel | None
    audit_channel: EvidenceOutputChannel | None
    package_freshness: str
    channel_status: FieldResultStatus | None
    effective_status: FieldResultStatus
    explanation: str = ""

    def __post_init__(self) -> None:
        """Enforce the freshness gate and preserve the published channel status."""
        if not isinstance(self.ref, EvidencePackageChannelReference):
            raise TypeError("ref must be an EvidencePackageChannelReference")
        if self.channel is not None and not isinstance(self.channel, EvidenceOutputChannel):
            raise TypeError("channel must be an EvidenceOutputChannel or None")
        if self.audit_channel is not None and not isinstance(self.audit_channel, EvidenceOutputChannel):
            raise TypeError("audit_channel must be an EvidenceOutputChannel or None")
        if self.package_freshness not in {"fresh", "stale", "unavailable"}:
            raise ValueError("package_freshness must be fresh, stale, or unavailable")
        channel_status = self.channel_status
        if channel_status is not None:
            channel_status = channel_status if isinstance(channel_status, FieldResultStatus) else FieldResultStatus(channel_status)
        effective_status = self.effective_status
        if not isinstance(effective_status, FieldResultStatus):
            effective_status = FieldResultStatus(effective_status)
        if self.audit_channel is None and channel_status is not None:
            raise ValueError("channel_status requires an audit channel")
        if self.audit_channel is not None and channel_status is not self.audit_channel.status:
            raise ValueError("channel_status must preserve the source channel status")
        if self.package_freshness == "fresh" and self.channel is not self.audit_channel:
            raise ValueError("fresh dependencies must expose their resolved channel")
        if self.package_freshness != "fresh" and self.channel is not None:
            raise ValueError("stale or unavailable dependencies cannot expose a usable channel")
        expected = (
            channel_status
            if self.package_freshness == "fresh" and self.channel is not None
            else FieldResultStatus.NOT_AVAILABLE
        )
        if effective_status is not expected:
            raise ValueError("effective_status must respect package freshness")
        if not isinstance(self.explanation, str):
            raise TypeError("explanation must be a string")
        object.__setattr__(self, "channel_status", channel_status)
        object.__setattr__(self, "effective_status", effective_status)


@dataclass(frozen=True, slots=True)
class EvidencePackageInput:
    """Provide source envelopes and freshness-qualified upstream channels to a package."""

    source_envelopes: tuple[FieldResultEnvelope, ...]
    resolved_dependencies: tuple[EvidencePackageResolvedDependency, ...] = ()
    analysis_context: PackageAnalysisContext = field(kw_only=True)

    def __post_init__(self) -> None:
        """Keep package callback context immutable and contract-typed."""
        sources = tuple(self.source_envelopes)
        if not isinstance(self.analysis_context, PackageAnalysisContext):
            raise TypeError("analysis_context must be a PackageAnalysisContext")
        resolved = tuple(self.resolved_dependencies)
        if any(not isinstance(item, FieldResultEnvelope) for item in sources):
            raise TypeError("source_envelopes must contain FieldResultEnvelope values")
        if any(not isinstance(item, EvidencePackageResolvedDependency) for item in resolved):
            raise TypeError("resolved_dependencies must contain EvidencePackageResolvedDependency values")
        object.__setattr__(self, "source_envelopes", sources)
        object.__setattr__(self, "resolved_dependencies", resolved)


@dataclass(frozen=True, slots=True)
class EvidenceOutputScale:
    """Describe an output's meaning and any claimed normalization scale."""

    meaning: str
    scale_id: str | None = None
    units: str | None = None
    normalization_method: str | None = None
    value_range: tuple[float, float] | None = None
    endpoint_meanings: tuple[str, str] | None = None

    def __post_init__(self) -> None:
        """Validate declared output scale metadata without choosing a scale."""
        if not isinstance(self.meaning, str) or not self.meaning.strip():
            raise ValueError("meaning must be a non-empty string")
        for name in ("scale_id", "units", "normalization_method"):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f"{name} must be a non-empty string or None")
        if self.value_range is not None:
            if len(self.value_range) != 2:
                raise ValueError("value_range must contain exactly two bounds")
            lower, upper = self.value_range
            if (
                isinstance(lower, bool)
                or isinstance(upper, bool)
                or not isinstance(lower, (int, float))
                or not isinstance(upper, (int, float))
                or not isfinite(float(lower))
                or not isfinite(float(upper))
                or lower >= upper
            ):
                raise ValueError("value_range must contain finite increasing bounds")
            object.__setattr__(self, "value_range", (float(lower), float(upper)))
            if self.endpoint_meanings is None:
                raise ValueError("bounded scales require endpoint_meanings")
        if self.endpoint_meanings is not None:
            endpoints = tuple(self.endpoint_meanings)
            if len(endpoints) != 2 or any(not isinstance(item, str) or not item.strip() for item in endpoints):
                raise ValueError("endpoint_meanings must contain two non-empty strings")
            if self.value_range is None:
                raise ValueError("endpoint_meanings require value_range")
            object.__setattr__(self, "endpoint_meanings", endpoints)


@dataclass(frozen=True, slots=True)
class EvidenceOutputChannel:
    """Store one package-derived output without replacing its source evidence."""

    target: Mapping[str, str]
    channel: str
    observation: Any
    status: FieldResultStatus
    scale: EvidenceOutputScale
    derived_from: tuple[EvidenceChannelReference | EvidencePackageChannelReference, ...]
    source_ids: tuple[str, ...] = ()
    provenance: Mapping[str, Any] = MappingProxyType({})
    explanation: str = ""

    def __post_init__(self) -> None:
        """Freeze output data and require explicit input-channel lineage."""
        target = _freeze(self.target)
        if not isinstance(target, Mapping) or any(
            not isinstance(target.get(key), str) or not target[key].strip()
            for key in ("kind", "id", "identity")
        ):
            raise ValueError("target requires non-empty kind, id, and identity")
        if not isinstance(self.channel, str) or not self.channel.strip():
            raise ValueError("channel must be a non-empty string")
        try:
            status = self.status if isinstance(self.status, FieldResultStatus) else FieldResultStatus(self.status)
        except (TypeError, ValueError) as exc:
            raise ValueError("status must be a valid FieldResultStatus") from exc
        if not isinstance(self.scale, EvidenceOutputScale):
            raise TypeError("scale must be an EvidenceOutputScale")
        lineage = tuple(self.derived_from)
        if not lineage or any(not isinstance(item, (EvidenceChannelReference, EvidencePackageChannelReference)) for item in lineage):
            raise ValueError("derived_from must contain at least one valid channel reference")
        if len(set(lineage)) != len(lineage):
            raise ValueError("derived_from cannot contain duplicate references")
        source_ids = tuple(self.source_ids)
        if any(not isinstance(source_id, str) for source_id in source_ids):
            raise TypeError("source_ids must contain strings")
        if not isinstance(self.explanation, str):
            raise TypeError("explanation must be a string")
        if status is not FieldResultStatus.COMPUTED and not self.explanation.strip():
            raise ValueError("non-computed outputs require an explanation")
        provenance = _freeze(self.provenance)
        if not isinstance(provenance, Mapping):
            raise TypeError("provenance must be a mapping")
        object.__setattr__(self, "target", target)
        object.__setattr__(self, "channel", self.channel.strip())
        object.__setattr__(self, "observation", _freeze(self.observation))
        object.__setattr__(self, "status", status)
        ordered = tuple(sorted(
            lineage,
            key=lambda ref: (
                getattr(ref, "result_identity", getattr(ref, "output_identity", "")),
                ref.target_identity,
                ref.channel,
                getattr(ref, "port", "raw"),
                getattr(ref, "processing_identity", None) or "",
            ),
        ))
        # Scope-wide processors supply one immutable tuple for every channel.
        # Preserve it when already canonical, instead of retaining N sorted copies.
        object.__setattr__(self, "derived_from", lineage if ordered == lineage else ordered)
        object.__setattr__(self, "source_ids", source_ids)
        object.__setattr__(self, "provenance", provenance)


class _PublicationLookup:
    """Keep derived lookups private to one immutable raw or processed publication."""

    # These slots are deliberately outside dataclass fields. They never enter a
    # v1 snapshot, equality, or the constructor used by dataclasses.replace().
    __slots__ = ("_identity", "_channel_index")
    outputs: tuple[EvidenceOutputChannel, ...]

    @property
    def _channels_by_address(self) -> Mapping[tuple[str, str], EvidenceOutputChannel]:
        """Index validated unique addresses on demand, keeping distinct readings separate."""
        index = getattr(self, "_channel_index", None)
        if index is None:
            # Equal computation identities can carry different observations.
            # A global index keyed by identity would silently mix such readings.
            index = MappingProxyType({(item.target["identity"], item.channel): item for item in self.outputs})
            object.__setattr__(self, "_channel_index", index)
        return index


@dataclass(frozen=True, slots=True)
class EvidencePackageOutput(_PublicationLookup):
    """Pair immutable source envelopes with additive package-owned outputs."""

    package_id: str
    output_function: str
    output_function_version: str
    source_envelopes: tuple[FieldResultEnvelope, ...]
    outputs: tuple[EvidenceOutputChannel, ...]
    dependencies: tuple[EvidencePackageDependency, ...] = ()
    schema: str = "evidence-package-output/v1"

    def __post_init__(self) -> None:
        """Validate output lineage while retaining every input envelope unchanged."""
        for name in ("package_id", "output_function", "output_function_version"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        package_id = self.package_id.strip()
        if self.schema != "evidence-package-output/v1":
            raise ValueError("schema must be evidence-package-output/v1")
        envelopes = tuple(self.source_envelopes)
        if not envelopes or any(not isinstance(item, FieldResultEnvelope) for item in envelopes):
            raise ValueError("source_envelopes must contain FieldResultEnvelope values")
        identities = [item.cache_identity["identity"] for item in envelopes]
        if len(set(identities)) != len(identities):
            raise ValueError("source_envelopes cannot contain duplicate result identities")
        envelopes = tuple(sorted(envelopes, key=lambda item: item.cache_identity["identity"]))
        outputs = tuple(self.outputs)
        if not outputs or any(not isinstance(item, EvidenceOutputChannel) for item in outputs):
            raise ValueError("outputs must contain EvidenceOutputChannel values")
        output_keys = [(item.target["identity"], item.channel) for item in outputs]
        if len(set(output_keys)) != len(output_keys):
            raise ValueError("outputs cannot duplicate target/channel pairs")

        dependencies = tuple(self.dependencies)
        if any(not isinstance(item, EvidencePackageDependency) for item in dependencies):
            raise TypeError("dependencies must contain EvidencePackageDependency values")
        declared_external_refs = {
            reference
            for dependency in dependencies
            for reference in dependency.channels
        }
        declared_external_ref_count = sum(len(dependency.channels) for dependency in dependencies)
        if len(declared_external_refs) != declared_external_ref_count:
            raise ValueError("dependencies cannot redeclare the same external channel")
        if any(dependency.package_id == package_id for dependency in dependencies):
            raise ValueError("evidence package output cannot depend on itself")
        available_refs = {
            (item.cache_identity["identity"], item.target["identity"], channel)
            for item in envelopes
            for channel in item.channel_set
        }
        for output in outputs:
            for ref in output.derived_from:
                if isinstance(ref, EvidencePackageChannelReference):
                    if ref not in declared_external_refs:
                        raise ValueError("external output lineage must be declared in dependencies")
                    dependency = next(
                        item for item in dependencies if ref in item.channels
                    )
                    if dependency.package_freshness != "fresh" and output.observation is not None:
                        raise ValueError(
                            "outputs consuming stale or unavailable package channels cannot carry an observation"
                        )
                else:
                    key = (ref.result_identity, ref.target_identity, ref.channel)
                    if key not in available_refs:
                        raise ValueError("output lineage must reference a channel in source_envelopes")
            if any(
                output.target["identity"] == envelope.target["identity"]
                and output.channel in envelope.channel_set
                for envelope in envelopes
            ):
                raise ValueError("package outputs must not replace source evidence channels")

        outputs = tuple(sorted(outputs, key=lambda item: (item.target["identity"], item.channel)))
        object.__setattr__(self, "package_id", package_id)
        object.__setattr__(self, "output_function", self.output_function.strip())
        object.__setattr__(self, "output_function_version", self.output_function_version.strip())
        object.__setattr__(self, "source_envelopes", envelopes)
        object.__setattr__(self, "outputs", outputs)
        # Published outputs retain compact references, not the upstream object graph.
        dependencies = tuple(
            replace(item, source_output=None, source_processed_output=None)
            if item.source_output is not None or item.source_processed_output is not None else item
            for item in dependencies
        )
        object.__setattr__(self, "dependencies", tuple(sorted(
            dependencies, key=lambda item: (item.package_id, item.output_identity)
        )))

    @property
    def output_identity(self) -> str:
        """Return a stable cache key for these inputs and output declarations."""
        identity = getattr(self, "_identity", None)
        if identity is not None:
            return identity
        # The source identity and output declaration versioning invalidate derived results together.
        payload = {
            "schema": self.schema,
            "source_result_identities": tuple(
                envelope.cache_identity["identity"] for envelope in self.source_envelopes
            ),
            "package_id": self.package_id,
            "output_function": self.output_function,
            "output_function_version": self.output_function_version,
            "outputs": tuple(
                {
                    "target": output.target,
                    "channel": output.channel,
                    "derived_from": output.derived_from,
                    "scale": output.scale,
                }
                for output in self.outputs
            ),
        }
        # Historical publications predate cross-package dependencies and keep their IDs.
        if self.dependencies:
            payload["dependencies"] = _json_value(self.dependencies)
        identity = hashlib.sha256(_canonical_json(payload).encode()).hexdigest()
        object.__setattr__(self, "_identity", identity)
        return identity


@dataclass(frozen=True, slots=True)
class EvidenceOutputProcessor:
    """Configure one explicit runtime transformation of an existing raw publication."""

    function_id: str
    version: str
    function: Callable[[EvidencePackageOutput, Mapping[str, Any]], Iterable[EvidenceOutputChannel]]
    parameters: Mapping[str, Any] = MappingProxyType({})
    parameter_schema: ParameterSchema | None = field(default=None, kw_only=True)
    parameter_sources: Mapping[str, str] = field(default_factory=dict, kw_only=True)
    parameter_snapshot: ParameterSnapshot | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        """Validate recipe metadata and detach nested parameters from caller mutation."""
        for name in ("function_id", "version"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
            object.__setattr__(self, name, value.strip())
        if not callable(self.function):
            raise TypeError("function must be callable")
        if not isinstance(self.parameters, Mapping):
            raise TypeError("parameters must be a mapping")
        if self.parameter_schema is not None and not isinstance(self.parameter_schema, ParameterSchema):
            raise TypeError("parameter_schema must be a ParameterSchema or None")
        if not isinstance(self.parameter_sources, Mapping):
            raise TypeError("parameter_sources must be a mapping")
        if self.parameter_schema is None:
            if self.parameter_sources:
                raise ValueError("parameter_sources require parameter_schema")
            object.__setattr__(self, "parameters", _freeze(self.parameters))
            object.__setattr__(self, "parameter_snapshot", None)
            return
        # Resolve once so callbacks and receipts share the same complete, immutable values.
        snapshot = self.parameter_schema.resolve(self.parameters, sources=self.parameter_sources)
        object.__setattr__(self, "parameters", snapshot.effective_parameters)
        object.__setattr__(self, "parameter_sources", snapshot.parameter_sources)
        object.__setattr__(self, "parameter_snapshot", snapshot)


@dataclass(frozen=True, slots=True)
class EvidenceProcessedOutput(_PublicationLookup):
    """Keep optional processed channels separate from the raw publication."""

    package_id: str
    raw_output_identity: str
    raw_payload_fingerprint: str
    processor_id: str | None
    processor_version: str | None
    parameters: Mapping[str, Any]
    outputs: tuple[EvidenceOutputChannel, ...]
    error_code: str | None
    explanation: str = ""
    parameter_snapshot: ParameterSnapshot | None = field(default=None, kw_only=True)

    def __post_init__(self) -> None:
        """Freeze the recipe and require either valid processed channels or one error marker."""
        for name in ("package_id", "raw_output_identity", "raw_payload_fingerprint"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        for name in ("processor_id", "processor_version"):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f"{name} must be a non-empty string or None")
        if (self.processor_id is None) != (self.processor_version is None):
            raise ValueError("processor_id and processor_version must both be present or absent")
        if not isinstance(self.parameters, Mapping):
            raise TypeError("parameters must be a mapping")
        if self.parameter_snapshot is not None:
            if not isinstance(self.parameter_snapshot, ParameterSnapshot):
                raise TypeError("parameter_snapshot must be a ParameterSnapshot or None")
            if self.parameter_snapshot.package_id != self.package_id:
                raise ValueError("parameter snapshot must belong to this package")
            try:
                # Reuse persisted value-contract validation so scalar float
                # normalization remains valid without conflating nested JSON types.
                ParameterSnapshot.from_json({
                    **self.parameter_snapshot.to_json(),
                    "calculated_parameters": _json_value(self.parameters),
                })
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    "parameter snapshot effective values must match parameters"
                ) from exc
        if self.error_code not in {
            None, "OUTPUT_FUNCTION_NOT_CONFIGURED", "OUTPUT_SOURCE_NOT_FRESH", "OUTPUT_PROCESSING_FAILED"
        }:
            raise ValueError("error_code must be a supported processing outcome")
        if (self.processor_id is None) != (self.error_code == "OUTPUT_FUNCTION_NOT_CONFIGURED"):
            raise ValueError("an absent processor requires OUTPUT_FUNCTION_NOT_CONFIGURED")
        if not isinstance(self.explanation, str):
            raise TypeError("explanation must be a string")
        outputs = tuple(self.outputs)
        if self.error_code is None:
            if not outputs or any(not isinstance(item, EvidenceOutputChannel) for item in outputs):
                raise ValueError("successful outputs must contain EvidenceOutputChannel values")
        elif outputs or not self.explanation.strip():
            raise ValueError("processing errors require empty outputs and an explanation")
        keys = [(item.target["identity"], item.channel) for item in outputs]
        if len(set(keys)) != len(keys):
            raise ValueError("outputs cannot duplicate target/channel pairs")
        object.__setattr__(self, "parameters", _freeze(self.parameters))
        object.__setattr__(self, "outputs", tuple(item[2] for item in sorted(
            (output.target["identity"], output.channel, output) for output in outputs
        )))

    @property
    def processing_identity(self) -> str:
        """Bind the complete raw content and explicit recipe independently of raw cache IDs."""
        identity = getattr(self, "_identity", None)
        if identity is not None:
            return identity
        payload = _processed_identity_payload(
            self.package_id, self.raw_output_identity, self.raw_payload_fingerprint,
            self.processor_id, self.processor_version, self.parameters,
            self.parameter_snapshot)
        identity = hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()
        object.__setattr__(self, "_identity", identity)
        return identity


def _processed_identity_payload(
    package_id: str,
    raw_output_identity: str,
    raw_payload_fingerprint: str,
    processor_id: str | None,
    processor_version: str | None,
    parameters: Mapping[str, Any],
    parameter_snapshot: ParameterSnapshot | None,
) -> dict[str, Any]:
    """Build the shared legacy or typed processing identity projection."""
    payload = {
        "package_id": package_id,
        "raw_output_identity": raw_output_identity,
        "raw_payload_fingerprint": raw_payload_fingerprint,
        "processor_id": processor_id,
        "processor_version": processor_version,
    }
    # Typed identities exclude source labels and audit-only metadata by design.
    if parameter_snapshot is not None:
        payload["parameter_identity"] = parameter_snapshot.identity_payload()
    else:
        payload["parameters"] = parameters
    return payload


def _validate_processed_channels(
    outputs: tuple[EvidenceOutputChannel, ...], raw_output: EvidencePackageOutput,
) -> None:
    """Apply the same raw-lineage, status and range rules to callbacks and saved channels."""
    raw_identity = raw_output.output_identity
    # Index exact target/channel addresses once; channel names alone are ambiguous.
    raw_channels = raw_output._channels_by_address
    previous = None
    for output in outputs:
        if (output.observation is not None
                and output.status not in {FieldResultStatus.COMPUTED, FieldResultStatus.PARTIAL}):
            raise ValueError("processed observations require computed or partial status")
        # A shared immutable lineage has identical source constraints only for
        # the same status and presence of an observation. Check each range below.
        same_binding = (previous is not None and output.derived_from is previous.derived_from
                        and output.status is previous.status
                        and (output.observation is None) == (previous.observation is None))
        for reference in (() if same_binding else output.derived_from):
            if not isinstance(reference, EvidencePackageChannelReference) or reference.port != "raw":
                raise ValueError("processed lineage must reference a raw package channel")
            if (reference.package_id != raw_output.package_id
                    or reference.output_identity != raw_identity):
                raise ValueError("processed lineage must match the supplied raw publication")
            source = raw_channels.get((reference.target_identity, reference.channel))
            if source is None:
                raise ValueError("processed lineage target/channel is not published by raw_output")
            # A transform must retain missing and partial evidence limits.
            if output.status is FieldResultStatus.COMPUTED and source.status is not FieldResultStatus.COMPUTED:
                raise ValueError("processing cannot promote a non-computed source to computed")
            if output.observation is not None and (
                source.observation is None
                or source.status not in {FieldResultStatus.COMPUTED, FieldResultStatus.PARTIAL}
            ):
                raise ValueError("processing cannot create an observation from an unusable raw channel")
        previous = output
        if output.scale.value_range is not None and isinstance(output.observation, (int, float)):
            lower, upper = output.scale.value_range
            if not lower <= output.observation <= upper:
                raise ValueError("processed scalar observation is outside its declared range")


def _validate_processed_binding(result: EvidenceProcessedOutput, raw_output: EvidencePackageOutput) -> None:
    """Require exact raw content before admitting a typed processed publication for reading."""
    if not isinstance(result, EvidenceProcessedOutput):
        raise TypeError("processed_output must be an EvidenceProcessedOutput")
    if not isinstance(raw_output, EvidencePackageOutput):
        raise TypeError("raw_output must be an EvidencePackageOutput")
    raw = serialize_evidence_package_output(raw_output)
    if (result.package_id != raw_output.package_id
            or result.raw_output_identity != raw["output_identity"]
            or result.raw_payload_fingerprint != raw["payload_fingerprint"]):
        raise ValueError("processed output must match the exact raw publication content")
    _validate_processed_channels(result.outputs, raw_output)


@dataclass(frozen=True, slots=True)
class EvidencePackage:
    """Define required raw publication and an optional, separate processing port."""

    package_id: str
    output_function_id: str
    output_function_version: str
    output_function: Callable[[tuple[FieldResultEnvelope, ...]], Iterable[EvidenceOutputChannel]] | None
    context_output_function: Callable[[EvidencePackageInput], Iterable[EvidenceOutputChannel]] | None = None
    output_processor: EvidenceOutputProcessor | None = field(default=None, kw_only=True)
    supports_multiple_planes: bool = field(default=False, kw_only=True)

    def __post_init__(self) -> None:
        """Validate stable function metadata before a package can run."""
        for name in ("package_id", "output_function_id", "output_function_version"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if self.output_function is None and self.context_output_function is None:
            raise TypeError("output_function or context_output_function must be callable")
        if self.output_function is not None and not callable(self.output_function):
            raise TypeError("output_function must be callable")
        if self.context_output_function is not None and not callable(self.context_output_function):
            raise TypeError("context_output_function must be callable")
        if self.output_processor is not None and not isinstance(self.output_processor, EvidenceOutputProcessor):
            raise TypeError("output_processor must be an EvidenceOutputProcessor or None")
        if type(self.supports_multiple_planes) is not bool:
            raise TypeError("supports_multiple_planes must be boolean")

    def process_output(
        self,
        raw_output: EvidencePackageOutput,
        *,
        package_freshness: str = "unavailable",
        analysis_context: AnalysisContext | PackageAnalysisContext | None = None,
        package_planes: Iterable[AnalysisPlane] | None = None,
        allow_multiple_planes: bool = False,
    ) -> EvidenceProcessedOutput:
        """Process a matching fresh raw publication without invoking its producer again."""
        if not isinstance(raw_output, EvidencePackageOutput):
            raise TypeError("raw_output must be an EvidencePackageOutput")
        if raw_output.package_id != self.package_id.strip():
            raise ValueError("raw_output package_id must match the package")
        if (raw_output.output_function != self.output_function_id.strip()
                or raw_output.output_function_version != self.output_function_version.strip()):
            raise ValueError("raw_output producer function and version must match the package")
        if package_freshness not in {"fresh", "stale", "unavailable"}:
            raise ValueError("package_freshness must be fresh, stale, or unavailable")
        analysis_context = resolve_package_analysis_context(
            raw_output.source_envelopes,
            analysis_context=analysis_context,
            package_planes=package_planes,
            supports_multiple_planes=self.supports_multiple_planes,
            allow_multiple_planes=allow_multiple_planes,
        )

        # Full content integrity is separate from the historical calculation identity.
        serialized = serialize_evidence_package_output(raw_output)
        processor = self.output_processor
        if (processor is not None and processor.parameter_snapshot is not None
                and processor.parameter_snapshot.package_id != self.package_id.strip()):
            raise ValueError("parameter snapshot must belong to the package")
        metadata = {
            "package_id": raw_output.package_id,
            "raw_output_identity": serialized["output_identity"],
            "raw_payload_fingerprint": serialized["payload_fingerprint"],
            "processor_id": None if processor is None else processor.function_id,
            "processor_version": None if processor is None else processor.version,
            "parameters": {} if processor is None else processor.parameters,
            "parameter_snapshot": None if processor is None else processor.parameter_snapshot,
        }
        if processor is None:
            return EvidenceProcessedOutput(**metadata, outputs=(), error_code="OUTPUT_FUNCTION_NOT_CONFIGURED",
                                           explanation="No output processor is configured for this package.")
        if package_freshness != "fresh":
            return EvidenceProcessedOutput(**metadata, outputs=(), error_code="OUTPUT_SOURCE_NOT_FRESH",
                                           explanation="The raw package has not been confirmed fresh.")
        try:
            produced = processor.function(raw_output, processor.parameters)
            if isinstance(produced, (str, bytes, Mapping)) or not isinstance(produced, Iterable):
                raise TypeError("processor must return an iterable of EvidenceOutputChannel values")
            outputs = tuple(produced)
            if not outputs or any(not isinstance(item, EvidenceOutputChannel) for item in outputs):
                raise ValueError("outputs must contain EvidenceOutputChannel values")
            _validate_processed_channels(outputs, raw_output)
            return EvidenceProcessedOutput(**metadata, outputs=outputs, error_code=None)
        except Exception as exc:
            # A failed transform never exposes a partially yielded channel or raw fallback.
            return EvidenceProcessedOutput(**metadata, outputs=(), error_code="OUTPUT_PROCESSING_FAILED",
                                           explanation=f"Output processing failed: {exc}")

    def evaluate(
        self,
        source_envelopes: Iterable[FieldResultEnvelope],
        *,
        dependencies: Iterable[EvidencePackageDependency] = (),
        dependency_graph: Mapping[str, Iterable[str]] | None = None,
        analysis_context: AnalysisContext | PackageAnalysisContext | None = None,
        package_planes: Iterable[AnalysisPlane] | None = None,
        allow_multiple_planes: bool = False,
    ) -> EvidencePackageOutput:
        """Run additive output validation; a complete graph guarantee requires an explicit graph."""
        envelopes = tuple(source_envelopes)
        if not envelopes or any(not isinstance(item, FieldResultEnvelope) for item in envelopes):
            raise TypeError("source_envelopes must contain FieldResultEnvelope values")
        analysis_context = resolve_package_analysis_context(
            envelopes,
            analysis_context=analysis_context,
            package_planes=package_planes,
            supports_multiple_planes=self.supports_multiple_planes,
            allow_multiple_planes=allow_multiple_planes,
        )

        dependencies = tuple(dependencies)
        if any(not isinstance(item, EvidencePackageDependency) for item in dependencies):
            raise TypeError("dependencies must contain EvidencePackageDependency values")
        if any(item.package_freshness == "fresh" and item.source_output is None for item in dependencies):
            raise ValueError("fresh dependencies require a typed source_output during evaluation")
        if dependency_graph is not None:
            # Materialize one-shot adjacency iterables once for both cycle and declaration checks.
            graph = _normalize_evidence_package_dependency_graph(dependency_graph)
            _validate_evidence_package_dependency_cycles(graph)
            package_id = self.package_id.strip()
            if package_id not in graph:
                raise ValueError("dependency graph must contain the current package")
            if set(graph[package_id]) != {item.package_id for item in dependencies}:
                raise ValueError("current package graph edges must match declared dependencies")
            for dependency in dependencies:
                upstream = dependency.source_output
                if upstream is not None and set(graph[dependency.package_id]) != {
                    item.package_id for item in upstream.dependencies
                }:
                    raise ValueError("upstream graph edges must match declared dependencies")
        context = EvidencePackageInput(envelopes, _resolve_package_dependencies(dependencies),
                                       analysis_context=analysis_context)
        if self.context_output_function is not None:
            produced = self.context_output_function(context)
        else:
            produced = self.output_function(envelopes)
        if isinstance(produced, (str, bytes, Mapping)) or not isinstance(produced, Iterable):
            raise TypeError("output_function must return an iterable of EvidenceOutputChannel values")
        outputs = tuple(produced)

        # EvidencePackageOutput enforces lineage, status explanations, scale metadata,
        # duplicate prevention, and source-channel preservation in one shared boundary.
        return EvidencePackageOutput(
            package_id=self.package_id,
            output_function=self.output_function_id,
            output_function_version=self.output_function_version,
            source_envelopes=envelopes,
            outputs=outputs,
            dependencies=dependencies,
        )


def serialize_evidence_package_output(result: EvidencePackageOutput) -> dict[str, Any]:
    """Serialize package outputs together with their complete source envelopes."""
    if not isinstance(result, EvidencePackageOutput):
        raise TypeError("result must be an EvidencePackageOutput")
    serialized = _json_value(result)
    serialized["dependencies"] = [
        {
            "package_id": dependency.package_id,
            "output_identity": dependency.output_identity,
            "package_freshness": dependency.package_freshness,
            "channels": _json_value(dependency.channels),
        }
        for dependency in result.dependencies
    ]
    serialized["output_identity"] = result.output_identity
    # Computation identity excludes readings; this digest covers the full saved content.
    serialized["payload_fingerprint"] = hashlib.sha256(_canonical_json(serialized).encode("utf-8")).hexdigest()
    return serialized


def serialize_evidence_processed_output(result: EvidenceProcessedOutput) -> dict[str, Any]:
    """Save processed content separately, binding recipe identity and all output bytes."""
    if not isinstance(result, EvidenceProcessedOutput):
        raise TypeError("result must be an EvidenceProcessedOutput")
    serialized = _json_value(result)
    if result.parameter_snapshot is None:
        # Keep schema-less receipts byte-for-byte compatible with historical records.
        serialized.pop("parameter_snapshot", None)
    else:
        serialized["parameter_snapshot"] = result.parameter_snapshot.to_json()
    serialized["schema"] = "evidence-processed-output/v1"
    serialized["processing_identity"] = result.processing_identity
    # Recipe identity excludes output readings; a second digest protects those bytes.
    serialized["payload_fingerprint"] = hashlib.sha256(_canonical_json(serialized).encode("utf-8")).hexdigest()
    return serialized


def _validate_snapshot_json(value: Any) -> None:
    """Reject Python-only values before parsing the fixed saved JSON contracts."""
    if value is None or type(value) in (str, bool, int):
        return
    if type(value) is float:
        if not isfinite(value):
            raise ValueError("snapshot JSON values must be finite")
        return
    if type(value) is list:
        for item in value:
            _validate_snapshot_json(item)
        return
    if type(value) is dict and all(type(key) is str for key in value):
        for item in value.values():
            _validate_snapshot_json(item)
        return
    raise TypeError("snapshot payload must contain JSON values only")


def _snapshot_record(payload: Any, record_type: type) -> dict[str, Any]:
    """Check the object shape for an explicitly selected v1 contract record."""
    if type(payload) is not dict:
        raise TypeError(f"{record_type.__name__} must be a JSON object")
    contract_fields = {field.name: field for field in fields(record_type)}
    unknown = set(payload) - contract_fields.keys()
    required = {name for name, field in contract_fields.items()
                if field.default is MISSING and field.default_factory is MISSING}
    if unknown or required - payload.keys():
        raise ValueError(f"{record_type.__name__} has unknown or missing contract fields: "
                         f"{sorted(unknown | (required - payload.keys()))}")
    for name in ("source_ids", "channel_set", "derived_from", "channels", "source_envelopes", "outputs", "dependencies"):
        if name in payload and type(payload[name]) is not list:
            raise TypeError(f"{record_type.__name__}.{name} must be a JSON array")
    for name in ("value_range", "endpoint_meanings"):
        if name in payload and payload[name] is not None and type(payload[name]) is not list:
            raise TypeError(f"{record_type.__name__}.{name} must be a JSON array or null")
    return dict(payload)


def deserialize_field_result_envelope(payload: dict[str, Any]) -> FieldResultEnvelope:
    """Read the fixed v1 envelope JSON schema without interpreting arbitrary object names."""
    _validate_snapshot_json(payload)
    data = _snapshot_record(payload, FieldResultEnvelope)
    if data.get("schema") != "field-result-envelope/v1":
        raise ValueError("schema must be field-result-envelope/v1")
    data["query"] = FieldQuery(**_snapshot_record(data["query"], FieldQuery))
    if data.get("value") is not None:
        value = data["value"]
        if type(value) is not dict or set(value) != {"channels"} or type(value["channels"]) is not list:
            raise ValueError("value must contain only the channels JSON array")
        data["value"] = {"channels": tuple(
            EvidenceChannelRecord(**_snapshot_record(record, EvidenceChannelRecord))
            for record in value["channels"]
        )}
    # Dataclass validation owns evidence semantics after the saved record shapes are admitted.
    return FieldResultEnvelope(**data)


def deserialize_evidence_package_output(payload: dict[str, Any]) -> EvidencePackageOutput:
    """Read fixed v1 output JSON; historical content alone establishes no current freshness."""
    _validate_snapshot_json(payload)
    if type(payload) is not dict:
        raise TypeError("EvidencePackageOutput must be a JSON object")
    data = dict(payload)
    if "output_identity" not in data:
        raise ValueError("saved package output requires output_identity")
    declared_identity = data.pop("output_identity")
    if "payload_fingerprint" in data:
        declared_fingerprint = data.pop("payload_fingerprint")
        content = {key: value for key, value in payload.items() if key != "payload_fingerprint"}
        if declared_fingerprint != hashlib.sha256(_canonical_json(content).encode("utf-8")).hexdigest():
            raise ValueError("payload_fingerprint does not match saved package content")
    data = _snapshot_record(data, EvidencePackageOutput)
    if data.get("schema") != "evidence-package-output/v1":
        raise ValueError("schema must be evidence-package-output/v1")
    data["source_envelopes"] = tuple(deserialize_field_result_envelope(item) for item in data["source_envelopes"])
    data["outputs"] = tuple(_deserialize_output_channel(item) for item in data["outputs"])
    dependencies = []
    for item in data.get("dependencies", ()):
        dependency = _snapshot_record(item, EvidencePackageDependency)
        if {"source_output", "source_processed_output"} & dependency.keys():
            raise ValueError("saved dependencies cannot contain runtime source outputs")
        dependency["channels"] = tuple(
            EvidencePackageChannelReference(**_snapshot_record(ref, EvidencePackageChannelReference))
            for ref in dependency["channels"]
        )
        dependencies.append(EvidencePackageDependency(**dependency))
    data["dependencies"] = tuple(dependencies)
    result = EvidencePackageOutput(**data)
    if declared_identity != result.output_identity:
        raise ValueError("output_identity does not match saved package computation")
    return result


def _deserialize_output_channel(payload: dict[str, Any]) -> EvidenceOutputChannel:
    """Decode the shared channel schema without guessing types from arbitrary object names."""
    channel = _snapshot_record(payload, EvidenceOutputChannel)
    channel["scale"] = EvidenceOutputScale(**_snapshot_record(channel["scale"], EvidenceOutputScale))
    # The fixed local and package reference key sets are disjoint.
    channel["derived_from"] = tuple(
        (EvidencePackageChannelReference(**_snapshot_record(ref, EvidencePackageChannelReference))
         if "package_id" in ref else EvidenceChannelReference(**_snapshot_record(ref, EvidenceChannelReference)))
        for ref in channel["derived_from"]
    )
    return EvidenceOutputChannel(**channel)


def deserialize_evidence_processed_output(
    payload: dict[str, Any], *, raw_output: EvidencePackageOutput,
) -> EvidenceProcessedOutput:
    """Validate saved processed content against explicit raw bytes without running callbacks."""
    _validate_snapshot_json(payload)
    if type(payload) is not dict:
        raise TypeError("EvidenceProcessedOutput must be a JSON object")
    data = dict(payload)
    if data.pop("schema", None) != "evidence-processed-output/v1":
        raise ValueError("schema must be evidence-processed-output/v1")
    if "processing_identity" not in data or "payload_fingerprint" not in data:
        raise ValueError("saved processed output requires processing_identity and payload_fingerprint")
    declared_identity = data.pop("processing_identity")
    declared_fingerprint = data.pop("payload_fingerprint")
    content = {key: value for key, value in payload.items() if key != "payload_fingerprint"}
    if declared_fingerprint != hashlib.sha256(_canonical_json(content).encode("utf-8")).hexdigest():
        raise ValueError("payload_fingerprint does not match saved processed content")
    if "parameter_snapshot" in data:
        data["parameter_snapshot"] = ParameterSnapshot.from_json(data["parameter_snapshot"])
    data = _snapshot_record(data, EvidenceProcessedOutput)
    data["outputs"] = tuple(_deserialize_output_channel(item) for item in data["outputs"])
    result = EvidenceProcessedOutput(**data)
    if declared_identity != result.processing_identity:
        raise ValueError("processing_identity does not match saved processing recipe")
    _validate_processed_binding(result, raw_output)
    return result


def _resolve_package_dependencies(
    dependencies: tuple[EvidencePackageDependency, ...],
) -> tuple[EvidencePackageResolvedDependency, ...]:
    """Resolve declared references while withholding stale observations as usable values."""
    resolved = []
    for dependency in dependencies:
        if dependency.source_output is not None and dependency.channels:
            if dependency.package_freshness not in {"fresh", "stale", "unavailable"}:
                raise ValueError("package_freshness must be fresh, stale, or unavailable")
            if any(reference.port == "processed" for reference in dependency.channels):
                # The binding serializes and fingerprints the complete raw publication, so verify it once
                # before resolving this dependency's exact processed addresses.
                _validate_processed_binding(
                    dependency.source_processed_output,
                    dependency.source_output,
                )
        for reference in dependency.channels:
            if dependency.source_output is not None:
                channel = _read_evidence_package_channel(
                    dependency.source_output,
                    reference,
                    processed_output=dependency.source_processed_output,
                    processed_binding_validated=reference.port == "processed",
                )
                resolved.append(_resolved_package_channel(
                    reference,
                    channel,
                    dependency.package_freshness,
                ))
                continue
            resolved.append(EvidencePackageResolvedDependency(
                ref=reference,
                channel=None,
                audit_channel=None,
                package_freshness=dependency.package_freshness,
                channel_status=None,
                effective_status=FieldResultStatus.NOT_AVAILABLE,
                explanation="upstream package output is unavailable",
            ))
    return tuple(resolved)


def read_evidence_package_channel(
    output: EvidencePackageOutput,
    reference: EvidencePackageChannelReference,
    *,
    processed_output: EvidenceProcessedOutput | None = None,
) -> EvidenceOutputChannel:
    """Read only the explicitly addressed raw or processed port from matching typed outputs."""
    return _read_evidence_package_channel(
        output,
        reference,
        processed_output=processed_output,
        processed_binding_validated=False,
    )


def _read_evidence_package_channel(
    output: EvidencePackageOutput,
    reference: EvidencePackageChannelReference,
    *,
    processed_output: EvidenceProcessedOutput | None,
    processed_binding_validated: bool,
) -> EvidenceOutputChannel:
    """Read one exact address, optionally reusing a dependency-level binding check."""
    if not isinstance(output, EvidencePackageOutput):
        raise TypeError("output must be an EvidencePackageOutput")
    if not isinstance(reference, EvidencePackageChannelReference):
        raise TypeError("reference must be an EvidencePackageChannelReference")
    if output.package_id != reference.package_id:
        raise ValueError("reference package_id does not match output")
    if output.output_identity != reference.output_identity:
        raise ValueError("reference output_identity does not match output")
    publication = output
    if reference.port == "processed":
        if processed_binding_validated:
            if not isinstance(processed_output, EvidenceProcessedOutput):
                raise TypeError("processed_output must be an EvidenceProcessedOutput")
        else:
            _validate_processed_binding(processed_output, output)
        if reference.processing_identity != processed_output.processing_identity:
            raise ValueError("reference processing_identity does not match processed_output")
        publication = processed_output
    channel = publication._channels_by_address.get((reference.target_identity, reference.channel))
    if channel is None:
        raise ValueError("referenced target/channel is not published by output")
    return channel


def resolve_evidence_package_channel(
    output: EvidencePackageOutput,
    reference: EvidencePackageChannelReference,
    *,
    package_freshness: str,
    processed_output: EvidenceProcessedOutput | None = None,
) -> EvidencePackageResolvedDependency:
    """Resolve a published channel while freshness-gating its usable observation."""
    if package_freshness not in {"fresh", "stale", "unavailable"}:
        raise ValueError("package_freshness must be fresh, stale, or unavailable")
    channel = read_evidence_package_channel(output, reference, processed_output=processed_output)
    return _resolved_package_channel(reference, channel, package_freshness)


def _resolved_package_channel(
    reference: EvidencePackageChannelReference,
    channel: EvidenceOutputChannel,
    package_freshness: str,
) -> EvidencePackageResolvedDependency:
    """Apply the package freshness gate to an already address-checked channel."""
    usable = package_freshness == "fresh"
    audit_channel = channel if usable else replace(channel, observation=None)
    return EvidencePackageResolvedDependency(
        ref=reference,
        channel=channel if usable else None,
        audit_channel=audit_channel,
        package_freshness=package_freshness,
        channel_status=channel.status,
        effective_status=channel.status if usable else FieldResultStatus.NOT_AVAILABLE,
        explanation=("" if usable else
            "upstream package is stale" if package_freshness == "stale" else
            "upstream package output is unavailable"),
    )


def validate_evidence_package_dependency_graph(
    graph: Mapping[str, Iterable[str]],
) -> None:
    """Require a closed package graph and reject self-dependencies and longer cycles."""
    _validate_evidence_package_dependency_cycles(_normalize_evidence_package_dependency_graph(graph))


def _normalize_evidence_package_dependency_graph(
    graph: Mapping[str, Iterable[str]],
) -> dict[str, tuple[str, ...]]:
    """Normalize graph IDs once and require every dependency to have a declared node."""
    if not isinstance(graph, Mapping):
        raise TypeError("graph must be a mapping")
    normalized: dict[str, tuple[str, ...]] = {}
    for package_id, dependencies in graph.items():
        if not isinstance(package_id, str) or not package_id.strip():
            raise ValueError("graph package ids must be non-empty strings")
        package_id = package_id.strip()
        if package_id in normalized:
            raise ValueError("graph package ids cannot duplicate after normalization")
        if isinstance(dependencies, (str, bytes)) or not isinstance(dependencies, Iterable):
            raise TypeError("each dependency list must be iterable")
        entries = tuple(dependencies)
        if any(not isinstance(item, str) or not item.strip() for item in entries):
            raise ValueError("dependency package ids must be non-empty strings")
        entries = tuple(item.strip() for item in entries)
        normalized[package_id] = entries
    missing = {item for entries in normalized.values() for item in entries} - normalized.keys()
    if missing:
        raise ValueError(f"dependency graph must be closed; missing package nodes: {sorted(missing)}")
    return normalized


def _validate_evidence_package_dependency_cycles(graph: Mapping[str, tuple[str, ...]]) -> None:
    """Reject cycles in an already normalized closed dependency graph."""
    visiting: list[str] = []
    visited: set[str] = set()

    def visit(package_id: str) -> None:
        """Visit reachable dependencies and report the concrete cycle path."""
        if package_id in visiting:
            start = visiting.index(package_id)
            cycle = visiting[start:] + [package_id]
            raise ValueError("evidence package dependency cycle: " + " -> ".join(cycle))
        if package_id in visited:
            return
        visiting.append(package_id)
        for dependency in graph[package_id]:
            visit(dependency)
        visiting.pop()
        visited.add(package_id)

    for package_id in graph:
        visit(package_id)


def build_field_result_cache_identity(*, target: Mapping[str, Any], query: FieldQuery, channel_declarations: Iterable[Any], input_fingerprint: str, source_fingerprint: str, recipe_fingerprint: str, algorithm_version: str, schema_version: str) -> dict[str, str]:
    """Build deterministic fingerprints for the complete field input boundary."""
    for name, value in (("input_fingerprint", input_fingerprint), ("source_fingerprint", source_fingerprint), ("recipe_fingerprint", recipe_fingerprint), ("algorithm_version", algorithm_version), ("schema_version", schema_version)):
        if not isinstance(value, str) or not value:
            raise ValueError(f"{name} must be a non-empty string")
    canonical_target = _freeze(target)
    if not isinstance(query, FieldQuery):
        raise TypeError("query must be a FieldQuery")
    declarations = tuple(sorted((_freeze(declaration) for declaration in channel_declarations), key=_canonical_json))
    query_payload = {field: getattr(query, field) for field in ("domain_id", "frame", "plane", "height_band", "demand", "tolerance", "revision")}
    query_fingerprint = hashlib.sha256(_canonical_json(query_payload).encode()).hexdigest()
    channel_fingerprint = hashlib.sha256(_canonical_json(declarations).encode()).hexdigest()
    payload = {"target": canonical_target, "query": query_payload, "channel_declarations": declarations, "input_fingerprint": input_fingerprint, "source_fingerprint": source_fingerprint, "recipe_fingerprint": recipe_fingerprint, "algorithm_version": algorithm_version, "schema_version": schema_version}
    identity = hashlib.sha256(_canonical_json(payload).encode()).hexdigest()
    return {"input_fingerprint": input_fingerprint, "source_fingerprint": source_fingerprint, "query_fingerprint": query_fingerprint, "channel_fingerprint": channel_fingerprint, "recipe_fingerprint": recipe_fingerprint, "algorithm_version": algorithm_version, "schema_version": schema_version, "identity": identity}


_EVIDENCE_PACKAGE_CONTRACT_SCHEMA = "field-evidence-package-contract/v1"
_EVIDENCE_PACKAGE_STATUS_SCHEMA = "field-evidence-package-status/v1"
_EVIDENCE_PACKAGE_DEPENDENCIES = (
    "scene",
    "model",
    "source",
    "plane",
    "query",
    "recipe",
    "channels",
)
_EVIDENCE_PACKAGE_OPTIONAL_DEPENDENCIES = ("distance_modulation",)
_EVIDENCE_PACKAGE_REASON_CODES = {
    "scene": "scene_changed",
    "model": "model_changed",
    "source": "source_changed",
    "plane": "plane_changed",
    "query": "query_changed",
    "recipe": "recipe_changed",
    "channels": "channel_set_changed",
    "distance_modulation": "distance_modulation_changed",
}


def fingerprint_evidence_dependency(value: Any) -> str:
    """Return a content-derived SHA-256 for one package dependency value."""
    return hashlib.sha256(_canonical_json(_freeze(value)).encode()).hexdigest()


def _package_target_ids(value: Any) -> tuple[str, ...]:
    """Normalize a package target sequence and reject duplicate identifiers."""
    if isinstance(value, (str, bytes)) or not isinstance(value, Iterable):
        raise TypeError("target_ids must be an iterable of strings")
    target_ids = tuple(value)
    if any(not isinstance(target, str) for target in target_ids):
        raise TypeError("target_ids must contain strings")
    target_ids = tuple(sorted(target_ids))
    if any(not target.strip() for target in target_ids):
        raise ValueError("target_ids must contain non-empty strings")
    if len(set(target_ids)) != len(target_ids):
        raise ValueError("target_ids cannot contain duplicates")
    return target_ids


def _package_dependencies(value: Any) -> tuple[dict[str, str], ...]:
    """Normalize named package dependencies into deterministic records."""
    if isinstance(value, Mapping):
        records = ({"name": name, "fingerprint": fingerprint} for name, fingerprint in value.items())
    else:
        records = value
    if isinstance(records, (str, bytes)) or not isinstance(records, Iterable):
        raise TypeError("dependencies must be a mapping or iterable of mappings")
    normalized = []
    for record in records:
        if not isinstance(record, Mapping):
            raise TypeError("dependency records must be mappings")
        name = record.get("name")
        fingerprint = record.get("fingerprint")
        if name not in (_EVIDENCE_PACKAGE_DEPENDENCIES + _EVIDENCE_PACKAGE_OPTIONAL_DEPENDENCIES):
            raise ValueError(f"unsupported evidence package dependency: {name!r}")
        if not isinstance(fingerprint, str) or not fingerprint:
            raise ValueError(f"dependency {name!r} requires a non-empty fingerprint")
        normalized.append({"name": name, "fingerprint": fingerprint})
    normalized.sort(key=lambda item: item["name"])
    names = [item["name"] for item in normalized]
    missing = set(_EVIDENCE_PACKAGE_DEPENDENCIES) - set(names)
    if missing:
        raise ValueError(f"dependencies missing required names: {sorted(missing)}")
    if len(set(names)) != len(names):
        raise ValueError("dependencies cannot contain duplicate names")
    return tuple(normalized)


def _package_identity_payload(contract: Mapping[str, Any]) -> dict[str, Any]:
    """Return the identity-bearing subset of a package contract."""
    payload = {
        "package_id": contract["package_id"],
        "package_schema": contract["package_schema"],
        "producer": contract["producer"],
        "target_ids": tuple(contract["target_ids"]),
        "dependencies": tuple(contract["dependencies"]),
        "algorithm_version": contract["algorithm_version"],
        "schema_version": contract["schema_version"],
        "invalidation_scope": contract["invalidation_scope"],
    }
    # A typed snapshot contributes only its owner-declared computation values;
    # source labels and audit-only values must not churn raw cache identity.
    if "parameter_snapshot" in contract:
        payload["parameter_snapshot"] = ParameterSnapshot.from_json(
            contract["parameter_snapshot"]
        ).identity_payload()
    return payload


def build_evidence_package_contract(
    *,
    package_id: str,
    package_schema: str,
    producer: str,
    target_ids: Iterable[str],
    dependencies: Mapping[str, str] | Iterable[Mapping[str, str]],
    algorithm_version: str,
    schema_version: str,
    artifacts: Mapping[str, Any] | None = None,
    parameter_snapshot: ParameterSnapshot | None = None,
) -> dict[str, Any]:
    """Build a deterministic package contract without reading or recomputing evidence."""
    for name, value in (
        ("package_id", package_id),
        ("package_schema", package_schema),
        ("producer", producer),
        ("algorithm_version", algorithm_version),
        ("schema_version", schema_version),
    ):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be a non-empty string")
    normalized = {
        "schema": _EVIDENCE_PACKAGE_CONTRACT_SCHEMA,
        "package_id": package_id,
        "package_schema": package_schema,
        "producer": producer,
        "target_ids": list(_package_target_ids(target_ids)),
        "dependencies": list(_package_dependencies(dependencies)),
        "algorithm_version": algorithm_version,
        "schema_version": schema_version,
        "invalidation_scope": "whole_package",
        "artifacts": {},
    }
    artifact_mapping = {} if artifacts is None else artifacts
    if not isinstance(artifact_mapping, Mapping):
        raise TypeError("artifacts must be a JSON mapping")
    frozen_artifacts = _freeze(artifact_mapping)
    normalized["artifacts"] = _json_value(frozen_artifacts)
    if parameter_snapshot is not None:
        if not isinstance(parameter_snapshot, ParameterSnapshot):
            raise TypeError("parameter_snapshot must be a ParameterSnapshot or None")
        if parameter_snapshot.package_id != package_id:
            raise ValueError("parameter snapshot must belong to this package")
        # Keep the expanded snapshot as an additive audit field; identity uses
        # only the projection above so legacy contracts remain byte-compatible.
        normalized["parameter_snapshot"] = parameter_snapshot.to_json()
    identity_payload = _package_identity_payload(normalized)
    normalized["package_identity"] = hashlib.sha256(
        _canonical_json(identity_payload).encode()
    ).hexdigest()
    return normalized


def _validate_evidence_package_contract(contract: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and normalize a stored package contract for status comparison."""
    if not isinstance(contract, Mapping):
        raise TypeError("package contract must be a mapping")
    if contract.get("schema") != _EVIDENCE_PACKAGE_CONTRACT_SCHEMA:
        raise ValueError("unsupported evidence package contract schema")
    snapshot = None
    if "parameter_snapshot" in contract:
        # Validate persisted snapshots before rebuilding the normalized
        # contract; current defaults must never be applied to old receipts.
        snapshot = ParameterSnapshot.from_json(contract["parameter_snapshot"])
    normalized = build_evidence_package_contract(
        package_id=contract.get("package_id"),
        package_schema=contract.get("package_schema"),
        producer=contract.get("producer"),
        target_ids=contract.get("target_ids", ()),
        dependencies=contract.get("dependencies", ()),
        algorithm_version=contract.get("algorithm_version"),
        schema_version=contract.get("schema_version"),
        artifacts=contract.get("artifacts", {}),
        parameter_snapshot=snapshot,
    )
    if contract.get("invalidation_scope") != "whole_package":
        raise ValueError("evidence package invalidation_scope must be whole_package")
    if contract.get("package_identity") != normalized["package_identity"]:
        raise ValueError("package_identity does not match contract contents")
    return normalized


def _best_effort_package_targets(contract: Any) -> tuple[str, ...]:
    """Read target ids for unavailable-status reporting without trusting the contract."""
    if not isinstance(contract, Mapping):
        return ()
    try:
        return _package_target_ids(contract.get("target_ids", ()))
    except (TypeError, ValueError):
        return ()


def evaluate_evidence_package_freshness(
    *,
    cached_contract: Mapping[str, Any] | None,
    current_contract: Mapping[str, Any] | None,
    artifacts_available: bool = True,
) -> dict[str, Any]:
    """Compare package identities and return a UI-facing, read-only status payload."""
    cached_targets = _best_effort_package_targets(cached_contract)
    current_targets = _best_effort_package_targets(current_contract)
    affected_targets = tuple(sorted(set(cached_targets) | set(current_targets)))
    reasons: list[dict[str, Any]] = []
    cached = current = None
    parameter_status = None
    try:
        if cached_contract is not None:
            cached = _validate_evidence_package_contract(cached_contract)
        if current_contract is not None:
            current = _validate_evidence_package_contract(current_contract)
    except (TypeError, ValueError):
        package_id = (
            str(current_contract.get("package_id"))
            if isinstance(current_contract, Mapping) and current_contract.get("package_id")
            else str(cached_contract.get("package_id"))
            if isinstance(cached_contract, Mapping) and cached_contract.get("package_id")
            else ""
        )
        reasons.append({"code": "package_invalid", "dependency": None, "cached": None, "current": None})
        return {
            "schema": _EVIDENCE_PACKAGE_STATUS_SCHEMA,
            "package_id": package_id,
            "cached_package_identity": None,
            "current_package_identity": None,
            "freshness": "unavailable",
            "recompute_required": True,
            "reasons": reasons,
            "affected_targets": list(affected_targets),
            "invalidation_scope": "whole_package",
            "algorithm": {
                "status": "unknown",
                "cached_version": None,
                "current_version": None,
                "recompute_required": True,
            },
        }

    package_id = (
        current["package_id"]
        if current is not None
        else cached["package_id"]
        if cached is not None
        else ""
    )
    if cached is None:
        reasons.append({"code": "package_missing", "dependency": None, "cached": None, "current": current["package_identity"] if current else None})
    if current is None and cached is not None:
        reasons.append({"code": "package_invalid", "dependency": None, "cached": cached["package_identity"] if cached else None, "current": None})

    algorithm_status = "unknown"
    algorithm_recompute = True
    cached_algorithm = cached["algorithm_version"] if cached else None
    current_algorithm = current["algorithm_version"] if current else None
    if cached is not None and current is not None:
        if cached_algorithm == current_algorithm:
            algorithm_status = "same"
            algorithm_recompute = False
        else:
            algorithm_status = "changed"
            reasons.append({"code": "algorithm_version_changed", "dependency": "algorithm", "cached": cached_algorithm, "current": current_algorithm})

    if cached is not None and current is not None:
        cached_dependencies = {item["name"]: item["fingerprint"] for item in cached["dependencies"]}
        current_dependencies = {item["name"]: item["fingerprint"] for item in current["dependencies"]}
        for name in (_EVIDENCE_PACKAGE_DEPENDENCIES + _EVIDENCE_PACKAGE_OPTIONAL_DEPENDENCIES):
            if cached_dependencies.get(name) != current_dependencies.get(name):
                reasons.append({
                    "code": _EVIDENCE_PACKAGE_REASON_CODES[name],
                    "dependency": name,
                    "cached": cached_dependencies.get(name),
                    "current": current_dependencies.get(name),
                })
        if cached["target_ids"] != current["target_ids"]:
            reasons.append({
                "code": "model_changed",
                "dependency": "target_ids",
                "cached": fingerprint_evidence_dependency(cached["target_ids"]),
                "current": fingerprint_evidence_dependency(current["target_ids"]),
            })
        if cached["package_id"] != current["package_id"] or cached["producer"] != current["producer"]:
            reasons.append({
                "code": "model_changed",
                "dependency": "package_definition",
                "cached": cached["package_id"] + "::" + cached["producer"],
                "current": current["package_id"] + "::" + current["producer"],
            })
        if cached["package_schema"] != current["package_schema"] or cached["schema_version"] != current["schema_version"]:
            reasons.append({
                "code": "schema_changed",
                "dependency": "schema",
                "cached": cached["package_schema"] + "::" + cached["schema_version"],
                "current": current["package_schema"] + "::" + current["schema_version"],
            })
        cached_snapshot = cached.get("parameter_snapshot")
        current_snapshot = current.get("parameter_snapshot")
        if cached_snapshot is not None or current_snapshot is not None:
            if cached_snapshot is None or current_snapshot is None:
                # A typed request cannot trust a receipt that omits its owner
                # snapshot.  The storage boundary may still adopt that exact
                # receipt when the package owner reconstructs and verifies it.
                parameter_status = {
                    "reuse": "missing",
                    "exact_match": False,
                    "recompute_required": True,
                    "calculated_parameters": None,
                    "requested_parameters": None,
                    "warnings": [{"code": "parameter_snapshot_missing"}],
                }
                reasons.append({
                    "code": "parameter_snapshot_missing",
                    "dependency": "parameters",
                    "cached": cached_snapshot,
                    "current": current_snapshot,
                })
            else:
                comparison = compare_parameter_snapshots(
                    ParameterSnapshot.from_json(cached_snapshot),
                    ParameterSnapshot.from_json(current_snapshot),
                )
                parameter_status = comparison
                if comparison["recompute_required"]:
                    reasons.append({
                        "code": "parameters_changed",
                        "dependency": "parameters",
                        "cached": cached_snapshot["parameter_fingerprint"],
                        "current": current_snapshot["parameter_fingerprint"],
                    })

    if not artifacts_available:
        reasons.append({"code": "package_invalid", "dependency": "artifacts", "cached": None, "current": None})

    freshness = (
        "unavailable"
        if not artifacts_available or cached is None or current is None
        else "fresh"
        if not reasons
        else "stale"
    )
    status = {
        "schema": _EVIDENCE_PACKAGE_STATUS_SCHEMA,
        "package_id": package_id,
        "cached_package_identity": cached["package_identity"] if cached else None,
        "current_package_identity": current["package_identity"] if current else None,
        "freshness": freshness,
        "recompute_required": bool(reasons),
        "reasons": reasons,
        "affected_targets": list(affected_targets if reasons else ()),
        "invalidation_scope": "whole_package",
        "algorithm": {
            "status": algorithm_status,
            "cached_version": cached_algorithm,
            "current_version": current_algorithm,
            "recompute_required": algorithm_recompute if algorithm_status != "same" else False,
        },
    }
    # Preserve the legacy status shape when neither side carries a typed
    # snapshot; add this field only for a typed comparison or its absence.
    if parameter_status is not None:
        status["parameter_status"] = parameter_status
    return status


def project_field_sample(result: FieldResultEnvelope) -> FieldSample[Any] | None:
    """Project only semantically complete envelopes into the legacy sample contract."""
    if not isinstance(result, FieldResultEnvelope) or result.field_projection is None or result.value is None:
        return None
    if result.raw_status is not FieldResultStatus.COMPUTED:
        return None
    projection = result.field_projection
    try:
        status = FieldStatus(projection["status"])
        provenance = dict(result.provenance)
        provenance.update({"raw_status": result.raw_status.value, "mapping_reason": projection["mapping_reason"]})
        return FieldSample(value=result.value, status=status, query=result.query, support=result.support, source_ids=result.source_ids, provenance=provenance, explanation=projection["mapping_reason"])
    except (TypeError, ValueError):
        return None


class Field(Generic[Target, Value], ABC):
    """Generic exact-lookup field contract for spatial or relation targets."""

    def __init__(
        self,
        *,
        domain: Any = None,
        frame: Any = None,
        value_schema: Any = None,
        representation: Any = None,
        provenance: Mapping[str, Any] | None = None,
    ) -> None:
        """Store immutable field declaration metadata."""
        self.domain = _freeze(domain)
        self.frame = _freeze(frame)
        self.value_schema = _freeze(value_schema)
        self.representation = _freeze(representation)
        # Let __setattr__ distinguish trusted private overlays from ordinary
        # mappings, freezing the latter while preserving validated shared data.
        self.provenance = provenance or {}

    def __setattr__(self, name: str, value: Any) -> None:
        """Keep declared metadata immutable after its first assignment."""
        if name in {"domain", "frame", "value_schema", "representation", "provenance"} and hasattr(
            self, name
        ):
            raise AttributeError(f"{name} is immutable")
        if name in {"domain", "frame", "value_schema", "representation", "provenance"}:
            value = value.mapping if type(value) is _MetadataOverlay else _freeze(value)
        object.__setattr__(self, name, value)

    @abstractmethod
    def evaluate(self, target: Target, query: FieldQuery) -> FieldSample[Value]:
        """Evaluate one exact target under the supplied immutable query."""
        raise NotImplementedError

    def evaluate_many(
        self, targets: Iterable[Target], query: FieldQuery
    ) -> tuple[FieldSample[Value], ...]:
        """Evaluate targets in input order, preserving duplicates and cardinality."""
        # Exact repeated lookup is the least surprising default for relation fields.
        return tuple(self.evaluate(target, query) for target in targets)
