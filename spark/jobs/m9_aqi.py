"""AirPulse M9: conservative US EPA AQI calculation.

Provider AQI is kept separate from internally calculated AQI.
Concentrations must use the units specified by the EPA breakpoints.
"""

import math
from decimal import Decimal, ROUND_DOWN


# (concentration low, concentration high, AQI low, AQI high)
BREAKPOINTS = {
    "pm25": [
        (0.0, 9.0, 0, 50),
        (9.1, 35.4, 51, 100),
        (35.5, 55.4, 101, 150),
        (55.5, 125.4, 151, 200),
        (125.5, 225.4, 201, 300),
        (225.5, 325.4, 301, 500),
    ],
    "pm10": [
        (0, 54, 0, 50),
        (55, 154, 51, 100),
        (155, 254, 101, 150),
        (255, 354, 151, 200),
        (355, 424, 201, 300),
        (425, 604, 301, 500),
    ],
    "co": [
        (0.0, 4.4, 0, 50),
        (4.5, 9.4, 51, 100),
        (9.5, 12.4, 101, 150),
        (12.5, 15.4, 151, 200),
        (15.5, 30.4, 201, 300),
        (30.5, 50.4, 301, 500),
    ],
    "o3": [
        (0.000, 0.054, 0, 50),
        (0.055, 0.070, 51, 100),
        (0.071, 0.085, 101, 150),
        (0.086, 0.105, 151, 200),
        (0.106, 0.200, 201, 300),
    ],
    "o3_1h": [
        (0.125, 0.164, 101, 150),
        (0.165, 0.204, 151, 200),
        (0.205, 0.404, 201, 300),
        (0.405, 0.604, 301, 500),
    ],
    "no2": [
        (0, 53, 0, 50),
        (54, 100, 51, 100),
        (101, 360, 101, 150),
        (361, 649, 151, 200),
        (650, 1249, 201, 300),
        (1250, 2049, 301, 500),
    ],
    "so2": [
        (0, 35, 0, 50),
        (36, 75, 51, 100),
        (76, 185, 101, 150),
        (186, 304, 151, 200),
        (305, 604, 201, 300),
        (605, 1004, 301, 500),
    ],
}

REQUIRED_AVERAGING_PERIOD = {
    "pm25": "24-hour",
    "pm10": "24-hour",
    "co": "8-hour",
    "o3": "8-hour",
    "no2": "1-hour",
    "so2": "1-hour",
}

REQUIRED_UNIT = {
    "pm25": "µg/m³",
    "pm10": "µg/m³",
    "co": "ppm",
    "o3": "ppm",
    "no2": "ppb",
    "so2": "ppb",
}

TRUNCATION_PLACES = {
    "pm25": 1,
    "pm10": 0,
    "co": 1,
    "o3": 3,
    "no2": 0,
    "so2": 0,
}


def truncate_concentration(value, decimal_places):
    """Truncate positive concentration; do not round it."""
    quantum = Decimal("1").scaleb(-decimal_places)
    return Decimal(str(value)).quantize(
        quantum, rounding=ROUND_DOWN
    )


def _interpolate(value, table):
    for c_low, c_high, i_low, i_high in table:
        if c_low <= value <= c_high:
            index = (
                (i_high - i_low) / (c_high - c_low)
            ) * (value - c_low) + i_low
            return math.floor(index + 0.5)

    return None


def calculate_sub_index(
    pollutant,
    concentration,
    averaging_period,
    unit=None,
    allow_1_hour_ozone=False,
):
    """Return a US EPA sub-index only for eligible input data."""

    pollutant = str(pollutant).lower()

    if pollutant not in BREAKPOINTS:
        return None

    if concentration is None or isinstance(concentration, bool):
        return None

    try:
        value = float(concentration)
    except (TypeError, ValueError):
        return None

    if not math.isfinite(value) or value < 0:
        return None

    if unit != REQUIRED_UNIT[pollutant]:
        return None

    if averaging_period != REQUIRED_AVERAGING_PERIOD[pollutant]:
        return None
    table = BREAKPOINTS[pollutant]

    value = float(
        truncate_concentration(
            value, TRUNCATION_PLACES[pollutant]
        )
    )

    result = _interpolate(value, table)


    return result


def calculate_overall_aqi(pollutant_averages):
    """Return the highest eligible pollutant sub-index.

    Each entry requires value, averaging_period and unit.
    One-hour ozone additionally requires allow_1_hour_ozone=True.
    """

    sub_indices = []

    for pollutant, data in pollutant_averages.items():
        if not isinstance(data, dict):
            continue

        index = calculate_sub_index(
            pollutant,
            data.get("value"),
            data.get("averaging_period"),
            unit=data.get("unit"),
            allow_1_hour_ozone=data.get(
                "allow_1_hour_ozone", False
            ),
        )

        if index is not None:
            sub_indices.append(index)

    return max(sub_indices) if sub_indices else None


def aqi_unavailable_reason(
    pollutant, averaging_period=None, unit=None
):
    """Explain why a requested AQI calculation is unavailable."""

    pollutant = str(pollutant).lower()

    if pollutant not in REQUIRED_AVERAGING_PERIOD:
        return "UNSUPPORTED_POLLUTANT"

    if unit != REQUIRED_UNIT[pollutant]:
        return f"REQUIRES_UNIT_{REQUIRED_UNIT[pollutant]}"

    if averaging_period != REQUIRED_AVERAGING_PERIOD[pollutant]:
        return (
            "REQUIRES_"
            + REQUIRED_AVERAGING_PERIOD[pollutant].upper().replace("-", "_")
            + "_AVERAGE"
        )

    return "VALID_CONCENTRATION_REQUIRED"
