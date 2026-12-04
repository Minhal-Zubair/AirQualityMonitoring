"""Mocked HTTP for collector tests: no network, ever."""
import io
import json
from urllib.error import HTTPError

import _paths  # noqa: F401


class FakeResponse:
    def __init__(self, body=b"{}", status=200, headers=None):
        self._body, self.status, self.headers = body, status, headers or {}

    def read(self): return self._body
    def __enter__(self): return self
    def __exit__(self, *a): return False


def json_response(obj, status=200, headers=None):
    return FakeResponse(json.dumps(obj).encode(), status, headers)


def http_error(code, headers=None, url="https://example.invalid/"):
    return HTTPError(url, code, "fake reason", headers or {}, io.BytesIO(b"secret-body-should-not-leak"))


class FakeOpener:
    """Plays back a script of responses/exceptions; records every request."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def __call__(self, request, timeout=None):
        self.calls.append({"url": request.full_url, "headers": {k.lower(): v for k, v in request.header_items()},
                           "timeout": timeout})
        if not self.script:
            raise AssertionError(f"unexpected extra HTTP call: {request.full_url}")
        item = self.script.pop(0)
        if callable(item):
            item = item(request)
        if isinstance(item, BaseException):
            raise item
        return item


def load_fixture(name):
    return json.loads((_paths.FIXTURES / name).read_text(encoding="utf-8"))
