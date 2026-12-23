"""GET gateway for explicitly configured market sources. No credentials in diagnostics."""

import asyncio
from contextvars import ContextVar

factory_charge = ContextVar("factory_charge", default=None)
import usage
import hashlib
import json
import logging
import os
import ssl
import time
from datetime import datetime, timezone
from urllib.parse import urlsplit
from collections import defaultdict, deque

import httpx
from cachetools import TTLCache

# HTTPX logs query strings including some upstream credentials at INFO.
logging.getLogger("httpx").setLevel(logging.WARNING)
HOSTS = {
    "www.ssga.com": "State Street",
    "eodhd.com": "EODHD",
    "api.marketaux.com": "Marketaux",
    "api.twelvedata.com": "Twelve Data",
    "api.coingecko.com": "CoinGecko",
    "www.sec.gov": "SEC",
    "data.sec.gov": "SEC",
    "www.ecb.europa.eu": "ECB",
    "www.federalreserve.gov": "Fed",
    "www.bls.gov": "BLS",
    "www.bea.gov": "BEA",
    "fred.stlouisfed.org": "FRED",
    "api.stlouisfed.org": "FRED",
    "api.gleif.org": "GLEIF",
}
events = defaultdict(dict)
history = defaultdict(deque)
cache = TTLCache(maxsize=64, ttl=300)
locks = TTLCache(maxsize=512, ttl=180)
pool = asyncio.Semaphore(3)
# Windows trusts managed system roots that may be absent from certifi. The
# default SSL context still verifies the certificate chain and hostname.
provider_tls = ssl.create_default_context() if os.name == "nt" else True


def stamp():
    return datetime.now(timezone.utc).isoformat()


class IntegrationUnavailable(RuntimeError):
    pass


def record(name, error=None, **meta):
    row = events[name]
    row.update(last_attempt=stamp(), error=error, **meta)
    if not error:
        row["last_success"] = row["last_attempt"]


def charge(name):
    now = time.monotonic()
    q = history[name]
    while q and q[0] <= now - 60:
        q.popleft()
    if len(q) >= 60:
        record(name, "Limit lokalny")
        raise IntegrationUnavailable("Local provider limit")
    q.append(now)
    events[name]["calls"] = events[name].get("calls", 0) + 1


async def fetch(url, params, headers=None, raw=False, *, cost_units=1):
    if type(cost_units) is not int or not 1<=cost_units<=100:raise IntegrationUnavailable("Invalid provider units")
    parsed = urlsplit(url)
    name = HOSTS.get(parsed.netloc)
    if parsed.scheme != "https" or not name:
        raise IntegrationUnavailable("Unknown source")
    key = hashlib.sha256(
        json.dumps([url, params, headers, raw], sort_keys=True).encode()
    ).digest()
    async with locks.setdefault(key, asyncio.Lock()):
        if key in cache:
            events[name]["hits"] = events[name].get("hits", 0) + 1
            return cache[key]
        error = "Brak odpowiedzi"
        async with (
            pool,
            httpx.AsyncClient(timeout=15, follow_redirects=False, verify=provider_tls) as client,
        ):
            for delay in (0.5, 1, None):
                charge(name)
                if factory_charge.get():
                    factory_charge.get()()
                try:
                    await asyncio.to_thread(usage.charge, name, units=cost_units)
                except usage.BudgetExceeded:
                    record(name, "Limit UTC")
                    raise IntegrationUnavailable("Limit 429") from None
                except Exception:
                    raise IntegrationUnavailable("Usage ledger unavailable") from None
                try:
                    async with client.stream(
                        "GET", url, params=params, headers=headers
                    ) as res:
                        code = res.status_code
                        events[name]["http"] = code
                        left = res.headers.get("x-ratelimit-remaining", "")
                        events[name]["remaining"] = (
                            int(left) if left.isdigit() and len(left) < 10 else None
                        )
                        if code == 200:
                            data = bytearray()
                            async for chunk in res.aiter_bytes():
                                if len(data) + len(chunk) > (
                                    24_000_000
                                    if parsed.netloc == "data.sec.gov"
                                    and parsed.path.startswith(
                                        "/api/xbrl/companyfacts/"
                                    )
                                    else 8_000_000
                                ):
                                    raise ValueError()
                                data.extend(chunk)
                            value = bytes(data) if raw else json.loads(data)
                            if (
                                not value
                                or isinstance(value, dict)
                                and (
                                    value.get("error") or value.get("status") == "error"
                                )
                            ):
                                raise ValueError()
                            cache[key] = value
                            record(name)
                            return value
                        error = f"HTTP {code}"
                        if code == 429 or code < 500:
                            break
                except (ValueError, TypeError):
                    error = "Brak lub błędny format danych"
                    break
                except httpx.HTTPError as exc:
                    error = "Błąd połączenia"
                    cause = exc.__cause__
                    while cause is not None:
                        if isinstance(cause, ssl.SSLCertVerificationError):
                            error = "Weryfikacja certyfikatu TLS nie powiodła się"
                            break
                        cause = cause.__cause__
                if delay:
                    await asyncio.sleep(delay)
        record(name, error)
        raise IntegrationUnavailable(error)
