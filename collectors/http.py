"""Minimal stdlib HTTP layer: timeouts, bounded retries, rate limiting, safe logging (M4)."""
from __future__ import annotations

import json
import logging
import socket
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable, Deque, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen

from .errors import (ProviderEmptyResponse, ProviderHTTPError, ProviderInvalidResponse,
                     ProviderNetworkError, ProviderRateLimited, ProviderTimeout)

log = logging.getLogger("airpulse.collectors")

_SECRET_QUERY_KEYS = {"apikey", "api_key", "api-key", "key", "token", "access_token", "x-api-key"}
USER_AGENT = "AirPulsePakistan-StudentProject/0.1"


def redact_url(url: str) -> str:
    """Replace the values of credential-like query parameters."""
    parts = urlsplit(url)
    pairs = [(k, "REDACTED" if k.lower() in _SECRET_QUERY_KEYS else v)
             for k, v in parse_qsl(parts.query, keep_blank_values=True)]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(pairs), ""))


def redact_text(text: str, secrets: Iterable[str] = ()) -> str:
    for s in secrets:
        if s:
            text = text.replace(s, "REDACTED")
    return text


class RateLimiter:
    """Sliding-window limiter. ``windows`` = [(max_calls, seconds), ...].

    Sleeps (via the injected ``sleep``) until a call is allowed, but raises
    :class:`ProviderRateLimited` rather than blocking longer than ``max_wait``.
    """

    def __init__(self, windows: Sequence[Tuple[int, float]], *, max_wait: float = 70.0,
                 clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep):
        self.windows = list(windows)
        self.max_wait, self._clock, self._sleep = max_wait, clock, sleep
        self._calls: List[Deque[float]] = [deque() for _ in self.windows]
        self._blocked_until = 0.0

    def note_server_limit(self, remaining: Optional[int], reset_seconds: Optional[float]) -> None:
        """Honour provider headers: when no calls remain, block until the reset."""
        if remaining is not None and remaining <= 0 and reset_seconds is not None:
            self._blocked_until = max(self._blocked_until, self._clock() + max(0.0, reset_seconds))

    def block_for(self, seconds: float) -> None:
        self._blocked_until = max(self._blocked_until, self._clock() + max(0.0, seconds))

    def acquire(self) -> None:
        now = self._clock()
        wait = max(0.0, self._blocked_until - now)
        for (limit, span), calls in zip(self.windows, self._calls):
            while calls and calls[0] <= now - span:
                calls.popleft()
            if len(calls) >= limit:
                wait = max(wait, calls[0] + span - now)
        if wait > self.max_wait:
            raise ProviderRateLimited(f"rate limit requires waiting {wait:.0f}s (max {self.max_wait:.0f}s)")
        if wait > 0:
            self._sleep(wait)
        stamp = self._clock()
        for calls in self._calls:
            calls.append(stamp)


@dataclass
class JsonResponse:
    status: int
    headers: Dict[str, str]
    data: dict
    url: str  # already redacted


def _int(value) -> Optional[int]:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _float(value) -> Optional[float]:
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return None


class HttpFetcher:
    """GET-JSON client. ``opener`` is injectable so tests never touch the network."""

    def __init__(self, *, timeout: float = 20.0, max_retries: int = 2, backoff_base: float = 1.0,
                 max_backoff: float = 30.0, rate_limiter: Optional[RateLimiter] = None,
                 opener: Callable = urlopen, sleep: Callable[[float], None] = time.sleep,
                 secrets: Sequence[str] = ()):
        self.timeout, self.max_retries = timeout, max_retries
        self.backoff_base, self.max_backoff = backoff_base, max_backoff
        self.rate_limiter, self._opener, self._sleep = rate_limiter, opener, sleep
        self._secrets = tuple(s for s in secrets if s)

    def _delay(self, attempt: int, retry_after) -> float:
        if retry_after is not None:
            return min(retry_after, self.max_backoff)
        return min(self.backoff_base * (2 ** attempt), self.max_backoff)

    def get_json(self, url: str, *, params: Optional[Mapping[str, object]] = None,
                 headers: Optional[Mapping[str, str]] = None) -> JsonResponse:
        full = url + ("?" + urlencode(params) if params else "")
        safe_url = redact_text(redact_url(full), self._secrets)
        req_headers = {"User-Agent": USER_AGENT, "Accept": "application/json", **(headers or {})}
        last_exc: Exception = ProviderNetworkError("request not attempted")
        for attempt in range(self.max_retries + 1):
            if self.rate_limiter:
                self.rate_limiter.acquire()
            started = time.monotonic()
            retry_after = None
            try:
                with self._opener(Request(full, headers=req_headers), timeout=self.timeout) as resp:
                    raw, status = resp.read(), getattr(resp, "status", 200)
                    resp_headers = {k.lower(): v for k, v in dict(resp.headers).items()}
                self._note_limits(resp_headers)
                log.info("GET %s -> %s (%.2fs)", safe_url, status, time.monotonic() - started)
                return self._decode(raw, status, resp_headers, safe_url)
            except HTTPError as exc:
                hdrs = {k.lower(): v for k, v in dict(exc.headers or {}).items()}
                self._note_limits(hdrs)
                retry_after = _float(hdrs.get("retry-after"))
                log.warning("GET %s -> HTTP %s (attempt %d)", safe_url, exc.code, attempt + 1)
                if exc.code == 429 and retry_after and self.rate_limiter:
                    self.rate_limiter.block_for(retry_after)
                msg = {401: "authentication failed (check API key)", 403: "access forbidden",
                       404: "not found", 429: "rate limited"}.get(exc.code, exc.reason or "error")
                last_exc = ProviderHTTPError(exc.code, str(msg), retry_after)
                if exc.code != 429 and exc.code < 500:
                    raise last_exc
            except (socket.timeout, TimeoutError) as exc:
                log.warning("GET %s timed out (attempt %d)", safe_url, attempt + 1)
                last_exc = ProviderTimeout(f"request timed out after {self.timeout:.0f}s")
            except URLError as exc:
                if isinstance(exc.reason, (socket.timeout, TimeoutError)):
                    last_exc = ProviderTimeout(f"request timed out after {self.timeout:.0f}s")
                else:
                    last_exc = ProviderNetworkError(redact_text(f"network error: {exc.reason}", self._secrets))
                log.warning("GET %s failed: %s (attempt %d)", safe_url, type(last_exc).__name__, attempt + 1)
            if attempt < self.max_retries:
                self._sleep(self._delay(attempt, retry_after))
        raise last_exc

    def _note_limits(self, hdrs: Mapping[str, str]) -> None:
        if self.rate_limiter:
            self.rate_limiter.note_server_limit(_int(hdrs.get("x-ratelimit-remaining")),
                                                _float(hdrs.get("x-ratelimit-reset")))

    @staticmethod
    def _decode(raw: bytes, status: int, headers: Dict[str, str], safe_url: str) -> JsonResponse:
        if not raw or not raw.strip():
            raise ProviderEmptyResponse(f"empty response body from {safe_url}")
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProviderInvalidResponse(f"response from {safe_url} is not valid JSON") from exc
        if not isinstance(data, dict):
            raise ProviderInvalidResponse("response JSON is not an object")
        return JsonResponse(status=status, headers=headers, data=data, url=safe_url)
