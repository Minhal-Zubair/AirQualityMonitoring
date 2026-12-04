import copy
import json
import unittest
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlsplit

import _paths  # noqa: F401
from _fakehttp import FakeOpener, http_error, json_response, load_fixture
from collectors.config import CollectorSettings
from collectors.errors import (CollectorError, MissingApiKeyError, ProviderHTTPError,
                               ProviderInvalidResponse)
from collectors.http import HttpFetcher
from collectors.openaq import OpenAQCollector, BASE_URL

KEY = "TEST-KEY-NOT-REAL-123456"
NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
LOCS = load_fixture("synthetic_openaq_locations_lahore.json")
LATEST = load_fixture("synthetic_openaq_latest_9000001.json")
GOOD_LOC = LOCS["results"][0]


def make(script=(), **kw):
    op = FakeOpener(script)
    settings = CollectorSettings(openaq_api_key=KEY)
    f = HttpFetcher(opener=op, sleep=lambda s: None, max_retries=0, secrets=[KEY])
    return OpenAQCollector(settings, f, **kw), op


def only_good_locations():
    d = copy.deepcopy(LOCS); d["results"] = [d["results"][0], d["results"][7]]
    return d


def latest_for(loc_id, sensor_ids):
    c = next(l["coordinates"] for l in LOCS["results"] if l["id"] == loc_id)
    return {"results": [{"datetime": {"utc": "2026-12-04T09:00:00Z", "local": "2026-12-04T14:00:00+05:00"},
                         "value": 12.0, "sensorsId": s, "locationsId": loc_id,
                         "coordinates": dict(c)} for s in sensor_ids]}


class KeyHandling(unittest.TestCase):
    def test_missing_key_fails_before_any_http(self):
        op = FakeOpener([])
        with self.assertRaises(MissingApiKeyError):
            OpenAQCollector(CollectorSettings(openaq_api_key=None), HttpFetcher(opener=op))
        self.assertEqual(op.calls, [])

    def test_key_from_environment(self):
        s = CollectorSettings.from_env({"OPENAQ_API_KEY": KEY})
        c = OpenAQCollector(s, HttpFetcher(opener=FakeOpener([])))
        self.assertNotIn(KEY, repr(c)); self.assertNotIn(KEY, repr(s))

    def test_key_sent_only_as_header_and_never_leaks(self):
        c, op = make([json_response(LOCS), json_response(LATEST), json_response(latest_for(9000008, [90000081]))])
        with self.assertLogs("airpulse.collectors", level="DEBUG") as logs:
            res = c.collect_city("Lahore", now=NOW)
        for call in op.calls:
            self.assertEqual(call["headers"]["x-api-key"], KEY)
            self.assertNotIn(KEY, call["url"])
        blob = "\n".join(logs.output) + json.dumps([r.to_dict() for r in res.records]) + json.dumps(res.rejected)
        self.assertNotIn(KEY, blob)


class LocationVerification(unittest.TestCase):
    def setUp(self):
        self.c, _ = make()

    def verify(self, loc, city="Lahore"):
        return self.c.verify_location_payload(loc, city)

    def test_good_location_accepted(self):
        ok, codes, info = self.verify(GOOD_LOC)
        self.assertEqual((ok, codes), (True, [])); self.assertLess(info["distance_km"], 15)

    def test_ghana_location_rejected(self):
        ok, codes, _ = self.verify(LOCS["results"][1])
        self.assertFalse(ok)
        self.assertIn("COUNTRY_NOT_PAKISTAN", codes); self.assertIn("COORDINATES_OUTSIDE_PAKISTAN", codes)

    def test_pk_label_with_ghana_coordinates_rejected(self):
        ok, codes, _ = self.verify(LOCS["results"][2])
        self.assertFalse(ok); self.assertIn("COORDINATES_OUTSIDE_PAKISTAN", codes)

    def test_mobile_no_sensors_no_source_far_rejected(self):
        self.assertIn("MOBILE_LOCATION_UNVERIFIABLE", self.verify(LOCS["results"][3])[1])
        self.assertIn("NO_SENSOR_METADATA", self.verify(LOCS["results"][4])[1])
        self.assertIn("SOURCE_METADATA_MISSING", self.verify(LOCS["results"][5])[1])
        self.assertIn("CITY_LOCATION_MISMATCH", self.verify(LOCS["results"][6])[1])

    def test_missing_country_or_id_or_non_object(self):
        d = copy.deepcopy(GOOD_LOC); del d["country"]
        self.assertIn("COUNTRY_MISSING", self.verify(d)[1])
        d = copy.deepcopy(GOOD_LOC); del d["id"]
        self.assertIn("LOCATION_ID_MISSING", self.verify(d)[1])
        self.assertEqual(self.verify("junk")[1], ["LOCATION_NOT_OBJECT"])


