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


async def dispatch(book):
    try:
        vault = credentials()[3]
    except HTTPException:
        return
    async with httpx.AsyncClient(
        timeout=6, follow_redirects=False, trust_env=False
    ) as client:
        for record in store.records("push:" + book, limit=10):
            try:
                url = vault.decrypt(record["endpoint"].encode()).decode()
                audience = validate(url)
                for attempt in range(2):
                    response = await client.post(
                        url,
                        content=b"",
                        headers={
                            "Authorization": authorization(audience),
                            "TTL": "900",
                            "Urgency": "normal",
                        },
                    )
                    if response.status_code in (404, 410):
                        remove(book, record["id"])
                    if response.status_code < 500 or attempt:
                        break
                    await asyncio.sleep(0.5)
                status = str(response.status_code)
            except (httpx.HTTPError, InvalidToken, HTTPException, ValueError):
                status = "unavailable"
            store.archive(
                "push_status:" + book,
                {record["id"]: dict(status=status, at=int(time.time()))},
            )
