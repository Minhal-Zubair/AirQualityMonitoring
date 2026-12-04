import copy
import json
import unittest
from datetime import datetime, timezone

import _paths  # noqa: F401
from app.schemas import (GROUND_SENSOR, MODELLED, CanonicalRecord, RecordValidationError,
                         make_record, validate_record_dict)
from app.schemas import pollutants, geo
from app.schemas.timeutil import TimestampError, parse_timestamp

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
OM_SRC = {"provider": "open-meteo", "attribution": "Open-Meteo.com / Copernicus CAMS (CC BY 4.0)"}
AQ_SRC = {"provider": "openaq", "data_owner": "Example Owner", "upstream_provider": "Example Provider",
          "attribution": "OpenAQ and the original data provider"}


def modelled(**kw):
    base = dict(provider="open-meteo", data_type=MODELLED, city="Lahore", country_code="PK",
                latitude=31.5204, longitude=74.3587, pollutant="pm2_5", value=10.0, unit="μg/m³",
                observed_at="2026-12-04T10:00", assume_tz=timezone.utc, source=OM_SRC, now=NOW)
    base.update(kw)
    return make_record(**base)


def ground(**kw):
    base = dict(provider="openaq", data_type=GROUND_SENSOR, city="Lahore", country_code="PK",
                latitude=31.55, longitude=74.34, pollutant="pm25", value=42.0, unit="µg/m³",
                observed_at="2026-12-04T11:00:00Z", station_id=1001, sensor_id=2002,
                station_name="Test Station", source=AQ_SRC, now=NOW)
    base.update(kw)
    return make_record(**base)


class ValidRecords(unittest.TestCase):
    def test_modelled_record(self):
        r = modelled()
        self.assertEqual((r.schema_version, r.data_type, r.pollutant, r.unit), (1, "MODELLED", "pm25", "µg/m³"))
        self.assertEqual(r.observed_at_utc, "2026-12-04T10:00:00Z")
        self.assertEqual(r.observed_at_original, "2026-12-04T10:00")
        self.assertIn("TIMESTAMP_TZ_ASSUMED_UTC", r.quality_flags)
        self.assertIsNone(r.station_id)

    def test_ground_record_preserves_provenance(self):
        r = ground(provenance={"retrieved_at_utc": "2026-12-04T11:05:00Z"})
        self.assertEqual((r.station_id, r.sensor_id, r.station_name), ("1001", "2002", "Test Station"))
        self.assertEqual(r.original_unit, "µg/m³")
        self.assertEqual(r.source["data_owner"], "Example Owner")
        self.assertEqual(r.provenance["retrieved_at_utc"], "2026-12-04T11:05:00Z")

    def test_offset_timestamp_converted_to_utc(self):
        r = ground(observed_at="2026-12-04T16:00:00+05:00")
        self.assertEqual(r.observed_at_utc, "2026-12-04T11:00:00Z")
        self.assertEqual(r.observed_at_original, "2026-12-04T16:00:00+05:00")

    def test_missing_value_stays_null_not_zero(self):
        r = modelled(value=None)
        self.assertIsNone(r.value)
        self.assertIsNone(r.original_value)
        self.assertEqual(r.quality_status, "MISSING")
        self.assertIn("MISSING_VALUE", r.quality_flags)
        self.assertIsNone(CanonicalRecord.from_dict(json.loads(r.to_json())).value)

    def test_real_zero_is_kept_as_zero(self):
        r = modelled(value=0.0)
        self.assertEqual(r.value, 0.0)
        self.assertEqual(r.quality_status, "OK")

    def test_pollutant_aliases(self):
        for raw, want in [("PM2.5", "pm25"), ("pm2_5", "pm25"), ("pm10", "pm10"),
                          ("nitrogen_dioxide", "no2"), ("Ozone", "o3"),
                          ("carbon_monoxide", "co"), ("sulphur_dioxide", "so2")]:
            self.assertEqual(pollutants.normalize_pollutant(raw), want, raw)

    def test_unit_conversion_exact_only(self):
        r = ground(pollutant="o3", value=0.05, unit="ppm")
        self.assertEqual((r.value, r.unit, r.original_value, r.original_unit), (50.0, "ppb", 0.05, "ppm"))
        self.assertIn("UNIT_CONVERTED", r.quality_flags)
        r = ground(pollutant="co", value=1.2, unit="mg/m3")
        self.assertEqual((r.value, r.unit), (1200.0, "µg/m³"))
        r = ground(pollutant="no2", value=20.0, unit="ppb")  # ppb is never converted to ug/m3
        self.assertEqual((r.value, r.unit), (20.0, "ppb"))

    def test_unit_spelling_variants(self):
        for u in ("ug/m3", "µg/m³", "μg/m³", "UG/M3", "ug/m^3"):
            self.assertEqual(modelled(unit=u).unit, "µg/m³", u)

    def test_implausible_high_value_flagged_not_dropped(self):
        r = modelled(value=5000.0)
        self.assertEqual(r.value, 5000.0)
        self.assertEqual(r.quality_status, "SUSPECT")
        self.assertIn("VALUE_ABOVE_PLAUSIBLE_MAX", r.quality_flags)

    def test_city_outside_registry_flagged(self):
        r = ground(city="Sialkot", latitude=32.4945, longitude=74.5229)
        self.assertIn("CITY_NOT_IN_REGISTRY", r.quality_flags)


