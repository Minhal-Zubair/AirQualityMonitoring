"""Pollutant-name and unit normalisation (M3).

Only exact, assumption-free unit conversions are performed. Converting between
mass concentration (ug/m3) and volume mixing ratio (ppb) depends on temperature
and pressure, so it is deliberately NOT done: such values keep their own unit.
"""
from __future__ import annotations

import math
import re
from typing import Optional, Tuple

POLLUTANTS = ("pm25", "pm10", "no2", "o3", "co", "so2")
PARTICULATES = ("pm25", "pm10")

UG_M3 = "µg/m³"
PPB = "ppb"

_NAME_ALIASES = {
    "pm25": "pm25", "pm2.5": "pm25", "pm2_5": "pm25", "pm10": "pm10",
    "no2": "no2", "nitrogendioxide": "no2", "nitrogen_dioxide": "no2",
    "o3": "o3", "ozone": "o3",
    "co": "co", "carbonmonoxide": "co", "carbon_monoxide": "co",
    "so2": "so2", "sulphurdioxide": "so2", "sulphur_dioxide": "so2",
    "sulfurdioxide": "so2", "sulfur_dioxide": "so2",
}

# normalised unit text -> (canonical unit, exact multiplier)
_UNIT_TABLE = {
    "ug/m3": (UG_M3, 1.0),
    "mg/m3": (UG_M3, 1000.0),
    "ng/m3": (UG_M3, 0.001),
    "ppb": (PPB, 1.0),
    "ppm": (PPB, 1000.0),
}

# Heuristic upper bounds for "physically plausible" values. Above these a value
# is kept but flagged SUSPECT; it is not silently dropped or clipped.
MAX_PLAUSIBLE = {
    ("pm25", UG_M3): 1500.0, ("pm10", UG_M3): 3000.0,
    ("no2", UG_M3): 2000.0, ("o3", UG_M3): 1000.0,
    ("co", UG_M3): 100_000.0, ("so2", UG_M3): 3000.0,
    ("no2", PPB): 1000.0, ("o3", PPB): 500.0,
    ("co", PPB): 100_000.0, ("so2", PPB): 1000.0,
}


def normalize_pollutant(raw) -> Optional[str]:
    """Return the canonical pollutant key, or ``None`` if unrecognised."""
    if not isinstance(raw, str):
        return None
    key = re.sub(r"[\s\-]", "", raw.strip().lower())
    return _NAME_ALIASES.get(key) or _NAME_ALIASES.get(key.replace("_", ""))


def normalize_unit_text(raw) -> Optional[str]:
    if not isinstance(raw, str):
        return None
    text = raw.strip().lower().replace("µ", "u").replace("μ", "u")
    text = text.replace("³", "3").replace("^3", "3").replace(" ", "")
    return text or None


def convert_to_canonical(pollutant: str, value: Optional[float], raw_unit) -> Tuple[Optional[float], Optional[str], bool]:
    """Return ``(value, canonical_unit, was_converted)``.

    ``canonical_unit`` is ``None`` when the unit is unknown or invalid for the
    pollutant (particulates are mass concentrations only). ``None`` values are
    preserved as ``None``.
    """
    text = normalize_unit_text(raw_unit)
    entry = _UNIT_TABLE.get(text) if text else None
    if entry is None:
        return value, None, False
    unit, factor = entry
    if pollutant in PARTICULATES and unit != UG_M3:
        return value, None, False
    if value is None:
        return None, unit, factor != 1.0
    converted = round(value * factor, 9) if factor != 1.0 else value
    return converted, unit, factor != 1.0


def is_finite_number(value) -> bool:
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))
