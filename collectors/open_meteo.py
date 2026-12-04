"""Open-Meteo Air Quality adapter (M4). Output is always MODELLED (D-003)."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, Mapping, Optional

from app.schemas import MODELLED, RecordValidationError, make_record
from app.schemas.geo import CITY_CENTRES, haversine_km
from app.schemas.timeutil import to_utc_iso

from .base import CollectionResult
from .config import CollectorSettings
from .errors import CollectorError, ProviderInvalidResponse
from .http import HttpFetcher, RateLimiter

log = logging.getLogger("airpulse.collectors.open_meteo")

PROVIDER = "open-meteo"
ENDPOINT = "https://air-quality-api.open-meteo.com/v1/air-quality"
# Open-Meteo variable -> canonical pollutant. Same variables as scripts/validate_sources.py (M2 probe).
VARIABLES = {"pm10": "pm10", "pm2_5": "pm25", "nitrogen_dioxide": "no2",
             "ozone": "o3", "carbon_monoxide": "co", "sulphur_dioxide": "so2"}
CURRENT_PARAMS = ",".join(list(VARIABLES) + ["us_aqi"])
ATTRIBUTION = ("Air quality data by Open-Meteo.com, based on Copernicus Atmosphere Monitoring "
               "Service (CAMS) data; CC BY 4.0. Modelled estimate, not a ground measurement.")
MAX_GRID_OFFSET_KM = 150.0  # CAMS global grid is ~45 km; anything far beyond that is not our location
# Deliberately conservative local limit (the provider's own limits are higher).
DEFAULT_WINDOWS = [(30, 60.0)]


class OpenMeteoCollector:
    def __init__(self, settings: Optional[CollectorSettings] = None, fetcher: Optional[HttpFetcher] = None):
        self.settings = settings or CollectorSettings.from_env()
        self.fetcher = fetcher or HttpFetcher(
            timeout=self.settings.timeout_seconds, max_retries=self.settings.max_retries,
            rate_limiter=RateLimiter(DEFAULT_WINDOWS))

    # -- public ------------------------------------------------------------------
    def collect_city(self, city: str, *, now: Optional[datetime] = None) -> CollectionResult:
        name, lat, lon = self._city(city)
        params = {"latitude": lat, "longitude": lon, "current": CURRENT_PARAMS, "timezone": "UTC"}
        resp = self.fetcher.get_json(ENDPOINT, params=params)
        result = self.parse_response(name, resp.data, request_url=resp.url, now=now)
        result.requests_made = 1
        return result

    def collect_cities(self, cities: Iterable[str], *, now: Optional[datetime] = None) -> CollectionResult:
        """Collect several cities; one city's failure does not abort the others."""
        total = CollectionResult(provider=PROVIDER)
        for city in cities:
            try:
                part = self.collect_city(city, now=now)
            except CollectorError as exc:
                total.errors.append(f"{city}: {type(exc).__name__}: {exc}")
                total.requests_made += 1
                continue
            total.records += part.records
            total.rejected += part.rejected
            total.warnings += [f"{city}: {w}" for w in part.warnings]
            total.requests_made += part.requests_made
        return total

    # -- parsing (pure; also used for saved fixtures) ----------------------------------
    def parse_response(self, city: str, payload: Mapping[str, Any], *, request_url: Optional[str] = None,
                       now: Optional[datetime] = None, retrieved_at: Optional[datetime] = None) -> CollectionResult:
        name, lat, lon = self._city(city)
        result = CollectionResult(provider=PROVIDER)
        if not isinstance(payload, Mapping):
            raise ProviderInvalidResponse("Open-Meteo payload is not an object")
        if payload.get("error"):
            raise ProviderInvalidResponse(f"Open-Meteo reported an error: {str(payload.get('reason'))[:120]}")
        current, units = payload.get("current"), payload.get("current_units")
        if not isinstance(current, Mapping) or not current:
            result.warnings.append("response contained no 'current' data; no records produced")
            return result
        if not isinstance(units, Mapping):
            units = {}
            result.warnings.append("response had no 'current_units'; values cannot be unit-validated")

        grid_lat, grid_lon = payload.get("latitude"), payload.get("longitude")
        if isinstance(grid_lat, (int, float)) and isinstance(grid_lon, (int, float)):
            if haversine_km(lat, lon, grid_lat, grid_lon) > MAX_GRID_OFFSET_KM:
                result.reject(["RESPONSE_LOCATION_MISMATCH"], city=name, grid=[grid_lat, grid_lon])
                return result
        else:
            result.warnings.append("response did not state its grid coordinates")

        offset = payload.get("utc_offset_seconds")
        assume_tz = timezone(timedelta(seconds=offset)) if isinstance(offset, int) else timezone.utc
        retrieved = to_utc_iso(retrieved_at or now or datetime.now(timezone.utc))
        us_aqi = current.get("us_aqi")
        provenance = {
            "retrieved_at_utc": retrieved, "request_url": request_url,
            "requested_latitude": lat, "requested_longitude": lon,
            "grid_latitude": grid_lat, "grid_longitude": grid_lon, "elevation_m": payload.get("elevation"),
            "response_timezone": payload.get("timezone"), "utc_offset_seconds": offset,
            "interval_seconds": current.get("interval"),
            "model_domain": None,  # Open-Meteo selects the CAMS domain; not reported in 'current' responses
            "classification": "MODELLED - not a ground-sensor measurement",
            "country_source": "REQUESTED_CITY_REGISTRY",
            "provider_reported_us_aqi": us_aqi if isinstance(us_aqi, (int, float)) and not isinstance(us_aqi, bool) else None,
        }
        source = {"provider": PROVIDER, "product": "Open-Meteo Air Quality API (CAMS-based)",
                  "endpoint": ENDPOINT, "license": "CC BY 4.0", "attribution": ATTRIBUTION}
        for var, pollutant in VARIABLES.items():
            if var not in current:
                result.warnings.append(f"variable {var} absent from response; no record emitted (not zero)")
                continue
            try:
                result.records.append(make_record(
                    provider=PROVIDER, data_type=MODELLED, city=name, country_code="PK",
                    latitude=lat, longitude=lon, pollutant=pollutant, value=current[var],
                    unit=units.get(var), observed_at=current.get("time"), assume_tz=assume_tz,
                    source=source, provenance=provenance, now=now))
            except RecordValidationError as exc:
                result.reject(exc.codes, city=name, variable=var)
        return result

    @staticmethod
    def _city(city: str):
        entry = CITY_CENTRES.get(str(city).strip().lower())
        if entry is None:
            raise CollectorError(f"{city!r} is not one of the configured Pakistani candidate cities")
        return entry