class CollectCity(unittest.TestCase):
    def test_full_flow_with_fixtures(self):
        c, op = make([json_response(LOCS), json_response(LATEST), json_response(latest_for(9000008, [90000081]))])
        res = c.collect_city("Lahore", now=NOW)
        # 1 discovery + latest only for the two *verified* locations; Ghana etc. never queried
        urls = [call["url"] for call in op.calls]
        self.assertEqual(res.requests_made, 3)
        self.assertIn("/locations?", urls[0]); q = parse_qs(urlsplit(urls[0]).query)
        self.assertEqual((q["iso"], q["radius"]), (["PK"], ["25000"]))
        self.assertEqual([u.split("?")[0] for u in urls[1:]],
                         [f"{BASE_URL}/locations/9000001/latest", f"{BASE_URL}/locations/9000008/latest"])
        # rejections recorded with reasons
        rejected_ids = {r["context"]["location_id"] for r in res.rejected if "location_id" in r["context"]}
        self.assertTrue({9000002, 9000003, 9000004, 9000005, 9000006, 9000007} <= rejected_ids)
        by = {(r.station_id, r.pollutant): r for r in res.records}
        # location 9000001: pm25, pm10 (null), o3 (ppm->ppb); temperature skipped; unknown sensor rejected
        self.assertEqual(set(k for k in by if k[0] == "9000001"), {("9000001", "pm25"), ("9000001", "pm10"), ("9000001", "o3")})
        pm25 = by[("9000001", "pm25")]
        self.assertEqual((pm25.data_type, pm25.value, pm25.unit, pm25.sensor_id, pm25.country_code),
                         ("GROUND_SENSOR", 55.0, "µg/m³", "90000011", "PK"))
        self.assertEqual(pm25.observed_at_utc, "2026-12-04T09:00:00Z")
        self.assertEqual(pm25.provenance["observed_at_local"], "2026-12-04T14:00:00+05:00")
        self.assertEqual((pm25.source["data_owner"], pm25.source["upstream_provider"], pm25.source["sensor_grade"]),
                         ("Fictional Owner Org", "Fictional Provider", "REFERENCE_MONITOR"))
        self.assertIn("OpenAQ", pm25.source["attribution"]); self.assertTrue(pm25.source["licenses"])
        self.assertIsNone(by[("9000001", "pm10")].value)
        o3 = by[("9000001", "o3")]
        self.assertEqual((o3.value, o3.unit, o3.original_value, o3.original_unit), (30.0, "ppb", 0.03, "ppm"))
        self.assertTrue(any(r["reason"] == ["UNKNOWN_SENSOR"] for r in res.rejected))
        self.assertTrue(any("temperature" in w for w in res.warnings))
        self.assertEqual(by[("9000008", "pm25")].source["sensor_grade"], "LOW_COST_SENSOR")
        self.assertTrue(all(r.data_type == "GROUND_SENSOR" and r.country_code == "PK" for r in res.records))
        self.assertFalse(any(r.station_id in {"9000002", "9000003"} for r in res.records))  # no Ghana data

    def test_no_locations_no_invented_data(self):
        c, op = make([json_response({"results": []})])
        res = c.collect_city("Lahore", now=NOW)
        self.assertTrue(res.empty); self.assertTrue(res.warnings); self.assertEqual(len(op.calls), 1)

    def test_all_locations_rejected_means_no_latest_calls(self):
        d = copy.deepcopy(LOCS); d["results"] = d["results"][1:7]
        c, op = make([json_response(d)])
        res = c.collect_city("Lahore", now=NOW)
        self.assertTrue(res.empty); self.assertEqual(len(op.calls), 1); self.assertEqual(len(res.rejected), 6)

    def test_empty_latest_warns(self):
        c, _ = make([json_response(only_good_locations()), json_response({"results": []}),
                     json_response({"results": []})])
        res = c.collect_city("Lahore", now=NOW)
        self.assertTrue(res.empty); self.assertEqual(sum("no measurements" in w for w in res.warnings), 2)

    def test_max_locations_caps_requests(self):
        c, op = make([json_response(only_good_locations()), json_response(LATEST)], max_locations=1)
        res = c.collect_city("Lahore", now=NOW)
        self.assertEqual(len(op.calls), 2); self.assertTrue(any("rate limits" in w for w in res.warnings))

    def test_malformed_discovery_response(self):
        c, _ = make([json_response({"results": "nope"})])
        with self.assertRaises(ProviderInvalidResponse):
            c.collect_city("Lahore")

    def test_auth_failure_aborts(self):
        c, _ = make([http_error(401)])
        with self.assertRaises(ProviderHTTPError) as cm:
            c.collect_city("Lahore")
        self.assertEqual(cm.exception.status, 401); self.assertNotIn(KEY, str(cm.exception))

    def test_latest_404_recorded_and_other_locations_continue(self):
        c, _ = make([json_response(only_good_locations()), http_error(404), json_response(latest_for(9000008, [90000081]))])
        res = c.collect_city("Lahore", now=NOW)
        self.assertEqual(len(res.errors), 1); self.assertEqual(len(res.records), 1)

    def test_auth_failure_on_latest_aborts(self):
        c, _ = make([json_response(only_good_locations()), http_error(403)])
        with self.assertRaises(ProviderHTTPError):
            c.collect_city("Lahore")

    def test_foreign_city_makes_no_http_call(self):
        c, op = make()
        with self.assertRaises(CollectorError):
            c.collect_city("Accra")
        self.assertEqual(op.calls, [])


