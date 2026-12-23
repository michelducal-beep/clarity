"""One private workspace. Bound input before JSON decoding, no cross-site API."""

import os
import re
import secrets
import time
from collections import deque
from urllib.parse import urlsplit

from cachetools import TTLCache
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

BODY_LIMIT = 12_000_000
PUBLIC = {
    "/lab/risk",
    "/lab/future",
    "/research-lab/demo",
    "/",
    "/index.html",
    "/app.js",
    "/app.css", "/art-A.webp",
    "/manifest.webmanifest",
    "/icon-192.png",
    "/icon-512.png",
    "/sw.js",
    "/version.json",
    "/health",
    "/risk/advanced",
    "/demo/risk",
    "/studies/0",
    "/studies/1",
    "/studies/2",
    "/docs",
    "/openapi.json",
    "/risk",
    "/future",
    "/simulate",
}


class Window:
    def __init__(self):
        self.buckets = TTLCache(2048, ttl=61)

    def admit(self, key, maximum):
        now = time.monotonic()
        q = self.buckets.setdefault(key, deque())
        while q and q[0] <= now - 60:
            q.popleft()
        if len(q) >= maximum:
            return False
        q.append(now)
        self.buckets[key] = q
        return True


def install(app):
    hosts = ["localhost", "127.0.0.1", "testserver"]
    private = os.getenv("CLARITY_PRIVATE_HOST", "").lower()
    if re.fullmatch(r"[a-z0-9-]+\.[a-z0-9-]+\.ts\.net", private):
        hosts.append(private)
    preview = "https://clarity-git-develop-clarity-1cc0.vercel.app"
    enabled = private in hosts[3:] and os.getenv("CLARITY_FRONTEND_ORIGIN") == preview
    limiter = Window()

    @app.middleware("http")
    async def guard(request: Request, call_next):
        path = request.url.path
        client = request.client.host if request.client else "unknown"

        def error(code, detail):
            return JSONResponse(
                {"detail": detail},
                status_code=code,
                headers={
                    "Cache-Control": "no-store",
                    **({"Retry-After": "60"} if code == 429 else {}),
                },
            )

        origin = request.headers.get("origin")
        if origin and not (
            enabled and origin == preview and request.headers.get("host") == private
        ):
            try:
                parsed = urlsplit(origin)
            except ValueError:
                return error(403, "Invalid origin")
            if (
                parsed.netloc != request.headers.get("host")
                or parsed.scheme not in ("http", "https")
                or (parsed.hostname == private and parsed.scheme != "https")
            ):
                return error(403, "Origin not allowed")
        # Local browser access only: never trust forwarded loopback requests.
        local_browser = (
            client in ("127.0.0.1", "::1")
            and request.url.hostname in ("127.0.0.1", "localhost")
            and request.headers.get("sec-fetch-site") == "same-origin"
            and request.headers.get("sec-fetch-mode") == "cors"
            and request.headers.get("sec-fetch-dest") == "empty"
            and not any(request.headers.get(h) for h in (
                "forwarded", "x-forwarded-for", "x-forwarded-host", "x-forwarded-proto"
            ))
        )
        if path not in PUBLIC and not local_browser:
            token = os.getenv("CLARITY_TOKEN", "")
            if len(token) < 32 or not secrets.compare_digest(
                request.headers.get("authorization", "").encode(),
                ("Bearer " + token).encode(),
            ):
                if not limiter.admit((client, "failed"), 30):
                    return error(429, "Slow down")
                return error(401, "Private API")
        if request.method not in ("HEAD", "GET", "OPTIONS"):
            if not limiter.admit((client, "write"), 120):
                return error(429, "Slow down")
            length = request.headers.get("content-length", "0")
            if not length.isdecimal() or len(length) > 10 or int(length) > BODY_LIMIT:
                return error(413, "Request too large")
            # Uvicorn presents decoded chunks; Starlette replays the cached bytes.
            body = bytearray()
            async for chunk in request.stream():
                if len(body) + len(chunk) > BODY_LIMIT:
                    return error(413, "Request too large")
                body.extend(chunk)
            request._body = bytes(body)
        try:
            response = await call_next(request)
        except Exception as exc:
            # Never include SQL, provider URLs, data or credentials in the response.
            if type(exc).__module__.split(".")[0] in ("sqlite3", "psycopg"):
                return error(503, "Storage unavailable")
            raise
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Referrer-Policy": "no-referrer",
                "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
            }
        )
        if path != "/docs":
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; img-src 'self' https:; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; connect-src 'self'"
            )
        return response

    if enabled:
        from starlette.middleware.cors import CORSMiddleware

        app.add_middleware(
            CORSMiddleware,
            allow_origins=[preview],
            allow_methods=["GET", "POST"],
            allow_headers=["Authorization", "Content-Type"],
        )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)
