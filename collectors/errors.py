"""Collector exception hierarchy (M4). Messages never contain credentials."""


class CollectorError(Exception):
    pass


class MissingApiKeyError(CollectorError):
    """Required API key is not configured in the environment."""


class ProviderTimeout(CollectorError):
    pass


class ProviderNetworkError(CollectorError):
    pass


class ProviderHTTPError(CollectorError):
    def __init__(self, status: int, message: str, retry_after=None):
        self.status, self.retry_after = status, retry_after
        super().__init__(f"HTTP {status}: {message}")


class ProviderRateLimited(CollectorError):
    """Local or server-advertised rate limit would require waiting too long."""


class ProviderEmptyResponse(CollectorError):
    pass


class ProviderInvalidResponse(CollectorError):
    pass
