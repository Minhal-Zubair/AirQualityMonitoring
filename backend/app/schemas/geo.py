"""Country / location verification (M3). Pakistan only."""
from __future__ import annotations

import math
from typing import List, Optional, Tuple

# Coarse bounding box around Pakistan: (lat_min, lon_min, lat_max, lon_max).
# It is a sanity gate, not a border: it also contains slivers of neighbouring
# countries, so a provider-supplied country code is still required for ground
# records.
PK_BBOX = (23.5, 60.8, 37.2, 77.9)

# Candidate cities (D-004). Same coordinates used by scripts/validate_sources.py.
CITY_CENTRES = {
    "lahore": ("Lahore", 31.5204, 74.3587),
    "karachi": ("Karachi", 24.8607, 67.0011),
    "islamabad": ("Islamabad", 33.6844, 73.0479),
    "faisalabad": ("Faisalabad", 31.4504, 73.1350),
    "multan": ("Multan", 30.1575, 71.5249),
    "peshawar": ("Peshawar", 34.0151, 71.5249),
}
CITY_MAX_DISTANCE_KM = 60.0

_COUNTRY_NAMES = {"pakistan": "PK", "ghana": "GH"}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi, dlmb = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def in_pakistan_bbox(lat: float, lon: float) -> bool:
    return PK_BBOX[0] <= lat <= PK_BBOX[2] and PK_BBOX[1] <= lon <= PK_BBOX[3]


def normalize_country(raw) -> Optional[str]:
    """Map a provider country value to an upper-case code, or None if absent."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    text = raw.strip()
    return _COUNTRY_NAMES.get(text.lower(), text.upper())


def canonical_city(raw) -> Optional[str]:
    if not isinstance(raw, str) or not raw.strip():
        return None
    entry = CITY_CENTRES.get(raw.strip().lower())
    return entry[0] if entry else raw.strip()


def verify_location(country_raw, lat, lon, city) -> Tuple[Optional[str], List[Tuple[str, str]], bool]:
    """Verify country and coordinates.

    Returns ``(country_code, issues, city_in_registry)``. ``issues`` is a list
    of ``(code, message)``. A record is Pakistani only if the country (when
    given) is PK *and* the coordinates fall in the Pakistan box *and* (for the
    six candidate cities) the coordinates are near that city.
    """
    issues: List[Tuple[str, str]] = []
    country = normalize_country(country_raw)
    if country is None:
        issues.append(("COUNTRY_MISSING", "country code is required for location verification"))
    elif country != "PK":
        issues.append(("COUNTRY_NOT_PAKISTAN", f"country {country!r} is not PK; record rejected"))

    coords_ok = (isinstance(lat, (int, float)) and isinstance(lon, (int, float))
                 and not isinstance(lat, bool) and not isinstance(lon, bool)
                 and math.isfinite(lat) and math.isfinite(lon)
                 and -90 <= lat <= 90 and -180 <= lon <= 180)
    if not coords_ok:
        issues.append(("COORDINATES_INVALID", "latitude/longitude missing or out of range"))
        return country, issues, False
    if not in_pakistan_bbox(lat, lon):
        issues.append(("COORDINATES_OUTSIDE_PAKISTAN",
                       f"coordinates ({lat}, {lon}) are outside Pakistan"))
        return country, issues, False

    entry = CITY_CENTRES.get(city.strip().lower()) if isinstance(city, str) else None
    if entry is not None:
        dist = haversine_km(lat, lon, entry[1], entry[2])
        if dist > CITY_MAX_DISTANCE_KM:
            issues.append(("CITY_LOCATION_MISMATCH",
                           f"coordinates are {dist:.0f} km from {entry[0]} "
                           f"(limit {CITY_MAX_DISTANCE_KM:.0f} km)"))
    return country, issues, entry is not None
