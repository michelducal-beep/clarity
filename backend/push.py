"""Private Web Push, payload-free wakeup. VAPID keys are never sent to clients."""

import base64
import hashlib
import json
import os
import re
import time
import asyncio
from urllib.parse import urlsplit
import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils
import store

router = APIRouter(prefix="/live/push", tags=["Private Web Push"])
hosts = {
    "web.push.apple.com": "/",
    "fcm.googleapis.com": "/fcm/send/",
    "updates.push.services.mozilla.com": "/wpush/",
}


def encode(raw):
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def validate(url):
    try:
        parts = urlsplit(url)
        if (
            parts.scheme == "https"
            and parts.netloc in hosts
            and parts.path.startswith(hosts[parts.netloc])
            and len(parts.path) > len(hosts[parts.netloc])
            and not parts.query
            and not parts.fragment
            and re.fullmatch(r"https://[a-z.]+/[A-Za-z0-9_:/=-]+", url)
        ):
            return "https://" + parts.netloc
    except ValueError:
        pass
    raise HTTPException(422, "Unsupported push endpoint")


def credentials():
    contact = os.getenv("CLARITY_VAPID_SUBJECT", "")
    raw = os.getenv("CLARITY_VAPID_KEY", "")
    if not re.fullmatch(
        r"mailto:[^@\s]+@[^@\s]+\.[^@\s]+", contact
    ) or not re.fullmatch(r"[a-zA-Z0-9_-]{43}", raw):
        raise HTTPException(503, "Push disabled")
    secret = base64.urlsafe_b64decode(raw + "=")
    try:
        key = ec.derive_private_key(int.from_bytes(secret, "big"), ec.SECP256R1())
    except ValueError:
        raise HTTPException(503, "Invalid VAPID configuration") from None
    public = encode(
        key.public_key().public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
        )
    )
    vault = Fernet(
        base64.urlsafe_b64encode(hashlib.sha256(b"clarity-push-v1" + secret).digest())
    )
    return contact, key, public, vault


def authorization(aud):
    contact, key, public, _ = credentials()
    head = encode(b'{"typ":"JWT","alg":"ES256"}')
    token = (
        head
        + "."
        + encode(
            json.dumps(dict(aud=aud, exp=int(time.time()) + 3600, sub=contact)).encode()
        )
    )
    r, s = utils.decode_dss_signature(
        key.sign(token.encode(), ec.ECDSA(hashes.SHA256()))
    )
    return (
        "vapid t="
        + token
        + "."
        + encode(r.to_bytes(32, "big") + s.to_bytes(32, "big"))
        + ", k="
        + public
    )


class Subscription(BaseModel, extra="forbid"):
    endpoint: str = Field(max_length=2048, min_length=10)
    book: str = Field(default="main", pattern=r"^[a-zA-Z0-9_-]{1,40}$")

    def uid(self):
        validate(self.endpoint)
        return hashlib.sha256((self.book + " " + self.endpoint).encode()).hexdigest()


@router.get("/key")
def public_key():
    return dict(public_key=credentials()[2])


@router.post("/subscribe")
def subscribe(req: Subscription):
    uid = req.uid()
    vault = credentials()[3]
    namespace = "push:" + req.book
    if (
        not store.get_record(namespace, uid)
        and len(store.records(namespace, limit=11)) >= 10
    ):
        raise HTTPException(409, "Subscription limit")
    store.archive(
        namespace,
        {uid: dict(id=uid, endpoint=vault.encrypt(req.endpoint.encode()).decode())},
    )
    return dict(status="registered")


def remove(book, uid):
    with store.database() as sql:
        sql("DELETE FROM archive WHERE kind=? AND uid=?", ("push:" + book, uid))


@router.post("/unsubscribe")
def unsubscribe(req: Subscription):
    remove(req.book, req.uid())
    return dict(status="removed")


def enqueue(sql, book, devices, now):
    if devices:
        store.archive_in(
            sql,
            "push_status:" + book,
            {
                d["id"]: dict(
                    status="queued",
                    batch=os.urandom(12).hex(),
                    pending=True,
                    attempts=0,
                    at=now,
                    due=now,
                    expires=now + 900,
                )
                for d in devices
            },
        )


_sending = set()


async def dispatch(book, *, retry=False):
    """One generic wakeup per active device, coalesced until delivery."""
    if book in _sending:
        return
    _sending.add(book)
    try:
        await _deliver(book, retry)
    finally:
        _sending.discard(book)


async def _deliver(book, retry):
    kind = "push_status:" + book
    devices = store.records("push:" + book, limit=10)
    now = int(time.time())
    if not retry:
        with store.database() as sql:
            enqueue(sql, book, devices, now)
    if not devices:
        return
    try:
        vault = credentials()[3]
    except HTTPException:
        return
    async with httpx.AsyncClient(
        timeout=6, follow_redirects=False, trust_env=False
    ) as client:
        for record in devices:
            uid = record["id"]
            job = store.get_record(kind, uid)
            if not job or not job.get("pending") or job["due"] > now:
                continue
            if now >= job["expires"] or job["attempts"] >= 4:
                store.archive(kind, {uid: dict(job, status="expired", pending=False)})
                continue
            attempt = job["attempts"] + 1
            job.update(
                attempts=attempt, due=now + 30 * 2 ** (attempt - 1), status="sending"
            )
            store.archive(kind, {uid: job})
            try:
                url = vault.decrypt(record["endpoint"].encode()).decode()
                audience = validate(url)
                response = await client.post(
                    url,
                    content=b"",
                    headers={
                        "Authorization": authorization(audience),
                        "TTL": str(job["expires"] - now),
                        "Urgency": "normal",
                    },
                )
                code = response.status_code
                if code in (404, 410):
                    remove(book, uid)
                status = str(code)
                pending = code >= 500 or code in (408, 429)
                if code == 429 and response.headers.get("Retry-After", "").isdigit():
                    job["due"] = max(
                        job["due"], now + int(response.headers["Retry-After"][:9])
                    )
            except (httpx.HTTPError, InvalidToken, HTTPException, ValueError):
                status = "unavailable"
                pending = True
            if (store.get_record(kind, uid) or {}).get("batch") != job.get("batch"):
                continue
            store.archive(
                kind,
                {
                    uid: dict(
                        job, status=status, pending=pending and attempt < 4, at=now
                    )
                },
            )