class RecordIds(unittest.TestCase):
    def test_id_is_deterministic_and_value_independent(self):
        a, b = ground(value=10.0), ground(value=99.0)
        self.assertEqual(a.record_id, b.record_id)
        self.assertTrue(a.record_id.startswith("ap1-"))

    def test_id_changes_with_identity_fields(self):
        base = ground().record_id
        self.assertNotEqual(base, ground(sensor_id=2003).record_id)
        self.assertNotEqual(base, ground(station_id=1002).record_id)
        self.assertNotEqual(base, ground(pollutant="pm10").record_id)
        self.assertNotEqual(base, ground(observed_at="2026-12-04T10:00:00Z").record_id)
        self.assertNotEqual(modelled().record_id, modelled(city="Karachi", latitude=24.8607,
                                                           longitude=67.0011).record_id)

    def test_same_clock_instant_in_other_offset_same_id(self):
        self.assertEqual(ground(observed_at="2026-12-04T11:00:00Z").record_id,
                         ground(observed_at="2026-12-04T16:00:00+05:00").record_id)


class RoundTrip(unittest.TestCase):
    def test_roundtrip_validates(self):
        for r in (modelled(), modelled(value=None), ground(), ground(pollutant="o3", value=0.05, unit="ppm")):
            self.assertEqual(validate_record_dict(r.to_dict()), [], r.pollutant)
            self.assertEqual(CanonicalRecord.from_dict(r.to_dict()), r)

    def test_tampered_records_detected(self):
        d = ground().to_dict()
        for field, bad in [("record_id", "ap1-deadbeef"), ("value", 0.0), ("unit", "ppb"),
                           ("country_code", "GH"), ("data_type", "MODELLED"), ("schema_version", 2)]:
            t = copy.deepcopy(d); t[field] = bad
            self.assertTrue(validate_record_dict(t), field)
        t = copy.deepcopy(d); t["surprise"] = 1
        self.assertIn("FIELD_UNEXPECTED", [i.code for i in validate_record_dict(t)])
        t = copy.deepcopy(d); del t["sensor_id"]
        self.assertIn("FIELD_MISSING", [i.code for i in validate_record_dict(t)])
        self.assertTrue(validate_record_dict("nope"))