class ParseLatest(unittest.TestCase):
    def setUp(self):
        self.c, _ = make()

    def parse(self, loc, rows):
        from collectors.base import CollectionResult
        return self.c.parse_latest("Lahore", loc, rows, CollectionResult("openaq"), now=NOW)

    def test_ghana_location_never_produces_records(self):
        res = self.parse(LOCS["results"][1], latest_for(9000002, [90000021])["results"])
        self.assertTrue(res.empty); self.assertIn("COUNTRY_NOT_PAKISTAN", res.rejected[0]["reason"])

    def test_row_coordinates_far_from_location_rejected(self):
        rows = latest_for(9000001, [90000011])["results"]
        rows[0]["coordinates"] = {"latitude": 5.6037, "longitude": -0.1870}
        res = self.parse(GOOD_LOC, rows)
        self.assertTrue(res.empty); self.assertEqual(res.rejected[0]["reason"], ["LATEST_COORDINATES_MISMATCH"])

    def test_bad_rows_rejected_not_fabricated(self):
        rows = latest_for(9000001, [90000011, 90000011, 90000011, 90000011])["results"]
        rows[0]["value"] = -3.0
        rows[1]["datetime"] = {"utc": "garbage"}
        rows[2]["datetime"] = {}
        rows[3] = "junk"
        res = self.parse(GOOD_LOC, rows)
        self.assertTrue(res.empty); self.assertEqual(len(res.rejected), 4)

    def test_missing_unit_rejected(self):
        loc = copy.deepcopy(GOOD_LOC); loc["sensors"][0]["parameter"]["units"] = None
        res = self.parse(loc, latest_for(9000001, [90000011])["results"])
        self.assertTrue(res.empty); self.assertIn("UNIT_INVALID", res.rejected[0]["reason"])

    def test_null_value_row_keeps_null(self):
        rows = latest_for(9000001, [90000011])["results"]; rows[0]["value"] = None
        r = self.parse(GOOD_LOC, rows).records[0]
        self.assertIsNone(r.value); self.assertEqual(r.quality_status, "MISSING")

    def test_offset_local_time_not_used_as_utc(self):
        rows = latest_for(9000001, [90000011])["results"]
        rows[0]["datetime"] = {"utc": "2026-12-04T09:00:00Z", "local": "2026-12-04T14:00:00+05:00"}
        self.assertEqual(self.parse(GOOD_LOC, rows).records[0].observed_at_utc, "2026-12-04T09:00:00Z")


if __name__ == "__main__":
    unittest.main()
