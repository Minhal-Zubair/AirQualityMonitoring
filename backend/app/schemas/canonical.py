"""Canonical air-quality record, schema version 1 (M3).

One record = one pollutant observation at one place and time. Missing values
stay ``None`` (never 0). Data type is a hard classification: Open-Meteo is
always ``MODELLED``; only provider data with verified station metadata may be
``GROUND_SENSOR`` (D-003).
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from . import geo, pollutants
from .timeutil import TimestampError, parse_timestamp, to_utc_iso

SCHEMA_VERSION = 1
GROUND_SENSOR = "GROUND_SENSOR"
MODELLED = "MODELLED"
DATA_TYPES = (GROUND_SENSOR, MODELLED)

# Which data types each known provider may emit. Open-Meteo can never be ground.
PROVIDER_DATA_TYPES = {"open-meteo": (MODELLED,), "openaq": (GROUND_SENSOR,)}

QUALITY_OK, QUALITY_SUSPECT, QUALITY_MISSING = "OK", "SUSPECT", "MISSING"
FLAG_MISSING_VALUE = "MISSING_VALUE"
FLAG_ABOVE_PLAUSIBLE = "VALUE_ABOVE_PLAUSIBLE_MAX"
FLAG_UNIT_CONVERTED = "UNIT_CONVERTED"
FLAG_TZ_ASSUMED = "TIMESTAMP_TZ_ASSUMED_UTC"
FLAG_CITY_NOT_IN_REGISTRY = "CITY_NOT_IN_REGISTRY"
SUSPECT_FLAGS = {FLAG_ABOVE_PLAUSIBLE}

FUTURE_TOLERANCE = {GROUND_SENSOR: timedelta(minutes=10), MODELLED: timedelta(hours=1)}
EARLIEST_OBSERVATION = datetime(2000, 1, 1, tzinfo=timezone.utc)

_SECRET_KEY_PARTS = ("apikey", "api_key", "api-key", "token", "authorization", "secret", "password")
_SECRET_VALUE_RE = re.compile(r"(api[_-]?key|token|secret|password)=[^&\s]", re.I)


@dataclass(frozen=True)
class Issue:
    code: str
    message: str


class RecordValidationError(ValueError):
    """Raised when a record fails validation; ``issues`` lists every problem."""

    def __init__(self, issues: List[Issue]):
        self.issues = list(issues)
        super().__init__("; ".join(f"{i.code}: {i.message}" for i in self.issues))

    @property
    def codes(self) -> List[str]:
        return [i.code for i in self.issues]


@dataclass(frozen=True)
class CanonicalRecord:
    schema_version: int
    record_id: str
    data_type: str
    provider: str
    city: str
    country_code: str
    latitude: float
    longitude: float
    pollutant: str
    value: Optional[float]
    unit: Optional[str]
    original_value: Optional[float]
    original_unit: Optional[str]
    observed_at_utc: str
    observed_at_original: Optional[str]
    ingested_at_utc: str
    station_id: Optional[str]
    station_name: Optional[str]
    sensor_id: Optional[str]
    quality_status: str
    quality_flags: Tuple[str, ...]
    source: Dict[str, Any] = field(default_factory=dict)
    provenance: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        d = {k: getattr(self, k) for k in self.__dataclass_fields__}
        d["quality_flags"] = list(self.quality_flags)
        return d

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CanonicalRecord":
        """Rebuild a record from a stored dict, re-validating everything."""
        issues = validate_record_dict(data)
        if issues:
            raise RecordValidationError(issues)
        kwargs = {k: data[k] for k in cls.__dataclass_fields__}
        kwargs["quality_flags"] = tuple(kwargs["quality_flags"])
        return cls(**kwargs)


def _clean_id(value) -> Optional[str]:
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    return text or None


def make_record_id(*, provider, data_type, city, station_id, sensor_id, pollutant,
                   observed_at_utc, latitude=None, longitude=None) -> str:
    """Deterministic ID. Excludes the value, so a re-fetch/correction of the same
    observation maps to the same ID (idempotent persistence in M11)."""
    parts = [provider, data_type, city, station_id or "-", sensor_id or "-", pollutant,
             observed_at_utc]
    if data_type == MODELLED:  # modelled data has no station: identify by grid request point
        parts += [f"{latitude:.4f}", f"{longitude:.4f}"]
    return "ap1-" + hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:32]


def _json_safe(obj, path, issues):
    try:
        json.dumps(obj)
    except (TypeError, ValueError):
        issues.append(Issue("NOT_JSON_SERIALISABLE", f"{path} must be JSON-serialisable"))
        return

    def walk(o, p):
        if isinstance(o, dict):
            for k, v in o.items():
                if any(part in str(k).lower() for part in _SECRET_KEY_PARTS):
                    issues.append(Issue("SECRET_IN_METADATA", f"{p}.{k} looks like a credential field"))
                walk(v, f"{p}.{k}")
        elif isinstance(o, (list, tuple)):
            for i, v in enumerate(o):
                walk(v, f"{p}[{i}]")
        elif isinstance(o, str) and _SECRET_VALUE_RE.search(o):
            issues.append(Issue("SECRET_IN_METADATA", f"{p} contains a credential-like query value"))

    walk(obj, path)


def make_record(*, provider: str, data_type: str, city: str, country_code,
                latitude, longitude, pollutant, value, unit, observed_at,
                assume_tz: Optional[timezone] = None,
                station_id=None, station_name=None, sensor_id=None,
                source: Optional[Dict[str, Any]] = None,
                provenance: Optional[Dict[str, Any]] = None,
                ingested_at: Optional[datetime] = None,
                now: Optional[datetime] = None) -> CanonicalRecord:
    """Normalise raw provider fields into a validated :class:`CanonicalRecord`.

    Raises :class:`RecordValidationError` listing *all* problems found.
    """
    issues: List[Issue] = []
    flags: List[str] = []
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    source = dict(source or {})
    provenance = dict(provenance or {})

    # --- classification / provider -------------------------------------------------
    if data_type not in DATA_TYPES:
        issues.append(Issue("DATA_TYPE_INVALID", f"data_type must be one of {DATA_TYPES}"))
    allowed = PROVIDER_DATA_TYPES.get(provider)
    if allowed is None:
        issues.append(Issue("PROVIDER_UNKNOWN", f"provider {provider!r} is not registered"))
    elif data_type in DATA_TYPES and data_type not in allowed:
        issues.append(Issue("DATA_TYPE_PROVIDER_MISMATCH",
                            f"provider {provider!r} may only emit {allowed}, not {data_type}"))

    # --- pollutant / value / unit --------------------------------------------------
    pol = pollutants.normalize_pollutant(pollutant)
    if pol is None:
        issues.append(Issue("POLLUTANT_UNKNOWN", f"unsupported pollutant {pollutant!r}"))
    num_value: Optional[float] = None
    if value is not None:
        if not pollutants.is_finite_number(value):
            issues.append(Issue("VALUE_NOT_NUMERIC", f"value {value!r} is not a finite number"))
        else:
            num_value = float(value)
            if num_value < 0:
                issues.append(Issue("VALUE_NEGATIVE", f"concentration {num_value} is negative"))
    canon_value, canon_unit, converted = (num_value, None, False)
    if pol is not None:
        canon_value, canon_unit, converted = pollutants.convert_to_canonical(pol, num_value, unit)
        if canon_unit is None:
            issues.append(Issue("UNIT_INVALID", f"unit {unit!r} is unknown or invalid for {pol}"))
    if converted:
        flags.append(FLAG_UNIT_CONVERTED)
    if value is None:
        flags.append(FLAG_MISSING_VALUE)
    elif pol and canon_unit and canon_value is not None:
        limit = pollutants.MAX_PLAUSIBLE.get((pol, canon_unit))
        if limit is not None and canon_value > limit:
            flags.append(FLAG_ABOVE_PLAUSIBLE)

    # --- timestamp -----------------------------------------------------------------
    obs_utc: Optional[datetime] = None
    try:
        obs_utc, assumed = parse_timestamp(observed_at, assume_tz=assume_tz)
        if assumed:
            flags.append(FLAG_TZ_ASSUMED)
        if obs_utc < EARLIEST_OBSERVATION:
            issues.append(Issue("TIMESTAMP_IMPLAUSIBLE", "observation predates 2000-01-01"))
        elif data_type in FUTURE_TOLERANCE and obs_utc > now + FUTURE_TOLERANCE[data_type]:
            issues.append(Issue("TIMESTAMP_IN_FUTURE", f"{to_utc_iso(obs_utc)} is beyond the allowed clock tolerance"))
    except TimestampError as exc:
        issues.append(Issue("TIMESTAMP_INVALID", str(exc)))

    # --- location ------------------------------------------------------------------
    city_name = geo.canonical_city(city)
    if not city_name:
        issues.append(Issue("CITY_MISSING", "city is required"))
    country, loc_issues, in_registry = geo.verify_location(country_code, latitude, longitude, city_name)
    issues += [Issue(c, m) for c, m in loc_issues]
    if city_name and not in_registry:
        flags.append(FLAG_CITY_NOT_IN_REGISTRY)

    # --- station / sensor / source metadata ----------------------------------------
    sid, sen = _clean_id(station_id), _clean_id(sensor_id)
    if data_type == GROUND_SENSOR:
        if not sid:
            issues.append(Issue("STATION_ID_MISSING", "ground records require a station/location id"))
        if not sen:
            issues.append(Issue("SENSOR_ID_MISSING", "ground records require a sensor id"))
        if not (_clean_id(source.get("data_owner")) or _clean_id(source.get("upstream_provider"))):
            issues.append(Issue("SOURCE_METADATA_MISSING",
                                "ground records require source.data_owner or source.upstream_provider"))
    elif data_type == MODELLED and (sid or sen):
        issues.append(Issue("MODELLED_WITH_STATION", "modelled records must not carry station/sensor ids"))
    if source.get("provider") != provider:
        issues.append(Issue("SOURCE_PROVIDER_MISMATCH", "source.provider must equal provider"))
    if not _clean_id(source.get("attribution")):
        issues.append(Issue("ATTRIBUTION_MISSING", "source.attribution is required"))
    _json_safe(source, "source", issues)
    _json_safe(provenance, "provenance", issues)

    if issues:
        raise RecordValidationError(issues)

    obs_iso = to_utc_iso(obs_utc)
    status = (QUALITY_MISSING if num_value is None
              else QUALITY_SUSPECT if SUSPECT_FLAGS & set(flags) else QUALITY_OK)
    ingested = to_utc_iso(ingested_at or now)
    rid = make_record_id(provider=provider, data_type=data_type, city=city_name, station_id=sid,
                         sensor_id=sen, pollutant=pol, observed_at_utc=obs_iso,
                         latitude=float(latitude), longitude=float(longitude))
    return CanonicalRecord(
        schema_version=SCHEMA_VERSION, record_id=rid, data_type=data_type, provider=provider,
        city=city_name, country_code=country, latitude=float(latitude), longitude=float(longitude),
        pollutant=pol, value=canon_value, unit=canon_unit, original_value=num_value,
        original_unit=unit if isinstance(unit, str) else None, observed_at_utc=obs_iso,
        observed_at_original=observed_at if isinstance(observed_at, str) else obs_iso,
        ingested_at_utc=ingested, station_id=sid, station_name=_clean_id(station_name),
        sensor_id=sen, quality_status=status, quality_flags=tuple(dict.fromkeys(flags)),
        source=source, provenance=provenance)


def validate_record_dict(data: Dict[str, Any]) -> List[Issue]:
    """Validate an already-canonical dict (e.g. loaded from storage / Kafka).

    Re-derives value, unit, flags and ID from the stored ``original_*`` fields and
    compares, so tampered or hand-built records are caught.
    """
    if not isinstance(data, dict):
        return [Issue("RECORD_NOT_OBJECT", "record must be a JSON object")]
    expected = set(CanonicalRecord.__dataclass_fields__)
    missing, extra = expected - set(data), set(data) - expected
    issues = [Issue("FIELD_MISSING", f"missing field {m}") for m in sorted(missing)]
    issues += [Issue("FIELD_UNEXPECTED", f"unexpected field {e}") for e in sorted(extra)]
    if missing:
        return issues
    if data["schema_version"] != SCHEMA_VERSION:
        return issues + [Issue("SCHEMA_VERSION_UNSUPPORTED", f"expected version {SCHEMA_VERSION}")]
    try:
        # Stored observed_at_utc is already UTC-with-Z; ingested time doubles as 'now'
        # so records are not rejected merely for being old.
        ingested = parse_timestamp(data["ingested_at_utc"])[0]
        rebuilt = make_record(
            provider=data["provider"], data_type=data["data_type"], city=data["city"],
            country_code=data["country_code"], latitude=data["latitude"], longitude=data["longitude"],
            pollutant=data["pollutant"], value=data["original_value"], unit=data["original_unit"],
            observed_at=data["observed_at_utc"], station_id=data["station_id"],
            station_name=data["station_name"], sensor_id=data["sensor_id"],
            source=data["source"], provenance=data["provenance"], ingested_at=ingested, now=ingested)
    except RecordValidationError as exc:
        return issues + exc.issues
    except TimestampError as exc:
        return issues + [Issue("TIMESTAMP_INVALID", str(exc))]
    rebuilt_d = rebuilt.to_dict()
    for key in ("record_id", "value", "unit", "quality_status", "quality_flags"):
        stored, derived = data[key], rebuilt_d[key]
        if key == "quality_flags":  # TZ_ASSUMED is informational and not re-derivable from UTC text
            stored = [f for f in stored if f != FLAG_TZ_ASSUMED]
            derived = [f for f in derived if f != FLAG_TZ_ASSUMED]
        if stored != derived:
            issues.append(Issue("DERIVED_FIELD_MISMATCH", f"{key} does not match recomputed value"))
    return issues