class InvalidRecords(unittest.TestCase):
    def assertRejected(self, code, fn, **kw):
        with self.assertRaises(RecordValidationError) as cm:
            fn(**kw)
        self.assertIn(code, cm.exception.codes)

    def test_negative_value(self): self.assertRejected("VALUE_NEGATIVE", modelled, value=-1.0)
    def test_nan_value(self): self.assertRejected("VALUE_NOT_NUMERIC", modelled, value=float("nan"))
    def test_inf_value(self): self.assertRejected("VALUE_NOT_NUMERIC", modelled, value=float("inf"))
    def test_string_value(self): self.assertRejected("VALUE_NOT_NUMERIC", modelled, value="12.3")
    def test_bool_value(self): self.assertRejected("VALUE_NOT_NUMERIC", modelled, value=True)
    def test_unknown_pollutant(self): self.assertRejected("POLLUTANT_UNKNOWN", modelled, pollutant="pm1")
    def test_unknown_unit(self): self.assertRejected("UNIT_INVALID", modelled, unit="furlongs")
    def test_missing_unit(self): self.assertRejected("UNIT_INVALID", modelled, unit=None)
    def test_particulate_in_ppb(self): self.assertRejected("UNIT_INVALID", ground, unit="ppb")
    def test_naive_timestamp_without_assumption(self):
        self.assertRejected("TIMESTAMP_INVALID", modelled, assume_tz=None)
    def test_garbage_timestamp(self): self.assertRejected("TIMESTAMP_INVALID", modelled, observed_at="yesterday")
    def test_epoch_timestamp(self): self.assertRejected("TIMESTAMP_INVALID", modelled, observed_at=1764842400)
    def test_date_only_timestamp(self): self.assertRejected("TIMESTAMP_INVALID", modelled, observed_at="2026-12-04")
    def test_future_ground_timestamp(self):
        self.assertRejected("TIMESTAMP_IN_FUTURE", ground, observed_at="2026-12-04T13:00:00Z")
    def test_ancient_timestamp(self): self.assertRejected("TIMESTAMP_IMPLAUSIBLE", ground, observed_at="1970-01-01T00:00:00Z")

    # --- country / location ---------------------------------------------------------
    def test_ghana_country_code_rejected(self):
        self.assertRejected("COUNTRY_NOT_PAKISTAN", ground, country_code="GH")

    def test_ghana_country_name_rejected(self):
        self.assertRejected("COUNTRY_NOT_PAKISTAN", ground, country_code="Ghana")

    def test_ghana_coordinates_rejected_even_if_labelled_pk(self):
        # Accra-like coordinates with a "PK" label and a Pakistani city name
        self.assertRejected("COORDINATES_OUTSIDE_PAKISTAN", ground, latitude=5.6037, longitude=-0.1870)

    def test_ghana_record_fully_rejected_with_both_reasons(self):
        with self.assertRaises(RecordValidationError) as cm:
            ground(city="Accra", country_code="GH", latitude=5.6037, longitude=-0.1870)
        self.assertTrue({"COUNTRY_NOT_PAKISTAN", "COORDINATES_OUTSIDE_PAKISTAN"} <= set(cm.exception.codes))

    def test_missing_country_for_ground_rejected(self):
        self.assertRejected("COUNTRY_MISSING", ground, country_code=None)

    def test_other_country_rejected(self):
        self.assertRejected("COUNTRY_NOT_PAKISTAN", ground, country_code="IN")

    def test_coordinates_missing_or_invalid(self):
        self.assertRejected("COORDINATES_INVALID", ground, latitude=None)
        self.assertRejected("COORDINATES_INVALID", ground, longitude=999)

    def test_city_far_from_coordinates_rejected(self):
        self.assertRejected("CITY_LOCATION_MISMATCH", ground, city="Lahore", latitude=24.86, longitude=67.0)

    # --- classification -------------------------------------------------------------
    def test_open_meteo_cannot_be_ground(self):
        self.assertRejected("DATA_TYPE_PROVIDER_MISMATCH", modelled, data_type=GROUND_SENSOR,
                            station_id="1", sensor_id="2", source={**OM_SRC, "data_owner": "x"})

    def test_openaq_cannot_be_modelled(self):
        self.assertRejected("DATA_TYPE_PROVIDER_MISMATCH", ground, data_type=MODELLED)

    def test_unknown_provider(self):
        self.assertRejected("PROVIDER_UNKNOWN", ground, provider="mystery", source={**AQ_SRC, "provider": "mystery"})

    def test_modelled_with_station_id_rejected(self):
        self.assertRejected("MODELLED_WITH_STATION", modelled, station_id="123")

    def test_ground_missing_station_sensor_source(self):
        self.assertRejected("STATION_ID_MISSING", ground, station_id=None)
        self.assertRejected("SENSOR_ID_MISSING", ground, sensor_id=" ")
        self.assertRejected("SOURCE_METADATA_MISSING", ground,
                            source={"provider": "openaq", "attribution": "x"})

    def test_attribution_and_source_provider_required(self):
        self.assertRejected("ATTRIBUTION_MISSING", modelled, source={"provider": "open-meteo"})
        self.assertRejected("SOURCE_PROVIDER_MISMATCH", modelled, source={**OM_SRC, "provider": "openaq"})

    def test_credentials_in_metadata_rejected(self):
        self.assertRejected("SECRET_IN_METADATA", modelled, provenance={"api_key": "abc"})
        self.assertRejected("SECRET_IN_METADATA", modelled,
                            provenance={"url": "https://x.example/v1?apikey=abc&a=1"})
        self.assertRejected("NOT_JSON_SERIALISABLE", modelled, provenance={"x": object()})

    def test_all_problems_reported_together(self):
        with self.assertRaises(RecordValidationError) as cm:
            modelled(value=-1, unit="bad", observed_at="nonsense", country_code="GH")
        self.assertGreaterEqual(len(cm.exception.issues), 3)


class Helpers(unittest.TestCase):
    def test_parse_timestamp(self):
        dt, assumed = parse_timestamp("2026-12-04T10:00:00Z")
        self.assertEqual((dt.isoformat(), assumed), ("2026-12-04T10:00:00+00:00", False))
        with self.assertRaises(TimestampError):
            parse_timestamp("2026-12-04T10:00")
        with self.assertRaises(TimestampError):
            parse_timestamp("")

    def test_geo_registry(self):
        for key, (name, lat, lon) in geo.CITY_CENTRES.items():
            _, issues, in_reg = geo.verify_location("PK", lat, lon, name)
            self.assertEqual((issues, in_reg), ([], True), name)


if __name__ == "__main__":
    unittest.main()
