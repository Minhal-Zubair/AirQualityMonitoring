import copy
import json
import unittest
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlsplit

import _paths  # noqa: F401
from _fakehttp import FakeOpener, http_error, json_response, load_fixture
from collectors.config import CollectorSettings
from collectors.errors import CollectorError, ProviderHTTPError, ProviderInvalidResponse
from collectors.http import HttpFetcher
from collectors.open_meteo import ENDPOINT, OpenMeteoCollector

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
FIX = load_fixture("synthetic_open_meteo_lahore.json")


def collector(script=()):
    op = FakeOpener(script)
    f = HttpFetcher(opener=op, sleep=lambda s: None, max_retries=1)
    return OpenMeteoCollector(CollectorSettings(), f), op


class OpenMeteoParse(unittest.TestCase):
    def setUp(self):
        self.c, _ = collector()

    def test_fixture_produces_six_modelled_pk_records(self):
        res = self.c.parse_response("Lahore", FIX, now=NOW)
        self.assertEqual(len(res.records), 6)
        self.assertEqual(res.rejected, [])
        self.assertEqual({r.pollutant for r in res.records}, {"pm25", "pm10", "no2", "o3", "co", "so2"})
        for r in res.records:
            self.assertEqual((r.data_type, r.provider, r.country_code, r.city), ("MODELLED", "open-meteo", "PK", "Lahore"))
            self.assertIsNone(r.station_id); self.assertIsNone(r.sensor_id)
            self.assertEqual(r.observed_at_utc, "2026-12-04T10:00:00Z")
            self.assertIn("Open-Meteo", r.source["attribution"]); self.assertIn("CAMS", r.source["attribution"])
            self.assertEqual(r.provenance["grid_latitude"], 31.5)
            self.assertEqual(r.provenance["provider_reported_us_aqi"], 150)
            self.assertEqual(r.unit, "µg/m³")

    def test_null_stays_null(self):
        so2 = [r for r in self.c.parse_response("Lahore", FIX, now=NOW).records if r.pollutant == "so2"][0]
        self.assertIsNone(so2.value); self.assertEqual(so2.quality_status, "MISSING")

    def test_absent_variable_emits_nothing_and_warns(self):
        p = copy.deepcopy(FIX); del p["current"]["ozone"]
        res = self.c.parse_response("Lahore", p, now=NOW)
        self.assertEqual(len(res.records), 5)
        self.assertTrue(any("ozone" in w for w in res.warnings))

    def test_empty_current_gives_empty_result(self):
        for p in ({"latitude": 31.5, "longitude": 74.25}, {"current": {}}):
            res = self.c.parse_response("Lahore", p, now=NOW)
            self.assertTrue(res.empty); self.assertTrue(res.warnings)

    def test_provider_error_payload(self):
        with self.assertRaises(ProviderInvalidResponse):
            self.c.parse_response("Lahore", {"error": True, "reason": "bad request"}, now=NOW)

    def test_grid_far_from_city_rejected(self):
        p = copy.deepcopy(FIX); p["latitude"], p["longitude"] = 5.6, -0.2   # Accra-like grid cell
        res = self.c.parse_response("Lahore", p, now=NOW)
        self.assertTrue(res.empty)
        self.assertEqual(res.rejected[0]["reason"], ["RESPONSE_LOCATION_MISMATCH"])

    def test_missing_units_rejects_values(self):
        p = copy.deepcopy(FIX); del p["current_units"]
        res = self.c.parse_response("Lahore", p, now=NOW)
        self.assertTrue(res.empty)
        self.assertTrue(all("UNIT_INVALID" in r["reason"] for r in res.rejected))
        self.assertTrue(any("current_units" in w for w in res.warnings))

    def test_bad_value_rejected_others_kept(self):
        p = copy.deepcopy(FIX); p["current"]["pm10"] = -5.0; p["current"]["ozone"] = "n/a"
        res = self.c.parse_response("Lahore", p, now=NOW)
        self.assertEqual(len(res.records), 4)
        self.assertEqual({r["context"]["variable"] for r in res.rejected}, {"pm10", "ozone"})

    def test_nonzero_utc_offset_converted(self):
        p = copy.deepcopy(FIX); p["utc_offset_seconds"] = 18000; p["current"]["time"] = "2026-12-04T15:00"
        res = self.c.parse_response("Lahore", p, now=NOW)
        self.assertEqual(res.records[0].observed_at_utc, "2026-12-04T10:00:00Z")

    def test_missing_time_rejected(self):
        p = copy.deepcopy(FIX); del p["current"]["time"]
        res = self.c.parse_response("Lahore", p, now=NOW)
        self.assertTrue(res.empty)
        self.assertTrue(all("TIMESTAMP_INVALID" in r["reason"] for r in res.rejected))

    def test_unconfigured_or_foreign_city_refused(self):
        for city in ("Accra", "Kumasi", ""):
            with self.assertRaises(CollectorError):
                self.c.parse_response(city, FIX, now=NOW)

    def test_records_roundtrip_json(self):
        for r in self.c.parse_response("Lahore", FIX, now=NOW).records:
            json.loads(r.to_json())


class OpenMeteoCollect(unittest.TestCase):
    def test_request_shape_timeout_and_no_credentials(self):
        c, op = collector([json_response(FIX)])
        res = c.collect_city("lahore", now=NOW)
        self.assertEqual((len(res.records), res.requests_made, len(op.calls)), (6, 1, 1))
        call = op.calls[0]
        parts = urlsplit(call["url"]); q = parse_qs(parts.query)
        self.assertEqual(f"{parts.scheme}://{parts.netloc}{parts.path}", ENDPOINT)
        self.assertEqual((q["timezone"], q["latitude"], q["longitude"]), (["UTC"], ["31.5204"], ["74.3587"]))
        self.assertIn("pm2_5", q["current"][0])
        self.assertEqual(call["timeout"], 20.0)
        self.assertNotIn("x-api-key", call["headers"])
        self.assertEqual(res.records[0].provenance["request_url"], call["url"])

    def test_foreign_city_makes_no_http_call(self):
        c, op = collector()
        with self.assertRaises(CollectorError):
            c.collect_city("Accra")
        self.assertEqual(op.calls, [])

    def test_http_failure_surfaces(self):
        c, _ = collector([http_error(400)])
        with self.assertRaises(ProviderHTTPError):
            c.collect_city("Lahore")

    def test_collect_cities_isolates_failures(self):
        c, op = collector([json_response(FIX), http_error(404), json_response(FIX)])
        res = c.collect_cities(["Lahore", "Karachi", "Lahore"], now=NOW)
        self.assertEqual(len(res.records), 12)
        self.assertEqual(len(res.errors), 1); self.assertIn("Karachi", res.errors[0])
        self.assertEqual(res.requests_made, 3)

    def test_never_ground_sensor(self):
        c, _ = collector([json_response(FIX)])
        self.assertTrue(all(r.data_type == "MODELLED" for r in c.collect_city("Lahore", now=NOW).records))


if __name__ == "__main__":
    unittest.main()
