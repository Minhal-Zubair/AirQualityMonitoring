"""Run real captured provider responses (data/samples/, from scripts/validate_sources.py) through the
M3/M4 code. Skips - visibly - when no real fixtures have been captured yet."""
import json
import unittest
from datetime import datetime, timezone

import _paths
from collectors.config import CollectorSettings
from collectors.http import HttpFetcher
from collectors.open_meteo import OpenMeteoCollector
from collectors.openaq import OpenAQCollector

OM = sorted(_paths.REAL_SAMPLES.glob("open-meteo_*.json"))
AQ = sorted(_paths.REAL_SAMPLES.glob("openaq_*.json"))


def wrapper(path):
    w = json.loads(path.read_text(encoding="utf-8"))
    when = datetime.fromisoformat(w["retrieved_at_utc"]).astimezone(timezone.utc)
    return w, when


@unittest.skipUnless(OM, "no real Open-Meteo fixtures in data/samples/ yet - run scripts/validate_sources.py")
class RealOpenMeteo(unittest.TestCase):
    def test_every_real_fixture_parses_as_modelled_pk(self):
        c = OpenMeteoCollector(CollectorSettings(), HttpFetcher())
        for path in OM:
            w, when = wrapper(path)
            res = c.parse_response(w["city"], w["response"], now=when, retrieved_at=when)
            self.assertFalse(res.empty, path.name)
            self.assertEqual(res.rejected, [], f"{path.name}: {res.rejected}")
            self.assertTrue(all(r.data_type == "MODELLED" and r.country_code == "PK" for r in res.records))


@unittest.skipUnless(AQ, "no real OpenAQ fixtures in data/samples/ yet (needs OPENAQ_API_KEY)")
class RealOpenAQ(unittest.TestCase):
    def test_real_locations_never_pass_verification_outside_pakistan(self):
        c = OpenAQCollector(CollectorSettings(openaq_api_key="unused-in-offline-test"), HttpFetcher())
        for path in AQ:
            w, _ = wrapper(path)
            for loc in w["response"].get("results", []):
                ok, codes, _i = c.verify_location_payload(loc, w["city"])
                cc = (loc.get("country") or {}).get("code")
                if ok:
                    self.assertEqual(cc, "PK", f"{path.name}: location {loc.get('id')} accepted with country {cc}")


if __name__ == "__main__":
    unittest.main()
