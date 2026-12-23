"""Inference selection for interactive Clarity AI only."""

import asyncio
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import os
import re
import time

import httpx

import context_builder
import providers
import spending
import transport
import usage


_API = "https://api.anthropic.com/v1"
_CLOUD_CONTEXT = 32768
_TURN = ContextVar("chat_model_turn", default=None)
PUBLIC_TOOLS = frozenset({"quotes","history","asset_scenario","fundamentals","macro","calendar","news",
                          "asset_intelligence","relationships","asset_lookthrough","research","event_research",
                          "stress","research_validation","valuation_scenario"})
_PRIVATE_TEXT = re.compile(
    r"(?i)sk-ant-|sk-proj-|\bbearer\s+|-----BEGIN |\b(?:api[_ -]?key|token|password|haslo)\s*[:=]"
    r"|[\w.+-]+@[\w.-]+\.[a-z]{2,}|\b[A-Z]{2}\d{20,32}\b|\b\d{11,}\b"
    r"|\b(?:moj\w*|moich|mnie|twoj\w*|my|our)\s+(?:portfel\w*|pozycj\w*|transakcj\w*|sald\w*|kont\w*|portfolio|holdings|account|balance|trades)"
    r"|\b(?:posiadam|kupi(?:lem|lam)|sprzeda(?:lem|lam)|i own|i hold|i bought|i sold)\b"
    r"|\bmam\b.{0,60}\d|\b(?:saldo|stan konta|num(?:er)? rachunku|balance|account number)\s*[:=]?\s*\d"
)


class Unavailable(providers.IntegrationUnavailable):
    pass


@dataclass
class Turn:
    provider: str
    verified_model: str | None = None
    failed: str | None = None
    calls: int = 0


def configured():
    return os.getenv("CLARITY_CHAT_PROVIDER", "").strip().lower() or "ollama"


@contextmanager
def turn(provider):
    state = Turn(provider)
    token = _TURN.set(state)
    try:
        yield state
    finally:
        _TURN.reset(token)


def cloud():
    state = _TURN.get()
    return state is not None and state.provider == "anthropic"


def private_text(normalized):
    return bool(_PRIVATE_TEXT.search(normalized))


def prepare_context(prompt, payload, schema=None):
    if not cloud():
        return providers.prepare_context(prompt, payload, schema) if schema else providers.prepare_context(prompt, payload)
    if isinstance(payload, context_builder.Packet):
        return payload
    return context_builder.compile_context(prompt, payload, context=_CLOUD_CONTEXT,
                                           min_answer=providers._minimum(providers._profile(payload, schema)))


def context_limit():
    return _CLOUD_CONTEXT if cloud() else None


def _parameters():
    model = os.getenv("ANTHROPIC_MODEL", "")
    key = os.getenv("ANTHROPIC_API_KEY")
    if os.getenv("CLARITY_CLOUD_AI_ENABLED") != "1":
        raise Unavailable("cloud_disabled")
    if not key or not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", model):
        raise Unavailable("credentials_or_model_missing")
    return model, {"x-api-key":key, "anthropic-version":"2023-06-01"}


def _budget():
    try:
        prices = spending.config()
        caps = usage.limits("Claude")
    except usage.BudgetExceeded:
        raise Unavailable("invalid_budget") from None
    if any(value is None for value in (*prices, *caps.values())):
        raise Unavailable("explicit_budget_required")
    return prices[:2]


BUDGET_FIELDS = (
    "CLARITY_CLAUDE_USD_INPUT_PER_MILLION", "CLARITY_CLAUDE_USD_OUTPUT_PER_MILLION",
    "CLARITY_CLAUDE_USD_DAY", "CLARITY_CLAUDE_USD_MONTH",
    "CLARITY_CLAUDE_DAY_LIMIT", "CLARITY_CLAUDE_MONTH_LIMIT",
)


def configuration_status():
    """Configuration only; never report key values or claim API reachability."""
    missing = [key for key in ("ANTHROPIC_API_KEY", "ANTHROPIC_MODEL", *BUDGET_FIELDS)
               if not os.getenv(key, "").strip()]
    try:
        check_configuration()
        reason = None
    except Unavailable as exc:
        reason = str(exc)
    return dict(provider=configured(), ready_for_attempt=reason is None,
                reason=reason, missing_fields=missing)


def blocked():
    state = _TURN.get()
    return state.failed if cloud() else None


def check_configuration():
    _parameters()
    _budget()


def _protected_packet(text):
    return any(len(value) >= 12 and value in text for key,value in os.environ.items()
               if key.endswith(("_KEY","_TOKEN","_SECRET","_PASSWORD")) or key=="DATABASE_URL")


def _response(response):
    code = response.status_code
    if code != 200:
        raise Unavailable({401:"authentication_failed",403:"access_denied",404:"model_unavailable",
                           429:"rate_limited",402:"billing_unavailable",400:"request_rejected",
                           529:"provider_overloaded"}.get(code, "provider_http_error"))
    body = response.json()
    if not isinstance(body, dict):
        raise ValueError("invalid_envelope")
    return body


