import os
import re
import time
from collections import defaultdict


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


RATE_LIMIT_DISABLED = _env_int("RATE_LIMIT_DISABLED", 0) == 1
DEFAULT_LIMIT = _env_int("RATE_LIMIT_PER_MINUTE", 60)
EVENTS_LIMIT = _env_int("RATE_LIMIT_EVENTS_PER_MINUTE", 30)
COMPLAINTS_LIMIT = _env_int("RATE_LIMIT_COMPLAINTS_PER_MINUTE", 10)
AUTH_LOGIN_LIMIT = _env_int("RATE_LIMIT_AUTH_LOGIN_PER_MINUTE", 10)

WINDOW_SECONDS = 60.0

EVENTS_PATH = re.compile(r"^/bays/\d+/events$")
COMPLAINTS_PATH = re.compile(r"^/violations/complaints$")
AUTH_LOGIN_PATH = re.compile(r"^/auth/login$")


class RateLimitMiddleware:
    """Fixed-window per-client rate limiter.

    Long-lived SSE streams are only counted when the connection is opened,
    never while streaming. Clients are identified by X-Forwarded-For (first
    hop) or the socket address, so requests reaching the API through one
    proxy share a bucket.
    """

    def __init__(self, app):
        self.app = app
        self._hits: dict[tuple[str, str], list[float]] = defaultdict(list)

    def _client(self, scope) -> str:
        headers = {
            key.decode("latin-1").lower(): value.decode("latin-1")
            for key, value in scope.get("headers", [])
        }
        forwarded = headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
        client = scope.get("client")
        return client[0] if client else "unknown"

    def _limit_for(self, path: str, method: str) -> int | None:
        if RATE_LIMIT_DISABLED:
            return None
        if method == "GET" and EVENTS_PATH.match(path):
            return EVENTS_LIMIT
        if method == "POST" and COMPLAINTS_PATH.match(path):
            return COMPLAINTS_LIMIT
        if method == "POST" and AUTH_LOGIN_PATH.match(path):
            return AUTH_LOGIN_LIMIT
        return DEFAULT_LIMIT

    def _allow(self, client: str, path: str, method: str, limit: int) -> tuple[bool, int]:
        now = time.monotonic()
        bucket = (
            "events"
            if method == "GET" and EVENTS_PATH.match(path)
            else "complaints"
            if method == "POST" and COMPLAINTS_PATH.match(path)
            else "auth-login"
            if method == "POST" and AUTH_LOGIN_PATH.match(path)
            else "default"
        )
        key = (client, bucket)
        hits = self._hits[key]
        cutoff = now - WINDOW_SECONDS
        while hits and hits[0] < cutoff:
            hits.pop(0)
        if len(hits) >= limit:
            retry_after = max(1, int(WINDOW_SECONDS - (now - hits[0])) + 1)
            return False, retry_after
        hits.append(now)
        return True, 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        method = scope.get("method", "GET")
        limit = self._limit_for(path, method)
        if limit is not None:
            allowed, retry_after = self._allow(self._client(scope), path, method, limit)
            if not allowed:
                body = b'{"detail": "Too many requests, slow down."}'
                await send(
                    {
                        "type": "http.response.start",
                        "status": 429,
                        "headers": [
                            (b"content-type", b"application/json"),
                            (b"retry-after", str(retry_after).encode("latin-1")),
                        ],
                    }
                )
                await send({"type": "http.response.body", "body": body})
                return

        await self.app(scope, receive, send)
