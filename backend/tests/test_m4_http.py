import socket
import unittest
from urllib.error import URLError

import _paths  # noqa: F401
from _fakehttp import FakeOpener, FakeResponse, http_error, json_response
from collectors.config import CollectorSettings
from collectors.errors import (MissingApiKeyError, ProviderEmptyResponse, ProviderHTTPError,
                               ProviderInvalidResponse, ProviderNetworkError, ProviderRateLimited,
                               ProviderTimeout)
from collectors.http import HttpFetcher, RateLimiter, redact_text, redact_url

KEY = "TEST-KEY-NOT-REAL-123456"


class Clock:
    def __init__(self): self.t = 1000.0; self.sleeps = []
    def now(self): return self.t
    def sleep(self, s): self.sleeps.append(s); self.t += s


def fetcher(script, **kw):
    clock = Clock()
    op = FakeOpener(script)
    f = HttpFetcher(opener=op, sleep=clock.sleep, **kw)
    return f, op, clock


class FetcherTests(unittest.TestCase):
    URL = "https://api.example.invalid/v1/x"

    def test_success_and_timeout_passed(self):
        f, op, _ = fetcher([json_response({"a": 1})], timeout=7)
        r = f.get_json(self.URL, params={"q": "1"})
        self.assertEqual((r.status, r.data), (200, {"a": 1}))
        self.assertEqual(op.calls[0]["timeout"], 7)
        self.assertTrue(op.calls[0]["url"].endswith("?q=1"))

    def test_empty_body_not_retried(self):
        f, op, _ = fetcher([FakeResponse(b"  ")])
        with self.assertRaises(ProviderEmptyResponse):
            f.get_json(self.URL)
        self.assertEqual(len(op.calls), 1)

    def test_invalid_json_and_non_object(self):
        for body in (b"<html>", b"[1,2]", b"\xff\xfe"):
            f, _, _ = fetcher([FakeResponse(body)])
            with self.assertRaises(ProviderInvalidResponse):
                f.get_json(self.URL)

    def test_client_errors_not_retried_and_do_not_leak_body(self):
        for code in (400, 401, 403, 404):
            f, op, _ = fetcher([http_error(code)])
            with self.assertRaises(ProviderHTTPError) as cm:
                f.get_json(self.URL)
            self.assertEqual((cm.exception.status, len(op.calls)), (code, 1))
            self.assertNotIn("secret-body", str(cm.exception))

    def test_5xx_retried_then_succeeds(self):
        f, op, clock = fetcher([http_error(503), http_error(500), json_response({"ok": True})],
                               max_retries=2, backoff_base=1.0)
        self.assertEqual(f.get_json(self.URL).data, {"ok": True})
        self.assertEqual((len(op.calls), clock.sleeps), (3, [1.0, 2.0]))

    def test_5xx_exhausted_raises(self):
        f, op, _ = fetcher([http_error(500)] * 3, max_retries=2)
        with self.assertRaises(ProviderHTTPError) as cm:
            f.get_json(self.URL)
        self.assertEqual((cm.exception.status, len(op.calls)), (500, 3))

    def test_429_honours_and_caps_retry_after(self):
        f, _, clock = fetcher([http_error(429, {"Retry-After": "3"}), json_response({})], max_retries=1)
        f.get_json(self.URL)
        self.assertEqual(clock.sleeps, [3.0])
        f, _, clock = fetcher([http_error(429, {"Retry-After": "9999"}), json_response({})],
                              max_retries=1, max_backoff=30)
        f.get_json(self.URL)
        self.assertEqual(clock.sleeps, [30])

    def test_timeouts(self):
        f, op, _ = fetcher([socket.timeout(), TimeoutError()], max_retries=1)
        with self.assertRaises(ProviderTimeout):
            f.get_json(self.URL)
        self.assertEqual(len(op.calls), 2)
        f, _, _ = fetcher([URLError(socket.timeout())], max_retries=0)
        with self.assertRaises(ProviderTimeout):
            f.get_json(self.URL)

    def test_network_error(self):
        f, _, _ = fetcher([URLError("name resolution failed")], max_retries=0)
        with self.assertRaises(ProviderNetworkError):
            f.get_json(self.URL)

    def test_safe_logging_never_contains_secrets(self):
        f, _, _ = fetcher([json_response({})], secrets=[KEY])
        with self.assertLogs("airpulse.collectors", level="DEBUG") as logs:
            f.get_json(self.URL, params={"apikey": KEY, "q": 1}, headers={"X-API-Key": KEY})
        text = "\n".join(logs.output)
        self.assertNotIn(KEY, text)
        self.assertIn("REDACTED", text)

    def test_error_messages_never_contain_secret(self):
        f, _, _ = fetcher([URLError(f"bad host with {KEY}")], max_retries=0, secrets=[KEY])
        with self.assertRaises(ProviderNetworkError) as cm:
            f.get_json(self.URL)
        self.assertNotIn(KEY, str(cm.exception))

    def test_redaction_helpers(self):
        self.assertEqual(redact_url("https://h/p?apikey=abc&a=1"), "https://h/p?apikey=REDACTED&a=1")
        self.assertEqual(redact_text(f"x {KEY} y", [KEY]), "x REDACTED y")


