"""OpenAQ v3 adapter (M4). Ground readings require verified station metadata (D-003).

Endpoints used (OpenAQ API v3, see docs/data-sources.md):
  GET /v3/locations                 - discovery near a candidate city (coordinates+radius, iso=PK)
  GET /v3/locations/{id}/latest     - latest value per sensor at one location
Auth: ``X-API-Key`` header from the OPENAQ_API_KEY environment variable.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Tuple

from app.schemas import GROUND_SENSOR, RecordValidationError, make_record
from app.schemas.geo import CITY_CENTRES, CITY_MAX_DISTANCE_KM, haversine_km, verify_location
from app.schemas.pollutants import normalize_pollutant
from app.schemas.timeutil import to_utc_iso

from .base import CollectionResult
from .config import CollectorSettings
from .errors import (CollectorError, MissingApiKeyError, ProviderHTTPError, ProviderInvalidResponse,
                     ProviderRateLimited)
from .http import HttpFetcher, RateLimiter

log = logging.getLogger("airpulse.collectors.openaq")

PROVIDER = "openaq"
BASE_URL = "https://api.openaq.org/v3"
# Published general limits: 60 requests/minute and 2,000/hour (docs/data-sources.md).
DEFAULT_WINDOWS = [(60, 60.0), (2000, 3600.0)]
SEARCH_RADIUS_M = 25_000
LOCATIONS_LIMIT = 100
DEFAULT_MAX_LOCATIONS = 10
LATEST_COORD_TOLERANCE_KM = 5.0
ATTRIBUTION = ("Data via OpenAQ (openaq.org) from the original data provider named in source.data_owner / "
               "source.upstream_provider. Licence terms vary by provider; check source.licenses.")


def _name(obj) -> Optional[str]:
    if isinstance(obj, Mapping):
        v = obj.get("name")
        return v.strip() if isinstance(v, str) and v.strip() else None
    return None


class OpenAQCollector:
    def __init__(self, settings: Optional[CollectorSettings] = None, fetcher: Optional[HttpFetcher] = None,
                 *, max_locations: int = DEFAULT_MAX_LOCATIONS):
        self.settings = settings or CollectorSettings.from_env()
        self.max_locations = max(1, max_locations)
        self._key = self.settings.require_openaq_key()  # fail before any HTTP call
        self.fetcher = fetcher or HttpFetcher(
            timeout=self.settings.timeout_seconds, max_retries=self.settings.max_retries,
            rate_limiter=RateLimiter(DEFAULT_WINDOWS), secrets=[self._key])
        self._headers = {"X-API-Key": self._key}

    def __repr__(self) -> str:  # never expose the key
        return f"OpenAQCollector(max_locations={self.max_locations}, key=<set>)"

    # -- public ------------------------------------------------------------------
    def collect_city(self, city: str, *, now: Optional[datetime] = None) -> CollectionResult:
        name, lat, lon = self._city(city)
        result = CollectionResult(provider=PROVIDER)
        params = {"coordinates": f"{lat},{lon}", "radius": SEARCH_RADIUS_M, "iso": "PK",
                  "limit": LOCATIONS_LIMIT, "page": 1}
        resp = self.fetcher.get_json(f"{BASE_URL}/locations", params=params, headers=self._headers)
        result.requests_made += 1
        locations = resp.data.get("results")
        if not isinstance(locations, list):
            raise ProviderInvalidResponse("OpenAQ /locations response has no 'results' list")
        if not locations:
            result.warnings.append(f"OpenAQ returned no locations within {SEARCH_RADIUS_M // 1000} km of {name}")
            return result
        if len(locations) >= LOCATIONS_LIMIT:
            result.warnings.append("location list may be truncated (pagination not implemented)")

        verified: List[Tuple[float, Dict[str, Any]]] = []
        for loc in locations:
            ok, codes, info = self.verify_location_payload(loc, name)
            if ok:
                verified.append((info["distance_km"], loc))
            else:
                result.reject(codes, city=name, location_id=loc.get("id") if isinstance(loc, Mapping) else None)
        verified.sort(key=lambda t: t[0])
        if len(verified) > self.max_locations:
            result.warnings.append(f"{len(verified)} verified locations; querying nearest {self.max_locations} "
                                   "to respect rate limits")
            verified = verified[: self.max_locations]

        for _, loc in verified:
            try:
                self._collect_location(name, loc, result, now)
            except (ProviderRateLimited, MissingApiKeyError):
                raise
            except ProviderHTTPError as exc:
                if exc.status in (401, 403):
                    raise
                result.errors.append(f"location {loc.get('id')}: {exc}")
            except CollectorError as exc:
                result.errors.append(f"location {loc.get('id')}: {type(exc).__name__}: {exc}")
        return result

    # -- location verification (pure) ----------------------------------------------
    def verify_location_payload(self, loc: Any, city: str) -> Tuple[bool, List[str], Dict[str, Any]]:
        """Return ``(ok, rejection_codes, info)`` for one /locations result."""
        if not isinstance(loc, Mapping):
            return False, ["LOCATION_NOT_OBJECT"], {}
        codes: List[str] = []
        if loc.get("id") is None:
            codes.append("LOCATION_ID_MISSING")
        country = loc.get("country")
        country_code = country.get("code") if isinstance(country, Mapping) else None
        coords = loc.get("coordinates") if isinstance(loc.get("coordinates"), Mapping) else {}
        lat, lon = coords.get("latitude"), coords.get("longitude")
        _, loc_issues, _ = verify_location(country_code, lat, lon, city)
        codes += [c for c, _m in loc_issues]
        if loc.get("isMobile") is True:
            codes.append("MOBILE_LOCATION_UNVERIFIABLE")
        sensors = loc.get("sensors")
        if not isinstance(sensors, list) or not sensors:
            codes.append("NO_SENSOR_METADATA")
        if not (_name(loc.get("owner")) or _name(loc.get("provider"))):
            codes.append("SOURCE_METADATA_MISSING")
        info: Dict[str, Any] = {}
        if not codes:
            c = CITY_CENTRES[city.lower()]
            info["distance_km"] = haversine_km(lat, lon, c[1], c[2])
        return (not codes), codes, info

    # -- internals -----------------------------------------------------------------
    def _collect_location(self, city: str, loc: Mapping[str, Any], result: CollectionResult,
                          now: Optional[datetime]) -> None:
        loc_id = loc["id"]
        resp = self.fetcher.get_json(f"{BASE_URL}/locations/{loc_id}/latest", params={"limit": 100},
                                     headers=self._headers)
        result.requests_made += 1
        rows = resp.data.get("results")
        if not isinstance(rows, list):
            raise ProviderInvalidResponse(f"OpenAQ latest response for location {loc_id} has no 'results' list")
        if not rows:
            result.warnings.append(f"location {loc_id}: latest returned no measurements")
            return
        self.parse_latest(city, loc, rows, result, request_url=resp.url, now=now)

    def parse_latest(self, city: str, loc: Mapping[str, Any], rows: List[Any], result: CollectionResult,
                     *, request_url: Optional[str] = None, now: Optional[datetime] = None,
                     retrieved_at: Optional[datetime] = None) -> CollectionResult:
        """Convert /locations/{id}/latest rows to canonical records (location already verified)."""
        ok, codes, _ = self.verify_location_payload(loc, city)
        if not ok:  # defence in depth: never emit ground records for an unverified location
            result.reject(codes, city=city, location_id=loc.get("id") if isinstance(loc, Mapping) else None)
            return result
        loc_id = loc["id"]
        lat, lon = loc["coordinates"]["latitude"], loc["coordinates"]["longitude"]
        country_code = loc["country"]["code"]
        sensor_meta = {str(s.get("id")): s for s in loc["sensors"] if isinstance(s, Mapping) and s.get("id") is not None}
        retrieved = to_utc_iso(retrieved_at or now or datetime.now(timezone.utc))
        source = {
            "provider": PROVIDER, "endpoint": f"{BASE_URL}/locations/{{id}}/latest",
            "data_owner": _name(loc.get("owner")), "upstream_provider": _name(loc.get("provider")),
            "location_id": str(loc_id), "attribution": ATTRIBUTION,
            "licenses": loc.get("licenses") if isinstance(loc.get("licenses"), list) else None,
            "sensor_grade": ("REFERENCE_MONITOR" if loc.get("isMonitor") is True else
                             "LOW_COST_SENSOR" if loc.get("isMonitor") is False else "UNKNOWN"),
        }
        skipped: Dict[str, int] = {}
        for row in rows:
            if not isinstance(row, Mapping):
                result.reject(["ROW_NOT_OBJECT"], city=city, location_id=loc_id)
                continue
            sid = row.get("sensorsId")
            sensor = sensor_meta.get(str(sid))
            if sensor is None:
                result.reject(["UNKNOWN_SENSOR"], city=city, location_id=loc_id, sensor_id=sid)
                continue
            param = sensor.get("parameter") if isinstance(sensor.get("parameter"), Mapping) else {}
            pol = normalize_pollutant(param.get("name"))
            if pol is None:  # e.g. temperature, pm1, bc: out of schema v1 scope, not an error
                key = str(param.get("name"))
                skipped[key] = skipped.get(key, 0) + 1
                continue
            rc = row.get("coordinates")
            if isinstance(rc, Mapping) and isinstance(rc.get("latitude"), (int, float)) \
                    and isinstance(rc.get("longitude"), (int, float)):
                if haversine_km(lat, lon, rc["latitude"], rc["longitude"]) > LATEST_COORD_TOLERANCE_KM:
                    result.reject(["LATEST_COORDINATES_MISMATCH"], city=city, location_id=loc_id, sensor_id=sid)
                    continue
            dt = row.get("datetime") if isinstance(row.get("datetime"), Mapping) else {}
            provenance = {
                "retrieved_at_utc": retrieved, "request_url": request_url,
                "location_name": loc.get("name"), "locality": loc.get("locality"),
                "observed_at_local": dt.get("local"), "location_timezone": loc.get("timezone"),
                "is_monitor": loc.get("isMonitor"), "is_mobile": loc.get("isMobile"),
                "openaq_parameter": param.get("name"), "openaq_units": param.get("units"),
                "country_source": "PROVIDER",
            }
            try:
                result.records.append(make_record(
                    provider=PROVIDER, data_type=GROUND_SENSOR, city=city, country_code=country_code,
                    latitude=lat, longitude=lon, pollutant=pol, value=row.get("value"),
                    unit=param.get("units"), observed_at=dt.get("utc"), station_id=loc_id,
                    station_name=loc.get("name"), sensor_id=sid, source=source,
                    provenance=provenance, now=now))
            except RecordValidationError as exc:
                result.reject(exc.codes, city=city, location_id=loc_id, sensor_id=sid)
        if skipped:
            result.warnings.append(f"location {loc_id}: skipped unsupported parameters {sorted(skipped)}")
        return result

    @staticmethod
    def _city(city: str):
        entry = CITY_CENTRES.get(str(city).strip().lower())
        if entry is None:
            raise CollectorError(f"{city!r} is not one of the configured Pakistani candidate cities")
        return entry
