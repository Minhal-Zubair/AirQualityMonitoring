# M2 — Source Validation Report

Project: AirPulse Pakistan
Validation date: 2026-12-04
Scope: Open-Meteo Air Quality API and OpenAQ API v3
Cities tested: Lahore, Karachi, Islamabad, Faisalabad, Multan, Peshawar

## 1. Open-Meteo validation

All six city requests returned HTTP 200.
Six JSON fixtures were saved under data/samples/.
All fixtures are classified as MODELLED.

The tested request used the `current` parameter, not `hourly`.
Therefore, these fixtures contain current snapshots, not hourly time-series arrays.

Saved snapshot timestamp:
2026-12-04T09:00 UTC (14:00 Pakistan time)

Retrieval timestamps are recorded separately in each fixture under
`retrieved_at_utc`.

| City | PM2.5 µg/m³ | PM10 µg/m³ | US AQI |
|---|---:|---:|---:|
| Lahore | 103.6 | 104.5 | 259 |
| Karachi | 82.7 | 84.3 | 171 |
| Faisalabad | 102.2 | 102.7 | 333 |
| Islamabad | 63.8 | 68.7 | 179 |
| Multan | 109.4 | 111.5 | 228 |
| Peshawar | 32.2 | 37.1 | 163 |

Other returned variables:
nitrogen_dioxide, ozone, carbon_monoxide, sulphur_dioxide.

Units for pollutant concentrations: µg/m³.
US AQI unit: USAQI.

Important limitations:
- Open-Meteo values are modelled/grid-based, not ground-sensor observations.
- Returned grid coordinates may differ from requested city coordinates.
- US AQI must not be labelled as Pakistan AQI.
- These are saved test snapshots, not current live values.
- Do not describe these current snapshots as historical hourly series.

Attribution/licensing:
- Free API is for non-commercial use.
- Data is licensed under CC BY 4.0; provide attribution and a link to the licence.
- Published free limits: 10,000 calls/day, 5,000/hour, 600/minute.
- Recheck the provider's terms before commercial deployment.

Official references:
- https://open-meteo.com/en/terms
- https://open-meteo.com/en/pricing
- https://creativecommons.org/licenses/by/4.0/

## 2. OpenAQ location and sensor discovery

The corrected location query used geographic coordinates, a 25 km radius,
and country code PK.

| City | Locations returned in tested response |
|---|---:|
| Lahore | 100 |
| Karachi | 55 |
| Faisalabad | 58 |
| Islamabad | 41 |
| Multan | 28 |
| Peshawar | 24 |
| Total | 306 |

Lahore reached the request limit of 100 records. These are returned
records, not confirmed complete city-wide counts.

PM2.5 sensor metadata was identified in the returned records.
The six selected candidate sensors were:

| City | Location ID | Sensor ID |
|---|---:|---:|
| Lahore | 4515157 | 13137726 |
| Karachi | 4791924 | 13368464 |
| Faisalabad | 4837116 | 14152945 |
| Islamabad | 4556719 | 13183766 |
| Multan | 4758328 | 14182582 |
| Peshawar | 4600078 | 13219419 |

All six selected sensor metadata records identified parameter `pm25`
and unit `µg/m³`.

## 3. OpenAQ latest observations

The selected sensor latest endpoint returned:

| City | PM2.5 µg/m³ | Local timestamp |
|---|---:|---|
| Lahore | 293.4 | 2026-12-04 15:00 +05:00 |
| Karachi | 113.3 | 2026-12-04 15:00 +05:00 |
| Faisalabad | 49.1 | 2026-11-06 17:00 +05:00 |
| Islamabad | 109.9 | 2026-12-04 15:00 +05:00 |
| Multan | 119.9 | 2026-12-04 15:00 +05:00 |
| Peshawar | 353.9 | 2026-12-04 15:00 +05:00 |

These are PM2.5 concentrations, not AQI values.

The selected Faisalabad sensor's latest observation was stale
relative to the other five sensors.

## 4. OpenAQ historical measurement test

Test window:
2026-11-27T00:00:00Z through 2026-12-05T00:00:00Z.

Historical timestamp fields are nested under:
`period.datetimeFrom.utc` and `period.datetimeTo.utc`.

| City | Records fetched | Gaps > 1 hour |
|---|---:|---:|
| Lahore | 176 | 2 |
| Karachi | 178 | 0 |
| Faisalabad | 0 | Not applicable |
| Islamabad | 176 | 2 |
| Multan | 173 | 1 |
| Peshawar | 153 | 18 |
| Total | 856 | — |

The query used a maximum of three pages with 100 records per page.
These counts are not a complete historical archive or proof of full
hourly coverage.

Gap count means the number of intervals between consecutive returned
records that exceed one hour. It is not the exact number of missing hours.

The selected Faisalabad sensor returned zero historical records in this
test window. This does not prove that all Faisalabad monitoring sources
are unavailable; another sensor/location must be investigated.

Peshawar's selected sensor showed more timestamp gaps and should be
treated with additional freshness and continuity checks.

## 5. Data handling decisions

1. Preserve provider, location, sensor, parameter, unit, source timestamp,
   retrieval timestamp, coordinates and data classification.
2. Store timestamps in UTC; convert to Asia/Karachi only for display.
3. Keep MODELLED and GROUND_SENSOR records distinguishable.
4. Never silently replace missing ground observations with modelled values.
5. Treat stale observations as stale; display their timestamp and warning.
6. PM2.5 concentration is not AQI.
7. Do not label Open-Meteo US AQI as Pakistan AQI.
8. Preserve null values; do not invent readings or fill gaps with fabricated data.
9. Retain original source attribution and check the applicable underlying
   data licence before redistribution.
10. Do not expose the OpenAQ API key in source code, logs, fixtures or Git.

## 6. Provider terms and limits

OpenAQ:
- Free API rate limit documented as 60 requests/minute and 2,000/hour.
- OpenAQ attribution is required.
- Original data-provider attribution/licence may also apply.
- Use registered API access and avoid unnecessary continuous polling.

Open-Meteo:
- Free API is limited to non-commercial use.
- Data is CC BY 4.0 and requires attribution.
- Published limits: 10,000 requests/day, 5,000/hour and 600/minute.

Terms and limits can change; recheck before public or commercial deployment.

Official references:
- https://docs.openaq.org/using-the-api/rate-limits
- https://docs.openaq.org/about/terms
- https://docs.openaq.org/resources/licenses
- https://open-meteo.com/en/terms

## 7. M2 conclusion

API connectivity and initial source discovery tests passed for both providers.
Open-Meteo returned six modelled current snapshots.
OpenAQ returned six PM2.5 sensor metadata records and five recent latest
observations; the selected Faisalabad sensor was stale and returned no
records in the tested historical window.

M2 is ready for documentation review and handoff to the next module.
This validation does not establish complete city-wide sensor coverage,
regulatory-grade accuracy, or uninterrupted provider availability.