class RateLimiterTests(unittest.TestCase):
    def make(self, windows, max_wait=70.0):
        c = Clock()
        return RateLimiter(windows, max_wait=max_wait, clock=c.now, sleep=c.sleep), c

    def test_no_wait_under_limit_then_waits(self):
        rl, c = self.make([(2, 60.0)])
        rl.acquire(); rl.acquire()
        self.assertEqual(c.sleeps, [])
        rl.acquire()
        self.assertEqual(len(c.sleeps), 1)
        self.assertAlmostEqual(c.sleeps[0], 60.0, places=3)

    def test_raises_instead_of_blocking_too_long(self):
        rl, _ = self.make([(1, 3600.0)], max_wait=70.0)
        rl.acquire()
        with self.assertRaises(ProviderRateLimited):
            rl.acquire()

    def test_server_headers_block_until_reset(self):
        rl, c = self.make([(100, 60.0)])
        rl.note_server_limit(0, 5)
        rl.acquire()
        self.assertEqual(c.sleeps, [5.0])
        rl.note_server_limit(0, 500)
        with self.assertRaises(ProviderRateLimited):
            rl.acquire()

    def test_fetcher_uses_limiter_and_server_headers(self):
        c = Clock()
        rl = RateLimiter([(100, 60.0)], clock=c.now, sleep=c.sleep)
        op = FakeOpener([json_response({}, headers={"x-ratelimit-remaining": "0", "x-ratelimit-reset": "4"}),
                         json_response({})])
        f = HttpFetcher(opener=op, sleep=c.sleep, rate_limiter=rl)
        f.get_json("https://h/a"); f.get_json("https://h/b")
        self.assertEqual(c.sleeps, [4.0])


class ConfigTests(unittest.TestCase):
    def test_from_env_and_repr_hides_key(self):
        s = CollectorSettings.from_env({"OPENAQ_API_KEY": f" {KEY} ", "AIRPULSE_HTTP_TIMEOUT_SECONDS": "5",
                                        "AIRPULSE_HTTP_MAX_RETRIES": "1"})
        self.assertEqual((s.openaq_api_key, s.timeout_seconds, s.max_retries), (KEY, 5.0, 1))
        self.assertNotIn(KEY, repr(s))

    def test_defaults_and_bad_values(self):
        s = CollectorSettings.from_env({"AIRPULSE_HTTP_TIMEOUT_SECONDS": "abc", "AIRPULSE_HTTP_MAX_RETRIES": "x"})
        self.assertEqual((s.timeout_seconds, s.max_retries, s.openaq_api_key), (20.0, 2, None))

    def test_missing_key_raises(self):
        with self.assertRaises(MissingApiKeyError):
            CollectorSettings.from_env({"OPENAQ_API_KEY": "  "}).require_openaq_key()


if __name__ == "__main__":
    unittest.main()