async def verified_model(client, model, headers):
    data = _response(await client.get(f"{_API}/models/{model}", headers=headers))
    actual = data.get("id")
    if data.get("type") != "model" or not isinstance(actual, str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", actual):
        raise Unavailable("model_unverified")
    return actual


def _schema(value):
    # Keep local Pydantic validators as the authority for numeric/string
    # bounds that are not accepted by every Claude structured-output model.
    if isinstance(value, dict):
        result = {k:(_schema(v) if k not in {"properties","$defs"} else {n:_schema(s) for n,s in v.items()})
                  for k,v in value.items() if k not in {"minLength","maxLength","minimum","maximum",
                                                        "exclusiveMinimum","exclusiveMaximum","maxItems","uniqueItems","default"}}
        if result.get("type") == "object":
            result["additionalProperties"] = False
        return result
    return [_schema(v) for v in value] if isinstance(value, list) else value


async def complete(prompt, payload, schema=None):
    if not cloud():
        return await providers.local_completion(providers.config("OLLAMA_MODEL"), prompt, payload, schema)
    state = _TURN.get()
    started = time.monotonic()
    meta = dict(provider="anthropic", status="error", request_started=False, cache="none", fallback=False)
    try:
        if state.failed:
            raise Unavailable(state.failed)
        if state.calls >= 4:
            raise Unavailable("turn_limit")
        model, headers = _parameters()
        meta["requested_model"] = model
        incoming, outgoing = _budget()
        packet = prepare_context(prompt, payload, schema)
        # A matched experiment can intentionally reuse a locally compiled packet.
        if _protected_packet(prompt + "\n" + packet.text):
            raise Unavailable("private_context")
        if len(prompt.encode()) + len(packet.text.encode()) > 60000:
            raise Unavailable("context_limit")
        profile = providers._profile(payload, schema)
        schema_fields = (schema or {}).get("properties", {}) if isinstance(schema, dict) else {}
        # A structured answer review must have enough room for both the issue
        # list and its corrected narrative. The previous 2,048-token ceiling
        # could truncate a valid repair and force the UI into partial status.
        maximum = 4096 if profile in {"analysis","report"} or "corrected_answer" in schema_fields else 2048
        base = dict(model=model, system=prompt, messages=[{"role":"user", "content":packet.text}])
        if schema is not None:
            base["output_config"] = dict(format=dict(type="json_schema", schema=_schema(schema)))
        async with asyncio.timeout(90), httpx.AsyncClient(timeout=httpx.Timeout(85, connect=8),
                                                         verify=transport.provider_tls, trust_env=False) as client:
            if state.verified_model is None:
                state.verified_model = await verified_model(client, model, headers)
            meta["verified_model"] = state.verified_model
            counted = _response(await client.post(f"{_API}/messages/count_tokens", headers=headers, json=base)).get("input_tokens")
            if type(counted) is not int or not 1 <= counted <= 60000:
                raise Unavailable("context_limit")
            try:
                ticket = await asyncio.to_thread(usage.charge, "Claude")
                reservation = await asyncio.to_thread(spending.reserve)
            except usage.BudgetExceeded:
                raise
            except Exception:
                raise Unavailable("usage_ledger_unavailable") from None
            state.calls += 1
            meta.update(request_started=True, context_receipt=packet.receipt)
            inference_started = time.monotonic()
            response = await client.post(f"{_API}/messages", headers=headers, json=dict(base, max_tokens=maximum))
            meta["request_ms"] = round((time.monotonic()-inference_started)*1000)
            raw = _response(response)
        meter = raw.get("usage") or {}
        a, b = meter.get("input_tokens"), meter.get("output_tokens")
        created, read = meter.get("cache_creation_input_tokens") or 0, meter.get("cache_read_input_tokens") or 0
        if any(type(n) is not int or n < 0 for n in (a,b,created,read)):
            raise Unavailable("invalid_usage")
        # No cache creation is requested. Account conservatively if upstream
        # unexpectedly reports cached tokens (at most 2x input for writes).
        billed_input = a + 2*created + read
        try:
            await asyncio.to_thread(usage.charge, "Claude", ticket, dict(input_tokens=a+created+read, output_tokens=b))
            await asyncio.to_thread(spending.settle, reservation, dict(input_tokens=billed_input, output_tokens=b))
        except Exception:
            raise Unavailable("usage_ledger_unavailable") from None
        actual = raw.get("model")
        stop = raw.get("stop_reason")
        if not isinstance(actual, str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", actual):
            raise Unavailable("invalid_envelope")
        meta.update(api_invoked=True, response_model=actual, prompt_tokens=a, generated_tokens=b,
                    stop=stop if stop in {"end_turn","stop_sequence","max_tokens","refusal"} else "other",
                    cache_read_input_tokens=read, cache_creation_input_tokens=created,
                    cache="hit" if read else "write" if created else "none",
                    estimated_usd=str((billed_input*incoming+b*outgoing)/1000000))
        if actual not in {model,state.verified_model}:
            raise Unavailable("unexpected_model")
        text = "".join(block["text"] for block in raw["content"] if block["type"]=="text").strip()
        if stop not in {"end_turn","stop_sequence"} or not text:
            raise Unavailable("incomplete_response")
        meta["status"] = "complete"
        return text
    except usage.BudgetExceeded:
        state.failed = "budget_exhausted"
        raise Unavailable(state.failed) from None
    except Unavailable as exc:
        state.failed = str(exc)
        raise
    except (TimeoutError, httpx.TimeoutException):
        state.failed = "timeout"
        raise Unavailable(state.failed) from None
    except (httpx.HTTPError, AttributeError, KeyError, TypeError, ValueError):
        state.failed = "transport_or_invalid_response"
        raise Unavailable(state.failed) from None
    finally:
        meta.update(elapsed_ms=round((time.monotonic()-started)*1000), failure=state.failed)
        providers.ollama_trace.set((*providers.ollama_trace.get()[-11:],meta))
